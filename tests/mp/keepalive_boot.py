# Keeping a Stump alive on its own (keepalive.py) on the board's
# MicroPython: failed starts counted (a crash, a hang, a power cut -- not
# a planned stop), RESCUE_AFTER in a row give a rescue start, a stable one
# clears the count, a rescue start tries a normal one after its time, and
# a rescue start that keeps failing rests and starts from scratch. /admin
# says so, with a button; /node.json says "rescue".
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import keepalive as W
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


W.STATE_FILE = ROOT + '/boot_state.json'
W.RESCUE_WAIT_S = 0
try:
    __import__('os').remove(W.STATE_FILE)
except OSError:
    pass
restarts = []
import settings
settings.restart = lambda: restarts.append(1)

check("a first start: normal", W.begin() == "normal" and W.status()["failed_starts"] == 0)
W.check()
check("... not stable yet (under STABLE_S)", not W._st["stable"])
# It crashes before it's up for long (boot_common keeps the error).
W.note_crash("OSError: [Errno 5] EIO")
check("crashed early: a failed start", W.begin() == "normal" and W.status()["failed_starts"] == 1)
check("... the error kept for /admin", "EIO" in str(W.status()["last_failure"]), W.status())
W.planned()
check("a planned restart (Ctrl+C, /admin): not counted", W.begin() == "normal" and W.status()["failed_starts"] == 1)
mode = W.begin()                       # the last start: a hang, or the power
check("a hang or a power cut early on: counted", mode == "normal" and W.status()["failed_starts"] == 2
      and "stopped before" in str(W.status()["last_failure"]), W.status())
mode = W.begin()
check("three failed starts in a row: a rescue start", mode == "rescue" and W.status()["failed_starts"] == 3)

# /admin and /node.json say so.
import admin_web
html = admin_web._render_admin_health("en", "pw")
check("/admin: the rescue notice, what failed, and 'Start normally'", "Rescue start" in html
      and "3 starts in a row failed" in html and "Start normally" in html and "/admin/restart" in html, html)
s, ct, b = req('/node.json')
check("/node.json: \"mode\": \"rescue\"", '"mode": "rescue"' in b, b[:200])


# The rescue start runs fine; after its time it tries a normal one.
W._st["t0"] -= W.STABLE_S + 1
W.check()
check("a stable rescue start keeps its count (a restart now stays a rescue start)",
      W._load().get("short") == 3 and W._load().get("stable"))
W._st["t0"] -= W.RESCUE_RETRY_S
W.check()
check("... after RESCUE_RETRY_S: a normal start tried (restarted, count cleared)",
      restarts == [1] and W._load().get("short") == 0)
check("... and the next start is a normal one", W.begin() == "normal" and W.status()["failed_starts"] == 0)
W._st["t0"] -= W.STABLE_S + 1
W.check()
check("a normal start that stays up: stable, the count cleared", W._load().get("stable") and W._load().get("short") == 0)
check("... no notice on /admin", admin_web._render_admin_health("en", "pw") == "")

# The rescue start failing too: it rests, then starts from scratch.
for _ in range(2 * W.RESCUE_AFTER + 1):     # (the first ends the stable run)
    W.begin()
check("six failed starts (the rescue ones too): a rest, then a normal start", W._st["mode"] == "normal"
      and W.status()["failed_starts"] == 0, W.status())
# Stopped during that rest (the Stop button, the Provisioner): not one more
# failed start -- the next start is a normal one, with no second rest.
W._save({"running": True, "stable": False, "planned": False, "short": 2 * W.RESCUE_AFTER - 1,
         "mode": "rescue", "crash": None, "last": "a hang", "at": 0})
rests = []


def _stopped(s):
    rests.append(s)
    raise KeyboardInterrupt


W._rest = _stopped
try:
    W.begin()
except KeyboardInterrupt:
    pass
