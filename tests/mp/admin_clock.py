# /admin's clock (1.0.0-beta.100): a board has no battery to keep the time
# through a power cut (2000 at every start), and the network's time sync
# needs two nodes with a real clock that agree -- on Rodrigo's bench there
# was one, so both Stumps stayed in 2000. The admin sets it: from the
# device /admin is open on, or typed in. Refused before 2025, and on a
# computer (it keeps its own time).
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import i18n, settings
import admin_web
from urns.transport import Transport
settings.CONFIG_FILE = "config.py"
i18n.set_lang('192.168.4.50', 'en')

# A board whose clock isn't set (as at every start): settable, 2000
set_to = []
real_unix = Transport.clock_unix
fake_now = [946684800 + 400]                 # 2000-01-01 00:06:40 UTC
Transport.clock_unix = staticmethod(lambda: fake_now[0])
Transport.clock_settable = staticmethod(lambda: True)


def fake_apply(ts, detail=""):
    set_to.append((ts, detail))
    fake_now[0] = ts
    return True


Transport._apply_clock = staticmethod(fake_apply)

s, ct, b = admin_page()
check("a clock card, with this Stump's time and that it isn't set",
      "id='c-clock'" in b and "This Stump's time: <b>2000-01-01 00:06 UTC</b>" in b and "not set: it thinks it's 2000" in b, b[:300])
check("... a warning at the top, linking to it", "This Stump's clock isn't set" in b and "href='#c-clock'" in b
      and b.find("This Stump's clock isn't set") < b.find("id='c-clock'"))
check("... a button for the device's own clock, and a time to type in (the fallback)",
      "id='clk-auto'" in b and "Set from this device" in b and "name='when' type='datetime-local'" in b and "name='tz'" in b)
check("... set by itself as an admin opens the page (the device's clock), said so",
      "data-unset='1'" in b and "takes this device's time as this page opens" in b)
check("... the typed time needs its override ticked, unticked to start",
      "name='override' value='1'>" in b and "name='override' value='1' checked" not in b and "Override this Stump's time" in b)
check("... its peek says so", "not set</span>" in b[b.find("id='c-clock'"):b.find("id='c-clock'") + 400])

tok = login()
DEC8 = 1796751000                            # 2026-12-08 17:30 UTC
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % DEC8).encode())
check("automatic (the page as it opens), the clock not set: set", set_to and set_to[-1][0] == DEC8, set_to)
del set_to[:]
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % (DEC8 + 999)).encode())
check("... and once it's set, never again by itself", not set_to and "already set" in b, (set_to, b[:200]))
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % DEC8).encode())
check("set from the device: the clock takes its time, by the network sync's own path (tables re-based, announced again)",
      s.startswith("200") and set_to and set_to[-1] == (DEC8, "set by hand in /admin") and "Clock set: 2026-12-08 17:30 UTC" in b,
      (s, set_to, b[:300]))
check("... the warning is gone, the card shows the time",
      "This Stump's clock isn't set" not in b and "This Stump's time: <b>2026-12-08 17:30 UTC</b>" in b)
check("... nothing set by itself any more", "data-unset='0'" in b and "takes this device's time" not in b)

n = len(set_to)
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&t=&when=2026-12-08T13%3A47&tz=300")
check("typed in without the override ticked: nothing changes", len(set_to) == n and "Tick" in b and "Override" in b, b[:300])

n = len(set_to)
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&t=&when=2026-12-08T13%3A47&tz=300&override=1")
check("typed in, local time with the device's offset (Toronto, 300 min behind UTC): 18:47 UTC",
      len(set_to) == n + 1 and set_to[-1][0] == 1796755620 and "Clock set: 2026-12-08 18:47 UTC" in b, (set_to[-1:], b[:200]))
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2026-12-08+13%3A47&override=1")
check("... with no script to give the offset: taken as UTC", set_to[-1][0] == 1796737620, set_to[-1:])

n = len(set_to)
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2019-05-01T10%3A00&override=1")
check("a time before 2025: refused, nothing changes", len(set_to) == n and "before 2025 is refused" in b, b[:300])
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=tomorrow&override=1")
check("an unreadable one: refused", len(set_to) == n and "Unreadable time" in b)
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2026-13-40T25%3A00&override=1")
check("... a date that doesn't exist too", len(set_to) == n and "Unreadable time" in b)
s, ct, b = req('/admin/clock', body=("admin_pass=wrong&t=%d" % DEC8).encode())
check("without the password: refused", s.startswith("403") and len(set_to) == n)

check("dates to Unix time, no mktime (local on a computer, 2000-based on a board)",
      admin_web._days_from_civil(1970, 1, 1) == 0 and admin_web._days_from_civil(2000, 1, 1) == 10957
      and admin_web._days_from_civil(2024, 2, 29) == 19782 and admin_web._days_from_civil(2026, 12, 8) == 20795)

# The real set_clock: refused before 2025 and where the clock can't be set
Transport.clock_settable = staticmethod(lambda: True)
check("set_clock: before 2025 refused, whatever asks", not Transport.set_clock(1704067200 + 3600))
check("... a time it can read and after 2025 goes through", Transport.set_clock(DEC8, "x") and set_to[-1] == (DEC8, "x"))

# A computer keeps its own time
Transport.clock_settable = staticmethod(lambda: False)
fake_now[0] = 946684800 + 400
s, ct, b = admin_page()
check("a computer: the time shown, nothing to set, no warning",
      "id='c-clock'" in b and "keeps its own time" in b and "id='clk-auto'" not in b and "This Stump's clock isn't set" not in b)
n = len(set_to)
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d" % DEC8).encode())
check("... and a form sent anyway changes nothing", len(set_to) == n and "keeps its own time" in b)
check("set_clock on a computer: refused", not Transport.set_clock(DEC8))
Transport.clock_unix = staticmethod(real_unix)
print('FAILURES:', FAIL)
