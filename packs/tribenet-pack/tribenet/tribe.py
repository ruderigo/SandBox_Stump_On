# TribeNet, step 2 (1.0.0-beta.174): several Stumps, one tribe. Design:
# Rodrigo, 16 Dec 2026 and 1 Jan 2027. No Stump is in charge; any of them can
# be off, and the others carry on.
#
# What goes between two of them: LXMF messages titled "#tribe" (so encrypted
# for the one they're for, and signed), over whatever road there is, Wi-Fi or
# LoRa. Each is a small JSON object, "t" says which:
#
#   hi, me, ok   the tribe's code, proven both ways without being said: an
#                HMAC over two numbers made for that moment. Until it's
#                proven, the other is a stranger (frontier.stump_ok).
#   j, jy        linking a Stump with a code that works for a few minutes,
#                proven the same way; the answer carries the tribe's own code,
#                masked with a key only that code gives.
#   d, e         what every Stump of the tribe has alike: a summary, and the
#                things themselves.
#   x            something to do where a person is (send them a code, kick).
#
# After the proof, each message says the number the other made ("s") and
# counts up ("q"): one kept and played again is refused.
#
# What is alike: the settings, members, codes, roles, bans, rooms' levels and
# topics, profiles. Each thing has a version: a change is one more; of two,
# the higher wins, and of two equal ones the writer's address decides, the
# same way everywhere. No clock, no history: two Stumps that meet compare
# summaries and give each other what differs. A thing removed keeps its
# version, so that a Stump that was off can't bring it back.

import os

import frontier
import rrc
import steady

from . import gate

try:
    import ujson as json
except ImportError:
    import json
try:
    import hashlib
except ImportError:
    import uhashlib as hashlib

BUCKETS = 16
HI_EVERY = (20, 60, 300, 900)      # a Stump that doesn't answer: asked less and less
DIGEST_S = 600                     # summaries compared this often, changes aside
DIGEST_AIR_S = 1800                # ... by radio
BATCH = 900                        # bytes of things in one message over Wi-Fi
MINUTES = (10, 30, 60)             # how long a code to link a Stump works
MAX_STUMPS = 16
WINDOW = 64

_s = {}                  # stump -> {"m": my number, "t": theirs, "q": sent, "in": the highest received, "got": the latest, "d": last summary}
_out = {}                # stump -> {"m": my number, "at", "n": tries}: proof asked for
_in = {}                 # stump -> {"m", "t", "at"}: proof they asked for
_codes = []              # [[code, until]]: to link a Stump, in memory only
_join = [None]           # {"code", "n", "until", "sent": {stump}, "me": the admin's profile, "ok": None/True/False}
_dirty = [True]
_fresh = []              # what changed here, still to be told
_boot = {}               # stump -> which start of it this is (rrc.BOOT there)
_cache = [None, None]    # (the summary, what it was worked out from)
_busy = [False]
_prof = [None]           # profiles.seq() when they were last passed on


def _hex(n):
    return "".join("%02x" % b for b in os.urandom(n))


def _mac(key, *parts):
    from urns.crypto.hmac import new
    return "".join("%02x" % b for b in new(key.encode(), "|".join(str(p) for p in parts).encode()).digest()[:16])


def _same(a, b):
    import webtext
    return isinstance(a, str) and webtext.same(a, b)


def _me():
    return (rrc.NODE or {}).get("lxmf") or ""


def _num(x):
    return x if isinstance(x, str) and len(x) == 16 and all(c in "0123456789abcdef" for c in x) else None


# -- the tribe's code --------------------------------------------------------------

def secret():
    """The tribe's own code: made here once, or given when this Stump was linked."""
    d = gate.load()
    if not d.get("k"):
        d["k"] = _hex(32)
        gate.save()
    return d["k"]


def tribe_id():
    return _mac(secret(), "the tribe's id")[:8]


def reset():
    for t in (_s, _out, _in, _vers, _boot):
        t.clear()
    del _codes[:], _fresh[:]
    _prof[0] = None
    _join[0], _dirty[0], _cache[0], _cache[1], _busy[0] = None, True, None, None, False


