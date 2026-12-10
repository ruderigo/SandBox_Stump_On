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
fresh("%d 15 a" % DEC8, now=DEC8 + 9999)
check("a restart without a power cut, a time the admin set: the clock kept running, still the real time",
      not Transport.restore_clock(PATH) and not rtc and Transport.clock_known())
fresh("%d 15 k" % DEC8, now=DEC8 + 9999)
check("... a \"real\" time saved by beta.106-108 (maybe from a vote): \"~\" until the admin sets it (beta.109)",
      not Transport.restore_clock(PATH) and not rtc and not Transport.clock_known())
fresh(None, now=DEC8 + 9999)
check("... nothing saved, yet a date on the clock: \"~\" all the same", not Transport.restore_clock(PATH) and not Transport.clock_known())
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
      Transport.save_clock() and saved() == [str(DEC8), "15", "a"], saved())
FakeTime.now = DEC8 + 5
check("... not again before then", not Transport.save_clock() and saved()[0] == str(DEC8))
FakeTime.now = DEC8 + 10
check("... then, the next in 30 s", Transport.save_clock() and saved() == [str(DEC8 + 10), "35", "a"], saved())
FakeTime.now = DEC8 + 40
check("... then every minute", Transport.save_clock() and saved() == [str(DEC8 + 40), "65", "a"], saved())
FakeTime.now = DEC8 + 70
check("... (not before the minute: flash wear)", not Transport.save_clock())
FakeTime.now = DEC8 + 100
check("... every minute after", Transport.save_clock() and saved() == [str(DEC8 + 100), "65", "a"], saved())
FakeTime.now = 946684800 + 5
check("never while the clock reads 2000", not Transport.save_clock(force=True) and saved()[0] == str(DEC8 + 100))

# No time from others (1.0.0-beta.109): not the network's announces or
# signed messages, not visitors, not chain siblings.
check("the vote is gone: no sync from announces or messages", not hasattr(Transport, "sync_clock_from")
      and not hasattr(Transport, "visitor_time") and not hasattr(Transport, "take_sibling_time"))
src_t = open(sys.argv[1] + '/../../final_firmware/urns/transport.py').read()
src_l = open(sys.argv[1] + '/../../final_firmware/urns/lxmf.py').read()
check("... and nothing calls it any more", "sync_clock_from" not in src_t and "sync_clock_from" not in src_l)

# /admin
fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
s, ct, b = admin_page()
check("/admin: the time shown as estimated after a power cut, with no warning at the top (beta.109)",
      "(estimated after a power cut)" in b and "estimated after a power cut (the time it kept" not in b, b[:300])
check("... the time itself with \"~\" in front (beta.109: \"~\" wherever it's shown until the admin sets it)",
      "This Stump's time (debugging): <b>~2026-12-08 17:30 UTC</b>" in b, b[b.find("This Stump's time"):][:120])
check("... no \"ahead of the network\" any more (beta.104 to beta.105)", "ahead of the network" not in b)
tok = login()
del rtc[:]
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % (DEC8 + 20)).encode())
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
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % (DEC8 + 7200)).encode())
check("... the device's time ahead (a long cut): set when pressed, saved as the admin's",
      rtc == [DEC8 + 7200] and Transport.clock_known() and saved() == [str(DEC8 + 7200), "15", "a"], (rtc, saved()))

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

# A destination's own announce data survives the hold and the re-announce
# (1.0.0-beta.109: Bavard's announce went out bare, its partner ignored it)
b = Destination(Identity(), Destination.IN, Destination.SINGLE, "clockfloor", "bavard")
fresh("%d 65 k" % DEC8)
Transport.restore_clock(PATH)
check("an announce with its own data, asked during the hold: held", b.announce(app_data=b"bavard/3|Bavard-x|f", send=False) is None)
FakeTime.now = DEC8 + 66
pk = b.announce(send=False)                    # what _reannounce_local does: no data given
check("... the re-announce afterwards carries that data, not a bare announce", pk is not None and pk.data.endswith(b"bavard/3|Bavard-x|f")
      or (pk is not None and b"bavard/3|Bavard-x|f" in pk.data), pk.data[-30:] if pk else None)

src = open(sys.argv[1] + '/../../final_firmware/urns/reticulum.py').read()
check("at boot, the clock is restored before the path table is read",
      0 < src.find("Transport.restore_clock(") < src.find("Transport.load_path_table("))
print('FAILURES:', FAIL)
