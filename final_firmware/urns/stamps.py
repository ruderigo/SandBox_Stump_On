# Stamps (1.0.0-beta.92): the proof of work Reticulum 1.6 puts on what
# uses the network -- announces, path requests and link requests. The
# Stump makes all three, always, and in one of two ways reads other
# nodes':
#
#   hybrid (the default)  makes them; takes traffic with or without.
#                         Reticulum 1.6.1's own default.
#   closed                makes them; refuses an announce or a path
#                         request without one. What Reticulum 1.6.2 does.
#                         And since 1.0.0-beta.94 (the gate): a message
#                         or a #lora-mesh broadcast whose sender isn't
#                         known from a stamped announce. Since
#                         1.0.0-beta.98 no stamp is asked of links: a
#                         caller that says who it is must be known from a
#                         stamped announce (Link._admit), as a sender is.
#
# config.STAMPS ("hybrid" / "closed"): /admin -> Stump settings.
#
# A stamp is worth a VALUE; a node asks a COST. Both are numbers with a
# fraction (15.8, 23.5): held here as 1/256ths (FP), as Reticulum does,
# because a board's floats are too short. One more is twice the work.
#
#   announce      14 bytes after the app data; SHA-256(destination hash +
#                 public key + name hash + stamp). Made once per
#                 destination and kept (urns/dstamp.py).
#   path request  14 bytes after the request; SHA-256(destination hash +
#                 tag + stamp). Made for every request, here.
#   link request  no bytes: the link's own X25519 public key is the
#                 stamp; SHA-256(destination hash + the link's signing
#                 key + that public key). Made for every link to a
#                 destination that announces a cost, here. A Stump's own
#                 destinations announce none (1.0.0-beta.98).
#
# A stamp passes when that SHA-256, read as a number, is at most
# target(cost).

import os
import time

STAMP_LEN = 14
EXT_MARKER = 0xC1
EXT_RELAYED = 0xFF       # flags of a path request passed on for a node that doesn't stamp

DEST_COST_FP = 6016      # 23.5: what a closed node asks of an announce
PR_COST_FP = 4045        # 15.8: of a path request; also what ours are made to
LR_COST_FP = 3200        # 12.5: of a link request, unless the destination says otherwise
LXMF_LINK_COST_FP = 832  # 3.25: what LXMF asks of links to a mailbox or a propagation node
COST_CAP_FP = 100 * 256
LINK_COST_CAP_FP = 40 * 256

CLOSED = [False]
stats = {"pr_made": 0, "pr_tries": 0, "pr_ms": 0, "pr_dropped": 0, "lr_made": 0, "lr_tries": 0, "lr_missed": 0,
         "refused_announces": 0, "refused_prs": 0, "refused_lrs": 0, "refused_msgs": 0, "refused_lbs": 0,
         "closed_links": 0, "refused_calls": 0}

_tab = [None]


def set_mode(mode):
    """hybrid or closed. Going closed takes back what hybrid let in
    (1.0.0-beta.95): a change of the Stump's security leaves no rights
    behind -- every open link that wouldn't pass the gate now is closed."""
    was = CLOSED[0]
    CLOSED[0] = (mode == "closed")
    if CLOSED[0] and not was:
        close_unstamped_links()


def call_ok(dest_hash):
    """Closed, this Stump calls (opens a link to) only a node known from a
    stamped announce: one remembered from while it was hybrid isn't."""
    if not CLOSED[0]:
        return True
    from .identity import Identity
    if Identity.stamped(dest_hash):
        return True
    refuse("call", dest_hash)
    return False


