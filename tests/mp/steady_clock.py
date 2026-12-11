# The stable fixes of 1.0.0-beta.110 (code review, 10 Dec).
#
# 1. Durations on a steady clock, not the date. The date jumps when the admin
#    presses Set (minutes after a power cut, 26 years on a new board), and
#    everything timed on it saw that much time pass at once: people on LoRa
#    and apps left the rooms, a kick ended at once.
# 2. A clock that doesn't wrap: ticks_ms wraps after 6.2 days, and a line's
#    age, a DM's 72 hours, went wrong past that.
# 3. To another Stump, the oldest lines that wait go first, a few each pass:
#    it kept the newest 10 and moved its mark past the rest, lost.
# 4. No announce hold after a restart without a power cut (it held up to a
#    minute, path answers too).
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import time as _real_time
import rrc, rrc_mesh, rooms, i18n, mods
rrc.LORA_NONE[0] = False
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


try:
    import steady
except ImportError:
    steady = None
check("a steady clock for durations (steady.py)", steady is not None)


class DateJump:
    """A module's `time`, its date moved by hand; everything else as it is."""
    def __init__(self):
        self.offset = 0

    def time(self):
        return _real_time.time() + self.offset

    def time_ns(self):
        return _real_time.time_ns() + int(self.offset) * 1000000000

    def __getattr__(self, k):
        return getattr(_real_time, k)


# ── 1. Pressing Set after a 10-minute power cut: nobody leaves ──
jump = DateJump()
rrc_mesh.time = jump
rrc.time = jump
mods.time = jump
rrc.reset()
A = 'a1' * 16
B = 'b2' * 16
rrc_mesh._peers.clear()
rrc_mesh._get_peer(A, "ann")
jump.offset = 600                          # the admin pressed Set: the date moved 10 minutes
rrc_mesh._get_peer(B, "bob")              # (prunes the others, on its own clock)
check("Set moves the date 10 minutes: someone on LoRa doesn't leave the rooms (they did, after 5 minutes "
      "of 'silence' that was only the date)", A in rrc_mesh._peers, list(rrc_mesh._peers))
jump.offset = 0

# A kick lasts its minute, whatever the date does
K = 'k3' * 16
key = (mods._key(K), "bavard")
if steady is not None:
    mods._kicked[key] = steady.s() + mods.KICK_S
    jump.offset = 3600
    check("a kick lasts its minute when the date jumps (it ended at once)", mods.kicked(K, "bavard"))
    jump.offset = 0
    mods._kicked.pop(key, None)

# ── 2. The steady clock doesn't wrap ──
if steady is not None:
    PERIOD = 1 << 30
    fake = [123]

    def ticks():
        return fake[0] % PERIOD

    def diff(a, b):
        d = (a - b) % PERIOD
        return d - PERIOD if d >= PERIOD // 2 else d

    real_ticks, real_diff = steady._ticks, steady._diff
    steady._ticks, steady._diff = ticks, diff
    steady._t[0] = ticks()
    start = steady.ms()
    t0 = rrc._steady_ms()
    for _ in range(7 * 24):                # a week, read every hour (the loops read it every few seconds)
        fake[0] += 3600 * 1000
        steady.ms()
    week = steady.ms() - start
    check("the steady clock counts past 6.2 days (ticks_ms wraps there)", week == 7 * 24 * 3600 * 1000, week)
    check("... so a line's age after a week reads a week (it read 0, \"just now\")",
          rrc._age_s(t0) == 7 * 24 * 3600, rrc._age_s(t0))
    steady._ticks, steady._diff = real_ticks, real_diff
    steady._t[0] = real_ticks() if real_ticks is not None else 0

    # An admin's session times its 30 idle minutes on the steady clock
    import barkeep
    tok = barkeep._new_session()
    jump.offset = 26 * 365 * 86400
    ok_after_jump = barkeep._session_ok(tok)
    jump.offset = 0
    check("the admin's session survives the first Set (2000 to 2026 logged them out)", ok_after_jump)
    barkeep._sessions[tok] -= barkeep.SESSION_IDLE_S + 1
    check("... and still ends after 30 idle minutes", not barkeep._session_ok(tok))


# ── 3. To another Stump: the oldest first, nothing dropped ──
class ChainHubInterface:
    pass


from urns.transport import Transport
import discovery
rrc.reset()
rrc.open_chain_room()
rooms.reset("/tmp/steady_clock_rooms.json")
try:
    import os
    os.remove("/tmp/steady_clock_rooms.json")
except OSError:
    pass
