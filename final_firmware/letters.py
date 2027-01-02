"""Sealed DMs to and from the apps on LoRa (1.0.0-beta.156, E5).

A sealed DM is an LXMF message in its propagated form: the reader's address,
then the sealed source, signature and text. What follows the address is
byte for byte what Reticulum carries in one packet to that address. So:

- out: a DM a browser sealed for someone on LoRa leaves as that packet. The
  app gets an ordinary LXMF message from the writer's own address; this
  Stump never opens it. The app's proof says it arrived.
- in: a person in a browser has an LXMF address too (their key's). Their
  browser signs an announce for it; this Stump gives it to an app they write
  with, takes the packets for that address, and hands them over sealed. The
  browser signs the proof once it has opened one, so the app says
  "delivered" when it was, and not before.

Nothing here is announced to everyone: an address is told to the app that
needs it, once (INTRO_S), or to whoever asks for a path to it.
"""
import rrc
import steady
import guard
from urns import const
from urns.packet import Packet
from urns.transport import Transport

ADDR = 16
MAX_DATA = const.ENCRYPTED_MDU + 1 + 32 + 16 + 32   # sealed bytes one packet holds
MIN_DATA = 32 + 16 + 16 + 32
MAX_TEXT = const.ENCRYPTED_MDU - ADDR - 64 - 16     # UTF-8 bytes of text in it (the page cuts there)
MAX_APP_DATA = 100               # (a name, and the announce's stamp)
MAX_ADDRS = 48                   # browser people whose address is held
MAX_OUT = 160                    # DMs on their way to LoRa (a voice note is several)
PACE_S = 6                       # a voice note: the next piece on the last one's proof, or after this
MAX_PROOFS = 64                  # packets whose proof a browser may still sign
PROOF_S = 120                    # ... for this long
INTRO_S = 6 * 3600               # an app is told an address again after this
INTRO_GAP_S = 1.5                # the announce first, then the message
FAR_GAP_S = 4                    # ... to an app on another Stump's radio
ROOM_S = 2                       # an app's receipt: nothing more is sent before it, or this long
FAR = [None]                     # rrc_mesh: asks that Stump to tell its app, at once
ASK_S = 12                       # the writer's address asked of their Stump: waited for
RETRY_S = (40, 80, 160)          # no proof: the same packet again
MAX_ALT = 24                     # DMs on their way with the same one sealed again (~2 KB each)
ASK_WAY_S = 30                   # no proof: the way is asked for again, at most this often
MAX_TRIES = 10                   # ... in all, over 72 h (each time the app is heard again)

_addrs = {}                      # address (bytes) -> Held
_told = {}                       # (address, app) -> [when, the announce told]
_way = {}                        # app (hex) -> when the way to it was last asked for
_proofs = {}                     # packet hash hex -> (interface, address, when)
_out = []                        # {"to", "from", "body", "t0", "tries", "next", "asked", "g"}
NEXT = [False, None]             # a note's next piece may go: [now, rrc_mesh's wake-up]
_busy = {}                       # app -> [the piece of a note just sent, when]


class _Raw:
    """A packet's destination, for bytes already sealed (or signed)."""
    type = const.DEST_SINGLE

    def __init__(self, h, identity=None):
        self.hash = h
        self.identity = identity

    def encrypt(self, data):
        return data


def has_ratchet(ann):
    """The page's announce repeats its own key as the ratchet (web/e2e.js,
    1.0.0-beta.159); one from a page opened before has none."""
    return ann[84:116] == ann[:32]


class Held:
    """The address of someone in a browser. The key is theirs: this Stump
    passes on what comes for it, and can't open or answer it."""
    type = const.DEST_SINGLE

    def __init__(self, h):
        self.hash = h
        self.ann = b""
        self.at = 0

    def announce(self, on=None, path_response=False):
        Packet(_Raw(self.hash), self.ann, const.PKT_ANNOUNCE,
               context=const.CTX_PATH_RESPONSE if path_response else const.CTX_NONE,
               context_flag=const.FLAG_SET if has_ratchet(self.ann) else const.FLAG_UNSET, attached_interface=on, create_receipt=False).send()

    def elsewhere(self, packet, emitted):
        """This key announces itself from somewhere else, later: an app holds
        the same identity, and its messages go there now."""
        return bytes(packet.data) != self.ann and emitted > int.from_bytes(self.ann[79:84], "big")

    def receive(self, packet):
        if packet.packet_type != const.PKT_DATA or packet.context != const.CTX_NONE:
            return                      # (a link can't be opened here: only the browser has the key)
        if not MIN_DATA <= len(packet.data) <= MAX_DATA:
            return
        addr = self.hash.hex()
        if not guard.allow("letter", addr, every=1, burst=20):
            return
        ph = packet.packet_hash.hex()
        now = steady.s()
        for k in [k for k, p in _proofs.items() if now - p[2] > PROOF_S]:
            _proofs.pop(k)
        while len(_proofs) >= MAX_PROOFS:
            _proofs.pop(min(_proofs, key=lambda k: _proofs[k][2]))
        _proofs[ph] = (packet.receiving_interface, addr, now)
        body = rrc.SEALED_PREFIX + rrc._b64(data=self.hash + bytes(packet.data))
        cid = rrc.holder_of(addr)
        if cid is not None:
            rrc.send_dm("", None, body, cid=cid)
        else:
            rrc.hold_sealed("", addr, body)


