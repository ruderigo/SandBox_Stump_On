# The frontier (1.0.0-beta.172): who is in the tribe, and who is in its
# lobby. Design: Rodrigo, 1 Jan 2027 (TribeNet, step 1: one Stump).
#
# A wild Stump has no frontier: on() is False, and every question here
# answers as if it weren't asked. A pack (TribeNet) puts one up with put():
#
#   member        in: everything, as before
#   anyone else   in the lobby, or nowhere if there is none. They read and
#                 write there, see who is there and the gatekeepers, and
#                 write to those; of the rest, nothing shows, not even as
#                 a refusal that would say it exists
#
# The settings (the lobby, what's behind the gate) are kept here, in flash;
# the people are the pack's (stump.frontier(), docs/PLUGINS.md). So if the
# pack isn't running (switched off, failed, a rescue start, no card) the
# gate stays closed: nobody is a member, rather than everybody. /admin,
# which has its own password, opens it again.
#
# Other Stumps are outside too: nothing is shared with one that isn't of
# this tribe. One that is (it has proven it, the pack says so) is the same
# place: its rooms, its people and its private messages are this one's, and
# nobody is told which Stump anyone is at (1.0.0-beta.174).

import os

try:
    import ujson as json
except ImportError:
    import json

FILE = "/frontier.json"
LOBBY = "lobby"
MODULES = ("files", "billboard", "about", "tools")       # packs: by their name
OPEN_TO = ("tribe", "all", "off")
DEFAULT = {"about": "all", "tools": "all"}               # the others: the tribe

_st = [None]             # {} = no frontier; else {"by", "name", "lobby": {...}, "mods": {module: open to}}
KEEPER = [None]          # the pack's object (plugins.Api.frontier)
_asking = {}             # id(task) -> who the page it's making is for


# -- the settings ---------------------------------------------------------------

def _load():
    if _st[0] is None:
        try:
            os.stat(FILE)
        except OSError:
            _st[0] = {}
            return _st[0]
        try:
            with open(FILE) as f:
                d = json.load(f)
            _st[0] = d if isinstance(d, dict) and d.get("by") else {"by": "?"}
        except (OSError, ValueError):
            _st[0] = {"by": "?"}          # there was one, unreadable: closed
    return _st[0]


def reset(path=None):
    """Tests: start over."""
    global FILE
    if path:
        FILE = path
    _st[0] = None
    KEEPER[0] = None
    _asking.clear()


def on():
    return bool(_load())


def settings():
    """A copy of them."""
    d = dict(_load())
    d["lobby"], d["mods"] = dict(lobby()), dict(d.get("mods") or {})
    return d


def put(d):
    """Puts the frontier up, or changes it ({"by", "name", "lobby",
    "mods"}); None takes it down. False if it couldn't be saved (and
    nothing changed)."""
    was = lobbies()
    if d is None:
        try:
            os.remove(FILE)
        except OSError:
            try:
                os.stat(FILE)
                return False
            except OSError:
                pass
        _st[0] = {}
        import rrc
        for msgs in rrc._rooms.values():
            del msgs[:]               # what members said among themselves isn't for everyone now
    else:
        import store
        if not store.save_json(FILE, d, "frontier"):
            return False
        _st[0] = d
    _sweep(was)
    return True


def _keeper():
    k = KEEPER[0]
    if k is None:
        return None
    import plugins
    return k[1] if plugins._active(k[0]) else None


def held():
    """Is the pack that keeps it running?"""
    return _keeper() is not None


def _ask(what, *args):
    """The pack's answer, or None: it isn't there, or it failed."""
    k = _keeper()
    f = getattr(k, what, None) if k is not None else None
    if f is None:
        return None
    try:
        return f(*args)
    except Exception as e:
        print("[frontier] %s: %s: %s" % (what, type(e).__name__, e))
        return None


# -- who ------------------------------------------------------------------------

def inside(cid):
    """A member (or there's no frontier)."""
    return not on() or bool(cid and _ask("member", str(cid)))


def gatekeeper(cid):
    return on() and bool(cid and _ask("gatekeeper", str(cid)))