def proven(h):
    return h in _s


def stumps():
    """[{"h", "name", "here", "heard"}] of this tribe, for /admin."""
    import discovery
    out = []
    for h, name in sorted((gate.load().get("st") or {}).items(), key=lambda kv: kv[1].lower()):
        k = discovery._known.get(h)
        out.append({"h": h, "name": (k or {}).get("name") or name or h[:8], "here": h in _s,
                    "heard": int(steady.s() - k["at"]) if k else None})
    return out


# -- sending --------------------------------------------------------------------------

def _post(h, d):
    import rrc_mesh
    return rrc_mesh.tribe_mail(h, json.dumps(d))


def _say(h, d):
    """To a Stump that has proven it."""
    e = _s.get(h)
    if e is None:
        return False
    e["q"] += 1
    d["s"], d["q"] = e["t"], e["q"]
    return _post(h, d)


def _by_air(h):
    import rrc_mesh
    try:
        return rrc_mesh._sibling_iface(bytes.fromhex(h)) is None
    except Exception:
        return True


def hello(h):
    """Asks Stump h to prove it's of this tribe."""
    o = _out.get(h) or {"n": 0}
    o["m"], o["at"] = _hex(8), steady.s()
    o["n"] += 1
    _out[h] = o
    _post(h, {"t": "hi", "g": tribe_id(), "n": o["m"], "b": rrc.BOOT[0]})


def _met(h, mine, theirs, boot):
    first = h not in _s
    boot = str(boot)[:16]
    same = _boot.get(h) == boot           # (proven twice in a row: both asked)
    _boot[h] = boot
    _s[h] = {"m": mine, "t": theirs, "q": 0, "in": 0, "got": [], "d": None}
    _out.pop(h, None)
    _in.pop(h, None)
    import discovery, rrc_mesh
    st = gate.load().setdefault("st", {})
    name = (discovery._known.get(h) or {}).get("name") or ""
    if h not in st or (name and st[h] != name):
        while len(st) >= MAX_STUMPS and h not in st:
            st.pop(next((k for k in st if k not in _s), next(iter(st))))
        st[h] = name
        _quiet_save()
    rrc_mesh.tribe_met(h, same)
    if first:
        print("[tribenet] a Stump of this tribe: %s" % (name or h[:8]))
    _digest_to(h)


def leave():
    """This Stump leaves: the others are told."""
    for h in list(_s):
        _post(h, {"t": "bye"})
    reset()


def _quiet_save():
    _busy[0] = True
    try:
        gate.save()
    finally:
        _busy[0] = False


def _hands(h, d):
    """hi, me, ok. True if it was one."""
    t, k, now = d.get("t"), secret(), steady.s()
    if t == "hi":
        import guard
        n = _num(d.get("n"))
        if n is None or d.get("g") != tribe_id() or not guard.allow("tribehi", h, every=5, burst=5):
            return True
        o = _out.get(h)
        if o is not None and now - o["at"] < 20 and _me() < h:
            return True                   # (both asked at once: one of the two is answered)
        _out.pop(h, None)
        while len(_in) >= MAX_STUMPS:
            _in.pop(next(iter(_in)))
        i = _in[h] = {"m": _hex(8), "t": n, "at": now, "b": d.get("b")}
        _post(h, {"t": "me", "n": i["m"], "b": rrc.BOOT[0], "p": _mac(k, "me", n, i["m"], h, _me())})
        return True
    if t == "me":
        o, n = _out.get(h), _num(d.get("n"))
        if o is not None and n and _same(d.get("p"), _mac(k, "me", o["m"], n, _me(), h)):
            mine = o["m"]
            _post(h, {"t": "ok", "p": _mac(k, "ok", n, mine, h, _me())})
            _met(h, mine, n, d.get("b"))
        return True
    if t == "ok":
        i = _in.get(h)
        if i is not None and now - i["at"] < 300 and _same(d.get("p"), _mac(k, "ok", i["m"], i["t"], _me(), h)):
            _met(h, i["m"], i["t"], i["b"])
        return True
    return False


