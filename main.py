import asyncio
import io
import logging
import random
import re
import time
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Update,
)
from telegram.constants import ChatAction
from telegram.error import BadRequest, Conflict
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import ai
import config
import database as db
import formatting as fmt
from keep_alive import keep_alive

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")

NOLINK = LinkPreviewOptions(is_disabled=True)
LOCKS = {}
LAST_CALL = {}
ERR_MAP = {
    "quota": "err_busy",
    "server": "err_busy",
    "network": "err_busy",
    "unavailable": "err_busy",
    "blocked": "err_blocked",
    "auth": "err_config",
    "nokey": "err_config",
    "model": "err_config",
}
TEXT_EXT = (
    ".txt", ".md", ".csv", ".json", ".py", ".js", ".ts", ".html", ".css", ".java",
    ".c", ".cpp", ".xml", ".yaml", ".yml", ".log", ".sql", ".sh", ".ini", ".tex",
)
DEFAULT_IMG = (
    "Look at this image. Describe what you see and help with anything relevant "
    "(read any text, solve problems shown, answer questions about it)."
)
DEFAULT_DOC = "Read this document and give a clear summary with the key points."
VOICE_INSTR = (
    "The user sent a voice message. Start your reply with one line: 🎙 \"<exact transcript>\" "
    "then a blank line, then reply to what they said, naturally and directly."
)


# ---------------- small helpers ----------------
def btn(text, data):
    return InlineKeyboardButton(text, callback_data=data)


REGEN_KB = InlineKeyboardMarkup([[btn("🔄 Regenerate", "rg")]])


def tr(u, key, **kw):
    lang = (u or {}).get("lang") or "hg"
    s = config.T[lang][key]
    kw.setdefault("bot", config.BOT_NAME)
    try:
        return s.format(**kw)
    except (KeyError, IndexError):
        return s


def is_admin(update: Update) -> bool:
    return bool(config.ADMIN_ID) and update.effective_user.id == config.ADMIN_ID


def build_system(u, group=False):
    lang = u.get("lang") or "hg"
    persona = u.get("persona", "assistant")
    if persona == "custom" and u.get("custom"):
        style = u["custom"][:1500]
    else:
        style = config.PERSONAS.get(persona, config.PERSONAS["assistant"])["prompt"]
    now = datetime.now(ZoneInfo(config.TZ_NAME))
    parts = [
        config.BASE_PROMPT.format(name=config.BOT_NAME),
        config.LANG_RULES[lang],
        "PERSONA / STYLE: " + style,
        f"Current date and time ({config.TZ_NAME}): {now:%A, %d %B %Y, %I:%M %p}.",
    ]
    if group:
        parts.append(
            "This is a group chat. Each user message starts with [Name]; reply to that person "
            "and keep it short."
        )
    return "\n\n".join(parts)


async def _typing(bot, chat_id, action=ChatAction.TYPING):
    try:
        while True:
            await bot.send_chat_action(chat_id, action)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass
    except Exception:  # noqa: BLE001
        pass


async def _send(update, context, text, parse_mode=None, markup=None):
    chat = update.effective_chat
    kw = dict(text=text, parse_mode=parse_mode, reply_markup=markup, link_preview_options=NOLINK)
    if chat.type == "private":
        return await context.bot.send_message(chat_id=chat.id, **kw)
    return await update.effective_message.reply_text(**kw)


async def _send_media(update, context, kind, **kw):
    chat = update.effective_chat
    if chat.type == "private":
        return await getattr(context.bot, f"send_{kind}")(chat_id=chat.id, **kw)
    return await getattr(update.effective_message, f"reply_{kind}")(**kw)


async def send_long(update, context, text, markup=None):
    chunks = fmt.split_text(text)
    sent = None
    for i, chunk in enumerate(chunks):
        mk = markup if i == len(chunks) - 1 else None
        try:
            sent = await _send(update, context, fmt.to_html(chunk), "HTML", mk)
        except BadRequest as e:
            log.info("HTML send failed, sending plain: %s", e)
            sent = await _send(update, context, chunk, None, mk)
    return sent


async def _download(obj) -> bytes:
    f = await obj.get_file()
    return bytes(await f.download_as_bytearray())