def give(cid, ann_hex):
    """The announce a browser signed for its own address, kept. Only for the
    key it has proven here (rrc.prove_key). False if it isn't one."""
    u = rrc._users.get(cid)
    if not u or not u.get("pub") or not rrc._is_browser(cid):
        return False
    try:
        ann = bytes.fromhex(ann_hex)
    except (ValueError, TypeError):
        return False
    addr = bytes.fromhex(u["addr"])
    if not 148 <= len(ann) - (32 if has_ratchet(ann) else 0) <= 148 + MAX_APP_DATA or ann[:64].hex() != u["pub"] or ann[64:74] != rrc._LXMF_NAME:
        return False
    h = _addrs.get(addr)
    if h is None:
        while len(_addrs) >= MAX_ADDRS:
            _addrs.pop(min(_addrs, key=lambda k: _addrs[k].at))
        h = _addrs[addr] = Held(addr)
    h.ann, h.at = ann, steady.s()
    return True


def prove(cid, ph, sig_hex):
    """The proof of a message a browser opened, on its way to the app that
    sent it. The browser signs the packet's hash, worked out by itself."""
    p = _proofs.get(str(ph).lower())
    u = rrc._users.get(cid)
    if p is None or not u or u.get("addr") != p[1]:
        return False
    try:
        sig = bytes.fromhex(sig_hex)
    except (ValueError, TypeError):
        return False
    if len(sig) != 64:
        return False
    _proofs.pop(str(ph).lower())
    Packet(_Raw(bytes.fromhex(ph)[:ADDR]), sig, const.PKT_PROOF, attached_interface=p[0],
           create_receipt=False).send()
    return True


def _road(to):
    """The interface the way to `to` goes by, or None: all of them."""
    e = Transport.path_table.get(to)
    return e[const.IDX_PT_RECV_IF] if e is not None else None


def introduce(addr_hex, to_hex):
    """Tells an app the address (and so the key) of someone here, if it
    hasn't been told lately. True if it was just told."""
    addr, to = bytes.fromhex(addr_hex), bytes.fromhex(to_hex)
    now = steady.s()
    h = _addrs.get(addr)
    raw = h.ann if h is not None else None
    e = None
    if h is None:
        # Someone on another Stump: their announce as it came from there.
        e = Transport.path_table.get(addr)
        raw = Transport.get_cached(e[const.IDX_PT_ANNOUNCE]) if e is not None else None
    if raw is None:
        return False
    was = _told.get((addr, to))
    if was is not None and was[1] == raw and now - was[0] < INTRO_S:
        return False
    while len(_told) >= 4 * MAX_ADDRS:
        _told.pop(min(_told, key=lambda k: _told[k][0]))
    _told[(addr, to)] = [now, raw]
    if h is not None:
        h.announce(on=_road(to))
        w = Transport.path_table.get(to)
        if w is not None and w[const.IDX_PT_HOPS] > 1 and FAR[0] is not None:
            # On another Stump's radio. That one would pass the announce on
            # after a pause, and within the 2 % cap: the message came first,
            # from someone the app couldn't check.
            FAR[0](w[const.IDX_PT_NEXT_HOP], addr_hex, to_hex)
    else:
        Transport._enqueue_path_response(addr, raw, e, _road(to))
        Transport._service_announce_table()
    return True


def queue(to_hex, m, group=None):
    """A sealed DM from someone's box (rrc._dms), for a person on LoRa.
    group: the voice note it's a piece of (rrc.put_pieces)."""
    while len(_out) >= MAX_OUT:
        _out.pop(0)
    _out.append({"alt": m.pop("alt", None) or [], "sent": 0, "to": to_hex, "from": m["nick"], "body": m["body"], "t0": m["t0"], "tries": 0, "next": 0, "last": 0, "asked": 0,
                 "g": group})
    for x in [x for x in _out if x["alt"]][:-MAX_ALT]:
        x["alt"] = []