def mail(h, text):
    """A message titled "#tribe", signed by Stump h."""
    try:
        d = json.loads(text)
    except ValueError:
        return
    if not isinstance(d, dict):
        return
    t = d.get("t")
    if t in ("j", "jy"):
        _link_mail(h, d)
        return
    if t == "bye":
        # It left (said of itself alone: the message is signed).
        if _s.pop(h, None) is not None and frontier.on():
            gate.load().get("st", {}).pop(h, None)
            _quiet_save()
            import rrc_mesh
            rrc_mesh.forget_stumps(frontier.stump_ok)
        return
    if not frontier.on():
        import guard
        if guard.allow("tribebye", h, every=60, burst=2):
            _post(h, {"t": "bye"})        # (they think this Stump still is)
        return
    if not frontier.held() or _hands(h, d):
        return
    e = _s.get(h)
    q = d.get("q")
    if e is None or d.get("s") != e["m"] or not isinstance(q, int):
        # One of the two started again since: proven anew.
        if h in (gate.load().get("st") or {}) and h not in _out:
            hello(h)
        return
    # A long message goes by a link and a short one in a packet: they can
    # overtake each other. Each number once, the last WINDOW of them.
    if q <= e["in"] - WINDOW or q in e["got"]:
        return                            # played again
    e["got"].append(q)
    e["in"] = max(e["in"], q)
    e["got"] = [x for x in e["got"] if x > e["in"] - WINDOW]
    if t == "d":
        _digest_in(h, d)
    elif t == "e" and isinstance(d.get("e"), list):
        _things_in(h, d["e"])
    elif t == "x":
        _event_in(h, d)


# -- what is alike ------------------------------------------------------------------------

def _tiers():
    import plugins
    sid = plugins.service_lookup("identity")
    return sid, (getattr(sid, "_room_policy", None) or {})


def _facts():
    """{id: value} of everything here, as it stands."""
    import mods
    d = gate.load()
    s = frontier.settings()
    out = {"s": {"name": s.get("name") or "", "lobby": s["lobby"], "mods": s["mods"]}}
    for k, e in d["m"].items():
        out["m/" + k] = e
    for k, c in d["c"].items():
        if k[:2] != "c:":                 # (a guest is a guest of one Stump)
            out["c/" + k] = {x: c[x] for x in ("code", "by", "n")}
    m = mods._load()
    for k, e in m["roles"].items():
        out["r/" + k] = e
    for table, mark in (("bans", "b/"), ("mutes", "u/")):
        for scope, entries in m[table].items():
            for k, e in entries.items():
                if k[:2] in ("h:", "p:"):
                    out[mark + scope + "/" + k] = {x: e[x] for x in e if x != "until"}
    for room in m["t"]:
        out["t/" + room] = 1
    for room, p in _tiers()[1].items():
        if p.get("tier") not in (None, "open"):
            out["l/" + room] = p["tier"]
    for room, text in (d.get("o") or {}).items():
        out["o/" + room] = text
    return out


def _sum(text, n):
    return "".join("%02x" % b for b in hashlib.sha256(text.encode()).digest()[:n])


def _canon(v):
    """The same text for the same thing, on any Stump."""
    if isinstance(v, dict):
        return "{" + ",".join(str(k) + ":" + _canon(v[k]) for k in sorted(v) if v[k] not in (None, 0, False, "")) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_canon(x) for x in v) + "]"
    return str(int(v) if isinstance(v, bool) else v)


def observe():
    """What changed here since last time gets its next version, and is told
    to the others at the next tick, whoever noticed it."""
    d = gate.load()
    topics = d.setdefault("o", {})
    for room, text in rrc._topics.items():
        if text and topics.get(room) != text:
            topics[room] = text
    v, me, facts, new = d.setdefault("v", {}), _me()[:8], _facts(), []
    for k, x in facts.items():
        h = _sum(_canon(x), 4)
        o = v.get(k)
        if o is None or o[2] != h:
            v[k] = [(o[0] if o else 0) + 1, me, h]
            new.append(k)
    for k, o in v.items():
        if o[2] and k not in facts:
            v[k] = [o[0] + 1, me, ""]
            new.append(k)
    if new:
        _cache[0] = None
        _fresh.extend(new)
        _quiet_save()


