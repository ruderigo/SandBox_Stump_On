# Chain siblings share the time (1.0.0-beta.105). A Stump whose clock shows
# the real time sends it to its siblings after each hello and each answer,
# signed with the chain secret; a sibling whose clock isn't the real time
# (a board just powered on, or an estimate after a power cut) takes it from
# one sibling: the secret proves it's one of ours. Since beta.106 it replaces
# an estimate ahead or behind ("a real time stump should fix any stump that
# is drifting"). A Stump before beta.105 drops the message quietly.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


import urns.transport as T_mod
from urns.transport import Transport
from urns.interfaces.chain import (ChainHubInterface, ChainUplinkInterface, HELLO_MAGIC, TIME_MAGIC,
                                   _hello_tag, _ack_tag, _time_tag, PEER_TTL_S)
import time as _real_time


class FakeTime:
    now = 946684800 + 60                      # 2000-01-01 00:01, as at power on

    def time(self):
        return FakeTime.now

    def gmtime(self, t=None):
        return _real_time.gmtime(int(FakeTime.now if t is None else t))

    def __getattr__(self, k):
        return getattr(_real_time, k)


T_mod.time = FakeTime()


def fake_rtc(unix_ts):
    FakeTime.now = int(unix_ts)
    return True


Transport._rtc_set = staticmethod(fake_rtc)
Transport.clock_settable = staticmethod(lambda: True)
PATH = "/tmp/chain_time_test"
Transport._clock_file = PATH
DEC9 = 1796838000                              # 2026-12-09 21:00 UTC
SECRET = "s3cret"
S = SECRET.encode()


def clock(now, estimated=False):
    FakeTime.now = now
    Transport._clock_estimated = estimated
    Transport._clock_synced = False
    Transport._clock_ahead_s = 0
    Transport._time_votes = {}
    Transport._clock_step = 0
    Transport._clock_next_save = 0
    try:
        import os
        os.remove(PATH)
    except OSError:
        pass


class Sock:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append((bytes(data), addr))

    def settimeout(self, t):
        pass


def times(sock):
    return [(d, a) for d, a in sock.sent if d[:len(TIME_MAGIC)] == TIME_MAGIC]


def msg(ts, frm, to, secret=S):
    ts8 = ts.to_bytes(8, "big")
    return TIME_MAGIC + ts8 + _time_tag(secret, frm, to, ts8)


# ── 1. the Stump above sends its time with each answer ──
HUB_IP, KID = "192.168.4.1", "192.168.4.23"
hub = ChainHubInterface({"listen_ip": HUB_IP, "listen_port": 4242, "secret": SECRET})
hub._socket = Sock()
hello = HELLO_MAGIC + _hello_tag(S, KID, HUB_IP)
clock(DEC9)
hub.accept(hello, (KID, 5555))
t = times(hub._socket)
check("a good hello: the answer, then our time", len(hub._socket.sent) == 2 and hub._socket.sent[0][0][:len(HELLO_MAGIC) + 3]
      == HELLO_MAGIC + b"ACK" and len(t) == 1, hub._socket.sent)
body = t[0][0][len(TIME_MAGIC):] if t else b""
check("... 35 bytes: the time, and a tag only the secret makes", len(t[0][0]) == 35 and int.from_bytes(body[:8], "big") == DEC9
      and body[8:] == _time_tag(S, HUB_IP, KID, body[:8]), (len(t[0][0]) if t else 0))
check("... sent to its chain port (Reticulum's: a PC there drops it), not back to the hello's port",
      t[0][1] == hub.peers[KID][0] and t[0][1] != (KID, 5555), t[0][1] if t else None)
for label, now, est in (("unset", 946684800 + 60, False), ("only an estimate", DEC9, True)):
    clock(now, est)
    hub._socket = Sock()
    hub.accept(hello, (KID, 5555))
    check("our clock %s: no time sent, only the answer" % label, len(hub._socket.sent) == 1 and not times(hub._socket))
open_hub = ChainHubInterface({"listen_ip": HUB_IP, "listen_port": 4242})
open_hub._socket = Sock()
clock(DEC9)
open_hub.accept(HELLO_MAGIC, (KID, 5555))
check("no chain secret: no time, ever (anyone could sit on that chain)", not times(open_hub._socket), open_hub._socket.sent)

# ── 2. the Stump below takes it while its own clock isn't the real time ──
def uplink():
    up = ChainUplinkInterface({"listen_ip": KID, "listen_port": 0, "forward_ip": HUB_IP, "forward_port": 4242,
                               "secret": SECRET})
    up._socket = Sock()
    return up