# A radio is deaf while it talks. What followed at once (the rest of an
# answer, a DM, its writer's announce) left while the app sent its receipt:
# both were lost, and the DM went again 40 s later (measured during a /sync,
# 1.0.0-beta.168: 45 packets lost in 50 syncs, then 10).
_room = {}                       # app (hex) -> when it was sent something it has still to receipt


def sent_to(h):
    while len(_room) >= MAX_ADDRS:
        _room.pop(next(iter(_room)))
    _room[h] = steady.ms()


def receipt_from(h):
    _room.pop(h, None)


async def room(h):
    """Waits until the app has said it got the last one: ROOM_S at most."""
    import uasyncio as asyncio
    while h in _room and steady.ms() - _room[h] < ROOM_S * 1000:
        await asyncio.sleep(0.05)
    _room.pop(h, None)


# In the order they were written (1.0.0-beta.169; Rodrigo, 31 Dec: the second
# message came minutes before the first). Each one had its own clock: one lost
# on the air waited 40 s, 80 s, 160 s, while the next went by.
# - A new one: the oldest still without a receipt goes again just before it.
# - The app is heard (a receipt for anything, its announce): what's still
#   without one goes again now. The way is open.
HEARD_AGAIN_S = 10               # ... the same one after this, then twice as long each time


def _late(x, s):
    """Sent, no receipt, and not on its way this very moment."""
    return x["g"] is None and x["sent"] and steady.ms() - x["last"] > (s * 1000 << min(x["sent"] - 1, 8))


def _way_is_open(h, s):
    late = [x for x in _out if x["to"] == h and _late(x, s)]
    for x in late:
        x["next"] = steady.s()
        x["tries"] = min(x["tries"], MAX_TRIES - 1)      # (none given up for being tried now)
    if late:
        NEXT[0] = True
        if NEXT[1] is not None:
            NEXT[1]()


def heard(h):
    """An app was heard again: what it never proved goes to it once more."""
    _way_is_open(h, HEARD_AGAIN_S)
    now = steady.s()
    for x in _out:
        if x["to"] == h and x["tries"] > len(RETRY_S) and x["next"] is None and (x["g"] is not None or not x["sent"]):
            x["next"] = now


# ── Who's writing, said inside the message (1.0.0-beta.164; Rodrigo, 29
# Dec: claude/design-frontier.md) ──
# Someone's address says nothing of the Stump they're at: a FireFly showed
# their first DM among its other contacts, until it had asked. The page now
# puts "alice, at this Stump" in the sealed message, signed here: its reader
# alone sees it, and it can't come late or get lost apart. Not in their
# announce, which everyone in range hears: a Stump never says who's in it.
# Signed for that one app, so it's no use to anyone else.
AT_S = 24 * 3600
_at = {}                         # (their address, the app's) -> [name, signature, when a DM with it arrived]


def at_stamp(cid, k):
    """For the page of `cid`, about to write to `k` (rrc.key_of): {"name",
    "stump", "sig"} to put in its message, or None: not a FireFly on LoRa, or
    it has been told."""
    u, me = rrc._users.get(cid), rrc.NODE_IDENTITY[0]
    if (me is None or not u or not u.get("addr") or k.get("via") != "lora" or not rrc._is_browser(cid)
            or not rrc.is_app(k["addr"])):
        return None
    key = (u["addr"], k["addr"])
    a = _at.get(key)
    if a is None or a[0] != u["nick"]:
        if not guard.allow("atsig", cid, every=2, burst=10):      # (a signature each)
            return None
        while len(_at) >= 2 * MAX_ADDRS:
            _at.pop(next(iter(_at)))
        a = _at[key] = [u["nick"], me.sign(("stump-at:%s:%s:%s" % (key + (u["nick"],))).encode()).hex(), None]
    if a[2] is not None and steady.s() - a[2] < AT_S:
        return None
    return {"name": a[0], "stump": rrc._lxmf_address(me.get_public_key()).hex(), "sig": a[1]}


def _arrived(x):
    receipt_from(x["to"])
    if x in _out and x["g"] is None:
        a = _at.get((_writer(x), x["to"]))
        if a is not None and a[2] is None and a[0] == x["from"]:
            a[2] = steady.s()
    if x in _out:
        _out.remove(x)
        if _busy.get(x["to"], (None,))[0] is x:
            _busy.pop(x["to"])
        if x["g"] is None:
            rrc._was_delivered(x["body"])
        elif not [y for y in _out if y["g"] == x["g"]]:
            rrc._was_delivered(x["g"])           # (the note, once all its pieces are)
        else:
            NEXT[0] = True                       # (at once: the bridge's pass is every 5 s)
            if NEXT[1] is not None:
                NEXT[1]()
        if x["g"] is None:
            _way_is_open(x["to"], ROOM_S + 1)


