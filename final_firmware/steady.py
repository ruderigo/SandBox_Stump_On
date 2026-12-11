# A clock that only counts, for durations (1.0.0-beta.110).
#
# How long since a peer was heard, since an admin's last page, until a kick
# ends: these are durations, and the date is the wrong clock for them. Since
# 1.0.0-beta.109 the date moves only when the admin presses Set or uses
# Override, but then it jumps -- minutes after a power cut, 26 years on a new
# board -- and everything timed on it saw that much time pass at once: every
# person on LoRa or an app left the rooms, sibling Stumps went quiet, the
# admin was logged out (code review, 10 Dec).
#
# On a board, time.ticks_ms() counts, but wraps every 2**30 ms, and
# ticks_diff is only right for gaps under 2**29 ms (6.2 days): a line's age,
# a DM's 72 hours, went wrong after 6.2 days of uptime. Here the ticks are
# folded into a running total that doesn't wrap, as long as ms() is called at
# least once every 6.2 days -- the bridge's loop and the keepalive loop call
# it every few seconds. On a computer, time.monotonic().
import sys
import time

_board = sys.platform == "esp32"
_ticks = getattr(time, "ticks_ms", None)
_diff = getattr(time, "ticks_diff", None)
# It starts at BASE_MS, not 0: code that keeps "when it last happened" with
# 0 for "never" (d.get(k, 0)) then reads "never" as long ago, as it did with
# the date. Started at 0, a window like "once a minute" would have read the
# first minute after boot as "just happened".
BASE_MS = 1000000000                               # about 11.6 days
_t = [_ticks() if _ticks is not None else 0, BASE_MS]   # last ticks read, total ms


def ms():
    """Milliseconds, only ever counting up, from BASE_MS at this start."""
    if _ticks is None:
        return BASE_MS + int(time.monotonic() * 1000)
    t = _ticks()
    d = _diff(t, _t[0])
    if d > 0:
        _t[1] += d
        _t[0] = t
    return _t[1]


def s():
    """Seconds, from BASE_MS / 1000 at this start: a whole number on a board (its floats are
    single precision, as time.time() was), a float on a computer."""
    if not _board:
        return ms() / 1000
    return ms() // 1000
