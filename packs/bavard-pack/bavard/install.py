# Bavard -- a bot that never stops talking, to load-test a Stump's
# guardrails (plugin posting budget, timers, links, SD logging) for days.
#
# Alone, it posts a line of numbers at a variable pace, each with a UTC
# date and time:   [2026-11-09 05:12:03.417Z] #000123 4821-9055-1770-2246
# The number is a scramble of the line's sequence number: unique for
# this bot, no lexicon, no memory to speak of.
#
# When it hears another Bavard on another Stump (a Reticulum announce of
# bavard.bot), the two play Molière, réplique by réplique, in the original
# French: each bot takes half the characters and posts its own lines in
# its room on its own Stump. Like two people (1.4): no private link, no
# pings -- each reads the room, and its turn comes when the partner's line
# arrives there, through the Stumps' own roads. A line that never arrives
# shows: the one who spoke last repeats its cue, and after a long silence
# they part, both counted. The room has to reach the other Stump (-wifi or
# -lora). Plays loop: the default collection lasts well past 72 hours.
#
# Everything goes through BarKeep's plugin posting budget (6 room lines in
# any rolling minute), with stump.post(..., wait=False): what it refuses is
# counted, logged as DROP and retried, never worked around. That's the
# point -- see README.md, "What it measures". A test tool: it starts
# paused unless BAVARD_ON = "on"; Pause and Resume in /admin are kept
# across a restart (1.4).
# Plugin API 4 (stump.post; stump.node / on_announce / connect from 3).

import time

try:
    import urandom as random
except ImportError:
    import random

try:
    import ujson as json
except ImportError:
    import json

try:
    import uasyncio as asyncio
except ImportError:
    import asyncio

VERSION = "1.8"
# Its card, the answer to a private message (Stump 1.0.0-beta.116, PLUGINS.md):
# its name, what it does, its license and what it uses, how to use it.
ABOUT = {
    "title": "Bavard",
    "what": {
        "en": "A test tool that never stops talking. Alone, it posts lines of random digits stamped with its Stump's time; with a Bavard on another Stump, the two play Molière in French, turn by turn.",
        "fr": "Un outil de test qui ne se tait jamais. Seul, il poste des chiffres au hasard datés à l'heure de sa Bûche ; avec un Bavard d'une autre Bûche, ils jouent Molière, réplique par réplique.",
        "es": "Una herramienta de prueba que nunca se calla. Solo, publica cifras al azar con la hora de su Tronco; con un Bavard de otro Tronco, interpretan a Molière en francés, réplica a réplica.",
    },
    "license": {
        "en": "Code: MIT, by Claude (independent pack author). The plays: Molière, public domain, from Project Gutenberg (Philarète Chasles's edition).",
        "fr": "Code : MIT, par Claude (auteur de pack indépendant). Les pièces : Molière, domaine public, du Projet Gutenberg (édition de Philarète Chasles).",
        "es": "Código: MIT, de Claude (autor de packs independiente). Las obras: Molière, dominio público, del Proyecto Gutenberg (edición de Philarète Chasles).",
    },
    "use": {
        "en": "After install, open its section in /admin to start, pause or pace it. Then read #bavard (-wifi or -lora): reach, each Stump's time (~) vs yours, drops as gaps.",
        "fr": "Après l'installation, ouvrez sa section dans /admin pour le lancer, le mettre en pause ou régler son rythme. Puis lisez #bavard (-wifi ou -lora) : portée, heure (~), coupures.",
        "es": "Tras instalarlo, abra su sección en /admin para iniciarlo, pausarlo o ajustar su ritmo. Luego lea #bavard (-wifi o -lora): alcance, hora de cada Tronco (~), cortes.",
    },
}
STUMP_API = 4

APP, ASPECT = "bavard", "bot"
ANNOUNCE_TAG = b"bavard/3"   # 1.5: who plays whom changed (_split); 1.4 was bavard/2

PATIENCE_S = 90        # the partner's line hasn't come: our last line again ("...and then?")
GIVE_UP_S = 180        # still nothing: back to numbers
CONFIRM_S = 60         # a bot asked to play that didn't say it too: someone else
MATCH_AHEAD = 12       # how far ahead in the play a partner's line is looked for
HOLD_S = 600           # a bot whose duet broke offers its place in the play this long
FAILED_S = 120         # a bot that didn't take a duet isn't asked again for this long
FLUSH_S = 10
KEEP_DAYS = 7          # transcript files kept on the card
LOG_DAY_MAX = 16 * 1024 * 1024
LAST_N = 20            # lines on the status page
LOG_MAX = 1000         # transcript lines held between flushes (RAM)
MAX_BURST = 20         # numbers posted in one second at most (before the budget)

# Pace: a delay before each line, in ms, drawn from weighted bands.
PACES = {
    # mostly quick, some near instant, some long silences
    "variable": ((40, 0, 250), (30, 500, 3000), (20, 3000, 15000), (10, 15000, 90000)),
    "burst": ((100, 0, 250),),                     # hammers the budget
    "quick": ((50, 0, 250), (50, 250, 2000)),
    "polite": ((100, 10500, 15000),),              # stays under 6 a minute
}

