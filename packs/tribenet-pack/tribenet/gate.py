# TribeNet's gate: the members, the gatekeepers and the one-time codes
# (claude/tribenet-one-page.md; Rodrigo, 1 Jan 2027). What someone in the
# lobby may see and do is the core's (frontier.py), which asks here who is
# who.
#
# Someone is held by an identity, never by a name: "h:<LXMF address>" (a
# FireFly, Sideband, NomadNet: proven by every message, or by /auth on
# Wi-Fi), or "p:<profile>" with that profile's own id (so the same name,
# registered again by someone else, isn't a member). A browser guest is
# "c:<their visit>": a code can wait for them, but it takes a profile to
# be a member.
#
# A code is tied to the person it was sent to: anyone else's use of it is a
# wrong code. It lasts the time the gatekeeper chose, counted while the
# Stump runs (kept over a restart; off, it doesn't count), and works once.

import os

import frontier
import rrc
import steady
import store

MAX_MEMBERS = 2000
MAX_CODES = 64
DEFAULT_S = 86400
MIN_S, MAX_S = 300, 7 * 86400
SAVE_S = 600
LETTERS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"      # 32: no 0 or O, no 1 or I
FILE_NAME = "tribenet.json"

_db = [None]             # (and "k", "v", "o", "st": tribe.py's) {"m": {key: {"n": name, "by", "id", "g": gatekeeper, "a": admin}}, "c": {key: {...}}}
_saved = [0]
_path = [None]


def _file():
    return _path[0] or store.data_path(FILE_NAME)


def load():
    if _db[0] is None:
        d = store.load_json(_file())
        if not isinstance(d, dict) or not isinstance(d.get("m"), dict):
            d = {"m": {}, "c": {}}
        if not isinstance(d.get("c"), dict):
            d["c"] = {}
        now = steady.s()
        for c in d["c"].values():
            c["at"] = now
        _db[0] = d
    return _db[0]


def save():
    d, now = load(), steady.s()
    for c in d["c"].values():
        c["left"], c["at"] = left(c), now
    _saved[0] = now
    ok = store.save_json(_file(), d, "tribenet")
    HOOK[0]()
    return ok


HOOK = [lambda: None]    # tribe.py: something changed here, for the other Stumps


def reset(path=None):
    """Tests: start over."""
    _db[0], _path[0], _saved[0] = None, path, 0


def forget():
    """The tribe is left: nobody is a member of anything."""
    _db[0] = {"m": {}, "c": {}}
    try:
        os.remove(_file())
        return True
    except OSError:
        return store.save_json(_file(), _db[0], "tribenet")


# -- who someone is ---------------------------------------------------------------

def keys(cid):
    """The identities this person has shown, the surest first."""
    s = str(cid or "")
    if s[:1] == "@":
        k = far_key(s)
        return [k] if k else []
    if rrc._is_lxmf(s):
        try:
            import rrc_mesh
            if rrc_mesh.unproved(s):
                return []
        except ImportError:
            pass
        return ["h:" + s]
    if s.startswith("p:"):
        return [s]
    lx = rrc.lxmf_of(s)
    if not lx:
        try:
            import plugins, rrc_mesh
            sid = plugins.service_lookup("identity")
            h = sid.verified_identity_for(s) if sid is not None else None
            lx = rrc_mesh.lxmf_address(h) if h else None
        except ImportError:
            pass
    return ["h:" + lx] if lx else ["c:" + s]


def _profile_id(key):
    import profiles
    rec = profiles.get(key[2:])
    return rec["id"] if rec else None


def entry(key):
    """A member's entry by key, or None."""
    e = load()["m"].get(key)
    if e is None or (key[:2] == "p:" and _profile_id(key) != e.get("id")):
        return None
    return e


def _entry_of(cid):
    for k in keys(cid):
        e = entry(k)
        if e is not None:
            return k, e
    return None, None


def name(key):
    """How a member shows: their name here now, else the one they came in with."""
    e = load()["m"].get(key) or {}
    if key[:2] == "p:":
        import profiles
        rec = profiles.get(key[2:])
        return rec["nick"] if rec else e.get("n") or key[2:]
    cid = here(key)
    return rrc.nick_of(cid) if cid else e.get("n") or key[2:10]


def here(key):
    """Their client id here now (or reachable), or None."""
    if key[:2] == "p:" or key[:2] == "c:":
        cid = key if key[:2] == "p:" else key[2:]
        return cid if cid in rrc._users else _far(key)
    h = key[2:]
    web = rrc.same_web(h)
    return web or (h if h in rrc._users else None) or _far(key) or (h if h in rrc._reachable else None)


def _far(key):
    """Their contact ("@<stump>:<name>") when they're at another Stump of the
    tribe, or None."""
    import rrc_mesh
    for cid, r in rrc_mesh._remote.items():
        if r.get("gone") or not frontier.tribe(r["h"]):
            continue
        if (r["nick"].lower() == key[2:]) if key[:2] == "p:" else (key[:2] == "h:" and r.get("ident") == key[2:10]):
            return cid
    return None


def far_key(cid):
    """Who a contact at another Stump of the tribe is: "p:<profile>", or a
    member's "h:<address>" (their Stump says its first 8), or None."""
    import profiles, rrc_mesh
    r = rrc_mesh._remote.get(cid)
    if r is None:
        return None
    if profiles.is_registered(r["nick"]):
        return "p:" + r["nick"].lower()
    if r.get("ident"):
        for k in load()["m"]:
            if k[:2] == "h:" and k[2:10] == r["ident"]:
                return k
    return None