def _profile_ver(r):
    return [r.get("pv", 1) * 2 + (1 if r.get("del") else 0), str(r.get("by") or "") + str(r.get("id") or "")]


def _versions():
    """{id: (version, writer)}, profiles too."""
    import profiles
    out = {k: (o[0], o[1]) for k, o in gate.load().get("v", {}).items()}
    for k, r in profiles._load()["p"].items():
        ver = _profile_ver(r)
        out["p/" + k] = (ver[0], ver[1])
    return out


def _bucket(k):
    return hashlib.sha256(k.encode()).digest()[0] % BUCKETS


def summary():
    import profiles
    now = (profiles.seq(), len(profiles._load()["p"]))
    if _cache[0] is None or _cache[1] != now:
        b = [[] for _ in range(BUCKETS)]
        for k, (n, w) in _versions().items():
            b[_bucket(k)].append("%s %d %s" % (k, n, w))
        _cache[0], _cache[1] = "".join(_sum("\n".join(sorted(x)), 2) for x in b), now
    return _cache[0]


def _digest_to(h, answer=False):
    e = _s.get(h)
    if e is not None:
        e["d"] = steady.s()
        d = {"t": "d", "b": summary()}
        if answer:
            d["r"] = 1
        _say(h, d)


def _digest_in(h, d):
    b, mine = d.get("b"), summary()
    if not isinstance(b, str) or len(b) != len(mine) or b == mine:
        return
    differ = [i for i in range(BUCKETS) if b[i * 4:i * 4 + 4] != mine[i * 4:i * 4 + 4]]
    _things_to([h], [k for k in _versions() if _bucket(k) in differ])
    if not d.get("r"):
        _digest_to(h, True)


def _thing(k, facts):
    """[id, version, writer, value (None: removed), time left]"""
    if k[:2] == "p/":
        import profiles
        r = profiles._load()["p"].get(k[2:])
        if r is None:
            return None
        ver = _profile_ver(r)
        return [k, ver[0], ver[1], {x: r[x] for x in r if x != "_s"}]
    o = gate.load()["v"].get(k)
    if o is None:
        return None
    out = [k, o[0], o[1], facts.get(k)]
    if k[:2] == "c/" and k in facts:
        out.append(int(gate.left(gate.load()["c"][k[2:]])))
    elif k[:2] == "u/" and k in facts:
        import mods, time
        scope, who = k[2:].split("/", 1)
        until = mods._load()["mutes"][scope][who].get("until")
        if until:
            out.append(max(1, int(until - time.time())))
    return out


def _things_to(hs, ids):
    facts = _facts()
    # The settings and people first: a profile before the member it is.
    ids = sorted(ids, key=lambda k: ("sp".find(k[0]) % 9, k))
    for h in hs:
        most, batch, size = 1 if _by_air(h) else 20, [], 0
        for k in ids:
            x = _thing(k, facts)
            if x is None:
                continue
            n = len(json.dumps(x))
            if batch and (len(batch) >= most or size + n > BATCH):
                _say(h, {"t": "e", "e": batch})
                batch, size = [], 0
            batch.append(x)
            size += n
        if batch:
            _say(h, {"t": "e", "e": batch})


def _wins(k, ver, writer, value):
    o = gate.load().setdefault("v", {}).get(k)
    if o is None:
        return True
    if k[:4] == "m/p:" and isinstance(value, dict) and o[2]:
        # Two people with one name, each a member where they registered: the
        # one whose profile has the name now (profiles.merge settles that).
        mine = gate.load()["m"].get(k[2:]) or {}
        if mine.get("id") != value.get("id"):
            has = gate._profile_id(k[2:])
            if has in (mine.get("id"), value.get("id")):
                return has == value.get("id")
    return (ver, writer) > (o[0], o[1])


