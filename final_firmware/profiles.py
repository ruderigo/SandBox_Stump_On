# Registered profiles: a nick and a password, for visitors without a
# FireFly. Logged in from any browser, a profile carries its nick (no one
# else can take it), its credits and its private messages. Shared by the
# Stumps of a chain (rrc_mesh sends the records over the chain link only,
# never the radio). Nothing here opens hybrid's other rooms: those take a
# FireFly's /auth.
#
# A record, by lower-case nick (version 2, 1.0.0-beta.144):
#   {"nick": "Rod", "id": "<8 hex, made at registration>", "v": 2,
#    "salt": hex, "hash": hex, "pv": <password version>, "by": <Stump>,
#    "lk": <the person's identity, locked in their browser (base64), or "">,
#    "pub": <its public key, 128 hex, or "">,
#    "c": {<Stump>: [earned, spent]},   credits, one counter per Stump
#    "del": <0, or the password version it was deleted at>}
#
# The password never reaches the Stump (Rodrigo, 22 Dec; the E4 design):
# the browser derives from it a login value, the only thing sent, and an
# unlock value it keeps, which locks the person's identity ("lk"). The
# Stump hashes the login value as it hashed passwords, and keeps "lk"
# without being able to open it. Records from before (version 1, a hash
# of the typed password) are dropped and refused: a fresh start.
# Merging two copies is conflict-free: the higher password version wins
# (then the Stump id, for a tie); each Stump's credit counters only grow,
# so each pair is the larger of the two; a balance is every Stump's
# earned minus every Stump's spent. Two people who register the same nick
# on two Stumps before they've synced: the smaller id keeps the nick, the
# other is renamed "nick-xxxx" (its password and credits kept).
#
# Login values: salted, sha256 repeated ROUNDS times, never stored as sent.
# Wrong-password lockouts are guard.py's (by network address).

import os
import time

try:
    import ujson as json
except ImportError:
    import json
try:
    import uhashlib as hashlib
except ImportError:
    import hashlib
try:
    import ubinascii as binascii
except ImportError:
    import binascii

ROUNDS = 2000
VERSION = 2
PW_MIN, PW_MAX = 6, 64    # the password's rule, checked in the browser (it never comes here)
LOGIN_HEX = 64            # a login value: 32 bytes, hex
LOCKED_MAX = 200          # a locked identity, base64 (about 124)
NICK_MAX = 16       # rrc.MAX_NICK_LEN
MAX_PROFILES = 2000
MAX_SESSIONS = 400
FILE_NAME = "profiles.json"

_db = None          # {"me": <this Stump's id>, "p": {key: record}, "s": {token: key}, "seq": n}
_path = None


def _rand_hex(n):
    try:
        return binascii.hexlify(os.urandom(n)).decode()
    except Exception:
        import random
        return "".join("%02x" % random.getrandbits(8) for _ in range(n))


def _file():
    if _path:
        return _path
    import store
    return store.data_path(FILE_NAME)


def _load():
    global _db
    if _db is not None:
        return _db
    db = None
    try:
        with open(_file()) as f:
            db = json.load(f)
    except (OSError, ValueError):
        db = None
    if not isinstance(db, dict) or "p" not in db:
        db = {"me": _rand_hex(4), "p": {}, "s": {}, "seq": 0}
    db.setdefault("s", {})
    db.setdefault("seq", 0)
    db.setdefault("me", _rand_hex(4))
    old = [k for k, r in db["p"].items() if not isinstance(r, dict) or r.get("v") != VERSION]
    _db = db
    if old:
        # The fresh start (Rodrigo, 22 Dec): their nicks are free again.
        for k in old:
            del db["p"][k]
        db["s"] = {t: s for t, s in db["s"].items() if s[0] in db["p"]}
        print("[profiles] %d profile(s) from before 1.0.0-beta.144 removed: a fresh start" % len(old))
        _save()
    return db