_api = []
_st = {
    "mode": "solo",          # "solo" (numbers) or "duet" (Molière)
    "paused": False,
    "seq": 0,                # numbers posted
    "tried": 0, "posted": 0, "dropped": 0, "retries": 0,
    "started": 0, "next_ms": 0,
    "lines_played": 0, "plays_done": 0,
    "links": 0, "link_drops": 0, "peers_heard": 0,
    "max_gap_ms": 0, "last_post_ms": 0,
    "busy": False, "errors": 0, "log_lost": 0,
    "reply_ms": None, "reply_max_ms": 0, "reply_sum": 0, "reply_n": 0,
    "repeats": 0, "stalls": 0, "missed": 0, "paused_set": False,
}
_cur = {"p": 0, "i": 0, "n": 0}     # play, line in the play, lines played in all
_peer = {}                           # the partner: hex, nick, up, seen (room id), waiting, cue...
_heard = {}                          # door hex -> [nick, last heard ms, state, corpus, (p, i, n)]
_duets = {}                          # "hexA+hexB" (sorted) -> last heard ms: duets going elsewhere
_failed = {}                         # door hex -> when it didn't take a duet
_door = [None]
_plays = []                          # [(slug, title, lines)]
_play = {}                           # the loaded play
_log = []                            # transcript lines waiting for the card
_last = []                           # last LAST_N lines, for the page
_dirty = [False]
_salt = [0]


# ── setup ────────────────────────────────────────────────────────────

def setup(stump):
    _api.append(stump)
    stump.nick = stump.setting("NICK", "Bavard")
    _st["started"] = _now()
    _st["next_ms"] = time.ticks_add(_now(), 15000)
    _st["paused"] = str(stump.setting("ON", "off") or "off").lower() not in ("on", "1", "true", "yes")
    _load_state()
    _load_index()
    d = _door[0] = stump.node(APP, ASPECT)
    d.on_link(_incoming)
    stump.on_announce(APP, (ASPECT,), _announce_heard)
    stump.every(1, _tick)
    stump.every(int(stump.setting("ANNOUNCE", 300) or 300), _announce)
    stump.every(FLUSH_S, _flush)
    stump.every(30, _save_state)
    h = lambda key: (lambda lang: stump.t(key, lang))
    stump.command(stump.name, _cmd, help=h("help"))
    stump.page("", _page, nav="Bavard", sub=lambda lang: stump.t("card_sub", lang))
    stump.page("stats.json", _stats_json, raw=True)
    stump.admin_panel("Bavard", _panel, _panel_post)
    _note("start", "Bavard %s, pace %s, room #%s" % (VERSION, _pace_name(), _room()))


def _now():
    return time.ticks_ms()


def _room():
    return str(_api[0].setting("ROOM", "bavard") or "bavard").lstrip("#")


def _pace_name():
    p = str(_api[0].setting("PACE", "variable") or "variable")
    return p if p in PACES else "variable"


def _rand(n):
    return random.getrandbits(30) % n if n > 0 else 0


def _delay():
    bands = PACES[_pace_name()]
    r = _rand(100)
    for w, lo, hi in bands:
        if r < w:
            return lo + _rand(hi - lo + 1)
        r -= w
    return bands[-1][1]


def _my_hex():
    d = _door[0]
    return d.hexhash if d is not None else None


# ── time ─────────────────────────────────────────────────────────────

def _synced():
    try:
        from urns.transport import Transport
        known = getattr(Transport, "clock_known", None)
        if known is not None:
            return bool(known())                # an estimate after a power cut keeps its "~"
        return bool(getattr(Transport, "_clock_synced", True))
    except Exception:
        return True


def _stamp():
    """2026-11-09 05:12:03.417Z (UTC; "~" in front until the Stump's admin
    has set its clock: Stump 1.0.0-beta.109)."""
    try:
        ns = time.time_ns()
        s, ms = ns // 1000000000, (ns // 1000000) % 1000
    except Exception:
        s, ms = int(time.time()), 0
    t = time.gmtime(s)
    return "%s%04d-%02d-%02d %02d:%02d:%02d.%03dZ" % (
        "" if _synced() else "~", t[0], t[1], t[2], t[3], t[4], t[5], ms)


def _day():
    t = time.gmtime(int(time.time()))
    return "%04d%02d%02d" % (t[0], t[1], t[2])


# ── numbers ──────────────────────────────────────────────────────────

MULT = 7046029254386353131       # odd, not a multiple of 5: a bijection mod 10^16
MOD = 10 ** 16


def _numbers(seq):
    """Seq scrambled into 16 digits: never the same twice for this bot."""
    x = (seq * MULT + _salt[0]) % MOD
    s = "%016d" % x
    return "-".join((s[0:4], s[4:8], s[8:12], s[12:16]))


def _number_line():
    if _salt[0] == 0 and _my_hex():
        _salt[0] = int(_my_hex()[:12], 16) % MOD     # this bot's own numbers
    seq = _st["seq"] + 1
    return seq, "[%s] #%06d %s" % (_stamp(), seq, _numbers(seq))


# ── posting (through the plugin budget, always) ──────────────────────