check("... the rest begins (six failed starts)", rests == [W.RESCUE_WAIT_S], rests)
W._rest = lambda s: rests.append(s)
mode = W.begin()
check("stopped during the rest: the next start is normal, no second rest",
      mode == "normal" and W.status()["failed_starts"] == 0 and rests == [W.RESCUE_WAIT_S], (mode, W.status(), rests))
# The computer's supervisor restarted a Stump that stopped responding.
d = W._load()
d.update(wd=True)
W._save(d)
W.begin()
check("restarted by the watchdog: said so", W.status()["cause"] == "watchdog"
      and "watchdog restarted it" in admin_web._render_admin_health("en", "pw"), W.status())
n = W.status()["failed_starts"]
d = W._load()
d.update(wd=True)
W._save(d)
W.begin()
check("... early on, it's a failed start, and the reason says the watchdog",
      W.status()["failed_starts"] == n + 1 and "watchdog" in str(W.status()["last_failure"]), W.status())
W._st["lag_ms"] = 0
W.check(late=2500)
check("how late the loop ran: kept for /admin", W.status()["lag_ms"] == 2500)
# Into a rescue start, then someone at the console (an upload): the next
# start is a normal one.
try:
    __import__('os').remove(W.STATE_FILE)
except OSError:
    pass
for _ in range(W.RESCUE_AFTER + 1):
    W.begin()
check("(a rescue start)", W.mode() == "rescue")
W.console_stop()
check("a stop at the console (Ctrl+C, the Provisioner): the next start is a normal one",
      W.begin() == "normal" and W.status()["failed_starts"] == 0, W.status())
# Busy: named by the last thing started (a page, a packet, a timer)
import io, sys as _s
W.doing("web GET /rrc")
_buf = []
_p = print
import builtins
builtins.print = lambda *a, **k: _buf.append(" ".join(str(x) for x in a))
W._st["lag_said"] = None
W.check(4600)
W.check(3000)                          # within 10 s: not said again
builtins.print = _p
check("busy: says how long, and what held it", len(_buf) == 1 and "4600 ms" in _buf[0]
      and "web GET /rrc" in _buf[0], _buf)


# ---- Why it last stopped, and the restart record (1.0.0-beta.139) ----
# A start cut by the power (unplugged, a power cut, the reset button: the
# board says "power on") isn't a failed start; a crash or a hang is. Each
# start notes why the run before ended and how long it had been up.
class _M:
    PWRON_RESET, HARD_RESET, WDT_RESET, DEEPSLEEP_RESET, SOFT_RESET = 1, 2, 3, 4, 5
    cause = 1

    @classmethod
    def reset_cause(cls):
        return cls.cause

    class WDT:
        def __init__(self, timeout=0):
            pass

        def feed(self):
            pass


import sys as _sys
_sys.modules["machine"] = _M
try:
    __import__('os').remove(W.STATE_FILE)
except OSError:
    pass
W._st["log"] = []
_M.cause = _M.PWRON_RESET
W.begin()
check("a new board: no record yet (nothing before)", W.log() == [], W.log())
W.begin()                              # unplugged after a few seconds
check("unplugged early (power on): not a failed start", W.status()["failed_starts"] == 0, W.status())
check("... recorded: why 'power', not counted", W.log()[-1]["why"] == "power" and not W.log()[-1]["counted"], W.log())
for _ in range(W.RESCUE_AFTER + 2):
    W.begin()
check("unplugged early five times in a row: still a normal start", W.mode() == "normal"
      and W.status()["failed_starts"] == 0, W.status())
_M.cause = _M.WDT_RESET
W.begin()
check("a hang (the watchdog): a failed start, recorded as such", W.status()["failed_starts"] == 1
      and W.log()[-1]["why"] == "watchdog" and W.log()[-1]["counted"], W.log()[-1])
_M.cause = _M.HARD_RESET
W.begin()
check("a crash the chip ended (panic): a failed start", W.status()["failed_starts"] == 2
      and W.log()[-1]["why"] == "chip", W.log()[-1])