def _save():
    db = _load()
    import store
    return store.save_json(_file(), db, "profiles")


def reset(path=None):
    """Tests: start over (optionally with another file)."""
    global _db, _path
    _db, _path = None, path


def me():
    return _load()["me"]


def _touch(rec):
    db = _load()
    db["seq"] += 1
    rec["_s"] = db["seq"]


# -- passwords ----------------------------------------------------------------

def _digest(salt, password):
    pw = password.encode() if isinstance(password, str) else password
    h = binascii.unhexlify(salt) + pw
    for _ in range(ROUNDS):
        h = hashlib.sha256(h + pw).digest()
    return binascii.hexlify(h).decode()


def _same(a, b):
    if len(a) != len(b):
        return False
    r = 0
    for x, y in zip(a, b):
        r |= ord(x) ^ ord(y)
    return r == 0


def _set_password(rec, password, digested=None):
    if digested:                     # (salt, hash) worked out by prepare(), not blocking
        rec["salt"], rec["hash"] = digested
    else:
        rec["salt"] = _rand_hex(8)
        rec["hash"] = _digest(rec["salt"], password)


# The same hashing, a turn given to everyone else every YIELD_EVERY rounds:
# ROUNDS of sha256 is a long while on the CAM, and the Stump served nobody
# meanwhile. Same result, same strength.
YIELD_EVERY = 250


async def _digest_async(salt, password):
    try:
        import uasyncio as asyncio
    except ImportError:
        import asyncio
    pw = password.encode() if isinstance(password, str) else password
    h = binascii.unhexlify(salt) + pw
    for i in range(ROUNDS):
        h = hashlib.sha256(h + pw).digest()
        if i % YIELD_EVERY == YIELD_EVERY - 1:
            await asyncio.sleep(0)
    return binascii.hexlify(h).decode()


async def check_async(nick, password):
    """check(), without holding up the Stump while it hashes."""
    rec = get(nick)
    if rec is None or not isinstance(password, str):
        await _digest_async("00", password or "")      # the same time either way
        return False
    return _same(await _digest_async(rec["salt"], password), rec["hash"])


async def prepare(password):
    """(salt, hash) for a new password, without holding up the Stump: give
    it to register() or set_password() as digested=."""
    salt = _rand_hex(8)
    return salt, await _digest_async(salt, password if isinstance(password, str) else "")


def valid_password(password):
    """A login value the browser derived: 64 hex. (The name stays: it's what
    a password is to the Stump now.)"""
    return isinstance(password, str) and len(password) == LOGIN_HEX and all(c in "0123456789abcdef" for c in password)


_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="


def valid_locked(lk):
    return isinstance(lk, str) and len(lk) <= LOCKED_MAX and all(c in _B64 for c in lk)


def valid_pub(pub):
    return isinstance(pub, str) and (pub == "" or (len(pub) == 128 and all(c in "0123456789abcdef" for c in pub)))


# -- the records ----------------------------------------------------------------

def key(nick):
    return (nick or "").strip().lower()


def get(nick):
    rec = _load()["p"].get(key(nick))
    return rec if rec and not deleted(rec) else None


def deleted(rec):
    return rec.get("del", 0) > 0 and rec.get("del", 0) >= rec.get("pv", 0)


def is_registered(nick):
    return get(nick) is not None


def all_profiles():
    return sorted((r for r in _load()["p"].values() if not deleted(r)), key=lambda r: r["nick"].lower())


def balance(nick):
    rec = get(nick)
    if rec is None:
        return 0
    return sum(e for e, s in rec["c"].values()) - sum(s for e, s in rec["c"].values())


def add_credits(nick, amount):
    """Credits earned (amount > 0) or spent (< 0) here. Returns the
    balance."""
    rec = get(nick)
    if rec is None or amount == 0:
        return balance(nick)
    c = rec["c"].setdefault(me(), [0, 0])
    if amount > 0:
        c[0] += amount
    else:
        c[1] += -amount
    _touch(rec)
    _save()
    return balance(nick)


