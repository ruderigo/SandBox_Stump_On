# Project Stump -- arrivals.py
#
# Starting, meeting, being recognised (1.0.0-beta.153; design approved by
# Rodrigo, 24 and 25 Dec: claude/design-arrivals.md in the project).
#
# When a Stump starts, its web chat waits, behind a loading screen, for the
# other Stumps on its Wi-Fi: those that answered "who's a Stump here?"
# (discovery.knock_round). It opens at the first of: every one connected;
# nobody there, after LOOKS looks; OPEN_S seconds. Later, a Stump that comes
# is listed with an hourglass until it's connected, and said once in #main.
#
# Only the browser's chat waits. Apps, LoRa and what this Stump relays for
# others (two FireFlies talking through it) never do.
#
# The answers to that question aren't signed: anything on the Wi-Fi can send
# one. So they decide nothing but this: a name with an hourglass, and up to
# OPEN_S seconds of wait at a start. Being connected is read from what is
# signed (the Stump's beacon) and from the road to it.

import steady

OPEN_S = 30                 # the chat opens by then, whoever is missing
LOOKS = 2                   # looks around with nobody there before it opens
MAX_WAITING = 16            # Stumps listed as arriving, at most
FORGET_S = 180              # arriving, never connected, and not answering any more: off the list
SAY_AGAIN_S = 3600          # a Stump that comes and goes is said once in this time
SAY_MAX, SAY_WINDOW_S = 6, 600      # lines about arrivals, all Stumps together

_a = {"t0": None, "looks": 0, "open": None, "why": None, "last": None}
_seen = {}                  # LXMF hex -> {"name", "at" (last answer), "first", "up": when connected or None}
_said = {}                  # LXMF hex -> when its coming was last said
_lines = []                 # when the last lines were said


def begin(now=None):
    """The program runs: the count starts."""
    _a.update(t0=steady.s() if now is None else now, looks=0, open=None, why=None, last=None)
    _seen.clear()
    _said.clear()
    del _lines[:]


def _age():
    return 0 if _a["t0"] is None else steady.s() - _a["t0"]


def _is_connected(h):
    """A Stump by its beacon (signed), whose name came with it, and a Wi-Fi
    road to it."""
    try:
        import rrc, rrc_mesh, discovery
        return (rrc.is_stump(h) and h in discovery._known
                and rrc_mesh._sibling_iface(bytes.fromhex(h)) is not None)
    except Exception:
        return False


def answered(card):
    """A Stump on this Wi-Fi answered the question (its STUMP? card)."""
    import rrc
    h = str(card.get("lxmf") or "").lower()
    if len(h) != 32 or not all(c in "0123456789abcdef" for c in h) or h == ((rrc.NODE or {}).get("lxmf") or "").lower():
        return
    now = steady.s()
    e = _seen.get(h)
    if e is None:
        if len(_seen) >= MAX_WAITING:
            old = [k for k in _seen if not _seen[k]["up"]] or list(_seen)
            _seen.pop(min(old, key=lambda k: _seen[k]["at"]))
        e = _seen[h] = {"name": "", "first": now, "up": None}
        if _is_connected(h):
            e["up"] = now               # met before it was asked: nothing to say
        elif _a["open"] is not None:
            _say(h, rrc.clean_nick(str(card.get("name") or "")), "joining")
    e["at"] = now
    e["name"] = rrc.clean_nick(str(card.get("name") or "")) or h[:8]


def looked():
    """One look around is over."""
    _a["looks"] += 1


def nobody_to_ask():
    """No Wi-Fi joined, or a chain: no one to wait for."""
    _a["looks"] = LOOKS


