# Project Stump -- RRC (Reticulum Relay Chat)
# Place at: firmware/rrc.py
#
# A real multi-user chat: shared rooms, shared history, nicknames, and
# everyone connected to the Stump sees the same conversation. This is
# what the "chat" box on the BarKeep page was NOT -- that was a private
# bot console where two people standing next to each other could not see
# each other's messages.
#
# mIRC-shaped on purpose: a room list, a message pane, a nick, and a
# single input line where /commands do the work. Anyone who has used
# IRC knows how to drive it without instruction.
#
# MEMORY-ONLY, BY DESIGN. Nothing here is written to the SD card or to
# flash. Two reasons, both deliberate:
#   - Chat is the highest-write-rate thing on the node. Persisting every
#     line would burn storage for content whose value is mostly in the
#     moment.
#   - A conversation that quietly disappears on reboot is a much easier
#     thing to reason about, privacy-wise, than one that silently
#     accumulates on a card someone might later walk off with.
# The billboard is the persistent surface; RRC is the live one.
#
# Bounded everywhere. This runs on a board with finite RAM and no
# supervision, so every growable structure has a hard ceiling: rooms,
# messages per room, nick length, message length, and tracked users.
# Rather than fail when a limit is reached, the oldest data is dropped
# -- a chat that quietly forgets old lines is fine; one that OOMs the
# whole node is not.

import sys
import time
import steady              # durations and ages (1.0.0-beta.110)
import i18n
import plugins
import guard
import frontier            # who is in the tribe, who in its lobby (1.0.0-beta.172)

# A message's "ts" is Unix time on every Stump (1.0.0-beta.88). A board's
# MicroPython counts from 2000, 946684800 s after Unix's 1970: without
# this, clients reading /poll dated a board's lines 30 years back (a DM
# relayed by LaBuche "on 1996-11-21", sorted before older ones). The same
# offset as propagation.py and urns/lxmf.py; 0 on a computer.
EPOCH_OFFSET = 946684800 if sys.platform == "esp32" else 0


def _steady_ms():
    """A clock that only counts (steady.py): how long ago a line arrived,
    whatever the Stump's date says or becomes, and past 6.2 days of
    uptime, where ticks_ms alone wraps."""
    return steady.ms()