def gatekeepers():
    """[(nick, client id or None, away)], in order."""
    import rrc
    out = []
    for nick, cid in (_ask("gatekeepers") or ()) if on() else ():
        if far_stump(cid):
            r = rrc._reachable.get(cid) or {}
            out.append((r.get("nick") or nick, cid, bool(r.get("away", 1))))
            continue
        u = rrc._users.get(cid) if cid else None
        out.append((u["nick"] if u else nick, cid if u or cid in rrc._reachable else None,
                    u is None or rrc.is_away(cid)))
    return out


def became(old, new):
    """A browser that logged in, or made a profile."""
    if on() and old != new:
        _ask("became", str(old), str(new))


def banned(key):
    """Banned from the whole chat (mods.py): out, too."""
    if on():
        _ask("banned", key)


def stump_ok(h):
    """Another Stump: may anything be shared with it?"""
    return not on() or bool(_ask("stump", str(h)))


def tribe(h):
    """Another Stump of this tribe, proven."""
    return on() and bool(_ask("stump", str(h)))


def far_stump(cid):
    """Someone at another Stump of this tribe ("@<stump>:<nick>"): which one,
    or None."""
    s = str(cid or "")
    if s[:1] != "@":
        return None
    h = s[1:].split(":", 1)[0]
    return h if tribe(h) else None


def far_key(cid):
    """The identity of someone at another Stump of this tribe, as roles and
    membership are held ("h:...", "p:..."), or None: a guest there."""
    return _ask("far_key", str(cid)) if far_stump(cid) else None


def changed():
    """Something every Stump of the tribe has alike changed here (a role, a
    ban, a room's level or topic): the pack passes it on."""
    if _st[0]:
        _ask("changed")


def event(kind, cid, *args):
    """Something to do where that person is. False: they're not at another
    Stump of this tribe."""
    return far_stump(cid) is not None and bool(_ask("event", kind, str(cid), *args))


def mail(h, text):
    """What the packs of two Stumps say to each other (signed by h)."""
    _ask("mail", h, text)


def beacon():
    """What the beacon says of the tribe: its id, which says nothing else."""
    return _ask("tribe_id") if on() else None


# -- the lobby --------------------------------------------------------------------

def lobby():
    """{"on", "room", "wifi", "lora", "two"}"""
    return _load().get("lobby") or {"on": False, "room": LOBBY, "wifi": True, "lora": True, "two": False}


def lobbies():
    if not on():
        return []
    b = lobby()
    return [b["room"]] + ([b["room"] + "-lora"] if b.get("two") else [])


def _by_mesh(cid):
    import rrc
    return rrc._is_lxmf(str(cid))


def lobby_of(cid):
    """This person's lobby, or None: there's none on the way they come."""
    b = lobby()
    mesh = _by_mesh(cid)
    if not b.get("on") or not b.get("lora" if mesh else "wifi"):
        return None
    return b["room"] + ("-lora" if mesh and b.get("two") else "")


def shut(cid):
    """Not a member, and no lobby: nothing at all for them."""
    return on() and not inside(cid) and lobby_of(cid) is None


def room_ok(cid, room):
    import rrc
    return inside(cid) or rrc.canon(room) == lobby_of(cid)


def place(cid, room):
    """The room someone is in: the one they're said to be in, or their lobby."""
    import rrc
    if not on():
        return room
    if inside(cid):
        return room
    r = lobby_of(cid) or lobby()["room"]
    if not rrc.room_exists(r):
        rrc.create_room(r)
    return r


def _sweep(was):
    """Everyone to where they now belong; a lobby that's no more goes."""
    import rrc
    now = lobbies()
    gone = [r for r in was if r not in now]
    for r in now:
        rrc.create_room(r)
    for cid in list(rrc._users):
        move(cid, gone, quiet=True)
    for r in gone:
        rrc._rooms.pop(r, None)
        rrc._topics.pop(r, None)
    if on():
        try:
            import rrc_mesh
            rrc_mesh.forget_stumps(stump_ok)
        except ImportError:
            pass