LAPTOP = 'ab' * 16
Transport.path_table[bytes.fromhex(LAPTOP)] = [0, b'', 1, 0, ChainHubInterface(), None, 0]
rrc.mark_stump(LAPTOP)
discovery.heard(LAPTOP, "Laptop", [], {"p": 2, "r": "1.0.0-beta.110", "rs": 1, "np": 1, "lj": 1})


class Router:
    peers = {bytes.fromhex(LAPTOP): {"name": "Laptop"}}
    delivery_destination = None

    def send_message(self, dest, text, title="", fields=None, via=None):
        pass

    def packs_for(self, d):
        return False


R = Router()
rrc_mesh._peers.clear()
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(LAPTOP)
check("the chain's Stump is taken in", p and p["stump"], p)


def sends():
    out = list(rrc_mesh._send_queue)
    del rrc_mesh._send_queue[:]
    return out


def numbers(q, title):
    got = []
    for x in q:
        if x[3] != title:
            continue
        for l in x[2].split("\n"):
            w = l.split(" ")
            if len(w) > 1 and w[-1].startswith("n") and w[-1][1:].isdigit():
                got.append(int(w[-1][1:]))
    return got


rooms.set_scope("bavard", "wifi")
rrc_mesh._flush_rooms(R, LAPTOP, p)        # its scope told; the room newly shared
sends()
for i in range(25):                         # a burst: 25 lines between two passes
    rrc.post("bavard", "ann", "line n%d" % i)
got = []
for _ in range(4):
    rrc_mesh._flush_rooms(R, LAPTOP, p)
    got += numbers(sends(), "#bavard")
check("a room set -wifi: a burst of 25 lines all reach the other Stump, oldest first, over a few passes "
      "(it sent the newest 10 and dropped 15)", got == list(range(25)), got)

rrc.touch_user('192.168.4.50', nick='bob', room='wifi-mesh')
rrc_mesh._flush_to_peer(R, LAPTOP, p)
sends()
for i in range(25):
    rrc.post("wifi-mesh", "bob", "say n%d" % i)
got = []
for _ in range(4):
    rrc_mesh._flush_to_peer(R, LAPTOP, p)
    got += numbers(sends(), "#wifi-mesh")
check("#wifi-mesh: the same, all 25 in order", got == list(range(25)), got)

rrc.post("wifi-mesh", "Bavard-jg5d", "a bot line n99", bot=True)
rrc_mesh._flush_to_peer(R, LAPTOP, p)
check("#wifi-mesh carries a plugin bot's line, as every other road (it left every bot out)",
      numbers(sends(), "#wifi-mesh") == [99])

NEW = 'cd' * 16
Transport.path_table[bytes.fromhex(NEW)] = [0, b'', 1, 0, ChainHubInterface(), None, 0]
rrc.mark_stump(NEW)
discovery.heard(NEW, "Newcomer", [], {"p": 2, "r": "1.0.0-beta.110", "rs": 1, "np": 1, "lj": 1})
R.peers[bytes.fromhex(NEW)] = {"name": "Newcomer"}
rrc_mesh._take_in_chain_stumps(R)
q = rrc_mesh._peers.get(NEW)
if q is not None:
    q["last_sent_id"] = 0                   # as a Stump created on its first message
    rrc_mesh._flush_to_peer(R, NEW, q)
    first = numbers(sends(), "#wifi-mesh")
    check("a Stump just found gets the last few lines of #wifi-mesh, not its whole history", 0 < len(first) <= rrc_mesh.CATCH_UP, first)

# ── 4. No announce hold after a restart without a power cut ──
import urns.transport as T_mod


class FakeTime:
    now = 1796751000 + 20

    def time(self):
        return FakeTime.now

    def gmtime(self, t=None):
        return _real_time.gmtime(int(FakeTime.now if t is None else t))

    def __getattr__(self, k):
        return getattr(_real_time, k)


T_mod.time = FakeTime()
Transport._rtc_set = staticmethod(lambda u: setattr(FakeTime, "now", int(u)) or True)
Transport.clock_settable = staticmethod(lambda: True)
PATH = "/tmp/steady_clock_clock"
with open(PATH, "w") as f:
    f.write("%d 65 a" % 1796751000)        # saved 20 s ago, set by the admin
Transport._announce_hold_until = 0
Transport.restore_clock(PATH)
check("a restart without a power cut: no announce hold (it held up to a minute, measured 45 s)",
      not Transport.announce_held(), Transport._announce_hold_until - FakeTime.now)
FakeTime.now = 946684800 + 60               # a power cut: the clock back at 2000
Transport.restore_clock(PATH)
check("... after a power cut, still held until the clock passes the last announce",
      Transport.announce_held() and FakeTime.now == 1796751000)

print('FAILURES:', FAIL)
