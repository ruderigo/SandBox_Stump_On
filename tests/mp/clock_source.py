# The Stump's clock as a debugging readout (1.0.0-beta.109). /admin says
# where its time came from -- the admin's device, typed in with Override,
# the saved time after a power cut, or kept through a restart -- and the
# Stump takes it from no one else. The chat page shows each line's time on
# the reader's own clock: the Stump sends how long ago each line reached it
# ("age", on its steady clock), never asking a visitor for its time.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import i18n, settings, admin_web, barkeep, rrc
import urns.transport as T_mod
from urns.transport import Transport
settings.CONFIG_FILE = "config.py"
i18n.set_lang('192.168.4.50', 'en')
import time as _real_time


class FakeTime:
    now = 946684800 + 60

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
PATH = "/tmp/clock_source_test"
DEC10 = 1796924400                             # 2026-12-10 17:40 UTC


def fresh(saved=None, now=946684800 + 60):
    FakeTime.now = now
    del rtc[:]
    Transport._clock_estimated = False
    Transport._clock_source = None
    Transport._clock_step = 0
    Transport._clock_next_save = 0
    Transport._announce_hold_until = 0
    Transport._announce_after_hold = False
    Transport._clock_file = PATH
    try:
        import os
        os.remove(PATH)
    except OSError:
        pass
    if saved is not None:
        with open(PATH, "w") as f:
            f.write(saved)


def where():
    return admin_web._clock_source_text('en')


# ── 1. where the time came from, on /admin ──
fresh()
check("not set since boot: said so", where() == "Where the time came from: not set since boot.", where())
s, ct, b = admin_page()
check("... the card says it's for debugging, and the Stump takes the time from no one else",
      "This Stump's time (debugging)" in b and "For debugging only" in b and "takes the time from no one else" in b
      and "agreeing of" not in b, b[:200])

fresh("%d 65 k" % DEC10)
Transport.restore_clock(PATH)
check("after a power cut: the last time it kept, behind", "estimated after a power cut: the last time it kept, behind" in where(), where())

fresh("%d 15 a" % DEC10, now=DEC10 + 500)
Transport.restore_clock(PATH)
check("a restart without a power cut: kept running", "kept running through a restart without a power cut, since" in where(), where())
fresh("%d 15 e" % DEC10, now=DEC10 + 500)
Transport.restore_clock(PATH)
check("... still the estimate when it was one", "still the estimate" in where(), where())

fresh()
tok = login()
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % DEC10).encode())
check("the admin's device in /admin, when pressed", "the admin's device, in /admin" in where() and rtc == [DEC10], (where(), rtc))
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2026-12-10T18%3A30&tz=0&override=1")
check("typed in with Override", "typed in with" in where() and rtc[-1] == DEC10 + 3000, (where(), rtc))

# ── 2. no time from visitors ──
check("no visitor votes left", not hasattr(Transport, "visitor_time") and not hasattr(barkeep, "_visitor_clock"))
src = open(sys.argv[1] + '/../../final_firmware/rrc_ui.py').read()
check("the chat page never sends its device's time", "Date.now())" not in src.replace("Date.now()-m.age", "") and "needClock" not in src)

# ── 3. each line's time on the reader's clock ──
m = rrc.post("main", "rod", "hello there")
lines = rrc.for_reader(rrc.since("main", m["id"] - 1))
check("a line sent to the page carries its age (seconds since it reached this Stump), not the steady stamp",
      lines and lines[-1]["age"] == 0 and "t0" not in lines[-1], lines[-1:])
check("... the room itself keeps the line untouched (no copy on every read)", "t0" in rrc.since("main", m["id"] - 1)[-1]
      and "age" not in rrc.since("main", m["id"] - 1)[-1])
check("the page shows that age on its own clock, in its own time zone, worked out once (1.0.0-beta.149)", "function when(m)" in src
      and "m.at=Date.now()-m.age*1000;" in src and "new Date(m.at)" in src and "line(when(m)+'&lt;<span class=\"nick\">'" in src)
# "~" wherever the Stump's time shows, until the admin sets it
from urns.log import log, _LOG_RING
fresh("%d 65 k" % DEC10)
Transport.restore_clock(PATH)
log("clock test line")
check("a log line's time carries \"~\" while the admin hasn't set the clock", _LOG_RING[-1].startswith("[~"), _LOG_RING[-1])
tok = login()
req('/admin/clock', body=("admin_pass=pw&t=%d" % (DEC10 + 100)).encode())
log("clock test line 2")
check("... and none once the admin pressed Set", _LOG_RING[-1].startswith("[") and not _LOG_RING[-1].startswith("[~"), _LOG_RING[-1])
print('FAILURES:', FAIL)