def _things_in(h, things):
    import profiles
    observe()
    recs, done = [], []
    for x in things:
        try:
            k, ver, writer, value = str(x[0]), int(x[1]), str(x[2])[:24], x[3]
            left = int(x[4]) if len(x) > 4 else None
        except (ValueError, TypeError, IndexError):
            continue
        if k[:2] == "p/":
            if isinstance(value, dict):
                recs.append(value)
            continue
        if not 0 < ver < 10 ** 9 or not _wins(k, ver, writer, value):
            continue
        done.append((k, ver, writer, value, left))
    if recs:
        _pass_profiles()
        if profiles.merge(recs):
            rrc.release_registered_nicks()
        _prof[0] = profiles.seq()         # (the others have them from where they were made)
    if not done:
        return
    _busy[0] = True
    try:
        v, out, saves = gate.load()["v"], [], {}
        for k, ver, writer, value, left in done:
            try:
                if not _put(k, value, left, out, saves):
                    continue
            except Exception as e:
                print("[tribenet] %s from %s: %s: %s" % (k, h[:8], type(e).__name__, e))
                continue
            v[k] = [ver, writer, ""]
        facts = _facts()
        for k, ver, writer, value, left in done:
            if k in v and v[k][:2] == [ver, writer]:
                v[k][2] = _sum(_canon(facts[k]), 4) if k in facts else ""
        _cache[0] = None
        gate.save()
        if saves.get("mods"):
            import mods
            mods._save()
        for fn in out:
            fn()
    finally:
        _busy[0] = False


def _put(k, value, left, after, saves):
    """One thing from another Stump, put in its place here. after: what to do
    once all are in."""
    d, kind, rest = gate.load(), k[0], k[2:]
    if kind == "s":
        if not isinstance(value, dict):
            return False
        new = frontier.settings()
        room = rrc.clean_room(str((value.get("lobby") or {}).get("room") or ""))
        if not room:
            return False
        new["name"] = str(value.get("name") or "")[:24]
        new["lobby"] = {x: (value["lobby"].get(x) if x == "room" else bool(value["lobby"].get(x)))
                        for x in ("on", "room", "wifi", "lora", "two")}
        new["mods"] = {str(m)[:24]: o for m, o in (value.get("mods") or {}).items() if o in frontier.OPEN_TO}
        if not frontier.put(new):
            return False
        from . import install
        install.features_from(new["mods"])
        return True
    if kind == "m":
        if rest[:2] not in ("h:", "p:"):
            return False
        cid = gate.here(rest)
        if value is None:
            d["m"].pop(rest, None)
        elif isinstance(value, dict) and (rest in d["m"] or len(d["m"]) < gate.MAX_MEMBERS):
            d["m"][rest] = {x: value[x] for x in ("n", "by", "id", "g", "a") if x in value}
        else:
            return False
        after.append(lambda: _moved(rest))
        return True
    if kind == "c":
        if value is None:
            d["c"].pop(rest, None)
        elif isinstance(value, dict) and left and len(d["c"]) < 4 * gate.MAX_CODES:
            d["c"][rest] = {"code": str(value.get("code")), "by": str(value.get("by")), "n": str(value.get("n")),
                            "left": min(left, gate.MAX_S), "at": steady.s()}
        return True
    import mods, time
    m = mods._load()
    if kind == "r":
        saves["mods"] = 1
        if value is None:
            m["roles"].pop(rest, None)
        elif isinstance(value, dict):
            m["roles"][rest] = {"label": str(value.get("label") or "?")[:24], "by": str(value.get("by") or "?")[:24],
                                "op": [str(x) for x in value.get("op") or []], "mod": [str(x) for x in value.get("mod") or []]}
        return True
    if kind in "bu":
        saves["mods"] = 1
        scope, who = rest.split("/", 1)
        table = m["bans" if kind == "b" else "mutes"]
        if value is None:
            (table.get(scope) or {}).pop(who, None)
            if not table.get(scope):
                table.pop(scope, None)
            return True
        e = {"label": str(value.get("label") or "?")[:24], "by": str(value.get("by") or "?")[:24], "at": int(time.time())}
        if left:
            e["until"] = int(time.time()) + left
        table.setdefault(scope, {})[who] = e
        cid = gate.here(who)
        if kind == "b" and cid and not frontier.far_stump(cid):
            after.append(lambda: mods._shut_out(cid) if scope in (mods.STUMP, rrc.DEFAULT_ROOM) else mods._move_out(cid, scope))
        return True
    if kind == "t":
        saves["mods"] = 1
        if value and rest not in m["t"]:
            m["t"].append(rest)
        elif not value and rest in m["t"]:
            m["t"].remove(rest)
        return True
    if kind == "l":
        sid, _ = _tiers()
        if sid is None:
            return False
        rrc.create_room(rest)
        sid.set_room_tier(rest, value if value in sid.VALID_TIERS else "open")
        if value:
            import stumpid.install as si
            after.append(lambda: si._enforce_room(rest, value))
        return True
    if kind == "o":
        topics = d.setdefault("o", {})
        if value:
            topics[rest] = str(value)[:120]
        else:
            topics.pop(rest, None)
        if rrc.room_exists(rest):
            rrc._topics[rrc.canon(rest)] = topics.get(rest, "")
        return True
    return False


