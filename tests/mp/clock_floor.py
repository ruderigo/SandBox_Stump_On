# Never back to 2000 (1.0.0-beta.103). A board has no battery for its clock:
# after a power cut it started at 2000, and its announces looked older than
# the ones it sent before (Reticulum keeps the newest by its sender's clock),
# so neighbours ignored it. Now a board saves its time every 5 minutes and
# starts from it plus 5 minutes, marked as an estimate until the network or
# /admin gives the real time. Over an estimate the clock goes forward only,
# never back (Rodrigo's choice A, 8 Dec).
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
    Transport._last_clock_save = 0
    try:
        import os
        os.remove(PATH)
    except OSError:
        pass
    if saved is not None:
        with open(PATH, "w") as f:
            f.write(str(saved))


fresh(DEC8)
ok = Transport.restore_clock(PATH)
check("after a power cut: the clock starts from the saved time plus 5 minutes, not 2000",
      ok and rtc == [DEC8 + 300] and Transport.clock_unix() == DEC8 + 300, (ok, rtc))
check("... marked as an estimate: shows a date, not known as the real time",
      Transport._clock_estimated and Transport.clock_set() and not Transport.clock_known() and not Transport._clock_synced)

fresh(None)
check("nothing saved yet: stays at 2000 (unset, as before)", not Transport.restore_clock(PATH) and not rtc)
fresh(1500000000)
check("a saved time before 2025: ignored", not Transport.restore_clock(PATH) and not rtc)
fresh(DEC8, now=DEC8 + 9999)
check("a clock that already shows a real date (a soft restart kept it): not touched",
      not Transport.restore_clock(PATH) and not rtc and not Transport._clock_estimated)
fresh(DEC8)
Transport.clock_settable = staticmethod(lambda: False)
check("a computer: nothing restored (it keeps its own time)", not Transport.restore_clock(PATH) and not rtc)
Transport.clock_settable = staticmethod(lambda: True)

# Saving
fresh(None, now=DEC8)
Transport._clock_file = PATH
check("saved while the clock shows a real date", Transport.save_clock() and open(PATH).read() == str(DEC8))
FakeTime.now = DEC8 + 100
check("... not again before 5 minutes (flash wear)", not Transport.save_clock() and open(PATH).read() == str(DEC8))
FakeTime.now = DEC8 + 301
check("... and again after", Transport.save_clock() and open(PATH).read() == str(DEC8 + 301))
FakeTime.now = 946684800 + 5
check("never while the clock reads 2000", not Transport.save_clock(force=True) and open(PATH).read() == str(DEC8 + 301))

# The network's time over an estimate
Transport.time_sync_enabled = True
Transport.time_sync_trusted = set()
Transport.time_sync_min_sources = 2
Transport.time_sync_tolerance = 120
fresh(DEC8)
Transport.restore_clock(PATH)
est = Transport.clock_unix()
del rtc[:]
Transport.sync_clock_from(DEC8 + 120, b"\x01" * 16)
check("an estimate still listens to the network's time (it stopped at any real-looking date)",
      len(Transport._time_votes) == 1 and Transport._clock_estimated)
Transport.sync_clock_from(DEC8 + 121, b"\x02" * 16)
check("a short cut: the real time is behind the estimate -- kept, never back (choice A)",
      not rtc and Transport.clock_unix() == est, (rtc, Transport.clock_unix() - est))
check("... and it stays an estimate, \"~\" in lines (1.0.0-beta.104: it lost the \"~\" while minutes ahead)",
      Transport._clock_estimated and not Transport._clock_synced and not Transport.clock_known()
      and Transport._clock_ahead_s >= 170, (Transport._clock_estimated, Transport._clock_ahead_s))
Transport.sync_clock_from(DEC8 + 150, b"\x03" * 16)
Transport.sync_clock_from(DEC8 + 151, b"\x04" * 16)
check("... it keeps listening, still never back, still \"~\"", not rtc and Transport._clock_estimated)
s_, ct_, b_ = admin_page()
check("... /admin says how far ahead, and how to correct it", "s ahead of the network" in b_ and "Override" in b_, b_[:200])

fresh(DEC8 - 300)
Transport.restore_clock(PATH)
del rtc[:]
now_ = Transport.clock_unix()
Transport.sync_clock_from(now_ - 1, b"\x01" * 16)
Transport.sync_clock_from(now_ - 1, b"\x02" * 16)
check("the network's time within 2 s of the estimate: that's the real time, the \"~\" goes",
      not rtc and not Transport._clock_estimated and Transport._clock_synced)

fresh(DEC8)
Transport.restore_clock(PATH)
del rtc[:]
LATER = DEC8 + 7200
Transport.sync_clock_from(LATER, b"\x01" * 16)
Transport.sync_clock_from(LATER + 1, b"\x02" * 16)
check("a long cut: the real time is ahead -- the clock moves forward to it, known",
      rtc and abs(rtc[-1] - LATER) <= 2 and not Transport._clock_estimated and Transport._clock_synced, rtc)

# /admin
fresh(DEC8)
Transport.restore_clock(PATH)
s, ct, b = admin_page()
check("/admin: the time shown as estimated after a power cut, said at the top too",
      "(estimated after a power cut)" in b and "estimated after a power cut (the time it kept" in b, b[:300])
check("... and it still takes the admin's device time by itself as the page opens", "data-unset='1'" in b)
tok = login()
del rtc[:]
est = Transport.clock_unix()
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % (DEC8 + 60)).encode())
check("... the device's time behind the estimate (a short cut): not set back, still an estimate (\"~\")",
      not rtc and Transport.clock_unix() == est and not Transport.clock_known() and "go back by itself" in b, (rtc, b[:200]))
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % (DEC8 + 60)).encode())
check("... the button doesn't set it back either", not rtc and "go back by itself" in b)
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2026-12-08T17%3A31&tz=0&override=1")
check("... typed in with the override ticked, it can, and then it's the real time",
      rtc and rtc[-1] == DEC8 + 60 and "Clock set" in b and Transport.clock_known() and not Transport._clock_ahead_s, (rtc, b[:200]))

fresh(DEC8)
Transport.restore_clock(PATH)
del rtc[:]
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % (DEC8 + 7200)).encode())
check("... the device's time ahead (a long cut): set by itself as the page opens",
      rtc == [DEC8 + 7200] and Transport.clock_known() and open(PATH).read() == str(DEC8 + 7200), (rtc,))

src = open(sys.argv[1] + '/../../final_firmware/urns/reticulum.py').read()
check("at boot, the clock is restored before the path table is read",
      0 < src.find("Transport.restore_clock(") < src.find("Transport.load_path_table("))
print('FAILURES:', FAIL)