def close_unstamped_links():
    """Every link that wouldn't pass the gate now, closed: one whose caller
    said who it is and isn't known from a stamped announce (Link.admitted,
    1.0.0-beta.98; one that never said who it is would be taken now too, so
    it stays), and one this Stump opened to a node not known from a stamped
    announce. The other side is told (a link close). -> how many."""
    try:
        from .transport import Transport
        from .identity import Identity
        from . import const
    except Exception:
        return 0
    n = 0
    for l in list(Transport.active_links) + list(Transport.pending_links):
        try:
            if getattr(l, "status", 2) == 2:
                continue
            d = getattr(l, "destination", None)
            who = d.hash if d is not None else None
            if hasattr(l, "validate_proof"):            # one this Stump opened
                if who is not None and Identity.stamped(who):
                    continue
                l.teardown()                             # sends the link close when it was up
                iface = None
            else:
                if getattr(l, "remote_identity", None) is None or getattr(l, "admitted", False):
                    continue
                iface = getattr(l, "attached_interface", None)
                if l.status == 1:
                    try:
                        l.send(l.link_id, const.CTX_LINKCLOSE)
                    except Exception:
                        pass
                l.teardown()
            refuse("link closed", who, iface)
            n += 1
        except Exception:
            pass
    return n


def mode():
    return "closed" if CLOSED[0] else "hybrid"


# ── The gate's refusals (1.0.0-beta.94) ───────────────────────────────
# Closed, every way in asks the same: LoRa, the chain, the apps' door,
# AutoInterface, TCP. (The chain secret is checked on hellos only; after
# that a packet is taken by its sender's address, which anyone on the
# Wi-Fi can copy: so the chain is a door like the others.) What's refused
# never reaches anything inside -- rrc, the packs, the BarKeep bot -- and
# the last few are kept for /admin: what, from or to whom, by which way.
REFUSED_KEEP = 12
_STAT = {"announce": "refused_announces", "path": "refused_prs", "link": "refused_lrs",
         "link closed": "closed_links", "call": "refused_calls",
         "message": "refused_msgs", "broadcast": "refused_lbs"}
_refused = []            # [when, what, who (16 bytes or None), way in]


def refuse(what, who=None, iface=None):
    """Counts a refusal and keeps it for /admin. `what`: announce, path,
    link, message or broadcast; `who`: the destination it was from (or,
    for a link, to); `iface`: the interface it came in on."""
    k = _STAT.get(what)
    if k:
        stats[k] += 1
    name = getattr(iface, "name", None) if iface is not None else None
    _refused.append([time.time(), what, bytes(who) if who else None, name])
    if len(_refused) > REFUSED_KEEP:
        _refused.pop(0)


def refusals():
    """[{"what", "who" (hex or None), "way", "age_s"}], newest first."""
    now = time.time()
    return [{"what": r[1], "who": r[2].hex() if r[2] else None, "way": r[3], "age_s": max(0, int(now - r[0]))}
            for r in reversed(_refused)]


def _ms():
    try:
        return time.ticks_ms()
    except AttributeError:
        return int(time.time() * 1000)


def _since(t0):
    try:
        return time.ticks_diff(time.ticks_ms(), t0)
    except AttributeError:
        return int(time.time() * 1000) - t0


def _sha256(data):
    try:
        import uhashlib as hl
    except ImportError:
        import hashlib as hl
    return hl.sha256(data).digest()


def fp_bytes(fp):
    return bytes(((fp >> 8) & 0xFF, fp & 0xFF))


def fp_from_bytes(b):
    return (b[0] << 8) | b[1]