def _moved(key):
    """A member here or no longer one: where they now belong."""
    cid = gate.here(key)
    if cid and not frontier.far_stump(cid):
        frontier.move(cid, frontier.lobbies() if frontier.inside(cid) and (rrc._users.get(cid) or {}).get("room") in frontier.lobbies()
                      and not frontier.gatekeeper(cid) else ())


def _pass_profiles():
    """New and changed profiles, to the others; by radio, not for credits alone."""
    import profiles
    last, _prof[0] = _prof[0], profiles.seq()
    if last is None or last == _prof[0]:
        return
    ids = ["p/" + k for k, r in profiles._load()["p"].items() if r.get("_s", 0) > last]
    new = [k for k in ids if _vers.get(k) != _profile_ver(profiles._load()["p"][k[2:]])]
    for k in new:
        _vers[k] = _profile_ver(profiles._load()["p"][k[2:]])
    for h in _s:
        _things_to([h], new if _by_air(h) else ids)


_vers = {}               # profile id -> the version last passed on


def changed():
    """Something changed here (gate.save, a role, a ban, a topic...)."""
    if not _busy[0]:
        _dirty[0] = True


gate.HOOK[0] = changed


# -- something to do where a person is --------------------------------------------------------

def event(kind, cid, *args):
    import rrc_mesh
    r = rrc_mesh._remote.get(cid)
    return bool(r) and _say(r["h"], {"t": "x", "k": kind, "w": r["nick"], "a": list(args)})


def _event_in(h, d):
    cid, a = rrc.find_client_by_nick(str(d.get("w") or "")), d.get("a")
    if cid is None or str(cid)[:1] == "@" or not isinstance(a, list):
        return
    if d.get("k") == "kick" and a:
        import mods
        room = rrc.canon(str(a[0]))
        mods._kicked[(mods._key(cid), room)] = steady.s() + mods.KICK_S
        mods._move_out(cid, room)
    elif d.get("k") == "let" and len(a) == 2 and isinstance(a[1], int) and gate.MIN_S <= a[1] <= gate.MAX_S:
        from . import install
        install.let_in(cid, str(a[0])[:24], a[1], "en")


# -- linking a Stump ------------------------------------------------------------------------------

def new_code(minutes):
    """A code to link another Stump, good for so many minutes on this one."""
    del _codes[:-3]
    raw = os.urandom(12)
    c = "".join(gate.LETTERS[b & 31] for b in raw)
    _codes.append([c, steady.s() + 60 * minutes])
    return "-".join((c[:4], c[4:8], c[8:]))