W.note_crash("MemoryError: x")
W.begin()
check("a crash noted: counted, its message kept", W.log()[-1]["why"] == "crash" and "MemoryError" in W.log()[-1]["crash"]
      and W.mode() == "rescue", (W.log()[-1], W.mode()))
W.planned(fresh=True)
_M.cause = _M.PWRON_RESET
W.begin()
check("a planned restart: recorded as asked for", W.log()[-1]["why"] == "planned" and W.mode() == "normal")
check("the record keeps the last %d" % W.LOG_N, len(W.log()) == W.LOG_N, len(W.log()))
check("status says the last reset", W.status()["last_reset"] == "planned")

# Uptime: saved at STABLE_S, 10 min, 1 h, then hourly; a power cut after it
# says "up at least" that much.
import steady
W._st["t0_steady"] = steady.s() - 700
W._save_up(W.uptime_s())
check("up 700 s: saved (at least the 600 s mark)", W._load().get("up", 0) >= 600, W._load().get("up"))
_M.cause = _M.PWRON_RESET
W.begin()
check("a power cut after that: recorded with how long it had been up", (W.log()[-1].get("up") or 0) >= 600, W.log()[-1])

# /admin and the discovery reply say it
import admin_web, discovery
html = admin_web._render_admin_starts("en")
check("/admin: the starts, why each run ended, how long it was up", "Starts and restarts" in html
      and "power on: unplugged" in html and "counted as a failed start" in html and "it stopped responding" in html
      and "it had been up at least 12 min" in html, html[:600])
# When each run started, by the Stump's clock (1.0.0-beta.144, Rodrigo, 22 Dec)
check("each start recorded with when it began", all(isinstance(e.get("at"), (int, float)) for e in W.log()[-3:]), W.log()[-3:])
check("/admin: how long ago each run started", "started " in html and " ago" in html, html[:900])
_saved = W.log()[-1]["at"]
W._st["log"][-1]["at"] = W._now() + 3600
check("a clock set back since: no 'ago' for that run, nothing wrong said",
      admin_web._started_ago(W.log()[-1], W._now()) is None)
W._st["log"][-1]["at"] = _saved
check("90 s ago is said as 90 s", admin_web._started_ago({"at": W._now() - 90}, W._now()) in (90, 91))
# A board starts at 2000 and its clock is set later in the run (Rodrigo's
# qwerty, 23 Dec: beta.144 said "started at least 236432 h ago"): the start's
# date is known only once the clock is, worked out from the uptime.
check("a start dated 2000 (the clock not set yet): no 'ago'", admin_web._started_ago({"at": 120}, W._now()) is None)
_real = W.clock
W.clock = lambda: (500, False)                 # a board just powered on
_M.cause = _M.PWRON_RESET
W.begin()
check("... a run begun before the clock is set: no date yet", W._load().get("t0u") is None, W._load())
W.clock = lambda: (1798000000, True)           # set during the run (the chain, /admin)
W._st["t0_steady"] = steady.s() - 700
W._st["up_saved"] = 0
W._save_up(700)
check("... once it's set: the start worked out from the uptime", W._load().get("t0u") == 1798000000 - 700, W._load().get("t0u"))
W.begin()
check("... and that run's entry carries it", W.log()[-1].get("at") == 1798000000 - 700, W.log()[-1])
W.clock = _real
import json as _j
r = discovery.answer(b"STUMP?", "192.168.4.2")
r = _j.loads(r) if r else None
check("the discovery reply: uptime and why it last restarted", r is not None and "up" in r and r.get("reset") == "power", r)

# The packs: no safe mode after a start cut by the power
import plugins
plugins._write_marker({"plugin": "bavard"})
_M.cause = _M.PWRON_RESET
check("packs: a start cut by the power is seen as such", plugins._power_cut())
_M.cause = _M.WDT_RESET
check("... a watchdog restart isn't", not plugins._power_cut())
del _sys.modules["machine"]
print('FAILURES:', FAIL)