# -- what the core asks (frontier.py) -----------------------------------------------

class Keeper:
    def member(self, cid):
        return _entry_of(cid)[1] is not None

    def gatekeeper(self, cid):
        e = _entry_of(cid)[1]
        return bool(e and e.get("g"))

    def gatekeepers(self):
        return sorted((name(k), here(k)) for k, e in load()["m"].items() if e.get("g") and entry(k))

    def stump(self, h):
        from . import tribe
        return tribe.proven(h)

    def far_key(self, cid):
        return far_key(cid)

    def tribe_id(self):
        from . import tribe
        return tribe.tribe_id()

    def changed(self):
        HOOK[0]()

    def event(self, kind, cid, *args):
        from . import tribe
        return tribe.event(kind, cid, *args)

    def mail(self, h, text):
        from . import tribe
        tribe.mail(h, text)

    def became(self, old, new):
        became(old, new)

    def banned(self, key):
        if load()["m"].pop(key, None) is not None or load()["c"].pop(key, None) is not None:
            save()

    def card(self, cid):
        return self.gatekeeper(cid)


# -- in and out -----------------------------------------------------------------------

def admit(key, by, gatekeeper=None, admin=False):
    """A member from now on. None if it can't be (a guest; full; unsaved)."""
    if key[:2] == "c:":
        return None
    m = load()["m"]
    e = entry(key)
    if e is None:
        if len(m) >= MAX_MEMBERS and key not in m:
            return None
        e = {"n": "", "by": by}
        if key[:2] == "p:":
            e["id"] = _profile_id(key)
            if e["id"] is None:
                return None
    e["n"] = name(key)
    if gatekeeper is not None:
        e["g"] = 1 if gatekeeper else 0
    if admin:
        e["a"] = 1
    was = m.get(key)
    m[key] = e
    code = load()["c"].pop(key, None)
    if not save():
        if was is None:
            del m[key]
        else:
            m[key] = was
        if code:
            load()["c"][key] = code
        return None
    cid = here(key)
    if cid:
        frontier.move(cid, frontier.lobbies() if was is None else ())
    return e


def may_put_out(key):
    """Not the admin, an op or another gatekeeper (the admin can)."""
    import mods
    e = entry(key) or {}
    return not (e.get("a") or e.get("g") or (mods._load()["roles"].get(key) or {}).get("op"))


def put_out(key):
    """Back to the lobby. Also an unused code, cancelled. True if they were in,
    or had one."""
    d = load()
    had = d["m"].pop(key, None), d["c"].pop(key, None)
    if had == (None, None):
        return False
    save()
    cid = here(key)
    if cid:
        frontier.move(cid)
    return True


# -- the codes -------------------------------------------------------------------------

def left(c):
    return max(0, c["left"] - (steady.s() - c["at"]))


def _live(key):
    c = load()["c"].get(key)
    if c is not None and left(c) <= 0:
        load()["c"].pop(key)
        return None
    return c


def codes():
    """{key: code}, those still good."""
    for k in list(load()["c"]):
        _live(k)
    return load()["c"]


def parse_time(s):
    """"30m", "6h", "3d" -> seconds, or None; "" -> a day."""
    s = str(s or "").strip().lower()
    if not s:
        return DEFAULT_S
    try:
        n = int(s[:-1])
    except ValueError:
        return None
    t = n * {"m": 60, "h": 3600, "d": 86400, "j": 86400}.get(s[-1], 0)
    return t if MIN_S <= t <= MAX_S else None


def make(cid, by, seconds):
    """A new code for this person (an earlier one is void): the code, or None:
    too many are out already."""
    k, c = keys(cid), codes()
    if not k:
        return None
    if k[0] not in c and len(c) >= MAX_CODES:
        return None
    raw = os.urandom(8)
    code = "".join(LETTERS[b & 31] for b in raw)
    code = code[:4] + "-" + code[4:]
    c[k[0]] = {"code": code, "left": seconds, "at": steady.s(), "by": by, "n": rrc.nick_of(cid) or "?"}
    return code if save() else None


def use(cid, text):
    """(what came of it, the code's entry): "in", "profile" (a guest: in once
    they have one), "full", or "no"."""
    import webtext
    typed = "".join(ch for ch in str(text).upper() if ch in LETTERS)
    for k in keys(cid):
        c = _live(k)
        if c is None or not webtext.same(typed, c["code"].replace("-", "")):
            continue
        if k[:2] == "c:":
            c["used"] = 1
            save()
            return "profile", c
        return ("in" if admit(k, c["by"]) is not None else "full"), c
    return "no", None


def became(old, new):
    """A browser logged in, or made its profile: its code follows it, and one
    it has used lets it in now. Only from a guest's own visit."""
    if not new.startswith("p:") or old.startswith("p:"):
        return
    c = _live("c:" + old)
    if c is None:
        return
    import mods
    load()["c"].pop("c:" + old)
    if entry(new) is None and not mods.total(new):
        load()["c"][new] = c
        if c.pop("used", None):
            if admit(new, c["by"]) is not None:
                return
    save()
    if new in load()["c"]:
        from . import install
        install.send_code(new, c)


def tick():
    """Every minute: codes past their time go; the time left is kept."""
    c = load()["c"]
    if not c:
        return
    n = len(c)
    if len(codes()) != n or steady.s() - _saved[0] > SAVE_S:
        save()