up = uplink()
parent = (HUB_IP, 4242)
clock(946684800 + 60)
up.accept(msg(DEC9, HUB_IP, KID), parent)
check("before the Stump above proved the secret: its time isn't taken", FakeTime.now < DEC9)
up.accept(HELLO_MAGIC + b"ACK" + _ack_tag(S, KID, HUB_IP), parent)
check("the answer proves it", up.parent_verified is True)
r = up.accept(msg(DEC9, HUB_IP, KID), parent)
check("then its time: taken, not a Reticulum packet", r is False and FakeTime.now == DEC9 and Transport.clock_known(), FakeTime.now)
check("... saved at once as the real time (a power cut won't send it back to 2000)", open(PATH).read().split() == [str(DEC9), "15", "k"])
up.accept(msg(DEC9 + 3600, HUB_IP, KID), parent)
check("our clock now the real time: another sibling's time changes nothing", FakeTime.now == DEC9, FakeTime.now)

clock(946684800 + 60)
up.accept(msg(DEC9, HUB_IP, KID, b"another"), parent)
check("a time signed with another secret: ignored", FakeTime.now < DEC9)
up.accept(msg(DEC9, HUB_IP, "192.168.4.99"), parent)
check("a time made for another Stump (replayed here): ignored", FakeTime.now < DEC9)
up.accept(msg(DEC9, "192.168.4.66", KID), ("192.168.4.66", 4242))
check("a time from anyone but the Stump above: ignored", FakeTime.now < DEC9)
up.accept(TIME_MAGIC + b"short", parent)
check("a broken one: ignored, nothing breaks", FakeTime.now < DEC9)
up.accept(msg(1700000000, HUB_IP, KID), parent)
check("a time before 2025: ignored", FakeTime.now < DEC9)

# ── 3. over an estimate (after a power cut): the real time replaces it ──
EST = DEC9 + 120
clock(EST, estimated=True)
up.accept(msg(DEC9, HUB_IP, KID), parent)
check("the sibling's time behind our estimate: it replaces it (beta.106: a real time Stump fixes a drifting one)",
      FakeTime.now == DEC9 and Transport.clock_known(), (FakeTime.now, Transport._clock_estimated))
clock(DEC9 - 3600, estimated=True)
up.accept(msg(DEC9, HUB_IP, KID), parent)
check("the sibling's time ahead of our estimate (a long cut): moved forward, the real time", FakeTime.now == DEC9
      and Transport.clock_known(), (FakeTime.now, Transport._clock_estimated))
check("... and saved", open(PATH).read().split()[0] == str(DEC9))
clock(DEC9 + 1, estimated=True)
up.accept(msg(DEC9, HUB_IP, KID), parent)
check("within 2 s of the estimate: the real time, the \"~\" goes", Transport.clock_known() and FakeTime.now == DEC9 + 1)

# ── 4. the Stump below sends its time up too ──
up = uplink()
clock(DEC9)
up.hello()
check("before the Stump above proved the secret: a hello only", len(up._socket.sent) == 1 and not times(up._socket),
      up._socket.sent)
up.accept(HELLO_MAGIC + b"ACK" + _ack_tag(S, KID, HUB_IP), parent)
up._socket = Sock()
up.hello()
t = times(up._socket)
check("then a hello and our time, to the Stump above", len(up._socket.sent) == 2 and len(t) == 1
      and t[0][0] == msg(DEC9, KID, HUB_IP), up._socket.sent)
clock(DEC9, estimated=True)
up._socket = Sock()
up.hello()
check("our clock only an estimate: a hello only", not times(up._socket))

# ── 5. the Stump above takes it from a Stump below that's in ──
hub = ChainHubInterface({"listen_ip": HUB_IP, "listen_port": 4242, "secret": SECRET})
hub._socket = Sock()
clock(946684800 + 60)
hub.accept(msg(DEC9, KID, HUB_IP), (KID, 4242))
check("from a Stump that hasn't said hello: ignored", FakeTime.now < DEC9)
hub.accept(hello, (KID, 4242))
r = hub.accept(msg(DEC9, KID, HUB_IP), (KID, 4242))
check("after its hello: taken (the root learns the time from below too)", r is False and FakeTime.now == DEC9 and Transport.clock_known())
clock(946684800 + 60)
hub.peers[KID][1] = FakeTime.now - PEER_TTL_S - 5
hub.accept(msg(DEC9, KID, HUB_IP), (KID, 4242))
check("its hellos stopped: ignored", FakeTime.now < DEC9)

# ── 6. a Stump before beta.105 (or a PC) drops it quietly ──
class OldIface:
    ifac_signing_key = None
check("Reticulum without access codes drops it before reading it (the flag in its first byte)",
      Transport._ifac_validate(msg(DEC9, HUB_IP, KID), OldIface()) is None)

# ── 7. a computer keeps its own time ──
Transport.clock_settable = staticmethod(lambda: False)
clock(946684800 + 60)
check("a computer: a sibling's time not taken", Transport.take_sibling_time(DEC9, "test") is False and FakeTime.now < DEC9)

print('FAILURES:', FAIL)