def reply_text_of(update) -> str:
    r = update.effective_message.reply_to_message
    return ((r.text or r.caption or "") if r else "").strip()


def lang_keyboard():
    return InlineKeyboardMarkup(
        [[btn("🇮🇳 हिन्दी", "lang:hi"), btn("🗣 Hinglish", "lang:hg"), btn("🇬🇧 English", "lang:en")]]
    )


async def ask_language(update, context):
    await _send(update, context, config.CHOOSE_LANG, None, lang_keyboard())


def persona_keyboard(current):
    rows, row = [], []
    for k, v in config.PERSONAS.items():
        row.append(btn(("✅ " if k == current else "") + v["label"], f"persona:{k}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([btn("✍️ Custom", "persona:custom")])
    return InlineKeyboardMarkup(rows)


def persona_label(u):
    p = u.get("persona", "assistant")
    if p == "custom":
        return "✍️ Custom"
    return config.PERSONAS.get(p, config.PERSONAS["assistant"])["label"]


async def gate(update, context, u, cost=True) -> bool:
    """Cooldown + daily limit. Returns False if the message must be dropped."""
    uid = update.effective_user.id
    now = time.monotonic()
    if len(LAST_CALL) > 5000:
        LAST_CALL.clear()
    if now - LAST_CALL.get(uid, 0) < config.COOLDOWN:
        await _send(update, context, tr(u, "slow"))
        return False
    LAST_CALL[uid] = now
    if cost:
        limit = 0 if uid == config.ADMIN_ID else config.DAILY_LIMIT
        ok, _ = await db.bump_usage(uid, limit)
        if not ok:
            await _send(update, context, tr(u, "limit", n=config.DAILY_LIMIT))
            return False
    return True


def addressed(update, context, text):
    """In groups the bot answers only when mentioned or replied to."""
    chat = update.effective_chat
    msg = update.effective_message
    if chat.type == "private":
        return True, text
    un = (context.bot.username or "").lower()
    mentioned = bool(un) and f"@{un}" in text.lower()
    r = msg.reply_to_message
    replied = bool(r and r.from_user and r.from_user.id == context.bot.id)
    if mentioned:
        text = re.sub(f"@{re.escape(un)}", "", text, flags=re.I).strip()
    return (mentioned or replied), text


# ---------------- core: ask the AI ----------------
async def respond(update, context, u, parts, hist_text, *, search=None, extra=None, temp=None, regen=None):
    chat = update.effective_chat
    uid = update.effective_user.id
    key = chat.id
    if not await gate(update, context, u):
        return
    group = chat.type != "private"
    lock = LOCKS.setdefault(key, asyncio.Lock())
    async with lock:
        typing = asyncio.create_task(_typing(context.bot, chat.id))
        try:
            history = await db.get_history(key)
            system = build_system(u, group)
            if extra:
                system += "\n\n" + extra
            persona = config.PERSONAS.get(u.get("persona"), {})
            t = temp if temp is not None else persona.get("temp", 0.8)
            use_search = bool(u.get("search")) if search is None else search
            model = u.get("model")
            if model not in config.MODELS:
                model = None
            text = await ai.generate(system, history, parts, model=model, search=use_search, temperature=t)
        except ai.AIError as e:
            log.warning("AI error: %s", e)
            await _send(update, context, tr(u, ERR_MAP.get(e.kind, "err_generic")))
            return
        except Exception:  # noqa: BLE001
            log.exception("respond failed")
            await _send(update, context, tr(u, "err_generic"))
            return
        finally:
            typing.cancel()
        await db.add_history(key, [{"r": "user", "t": hist_text}, {"r": "model", "t": text}])
        await db.bump_msgs(uid)

    sent = await send_long(update, context, text, REGEN_KB if regen else None)
    if regen and sent:
        context.chat_data["last"] = {**regen, "mid": sent.message_id}
    elif not regen:
        context.chat_data.pop("last", None)


async def chat_flow(update, context, text, force=False):
    msg = update.effective_message
    tg = update.effective_user
    chat = update.effective_chat
    u = await db.get_user(tg)
    if u.get("banned"):
        return
    if chat.type == "private":
        if not u.get("lang"):
            await ask_language(update, context)
            return
    else:
        if not force:
            ok, text = addressed(update, context, text)
            if not ok:
                return
        u["lang"] = u.get("lang") or "hg"
    text = (text or "").strip()
    if not text:
        return
    ctx = ""
    r = msg.reply_to_message
    if r and r.from_user and r.from_user.id != context.bot.id:
        rt = (r.text or r.caption or "").strip()
        if rt:
            ctx = f'(The user is replying to this message: "{rt[:800]}")\n'
    body = f"[{tg.first_name or 'User'}]: {text}" if chat.type != "private" else text
    await respond(
        update, context, u, [ai.text_part(ctx + body)], body,
        regen={"text": ctx + body, "hist": body},
    )


# ---------------- message handlers ----------------
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await chat_flow(update, context, update.effective_message.text or "")


async def media_gate(update, context, caption):
    chat = update.effective_chat
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return None
    if chat.type == "private":
        if not u.get("lang"):
            await ask_language(update, context)
            return None
    else:
        ok, caption = addressed(update, context, caption or "")
        if not ok:
            return None
        u["lang"] = u.get("lang") or "hg"
    return u, (caption or "").strip()


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    res = await media_gate(update, context, msg.caption or "")
    if not res:
        return
    u, cap = res
    ph = msg.photo[-1]
    if ph.file_size and ph.file_size > config.MAX_FILE_BYTES:
        await _send(update, context, tr(u, "file_big"))
        return
    data = await _download(ph)
    cap = cap or DEFAULT_IMG
    await respond(update, context, u, [ai.file_part("image/jpeg", data), ai.text_part(cap)], f"[Image] {cap}"[:1000])


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    res = await media_gate(update, context, msg.caption or "")
    if not res:
        return
    u, cap = res
    obj = msg.voice or msg.audio
    if obj.file_size and obj.file_size > config.MAX_FILE_BYTES:
        await _send(update, context, tr(u, "file_big"))
        return
    mime = "audio/ogg" if msg.voice else (obj.mime_type or "audio/mpeg")
    data = await _download(obj)
    instr = VOICE_INSTR + (f"\nExtra instruction from the user: {cap}" if cap else "")
    await respond(update, context, u, [ai.file_part(mime, data), ai.text_part(instr)], "[Voice message]")


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    res = await media_gate(update, context, msg.caption or "")
    if not res:
        return
    u, cap = res
    doc = msg.document
    if doc.file_size and doc.file_size > config.MAX_FILE_BYTES:
        await _send(update, context, tr(u, "file_big"))
        return
    name = (doc.file_name or "file").lower()
    mime = doc.mime_type or ""
    cap = cap or DEFAULT_DOC
    if mime == "application/pdf" or name.endswith(".pdf"):
        data = await _download(doc)
        parts = [ai.file_part("application/pdf", data), ai.text_part(cap)]
    elif mime.startswith("image/"):
        data = await _download(doc)
        parts = [ai.file_part(mime, data), ai.text_part(cap)]
    elif mime.startswith("text/") or name.endswith(TEXT_EXT):
        data = await _download(doc)
        body = data.decode("utf-8", "replace")[:60000]
        parts = [ai.text_part(f"{cap}\n\nFile name: {doc.file_name}\n```\n{body}\n```")]
    else:
        await _send(update, context, tr(u, "file_bad"))
        return
    await respond(update, context, u, parts, f"[File: {doc.file_name}] {cap}"[:1000])


# ---------------- commands ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    if not u.get("lang"):
        await ask_language(update, context)
        return
    await _send(update, context, tr(u, "welcome", name=update.effective_user.first_name or ""))


async def language_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if not u.get("banned"):
        await ask_language(update, context)


async def help_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    await _send(update, context, tr(u, "help"))


async def about_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if not u.get("banned"):
        await _send(update, context, tr(u, "about"))


async def new_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    await db.clear_history(update.effective_chat.id)
    context.chat_data.pop("last", None)
    await _send(update, context, tr(u, "new_chat"))


async def persona_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    await _send(
        update, context, tr(u, "persona_title", p=persona_label(u)), None,
        persona_keyboard(u.get("persona", "assistant")),
    )


async def setpersona_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    text = " ".join(context.args).strip() or reply_text_of(update)
    if not text:
        await _send(update, context, tr(u, "custom_hint"))
        return
    await db.set_user(update.effective_user.id, persona="custom", custom=text[:1500])
    await _send(update, context, tr(u, "custom_saved"))


async def model_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    cur = u.get("model") if u.get("model") in config.MODELS else (config.MODELS[0] if config.MODELS else "-")
    rows = [[btn(("✅ " if m == cur else "") + m, f"model:{i}")] for i, m in enumerate(config.MODELS)]
    await _send(update, context, tr(u, "model_title", m=cur), None, InlineKeyboardMarkup(rows) if rows else None)


async def websearch_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    new = not u.get("search")
    await db.set_user(update.effective_user.id, search=new)
    await _send(update, context, tr(u, "websearch_on" if new else "websearch_off"))


async def me_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    used = await db.get_usage(update.effective_user.id)
    model = u.get("model") if u.get("model") in config.MODELS else (config.MODELS[0] if config.MODELS else "-")
    await _send(
        update, context,
        tr(
            u, "me",
            lang=config.LANGS.get(u["lang"], "-"),
            persona=persona_label(u),
            model=model,
            search="ON" if u.get("search") else "OFF",
            used=used,
            limit=config.DAILY_LIMIT,
            total=u.get("msgs", 0),
        ),
    )


async def ask_cmd(update, context):
    text = " ".join(context.args).strip() or reply_text_of(update)
    if not text:
        u = await db.get_user(update.effective_user)
        u["lang"] = u.get("lang") or "hg"
        await _send(update, context, tr(u, "need_text", usage="/ask <sawal>"))
        return
    await chat_flow(update, context, text, force=True)


async def search_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    text = " ".join(context.args).strip() or reply_text_of(update)
    if not text:
        await _send(update, context, tr(u, "need_text", usage="/search <sawal>"))
        return
    await respond(
        update, context, u, [ai.text_part(text)], f"[web search] {text}"[:1000],
        search=True,
        extra="Use live web search results to answer with current, accurate information.",
    )


def make_tool(cmd):
    spec = config.TOOLS[cmd]

    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
        u = await db.get_user(update.effective_user)
        if u.get("banned"):
            return
        u["lang"] = u.get("lang") or "hg"
        text = " ".join(context.args).strip() or reply_text_of(update)
        if not text:
            await _send(update, context, tr(u, "need_text", usage=spec["usage"]))
            return
        await respond(
            update, context, u, [ai.text_part(f"{spec['prompt']}\n\n{text}")],
            f"/{cmd} {text}"[:600],
            temp=spec["temp"],
            extra="Do the task directly without asking clarifying questions.",
        )

    return handler


async def translate_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    args = context.args
    rt = reply_text_of(update)
    if args and len(args) > 1:
        target, text = args[0], " ".join(args[1:])
    elif args and rt:
        target, text = args[0], rt
    elif not args and rt:
        target, text = config.LANG_FOR_TRANSLATE[u["lang"]], rt
    else:
        await _send(update, context, tr(u, "need_text", usage="/translate hindi Good morning"))
        return
    prompt = f"Translate the following text into {target}. Output only the translation, nothing else.\n\n{text}"
    await respond(
        update, context, u, [ai.text_part(prompt)], f"/translate {target}: {text}"[:600],
        temp=0.2, extra="Output only the translated text.",
    )


async def imagine_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    prompt = " ".join(context.args).strip() or reply_text_of(update)
    if not prompt:
        await _send(update, context, tr(u, "need_text", usage="/imagine a cat astronaut on the moon"))
        return
    if not await gate(update, context, u):
        return
    chat = update.effective_chat
    wait = await _send(update, context, tr(u, "imagine_wait"))
    typing = asyncio.create_task(_typing(context.bot, chat.id, ChatAction.UPLOAD_PHOTO))
    try:
        try:
            en = await ai.generate(
                "Rewrite the user's idea as one detailed English prompt for an image generator "
                "(max 60 words, describe subject, style, lighting). Output only the prompt.",
                [], [ai.text_part(prompt)], temperature=0.7, max_tokens=200,
            )
        except ai.AIError:
            en = prompt
        url = (
            "https://image.pollinations.ai/prompt/" + quote(en[:500], safe="")
            + f"?width=1024&height=1024&nologo=true&seed={random.randint(1, 10**6)}"
        )
        r = await ai.client().get(url, timeout=120, follow_redirects=True)
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
            raise RuntimeError(f"image service returned {r.status_code}")
        await _send_media(update, context, "photo", photo=r.content, caption=prompt[:200])
    except Exception as e:  # noqa: BLE001
        log.warning("imagine failed: %s", e)
        await _send(update, context, tr(u, "imagine_fail"))
    finally:
        typing.cancel()
        try:
            await wait.delete()
        except Exception:  # noqa: BLE001
            pass


def _tts_blocking(text, lang, tld):
    from gtts import gTTS

    buf = io.BytesIO()
    gTTS(text=text, lang=lang, tld=tld).write_to_fp(buf)
    buf.seek(0)
    return buf


async def speak_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    text = " ".join(context.args).strip() or reply_text_of(update)
    if not text:  # speak the last AI answer
        hist = await db.get_history(update.effective_chat.id)
        last = [h["t"] for h in hist if h.get("r") == "model"]
        text = re.sub(r"[*_`#>~]", "", last[-1]) if last else ""
    if not text:
        await _send(update, context, tr(u, "need_text", usage="/speak Namaste dost"))
        return
    if not await gate(update, context, u, cost=False):
        return
    lang = "hi" if u["lang"] == "hi" else "en"
    typing = asyncio.create_task(_typing(context.bot, update.effective_chat.id, ChatAction.RECORD_VOICE))
    try:
        buf = await asyncio.get_running_loop().run_in_executor(
            None, _tts_blocking, text[:1000], lang, "co.in"
        )
        await _send_media(update, context, "audio", audio=buf, filename="speech.mp3", title="Voice")
    except Exception as e:  # noqa: BLE001
        log.warning("speak failed: %s", e)
        await _send(update, context, tr(u, "speak_fail"))
    finally:
        typing.cancel()


async def export_cmd(update, context):
    u = await db.get_user(update.effective_user)
    if u.get("banned"):
        return
    u["lang"] = u.get("lang") or "hg"
    hist = await db.get_history(update.effective_chat.id)
    if not hist:
        await _send(update, context, tr(u, "no_history"))
        return
    lines = [f"{'You' if h['r'] == 'user' else config.BOT_NAME}: {h['t']}\n" for h in hist]
    data = "\n".join(lines).encode("utf-8")
    await _send_media(update, context, "document", document=data, filename="chat_history.txt")


# ---------------- admin ----------------
async def admin_stats(update, context):
    if not is_admin(update):
        return
    s = await db.stats()
    await update.effective_message.reply_text(
        f"👥 Users: {s['users']}\n💬 Messages: {s['messages']}\n🚫 Banned: {s['banned']}\n🗄 Storage: {s['db']}"
    )


async def broadcast_cmd(update, context):
    if not is_admin(update):
        return
    text = " ".join(context.args).strip() or reply_text_of(update)
    if not text:
        await update.effective_message.reply_text("Usage: /broadcast <message>")
        return
    ids = await db.all_user_ids()
    ok = fail = 0
    for uid in ids:
        try:
            await context.bot.send_message(uid, text)
            ok += 1
        except Exception:  # noqa: BLE001
            fail += 1
        await asyncio.sleep(0.06)
    await update.effective_message.reply_text(f"✅ Sent: {ok} | ❌ Failed: {fail}")


async def _ban(update, context, flag):
    if not is_admin(update):
        return
    try:
        uid = int(context.args[0])
    except (IndexError, ValueError):
        await update.effective_message.reply_text("Usage: /ban <user_id>  or  /unban <user_id>")
        return
    await db.set_user(uid, banned=flag)
    await update.effective_message.reply_text(("🚫 Banned " if flag else "✅ Unbanned ") + str(uid))


async def ban_cmd(update, context):
    await _ban(update, context, True)


async def unban_cmd(update, context):
    await _ban(update, context, False)


# ---------------- buttons ----------------
async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    data = q.data or ""
    u = await db.get_user(q.from_user)
    if u.get("banned"):
        await q.answer()
        return
    chat_id = q.message.chat_id

    if data.startswith("lang:"):
        code = data[5:]
        if code not in config.LANGS:
            await q.answer()
            return
        await db.set_user(q.from_user.id, lang=code)
        u["lang"] = code
        await q.answer()
        try:
            await q.edit_message_text(tr(u, "lang_set"))
        except BadRequest:
            pass
        await context.bot.send_message(chat_id, tr(u, "welcome", name=q.from_user.first_name or ""))

    elif data.startswith("persona:"):
        key = data[8:]
        await q.answer()
        if key == "custom":
            await context.bot.send_message(chat_id, tr(u, "custom_hint"))
        elif key in config.PERSONAS:
            await db.set_user(q.from_user.id, persona=key)
            u["persona"] = key
            try:
                await q.edit_message_text(tr(u, "persona_set", p=config.PERSONAS[key]["label"]))
            except BadRequest:
                pass

    elif data.startswith("model:"):
        await q.answer()
        try:
            name = config.MODELS[int(data[6:])]
        except (ValueError, IndexError):
            return
        await db.set_user(q.from_user.id, model=name)
        try:
            await q.edit_message_text(tr(u, "model_set", m=name))
        except BadRequest:
            pass

    elif data == "rg":
        last = context.chat_data.get("last")
        if not last or last.get("mid") != q.message.message_id:
            await q.answer(tr(u, "regen_na"), show_alert=True)
            return
        await q.answer()
        try:
            await q.edit_message_reply_markup(reply_markup=None)
        except BadRequest:
            pass
        u["lang"] = u.get("lang") or "hg"
        await db.pop_history(chat_id, 2)
        await respond(
            update, context, u, [ai.text_part(last["text"])], last["hist"],
            regen={"text": last["text"], "hist": last["hist"]},
        )
    else:
        await q.answer()


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    if isinstance(context.error, Conflict):
        log.warning("Conflict: another bot instance is running (normal during redeploy).")
        return
    log.error("Unhandled error", exc_info=context.error)


async def post_init(app: Application):
    await db.init_db()
    await app.bot.set_my_commands(
        [
            BotCommand("start", "Start the bot"),
            BotCommand("help", "All commands"),
            BotCommand("new", "New chat (clear memory)"),
            BotCommand("language", "Change language"),
            BotCommand("persona", "Change style / persona"),
            BotCommand("model", "Switch AI model"),
            BotCommand("websearch", "Web search on/off"),
            BotCommand("search", "Live web search"),
            BotCommand("imagine", "Create an AI image"),
            BotCommand("speak", "Text to speech"),
            BotCommand("translate", "Translate text"),
            BotCommand("summarize", "Summarize text"),
            BotCommand("explain", "Explain simply"),
            BotCommand("code", "Write code"),
            BotCommand("fix", "Fix code/text"),
            BotCommand("rewrite", "Rewrite text"),
            BotCommand("email", "Write an email"),
            BotCommand("ideas", "Get ideas"),
            BotCommand("quiz", "Make a quiz"),
            BotCommand("poem", "Write a poem"),
            BotCommand("export", "Export chat history"),
            BotCommand("me", "My settings & usage"),
            BotCommand("about", "About the bot"),
        ]
    )


async def post_shutdown(app: Application):
    await ai.close()


def main():
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN environment variable is missing.")
    if not config.GEMINI_KEYS:
        log.warning("GEMINI_API_KEY is missing - AI replies will fail until you add it.")

    keep_alive()  # web server for Render + UptimeRobot

    app = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .concurrent_updates(True)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    simple = {
        "start": start, "help": help_cmd, "about": about_cmd, "new": new_cmd,
        "language": language_cmd, "persona": persona_cmd, "setpersona": setpersona_cmd,
        "model": model_cmd, "websearch": websearch_cmd, "search": search_cmd,
        "ask": ask_cmd, "translate": translate_cmd, "imagine": imagine_cmd,
        "speak": speak_cmd, "export": export_cmd, "me": me_cmd,
        "stats": admin_stats, "broadcast": broadcast_cmd, "ban": ban_cmd, "unban": unban_cmd,
    }
    for name, fn in simple.items():
        app.add_handler(CommandHandler(name, fn))
    for name in config.TOOLS:
        app.add_handler(CommandHandler(name, make_tool(name)))

    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(on_error)

    log.info("Bot starting...")
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