def _say(h, name, what):
    """One line in #main, for everyone here: "joining", then "connected"."""
    import rrc
    now = steady.s()
    _lines[:] = [t for t in _lines if now - t < SAY_WINDOW_S]
    if what == "joining":
        if h in _said and now - _said[h] < SAY_AGAIN_S or len(_lines) >= SAY_MAX or not name:
            return
        if len(_said) >= 64:
            _said.pop(min(_said, key=_said.get))
        _said[h] = now
        _seen_line(h, True)
    _lines.append(now)
    m = rrc.system(rrc.DEFAULT_ROOM, ("⏳ " if what == "joining" else "🪵 ") + name)
    if m is not None:
        m["arrival"] = [what, name]     # (the page says it in its reader's language)


_pair = set()               # Stumps whose "joining" was said, "connected" to come


def _seen_line(h, on):
    if on:
        _pair.add(h)
    elif h in _pair:
        _pair.discard(h)
        return True
    return False


def tick():
    """Every second or so: who is connected now, and whether the chat opens."""
    now = steady.s()
    for h in list(_seen):
        e = _seen[h]
        if e["up"] is None and _is_connected(h):
            import discovery
            e["up"] = now
            e["name"] = _name_of(h) or e["name"]
            if _a["open"] is None:
                _a["last"] = [e["name"], int(_age())]
            elif _seen_line(h, False):
                _say(h, e["name"], "connected")
        elif e["up"] is None and now - e["at"] > FORGET_S:
            _seen.pop(h)
            _pair.discard(h)
        elif e["up"] is not None and not _is_connected(h):
            _seen.pop(h)                # gone: if it comes back, it arrives again
    if _a["open"] is None:
        late = [e["name"] for e in _seen.values() if e["up"] is None]
        if _age() >= OPEN_S:
            _open("late" if late else "time", late)
        elif _a["looks"] >= LOOKS and not late:
            _open("synced" if _seen else "alone", late)


def _name_of(h):
    try:
        import discovery, rrc
        return rrc.clean_nick(discovery._known[h]["name"])
    except Exception:
        return ""


def _open(why, late):
    _a["open"], _a["why"] = int(_age()), why
    if why == "alone":
        text = "no other Stump on this Wi-Fi"
    elif why == "synced":
        text = "connected to " + ", ".join("%s (%d s)" % (e["name"], e["up"] - _a["t0"]) for e in _seen.values())
    elif late:
        text = "still waiting for " + ", ".join(late)
    else:
        text = "time's up"
    print("[arrivals] the chat opens after %d s: %s" % (_a["open"], text))
    try:
        import keepalive
        keepalive.note_sync(summary())
    except Exception:
        pass


def ready():
    """Whether the web chat is open. A program that never called begin()
    (a test, a tool) has nothing to wait for."""
    if _a["t0"] is None or _a["open"] is not None:
        return True
    if _age() >= OPEN_S or _a["looks"] >= LOOKS:
        tick()                          # (nobody to wait for: open now, not at the loop's next turn)
    return _a["open"] is not None


def screen():
    """What the loading screen shows: [[name, connected], ...]."""
    return sorted([e["name"], e["up"] is not None] for e in _seen.values())


def arriving():
    """The Stumps to list with an hourglass."""
    return sorted(set(e["name"] for h, e in _seen.items() if e["up"] is None))


def is_arriving(h):
    e = _seen.get(h)
    return e is not None and e["up"] is None


def summary():
    """For /admin's starts card: {"s", "why", "n", "last"} once open."""
    if _a["open"] is None:
        return None
    n = len([1 for e in _seen.values() if e["up"] is not None])
    return {"s": _a["open"], "why": _a["why"], "n": n, "last": (_a["last"] or [None])[0]}


async def loop():
    import uasyncio as asyncio
    while True:
        try:
            tick()
        except Exception as e:
            print("[arrivals]", e)
        try:
            import rrc_mesh
            rrc_mesh._let_in(steady.s())      # the waiting area: whoever is introduced, or waited enough
        except Exception as e:
            print("[arrivals] waiting area:", e)
        await asyncio.sleep(1 if _a["open"] is None else 2)