def register(nick, password, credits=0, digested=None, locked="", pub=""):
    """A new profile: its login value, and the identity locked in the
    browser with its public key. Returns (record, None) or (None, reason):
    "taken", "nick", "password", "full"."""
    k = key(nick)
    try:
        import rrc
        ok = rrc.clean_nick(nick.strip()) == nick.strip()
    except ImportError:
        ok = True
    if not k or len(nick.strip()) > NICK_MAX or not ok or k.startswith(("guest-", "firefly-", "mesh-")):
        return None, "nick"
    if not valid_password(password) or not valid_locked(locked) or not valid_pub(pub):
        return None, "password"
    db = _load()
    old = db["p"].get(k)
    if old is not None and not deleted(old):
        return None, "taken"
    if len([r for r in db["p"].values() if not deleted(r)]) >= MAX_PROFILES:
        return None, "full"
    rec = {"nick": nick.strip(), "id": _rand_hex(4), "v": VERSION, "pv": 1, "by": me(), "c": {}, "del": 0,
           "lk": locked, "pub": pub}
    _set_password(rec, password, digested)
    if credits:
        rec["c"][me()] = [credits, 0] if credits > 0 else [0, -credits]
    db["p"][k] = rec
    _touch(rec)
    _save()
    return rec, None


def check(nick, password):
    """The right password for this nick? (The lockout is the caller's.)"""
    rec = get(nick)
    if rec is None or not isinstance(password, str):
        _digest("00", password or "")       # the same time either way
        return False
    return _same(_digest(rec["salt"], password), rec["hash"])


def set_password(nick, password, digested=None, locked="", pub=None):
    """A new login value. The person: their identity locked again under the
    new password (locked=, pub kept). The admin's reset: no locked identity
    (the default) -- the next login makes a new one. True if done."""
    rec = get(nick)
    if rec is None or not valid_password(password) or not valid_locked(locked):
        return False
    if pub is not None and not valid_pub(pub):
        return False
    _set_password(rec, password, digested)
    rec["lk"] = locked
    if pub is not None or not locked:
        rec["pub"] = pub if pub is not None else ""
    rec["pv"] = rec.get("pv", 1) + 1
    rec["by"] = me()
    _touch(rec)
    end_sessions(nick)
    _save()
    return True


def set_identity(nick, locked, pub):
    """A profile without an identity (after the admin's reset) gets the one
    its browser just made, locked. True if done."""
    rec = get(nick)
    if rec is None or not locked or not valid_locked(locked) or not pub or not valid_pub(pub):
        return False
    rec["lk"], rec["pub"] = locked, pub
    rec["pv"] = rec.get("pv", 1) + 1
    rec["by"] = me()
    _touch(rec)
    _save()
    return True


def delete(nick):
    """The admin removes a profile (on every Stump of the chain)."""
    rec = get(nick)
    if rec is None:
        return False
    rec["del"] = rec.get("pv", 1)
    rec["by"] = me()
    _touch(rec)
    end_sessions(nick)
    _save()
    return True


# -- sessions (this Stump only) -----------------------------------------------

def start_session(nick):
    db = _load()
    tok = "s" + _rand_hex(12)
    db["s"][tok] = [key(nick), int(time.time())]
    if len(db["s"]) > MAX_SESSIONS:
        oldest = sorted(db["s"].items(), key=lambda kv: kv[1][1])[: len(db["s"]) - MAX_SESSIONS]
        for t, _ in oldest:
            del db["s"][t]
    _save()
    return tok


def session_nick(tok):
    """The profile a session cookie is logged into, or None."""
    if not tok:
        return None
    s = _load()["s"].get(tok)
    if not s:
        return None
    rec = get(s[0])
    return rec["nick"] if rec else None


def end_session(tok):
    db = _load()
    if db["s"].pop(tok, None) is not None:
        _save()