def _writer(x):
    """The address of who wrote it, by the name here; None: not known (yet)."""
    k = rrc.key_of(nick=x["from"]) if not rrc.is_far(x["from"]) else rrc.remote_key(x["from"])[0]
    return k["addr"] if k else None


def _ready(x, now):
    """Whether the app can check who wrote it: told their address, or never
    going to be (it then shows the message as from someone it can't check)."""
    a = _writer(x)
    if a is not None:
        ab = bytes.fromhex(a)
        if ab in _addrs or Transport.path_table.get(ab) is not None:
            return introduce(a, x["to"])
    if rrc.is_far(x["from"]) and (x["asked"] == 0 or now - x["asked"] < ASK_S):
        if x["asked"] == 0:
            x["asked"] = now or 1
        if a is not None:
            Transport.request_path(bytes.fromhex(a))
        return None
    return False


async def run():
    """Sends what's due (from rrc_mesh.poll_loop)."""
    import uasyncio as asyncio
    from urns.identity import Identity
    now = steady.s()
    NEXT[0] = False
    for x in [x for x in _out if not x["sent"] and x["g"] is None and x["next"] is not None and x["next"] <= now]:
        first = next((y for y in _out if y["to"] == x["to"] and y["g"] is None), x)
        if first is not x and _late(first, ROOM_S + 1) and (first["next"] is None or first["next"] > now):
            first["next"] = now
            first["tries"] = min(first["tries"], MAX_TRIES - 1)
    for x in list(_out):
        if x not in _out or x["next"] is None or x["next"] > now:
            continue
        if x["g"] is not None and x["to"] in _busy:
            # One piece on the air at a time: the radio has one channel, for
            # the app's proof too, and for everyone else.
            if steady.s() - _busy[x["to"]][1] < PACE_S:
                continue
            _busy.pop(x["to"])
        if rrc._age_s(x["t0"]) > rrc.DM_TTL_SECONDS or x["tries"] >= MAX_TRIES:
            _out.remove(x)
            continue
        to = bytes.fromhex(x["to"])
        ident = Identity.recall(to)
        n = x["tries"]
        if ident is None or not Transport.has_path(to):
            # Asked for a few times, then it waits for the app to be heard:
            # each question is airtime.
            Transport.request_path(to)
            x["tries"], x["next"] = n + 1, now + RETRY_S[n] if n < len(RETRY_S) else None
            continue
        if x["sent"] and now - _way.get(x["to"], now - ASK_WAY_S) >= ASK_WAY_S:
            # Sent, and no proof: a Stump on the way that restarted has
            # forgotten the way, and nobody says so (1.0.0-beta.162).
            for k in [k for k, t in _way.items() if now - t >= ASK_WAY_S]:
                _way.pop(k)
            _way[x["to"]] = now
            Transport.request_path(to)
        await room(x["to"])
        if x not in _out:
            continue                     # (that receipt was for this one)
        told = _ready(x, now)
        if told is None:
            continue                     # their Stump was asked for the writer's address: next pass
        if told:
            w = Transport.path_table.get(to)
            await asyncio.sleep(FAR_GAP_S if w is not None and w[const.IDX_PT_HOPS] > 1 else INTRO_GAP_S)
        # Never the packet that already left, while there's another: a Stump
        # that passed it on, or the app that took it, drops it unread.
        all_ = [x["body"]] + x["alt"]
        data = rrc._b64(text=all_[x["sent"] % len(all_)][len(rrc.SEALED_PREFIX):])[ADDR:]
        if len(data) > MAX_DATA:
            print("[letters] a sealed DM for %s doesn't fit one packet: dropped" % x["to"][:8])
            _out.remove(x)
            continue
        p = Packet(_Raw(to, ident), data)
        p.send()
        if x["g"] is not None:
            _busy[x["to"]] = [x, steady.s()]
        if p.receipt is not None:
            sent_to(x["to"])
            p.receipt.set_timeout(PROOF_S)
            p.receipt.set_delivery_callback(lambda r, x=x: _arrived(x))
        x["tries"] = n + 1
        x["sent"] += 1
        x["last"] = steady.ms()
        x["next"] = now + RETRY_S[n] if n < len(RETRY_S) else None      # (None: when it's heard again)
        await asyncio.sleep(0.03)


Transport.held_destinations = _addrs