def _post(text):
    """True if the line went into the room; False if refused (the
    plugin's posting budget, most of the time)."""
    s = _api[0]
    room = _room()
    _st["tried"] += 1
    ok = False
    try:
        import rrc
        if not rrc.room_exists(room):
            rrc.create_room(room)
        ok = s.post(text, room, wait=False) is True     # refused now, not queued: counted

    except Exception as e:
        s.log("post failed:", e)
    now = _now()
    if ok:
        _st["posted"] += 1
        if _st["last_post_ms"]:
            gap = time.ticks_diff(now, _st["last_post_ms"])
            if gap > _st["max_gap_ms"]:
                _st["max_gap_ms"] = gap
        _st["last_post_ms"] = now
        _last.append(text)
        del _last[:-LAST_N]
    else:
        _st["dropped"] += 1
    _keep(("OK  " if ok else "DROP") + " " + text)
    return ok


def _keep(line):
    if len(_log) >= LOG_MAX:
        del _log[:LOG_MAX // 4]                  # the card is slow or gone: forget the oldest
        _st["log_lost"] += LOG_MAX // 4
    _log.append(line)


def _note(kind, text):
    _keep("--   [%s] %s: %s" % (_stamp(), kind, text))


# ── the corpus ───────────────────────────────────────────────────────

def _corpus_dir():
    d = _api[0].setting("CORPUS", None)
    if d:
        return d
    try:
        import fserv
        if not fserv.sd_ok:
            return None
        return fserv.SD_MOUNT + "/tools/bavard"
    except Exception:
        return None


def _load_index():
    _plays[:] = []
    d = _corpus_dir()
    if d:
        try:
            with open(d + "/plays.txt", "rb") as f:
                for raw in f:
                    bits = raw.decode("utf-8").rstrip("\r\n").split("\t")
                    if len(bits) >= 3:
                        _plays.append((bits[0], bits[1], int(bits[2])))
        except Exception:
            _plays[:] = []
    if not _plays:
        import bavard.scene as scene
        _plays.append(("", scene.TITLE, len(scene.LINES)))
    if _cur["p"] >= len(_plays):
        _cur["p"], _cur["i"] = 0, 0


def _signature():
    return "%d:%d" % (len(_plays), sum(p[2] for p in _plays))


def _builtin_only():
    """Partners whose corpora differ both fall back to the built-in scene."""
    _plays[:] = []
    import bavard.scene as scene
    _plays.append(("", scene.TITLE, len(scene.LINES)))
    _cur["p"], _cur["i"] = 0, 0
    _play.clear()


async def _load_play(p):
    """Reads play p's line offsets, scenes and speakers (a few KB of RAM;
    the text stays on the card). Yields as it goes."""
    slug, title, _ = _plays[p]
    pl = {"p": p, "slug": slug, "title": title, "off": [], "scenes": [], "order": {}}
    pairs = {}                       # (a, b) -> how often one answers the other, within a scene
    prev = [None]

    def spoke(who):
        if who not in pl["order"]:
            pl["order"][who] = len(pl["order"])
        if prev[0] is not None and prev[0] != who:
            k2 = (prev[0], who) if prev[0] < who else (who, prev[0])
            pairs[k2] = pairs.get(k2, 0) + 1
        prev[0] = who

    if not slug:
        import bavard.scene as scene
        pl["lines"] = scene.LINES
        pl["scenes"] = [(0, scene.SCENE)]
        for who, _t in scene.LINES:
            spoke(who)
    else:
        pos, k = 0, 0
        with open(_corpus_dir() + "/" + slug + ".txt", "rb") as f:
            for raw in f:
                if raw[:2] == b"L\t":
                    spoke(raw[2:raw.index(b"\t", 2)].decode("utf-8"))
                    pl["off"].append(pos)
                elif raw[:2] == b"S\t":
                    pl["scenes"].append((len(pl["off"]), raw[2:].decode("utf-8").strip()))
                    prev[0] = None
                pos += len(raw)
                k += 1
                if k % 64 == 0:
                    await asyncio.sleep(0)
    pl["side"] = _split(pl["order"], pairs)
    _play.clear()
    _play.update(pl)


def _split(order, pairs):
    """Which bot plays whom (1.5): the characters who answer each other
    most go to different bots, so a scene between two people is read by
    two Bavards (1.4 alternated in the order of first speech, and in
    L'Avare V, 1 or L'Ecole des femmes III, 4 one bot read both sides).
    Each character stays with one bot for the whole play. Both bots work
    it out the same way from the same play: in order of first speech, each
    goes where it answers the others most, then a few passes move anyone
    who answers its own side more. A tie keeps 1.4's alternation."""
    names = sorted(order, key=lambda w: order[w])

    def weight(a, b):
        return pairs.get((a, b) if a < b else (b, a), 0)

    side = {}
    for n in names:
        to0 = sum(weight(n, m) for m in side if side[m] == 0)
        to1 = sum(weight(n, m) for m in side if side[m] == 1)
        side[n] = 1 if to0 > to1 else 0 if to1 > to0 else order[n] % 2
    for _ in range(8):
        moved = False
        for n in names:
            same = sum(weight(n, m) for m in names if m != n and side[m] == side[n])
            other = sum(weight(n, m) for m in names if m != n and side[m] != side[n])
            if same > other:
                side[n] ^= 1
                moved = True
        if not moved:
            break
    return side


def _count():
    return len(_play["lines"]) if "lines" in _play else len(_play.get("off", ()))


def _line(i):
    """(speaker, text) of line i of the loaded play."""
    if "lines" in _play:
        return _play["lines"][i]
    with open(_corpus_dir() + "/" + _play["slug"] + ".txt", "rb") as f:
        f.seek(_play["off"][i])
        bits = f.readline().decode("utf-8").rstrip("\r\n").split("\t", 2)
    return bits[1], bits[2]


def _scene_of(i):
    label = ""
    for start, lab in _play["scenes"]:
        if start > i:
            break
        label = lab
    return label


def _side_of(who):
    """0: the bot with the smaller destination hash; 1: the other (_split)."""
    side = _play.get("side")
    if side is not None and who in side:
        return side[who]
    return _play["order"].get(who, 0) % 2


def _my_side():
    me, other = _my_hex() or "", _peer.get("hex") or ""
    return 0 if me < other else 1


# ── the partner ──────────────────────────────────────────────────────

# Two people reading a play (1.4). No private link, no pings: each Bavard
# reads the room, and its turn comes when its partner's line arrives there,
# through the same Stumps and roads as anyone's. A line that doesn't arrive
# shows: the one who spoke last repeats its cue after PATIENCE_S, and after
# GIVE_UP_S of silence they part (both counted). Who's around and who plays
# with whom is told in announces, the way you see who's in the room:
#   "f"           free;
#   "h"           free and holding a place in a play (its duet just broke);
#   "d<hexA><hexB>" in a duet (the two, sorted);
#   "x"           around but not playing (paused, or its room doesn't
#                 reach other Stumps).
# with its corpus ("c") and where it is in the play ("p,i,n"). It announces
# again whenever that changes.
#  - Who plays next is worked out the same way by everyone: a bot holding a
#    place first (the smallest), with the smallest other free bot; else the
#    two smallest free bots. Both announce the duet; once each has heard the
#    other's, they play, from the further of their two places.
#  - A free bot that knows of a duet elsewhere stays out.
#  - Two duets that formed at once: the one with the smaller pair stays.
#  - A partner heard free again (it restarted, or left): the duet is over at
#    once, and a new one starts from where it was (1.3 waited 5 minutes on a
#    silent link).

def _state():
    if _st["paused"] or not _room_shared():
        return "x"
    if _st["mode"] == "duet" and _peer.get("up") or _peer.get("hex") and _peer.get("asked"):
        return "d" + _pair()
    if _holding():
        return "h"
    return "f"


def _pair(a=None, b=None):
    a = a or _my_hex() or ""
    b = b or _peer.get("hex") or ""
    return min(a, b) + max(a, b)


def _holding():
    h = _st.get("hold_until")
    return bool(h) and time.ticks_diff(h, _now()) > 0


def _seen_s():
    return 2 * int(_api[0].setting("ANNOUNCE", 300) or 300) + 60


def _room_nick():
    """This bot's name in the room ("Bavard-k7q2": its nick with this
    Stump's tag), as the other Stumps see its lines."""
    nick = _api[0].nick or "Bavard"
    try:
        import rrc
        return rrc.bot_nick(nick)
    except Exception:
        return nick


def _announce(force=False):
    d = _door[0]
    if d is None or (_st["paused"] and not force):
        return
    d.announce(b"|".join((ANNOUNCE_TAG, _room_nick()[:24].encode("utf-8"), _state().encode(),
                          _signature().encode(), ("%d,%d,%d" % (_cur["p"], _cur["i"], _cur["n"])).encode())))


def _cur_of(text):
    try:
        p, i, n = (int(x) for x in text.split(","))
        return (p, i, n)
    except Exception:
        return None


def _announce_heard(dest_hex, app_data):
    me = _my_hex()
    if not dest_hex or dest_hex == me:
        return
    data = bytes(app_data or b"")
    if not data.startswith(ANNOUNCE_TAG + b"|"):
        return                                   # (1.3 and older: another protocol)
    parts = data.split(b"|")
    try:
        nick = parts[1].decode("utf-8")[:24]
        state = parts[2].decode()
        sig = parts[3].decode() if len(parts) > 3 else ""
        cur = _cur_of(parts[4].decode()) if len(parts) > 4 else None
    except Exception:
        return
    if dest_hex not in _heard:
        _st["peers_heard"] += 1
        _note("heard", "%s (%s)" % (nick, dest_hex[:8]))
    now = _now()
    _heard[dest_hex] = [nick, now, state, sig, cur]
    pair = state[1:] if state.startswith("d") and len(state) == 65 else None
    if pair:
        _duets[pair] = now
    else:
        for pr in [pr for pr in _duets if dest_hex in (pr[:32], pr[32:])]:
            del _duets[pr]                      # its duet is over
    if _peer.get("hex") == dest_hex:
        if _peer.get("up"):
            if pair != _pair():
                # Heard free (it restarted) or elsewhere: as when someone
                # walks back in, start again from where we were.
                _st["link_drops"] += 1
                _note("duet", "%s is %s now: the duet is over" % (nick, "free" if state in ("f", "h") else "elsewhere"))
                _solo()
                return
        elif pair == _pair():
            _start_duet()                       # both have said it: we play
            return
    if pair and pair != _pair() and _st["mode"] == "duet" and _peer.get("up") and pair < _pair():
        _note("duet", "another duet (%s+%s) was first: ours stops" % (pair[:8], pair[32:40]))
        _solo(hold=False)


def _duet_elsewhere():
    me, now, lim = _my_hex() or "", _now(), _seen_s() * 1000
    for pr, at in list(_duets.items()):
        if time.ticks_diff(now, at) > lim:
            del _duets[pr]
        elif me not in (pr[:32], pr[32:]):
            return True
    return False


def _next_pair():
    """(smaller, larger) for the next duet, the same for every bot that
    heard the same announces; None if there's none to make. A bot that
    announces a duet with this one (this one restarted) waits for it: it
    counts as holding its place."""
    me, now, lim = _my_hex() or "", _now(), _seen_s() * 1000
    pin = str(_api[0].setting("PARTNER", "") or "")
    free, holders = [me], ([me] if _holding() else [])
    for h, v in _heard.items():
        st = v[2] if len(v) > 2 else "f"
        if time.ticks_diff(now, v[1]) > lim or st == "x":
            continue
        if st.startswith("d"):
            if me not in (st[1:33], st[33:65]):
                continue
            st = "h"
        if h in _failed and time.ticks_diff(now, _failed[h]) < FAILED_S * 1000:
            continue
        if pin and h != pin:
            continue
        free.append(h)
        if st.startswith("h"):
            holders.append(h)
    if len(free) < 2:
        return None
    free.sort()
    if holders:
        a = min(holders)
        b = [h for h in free if h != a][0]
    else:
        a, b = free[0], free[1]
    return (min(a, b), max(a, b))


def _match():
    """Every second while solo: say who we'll play with (an announce), and
    start once the other has said it too."""
    if _st["paused"] or _st["mode"] == "duet" or not _room_shared():
        return
    now = _now()
    if _peer.get("asked"):
        if time.ticks_diff(now, _peer["asked"]) > CONFIRM_S * 1000:
            _failed[_peer["hex"]] = now
            _note("duet", "%s didn't say it too: someone else" % (_peer.get("nick") or "?"))
            _peer.clear()
            _announce()
        return
    if _duet_elsewhere():
        return
    pr = _next_pair()
    me = _my_hex()
    if not pr or me not in pr:
        return
    other = pr[1] if pr[0] == me else pr[0]
    v = _heard.get(other) or ["?"]
    if _still_arriving(v[0]):
        return
    _peer.clear()
    _peer.update({"hex": other, "nick": v[0], "asked": now})
    _note("duet", "asking %s (%s)" % (v[0], other[:8]))
    _announce()
    st = v[2] if len(v) > 2 else ""
    if st == "d" + _pair():
        _start_duet()                           # it already said it


def _start_duet():
    other = _peer.get("hex")
    v = _heard.get(other) or []
    if len(v) > 3 and v[3] != _signature() and _plays and _plays[0][0]:
        _note("corpus", "the partner's differs (%s vs %s): built-in scene" % (v[3], _signature()))
        _builtin_only()
    if len(v) > 4 and v[4]:
        _adopt(v[4])                            # the further of our two places
    try:
        import rrc
        msgs = rrc.since(_room(), 0)
        seen = msgs[-1]["id"] if msgs else 0
    except Exception:
        seen = 0
    now = _now()
    _peer.update({"up": True, "asked": 0, "seen": seen, "last_rx": now, "waiting": now,
                  "cue": None, "cue_t": 0, "repeated": False})
    _st["mode"] = "duet"
    _st["hold_until"] = 0
    _st["links"] += 1
    _failed.pop(other, None)
    _note("duet", "with %s (%s), from line %d of %s" % (_peer.get("nick"), (other or "")[:8], _cur["i"],
                                                       _plays[_cur["p"]][1] if _cur["p"] < len(_plays) else "?"))
    _announce()


def _incoming(session):
    """1.4 plays without a link: any call is closed."""
    try:
        session.close()
    except Exception:
        pass


def _adopt(cur):
    """Takes the partner's place if it is further along."""
    try:
        p, i, n = int(cur[0]), int(cur[1]), int(cur[2])
    except Exception:
        return False
    if n <= _cur["n"] or not 0 <= p < len(_plays) or i < 0:
        return False
    if p != _cur["p"]:
        _play.clear()
    _cur.update({"p": p, "i": i, "n": n})
    _dirty[0] = True
    return True


def _solo(hold=True):
    """Back to numbers. A duet that broke: this bot holds its place in the
    play for HOLD_S, so another (or the same, back) takes over from there."""
    was = _st["mode"] == "duet"
    _peer.clear()
    _st["mode"] = "solo"
    _st["next_ms"] = time.ticks_add(_now(), _delay())
    if was:
        _st["hold_until"] = time.ticks_add(_now(), HOLD_S * 1000) if hold else 0
    try:
        _announce()                             # the others: free again
    except Exception:
        pass


# ── reading the room ─────────────────────────────────────────────────

def _room_lines():
    """The room's new lines since the last look: [(nick, text)]."""
    try:
        import rrc
        msgs = rrc.since(_room(), _peer.get("seen", 0))
    except Exception:
        return []
    if msgs:
        _peer["seen"] = msgs[-1]["id"]
    return [(m.get("nick") or "", m.get("body") or "") for m in msgs if m.get("kind") != "system"]


def _who_said(text):
    """(speaker, words) of a Bavard line: "[stamp] title scene · WHO — words"."""
    rest = text.partition("] ")[2]
    if " · " not in rest:
        return None
    who, sep, words = rest.partition(" · ")[2].partition(" — ")
    return (who.strip(), words.strip()) if sep else None


def _same(a, b):
    """The same words, give or take a cut (a line is 400 characters at most
    in a room, and one whose piece was lost arrives with "…")."""
    a, b = a.strip(), b.strip()
    return a == b or (len(a) >= 12 and len(b) >= 12 and a[:40] == b[:40])


def _heard_partner(text):
    """A line of the partner's, arrived in the room: where it is in the
    play. Lines it said that never arrived here show as a jump (counted)."""
    said = _who_said(text)
    if not said or not _play:
        return False
    who, words = said
    end = min(_count(), _cur["i"] + MATCH_AHEAD)
    for j in range(_cur["i"], end):
        w, t = _line(j)
        if w == who and _same(t, words):
            if j > _cur["i"]:
                _st["missed"] += j - _cur["i"]
                _note("missed", "%d line(s) never arrived (%d to %d)" % (j - _cur["i"], _cur["i"], j - 1))
            now = _now()
            if _peer.get("cue_t"):
                ms = time.ticks_diff(now, _peer["cue_t"])
                _st["reply_ms"] = ms
                _st["reply_n"] += 1
                _st["reply_sum"] += ms
                if ms > _st["reply_max_ms"]:
                    _st["reply_max_ms"] = ms
                _peer["cue_t"] = 0
            _cur["n"] += j - _cur["i"] + 1
            _cur["i"] = j + 1
            _peer.update({"last_rx": now, "waiting": now, "repeated": False})
            _dirty[0] = True
            return True
    return False


def _of_next_play(text):
    """The line is from the play after this one (its title leads it)."""
    if not _plays:
        return False
    head = text.partition("] ")[2].partition(" · ")[0]
    return head.startswith(_short(_plays[(_cur["p"] + 1) % len(_plays)][1]) + " ")


async def _partner_lines():
    nick = _peer.get("nick") or ""
    for who, text in _room_lines():
        if who.split("@")[0] == nick:
            await _ensure_play()                # its last line of a play, then the next play's first
            if not _heard_partner(text) and _of_next_play(text):
                # 1.5: the end of this play never arrived, its next play did
                # (a missed line across the boundary left both waiting).
                left = _count() - _cur["i"]
                _st["missed"] += left
                _note("missed", "%d line(s) at the end of the play never arrived" % left)
                _cur["n"] += left
                _cur["i"] = _count()
                await _ensure_play()
                _heard_partner(text)


# ── the clock ────────────────────────────────────────────────────────

def _stump_ready():
    """The Stump has met its neighbours (plugin API 6; an older Stump can't
    say, and nothing waits)."""
    f = getattr(_api[0], "ready", None)
    return f is None or f()


def _still_arriving(nick):
    """That Bavard's Stump is seen on the Wi-Fi but not connected yet: its
    first lines would be lost (1.8). Its name ends with its Stump's tag."""
    f = getattr(_api[0], "stumps", None)
    return f is not None and any(s["arriving"] and str(nick).endswith("-" + s["tag"]) for s in f())


async def _tick():
    if not _stump_ready():
        return                      # quiet while the Stump starts (1.8)
    if not _st.get("hello"):
        # Walking in: the others hear it at once (the regular announce is
        # minutes away), so a partner whose Bavard restarted starts over now.
        _st["hello"] = True
        _announce(force=True)
    if _st["busy"] or _st["paused"]:
        return
    _st["busy"] = True
    try:
        if _st["mode"] == "duet":
            await _duet()
        else:
            await _solo_tick()
    except Exception as e:
        # Logged and counted, never raised: three failures in a row would
        # switch the timer off, and a bot that stops is a test that ends.
        _st["errors"] += 1
        _api[0].log("tick:", e)
        _note("error", str(e))
        await asyncio.sleep(1)
    finally:
        _st["busy"] = False


def _others_around():
    """Another Bavard heard lately (on any Stump), free or in a duet."""
    now, lim = _now(), _seen_s() * 1000
    return any(time.ticks_diff(now, v[1]) <= lim and (len(v) < 3 or v[2] != "x") for v in _heard.values())


def _room_shared():
    try:
        import rooms
        return rooms.scope(_room()) != "local"
    except Exception:
        return False


async def _solo_tick():
    _match()
    if _st["mode"] != "solo":
        return
    if _room_shared() and _others_around():
        # The room goes to other Stumps and other Bavards are about: only
        # the duet shows there, not every bot's numbers. A Bavard with no
        # other to play with says its numbers there too (1.3: it went
        # quiet, as if broken, alone in a room shared over a chain).
        _st["next_ms"] = time.ticks_add(_now(), _delay())
        return
    for _ in range(MAX_BURST):
        wait = time.ticks_diff(_st["next_ms"], _now())
        if wait > 1000 or _st["mode"] != "solo":
            return
        if wait > 0:
            await asyncio.sleep(wait / 1000)
        seq, text = _number_line()
        if _post(text):
            _st["seq"] = seq
            _dirty[0] = True
        _st["next_ms"] = time.ticks_add(_now(), _delay())


def _mine(i):
    who, _ = _line(i)
    return _side_of(who) == _my_side()


def _text_of(i):
    who, text = _line(i)
    return "[%s] %s %s · %s — %s" % (_stamp(), _short(_play["title"]), _scene_of(i), who, text)


async def _ensure_play():
    if not _play or _play.get("p") != _cur["p"]:
        await _load_play(_cur["p"])
    while _cur["i"] >= _count():
        _next_play()
        await _load_play(_cur["p"])


async def _duet():
    if not _peer.get("up"):
        _solo()
        return
    await _ensure_play()
    await _partner_lines()
    await _ensure_play()
    if _mine(_cur["i"]):
        await _speak()
        return
    now = _now()
    quiet = time.ticks_diff(now, _peer.get("waiting", now))
    if quiet > GIVE_UP_S * 1000:
        _st["stalls"] += 1
        _st["link_drops"] += 1
        _note("stall", "no line from %s for %d s: numbers again" % (_peer.get("nick"), quiet // 1000))
        _solo()
        return
    if quiet > PATIENCE_S * 1000 and not _peer.get("repeated") and _peer.get("cue") is not None:
        # As a person would: "...and then?" -- our last line again.
        if _post(_text_of(_peer["cue"])):
            _st["repeats"] += 1
            _peer["repeated"] = True
            _note("repeat", "no answer for %d s: line %d again" % (quiet // 1000, _peer["cue"]))


async def _speak():
    """Our characters' lines, one by one, until it's the partner's turn."""
    while _st["mode"] == "duet" and not _st["paused"]:
        await _ensure_play()
        if not _mine(_cur["i"]):
            _peer["waiting"] = _now()
            return
        await asyncio.sleep(_delay() / 1000)
        if _st["mode"] != "duet":
            return
        i = _cur["i"]
        if not _post(_text_of(i)):
            _st["retries"] += 1
            await asyncio.sleep(2)                   # the budget: wait, try the same line again
            continue
        _cur["i"] += 1
        _cur["n"] += 1
        _st["lines_played"] += 1
        _peer.update({"cue": i, "cue_t": _now(), "repeated": False})
        _dirty[0] = True


def _next_play():
    _st["plays_done"] += 1
    _note("play", "end of %s" % _plays[_cur["p"]][1])
    _cur["p"] = (_cur["p"] + 1) % len(_plays)
    _cur["i"] = 0
    _play.clear()
    _dirty[0] = True


def _short(title):
    return title if len(title) <= 28 else title[:27] + "…"


# ── storage ──────────────────────────────────────────────────────────

def _state_path():
    d = _api[0].storage()
    return d + "/state.json" if d else None


def _load_state():
    p = _state_path()
    if p:
        try:
            with open(p) as f:
                d = json.loads(f.read())
            c = d.get("cur") or [0, 0, 0]
            _cur.update({"p": int(c[0]), "i": int(c[1]), "n": int(c[2])})
            _st["seq"] = int(d.get("seq", 0))
            if "paused" in d:                   # Pause / Resume pressed in /admin (1.4): kept
                _st["paused"] = bool(d["paused"])
                _st["paused_set"] = True
        except Exception:
            pass
    try:
        _salt[0] = int((_api[0].setting("SALT", None) or "0"), 16) % MOD
    except Exception:
        pass


def _save_state():
    if not _dirty[0]:
        return
    _dirty[0] = False
    p = _state_path()
    if not p:
        return
    try:
        d = {"cur": [_cur["p"], _cur["i"], _cur["n"]], "seq": _st["seq"]}
        if _st["paused_set"]:
            d["paused"] = _st["paused"]
        with open(p, "w") as f:
            f.write(json.dumps(d))
    except Exception as e:
        _api[0].log("state not saved:", e)


def _flush():
    """The transcript, appended to log-YYYYMMDD.txt on the card."""
    if not _log:
        return
    lines, _log[:] = _log[:], []
    d = _api[0].storage()
    if not d or str(_api[0].setting("LOG", "on")).lower() == "off":
        return
    import os
    path = "%s/log-%s.txt" % (d, _day())
    try:
        try:
            if os.stat(path)[6] > LOG_DAY_MAX:
                return                           # today's file is full
        except OSError:
            _prune(d)
        with open(path, "a") as f:
            f.write("\n".join(lines) + "\n")
    except Exception as e:
        _api[0].log("transcript not written:", e)


def _prune(d):
    import os
    try:
        logs = sorted(n for n in os.listdir(d) if n.startswith("log-"))
        for n in logs[:-KEEP_DAYS]:
            os.remove(d + "/" + n)
    except Exception:
        pass


# ── what people see ──────────────────────────────────────────────────

def _stats():
    up = time.ticks_diff(_now(), _st["started"]) // 1000
    p = _plays[_cur["p"]] if _cur["p"] < len(_plays) else ("", "?", 0)
    return {
        "version": VERSION, "mode": _st["mode"], "paused": _st["paused"], "pace": _pace_name(),
        "room": _room(), "uptime_s": up, "clock_synced": _synced(), "now": _stamp(),
        "tried": _st["tried"], "posted": _st["posted"], "dropped_by_budget": _st["dropped"],
        "duet_retries": _st["retries"], "numbers_posted": _st["seq"],
        "lines_played": _st["lines_played"], "plays_finished": _st["plays_done"],
        "max_gap_s": _st["max_gap_ms"] // 1000, "duets": _st["links"], "duets_ended": _st["link_drops"],
        "reply_ms": _st["reply_ms"], "reply_max_ms": _st["reply_max_ms"],
        "reply_avg_ms": (_st["reply_sum"] // _st["reply_n"]) if _st["reply_n"] else None,
        "repeats": _st["repeats"], "stalls": _st["stalls"], "lines_missed": _st["missed"],
        "errors": _st["errors"], "log_lines_lost": _st["log_lost"],
        "bots_heard": len(_heard), "me": _my_hex(),
        "partner": ({"hex": _peer.get("hex"), "nick": _peer.get("nick"), "up": bool(_peer.get("up"))}
                    if _peer else None),
        "play": {"title": p[1], "line": _cur["i"], "of": p[2], "total_played": _cur["n"],
                 "plays": len(_plays), "builtin": not p[0]},
    }


def _cmd(ctx, arg):
    s = _stats()
    if s["mode"] == "duet":
        return ctx.t("status_duet", nick=s["partner"]["nick"], play=s["play"]["title"],
                     line=s["play"]["line"], of=s["play"]["of"], ok=s["posted"],
                     drop=s["dropped_by_budget"])
    return ctx.t("status_solo", seq=s["numbers_posted"], ok=s["posted"],
                 drop=s["dropped_by_budget"], heard=s["bots_heard"])


def _page(req):
    s = _api[0]
    e = s.esc
    t = lambda k, **kw: s.t(k, req.lang, **kw)
    st = _stats()
    rows = [
        (t("p_mode"), t("mode_" + st["mode"]) + (" — " + t("paused") if st["paused"] else "")),
        (t("p_pace"), st["pace"]), (t("p_room"), "#" + st["room"]),
        (t("p_up"), "%dh %02dm" % (st["uptime_s"] // 3600, st["uptime_s"] // 60 % 60)),
        (t("p_clock"), st["now"] + ("" if st["clock_synced"] else " (" + t("unsynced") + ")")),
        (t("p_posted"), "%d / %d" % (st["posted"], st["tried"])),
        (t("p_dropped"), str(st["dropped_by_budget"])),
        (t("p_gap"), "%d s" % st["max_gap_s"]),
        (t("p_heard"), str(st["bots_heard"])),
        (t("p_partner"), (st["partner"] or {}).get("nick") or "—"),
        (t("p_links"), "%d / %d" % (st["duets"], st["duets_ended"])),
        (t("p_reply"), ("%s / %s / %s ms" % (st["reply_ms"], st["reply_avg_ms"], st["reply_max_ms"]))
         if st["reply_ms"] is not None else "—"),
        (t("p_repeats"), "%d / %d" % (st["repeats"], st["stalls"])),
        (t("p_missed"), str(st["lines_missed"])),
        (t("p_play"), "%s — %d / %d (%d)" % (st["play"]["title"], st["play"]["line"],
                                             st["play"]["of"], st["play"]["total_played"])),
    ]
    out = ["<h1>Bavard</h1><p class='sub'>" + e(t("page_intro")) + "</p>",
           "<div class='panel'><ul class='files'>"]
    out += ["<li>%s <b>%s</b></li>" % (e(k), e(v)) for k, v in rows]
    out.append("</ul></div><h2>" + e(t("p_last")) + "</h2><div class='panel'><ul class='files'>")
    out += ["<li><small>%s</small></li>" % e(l) for l in reversed(_last)]
    out.append("</ul></div><p class='sub'><a href='/p/bavard/stats.json'>stats.json</a></p>")
    return "".join(out)


def _stats_json(req):
    return 200, json.dumps(_stats()), "application/json"


def _panel(lang, hidden):
    s = _api[0]
    t = lambda k: s.esc(s.t(k, lang))
    btn = lambda a, k: ("<form method='post' action='/admin/panel' style='display:inline'>%s"
                        "<input type='hidden' name='do' value='%s'><button>%s</button></form> "
                        % (hidden, a, t(k)))
    return ("<p>" + t("panel_intro") + "</p><p>" +
            (btn("resume", "b_resume") if _st["paused"] else btn("pause", "b_pause")) +
            btn("solo", "b_solo") + btn("rewind", "b_rewind") + "</p>")


def _panel_post(fields, lang):
    s = _api[0]
    do = (fields.get("do") or "").strip()
    if do == "pause":
        _solo(hold=False)
        _st["paused"] = True
        _st["paused_set"] = True
        _announce(force=True)                   # "x": the partner sees it leave
        _dirty[0] = True
        _save_state()
    elif do == "resume":
        _st["paused"] = False
        _st["paused_set"] = True
        _st["next_ms"] = _now()
        _announce()
        _dirty[0] = True
        _save_state()
    elif do == "solo":
        _solo()
    elif do == "rewind":
        _cur.update({"p": 0, "i": 0, "n": 0})
        _play.clear()
        _dirty[0] = True
    else:
        return s.t("panel_what", lang)
    _note("admin", do)
    return s.t("panel_done", lang, what=do)