def move(cid, leaving=(), quiet=False):
    """Someone to the room they belong in: put out, the lobby; let in, out of
    it (leaving: rooms a member may not stay in; the lobby is open to them
    too, a gatekeeper's post above all). quiet: nothing said in the rooms (a
    gate going up would name everyone in the lobby). Their room now."""
    import rrc
    u = rrc._users.get(cid)
    p = None
    if _by_mesh(cid):
        try:
            import rrc_mesh
            p = rrc_mesh._peers.get(cid)
        except ImportError:
            pass
    if u is None and p is None:
        return None
    was = (u or p)["room"]
    now = place(cid, was)
    home = rrc.MESH_ROOM if p is not None and not rrc.no_lora() else rrc.DEFAULT_ROOM
    if not inside(cid):
        home = now
    elif now in leaving or not rrc.room_exists(now):
        now = home
    if p is not None:
        if home == now or p.get("home_room") in tuple(lobbies()) + tuple(leaving):
            p["home_room"] = home
        if p["room"] != now:
            p["room"], p["last_sent_id"] = now, rrc._next_id[0] - 1
    if now != was:
        nick = ("~" if p is not None else "") + (u or p)["nick"]
        if not quiet:
            rrc.system(was, rrc.ev_leave(nick))
        if u is not None:
            u["room"] = now
        if not quiet:
            rrc.system(now, rrc.ev_join(nick))
    return now


# -- what shows -------------------------------------------------------------------

def sees(viewer, cid):
    """Is `cid` someone this person may see and write to?"""
    import rrc
    if inside(viewer) or cid == viewer:
        return True
    if cid is None or shut(viewer):
        return False
    u = rrc._users.get(cid) or (rrc._reachable.get(cid) if far_stump(cid) else None)
    return bool(u and u.get("room") == lobby_of(viewer)) or gatekeeper(cid)


def sees_nick(viewer, nick):
    import rrc
    if inside(viewer):
        return True
    low = str(nick or "").lstrip("~").lower()
    cid = rrc.find_client_by_nick(low)
    if cid is not None:
        return sees(viewer, cid)
    return not shut(viewer) and any(n.lower() == low for n, _, _ in gatekeepers())


def may_seal(viewer, nick, addr):
    """A sealed message goes to whoever holds the key it's sealed to,
    whatever name is beside it: may this person write to them?"""
    import rrc
    if inside(viewer):
        return True
    if not addr:
        return False
    cid = rrc.holder_of(addr)
    if cid is not None:
        return sees(viewer, cid)
    k = key_of(nick)                  # nobody here: kept, for a gatekeeper who is away
    return bool(k and k["addr"] == addr and sees_nick(viewer, nick))


def key_of(nick):
    """A gatekeeper's key while they're away: the one this Stump remembers, or
    their profile's."""
    import rrc
    k = rrc.key_of(nick=nick)
    if k is None and on() and any(n.lower() == str(nick).lower() for n, _, _ in gatekeepers()):
        import profiles
        rec = profiles.get(nick)
        if rec and rec.get("pub"):
            k = {"nick": rec["nick"], "pub": rec["pub"], "gone": True,
                 "addr": rrc._lxmf_address(bytes.fromhex(rec["pub"])).hex()}
    return k


def people(viewer, everyone):
    """rrc.people() as this person sees it: in the lobby, those in it, and the
    gatekeepers as if they were (where they are isn't said)."""
    import rrc
    if inside(viewer):
        return everyone
    if shut(viewer):
        return []
    room = lobby_of(viewer)
    out = {p[0]: p for p in everyone if p[1] == room}
    for nick, _, away in gatekeepers():
        out[nick] = [nick, room, 1 if away else 0]
    return [out[n] for n in sorted(out)]


def names(room, here):
    """A lobby's names, its gatekeepers always among them: {nick: as shown}."""
    import rrc
    if on() and rrc.canon(room) in lobbies():
        for nick, _, away in gatekeepers():
            here.setdefault(nick, nick)
    return here


def topic(room, lang):
    """What a lobby says of itself."""
    import i18n
    who = ", ".join(n + (" \U0001f319" if away else "") for n, _, away in gatekeepers())
    t = i18n.t("gate_topic", lang, name=_load().get("name") or "")
    return t + (" " + i18n.t("gate_topic_who", lang, who=who) if who else "")


