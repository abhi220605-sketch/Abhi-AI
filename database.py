"""MongoDB (Atlas free M0) storage with an in-memory fallback.

If MONGO_URI is missing or Mongo is down the bot still works, but settings and
history are lost on restart (Render free disk is ephemeral).
"""
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import config

try:
    from motor.motor_asyncio import AsyncIOMotorClient
    from pymongo import ReturnDocument
except ImportError:  # pragma: no cover
    AsyncIOMotorClient = None
    ReturnDocument = None

log = logging.getLogger(__name__)

_db = None
_users, _hist, _usage = {}, {}, {}

DEFAULTS = {
    "lang": None,
    "persona": "assistant",
    "custom": "",
    "model": None,
    "search": False,
    "banned": False,
    "msgs": 0,
}


def _now():
    return datetime.now(timezone.utc)


def _today():
    return datetime.now(ZoneInfo(config.TZ_NAME)).strftime("%Y-%m-%d")


async def init_db():
    """Call inside the running event loop (post_init)."""
    global _db
    if not config.MONGO_URI or AsyncIOMotorClient is None:
        log.warning("MONGO_URI not set - using in-memory storage (data lost on restart).")
        return
    client = AsyncIOMotorClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)
    _db = client[config.MONGO_DB]
    try:
        await _db.usage.create_index("ts", expireAfterSeconds=3 * 86400)
    except Exception as e:  # noqa: BLE001
        log.warning("index creation failed: %s", e)
    log.info("MongoDB client ready.")


# ---------------- users ----------------
async def get_user(tg) -> dict:
    if _db is not None:
        try:
            return await _db.users.find_one_and_update(
                {"_id": tg.id},
                {
                    "$set": {"name": tg.full_name, "username": tg.username, "last_seen": _now()},
                    "$setOnInsert": {**DEFAULTS, "created": _now()},
                },
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
        except Exception as e:  # noqa: BLE001
            log.warning("get_user failed: %s", e)
    u = _users.setdefault(tg.id, {"_id": tg.id, **DEFAULTS})
    u["name"] = tg.full_name
    return u


async def set_user(uid: int, **fields):
    if _db is not None:
        try:
            await _db.users.update_one({"_id": uid}, {"$set": fields})
            return
        except Exception as e:  # noqa: BLE001
            log.warning("set_user failed: %s", e)
    if uid in _users:
        _users[uid].update(fields)


async def bump_msgs(uid: int):
    if _db is not None:
        try:
            await _db.users.update_one({"_id": uid}, {"$inc": {"msgs": 1}})
            return
        except Exception as e:  # noqa: BLE001
            log.warning("bump_msgs failed: %s", e)
    if uid in _users:
        _users[uid]["msgs"] = _users[uid].get("msgs", 0) + 1


async def all_user_ids():
    if _db is not None:
        try:
            return [d["_id"] async for d in _db.users.find({"banned": {"$ne": True}}, {"_id": 1})]
        except Exception as e:  # noqa: BLE001
            log.warning("all_user_ids failed: %s", e)
    return [i for i, u in _users.items() if not u.get("banned")]


async def stats():
    if _db is not None:
        try:
            total = await _db.users.count_documents({})
            agg = await _db.users.aggregate(
                [{"$group": {"_id": None, "m": {"$sum": "$msgs"}}}]
            ).to_list(1)
            banned = await _db.users.count_documents({"banned": True})
            return {"users": total, "messages": agg[0]["m"] if agg else 0, "banned": banned, "db": "mongo"}
        except Exception as e:  # noqa: BLE001
            log.warning("stats failed: %s", e)
    return {
        "users": len(_users),
        "messages": sum(u.get("msgs", 0) for u in _users.values()),
        "banned": sum(1 for u in _users.values() if u.get("banned")),
        "db": "memory",
    }


# ---------------- history ----------------
async def get_history(key: int):
    if _db is not None:
        try:
            d = await _db.chats.find_one({"_id": key})
            return (d or {}).get("h", [])
        except Exception as e:  # noqa: BLE001
            log.warning("get_history failed: %s", e)
    return list(_hist.get(key, []))


async def add_history(key: int, items):
    items = [{"r": i["r"], "t": i["t"][:4000]} for i in items]
    if _db is not None:
        try:
            await _db.chats.update_one(
                {"_id": key},
                {"$push": {"h": {"$each": items, "$slice": -config.HISTORY_LIMIT}}},
                upsert=True,
            )
            return
        except Exception as e:  # noqa: BLE001
            log.warning("add_history failed: %s", e)
    h = _hist.setdefault(key, [])
    h.extend(items)
    del h[: -config.HISTORY_LIMIT]


async def pop_history(key: int, n: int = 2):
    if _db is not None:
        try:
            for _ in range(n):
                await _db.chats.update_one({"_id": key}, {"$pop": {"h": 1}})
            return
        except Exception as e:  # noqa: BLE001
            log.warning("pop_history failed: %s", e)
    h = _hist.get(key)
    if h:
        del h[-n:]


async def clear_history(key: int):
    if _db is not None:
        try:
            await _db.chats.delete_one({"_id": key})
            return
        except Exception as e:  # noqa: BLE001
            log.warning("clear_history failed: %s", e)
    _hist.pop(key, None)


# ---------------- daily usage ----------------
async def bump_usage(uid: int, limit: int):
    """Returns (allowed, used_today). limit <= 0 means unlimited."""
    day = _today()
    k = f"{uid}:{day}"
    n = None
    if _db is not None:
        try:
            d = await _db.usage.find_one_and_update(
                {"_id": k},
                {"$inc": {"n": 1}, "$setOnInsert": {"ts": _now()}},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            n = d["n"]
        except Exception as e:  # noqa: BLE001
            log.warning("bump_usage failed: %s", e)
    if n is None:
        for old in [x for x in _usage if not x.endswith(day)]:
            _usage.pop(old, None)
        n = _usage[k] = _usage.get(k, 0) + 1
    return (limit <= 0 or n <= limit), n


async def get_usage(uid: int) -> int:
    k = f"{uid}:{_today()}"
    if _db is not None:
        try:
            d = await _db.usage.find_one({"_id": k})
            return (d or {}).get("n", 0)
        except Exception as e:  # noqa: BLE001
            log.warning("get_usage failed: %s", e)
    return _usage.get(k, 0)
