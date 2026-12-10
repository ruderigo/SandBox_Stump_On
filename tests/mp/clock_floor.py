# Never back to 2000 (1.0.0-beta.103). A board has no battery for its clock:
# after a power cut it started at 2000, and its announces looked older than
# the ones it sent before (Reticulum keeps the newest by its sender's clock),
# so neighbours ignored it. A board saves its time and starts from it after a
# cut, marked as an estimate ("~") until the real time comes.
# 1.0.0-beta.106 (bench, 9 Dec: both boards 7 minutes fast): saved 10 s after
# boot, then 30 s, then every 60 s, each save naming the gap to the next; the
# estimate mark is saved, so a restart without a power cut keeps it; and the
# real time replaces an estimate (Rodrigo: "a real time stump should fix any
# stump that is drifting").
# 1.0.0-beta.108 (Rodrigo: behind, not "fake time"): the clock comes back at
# the saved time exactly, behind, never ahead, and announces are held until
# it passes saved + gap, the latest an announce before the cut could carry.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import i18n, settings, admin_web
import urns.transport as T_mod
from urns.transport import Transport
settings.CONFIG_FILE = "config.py"
i18n.set_lang('192.168.4.50', 'en')
import time as _real_time


class FakeTime:
    """The board's clock, moved by hand (and by the RTC)."""
    now = 946684800 + 60                      # 2000-01-01 00:01, as at power on (whole seconds: 32-bit floats)

    def time(self):
        return FakeTime.now

    def gmtime(self, t=None):
        return _real_time.gmtime(int(FakeTime.now if t is None else t))

    def __getattr__(self, k):
        return getattr(_real_time, k)


T_mod.time = FakeTime()
rtc = []


def fake_rtc(unix_ts):
    rtc.append(int(unix_ts))
    FakeTime.now = int(unix_ts)
    return True


Transport._rtc_set = staticmethod(fake_rtc)
Transport.clock_settable = staticmethod(lambda: True)
PATH = "/tmp/clock_floor_test"
DEC8 = 1796751000                              # 2026-12-08 17:30 UTC


def fresh(saved=None, now=946684800 + 60):
    FakeTime.now = now
    del rtc[:]
    Transport._clock_estimated = False
    Transport._clock_synced = False
    Transport._time_votes = {}
    Transport._clock_step = 0
    Transport._clock_next_save = 0
    Transport._announce_hold_until = 0
    Transport._announce_after_hold = False
    try:
        import os
        os.remove(PATH)
    except OSError:
        pass
    if saved is not None:
        with open(PATH, "w") as f:
            f.write(str(saved))


def saved():
    return open(PATH).read().split()


fresh("%d 65 k" % DEC8)
ok = Transport.restore_clock(PATH)
check("after a power cut: the clock comes back at the saved time exactly, behind, never ahead (beta.103 to beta.107 added a margin)",
      ok and rtc == [DEC8] and Transport.clock_unix() == DEC8, (ok, rtc))
check("... marked as an estimate: shows a date, not known as the real time",
      Transport._clock_estimated and Transport.clock_set() and not Transport.clock_known() and not Transport._clock_synced)
check("... announces held until the clock passes saved + 65 s", Transport.announce_held() and Transport._announce_hold_until == DEC8 + 65)
FakeTime.now = DEC8 + 10
Transport.save_clock()
check("... a save meanwhile keeps the hold (a second cut mustn't shorten it)", saved() == [str(DEC8 + 10), "55", "e"], saved())
FakeTime.now = 946684800 + 60                  # cut again at once
del rtc[:]
Transport.restore_clock(PATH)
check("quick restarts: back at the last saved time each time, never stacking (the bench's boards were 7 minutes fast)",
      rtc == [DEC8 + 10] and Transport._announce_hold_until == DEC8 + 65, (rtc, Transport._announce_hold_until))
FakeTime.now = DEC8 + 65
check("... still held at the last moment an announce before the cut could carry", Transport.announce_held())
FakeTime.now = DEC8 + 66
check("... then free", not Transport.announce_held())