def codes():
    now = steady.s()
    _codes[:] = [c for c in _codes if c[1] > now]
    return [("-".join((c[0][:4], c[0][4:8], c[0][8:])), int(c[1] - now)) for c in _codes]


def link(text, me):
    """This Stump asks to be linked, with the code another one shows. False:
    that isn't a code. me: the admin's own profile here, or None."""
    c = "".join(ch for ch in str(text).upper() if ch in gate.LETTERS)
    if len(c) != 12:
        return False
    _join[0] = {"code": c, "n": _hex(8), "until": steady.s() + 180, "sent": {}, "me": me, "ok": None}
    _ask_link()
    return True


def _ask_link():
    """Every Stump known is asked: only one of the tribe can answer."""
    j = _join[0]
    now = steady.s()
    for h in list(rrc._stumps)[:32]:
        if now - j["sent"].get(h, -99) >= 20:
            j["sent"][h] = now
            _post(h, {"t": "j", "n": j["n"], "p": _mac(j["code"], "join", j["n"], _me(), h)})


def linking():
    """None, "asking", or "no": nobody answered."""
    j = _join[0]
    return None if j is None or j["ok"] else "asking" if steady.s() < j["until"] else "no"


def _mask(code, n, text):
    """text (hex), hidden with a key the linking code gives (and back)."""
    key = _mac(code, "mask", n, 1) + _mac(code, "mask", n, 2)
    return "".join("%02x" % (int(text[i:i + 2], 16) ^ int(key[i:i + 2], 16)) for i in range(0, 64, 2))


def _link_mail(h, d):
    import guard
    n = _num(d.get("n"))
    if n is None:
        return
    if d.get("t") == "j":
        if not frontier.on() or not frontier.held() or not guard.window("tribejoin", "all", 30, 600):
            return
        for c, _ in [(x[0], x) for x in _codes if x[1] > steady.s()]:
            if _same(d.get("p"), _mac(c, "join", n, h, _me())):
                k = _mask(c, n, secret())
                _post(h, {"t": "jy", "n": n, "k": k, "p": _mac(c, "yes", n, h, _me(), k)})
                rrc.mark_stump(h)
                return
        return
    j = _join[0]
    k = d.get("k")
    if (j is None or j["ok"] or d.get("n") != j["n"] or steady.s() > j["until"] or not isinstance(k, str) or len(k) != 64
            or not all(c in "0123456789abcdef" for c in k)
            or not _same(d.get("p"), _mac(j["code"], "yes", j["n"], _me(), h, k))):
        return
    from . import install
    j["ok"] = install.linked(_mask(j["code"], j["n"], k), j["me"], h)


# -- every few seconds -------------------------------------------------------------------------------

def tick():
    now = steady.s()
    if linking() == "asking":
        _ask_link()
    if not frontier.on() or not frontier.held() or not _me():
        return
    import discovery, rrc_mesh
    gid, st = tribe_id(), gate.load().setdefault("st", {})
    for h in set(st) | set(k for k, v in discovery._known.items() if (v.get("caps") or {}).get("tr") == gid):
        if h in _s or h == _me():
            continue
        o = _out.get(h)
        if o is None or now - o["at"] >= HI_EVERY[min(o["n"] - 1, len(HI_EVERY) - 1)]:
            hello(h)
    if _dirty[0]:
        _dirty[0] = False
        observe()
    if _fresh:
        new = set(_fresh)
        del _fresh[:]
        _things_to(list(_s), new)
        for h in list(_s):
            p = rrc_mesh._peers.get(h)
            if p is not None:
                p["people_now"] = 1
    _pass_profiles()
    for h in list(_s):
        if now - (_s[h]["d"] or 0) >= (DIGEST_AIR_S if _by_air(h) else DIGEST_S):
            _digest_to(h)
    for room, text in (gate.load().get("o") or {}).items():
        if rrc.room_exists(room) and not rrc._topics.get(rrc.canon(room)):
            rrc._topics[rrc.canon(room)] = text      # (after a restart)
