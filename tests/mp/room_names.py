# /names in a room set -wifi or -lora lists the other Stumps' people too
# (1.0.0-beta.113, Rodrigo's bench, 12 Dec: "/names only render local stump
# users"). #wifi-mesh sent its names list to the chain; a room people make
# didn't ("airtime"), so /names in #bavard showed only this Stump's people.
# Now its list goes over the chain's Wi-Fi with its lines -- never the radio.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import os
import rrc, rrc_mesh, rooms, discovery
from urns.transport import Transport
rrc.LORA_NONE[0] = False
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


class ChainHubInterface:
    pass


rrc.reset()
rrc.open_chain_room()
try:
    os.remove("/tmp/room_names_rooms.json")
except OSError:
    pass
rooms.reset("/tmp/room_names_rooms.json")
LAPTOP = 'ab' * 16
Transport.path_table[bytes.fromhex(LAPTOP)] = [0, b'', 1, 0, ChainHubInterface(), None, 0]
rrc.mark_stump(LAPTOP)
discovery.heard(LAPTOP, "Laptop", [], {"p": 2, "r": "1.0.0-beta.113", "rs": 1, "np": 1, "lj": 1})


class Router:
    peers = {bytes.fromhex(LAPTOP): {"name": "Laptop"}}
    delivery_destination = None

    def send_message(self, dest, text, title="", fields=None, via=None, again=False):
        pass

    def packs_for(self, d):
        return False


R = Router()
rrc_mesh._peers.clear()
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(LAPTOP)
rooms.set_scope("bavard", "wifi")
A = '192.168.4.21'
rrc.touch_user(A, nick='alice', room='bavard')
del rrc_mesh._send_queue[:]
rrc_mesh._flush_rooms(R, LAPTOP, p)
names = [(x[2], x[3]) for x in rrc_mesh._send_queue if x[2].startswith("[NAMES")]
check("a room set -wifi: its names list goes to the chain's Stump, titled with the room (it didn't)",
      names == [("[NAMES] alice", "#bavard")], [(x[2], x[3]) for x in rrc_mesh._send_queue])
del rrc_mesh._send_queue[:]
rrc_mesh._flush_rooms(R, LAPTOP, p)
check("... not again while nobody comes or goes",
      not any(x[2].startswith("[NAMES") for x in rrc_mesh._send_queue))
rrc.touch_user('192.168.4.22', nick='carol', room='bavard')
del rrc_mesh._send_queue[:]
rrc_mesh._flush_rooms(R, LAPTOP, p)
check("... again when someone comes in",
      [x[2] for x in rrc_mesh._send_queue if x[2].startswith("[NAMES")] == ["[NAMES] alice carol"])

# The other way: the Laptop's list for #bavard, read here
rrc_mesh._from_stump(LAPTOP, p, "[NAMES] bob dave", title="#bavard")
r, _ = rrc.handle_input(A, 'bavard', '/names')
check("/names in #bavard: this Stump's people and the other Stump's (only this Stump's before)",
      r and "alice" in r[0] and "bob@Laptop" in r[0] and "dave@Laptop" in r[0], r)
r, _ = rrc.handle_input(A, 'bavard', '/join #wifi-mesh')
r, _ = rrc.handle_input(A, 'wifi-mesh', '/names')
check("... and not in another room", r and "bob@Laptop" not in r[0], r)

# A room the other Stump doesn't share: its list isn't taken
rrc_mesh._from_stump(LAPTOP, p, "[NAMES] eve", title="#secret")
check("a list for a room not shared with that Stump: not taken",
      "eve@Laptop" not in rrc.remote_names("secret"), rrc.remote_names("secret"))

# A room set -lora, with a Stump only the radio reaches: its names list goes
# by the radio too (Rodrigo, 12 Dec: no bigger than the room's chatter, and
# it's how people find whom they can DM).
FAR = 'cd' * 16
Transport.path_table[bytes.fromhex(FAR)] = [0, b'', 1, 0, object(), None, 0]     # not the chain
discovery.heard(FAR, "Falaise", [], {"p": 2, "r": "1.0.0-beta.113", "rs": 1, "np": 1, "lj": 1})
R.peers[bytes.fromhex(FAR)] = {"name": "Falaise"}
rooms.set_scope("veillee", "lora")
rrc.touch_user('192.168.4.23', nick='gaston', room='veillee')
q = rrc_mesh._get_peer(FAR, "Falaise")
q["stump"] = True
got = []
real = rrc_mesh._queue_lora
rrc_mesh._queue_lora = lambda router, h, lines, title=None, room=False: got.append((h, list(lines), title))
try:
    rrc_mesh._room_names(R, FAR, q, "veillee", "lora", rrc_mesh.steady.s())
finally:
    rrc_mesh._queue_lora = real
check("a room set -lora: its names list goes the LoRa way, over the radio where the chain doesn't reach",
      got == [(FAR, ["[NAMES] gaston"], "#veillee")], got)

print('FAILURES:', FAIL)