def fp_str(fp):
    """12.5, 3.25, 25: for people."""
    whole, frac = fp >> 8, fp & 0xFF
    if not frac:
        return str(whole)
    s = str((frac * 100 + 128) // 256)
    return str(whole) + "." + ("0" + s if len(s) < 2 else s).rstrip("0")


def target(fp):
    """The largest SHA-256 (as a number) a stamp of this cost may have."""
    if _tab[0] is None:
        from .stamptab import TAB
        _tab[0] = TAB
    fp = max(0, min(fp, COST_CAP_FP))
    i, f = divmod(256 * 256 - fp, 256)
    return (int.from_bytes(_tab[0][f * 5:f * 5 + 5], "big") << i) >> 33


def target_bytes(fp):
    t = target(fp)
    if t >> 256:
        return b"\xff" * 32
    return t.to_bytes(32, "big")


def ok(material, stamp, fp):
    """This stamp (or key) is worth at least this cost for this material."""
    return _sha256(material + stamp) <= target_bytes(fp)


# ── Path requests ─────────────────────────────────────────────────────

PR_QUEUE_MAX = 8
_pr_jobs = []            # [material, callback, tries, started ms, prefix, counter, target bytes]


def pr_material(dest_hash, tag):
    return dest_hash + tag


def pr_ext(stamp):
    return bytes((EXT_MARKER, 0x00)) + stamp


def pr_ext_relayed():
    return bytes((EXT_MARKER, EXT_RELAYED)) + bytes(STAMP_LEN)


def pr_ok(dest_hash, tag, ext):
    """A path request's extension carries a stamp worth the cost."""
    return (ext is not None and len(ext) == 2 + STAMP_LEN and ext[0] == EXT_MARKER
            and ok(pr_material(dest_hash, tag), ext[2:], PR_COST_FP))


def pr_pending():
    return len(_pr_jobs)


def pr_want(material, callback):
    """A stamp for this path request, when it's made: callback(stamp).
    False when too many wait already (the request isn't sent)."""
    if len(_pr_jobs) >= PR_QUEUE_MAX:
        stats["pr_dropped"] += 1
        return False
    _pr_jobs.append([material, callback, 0, _ms(), os.urandom(8), 0, target_bytes(PR_COST_FP)])
    return True


def pr_step(budget_ms=40):
    """Works on the first waiting path request for about budget_ms."""
    if not _pr_jobs:
        return False
    job = _pr_jobs[0]
    try:
        import uhashlib as hl
    except ImportError:
        import hashlib as hl
    head = job[0] + job[4]
    tb = job[6]
    n = job[5]
    t0 = _ms()
    sha = hl.sha256
    while True:
        tail = n.to_bytes(6, "big")
        n += 1
        if sha(head + tail).digest() <= tb:
            _pr_jobs.pop(0)
            stats["pr_made"] += 1
            stats["pr_tries"] += n
            stats["pr_ms"] += _since(job[3])
            try:
                job[1](job[4] + tail)
            except Exception as e:
                print("[stamps] path request not sent:", e)
            return True
        if n & 127 == 0 and _since(t0) >= budget_ms:
            job[5] = n
            return False


async def pr_loop(budget_ms=40, pause_ms=5):
    """The path-request stamp maker: slices of work while one waits."""
    try:
        import uasyncio as asyncio
    except ImportError:
        import asyncio
    while True:
        if not _pr_jobs:
            await asyncio.sleep(0.1)
            continue
        pr_step(budget_ms)
        try:
            await asyncio.sleep_ms(pause_ms)
        except AttributeError:
            await asyncio.sleep(pause_ms / 1000)


# ── Link requests ─────────────────────────────────────────────────────

def lr_material(dest_hash, sig_pub_bytes):
    return dest_hash + sig_pub_bytes


def lr_ok(dest_hash, sig_pub_bytes, pub_bytes, fp):
    return ok(lr_material(dest_hash, sig_pub_bytes), pub_bytes, fp)


def lr_key(dest_hash, sig_pub_bytes, fp, budget_ms):
    """An X25519 key whose public half is a stamp of this cost for a link
    to this destination: (private key, public bytes, found). Each try is
    a new key, so this is slow where a key is: after budget_ms the last
    key is returned as it is (found False) and the link request goes
    without a stamp."""
    from .crypto import X25519PrivateKey
    material = lr_material(dest_hash, sig_pub_bytes)
    tb = target_bytes(min(fp, LINK_COST_CAP_FP))
    t0 = _ms()
    n = 0
    while True:
        prv = X25519PrivateKey.generate()
        pub = prv.public_key().public_bytes()
        n += 1
        if _sha256(material + pub) <= tb:
            stats["lr_made"] += 1
            stats["lr_tries"] += n
            return prv, pub, True
        if _since(t0) >= budget_ms:
            stats["lr_missed"] += 1
            stats["lr_tries"] += n
            return prv, pub, False