def _age_s(t0):
    return max(0, (_steady_ms() - t0) // 1000)


def unix_now():
    """Now, in Unix time, as every message's "ts" is. (Until a board
    learns the time it reads early 2000.)"""
    return time.time() + EPOCH_OFFSET

MAX_ROOMS = 16
MAX_MESSAGES_PER_ROOM = 60
MAX_MESSAGE_LEN = 400
# A sealed DM (1.0.0-beta.134, the end-to-end plan, E4): "e2e1:" and the
# LXMF message sealed to its recipient, in base64 -- 400 characters
# sealed are 817 in plain English, 1,349 in accents, 1,885 in Chinese, the
# most the page can make (measured with e2e.js; 1.0.0-beta.148: was 1,400,
# which cut the last). The Stumps carry it without being able to open it.
SEALED_PREFIX = "e2e1:"
SEALED_MAX_LEN = 1900
LORA_PIECE = 16 + 464                          # sealed bytes that fit one LoRa packet, address included (letters.MAX_DATA)
LORA_SEALED = 5 + (LORA_PIECE + 2) // 3 * 4    # ... as text
MAX_NICK_LEN = 16
MSG_HEAD_MAX = 5 + MAX_NICK_LEN * 2 + 2   # "/msg <nick>@<stump> " (1.0.0-beta.147: only "/msg <nick> " was foreseen)
MAX_ROOM_NAME_LEN = 20
MAX_USERS = 40
USER_TIMEOUT = 300          # seconds of silence before a user is dropped from a room roster (LoRa, apps)
# Someone in a browser (1.0.0-beta.151, claude/design-presence.md): quiet
# isn't gone -- a locked phone says nothing. Away after AWAY_S: still
# listed, still written to. Gone after GONE_S, on logging out, or BYE_S
# after their page said it closed (a refresh is back before that).
AWAY_S = 120
GONE_S = 1800
BYE_S = 30
BYE_LATE_S = 5              # a request the page sent before closing can come in after its goodbye
MAX_PAST = 48               # people gone whose key (and nick) is kept, DM_TTL_SECONDS at most
DEFAULT_ROOM = "main"
# Always present, exactly like DEFAULT_ROOM -- not created lazily, not
# something an operator has to set up first. A mesh peer lands here by
# default, unconditionally, whether or not stumpid (or any auth layer)
# is even installed. Auth/tiers are a SEPARATE, optional concern that
# can restrict who's welcome in this room once it exists; they don't
# decide whether it exists or what it's called. That split is the
# actual point: the room itself is core RRC/mesh-bridge behaviour, not
# a feature of the identity plugin.
MESH_ROOM = "lora-mesh"
# The other Stumps of a chain (chain.py) and the people on them talk in
# CHAIN_ROOM, so #lora-mesh is left to the mesh -- LoRa phones and handhelds.
# It exists only on a Stump that's in a chain (open_chain_room()).
CHAIN_ROOM = "wifi-mesh"
# Old names still reach the room: #lxmf (before 1.0.0-beta.4) and #lora
# are #lora-mesh; #chained and #mesh are #wifi-mesh (names it had on main
# for an afternoon).
ROOM_ALIASES = {"lxmf": MESH_ROOM, "lora": MESH_ROOM, "chained": CHAIN_ROOM, "mesh": CHAIN_ROOM}


# #lora-mesh on a Stump with its own radio (a computer with a Heltec on
# USB): the room of the radio. People on LoRa are always in; on the web,
# the computer's owner (on the computer itself) and whoever they invite
# (/lora invite <nick>). Lines there never go to the other Stumps of the
# chain (rrc_mesh sends them only #wifi-mesh). Set at boot (example_node).
LORA_LOCKED = [False]
_lora_invited = set()
_LOCAL = ("127.0.0.1", "::1", "localhost")


def is_local(client_id):
    """The person on the computer this Stump runs on? Known by address
    (127.0.0.1): a browser's visitor ID or a logged-in profile maps back to
    the address it came from (guard.net, set by barkeep on each request)."""
    try:
        import guard
        return guard._k(str(client_id or "")) in _LOCAL
    except ImportError:
        return str(client_id or "") in _LOCAL


# No LoRa on the mesh: no radio on this Stump nor on any Stump it hears
# (rrc_mesh.lora_status() "none"). #lora-mesh then lets no one in (web,
# FireFly on Wi-Fi, an app over the local network): a line there would
# reach no radio.
# Set by rrc_mesh (rrc doesn't know the radio); unset, it's open.
LORA_NONE = [None]


def no_lora():
    f = LORA_NONE[0]
    try:
        return bool(f and f())
    except Exception:
        return False


def lora_allows(client_id):
    """May this client be in #lora-mesh? Always, unless it's locked, or
    there's no LoRa on the mesh: then no one (an app reaching this Stump
    over the local network lands in #main, rrc_mesh)."""
    cid = str(client_id or "")
    if no_lora():
        return False
    if _is_lxmf(cid):
        return True                    # an LXMF address: someone on the mesh
    if not LORA_LOCKED[0]:
        return True
    return is_local(cid) or cid in _lora_invited


def lora_refusal(lang):
    """The answer to someone #lora-mesh doesn't let in."""
    if no_lora():
        return tok_refused(MESH_ROOM, "no-lora", i18n.t("lora_none", lang))
    return tok_refused(MESH_ROOM, "LoRa", i18n.t("lora_room_locked", lang))


def room_allows(client_id, room):
    return frontier.room_ok(client_id, room) and (canon(room) != MESH_ROOM or lora_allows(client_id))


def canon(room):
    """The room's current name for an old one (lxmf -> lora-mesh)."""
    return ROOM_ALIASES.get(room, room)

# room -> list of {"id", "ts", "nick", "body", "kind"}
# kind: "msg" (normal), "action" (/me), "system" (joins, parts, topic)
_rooms = {DEFAULT_ROOM: [], MESH_ROOM: []}
# Topics someone has set. The two built-in rooms' default topics aren't
# stored: topic() shows them in the reader's language until someone sets
# a real one (which then shows as written, for everyone).
_topics = {}
_DEFAULT_TOPIC_KEYS = {DEFAULT_ROOM: "topic_default_main", MESH_ROOM: "topic_default_lora",
                       CHAIN_ROOM: "topic_default_mesh"}


# The seam on the rooms that open by themselves (M1.6, plugins.Api
# .auto_open): fn(room) -> bool. #wifi-mesh on a wild Stump and #lora-mesh
# with a radio open only if it says yes. None: they open as they do.
AUTO_OPEN = [None]


def auto_open_ok(room):
    fn = AUTO_OPEN[0]
    if fn is None:
        return True
    try:
        return bool(fn(room))
    except Exception as e:
        print("[rrc] the pack's auto_open failed:", e)
        return True


# This Stump is in a chain (open_chain_room at boot). A wild Stump opens
# #wifi-mesh itself once a sibling Stump is on its Wi-Fi (open_wifi_room,
# 1.0.0-beta.123, M1.4): the room is the same, this says whose it is.
IN_CHAIN = [False]


def open_chain_room():
    """Called at boot on a Stump in a chain."""
    IN_CHAIN[0] = True
    _rooms.setdefault(CHAIN_ROOM, [])


def open_wifi_room():
    """A wild Stump: #wifi-mesh, for the Stumps on its Wi-Fi (rrc_mesh,
    when the first one is found; it stays until the Stump restarts)."""
    _rooms.setdefault(CHAIN_ROOM, [])


# Room activity and DM lines are symbols, not sentences: every reader
# sees the same line whatever their language, and they stay short on
# LoRa. Web chat and mesh bridge both build them here, so the notation
# can't drift between the two.
#   ✓ joined   ✗ left   ✎ changed   → moved to (reply to you)
#   ⊖ no one by that name   ~ in front of a name: on the mesh
#   [DM] <author>: text -- a private message, always naming who wrote it
def ev_join(who):
    return "✓ " + who


def ev_leave(who):
    return "✗ " + who


def ev_rename(old, new):
    return "✎ " + old + " → " + new


def ev_topic(room, text):
    return "✎ #" + room + " " + text


def is_sealed(m):
    return "audio" not in m and str(m["body"]).startswith(SEALED_PREFIX)


def dm_line(author, body):
    """A DM, as its sender and recipient both see it: "[DM] <rod>: hi".
    Always the AUTHOR's nick, never the recipient's -- so a thread reads
    as a conversation, and the confirmation of a DM you sent is your own
    line ("[DM] <you>: ..."), not an arrow toward them."""
    return "[DM] <" + author + ">: " + body


# A DM to one of this Stump's plugin bots (1.0.0-beta.111, Rodrigo: "have
# the bot manage that like BarKeep does"): the bot answers, once per sender
# every BOT_DM_EVERY s, with what it is -- its pack's ABOUT, or that it's a
# bot, not a person, and doesn't read DMs. It was "⊖ Bavard-jg5d", no one by
# that name, though the bot was right there talking in the room.
BOT_DM_EVERY = 600
_bot_told = {}


def bot_dm(to_nick, sender, lang=None):
    """None if to_nick isn't one of this Stump's bots. Else (the bot's name,
    its answer lines), the lines None when this sender was told in the last
    BOT_DM_EVERY s. The answer is the pack's card (1.0.0-beta.116, Rodrigo:
    "what it is, what it does, and how it does it -- license stuff -- same
    format for all"): who it is, what it does, its license, how to use it."""
    lang = lang or i18n.DEFAULT_LANG
    found = plugins.bot_about(to_nick, lang)
    if found is None:
        return None
    shown, card = found
    key = (sender or "").lower() + " " + shown.lower()
    now = steady.s()
    if now - _bot_told.get(key, now - BOT_DM_EVERY - 1) < BOT_DM_EVERY:
        return shown, None
    if len(_bot_told) > 100:
        _bot_told.clear()
    _bot_told[key] = now
    me = (NODE or {}).get("name") or "?"
    if not card:
        return shown, [i18n.t("bot_dm_noabout", lang, stump=me)]
    lines = [i18n.t("bot_dm_about", lang, stump=me, title=card.get("title") or shown)]
    if card.get("what"):
        lines.append(card["what"])
    if card.get("license"):
        lines.append(i18n.t("bot_dm_license", lang, license=card["license"]))
    if card.get("use"):
        lines.append(i18n.t("bot_dm_use", lang, use=card["use"]))
    return shown, lines


def _bot_answers(user, target, lang):
    """A DM from someone here to one of this Stump's bots: the bot's answer
    goes in their DM box, from the bot. True if target is a bot here."""
    bot = bot_dm(target, user["nick"], lang)
    if bot is None:
        return False
    for line in bot[1] or ():
        send_dm(bot[0], user["nick"], line)
    return True


def no_such(nick):
    return "⊖ " + nick


def moved(room):
    return "→ #" + room


# Replies a client acts on start with a stable token, the same in every
# language, so a client can react without reading the sentence; the
# sentence follows " — " for people. (Like AUTH-OK, but in the same
# symbol family as the room activity above.)
#   = #room            you're already there
#   ? /cmd             no such command
#   ⊘ #room <tier>     that room's tier refused you
def tok_already(room, sentence):
    return "= #" + room + " — " + sentence


def tok_unknown(cmd, sentence):
    return "? /" + cmd + " — " + sentence


def tok_refused(room, tier, sentence):
    return "⊘ #" + room + " " + tier + " — " + sentence


#   ⧗                  slow down (rate limited)
def tok_rate(sentence):
    return "⧗ — " + sentence


# ---- Voice notes ----
# A voice note is a DM with an "audio" attachment [LXMF mode, bytes], the
# LXMF FIELD_AUDIO convention FireFly and Sideband share (FireFly client
# quickstart, 0.2.10):
#   mode 16 (AM_OPUS_OGG): a complete Ogg Opus file, RFC 7845 -- FireFly's
#                          default, on every link and in Stump voice DMs
#   modes 3-9:             raw Codec 2 1.2.0 frames, back to back
# A note's length comes from its bytes, in whole milliseconds, exactly as
# that spec defines it, so every client gets the same number, the same
# limits and the same label. Notes are relayed byte for byte unchanged.
OPUS_OGG = 16
CODEC2_MODES = {3: (4, 40), 4: (6, 40), 5: (7, 40), 6: (7, 40), 7: (8, 40), 8: (6, 20), 9: (8, 20)}
VOICE_MIN_MS = 600
VOICE_MAX_MS_CODEC2 = 15000
VOICE_MAX_MS_OPUS = 15100      # 60 ms Opus frames don't land exactly on 15 s
VOICE_MAX_BYTES = 16384        # a 15 s Opus note at 8 kbit/s is ~13.4 KB
VOICE_MIN_GAP = 5              # seconds between one sender's notes
VOICE_PER_HOUR = 30            # per sender
VOICE_PER_RECIPIENT = 10       # voice notes held per inbox (RAM)
VOICE_TOTAL_BYTES = 2000000    # voice audio held across all inboxes (RAM)
_voice_sent = {}               # client_id -> [times]


def opus_ms(data):
    """Length of an Ogg Opus file in ms, or None if it isn't one we accept.
    RFC 7845: pages of the first logical stream only; its first packet must
    be OpusHead with 1 or 2 channels and mapping family 0; length =
    (last granule position - pre-skip) / 48, rounded down -- both in 48 kHz
    samples. Pages whose granule is -1 (no packet ends there) don't count."""
    n, i = len(data), 0
    serial = pre_skip = last = None
    while i < n:
        if i + 27 > n or data[i:i + 4] != b"OggS":
            return None
        nseg = data[i + 26]
        body = i + 27 + nseg
        if body > n:
            return None
        size = 0
        for k in range(i + 27, body):
            size += data[k]
        if body + size > n:
            return None
        sn = int.from_bytes(data[i + 14:i + 18], "little")
        if serial is None:
            serial = sn
        if sn == serial:
            if pre_skip is None:
                head = data[body:body + size]
                if len(head) < 19 or head[:8] != b"OpusHead" or head[9] not in (1, 2) or head[18] != 0:
                    return None
                pre_skip = head[10] | (head[11] << 8)
            else:
                g = int.from_bytes(data[i + 6:i + 14], "little")
                if g != 0xFFFFFFFFFFFFFFFF:
                    last = g
        i = body + size
    if pre_skip is None or last is None or last < pre_skip:
        return None
    return (last - pre_skip) // 48


def voice_ms(mode, audio):
    """A note's length in whole ms, or None if the mode isn't supported or
    the bytes aren't a valid note of that mode."""
    if mode == OPUS_OGG:
        return opus_ms(audio)
    if mode in CODEC2_MODES:
        bpf, frame_ms = CODEC2_MODES[mode]
        return (len(audio) // bpf) * frame_ms
    return None


def voice_label_ms(ms):
    """"♪ 5.0 s": U+266A, a space, the seconds with one decimal and a dot,
    a space, "s". Rounded half up, in integers -- no floats on the node."""
    tenths = (ms + 50) // 100
    return "♪ %d.%d s" % (tenths // 10, tenths % 10)


def send_voice(client_id, to_nick, mode, audio):
    """A voice note from client_id to to_nick. Returns reply lines, the same
    shapes as /msg: "[DM] <you>: ♪ 5.0 s" on success, "⊖ name", the
    rate-limit token, or a sentence."""
    lang = i18n.get_lang(client_id)
    user = touch_user(client_id)
    if not isinstance(audio, (bytes, bytearray)) or not audio or len(audio) > VOICE_MAX_BYTES:
        return [i18n.t("voice_bad", lang)]
    audio = bytes(audio)
    ms = voice_ms(mode, audio)
    if ms is None:
        return [i18n.t("voice_bad", lang)]
    limit = VOICE_MAX_MS_OPUS if mode == OPUS_OGG else VOICE_MAX_MS_CODEC2
    if ms < VOICE_MIN_MS or ms > limit:
        return [i18n.t("voice_length", lang)]
    now = steady.s()
    recent = [t for t in _voice_sent.get(client_id, []) if now - t < 3600]
    if (recent and now - recent[-1] < VOICE_MIN_GAP) or len(recent) >= VOICE_PER_HOUR:
        _voice_sent[client_id] = recent
        return [tok_rate(i18n.t("voice_rate", lang))]
    target = (to_nick or "").lstrip("~")
    if target.lower() == user["nick"].lower():
        return [i18n.t("msg_self", lang)]
    import mods
    no = mods.total_refusal(client_id, lang)
    if no:
        return ["✗ " + no]
    if not frontier.sees_nick(client_id, target):
        return [no_such(target)]
    no = voice_plan(target, lang).get("no")
    if no:
        return [no]
    label = voice_label_ms(ms)
    cid = find_client_by_nick(target)
    ok, info = send_dm(user["nick"], target, label, audio=[mode, audio, ms])
    if not ok:
        if _bot_answers(user, target, lang):
            return [dm_line(user["nick"], label)]
        return [no_such(target)]
    recent.append(now)
    _voice_sent[client_id] = recent
    _voice_open(client_id, info, cid, s=False)
    return [dm_line(user["nick"], label)]


# ---- Sealed voice notes (1.0.0-beta.158; Rodrigo, 25 and 27 Dec) ----
# The browser seals a note as it seals a text: an LXMF message, its sound in
# LXMF's own audio field. Two ways to carry it, neither of which opens it:
#   whole:  one sealed message (up to VOICE_MAX_BYTES), to a browser or an
#           app on Wi-Fi, here or on another Stump. Its box has it as any
#           note, "audio" [0, the sealed bytes, ms] and "sv": 1.
#   pieces: to someone on LoRa, whose app only takes one packet at a time
#           from an address no Stump can answer for: each a sealed message
#           of its own, numbered inside. letters.py sends them.
# How long it is, the sender's page says: the reader's checks it.
# What may go by radio is the admin's to say (VOICE_LORA): "codec2" (about
# 35 s of airtime for 15 s of voice), "opus" (about 60 s) or "off".
VOICE_LORA_MODES = ("off", "codec2", "opus")
CODEC2_LORA = 9                # Codec 2 3200 (1200 until 1.0.0-beta.169: Rodrigo, by ear)
VOICE_LORA = ["off"]           # (until an admin turns it on: Rodrigo, 28 Dec)
VOICE_PIECES = 64              # in one note
VOICE_HELD_BYTES = 400000      # notes kept in memory for readers who aren't here
REMOTE_VOICE = [None]          # rrc_mesh: what a note to someone on another Stump may be
_voice_out = {}                # client_id -> their last note, while its pieces and copy come


def set_voice_lora(v):
    VOICE_LORA[0] = v if v in VOICE_LORA_MODES else "off"


try:
    from config import VOICE_LORA as _v
    set_voice_lora(_v)
except ImportError:
    pass


def voice_plan(nick, lang="en"):
    """What a note to nick may be: {"mode": LXMF's audio mode}, with "lora":
    True when it goes by radio in pieces; {"no": a sentence}; or {"asking":
    True}, their Stump was asked."""
    cid = find_client_by_nick((nick or "").lstrip("~"))
    how = {}
    if _is_lxmf(cid) and not is_stump(cid):
        how = {"lora": True, "voice": VOICE_LORA[0]}
    elif str(cid or "").startswith("@") and REMOTE_VOICE[0] is not None:
        how = REMOTE_VOICE[0](cid)
    if how.get("asking"):
        return {"asking": True}
    if how.get("no"):
        return {"no": i18n.t(how["no"], lang)}
    if how.get("voice") == "off":
        return {"no": i18n.t("voice_lora_off", lang)}
    out = {"mode": CODEC2_LORA if how.get("voice") == "codec2" else OPUS_OGG}
    if how.get("lora"):
        out["lora"] = True
    return out


def _voice_open(client_id, to, cid, s=True, w=None, wk=None, n=0):
    while len(_voice_out) >= MAX_USERS:
        _voice_out.pop(next(iter(_voice_out)))
    _voice_out[client_id] = {"to": to, "cid": cid, "s": s, "w": w, "wk": wk, "n": n, "at": steady.s()}


def _voice_may(client_id, target, ms, lang):
    """The refusal a sealed note gets before it's looked at, or None."""
    user = touch_user(client_id)
    if not VOICE_MIN_MS <= ms <= VOICE_MAX_MS_OPUS:
        return i18n.t("voice_length", lang)
    now = steady.s()
    recent = [t for t in _voice_sent.get(client_id, []) if now - t < 3600]
    _voice_sent[client_id] = recent
    if (recent and now - recent[-1] < VOICE_MIN_GAP) or len(recent) >= VOICE_PER_HOUR:
        return tok_rate(i18n.t("voice_rate", lang))
    if target.lower() == user["nick"].lower():
        return i18n.t("msg_self", lang)
    import mods
    no = mods.total_refusal(client_id, lang)
    if no:
        return "✗ " + no
    if not frontier.sees_nick(client_id, target):
        return no_such(target)
    return voice_plan(target, lang).get("no")


def _voice_tail(raw):
    return bytes(raw[-(SEAL_TAIL // 2):]).hex()


def send_sealed_voice(client_id, to_nick, ms, raw):
    """A whole sealed note. Reply lines, as send_voice."""
    lang = i18n.get_lang(client_id)
    target = (to_nick or "").lstrip("~")
    no = _voice_may(client_id, target, ms, lang)
    if no:
        return [no]
    raw = bytes(raw)
    if not 112 < len(raw) <= VOICE_MAX_BYTES:
        return [i18n.t("voice_bad", lang)]
    if not frontier.may_seal(client_id, target, raw[:16].hex()):
        return [no_such(target)]
    user, label = _users[client_id], voice_label_ms(ms)
    where = to = None
    cid = find_client_by_nick(target)
    if str(cid or "").startswith("@"):
        ok, to = send_dm(user["nick"], target, label, audio=[0, raw, ms], sealed=True)
    elif "@" in target:
        return [no_such(target)]
    else:
        cid, where = put_sealed_voice(user["nick"], raw, ms)
        to = nick_of(cid) or target
    _voice_sent[client_id].append(steady.s())
    _voice_open(client_id, to, cid, w=where, wk=_voice_tail(raw) if where else None)
    return [dm_line(user["nick"], label)]


def put_sealed_voice(from_nick, raw, ms, t0=None):
    """To whoever holds the key it's sealed to: (their id, None), or kept
    for them: (None, "sd" or "ram")."""
    addr = bytes(raw[:16]).hex()
    cid = holder_of(addr)
    if cid is not None and not _is_lxmf(cid):
        send_dm(from_nick, nick_of(cid), voice_label_ms(ms), audio=[0, raw, ms], sealed=True, t0=t0, cid=cid)
        return cid, None
    # Nobody here, or on LoRa only by now (whole, it can't go there).
    try:
        import propagation
        if propagation.hold_sealed(bytes.fromhex(addr), raw, "\x01%d\x01%s" % (ms, from_nick)):
            while len(_sd_since) >= 4 * MAX_DMS_PER_USER:
                _sd_since.pop(min(_sd_since, key=lambda k: _sd_since[k]))
            _sd_since[_voice_tail(raw)] = _steady_ms() if t0 is None else t0
            return None, "sd"
    except Exception as e:
        print("[rrc] sealed voice note not kept on the SD card:", e)
    _held.setdefault(addr, []).append({"from": from_nick, "body": _voice_tail(raw), "ts": unix_now(),
                                       "t0": _steady_ms() if t0 is None else t0, "audio": [0, raw, ms]})
    del _held[addr][:-MAX_DMS_PER_USER]
    while len(_held) > HELD_MAX_ADDRS:
        del _held[min(_held, key=lambda a: _held[a][0]["ts"] if _held[a] else 0)]
    notes = sorted([h["t0"], a] for a, b in _held.items() for h in b if "audio" in h)
    total = sum(len(h["audio"][1]) for b in _held.values() for h in b if "audio" in h)
    for since, a in notes:
        if total <= VOICE_HELD_BYTES:
            break
        for h in _held[a]:
            if h["t0"] == since and "audio" in h:
                total -= len(h["audio"][1])
                _held[a].remove(h)
                break
        if not _held[a]:
            del _held[a]
    return None, "ram"


def split_pieces(blob):
    """[sealed piece, ...] from (2 bytes: its length, the piece)..., all to
    the same address and each fit for one packet; None: not that."""
    out, i = [], 0
    while i + 2 <= len(blob):
        n = blob[i] << 8 | blob[i + 1]
        p = bytes(blob[i + 2:i + 2 + n])
        if len(p) != n or not 112 <= n <= LORA_PIECE or p[:16] != bytes(blob[2:18]) or len(out) >= VOICE_PIECES:
            return None
        out.append(p)
        i += 2 + n
    return out if out and i == len(blob) else None


def send_voice_pieces(client_id, to_nick, ms, blob, part):
    """A sealed note in pieces, for someone on LoRa; a long one comes in
    several requests (part 0, 1...). Reply lines."""
    lang = i18n.get_lang(client_id)
    target = (to_nick or "").lstrip("~")
    v = _voice_out.get(client_id)
    if part == 0:
        no = _voice_may(client_id, target, ms, lang)
        if no:
            return [no]
    elif v is None or v["to"].lower() != target.lower() or steady.s() - v["at"] > 60 or not v["n"]:
        return [i18n.t("voice_bad", lang)]
    pieces = split_pieces(blob)
    if pieces is None or (part and v["n"] + len(pieces) > VOICE_PIECES):
        return [i18n.t("voice_bad", lang)]
    if not frontier.may_seal(client_id, target, pieces[0][:16].hex()):
        return [no_such(target)]
    user, cid = _users[client_id], find_client_by_nick(target)
    if cid is None:
        return [no_such(target)]
    wk = v["wk"] if part else _voice_tail(pieces[0])
    if str(cid).startswith("@"):
        ok, to = send_dm(user["nick"], target, voice_label_ms(ms), audio=[0, bytes(blob), ms], sealed=True, pieces=wk)
        waits = None
    else:
        put_pieces(user["nick"], pieces, wk)
        to, waits = nick_of(cid), "lora"
    if part == 0:
        _voice_sent[client_id].append(steady.s())
    _voice_open(client_id, to, cid, w=waits, wk=wk, n=(v["n"] if part else 0) + len(pieces))
    return [dm_line(user["nick"], voice_label_ms(ms))] + ((_lora_notice(client_id, "dm", to) if waits and part == 0 else None) or [])


def put_pieces(from_nick, pieces, group):
    """Pieces of a note to whoever holds the key: on their way by radio, or,
    here in a browser by now, as sealed DMs their page puts together."""
    addr = pieces[0][:16].hex()
    cid = holder_of(addr)
    for p in pieces:
        body = SEALED_PREFIX + _b64(data=p)
        if cid is None:
            hold_sealed(from_nick, addr, body)
        elif _is_lxmf(cid):
            import letters
            letters.queue(cid, {"nick": from_nick, "body": body, "t0": _steady_ms()}, group)
        else:
            send_dm(from_nick, nick_of(cid), body, cid=cid)


def keep_voice(client_id, ms, raw):
    """The sender's copy of the note they just sent, sealed to themselves:
    with their DMs, the same 60 and 72 hours (keep_sent). Its id, or None."""
    user, v = _users.get(client_id), _voice_out.pop(client_id, None)
    if (user is None or v is None or _is_lxmf(client_id) or not VOICE_MIN_MS <= ms <= VOICE_MAX_MS_OPUS
            or not 112 < len(raw) <= VOICE_MAX_BYTES or bytes(raw[:16]).hex() != user.get("addr")):
        return None
    _prune_dms(client_id)
    msg = {"id": _next_id[0], "ts": unix_now(), "nick": user["nick"], "body": voice_label_ms(ms), "kind": "dm",
           "t0": _steady_ms(), "to": v["to"], "s": v["s"], "audio": [0, bytes(raw), ms], "sv": 1}
    if v["w"]:
        msg["w"], msg["wk"] = v["w"], v["wk"]
    elif v["cid"] is not None and is_away(v["cid"]):
        msg["w"], msg["wc"] = "away", v["cid"]
    _next_id[0] += 1
    box = _dms.setdefault(client_id, [])
    box.append(msg)
    _bound_voices(box)
    _bound_box(box)
    return msg["id"]


def dm_public(m):
    """A DM as the web poll sends it: a voice note's audio is replaced by
    {"mode", "bytes", "secs"}; the bytes are fetched from /rrc/voice."""
    out = dict(m)
    out.pop("w", None), out.pop("wk", None), out.pop("wc", None)      # (waiting() says it)
    t0 = out.pop("t0", None)
    if t0 is not None:
        out["age"] = _age_s(t0)        # the reader's clock shows when (1.0.0-beta.109)
    if "audio" not in out:
        return out
    mode, audio, ms = out.pop("audio")
    # "ms" is exact; "secs" is the same length as a number, kept for
    # clients that already read it.
    out["voice"] = {"mode": mode, "bytes": len(audio), "ms": ms, "secs": ms / 1000}
    if out.pop("sv", None):
        del out["voice"]["mode"]             # (inside, sealed)
        out["voice"]["sealed"] = True
    return out


def find_dm(client_id, dm_id):
    for m in _dms.get(client_id, []):
        if m["id"] == dm_id:
            return m
    return None


# Which node this is, for clients that reach it over both Wi-Fi and LoRa
# and need to see it's the same one: {"name": ..., "lxmf": <hex>}. Set by
# example_node once its LXMF destination exists; reported in /rrc/poll.
NODE = {}
NODE_INFO = {}       # version and release, for /node.json (set at boot)
NODE_IDENTITY = [None]   # this Stump's own identity (example_node), for /hello


# The route a person chose in their app (/hello's "prefer"), like the
# Stump's own USB / Bluetooth switch: "wifi" or "lora". LXMF address ->
# choice. With "lora", DMs go over LoRa even while the phone is on this
# Stump's Wi-Fi too (it's still listed once).
_prefer = {}


def set_prefer(lxmf_hex, how):
    if lxmf_hex and how in ("wifi", "lora"):
        _prefer[lxmf_hex] = how
        while len(_prefer) > MAX_SAME:
            _prefer.pop(next(iter(_prefer)))


def prefer_of(lxmf_hex):
    return _prefer.get(lxmf_hex, "wifi")


def names_line(room, names):
    return "#" + room + ": " + (", ".join(names) if names else "—")


def rooms_line(room, count, topic_text):
    return "#" + room + " ·" + str(count) + ("  " + topic_text if topic_text else "")
_next_id = [1]


def _new_boot():
    import os
    return "".join("%02x" % b for b in os.urandom(4))


# Another one at each start, in every poll: the ids above start again from 1
# then, and a page left open has to know (1.0.0-beta.155).
BOOT = [_new_boot()]

# client_id -> list of {"id","ts","nick","body","kind"} addressed to
# that client only. Direct messages are kept per RECIPIENT rather than
# in a room, because that is what makes them private: a room is a
# broadcast surface, and anything posted to one reaches every poller
# and (since rrc_mesh) the radio as well.
_dms = {}
# Safety-valve ceiling only, not the primary way a DM disappears --
# that's DM_TTL_SECONDS above, checked first and given priority
# everywhere this cap is also checked. This exists purely to bound RAM
# if something floods a single recipient with more messages than
# DM_TTL_SECONDS would naturally clear -- all arriving within the same
# 72-hour window, which time-based pruning alone can't help with.
# Raised from an earlier, tighter value now that time-based pruning is
# doing the everyday work: normal use across a real 72-hour window,
# from more than one sender, shouldn't run into a count ceiling that
# was originally sized as the ONLY limit.
MAX_DMS_PER_USER = 60

# client_id -> {"nick", "room", "last_seen"}
_users = {}

# Mesh peers heard only by their LXMF announce: reachable by /msg, but
# not in any room -- so never in /names, room counts, or the MAX_USERS
# ceiling (a busy mesh must not crowd real web users out). client_id ->
# {"nick": str}. Maintained entirely by rrc_mesh, which decides who is
# reachable and for how long; this module only resolves nicks against it.
_reachable = {}


def set_reachable(client_id, nick):
    _reachable[client_id] = {"nick": nick}


def drop_reachable(client_id):
    _reachable.pop(client_id, None)


def reachable_nicks():
    return sorted(r["nick"] for cid, r in _reachable.items() if same_web(cid) is None and not r.get("gone"))


def set_where(client_id, room, away):
    """Where someone on another Stump is, as that Stump says (its whole list,
    rrc_mesh; 1.0.0-beta.152)."""
    r = _reachable.get(client_id)
    if r is not None:
        r["room"], r["away"] = room, 1 if away else 0


def set_gone(client_id):
    """Someone on another Stump who left it, with whom someone here writes:
    not listed any more, still written to (their Stump keeps it for them)."""
    if client_id in _reachable:
        _reachable[client_id]["gone"] = True


# The same person reached two ways: a FireFly that proved its identity
# over Wi-Fi (stumpid's /auth) and is also known by its LXMF address on
# LoRa. LXMF address (hex) -> the Wi-Fi client id. While that Wi-Fi client
# is here, the two are one person: listed once, under the Wi-Fi nick, and
# DMs to that nick reach them over Wi-Fi; once it's gone, over LoRa again.
# Only an /auth links them -- a claim without the identity's signature
# could take someone else's messages.
_same = {}
MAX_SAME = 64


def link_same(web_cid, lxmf_hex):
    _same[lxmf_hex] = web_cid
    while len(_same) > MAX_SAME:
        _same.pop(next(iter(_same)))


def same_web(lxmf_hex):
    """The Wi-Fi client this LXMF address is the same person as, while
    it's here; else None."""
    web = _same.get(lxmf_hex)
    return web if web is not None and web in _users else None


def _same_person(a, b):
    return _same.get(a) == b or _same.get(b) == a


def lxmf_of(web_cid):
    """The LXMF address a Wi-Fi client proved (/auth), or None."""
    for lx, w in _same.items():
        if w == web_cid:
            return lx
    return None


def is_default_nick(nick):
    """A name nobody chose: a guest's (firefly-xxxx since 1.0.0-beta.144;
    guest-xxxx before, still from older Stumps) or an unnamed mesh contact's."""
    n = str(nick or "")
    return n.startswith("firefly-") or n.startswith("guest-") or n.startswith("mesh-")


def nick_chosen(client_id):
    u = _users.get(client_id)
    return u is not None and not is_default_nick(u["nick"])


# Apps (clients without the Stump's cookie) that haven't greeted yet --
# /auth, then /nick (barkeep's gate): not listed anywhere, so a half-
# connected app is never a stray "firefly-xxxx" in the rooms.
_hidden = set()


def hide(client_id):
    _hidden.add(client_id)


def unhide(client_id):
    _hidden.discard(client_id)


def _is_lxmf(cid):
    s = str(cid)
    return len(s) == 32 and all(c in "0123456789abcdef" for c in s)


def local_identity(id8):
    """Is the person with this identity (the first 8 hex of their LXMF
    address) here, on this Stump -- on LoRa, or on Wi-Fi after /auth?"""
    if not id8:
        return False
    for cid in list(_users) + list(_reachable):
        if cid not in _hidden and _is_lxmf(cid) and cid.startswith(id8):
            return True
    for lx, web in _same.items():
        if lx.startswith(id8) and web in _users and web not in _hidden:
            return True
    return False


def identity_of(client_id):
    """The identity (8 hex) a client here is known by, or None."""
    if _is_lxmf(client_id):
        return client_id[:8]
    lx = lxmf_of(client_id)
    return lx[:8] if lx else None


# Renames others should follow (a LoRa contact's new announced name, or
# the LoRa name giving way to the Wi-Fi one): the web chat folds a thread
# under the old name into the new one. [(time, old, new)], kept RENAME_S.
_renames = []
RENAME_S = 1800


def note_rename(old, new):
    if not old or not new or old == new:
        return
    now = steady.s()
    _renames[:] = [r for r in _renames if now - r[0] < RENAME_S and r[1] != old][-31:]
    _renames.append((now, old, new))


# Told to the other Stumps too, where someone writes with them (rrc_mesh, set by it).
REMOTE_RENAME = [None]


def renames():
    """{old nick: new nick} for recent renames (chains followed: a -> b -> c
    gives a: c)."""
    now = steady.s()
    out = {}
    for t, old, new in _renames:
        if now - t < RENAME_S:
            for k in out:
                if out[k] == old:
                    out[k] = new
            out[old] = new
    out = dict((k, v) for k, v in out.items() if k != v)
    return out


# Client ids (LXMF delivery hashes, hex) known to be other Stump nodes,
# from their "stump.node" beacons. Resolved to nicks only when asked,
# so it doesn't matter whether the beacon or the LXMF announce arrived
# first, or whether they've changed nick since. Bounded: a type flag
# is tiny, but nothing here grows without limit.
_stumps = set()
MAX_STUMPS = 64


# People whose app is a Stump app (FireFly...): it reads the Stump's own
# lines, so packs that reword them for plain apps leave it alone. Known
# when the identity proves itself the Stump-app way (/auth, /hello) or
# its LXMF announce carries a "stump" tag (APP_TAG). LXMF address -> 1,
# kept across restarts.
APPS_FILE = "stump_apps.json"
APPS_MAX = 500
_apps = {}
_apps_loaded = [False]
APP_TAG = "stump"


def _load_apps():
    if not _apps_loaded[0]:
        _apps_loaded[0] = True
        try:
            import store
            d = store.load_json(APPS_FILE, {})
            if isinstance(d, dict):
                _apps.update(d)
        except Exception:
            pass


def mark_app(lxmf_hex):
    """This LXMF address uses a Stump app."""
    if not lxmf_hex:
        return
    _load_apps()
    if lxmf_hex in _apps:
        return
    while len(_apps) >= APPS_MAX:
        _apps.pop(next(iter(_apps)))
    _apps[lxmf_hex] = 1
    try:
        import store
        store.save_json(APPS_FILE, _apps, "rrc")
    except Exception:
        pass


def is_app(lxmf_hex):
    _load_apps()
    return lxmf_hex in _apps


def app_tag_in(app_data):
    """An LXMF announce from a Stump app: [name, cost, features, tag, ...]
    with a tag starting "stump" (e.g. "stump:firefly/0.6"). Other apps'
    announces stop at three items, or carry something else there."""
    try:
        b0 = app_data[0]
        if not ((0x90 <= b0 <= 0x9f) or b0 == 0xdc):
            return False
        from urns import umsgpack
        d = umsgpack.unpackb(app_data)
        if isinstance(d, list) and len(d) > 3:
            t = d[3]
            if isinstance(t, bytes):
                t = t.decode("utf-8", "ignore")
            return isinstance(t, str) and t.startswith(APP_TAG)
    except Exception:
        pass
    return False


def is_far(nick):
    """Someone at another Stump: "rod@LaBuche", or, in a tribe, by their name
    alone (frontier.py)."""
    return "@" in str(nick) or (frontier.on() and str(find_client_by_nick(nick) or "").startswith("@"))


def is_stump(client_id):
    return client_id in _stumps


def mark_stump(client_id):
    if client_id in _stumps:
        return
    if len(_stumps) >= MAX_STUMPS:
        _stumps.pop()
    _stumps.add(client_id)


def stump_nicks():
    out = []
    if frontier.on():
        return out                    # (a tribe is one Stump to everyone)
    for cid in _stumps:
        u = _users.get(cid) or _reachable.get(cid)
        if u is not None and frontier.stump_ok(cid):
            out.append(u["nick"])
    return sorted(out)


# ---------------------------------------------------------------------
# Naming
# ---------------------------------------------------------------------

def _clean(text, limit):
    """Strips control characters and truncates. Control characters are
    removed rather than escaped because they have no legitimate use in a
    chat line and can wreck a terminal-style display."""
    out = []
    for ch in text:
        if ord(ch) >= 32 and ord(ch) != 127:
            out.append(ch)
        if len(out) >= limit:
            break
    return "".join(out).strip()


def clean_nick(nick):
    """Nicks are alphanumeric plus a few IRC-traditional characters.
    Anything else becomes '-', so a nick can never contain markup,
    whitespace that breaks alignment, or a character that would need
    escaping every time it is displayed."""
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_[]{}\\^`|"
    out = []
    for ch in nick:
        out.append(ch if ch in allowed else "-")
        if len(out) >= MAX_NICK_LEN:
            break
    cleaned = "".join(out).strip("-")
    return cleaned


def clean_room(name):
    """Room names are lowercase, alphanumeric and hyphens, no leading
    '#' (the UI adds that). Mirrors the hostname slugify used elsewhere
    in this project so room names are always URL-safe."""
    name = name.lstrip("#")
    out = []
    for ch in name.lower():
        out.append(ch if (ch.isalpha() or ch.isdigit()) else "-")
        if len(out) >= MAX_ROOM_NAME_LEN:
            break
    slug = "".join(out)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return canon(slug.strip("-"))


# A nick or a Stump's name already in use here gets a tag, the way a person
# would add something of their own (1.0.0-beta.60: it got a number,
# "LaBuche1", which read like a second LaBuche). Made from who it is, so the
# same person or Stump has the same tag on every Stump and after a restart.
TAG_CHARS = "abcdefghjkmnpqrstuvwxyz23456789"   # no 0/o, 1/l/i: read aloud without doubt


def nick_tag(client_id, salt=0):
    """Four characters from who it is: "k7q2"."""
    cid = str(client_id)
    h = 0
    for ch in cid:
        h = (h * 131 + ord(ch) + salt) & 0xFFFFFFFF
    out = ""
    for _ in range(4):
        out += TAG_CHARS[h % len(TAG_CHARS)]
        h //= len(TAG_CHARS)
    # A digit and a letter at least, so it reads as a tag ("j3d5"), not a word.
    if not any(c.isdigit() for c in out):
        out = out[:2] + TAG_CHARS[23 + (h % 8)] + out[3]
    return out


def tagged_nick(nick, client_id, salt=0):
    """nick-<tag>, within MAX_NICK_LEN."""
    return nick[:MAX_NICK_LEN - 5] + "-" + nick_tag(client_id, salt)


def bot_nick(nick):
    """A plugin bot's name in the chat: its nick with this Stump's tag,
    "Bavard-k7q2", the same on every Stump (from this Stump's LXMF
    address), so two Stumps' bots of the same plugin tell apart
    (1.0.0-beta.62). BarKeep itself, the Stump's own voice, isn't tagged."""
    me = (NODE or {}).get("lxmf") or (NODE or {}).get("name") or "stump"
    tag = "-" + nick_tag(me)
    return nick if nick.endswith(tag) else nick[:MAX_NICK_LEN - 5] + tag


def free_nick(nick, client_id, taken=None):
    """nick if no one else goes by it, else nick-<tag> (another tag in the
    unlikely case that one is taken too)."""
    taken = taken or nick_taken
    if not taken(nick, client_id):
        return nick
    for salt in range(8):
        t = tagged_nick(nick, client_id, salt)
        if not taken(t, client_id):
            return t
    return tagged_nick(nick, client_id, 99)


def is_tagged_from(nick, base):
    """Is nick base itself, or base with a tag?"""
    b = base[:MAX_NICK_LEN - 5]
    return nick == base or (nick.startswith(b + "-") and len(nick) == len(b) + 5
                            and all(c in TAG_CHARS for c in nick[len(b) + 1:]))


def default_nick(client_id):
    """A stable, non-identifying default so someone who never sets a
    nick still appears as a consistent person rather than 'anon' next to
    three other 'anon's. Derived from the client id, not shown as one --
    the raw id (an IP) is never displayed."""
    h = 0
    for ch in client_id:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return "firefly-%04x" % (h & 0xFFFF)     # a guest (Rodrigo, 22 Dec; "guest-" before 1.0.0-beta.144)


# ---------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------

def _prune_users(now=None):
    """Drops users who have gone quiet. Without this the roster only
    grows: every phone that ever joined would be listed forever as
    present, which makes /names actively misleading."""
    if now is None:
        now = steady.s()
    stale = [cid for cid, u in _users.items() if _is_gone(cid, u, now)]
    for cid in stale:
        _remember(cid, _users.pop(cid))
    # Hard ceiling as a second line of defence: if somehow still over
    # the cap, drop the least recently seen.
    # From the address with the most guests first, and profiles last: one
    # browser making up visitors pushes out its own (1.0.0-beta.170). The
    # address is the one kept with each of them: guard's table is short.
    while len(_users) > MAX_USERS:
        per = {}
        for cid, u in _users.items():
            if cid[:2] != "p:":
                per.setdefault(u.get("net") or cid, []).append(cid)
        most = max((len(v) for v in per.values()), default=0)
        of = [c for v in per.values() if len(v) == most for c in v] or list(_users)
        cid = min(of, key=lambda c: _users[c]["last_seen"])
        _remember(cid, _users.pop(cid))


def _is_browser(cid):
    """Known by a cookie: a guest's ID or a profile. (Not an app, known by
    its address, nor anyone on LoRa: they come and go as before.)"""
    cid = str(cid)
    return cid.startswith("p:") or (len(cid) == 21 and cid[0] == "v")


def _is_gone(cid, u, now):
    if not _is_browser(cid):
        return now - u["last_seen"] > USER_TIMEOUT
    return now - u["last_seen"] > GONE_S or ("bye" in u and now - u["bye"] > BYE_S)


def is_away(cid):
    """In a browser, here, but quiet or not looking (or their page just closed)."""
    u = _users.get(cid)
    now = steady.s()
    return bool(u) and _is_browser(cid) and ("bye" in u or now - u["last_seen"] > AWAY_S
                                             or now - u.get("hid", now) > AWAY_S)


def looking(client_id, yes):
    """Their page asked for news, and is on their screen or not. Not for
    AWAY_S: away, though it still asks (1.0.0-beta.152) -- a phone on its
    charger goes on asking with its screen locked."""
    u = _users.get(client_id)
    if u is None:
        return
    if yes:
        u.pop("hid", None)
    elif "hid" not in u:
        u["hid"] = steady.s()


def goodbye(client_id):
    """Their page closed: gone in BYE_S, unless they're heard again."""
    u = _users.get(client_id)
    if u is not None and _is_browser(client_id):
        u["bye"] = steady.s()


def still_here(client_id):
    """They asked for another of the Stump's pages: still here."""
    u = _users.get(client_id)
    if u is not None:
        u["last_seen"] = steady.s()
        _heard_again(u)
        _from(client_id, u)


def _from(client_id, u):
    """The network address they ask from, kept with them (_prune_users)."""
    try:
        import guard
        a = guard._k(client_id)
    except ImportError:
        return
    if a != client_id:
        u["net"] = a


def _heard_again(u):
    """Heard after their page's goodbye: another page of theirs, or the same
    one refreshed -- unless it's what the closed page had already sent."""
    if "bye" in u and u["last_seen"] - u["bye"] > BYE_LATE_S:
        del u["bye"]


# People who left (in a browser, or an app that gave its key): their public key, so that the sealed DMs
# they sent can still be checked (on another device too), and that one can
# be sealed for their return; and their nick and room, theirs again if they
# come back and nobody took the name. cid -> {"nick", "room", "pub", "addr",
# "at", "back"}. In memory, as everything here.
_past = {}


def _remember(cid, u, back=True):
    if not _is_browser(cid):
        # An app: its key too (1.0.0-beta.154; it went after 5 quiet minutes,
        # the padlock with it). Under the key's own address, never the
        # app's: someone else may have that one tomorrow. Its nick and room
        # aren't given back, as before: it says its name when it returns.
        if _is_lxmf(cid) or not u.get("pub"):
            return
        cid, back = "a:" + u["addr"], False
    elif not (u.get("pub") or (back and u["nick"] != default_nick(cid))):
        return
    now = steady.s()
    for k in [k for k, p in _past.items() if now - p["at"] > DM_TTL_SECONDS]:
        _past.pop(k)
    _past.pop(cid, None)
    while len(_past) >= MAX_PAST:
        _past.pop(min(_past, key=lambda k: _past[k]["at"]))
    _past[cid] = {"nick": u["nick"], "room": u["room"], "pub": u.get("pub"), "addr": u.get("addr"),
                  "at": now, "back": back}


def _past_key(nick=None, addr=None, cid=None):
    """The key of someone who left, the latest by that name: key_of's answer
    with "gone", or None."""
    best = None
    for k, p in _past.items():
        if (p["pub"] and steady.s() - p["at"] <= DM_TTL_SECONDS
                and (addr is not None or _prefer.get(p["addr"]) != "lora")   # (LoRa preferred: LoRa it is)
                and (k == cid or (nick is not None and p["nick"].lower() == nick.lower())
                     or (addr is not None and p["addr"] == addr))
                and (best is None or p["at"] >= best["at"])):
            best = p
    return {"nick": best["nick"], "pub": best["pub"], "addr": best["addr"], "gone": True} if best else None


def people():
    """Everyone on this Stump, whatever their room: [nick, room, away (0 or
    1)], for the page's list; then those on the other Stumps whose room is
    known, as nick@stump."""
    _prune_users()
    import mods
    out = {}
    for cid, u in _users.items():
        if same_web(cid) is None and cid not in _hidden and not mods.total(cid):
            out[u["nick"]] = [u["nick"], u["room"], 1 if is_away(cid) else 0]
    far = {}
    for cid, r in _reachable.items():
        if "room" in r and not r.get("gone") and r["nick"] not in out and same_web(cid) is None:
            far[r["nick"]] = [r["nick"], r["room"], r["away"]]
    if frontier.on():
        out.update(far)
        far = {}
    return [out[n] for n in sorted(out)] + [far[n] for n in sorted(far)]


def touch_user(client_id, nick=None, room=None):
    """Records that a client is present and active. Returns their state."""
    now = steady.s()
    u = _users.get(client_id)
    if u is None:
        p = _past.get(client_id)
        if p is not None and p["back"]:         # back: the nick and room they had
            if not nick and not nick_taken(p["nick"], client_id):
                nick = p["nick"]
            if not room and room_exists(p["room"]):
                room = p["room"]
        u = {"nick": nick or default_nick(client_id),
             "room": room or DEFAULT_ROOM,
             "last_seen": now}
        _users[client_id] = u
    else:
        if nick:
            u["nick"] = nick
        if room:
            u["room"] = room
        u["last_seen"] = now
        _heard_again(u)
    if frontier.on():
        u["room"] = frontier.place(client_id, u["room"])     # (not a member: the lobby, whatever was asked)
    _from(client_id, u)
    _prune_users(now)
    return u


def drop_user(client_id):
    """Removes a client from the room roster immediately. Used by
    rrc_mesh when a mesh peer leaves, so /names stops listing someone
    the room was just told had left. A guest who left by the portal: their
    key is kept, not their nick."""
    u = _users.pop(client_id, None)
    if u is not None:
        _remember(client_id, u, back=False)


# Who just left by the portal or logged out: what their page had already
# sent comes in after the "leave", and signed them in again under the same
# name, "here" for as long as anyone quiet (1.0.0-beta.168).
_left = {}


def leave(*client_ids):
    now = steady.s()
    for k in [k for k, t in _left.items() if now - t > BYE_LATE_S]:
        _left.pop(k)
    for cid in client_ids:
        drop_user(cid)
        _left[cid] = now


def just_left(client_id):
    t = _left.get(client_id)
    return t is not None and steady.s() - t <= BYE_LATE_S


def comes_in(client_id):
    """At the portal again: at once, however lately they left."""
    _left.pop(client_id, None)


def get_user(client_id):
    return _users.get(client_id) or touch_user(client_id)


def nick_taken(nick, by_client):
    """Prevents two people appearing under the same name. Case
    insensitive, because 'Bob' and 'bob' reading as different people in
    a chat window is a genuine source of confusion."""
    low = nick.lower()
    # A registered profile's nick (profiles.py) is its owner's alone: they
    # are "p:<nick>" while logged in.
    if by_client != "p:" + low:
        try:
            import profiles
            if profiles.is_registered(low):
                return True
        except ImportError:
            pass
    for table in (_users, _reachable):
        for cid, u in table.items():
            if cid != by_client and u["nick"].lower() == low and not _same_person(cid, by_client):
                return True
    return False


def release_registered_nicks():
    """A registered profile's nick (profiles.py: made here, or arrived from
    another Stump of the chain) held by someone else: they go back to
    their default name, the room told. Returns how many."""
    try:
        import profiles
    except ImportError:
        return 0
    n = 0
    for cid, u in list(_users.items()):
        low = u["nick"].lower()
        if cid != "p:" + low and not str(cid).startswith("p:") and profiles.is_registered(low):
            old, new = u["nick"], default_nick(cid)
            u["nick"] = new
            system(u["room"], ev_rename(old, new))
            n += 1
    return n


def users_in_room(room):
    _prune_users()
    room = canon(room)
    import mods
    return sorted(set(u["nick"] for cid, u in _users.items()
                      if u["room"] == room and same_web(cid) is None and cid not in _hidden
                      and not mods.total(cid)))


# Who is in a shared room on the OTHER Stumps (#lora-mesh), as each told
# this one (rrc_mesh: a "[NAMES] ..." line): stump id -> {"who", "rooms":
# {room: [nicks]}, "at"}. Kept REMOTE_NAMES_S after the last word.
_remote_names = {}
_remote_seq = [0]          # (which list came last, even within a second)
REMOTE_NAMES_S = 900
MAX_REMOTE_STUMPS = 16


def set_remote_names(stump_id, who, room, nicks):
    room = canon(room)
    e = _remote_names.get(stump_id)
    if e is None:
        if len(_remote_names) >= MAX_REMOTE_STUMPS:
            _remote_names.pop(min(_remote_names, key=lambda k: _remote_names[k]["at"]))
        e = _remote_names[stump_id] = {"who": who, "rooms": {}, "at": 0}
    _remote_seq[0] += 1
    e["who"], e["at"], e["seq"] = who, steady.s(), _remote_seq[0]
    # Each one a nick, or (nick, identity): the identity (8 hex) lets this
    # Stump see it's someone who is here too, and not list them twice.
    e["rooms"][room] = [n if isinstance(n, tuple) else (n, None) for n in nicks if n][:60]


# (room, stump id) -> is that room one with it? A whole list (rrc_mesh's
# "[PEOPLE]") names rooms that aren't: its #main isn't this one's.
REMOTE_SHARED = [None]


def set_remote_people(stump_id, who, rooms):
    """The whole list of another Stump: {room: [(nick, identity)]}. It
    replaces what that Stump said before."""
    _remote_names.pop(stump_id, None)
    set_remote_names(stump_id, who, DEFAULT_ROOM, [])
    e = _remote_names[stump_id]
    e["whole"] = True
    for room in rooms:
        e["rooms"][canon(room)] = rooms[room][:60]


def _one_with(e, room, stump_id):
    fn = REMOTE_SHARED[0]
    return not e.get("whole") or fn is None or fn(room, stump_id)


def remote_names(room):
    """"nick@stump" for everyone the other Stumps say is in this room."""
    room = canon(room)
    now = steady.s()
    out, seen = [], set()
    # Newest first: someone on two other Stumps is listed once, where they
    # were heard last; someone who is here too, not at all (they're here).
    for k in sorted(_remote_names, key=lambda k: -_remote_names[k].get("seq", 0)):
        e = _remote_names[k]
        if now - e["at"] > REMOTE_NAMES_S:
            _remote_names.pop(k)
            continue
        if not _one_with(e, room, k):
            continue
        for n, ident in e["rooms"].get(room, []):
            if ident and (ident in seen or local_identity(ident)):
                continue
            if ident:
                seen.add(ident)
            if frontier.tribe(k):
                if "p:" + n.lower() in _users:
                    continue              # (their profile, open here too)
                n = (_reachable.get("@" + k + ":" + n.lower()) or {}).get("nick") or n
                if n not in out:
                    out.append(n)
                continue
            out.append(n + "@" + e["who"])
    return out


def names_in_room(room):
    """Who's in a room: here, then on the other Stumps (nick@stump)."""
    if frontier.on():
        return sorted(set(users_in_room(room) + remote_names(room)))
    return users_in_room(room) + sorted(remote_names(room))


def names_marked(room):
    """names_in_room for /names: an op as "@nick", a mod as "%nick" (mods.py)."""
    import mods
    _prune_users()
    room = canon(room)
    here = {}
    for cid, u in _users.items():
        if u["room"] == room and same_web(cid) is None and cid not in _hidden and not mods.total(cid):
            here[u["nick"]] = mods.mark(cid, room) + u["nick"]
    if frontier.on():
        for n in remote_names(room):
            here.setdefault(n, mods.mark(find_client_by_nick(n), room) + n)
        frontier.names(room, here)
        return [here[n] for n in sorted(here)]
    return [here[n] for n in sorted(here)] + sorted(remote_names(room))


# ---------------------------------------------------------------------
# Rooms and messages
# ---------------------------------------------------------------------

def room_names(client_id=None):
    """(client_id: as this person sees them; someone in the lobby, the lobby.)
    'main' always first, the rest alphabetical -- a stable order, so
    the room list doesn't reshuffle under someone mid-click."""
    # #lora-mesh shows when there's a radio, on this Stump or on one it
    # reaches (1.0.0-beta.123, M1.4: a channel per transport that exists).
    others = sorted(r for r in _rooms if r != DEFAULT_ROOM
                    and not (r == MESH_ROOM and (no_lora() or not auto_open_ok(MESH_ROOM))))
    if client_id is not None and frontier.on():
        return [r for r in [DEFAULT_ROOM] + others if frontier.room_ok(client_id, r)]
    return [DEFAULT_ROOM] + others


def room_exists(room):
    return canon(room) in _rooms


def topic(room, lang=None):
    room = canon(room)
    if room == MESH_ROOM and no_lora():
        return "⊘ " + i18n.t("lora_none", lang or i18n.DEFAULT_LANG)
    if frontier.on() and room in frontier.lobbies() and not _topics.get(room):
        return frontier.topic(room, lang or i18n.DEFAULT_LANG)
    if room in _topics:
        return _topics[room]
    key = _DEFAULT_TOPIC_KEYS.get(room)
    return i18n.t(key, lang or i18n.DEFAULT_LANG) if key else ""


def set_topic(room, text):
    room = canon(room)
    if room not in _rooms:
        return False
    _topics[room] = _clean(text, 120)
    frontier.changed()
    return True


def create_room(name):
    """Returns (room, error). Joining an existing room is not an error --
    /join on a room that already exists should just work, the way it
    does on IRC."""
    slug = clean_room(name)
    if not slug:
        return None, "room names need at least one letter or number"
    if slug in _rooms:
        return slug, None
    if len(_rooms) >= MAX_ROOMS:
        return None, "room limit reached (%d) -- try an existing one" % MAX_ROOMS
    _rooms[slug] = []
    _topics[slug] = ""
    return slug, None


def post(room, nick, body, kind="msg", via=None, bot=False):
    """Adds a line to a room. Returns the message, or None if rejected.

    Oldest messages are dropped past MAX_MESSAGES_PER_ROOM rather than
    refusing new ones -- a room that stops accepting messages when it
    fills up would be broken; one that forgets its oldest lines is just
    a scrollback limit, which is what every chat client has anyway."""
    room = canon(room)
    if room not in _rooms:
        return None
    body = _clean(body, MAX_MESSAGE_LEN)
    if not body:
        return None
    if via and "@" in str(nick) and kind != "system":
        # Someone on another Stump, muted or banned here (mods.py): not shown.
        import mods
        if mods.remote_hidden(room, nick, via):
            return None
    msg = {"id": _next_id[0], "ts": unix_now(), "nick": nick,
           "body": body, "kind": kind, "t0": _steady_ms()}
    if via:
        # Relayed from another Stump of the chain (rrc_mesh): never sent
        # on to other Stumps, which hear the original themselves.
        msg["via"] = via
    if bot:
        # Said by a bot or a plugin (BarKeep, the Tavernier): for the people
        # here, not sent to the other Stumps -- there it looked like a
        # person, "BarKeep@LaBuche", whom nobody could DM ("⊖ BarKeep").
        msg["bot"] = True
    _next_id[0] += 1
    msgs = _rooms[room]
    msgs.append(msg)
    if len(msgs) > MAX_MESSAGES_PER_ROOM:
        del msgs[:len(msgs) - MAX_MESSAGES_PER_ROOM]
    return msg


def system(room, body):
    return post(room, "*", body, kind="system")


def since(room, last_id):
    """Messages newer than last_id. The client polls with the highest id
    it has seen, so it only ever receives what it is actually missing --
    the whole room isn't re-sent on every poll."""
    room = canon(room)
    if room not in _rooms:
        return []
    return [m for m in _rooms[room] if m["id"] > last_id]


def for_reader(msgs):
    """Lines as the web poll sends them (1.0.0-beta.109): each with "age",
    the seconds since it reached this Stump on its steady clock, so the
    reader's own clock shows when it was said; the Stump's date doesn't
    matter. Copies only what's sent (since() itself is called often by
    the mesh, and copying there would churn a board's memory)."""
    out = []
    for m in msgs:
        c = dict(m)
        t0 = c.pop("t0", None)
        if t0 is not None:
            c["age"] = _age_s(t0)
        out.append(c)
    return out


def find_client_by_nick(nick):
    """Resolves a nick to the client it belongs to. Case-insensitive,
    because 'Bob' and 'bob' being different people is the kind of
    confusion that loses a private message to the wrong person."""
    # "~" marks a mesh user in room notices ("✓ ~rod") and can't be part
    # of a nick (clean_nick doesn't allow it), so "/msg ~rod" copied from
    # a notice still reaches rod.
    low = (nick or "").lstrip("~").lower()
    for table in (_users, _reachable):
        for cid, u in table.items():
            if u["nick"].lower() == low and cid not in _hidden:
                lx = cid if _is_lxmf(cid) else lxmf_of(cid)
                if lx and _prefer.get(lx) == "lora" and (lx in _reachable or lx in _users):
                    return lx                    # they chose LoRa: reached there
                return same_web(cid) or cid      # (on Wi-Fi now: reached there)
    return None


DM_TTL_SECONDS = 72 * 3600   # DMs are kept up to 72 hours since receipt --
                             # in-memory only, same as everything else in
                             # this module: a power cycle clears _dms
                             # (see reset() below) exactly like it clears
                             # _rooms, there is no SD-card path for this
                             # data at all. This constant is the ONLY
                             # thing that removes a message before that.


def _prune_dms(cid, now=None):
    """Drops DMs in this recipient's box older than DM_TTL_SECONDS --
    the PRIMARY retention rule, checked first and given priority over
    the count-based ceiling below: a message inside its 72-hour window
    is not evicted just because a burst of other messages arrived after
    it, the way the file-storage FIFO would evict an old upload to make
    room for a new one. Time decides what goes; count is only a
    last-resort safety valve for the case time-based pruning alone
    doesn't bound (a flood of messages all arriving within the same
    72 hours), not the everyday mechanism -- MAX_DMS_PER_USER exists for
    exactly that narrower case, not as the normal way DMs disappear.
    """
    box = _dms.get(cid)
    if not box:
        return
    if now is not None:                    # (a test's wall time, as before)
        box[:] = [m for m in box if now - m["ts"] <= DM_TTL_SECONDS]
        return
    # Counted on the steady clock (1.0.0-beta.109): setting the Stump's
    # date from /admin used to drop every DM at once (26 years "later").
    box[:] = [m for m in box if "t0" not in m or _age_s(m["t0"]) <= DM_TTL_SECONDS]


# -- People's public keys (E4): what a browser that can seal gives its
# Stump, so others can seal DMs to it. Only the public half (64 bytes:
# X25519 then Ed25519, Reticulum's), kept with the visitor in memory, and
# its LXMF address -- as a phone's browser has nothing else to tell the
# Stump who signed a sealed DM.
_LXMF_NAME = None


def _lxmf_address(pub):
    global _LXMF_NAME
    try:
        import hashlib
    except ImportError:
        import uhashlib as hashlib
    if _LXMF_NAME is None:
        _LXMF_NAME = hashlib.sha256(b"lxmf.delivery").digest()[:10]
    ident = hashlib.sha256(pub).digest()[:16]
    return hashlib.sha256(_LXMF_NAME + ident).digest()[:16]


# Sealed DMs waiting for their reader's browser (1.0.0-beta.135), in
# memory, when the propagation node is off: LXMF address (hex) ->
# [{"from", "body", "ts"}]. A restart drops them, like every DM in memory.
_held = {}
HELD_MAX_ADDRS = 64


def _b64(data=None, text=None):
    try:
        import ubinascii as b
    except ImportError:
        import binascii as b
    if text is not None:
        return b.a2b_base64(text)
    return b.b2a_base64(data).decode().strip()


def sealed_to(body):
    """The LXMF address (hex) a sealed DM is for: its first 16 bytes."""
    try:
        raw = _b64(text=body[len(SEALED_PREFIX):len(SEALED_PREFIX) + 24])
    except Exception:
        return None
    return raw[:16].hex() if len(raw) >= 16 else None


def lora_key(cid):
    """The public key (hex) of someone on LoRa, from their app's announce;
    None: not heard yet, or a Stump (it answers by itself, unsealed)."""
    if not _is_lxmf(cid) or is_stump(cid) or (cid not in _users and cid not in _reachable):
        return None
    try:
        from urns.identity import Identity
        i = Identity.recall(bytes.fromhex(cid))
        return i.get_public_key().hex() if i is not None else None
    except Exception:
        return None


TRIBE_HOLDER = [None]            # rrc_mesh: who has this address at the tribe's other Stumps


def holder_of(addr):
    """The visitor here who holds the key for addr, or None: a browser, an
    app on Wi-Fi, or (1.0.0-beta.156) someone on LoRa -- LoRa first for
    someone who prefers it."""
    lora = lora_key(addr) is not None
    if lora and _prefer.get(addr) == "lora":
        return addr
    for cid, u in _users.items():
        if u.get("addr") == addr:
            return cid
    if not lora and frontier.on() and TRIBE_HOLDER[0] is not None:
        return TRIBE_HOLDER[0](addr)           # (at another Stump of the tribe)
    return addr if lora else None


def nick_of(cid):
    u = _users.get(cid) or _reachable.get(cid)
    return u["nick"] if u else None


# A kept DM is as old as when it was written, not as when it's delivered
# (1.0.0-beta.149; the rule of 10 Dec: the Stump counts, the reader's clock
# says the time). In memory it has its own "t0"; one on the SD card has it
# here, by the end of its text -- lost with a restart, when nobody can tell
# how long the board was off: then it's as old as its delivery, as before.
SEAL_TAIL = 24                 # the end of a sealed text: its own check, unlike any other's
_sd_since = {}                 # seal's tail -> steady ms
_last_held = [None, None]      # the last DM kept and where, for its sender's copy (keep_sent)


def hold_sealed(from_nick, addr, body):
    """Keeps a sealed DM until the browser with addr's key is back: on the
    SD card when the propagation node is on ("sd"), else in memory ("ram")."""
    where = _hold_sealed(from_nick, addr, body)
    _last_held[:] = [body, where]
    _seek(addr)
    return where


# Kept for someone this Stump doesn't know: after a restart it may have lost
# the way to someone on LoRa, whose DMs then waited for their app's next
# announce (1.0.0-beta.162). Asked for once in SEEK_S; and all of them
# together SEEK_BURST at once, then one every SEEK_EVERY: a DM to a made-up
# address costs its sender nothing, and each question is airtime.
SEEK_S = 600
SEEK_EVERY = 60
SEEK_BURST = 3
_sought = {}                   # address (hex) -> when it was asked for


def _seek(addr):
    now = steady.s()
    if now - _sought.get(addr, now - SEEK_S) < SEEK_S or _past_key(addr=addr) is not None:
        return False                         # (someone who was here in a browser isn't on the radio)
    if not guard.allow("seek", "all", every=SEEK_EVERY, burst=SEEK_BURST):
        return False
    while len(_sought) >= HELD_MAX_ADDRS:
        _sought.pop(min(_sought, key=lambda a: _sought[a]))
    _sought[addr] = now
    try:
        from urns.transport import Transport
        Transport.request_path(bytes.fromhex(addr))
    except Exception as e:
        print("[rrc] couldn't ask for %s: %s" % (addr[:8], e))
        return False
    return True


def _hold_sealed(from_nick, addr, body):
    try:
        import propagation
        if propagation.hold_sealed(bytes.fromhex(addr), _b64(text=body[len(SEALED_PREFIX):]), from_nick):
            while len(_sd_since) >= 4 * MAX_DMS_PER_USER:
                _sd_since.pop(min(_sd_since, key=lambda k: _sd_since[k]))
            _sd_since[body[-SEAL_TAIL:]] = _steady_ms()
            return "sd"
    except Exception as e:
        print("[rrc] sealed DM not kept on the SD card:", e)
    box = _held.setdefault(addr, [])
    if any(h["body"] == body and h["from"] == from_nick for h in box):
        return "ram"
    box.append({"from": from_nick, "body": body, "ts": unix_now(), "t0": _steady_ms(), "alt": _sealed_again(body)})
    del box[:-MAX_DMS_PER_USER]
    while len(_held) > HELD_MAX_ADDRS:
        oldest = min(_held, key=lambda a: _held[a][0]["ts"] if _held[a] else 0)
        del _held[oldest]
    return "ram"


def _deliver_held(client_id, addr):
    """What waited for this browser's key goes to its inbox (or, for someone
    on LoRa heard again, on its way to them)."""
    nick = nick_of(client_id)
    if not nick:
        return
    for h in _held.pop(addr, []):
        if _age_s(h["t0"]) <= DM_TTL_SECONDS:
            if "audio" in h:
                # (whole: it waits on while they're on LoRa only)
                if put_sealed_voice(h["from"], h["audio"][1], h["audio"][2], t0=h["t0"])[0] is not None:
                    _was_delivered(h["body"])
                continue
            send_dm(h["from"], nick, h["body"], t0=h["t0"], cid=client_id, again=h.get("alt"))
            _on_its_way(client_id, h["body"])
    try:
        import propagation
        for who, lxm in propagation.take_sealed(bytes.fromhex(addr), notes=not _is_lxmf(client_id)):
            if who[:1] == "\x01":                # a voice note (put_sealed_voice)
                ms, who = who[1:].split("\x01", 1)
                if put_sealed_voice(who, lxm, int(ms), t0=_sd_since.pop(_voice_tail(lxm), None))[0] is not None:
                    _was_delivered(_voice_tail(lxm))
                continue
            body = SEALED_PREFIX + _b64(data=lxm)
            send_dm(who, nick, body, t0=_sd_since.pop(body[-SEAL_TAIL:], None), cid=client_id)
            _on_its_way(client_id, body)
        mail_came(addr, client_id)
    except Exception as e:
        print("[rrc] sealed DMs on the SD card not delivered:", e)


MAIL_LONG = 10


def mail_came(addr, cid=None):
    """A text too long for one packet, from Sideband or NomadNet: they ask for a
    link, which only the browser could open, then leave it at a propagation
    node. Left at this one, for someone in a browser here (cid, when it's
    known): theirs, as any sealed DM (1.0.0-beta.168). Still sealed: this
    Stump can't read it."""
    cid = cid or holder_of(addr)
    if cid is None or not _is_browser(cid):
        return 0                                 # (an app collects its own)
    import propagation
    got = propagation.take_uploaded(bytes.fromhex(addr))
    for lxm in got:
        body = SEALED_PREFIX + _b64(data=lxm)
        send_dm("", None, body, cid=cid, most=len(body))
    # Memory: the latest few of these only.
    box = _dms.get(cid, [])
    for m in [m for m in box if len(m["body"]) > SEALED_MAX_LEN][:-MAIL_LONG]:
        box.remove(m)
    return len(got)


def _on_its_way(cid, body):
    """A kept DM left for its reader: theirs in a browser; by radio, still
    waiting for their app's proof (1.0.0-beta.162: said delivered before)."""
    if not _is_lxmf(cid):
        _was_delivered(body)
        return
    tail = body[-SEAL_TAIL:]
    for box in _dms.values():
        for m in box:
            if m.get("wk") == tail:
                m["w"] = "lora"


def _was_delivered(body):
    """The sender's copy of this DM no longer waits."""
    tail = body[-SEAL_TAIL:]
    for box in _dms.values():
        for m in box:
            if m.get("wk") == tail:
                del m["wk"], m["w"]


def waiting(client_id):
    """The DMs this visitor sent that are still kept for their reader:
    {message id: "ram" or "sd"} (1.0.0-beta.149), or "away": in the box of
    someone who hasn't read it since (1.0.0-beta.151)."""
    out = {}
    for m in _dms.get(client_id, []):
        if "wc" in m:
            r = _users.get(m["wc"])
            if r is not None and r.get("read", 0) * 1000 >= m["t0"]:
                del m["wc"], m["w"]
        if "w" in m:
            out[m["id"]] = m["w"]
    return out


# A key is listed for a visitor only once their browser proves it holds the
# private half (1.0.0-beta.147): it signs a challenge made for that visitor,
# in this run of the Stump.
_boot_secret = []


def key_challenge(client_id):
    """What this visitor's browser signs (hex): theirs alone, and only
    until the Stump restarts."""
    import os
    try:
        import hashlib
    except ImportError:
        import uhashlib as hashlib
    if not _boot_secret:
        _boot_secret.append(os.urandom(16))
    return hashlib.sha256(_boot_secret[0] + str(client_id).encode()).digest()[:16].hex()


def prove_key(client_id, pub_hex, sig_hex):
    """set_key, once the signature shows the key is theirs."""
    try:
        pub, sig = bytes.fromhex(pub_hex), bytes.fromhex(sig_hex)
        if len(pub) != 64 or len(sig) != 64:
            return False
        from urns.crypto.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(pub[32:]).verify(sig, ("stump-key:" + key_challenge(client_id)).encode())
    except Exception:
        return False
    return set_key(client_id, pub_hex)


# Someone on another Stump ("rod@LaBuche"): their key is asked of that Stump
# when it's needed (rrc_mesh.remote_key), set by it.
REMOTE_KEY = [None]
REMOTE_VIA = [None]              # is that contact on LoRa, as their Stump said?
REMOTE_BY_ADDR = [None]          # an address (hex) -> {"nick", "pub", "addr"}, of those it has asked for
LORA_TEXT = 287                  # letters.MAX_TEXT


def remote_key(nick):
    """(key, state) for someone on another Stump: {"nick", "pub", "addr"} or
    None; state "ok", "asking" (their Stump was asked), "none" (they have no
    key, or their Stump can't say) or "gone" (nobody known by that name).
    (None, None) for someone here."""
    cid = find_client_by_nick(nick)
    if cid is None:
        return (None, "gone") if "@" in str(nick) else (None, None)
    if not str(cid).startswith("@") or REMOTE_KEY[0] is None:
        return None, None
    pub, state = REMOTE_KEY[0](cid)
    if pub is None:
        return None, state
    out = {"nick": _reachable[cid]["nick"], "pub": pub, "addr": _lxmf_address(bytes.fromhex(pub)).hex()}
    if REMOTE_VIA[0] is not None and REMOTE_VIA[0](cid):
        out["via"], out["max"] = "lora", LORA_TEXT      # (their Stump said they're on LoRa)
    if _reachable[cid].get("gone"):
        out["gone"] = True
    return out, "ok"


def set_key(client_id, pub_hex):
    """This visitor's public key (128 hex), already proven theirs
    (prove_key). False if it isn't one."""
    try:
        pub = bytes.fromhex(pub_hex)
    except (ValueError, TypeError):
        return False
    if len(pub) != 64:
        return False
    u = touch_user(client_id)
    u["pub"] = pub_hex.lower()
    u["addr"] = _lxmf_address(pub).hex()
    _past.pop(client_id, None)
    _past.pop("a:" + u["addr"], None)
    _deliver_held(client_id, u["addr"])
    return True


def key_of(nick=None, addr=None):
    """{"nick", "pub", "addr"} of someone here, by nick or LXMF address, or
    None; of someone who left ("gone": True), when nobody here has that name
    or key now."""
    if nick is not None:
        cid = find_client_by_nick(nick)
        u = _users.get(cid) if cid is not None else None
        if cid is None:
            return _past_key(nick=nick)
        pub = lora_key(cid)
        if pub is not None:
            # On LoRa: the key in their app's announce. "via" and "max": one
            # packet holds that much text (UTF-8 bytes); the page cuts there.
            return {"nick": nick_of(cid), "pub": pub, "addr": cid, "via": "lora", "max": LORA_TEXT}
        if u is None or not u.get("pub"):
            # An app that left the Wi-Fi, still heard over Reticulum: listed
            # by its LXMF address, the one its key was kept under. Or back
            # (/hello says who it is) and about to give its key again.
            lx = cid if _is_lxmf(cid) else lxmf_of(cid)
            p = _past.get("a:" + lx) if lx else None
            if p is not None and (lx == cid or p["nick"] == u["nick"]):
                return _past_key(cid="a:" + lx)
            return _past_key(cid=cid)
    else:
        u = None
        for v in _users.values():
            if v.get("addr") == str(addr).lower():
                u = v
                break
    if not u or not u.get("pub"):
        if nick is not None:
            return None
        addr = str(addr).lower()
        pub = lora_key(addr)
        if pub is not None:
            return {"nick": nick_of(same_web(addr) or addr), "pub": pub, "addr": addr, "via": "lora", "max": LORA_TEXT}
        far = REMOTE_BY_ADDR[0](addr) if REMOTE_BY_ADDR[0] is not None else None
        return far or _past_key(addr=addr)
    return {"nick": u["nick"], "pub": u["pub"], "addr": u["addr"]}


def has_key(client_id):
    u = _users.get(client_id)
    return bool(u and u.get("pub"))


def send_dm(from_nick, to_nick, body, audio=None, t0=None, cid=None, sealed=False, pieces=None, again=None, most=0):
    """Queues a private message. Returns (ok, error_or_recipient_nick).
    t0: when it was written (steady ms), for one that was kept.
    sealed: its audio is a sealed note; pieces: ... in pieces, their group.
    cid: whose box, when it's known better than by a nick (a sealed DM).
    again: the same DM, sealed again (split_copy), for one that was kept.
    most: a longer limit than a page's, for one an app left (mail_came).

    Delivered by polling, same as room messages -- the recipient picks
    it up on their next cycle. Bounded per recipient as a safety valve
    only (see MAX_DMS_PER_USER and _prune_dms's own docstring for why
    that's now secondary to the 72-hour rule): someone who never comes
    back must not accumulate messages forever on a board with finite
    RAM, so the oldest are dropped rather than new ones refused, but
    only once time-based pruning alone hasn't kept the count down.
    """
    body = _clean(body, max(most, SEALED_MAX_LEN) if str(body).startswith(SEALED_PREFIX) else MAX_MESSAGE_LEN)
    if not body:
        return False, "nothing to send"
    if cid is None:
        cid = find_client_by_nick(to_nick)
    if cid is None:
        return False, "no one here called '%s' -- /names shows who is" % to_nick
    user = _users.get(cid) or _reachable.get(cid)
    now = unix_now()
    _prune_dms(cid)
    if audio is None and body.startswith(SEALED_PREFIX):
        # Its sender got no answer and sent the very same one again
        # (1.0.0-beta.162). From the same name only.
        if any(m["body"] == body and m["nick"] == from_nick for m in _dms.get(cid, ())):
            return True, user["nick"]
    msg = {"id": _next_id[0], "ts": now, "nick": from_nick,
           "body": body, "kind": "dm", "t0": _steady_ms() if t0 is None else t0}
    if _is_lxmf(cid):
        again = again or _sealed_again(body)
        if again:
            msg["alt"] = again               # (letters.queue takes them)
    if audio is not None:
        msg["audio"] = audio
        if sealed:
            msg["sv"] = 1
        if pieces:
            msg["vp"] = pieces
    _next_id[0] += 1
    box = _dms.setdefault(cid, [])
    box.append(msg)
    if audio is not None:
        _bound_voices(box)
    _bound_box(box)
    return True, user["nick"]


def _bound_voices(box):
    """Audio is the heavy part: the newest few per inbox, and a cap on all
    of it together (an Opus note can be ~15 KB)."""
    voices = [m for m in box if "audio" in m]
    for old in voices[:-VOICE_PER_RECIPIENT]:
        box.remove(old)
    held = [(m["id"], c) for c, b in _dms.items() for m in b if "audio" in m]
    total = sum(len(m["audio"][1]) for b in _dms.values() for m in b if "audio" in m)
    for mid, c in sorted(held):
        if total <= VOICE_TOTAL_BYTES:
            break
        for m in _dms[c]:
            if m["id"] == mid:
                total -= len(m["audio"][1])
                _dms[c].remove(m)
                break


def _bound_box(box):
    """The oldest out first, past MAX_DMS_PER_USER."""
    if len(box) > MAX_DMS_PER_USER:
        del box[:len(box) - MAX_DMS_PER_USER]


# Your half of a thread (1.0.0-beta.148; Rodrigo's bench, 24 Dec: after a
# login on another browser only the DMs received were there). The page sends,
# with a DM, a copy sealed to the sender's own key: "/msg bob ...\n" and
# "e2e1:...". It's kept in the sender's own box, with the DMs received: one
# queue, the same 60 and the same 72 hours for both. The Stump can't read it.
# For someone on LoRa the page seals the DM a few times more (1.0.0-beta.162):
# the same message each time, so an app shows it once, but another packet.
# Reticulum drops a packet it has seen: sent again as it was, one lost
# behind another Stump never arrived. They follow the copy, a line each, and
# are taken with their own DM only (send_dm), before anything else is read.
AGAIN_MAX = 3
_again = ["", []]              # the DM being taken: the end of its seal, the same one sealed again


def _sealed_again(body):
    tail, more = _again
    if not more or body[-SEAL_TAIL:] != tail:
        return []
    _again[:] = ["", []]
    to = sealed_to(body)
    return [s for s in more if sealed_to(s) == to]


def split_copy(text):
    """(the line, the sender's sealed copy or None)."""
    line, nl, copy = text.partition("\n")
    copy, _, more = copy.strip().partition("\n")
    copy = copy.strip()
    _again[:] = [line.strip()[-SEAL_TAIL:], [s for s in more.split("\n")[:AGAIN_MAX]
                                             if s.startswith(SEALED_PREFIX) and len(s) <= LORA_SEALED]]
    if nl and copy.startswith(SEALED_PREFIX) and line[:5].lower() == "/msg ":
        return line, copy
    return text, None


def keep_sent(client_id, line, copy, replies):
    """Keeps the copy of a DM that went out (replies: handle_input's). Its
    message id, or None: not sent, or not a sealed copy."""
    user = _users.get(client_id)
    if (user is None or _is_lxmf(client_id) or len(copy) > SEALED_MAX_LEN or sealed_to(copy) is None
            or not replies or not replies[0].startswith(dm_line(user["nick"], ""))):
        return None
    to, _, body = line[5:].lstrip().partition(" ")
    cid = find_client_by_nick(to)
    if cid is not None:
        to = (_users.get(cid) or _reachable.get(cid))["nick"]
    _prune_dms(client_id)
    for m in _dms.get(client_id, ()):
        if m["body"] == copy:
            _last_held[:] = [None, None]
            return m["id"]                   # (posted again: the answer to the first was lost)
    msg = {"id": _next_id[0], "ts": unix_now(), "nick": user["nick"], "body": copy, "kind": "dm",
           "t0": _steady_ms(), "to": to, "s": body.lstrip().startswith(SEALED_PREFIX)}
    if _last_held[0] is not None and _last_held[0] == body.strip():
        msg["w"], msg["wk"] = _last_held[1], _last_held[0][-SEAL_TAIL:]     # (its reader isn't here: waiting)
    elif msg["s"] and _is_lxmf(cid):
        msg["w"], msg["wk"] = "lora", body.strip()[-SEAL_TAIL:]             # (on its way by radio: their app's proof ends it)
    elif cid is not None and is_away(cid):
        msg["w"], msg["wc"] = "away", cid
    _last_held[:] = [None, None]
    _next_id[0] += 1
    box = _dms.setdefault(client_id, [])
    box.append(msg)
    _bound_box(box)
    return msg["id"]


def dms_since(client_id, last_id, read=True):
    """Private messages for this client newer than last_id.

    Also prunes this client's own box on the way -- polling is the one
    thing every connected client does regularly regardless of whether
    anyone is messaging them, so hooking the 72-hour cleanup in here
    too (not just in send_dm) means a recipient who stops receiving new
    DMs still gets their own expired ones cleared out on their next
    poll, rather than that box sitting there until someone happens to
    message them again -- which might be never.
    """
    _prune_dms(client_id)
    if read and client_id in _users:             # (not read by a page nobody's looking at)
        _users[client_id]["read"] = steady.s()
    return [m for m in _dms.get(client_id, []) if m["id"] > last_id]


def reset():
    """Clears everything. Used by tests; also the honest answer to 'how
    do I clear the chat' -- there is no persistence to clear."""
    _rooms.clear()
    _rooms[DEFAULT_ROOM] = []
    _rooms[MESH_ROOM] = []
    IN_CHAIN[0] = False
    _topics.clear()
    _users.clear()
    _past.clear()
    _reachable.clear()
    _same.clear()
    _hidden.clear()
    _prefer.clear()
    del _renames[:]
    _stumps.clear()
    _dms.clear()
    _voice_out.clear()
    _sought.clear()
    _again[:] = ["", []]
    _lora_invited.clear()
    LORA_LOCKED[0] = False
    _next_id[0] = 1
    BOOT[0] = _new_boot()


# ---------------------------------------------------------------------
# Command handling
# ---------------------------------------------------------------------

# ---- The billboard from the chat (and over LoRa) ----
# /board [words]   the newest notices (or those about the words), at most
#                  BOARD_LINES, one per line: "#<id> <title>"
# /board <id>      that notice: "#<id> <title>", then its body
# /post <title> | <body>   a new notice: "✓ #<id>", or why not
# Answered like /rooms: to the sender only, so over LoRa it's an LXMF
# reply -- what FireFly's LoRa Board tab is built on. The id is the
# short one (6 digits of the notice's own id, which /billboard.json has
# whole); the full id works too.
BOARD_LINES = 5
POST_CMD_MAX = 6 + 80 + 3 + 600 + 8     # "/post " + title + " | " + body, and some spaces


# The radio down past its grace time (rrc_mesh.lora_status): someone
# writing to LoRa hears it, once a minute, and their line waits. Set by
# rrc_mesh (rrc doesn't know the radio).
LORA_NOTICE = [None]


def _lora_notice(client_id, kind, target=None):
    f = LORA_NOTICE[0]
    if f is None:
        return []
    try:
        line = f(client_id, kind, target)
    except Exception:
        return []
    return [line] if line else []


def board_id(pid):
    """The short id of a notice, for the chat and LoRa."""
    pid = str(pid or "")
    return pid.split(".", 1)[1][:6] if "." in pid else pid


def _board_find(ref):
    import billboard
    ref = ref.lstrip("#")
    for sig, title, body, ts, pid in billboard._read_entries():
        if pid and billboard._live(ts) and (ref == pid or ref == board_id(pid)):
            return pid, title, body
    return None


def board_command(client_id, cmd, arg, lang):
    import features
    if not features.enabled("billboard") or not frontier.offers(client_id, "billboard"):
        return [i18n.t("board_off", lang)]
    import billboard
    arg = (arg or "").strip()
    if cmd == "board":
        if arg and (arg.lstrip("#").isdigit() or "." in arg) and " " not in arg:
            found = _board_find(arg)
            if found is None:
                return [i18n.t("board_not_found", lang, id=arg.lstrip("#"))]
            pid, title, body = found
            return ["#" + board_id(pid) + " " + title] + ([body] if body else [])
        import librarian
        words = (librarian.parse(arg)[1] or [librarian.fold(arg).strip()]) if arg else None
        posts = [p for p in billboard.search_entries(words, BOARD_LINES * 3) if p.get("id")][:BOARD_LINES]
        if not posts:
            return [i18n.t("board_none_about", lang, words=arg) if arg else i18n.t("board_empty", lang)]
        return ["#" + board_id(p["id"]) + " " + p["title"] for p in posts]
    # /post <title> | <body>
    if not arg:
        return [i18n.t("post_usage", lang)]
    title, _, body = arg.partition("|")
    try:
        import config
        per_min = int(getattr(config, "BILLBOARD_POSTS_PER_MIN", 3))
    except Exception:
        per_min = 3
    if not guard.window("post", client_id, per_min, 60):
        return [tok_rate(i18n.t("post_rate", lang))]
    ok, info = billboard._append_entry(title.strip(), body.strip(), client_id)
    if ok:
        return ["\u2713 #" + board_id(info)]
    return [i18n.t("post_title_required" if info == "title_required" else "post_not_saved", lang)]


def _board_on():
    try:
        import features
        return features.enabled("billboard")
    except Exception:
        return False


def help_lines(lang, mesh=False):
    """The /help listing, in the requesting client's language. Command
    WORDS and their column alignment stay fixed across all languages
    (a consistent vocabulary, same reasoning as barkeep.py's bot
    console) -- only the description after each one is translated, and
    the argument names (<name> is <nom> in French): the column stays
    aligned whatever their length."""
    def a(key):
        return i18n.t("help_arg_" + key, lang)

    def line(cmd, desc):
        return cmd + " " * max(1, 18 - len(cmd)) + i18n.t(desc, lang)
    return [
        line("/nick " + a("name"), "help_nick"),
        line("/join " + a("room"), "help_join"),
        line("/part", "help_part"),
        line("/rooms", "help_rooms"),
        line("/names", "help_names"),
        line("/topic " + a("text"), "help_topic"),
        line("/msg " + a("who") + " " + a("text"), "help_msg"),
        line("/me " + a("action"), "help_me"),
    ] + ([
        line("/board " + a("words"), "help_board"),
        line("/post " + a("title") + " | " + a("text"), "help_post"),
    ] if _board_on() else []) + [
        line("/clear", "help_clear"),
        line("/help", "help_help"),
    ] + plugins.help_lines(lang, mesh) + [
        i18n.t("help_legend", lang),
    ]


try:
    from config import CHAT_EVERY        # seconds per line, once the burst is spent
except ImportError:
    CHAT_EVERY = 2
try:
    from config import CHAT_BURST        # lines at once
except ImportError:
    CHAT_BURST = 3
_SPEAKING_COMMANDS = ("msg", "m", "w", "me", "topic", "nick")


def _speaks(text):
    """True for a line other people will see: a message, or /msg, /me, /topic,
    /nick (said in the room, told to other Stumps: 1.0.0-beta.153)."""
    if not text.startswith("/"):
        return True
    return text[1:].split(" ", 1)[0].lower() in _SPEAKING_COMMANDS


IDENTITY_COMMANDS = ("auth", "whoami", "admin", "invite")


def handle_input(client_id, room, text):
    """
    Processes one line from a client -- either a /command or a message.

    Returns (reply_lines, new_room). reply_lines are shown only to the
    sender (command output, errors); anything everyone should see is
    posted to the room instead. new_room is None unless the room changed.
    """
    lang = i18n.get_lang(client_id)
    user = get_user(client_id)
    if text[:6].lower() == "/post ":
        # A notice: up to the billboard's own lengths (title 80, body 600),
        # its line breaks kept -- more than a chat line.
        text = "".join(ch for ch in text[:POST_CMD_MAX] if ord(ch) >= 32 and ord(ch) != 127 or ch == "\n").strip()
    elif text[:5].lower() == "/msg " and (" " + SEALED_PREFIX) in text[:MSG_HEAD_MAX + len(SEALED_PREFIX)]:
        # A sealed DM (beta.134): longer than a chat line; send_dm holds
        # it to SEALED_MAX_LEN. "/msg <nick> " in front of it.
        text = _clean(text, SEALED_MAX_LEN + MSG_HEAD_MAX)
    else:
        text = _clean(text, MAX_MESSAGE_LEN)
    if not text:
        return [], None
    # Who's asking, for password checks inside commands (guard.py), and
    # a speed limit on lines that reach other people: a few at once, then
    # one every CHAT_EVERY seconds -- on the web and over the mesh alike,
    # where every line costs LoRa airtime. Commands that only answer the
    # sender (/help, /names...) aren't counted.
    guard.caller(client_id)
    if text[:1] == "/":
        import rooms
        if rooms.is_command(text):
            # /create, /setchan, /chanreq: the admin password inside, so
            # before plugins (they never see it), never posted or logged.
            return rooms.command(client_id, text, lang)
        import mods
        if mods.is_command(text):
            # /op /mod /kick /mute /ban /mode...: the admin password may be
            # inside, so the same way: never posted, never seen by plugins.
            return mods.command(client_id, room, text, lang)
    import mods
    no = mods.total_refusal(client_id, lang)
    if no and text.lower().split(" ", 1)[0] not in ("/help", "/?"):
        return ["✗ " + no], DEFAULT_ROOM if room != DEFAULT_ROOM else None
    if frontier.on():
        room = frontier.place(client_id, room)
        no = frontier.line(client_id, room, text, lang)
        if no is not None:
            return no, None
    if _speaks(text) and not guard.allow("chat", client_id, CHAT_EVERY, CHAT_BURST):
        # Said in the log, so a "too fast" nobody expected can be traced
        # (who, which line).
        print("[rrc] too fast: %s %r" % (str(client_id)[:12], text[:40]))
        return [tok_rate(i18n.t("chat_rate", lang))], None

    # Plugins (plugins.py): gates and /commands see the line before rrc
    # does; on_result hooks see what came of it.
    nick = user["nick"]
    handled = plugins.before(client_id, room, nick, text, lang)
    if handled is not None:
        kind, result = handled
        if kind == "gate":
            return result
    else:
        result = _handle_core(client_id, room, text, user, lang)
    return plugins.finish(client_id, room, nick, text, lang, result)


def _handle_core(client_id, room, text, user, lang):
    if not text.startswith("/"):
        if not room_allows(client_id, room):
            # In #lora-mesh from before the LoRa went (or a client that
            # didn't ask): not posted.
            return [lora_refusal(lang)], None
        import mods
        no = mods.write_refusal(client_id, room, lang)
        if no:
            return ["✗ " + no], None       # banned, muted or kicked (mods.py)
        touch_user(client_id, room=room)
        posted = post(room, user["nick"], text)
        if posted is None:
            return [i18n.t("room_gone", lang)], None
        # Posted: now !triggers and plugin listeners.
        return (plugins.after(client_id, room, user["nick"], text, lang)
                + (_lora_notice(client_id, "room") if room == MESH_ROOM else [])), None

    parts = text[1:].split(" ", 1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "help":
        if arg.lower().lstrip("/") in ("mods", "mod", "op", "ops"):
            import mods
            return [i18n.t("mod_usage_" + c, lang) for c in mods.COMMANDS], None
        return help_lines(lang), None

    if cmd == "nick":
        new = clean_nick(arg)
        if not new:
            return [i18n.t("nick_usage", lang)], None
        if new.lower() == user["nick"].lower() and new == user["nick"]:
            return [i18n.t("nick_already", lang)], None
        if str(client_id).startswith("p:") and new.lower() != client_id[2:]:
            # Logged into a registered profile: its nick is the profile's.
            return [i18n.t("nick_profile", lang, nick=user["nick"])], None
        said = []
        if nick_taken(new, client_id):
            # Taken: theirs with a tag (always the same one for them).
            want = new
            new = free_nick(new, client_id)
            if new.lower() == user["nick"].lower():
                return [i18n.t("nick_already", lang)], None
            said = [i18n.t("nick_tagged", lang, nick=want, tagged=new)]
        old = user["nick"]
        touch_user(client_id, nick=new, room=room)
        if client_id not in _hidden:          # (an app's greeting isn't news)
            system(room, ev_rename(old, new))
            note_rename(old, new)
            if REMOTE_RENAME[0] is not None:
                REMOTE_RENAME[0](old, new)
        lx = lxmf_of(client_id)
        if lx:
            # Its LoRa side too, now (not at the mesh loop's next turn).
            try:
                import rrc_mesh
                rrc_mesh._one_name(lx, client_id)
            except Exception:
                pass
        return said, None

    if cmd in ("join", "j"):
        if not arg:
            return [i18n.t("join_usage", lang)], None
        target, err = create_room(arg)
        if err:
            return [err], None
        if target == room:
            return [tok_already(target, i18n.t("join_already", lang, room=target))], None
        import mods
        no = mods.join_refusal(client_id, target, lang)
        if no:
            return ["✗ " + no], None
        if not room_allows(client_id, target):
            return [lora_refusal(lang)], None
        system(room, ev_leave(user["nick"]))
        touch_user(client_id, room=target)
        system(target, ev_join(user["nick"]))
        return [], target

    if cmd == "part":
        if room == DEFAULT_ROOM:
            return [tok_already(DEFAULT_ROOM, i18n.t("part_in_main", lang))], None
        system(room, ev_leave(user["nick"]))
        touch_user(client_id, room=DEFAULT_ROOM)
        system(DEFAULT_ROOM, ev_join(user["nick"]))
        return [], DEFAULT_ROOM

    if cmd in ("board", "post"):
        return board_command(client_id, cmd, arg, lang), None

    if cmd == "rooms":
        import rooms
        def where(r):
            if r == MESH_ROOM:
                return "  [LoRa]" if LORA_LOCKED[0] and not no_lora() else ""
            sc = rooms.scope(r) if r not in (DEFAULT_ROOM, CHAIN_ROOM) else "local"
            return {"wifi": "  [Wi-Fi]", "lora": "  [LoRa ⚠]"}.get(sc, "")
        return [rooms_line(r, len(names_in_room(r)), topic(r, lang)) + where(r) for r in room_names(client_id)], None

    if cmd == "lora":
        # /lora, /lora invite <nick>, /lora uninvite <nick>: who may use the
        # radio's room from the web. Only the computer's owner decides.
        sub, _, who = arg.partition(" ")
        if not LORA_LOCKED[0]:
            return [i18n.t("lora_room_open", lang)], None
        if sub not in ("invite", "uninvite") or not who.strip():
            names = sorted(u["nick"] for c, u in _users.items() if c in _lora_invited)
            return [i18n.t("lora_room_status", lang, names=", ".join(names) or "-")], None
        if not is_local(client_id):
            return [i18n.t("lora_room_owner_only", lang)], None
        target = find_client_by_nick(who.strip())
        if target is None:
            return [no_such(who.strip())], None
        if sub == "invite":
            _lora_invited.add(target)
        else:
            _lora_invited.discard(target)
            u = _users.get(target)
            if u and u.get("room") == MESH_ROOM:
                system(MESH_ROOM, ev_leave(u["nick"]))
                touch_user(target, room=DEFAULT_ROOM)
        return [i18n.t("lora_room_" + sub + "d", lang, nick=who.strip())], None

    if cmd == "names":
        return [names_line(room, names_marked(room))], None

    if cmd == "topic":
        if not arg:
            t = topic(room, lang) or i18n.t("topic_none", lang)
            return [i18n.t("topic_show", lang, room=room, topic=t)], None
        import mods
        no = mods.write_refusal(client_id, room, lang) or mods.topic_refusal(client_id, room, lang)
        if no:
            return ["✗ " + no], None
        set_topic(room, arg)
        system(room, ev_topic(room, topic(room)))
        return [], None

    if cmd in ("msg", "m", "w"):
        # /msg <nick> <text>
        bits = arg.split(" ", 1)
        if len(bits) < 2 or not bits[1].strip():
            return [i18n.t("msg_usage", lang)], None
        target, body = bits[0], bits[1].strip()
        if target.lower() == user["nick"].lower():
            return [i18n.t("msg_self", lang)], None
        touch_user(client_id, room=room)
        if body.startswith(SEALED_PREFIX):
            # A sealed DM goes to whoever holds the key it was sealed to,
            # whatever name they have now; nobody here: it waits (beta.135).
            addr = sealed_to(body)
            if addr is None:
                return [i18n.t("e2e_bad_seal", lang)], None
            cid = holder_of(addr)
            if cid is not None:
                if _is_lxmf(cid) and len(body) > LORA_SEALED:
                    return [i18n.t("e2e_too_long_lora", lang, n=LORA_TEXT)], None
                ok, info = send_dm(user["nick"], nick_of(cid), body, cid=cid)
                return [dm_line(user["nick"], body)] + (_lora_notice(client_id, "dm", info) if _is_lxmf(cid) else []), None
            elif "@" in target:
                # Someone on another Stump (1.0.0-beta.147): there as it is,
                # sealed; that Stump gives it to whoever holds the key.
                if not str(find_client_by_nick(target) or "").startswith("@"):
                    return [no_such(target)], None
            else:
                where = hold_sealed(user["nick"], addr, body)
                return [dm_line(user["nick"], body), i18n.t("e2e_held_" + where, lang, nick=target)], None
        ok, info = send_dm(user["nick"], target, body)
        if not ok:
            # info is a plain reason string send_dm assembles itself,
            # not a code -- matched EXACTLY against the two strings
            # that function can actually produce (checked directly
            # against its source), not a fragile prefix guess. If
            # send_dm's wording ever changes, this stops matching and
            # falls back to the raw English reason rather than either
            # crashing or mistranslating -- a safe degraded state, not
            # a silent wrong one, but worth knowing about if send_dm's
            # messages are ever edited without updating this.
            if info == "nothing to send":
                return [i18n.t("msg_nothing_to_send", lang)], None
            if info.startswith("no one here called"):
                if _bot_answers(user, target, lang):
                    return [dm_line(user["nick"], body)], None
                return [no_such(target)], None
            return [info], None
        # Confirmed to the sender only. Nothing is posted to the room --
        # that is the whole point, and it also keeps private traffic off
        # the radio, since rrc_mesh forwards room messages but not these.
        return [dm_line(user["nick"], body)] + _lora_notice(client_id, "dm", target), None

    if cmd == "me":
        if not arg:
            return [i18n.t("me_usage", lang)], None
        import mods
        no = mods.write_refusal(client_id, room, lang)
        if no:
            return ["✗ " + no], None
        touch_user(client_id, room=room)
        post(room, user["nick"], arg, kind="action")
        return [], None

    if cmd == "clear":
        return ["__CLEAR__"], None

    if cmd in IDENTITY_COMMANDS:
        # stumpid's, and it isn't running: said so, not "unknown command"
        # (a client takes that as "this Stump has no /auth"), 1.0.0-beta.73.
        why = plugins.why_not("stumpid")
        if why:
            return ["✗ " + i18n.t("identity_unavailable", lang, why=why)], None

    return [tok_unknown(cmd, i18n.t("unknown_command", lang, cmd=cmd))], None