fresh(DEC8)
check("a file from beta.103 to beta.105 (the time alone): back at that time, announces held 5 minutes (saved every 5)",
      Transport.restore_clock(PATH) and rtc == [DEC8] and Transport._announce_hold_until == DEC8 + 300)
fresh(None)
check("nothing saved yet: stays at 2000 (unset, as before)", not Transport.restore_clock(PATH) and not rtc)
fresh("1500000000 15 k")
check("a saved time before 2025: ignored", not Transport.restore_clock(PATH) and not rtc)
fresh("%d 15 k" % DEC8, now=DEC8 + 9999)
check("a restart without a power cut, the real time saved: the clock kept running, the real time",
      not Transport.restore_clock(PATH) and not rtc and Transport.clock_known())
fresh("%d 15 e" % DEC8, now=DEC8 + 9999)
check("... an estimate saved: still an estimate, \"~\" (beta.103 to beta.105 took it for the real time, and beta.105 shared it)",
      not Transport.restore_clock(PATH) and not rtc and Transport._clock_estimated and not Transport.clock_known())
fresh("%d 15 k" % DEC8)
Transport.clock_settable = staticmethod(lambda: False)
check("a computer: nothing restored (it keeps its own time)", not Transport.restore_clock(PATH) and not rtc)
Transport.clock_settable = staticmethod(lambda: True)

# Saving: 10 s, 30 s, then every 60 s
fresh(None, now=DEC8)
Transport._clock_file = PATH
check("saved while the clock shows a real date, the next save in 10 s (named with 5 s slack)",
      Transport.save_clock() and saved() == [str(DEC8), "15", "k"], saved())
FakeTime.now = DEC8 + 5
check("... not again before then", not Transport.save_clock() and saved()[0] == str(DEC8))
FakeTime.now = DEC8 + 10
check("... then, the next in 30 s", Transport.save_clock() and saved() == [str(DEC8 + 10), "35", "k"], saved())
FakeTime.now = DEC8 + 40
check("... then every minute", Transport.save_clock() and saved() == [str(DEC8 + 40), "65", "k"], saved())
FakeTime.now = DEC8 + 70
check("... (not before the minute: flash wear)", not Transport.save_clock())
FakeTime.now = DEC8 + 100
check("... every minute after", Transport.save_clock() and saved() == [str(DEC8 + 100), "65", "k"], saved())
FakeTime.now = 946684800 + 5
check("never while the clock reads 2000", not Transport.save_clock(force=True) and saved()[0] == str(DEC8 + 100))

# The real time over an estimate
Transport.time_sync_enabled = True
Transport.time_sync_trusted = set()
Transport.time_sync_min_sources = 2
Transport.time_sync_tolerance = 120
fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
del rtc[:]
Transport.sync_clock_from(DEC8 + 30, b"\x01" * 16)
check("an estimate still listens to the network's time", len(Transport._time_votes) == 1 and Transport._clock_estimated)
Transport.sync_clock_from(DEC8 + 31, b"\x02" * 16)
check("a short cut: the real time is behind the estimate -- it replaces it, set back (beta.106: the real time fixes a drifting Stump)",
      rtc and abs(rtc[-1] - (DEC8 + 30)) <= 2 and Transport.clock_known() and Transport._clock_synced, rtc)
check("... saved as the real time", saved()[2] == "k", saved())

fresh("%d 15 k" % (DEC8 - 15))
Transport.restore_clock(PATH)
del rtc[:]
now_ = Transport.clock_unix()
Transport.sync_clock_from(now_ - 1, b"\x01" * 16)
Transport.sync_clock_from(now_ - 1, b"\x02" * 16)
check("the network's time within 2 s of the estimate: that's the real time, the \"~\" goes, not set",
      not rtc and not Transport._clock_estimated and Transport._clock_synced)

fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
del rtc[:]
LATER = DEC8 + 7200
Transport.sync_clock_from(LATER, b"\x01" * 16)
Transport.sync_clock_from(LATER + 1, b"\x02" * 16)
check("a long cut: the real time is ahead -- the clock moves forward to it, known",
      rtc and abs(rtc[-1] - LATER) <= 2 and not Transport._clock_estimated and Transport._clock_synced, rtc)

# Votes count nodes, not addresses
from urns.identity import Identity
KEY = b"\x07" * 64
for h in (b"\x11" * 16, b"\x12" * 16, b"\x13" * 16):
    Identity.known_destinations[h] = [0, b"", KEY, None]       # one Stump: its LXMF address, beacon, a pack's
fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
del rtc[:]
for h in (b"\x11" * 16, b"\x12" * 16, b"\x13" * 16):
    Transport.sync_clock_from(LATER, h)
check("three addresses of one node: one vote, the clock not set (beta.105 and before: three)",
      len(Transport._time_votes) == 1 and not rtc and Transport._clock_estimated, Transport._time_votes)
Transport.sync_clock_from(LATER, b"\x21" * 16)
check("... a second node agreeing: set", rtc and Transport.clock_known())

# /admin
fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
s, ct, b = admin_page()
check("/admin: the time shown as estimated after a power cut, said at the top too",
      "(estimated after a power cut)" in b and "estimated after a power cut (the time it kept" in b, b[:300])
check("... and it still takes the admin's device time by itself as the page opens", "data-unset='1'" in b)
check("... no \"ahead of the network\" any more (beta.104 to beta.105)", "ahead of the network" not in b)
tok = login()
del rtc[:]
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % (DEC8 + 20)).encode())
check("... the device's time behind the estimate (a short cut): it replaces it, and /admin says set",
      rtc == [DEC8 + 20] and Transport.clock_known() and "Clock set" in b, (rtc, b[:200]))
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % (DEC8 - 600)).encode())
check("... once on the real time, the button doesn't set it back", rtc == [DEC8 + 20] and "already on the real time" in b, b[:300])
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2026-12-08T17%3A31&tz=0&override=1")
check("... typed in with the override ticked, it can",
      rtc and rtc[-1] == DEC8 + 60 and "Clock set" in b and Transport.clock_known(), (rtc, b[:200]))

fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
del rtc[:]
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % (DEC8 + 7200)).encode())
check("... the device's time ahead (a long cut): set by itself as the page opens",
      rtc == [DEC8 + 7200] and Transport.clock_known() and saved() == [str(DEC8 + 7200), "15", "k"], (rtc, saved()))

# The hold on a real announce, and the job loop sending it after
from urns.identity import Identity
from urns.destination import Destination
import urns.destination as D_mod
D_mod.time = FakeTime()
d = Destination(Identity(), Destination.IN, Destination.SINGLE, "clockfloor", "test")
fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
check("an announce asked while held: not built, remembered for later", d.announce(send=False) is None and Transport._announce_after_hold)
sent = []
real_re = Transport._reannounce_local
Transport._reannounce_local = staticmethod(lambda: sent.append(1))
FakeTime.now = DEC8 + 66
src_t = open(sys.argv[1] + '/../../final_firmware/urns/transport.py').read()
check("... the job loop announces everything once the clock has passed", "if Transport._announce_after_hold and not Transport.announce_held():" in src_t)
if Transport._announce_after_hold and not Transport.announce_held():
    Transport._announce_after_hold = False
    Transport._announce_hold_until = 0
    Transport._reannounce_local()
Transport._reannounce_local = real_re
pk = d.announce(send=False)
check("... and an announce now carries a time after the last one before the cut", sent == [1] and pk is not None
      and int.from_bytes(pk.data[64 + 10 + 5:64 + 10 + 10], "big") > DEC8 + 65, sent)

src = open(sys.argv[1] + '/../../final_firmware/urns/reticulum.py').read()
check("at boot, the clock is restored before the path table is read",
      0 < src.find("Transport.restore_clock(") < src.find("Transport.load_path_table("))
print('FAILURES:', FAIL)
