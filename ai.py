"""Gemini REST client (plain httpx - no extra SDK, so no dependency conflicts).

Features: multi-key rotation, model fallback, Google Search grounding,
image / audio / PDF input.
"""
import asyncio
import base64
import logging

import httpx

import config

log = logging.getLogger(__name__)

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
BLOCK_REASONS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}

_client = None
_key_i = 0


class AIError(Exception):
    def __init__(self, kind, detail=""):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=15.0))
    return _client


async def close():
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def text_part(text: str) -> dict:
    return {"text": text}


def file_part(mime: str, data: bytes) -> dict:
    return {"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode()}}


def _next_key() -> str:
    global _key_i
    key = config.GEMINI_KEYS[_key_i % len(config.GEMINI_KEYS)]
    _key_i += 1
    return key


def _contents(history, parts):
    contents = []
    for h in history:
        role = "user" if h.get("r") == "user" else "model"
        contents.append({"role": role, "parts": [{"text": h.get("t", "")}]})
    while contents and contents[0]["role"] != "user":
        contents.pop(0)
    contents.append({"role": "user", "parts": parts})
    return contents


def _body(system, contents, temperature, max_tokens, search):
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    if search:
        body["tools"] = [{"googleSearch": {}}]
    return body


def _parse(data: dict, searched: bool) -> str:
    cands = data.get("candidates") or []
    if not cands:
        reason = (data.get("promptFeedback") or {}).get("blockReason")
        raise AIError("blocked" if reason else "empty", str(reason))
    cand = cands[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        fr = cand.get("finishReason")
        raise AIError("blocked" if fr in BLOCK_REASONS else "empty", str(fr))
    if searched:
        chunks = (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
        links, seen = [], set()
        for ch in chunks:
            web = ch.get("web") or {}
            uri = web.get("uri")
            if uri and uri not in seen:
                seen.add(uri)
                title = (web.get("title") or uri).replace("[", "(").replace("]", ")")
                links.append((title, uri))
        if links:
            text += "\n\n**Sources:**\n" + "\n".join(f"- [{t}]({u})" for t, u in links[:4])
    return text


async def generate(
    system,
    history,
    parts,
    model=None,
    search=False,
    temperature=0.8,
    max_tokens=2048,
) -> str:
    if not config.GEMINI_KEYS:
        raise AIError("nokey", "GEMINI_API_KEY not set")
    models = ([model] if model else []) + [m for m in config.MODELS if m != model]
    if not models:
        raise AIError("model", "no models configured")
    contents = _contents(history, parts)
    nkeys = len(config.GEMINI_KEYS)
    last = AIError("unavailable")

    for m in models:
        model_dead = False
        for _ in range(nkeys):
            key = _next_key()
            for use_search in ([True, False] if search else [False]):
                body = _body(system, contents, temperature, max_tokens, use_search)
                try:
                    r = await client().post(
                        URL.format(model=m),
                        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                        json=body,
                    )
                except httpx.HTTPError as e:
                    last = AIError("network", repr(e))
                    break
                sc = r.status_code
                if sc == 200:
                    return _parse(r.json(), use_search)
                detail = r.text[:300]
                log.warning("Gemini %s on %s: %s", sc, m, detail)
                if sc == 400 and use_search:
                    continue  # retry same key without search tool
                if sc == 400:
                    raise AIError("bad_request", detail)
                if sc == 404:
                    last = AIError("model", detail)
                    model_dead = True
                    break
                if sc in (401, 403):
                    last = AIError("auth", detail)
                    break
                if sc == 429:
                    last = AIError("quota", detail)
                    break
                last = AIError("server", f"{sc} {detail}")
                await asyncio.sleep(0.8)
                break
            if model_dead:
                break
    raise last