def end_sessions(nick):
    db = _load()
    k = key(nick)
    for t in [t for t, s in db["s"].items() if s[0] == k]:
        del db["s"][t]


# -- the chain: what changed, and merging what another Stump sent -------------

def changed_since(seq, limit=10):
    """Records changed here after `seq` (oldest first), and the seq to
    ask from next time."""
    recs = sorted((r for r in _load()["p"].values() if r.get("_s", 0) > seq), key=lambda r: r["_s"])[:limit]
    out = [{k: v for k, v in r.items() if k != "_s"} for r in recs]
    return out, (recs[-1]["_s"] if recs else seq)


def seq():
    return _load()["seq"]


def _wins(a, b):
    """Does a's password (and deletion) win over b's?"""
    return (a.get("pv", 0), a.get("del", 0), a.get("by", "")) > (b.get("pv", 0), b.get("del", 0), b.get("by", ""))


_NICK_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_[]{}\\^`|"


def _clean(r):
    """A record from another Stump, checked field by field (it's shown in
    pages and the chat): None if anything's off."""
    try:
        nick = str(r["nick"])
        if not nick or len(nick) > NICK_MAX + 5 or any(ch not in _NICK_CHARS for ch in nick):
            return None
        if r.get("v") != VERSION:
            return None                 # from before the fresh start (an older Stump of the chain)
        lk, pub = str(r.get("lk") or ""), str(r.get("pub") or "")
        if not valid_locked(lk) or not valid_pub(pub):
            return None
        c = {str(k): [int(v[0]), int(v[1])] for k, v in (r.get("c") or {}).items()}
        return {"nick": nick, "id": str(r["id"])[:16], "v": VERSION, "salt": str(r["salt"]),
                "hash": str(r["hash"]), "pv": int(r.get("pv", 1)), "by": str(r.get("by", "")),
                "lk": lk, "pub": pub, "c": c, "del": int(r.get("del", 0))}
    except (KeyError, TypeError, ValueError, IndexError):
        return None


def _sig(r):
    return (r["nick"], r["salt"], r["hash"], r.get("pv", 0), r.get("by", ""), r.get("del", 0),
            r.get("lk", ""), r.get("pub", ""), tuple(sorted((k, v[0], v[1]) for k, v in r["c"].items())))


def merge(records):
    """Takes in records from another Stump of the chain. Returns how many
    changed here (those go on to the other Stumps)."""
    db = _load()
    changed = 0
    for raw in records or ():
        r = _clean(raw if isinstance(raw, dict) else {})
        if r is None:
            continue
        k = key(r["nick"])
        mine = db["p"].get(k)
        if mine is None:
            db["p"][k] = r
            _touch(r)
            changed += 1
            continue
        if mine["id"] != r["id"]:
            # The same nick registered twice before the Stumps synced. A
            # deleted one gives way; else the smaller id keeps the nick.
            if deleted(mine) and not deleted(r):
                db["p"][k] = r
                _touch(r)
                changed += 1
                continue
            if deleted(r) or mine["id"] < r["id"]:
                loser = r
            else:
                loser, db["p"][k] = mine, r
                _touch(r)
                end_sessions(mine["nick"])
            loser["nick"] = loser["nick"] + "-" + loser["id"][:4]
            lk = key(loser["nick"])
            if lk not in db["p"]:
                db["p"][lk] = loser
                _touch(loser)
            changed += 1
            continue
        before = _sig(mine)
        if _wins(r, mine):
            for f in ("nick", "salt", "hash", "pv", "by", "del", "lk", "pub"):
                mine[f] = r[f]
            if deleted(mine):
                end_sessions(mine["nick"])
        for origin, (e, s) in r["c"].items():
            cur = mine["c"].get(origin, [0, 0])
            mine["c"][origin] = [max(cur[0], e), max(cur[1], s)]
        if _sig(mine) != before:
            _touch(mine)
            changed += 1
    if changed:
        _save()
    return changed
