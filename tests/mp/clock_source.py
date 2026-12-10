# Where the time came from, on /admin (1.0.0-beta.107: Rodrigo, "we need in
# /admin a way to tell where is the time from so we can test properly"),
# and visitors' devices as votes: the chat page sends its device's time with
# its polls while the Stump's clock isn't the real time; one vote per device,
# counted with the network's, never an authority on its own.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import i18n, settings, admin_web, barkeep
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
Transport.time_sync_enabled = True
Transport.time_sync_trusted = set()
Transport.time_sync_min_sources = 2
Transport.time_sync_tolerance = 120
PATH = "/tmp/clock_source_test"
DEC10 = 1796924400                             # 2026-12-10 17:40 UTC


def fresh(saved=None, now=946684800 + 60):
    FakeTime.now = now
    del rtc[:]
    Transport._clock_estimated = False
    Transport._clock_synced = False
    Transport._time_votes = {}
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


# ── 1. what /admin says, route by route ──
fresh()
check("not set since boot: said so", where() == "Where the time came from: not set since boot.", where())
s, ct, b = admin_page()
check("... on the Clock card, with the votes so far: 0 of 2", "not set since boot" in b and "0 agreeing of 2 needed" in b, b[:200])

fresh("%d 65 k" % DEC10)
Transport.restore_clock(PATH)
check("after a power cut: estimated, the last time it kept, behind", "estimated after a power cut: the last time it kept, behind" in where(), where())

fresh("%d 15 k" % DEC10, now=DEC10 + 500)
Transport.restore_clock(PATH)
check("a restart without a power cut: kept running", "kept running through a restart without a power cut, since" in where(), where())
fresh("%d 15 e" % DEC10, now=DEC10 + 500)
Transport.restore_clock(PATH)
check("... still the estimate when it was one", "still the estimate" in where(), where())

fresh()
Transport.take_sibling_time(DEC10, "192.168.4.1")
check("a chain sibling, with its address", where().startswith("Where the time came from: a sibling Stump of the chain (192.168.4.1), since 2026-12-10 17:40"), where())

fresh()
tok = login()
s, ct, b = req('/admin/clock', body=("admin_pass=pw&t=%d&auto=1" % DEC10).encode())
check("the admin's device in /admin", "the admin's device, in /admin" in where() and rtc == [DEC10], (where(), rtc))
s, ct, b = req('/admin/clock', body=b"admin_pass=pw&when=2026-12-10T18%3A30&tz=0&override=1")
check("typed in with Override", "typed in with" in where() and rtc[-1] == DEC10 + 3000, (where(), rtc))
s, ct, b = admin_page()
check("... and the Clock card says so", "Where the time came from: typed in with" in b and "agreeing of" not in b, b[:200])

# ── 2. visitors' devices as votes ──
fresh()
check("a visitor's device: one vote, not enough alone", Transport.visitor_time(DEC10, "192.168.4.21") and not rtc
      and Transport.clock_votes() == (1, 2), Transport.clock_votes())
Transport.visitor_time(DEC10 + 2, "192.168.4.21")
check("... the same device again: still one vote", not rtc and len(Transport._time_votes) == 1)
s, ct, b = admin_page()
check("... /admin: waiting, 1 agreeing of 2", "1 agreeing of 2 needed" in b)
Transport.visitor_time(DEC10 + 1, "192.168.4.22")
check("a second device agreeing: set", rtc and abs(rtc[-1] - DEC10) <= 2 and Transport.clock_known(), rtc)
check("... from the network, 2 agreeing: 0 nodes, 2 visitors' devices",
      "the network, 2 agreeing (0 node(s), 2 visitor device(s))" in where(), where())
check("once on the real time: a visitor's time isn't taken", not Transport.visitor_time(DEC10 - 3600, "192.168.4.23")
      and abs(FakeTime.now - DEC10) <= 2)

fresh()
Transport.visitor_time(DEC10, "192.168.4.21")
Transport.visitor_time(DEC10 + 900, "192.168.4.22")
check("two devices that don't agree: not set", not rtc and Transport.clock_votes() == (1, 2))

fresh()
Transport.visitor_time(DEC10, "192.168.4.21")
Transport.sync_clock_from(DEC10, b"\x31" * 16)
check("a visitor and a node agreeing: set, 1 node and 1 visitor's device",
      rtc and "(1 node(s), 1 visitor device(s))" in where(), (rtc, where()))

fresh("%d 65 k" % (DEC10 - 600))
Transport.restore_clock(PATH)
Transport.visitor_time(DEC10, "192.168.4.21")
Transport.visitor_time(DEC10, "192.168.4.22")
check("over an estimate: visitors' devices replace it too", rtc[-1] == DEC10 and Transport.clock_known(), rtc)

Transport.clock_settable = staticmethod(lambda: False)
fresh()
check("a computer: a visitor's time not taken", not Transport.visitor_time(DEC10, "192.168.4.21") and not rtc)
Transport.clock_settable = staticmethod(lambda: True)

# ── 3. the chat page sends it only while it's wanted ──
fresh()
check("a poll without the time: wanted (the page is told to send it)", barkeep._visitor_clock("/rrc/poll?room=main&since=0", "192.168.4.21") is True)
check("a poll with it: counted", barkeep._visitor_clock("/rrc/poll?room=main&since=0&t=%d123" % DEC10, "192.168.4.21") is True
      and len(Transport._time_votes) == 1)
check("a garbled one: ignored", barkeep._visitor_clock("/rrc/poll?t=12ab", "192.168.4.25") is True and len(Transport._time_votes) == 1)
check("the second device's poll sets it, and the page stops sending",
      barkeep._visitor_clock("/rrc/poll?room=main&since=0&t=%d456" % DEC10, "192.168.4.22") is False and rtc)
import rrc_ui
src = open(sys.argv[1] + '/../../final_firmware/rrc_ui.py').read()
check("the page adds its time to the poll only when asked (clk)", "needClock?'&t='+Date.now():''" in src and "needClock=!!d.clk" in src)
print('FAILURES:', FAIL)