def poll(cid, out, lang):
    """The chat page's answer, as this person may have it."""
    if not on():
        return
    inn = inside(cid)
    out["gate"] = {"in": inn, "keepers": [n for n, _, _ in gatekeepers()], "me": gatekeeper(cid)}
    if out["gate"]["me"] and held():
        out["gate"]["page"] = "/p/" + _load()["by"] + "/"
    if inn:
        return
    who = people(cid, out.get("people") or [])
    nicks = [p[0] for p in who]
    out["people"], out["users"], out["stumps"] = who, sorted(nicks), []
    out["renamed"] = {a: b for a, b in (out.get("renamed") or {}).items() if b in nicks or b == out.get("nick")}
    if "arriving" in out:
        out["arriving"] = []


# -- the modules --------------------------------------------------------------------

_PACK_MODULE = {"fservbot": "files"}
_ALWAYS = ("stumpid",)               # (who someone is: the gate asks it)


def open_to(module):
    m = (_load().get("mods") or {}).get(module)
    return m if m in OPEN_TO else DEFAULT.get(module, "tribe")


def offers(cid, module):
    """Does this module show, and answer, for this person?"""
    if not on() or module is None:
        return True
    if module == _load().get("by"):
        return True                       # the gate's own pages say who they're for
    module = _PACK_MODULE.get(module, module)
    if module in _ALWAYS or module == "chat":
        return True
    o = open_to(module)
    return o == "all" or (o == "tribe" and inside(cid))


def _of_path(path):
    bare = path.split("?", 1)[0]
    if bare in ("/tools", "/tool", "/tools.json") or bare.startswith("/tools/"):
        return "tools"
    if bare.startswith("/p/"):
        return bare[3:].split("/", 1)[0]
    import features
    return features.feature_for_path(path)


def path_blocked(cid, path):
    return on() and not path.startswith("/admin") and not offers(cid, _of_path(path))


def _task():
    try:
        import conn
        return id(conn._current())
    except Exception:
        return None


def asks(cid):
    """Whose request this task is answering (None: done)."""
    t = _task()
    if cid is None:
        _asking.pop(t, None)
    else:
        _asking[t] = cid


def who():
    return _asking.get(_task())


def here(module):
    """offers(), for whoever the page being made is for."""
    return not on() or offers(who(), module)


def card(plugin):
    """Does this pack's card show on the home page of whoever asks?"""
    if not on():
        return True
    if plugin == _load().get("by"):
        return bool(_ask("card", who()))
    return here(plugin)


# -- what someone in the lobby types --------------------------------------------------

_FREE = ("help", "?", "nick", "names", "who", "clear", "me", "rooms", "auth", "whoami", "admin", "people", "sync")


def refusal(lang):
    import i18n
    return "⊘ " + i18n.t("gate_members", lang)


def shut_text(lang):
    import i18n
    return "⊘ " + i18n.t("gate_shut", lang)


def line(cid, room, text, lang):
    """None: let it through (the line is for the lobby, or about it); else
    what to answer."""
    import rrc, i18n
    if inside(cid):
        return None
    if shut(cid) and text.lower().split(" ", 1)[0] not in ("/auth", "/whoami", "/admin", "/nick"):
        return [shut_text(lang)]
    if text[:1] != "/":
        return None
    bits = text[1:].split(None, 2)
    cmd = bits[0].lower() if bits else ""
    if cmd in _FREE:
        return None
    mine = lobby_of(cid)
    if cmd in ("join", "j", "part"):
        want = rrc.clean_room(bits[1]) if len(bits) > 1 and cmd != "part" else mine
        if want and rrc.canon(want) == mine:
            return [rrc.tok_already(mine, i18n.t("join_already", lang, room=mine))]
        return [refusal(lang)]
    if cmd == "topic":
        return None if len(bits) == 1 else [refusal(lang)]
    if cmd in ("msg", "m", "w"):
        if len(bits) < 3:
            return None                    # (its usage)
        body = bits[2].strip()
        ok = (may_seal(cid, bits[1], rrc.sealed_to(body)) if body.startswith(rrc.SEALED_PREFIX)
              else sees_nick(cid, bits[1]))
        return None if ok else [rrc.no_such(bits[1])]
    if cmd in ("board", "post"):
        return None if offers(cid, "billboard") else [refusal(lang)]
    import plugins
    e = plugins._commands.get(cmd)
    if e is not None and offers(cid, e["plugin"]):
        return None
    return [refusal(lang)]
