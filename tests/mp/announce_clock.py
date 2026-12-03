# A Stump whose clock is unset is still heard (1.0.0-beta.97). A board
# that gets no time at boot dates its announces 2000. Its neighbour kept
# its last announce, dated 2026 (and on flash: path_table), took every new
# one for an older copy and dropped it before the chat saw it, beacons
# included: on the bench (3 Dec) no one crossed #wifi-mesh until the saved
# paths were deleted. Now an announce dated before 2024 that isn't the
# one kept is taken as the newer; a real older date is still refused.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
from urns.log import LOG_NONE, set_loglevel
from urns import const
from urns.transport import Transport
from urns.identity import Identity
from urns.destination import Destination
from urns.interfaces import Interface
import urns.destination as _dm
set_loglevel(LOG_NONE)
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


class Sink(Interface):
    def __init__(self, name):
        super().__init__(name)
        self.online = True

    def process_outgoing(self, raw):
        return True

    def __str__(self):
        return self.name


class Clock:
    """destination.py's time, with time() set by the test."""
    def __init__(self, real):
        self.real, self.now = real, 0

    def time(self):
        return self.now

    def __getattr__(self, k):
        return getattr(self.real, k)


Transport.identity = Identity()
Transport.transport_enabled = True
Transport.announce_inline = True
CH = Sink("Chain up")
Transport.interfaces[:] = [CH]
other = Identity()
D = Destination(other, Destination.IN, Destination.SINGLE, "lxmf", "delivery")
H = D.hash
Transport.destinations[:] = [x for x in Transport.destinations if x is not D]
clock = Clock(_dm.time)
_dm.time = clock
heard = []
Transport.register_announce_handler(lambda dest, app_data, packet: heard.append(dest))


def announce_at(t):
    clock.now = t
    p = D.announce(send=False)
    p.pack()
    return bytes(p.raw)


def emitted():
    return Transport.path_table[H][const.IDX_PT_EMITTED]


REAL = 1796265689 - (946684800 if sys.platform == "esp32" else 0)     # 3 Dec 2026, its clock right
Transport.inbound(announce_at(REAL), CH)
check("(the other Stump heard, its clock right: dated 3 Dec 2026)", H in Transport.path_table and emitted() >= 1796265689)

del heard[:]
older = announce_at(REAL - 3600)
Transport.inbound(older, CH)
check("an announce dated an hour before the one kept: still refused (a copy, or replayed)",
      not heard and emitted() >= 1796265689, (heard, emitted()))

del heard[:]
boot = announce_at(13 * 60)       # rebooted with no time: dated 2000-01-01 00:13
Transport.inbound(boot, CH)
check("rebooted with its clock unset (dated 2000): taken, its path renewed", emitted() < 1704067200, emitted())
check("... and the chat hears it (the beacon goes the same way)", heard == [H], heard)

del heard[:]
Transport.inbound(boot, CH)
check("the same announce again: not taken twice", not heard, heard)

del heard[:]
Transport.inbound(announce_at(5 * 60), CH)  # rebooted again, unset: its count starts lower
check("rebooted again, still unset, dated earlier than the last: taken", heard == [H], heard)

del heard[:]
Transport.inbound(announce_at(REAL + 600), CH)
check("its clock right again: taken", heard == [H] and emitted() >= 1796265689, (heard, emitted()))

print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
