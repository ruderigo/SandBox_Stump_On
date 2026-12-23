# Announce floods and the radio's airtime cap on a board (1.0.0-beta.145;
# Gemini's review, Rodrigo 23 Dec). One radio announcing a stream of made-up
# identities (each a free keypair) got past the per-source limit (6 a
# minute per destination) and pushed the known paths out of the table;
# now, as reference Reticulum's ingress announce control, a burst on an
# interface holds announces for destinations not known yet and lets them in
# one at a time once it's over, while known destinations keep updating.
# And the 2 % announce airtime cap never applied on the Heltec: its
# interfaces had no bitrate, and 0 turns the cap off.
import sys, time
exec(open(sys.argv[1] + '/harness.py').read())
from urns.log import LOG_NONE, set_loglevel
from urns import const
from urns.transport import Transport
from urns.identity import Identity
from urns.destination import Destination
from urns.interfaces import Interface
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
        self.sent = []

    def process_outgoing(self, raw):
        self.sent.append(bytes(raw))
        return True

    def __str__(self):
        return self.name


Transport.identity = Identity()
Transport.transport_enabled = True
Transport.announce_inline = True
AIR = Sink("Heltec")
AIR.ingress_control = True            # a radio: ingress control on (the Heltec's interfaces turn it on)
WIFI = Sink("Door")                   # a Wi-Fi door: not a radio, no ingress control
Transport.interfaces[:] = [AIR, WIFI]


def announce_of(ident):
    d = Destination(ident, Destination.IN, Destination.SINGLE, "lxmf", "delivery")
    Transport.destinations[:] = [x for x in Transport.destinations if x is not d]
    p = d.announce(send=False)
    p.pack()
    OBJ[d.hash] = d
    return d.hash, bytes(p.raw)


OBJ = {}


# Known Stumps and people, heard calmly.
known = []
for i in range(5):
    h, raw = announce_of(Identity())
    Transport.inbound(raw, AIR)
    known.append((h, raw))
    AIR.ia_freq = []                  # heard calmly: minutes apart, no burst
    AIR.ic_burst_active = False
check("(five known destinations, heard calmly)", all(h in Transport.path_table for h, _ in known))

# A flood: a hundred made-up identities, as fast as they come.
fakes = [announce_of(Identity()) for _ in range(100)]
for h, raw in fakes:
    Transport.inbound(raw, AIR)
learned = [h for h, _ in fakes if h in Transport.path_table]
check("a flood of made-up identities: a burst, the newcomers held, not learned",
      AIR.ic_burst_active and len(learned) <= 8 and len(AIR.held_announces) > 50, (len(learned), len(AIR.held_announces)))
check("... the known destinations all still there", all(h in Transport.path_table for h, _ in known),
      [h.hex()[:8] for h, _ in known if h not in Transport.path_table])
check("... the held ones bounded", len(AIR.held_announces) <= const.MAX_HELD_ANNOUNCES)
check("... the per-source table bounded too", len(Transport._announce_rate) <= 2 * const.MAX_PATH_TABLE)

# A known destination announcing again during the burst: still taken (a
# new emission refreshes its path, not held).
h0, _ = known[0]
before = Transport.path_table[h0][const.IDX_PT_TIMESTAMP]
time.sleep(1.1)
d0 = [OBJ[h0]]
p = d0[0].announce(send=False)
p.pack()
Transport.inbound(bytes(p.raw), AIR)
check("... a known destination announcing during the burst: taken, its path refreshed",
      Transport.path_table[h0][const.IDX_PT_TIMESTAMP] > before)

# The burst ends: nothing let in during the penalty, then one per interval.
AIR.ia_freq = []
AIR.ic_burst_activated = int(time.time()) - const.IC_BURST_HOLD - 1
held = len(AIR.held_announces)
Transport._service_held_announces()
check("the flood over: the burst ends, nothing let in yet (the penalty)",
      not AIR.ic_burst_active and len(AIR.held_announces) == held, (AIR.ic_burst_active, len(AIR.held_announces), held))
AIR.ic_held_release = time.time() - 1
Transport._service_held_announces()
Transport._service_held_announces()
check("... then one held announce let in per interval", len(AIR.held_announces) == held - 1, (len(AIR.held_announces), held))
check("... and learned", sum(1 for h, _ in fakes if h in Transport.path_table) == len(learned) + 1)

# Not on the Wi-Fi (Rodrigo, 23 Dec: the radio only): a Stump announcing its
# destinations together, as at boot, is taken at once there.
burst = [announce_of(Identity()) for _ in range(5)]
for h, raw in burst:
    Transport.inbound(raw, WIFI)
check("on a Wi-Fi door, five announces at once (a Stump starting): all learned, none held",
      all(h in Transport.path_table for h, _ in burst) and not WIFI.held_announces and not WIFI.ingress_control)

# The airtime cap on the Heltec's interfaces: a bitrate from SF/BW/CR.
from urns.interfaces.wifi_serial import WiFiSerialInterface
w = WiFiSerialInterface({"name": "Heltec", "target_host": "192.168.4.2", "target_port": 4242,
                         "bandwidth": 125000, "spreadingfactor": 8, "codingrate": 5})
check("the Heltec's interface has a bitrate (SF8/125 kHz/CR5: 3125 bps)", abs(w.bitrate - 3125) < 1, w.bitrate)
check("... and ingress control on (a radio)", w.ingress_control is True)
w.sf = 12
w._update_bitrate()
check("... new radio settings: a new bitrate", abs(w.bitrate - 12 * 125000 / 4096 * 0.8) < 1, w.bitrate)
w.sf = 8
w._update_bitrate()
w._announce_allowed_at = 0
ok1 = Transport._announce_airtime_ok(w, 200)
ok2 = Transport._announce_airtime_ok(w, 200)
check("the 2 % cap applies there now: one announce, then a wait of 50 times its airtime",
      ok1 and not ok2 and abs((w._announce_allowed_at - time.time()) - 200 * 8 / 3125 / 0.02) <= 2,
      (ok1, ok2, w._announce_allowed_at - time.time()))
w._announce_allowed_at = time.time() + 10 * 3600
check("a clock set back since: the cap doesn't hold relaying for hours", Transport._announce_airtime_ok(w, 200))
w2 = WiFiSerialInterface({"name": "Heltec2", "target_host": "192.168.4.3", "target_port": 4242, "bitrate": 0})
check("an explicit bitrate 0 in its config still turns the cap off", w2.bitrate == 0 and Transport._announce_airtime_ok(w2, 200))
print('FAILURES:', FAIL)
