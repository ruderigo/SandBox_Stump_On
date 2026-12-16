"""
What does Reticulum's interface access code (IFAC) cost a Stump, per packet?

    mpremote connect PORT run bench/ifac_bench.py
    mpremote connect PORT reset

On a computer Stump (the handheld, the Mac, a Pi), from its firmware folder:

    python3 ../bench/ifac_bench.py        (or wherever this file is)

Roadmap M0.2 (claude/memo-vector-and-border.md). TribeNet's sync code would
ride on IFAC: with it, an interface signs every packet it sends and checks
every packet it receives (urns/interfaces/__init__.py ifac_sign,
urns/transport.py _ifac_validate). Both run one Ed25519 signature plus an
HKDF mask over the packet. It was turned down for the chain in the past for
its cost on a CAM; this measures that cost on today's boards.

No network, no radio, nothing sent: the node is stopped until the reset.
It times, for packets of 64, 200 and 480 bytes (480 ~ a full Wi-Fi packet):
  - signing one packet out (what the sender pays),
  - checking one packet in (what the receiver pays),
  - the two parts: the Ed25519 signature and the HKDF mask,
and checks that a signed packet comes back whole. Paste the whole output.

Reading it: a Stump that relays pays sign + check on every packet that
crosses a coded road. 1000 / (sign + check in ms) is the most packets per
second it could relay with nothing else to do.
"""
import time, gc, sys
if "" not in sys.path:
    sys.path.insert(0, "")
try:
    import micropython  # noqa: F401  -- a board
except ImportError:
    # A computer Stump: its folder holds pc_compat (provisioner.py --pc).
    import os
    for d in ("pc_compat", os.path.join("..", "pc", "pc_compat")):
        if os.path.isdir(d):
            sys.path.insert(0, d)
            break

from urns.log import LOG_NONE, set_loglevel
from urns.transport import Transport
from urns.interfaces import Interface

set_loglevel(LOG_NONE)

N = 30          # per size; an Ed25519 signature on a board takes tens of ms
SIZES = (64, 200, 480)

try:
    _us = time.ticks_us
    _diff = time.ticks_diff
except AttributeError:          # CPython (a computer Stump)
    def _us():
        return int(time.perf_counter() * 1000000)

    def _diff(a, b):
        return a - b


def _heap():
    try:
        return "heap free %d KB, used %d KB" % (gc.mem_free() // 1024, gc.mem_alloc() // 1024)
    except AttributeError:
        return "heap: (CPython)"


def timeit(fn, n=N):
    gc.collect()
    t0 = _us()
    for _ in range(n):
        fn()
    return _diff(_us(), t0) / n / 1000.0     # ms


class Bench(Interface):
    def __init__(self):
        super().__init__("IFAC bench")
        self.online = True

    def process_outgoing(self, raw):
        return True


def packet(size):
    # Header byte without the IFAC flag (0x80), then filler.
    b = bytearray(size)
    b[0] = 0x00
    b[1] = 0x00
    for i in range(2, size):
        b[i] = (i * 37) & 0xFF
    return bytes(b)


print("=" * 64)
try:
    import machine
    mhz = machine.freq() // 1000000
    print("CPU %d MHz" % mhz if mhz else "CPU: (not a board)")
except Exception:
    print("CPU: (not a board)")
try:
    print("platform:", sys.platform, sys.implementation.name, sys.version.split()[0])
except Exception:
    pass
gc.collect()
print(_heap())
print("=" * 64)

iface = Bench()
t0 = _us()
iface.setup_ifac({"networkname": "tribenet-bench", "passphrase": "m0.2", "ifac_size": 16})
print("setup (key derivation, once per road at boot): %.1f ms" % (_diff(_us(), t0) / 1000.0))
print("IFAC size: %d bytes added to every packet" % iface.ifac_size)

from urns.crypto.hkdf import hkdf

print("\n%-8s %10s %10s %10s %10s %12s" % ("packet", "sign out", "check in", "Ed25519", "HKDF", "max pkt/s"))
results = []
for size in SIZES:
    raw = packet(size)
    signed = iface.ifac_sign(raw)
    back = Transport._ifac_validate(signed, iface)
    ok = (back == raw)
    sign_ms = timeit(lambda: iface.ifac_sign(raw))
    check_ms = timeit(lambda: Transport._ifac_validate(signed, iface))
    ed_ms = timeit(lambda: iface.ifac_signing_key.sign(raw))
    hk_ms = timeit(lambda: hkdf(length=len(raw) + iface.ifac_size, derive_from=signed[2:18], salt=iface.ifac_key))
    per = sign_ms + check_ms
    pps = 1000.0 / per if per > 0 else 0
    results.append((size, sign_ms, check_ms, ok))
    print("%-8s %8.2f ms %8.2f ms %8.2f ms %8.2f ms %10.0f%s" % (
        "%d B" % size, sign_ms, check_ms, ed_ms, hk_ms, pps, "" if ok else "   (round trip FAILED)"))

gc.collect()
print("\n" + _heap())
worst = max(r[1] + r[2] for r in results)
print("RESULT: sign + check, worst %.2f ms per packet (%.0f packets/s at most); round trip %s"
      % (worst, 1000.0 / worst if worst else 0, "ok" if all(r[3] for r in results) else "FAILED"))
print("=" * 64)
