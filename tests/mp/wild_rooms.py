# M1.4 (1.0.0-beta.123): a Wi-Fi room without a chain, a LoRa room when
# there's a radio. A wild Stump opens #wifi-mesh itself once a sibling
# Stump is on its Wi-Fi (the door, AutoInterface, ...); #wifi-mesh and
# #lora-mesh lines to it go over that road. #lora-mesh shows only when a
# radio is reachable. A Stump in a chain: unchanged.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import rrc, rrc_mesh, rooms
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


class DoorInterface:
    pass


from urns.transport import Transport
import discovery
rrc.reset()
rooms.reset("/tmp/wild_rooms_rooms.json")
rrc.LORA_NONE[0] = lambda: NO_RADIO[0]
NO_RADIO = [True]


class Router:
    peers = {}
    delivery_destination = None

    def send_message(self, dest, text, title="", fields=None, via=None, again=False):
        pass


def sends():
    out = list(rrc_mesh._send_queue)
    del rrc_mesh._send_queue[:]
    return out


R = Router()
check("a wild Stump alone: no #wifi-mesh", not rrc.room_exists(rrc.CHAIN_ROOM), rrc.room_names())
check("... and no radio anywhere: #lora-mesh not listed", rrc.MESH_ROOM not in rrc.room_names(), rrc.room_names())
NO_RADIO[0] = False
check("... a radio reachable: #lora-mesh listed", rrc.MESH_ROOM in rrc.room_names(), rrc.room_names())

LB = 'ab' * 16                      # LaBuche, at the door
Transport.path_table[bytes.fromhex(LB)] = [0, b'', 1, 0, DoorInterface(), None, 0]
Transport.reachable_destinations[bytes.fromhex(LB)] = 0
rrc.mark_stump(LB)
discovery.heard(LB, "LaBuche", [], {"p": 2, "r": "1.0.0-beta.123", "rs": 1, "np": 1, "lj": 1, "rh": 1, "rad": 1})
R.peers[bytes.fromhex(LB)] = {"name": "LaBuche"}
rrc_mesh._take_in_chain_stumps(R)
check("a sibling Stump at the door: #wifi-mesh opens", rrc.room_exists(rrc.CHAIN_ROOM), rrc.room_names())
check("... it's not a chain (rrc.IN_CHAIN stays off)", not rrc.IN_CHAIN[0])
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(LB)
check("... the sibling taken in there, as a chain Stump", p is not None and p.get("stump") and p.get("room") == rrc.CHAIN_ROOM, p)

sends()
rrc.touch_user("127.0.0.1", nick="rod", room=rrc.CHAIN_ROOM)
rrc.post(rrc.CHAIN_ROOM, "rod", "salut du wrover")
rrc_mesh._flush_to_peer(R, LB, p)
q = [x for x in sends() if x[3] == "#" + rrc.CHAIN_ROOM]
check("#wifi-mesh lines go to it over the door", q and all(len(x) == 6 and type(x[5]).__name__ == "DoorInterface" for x in q)
      and "salut du wrover" in "\n".join(x[2] for x in q), [(len(x), x[2][:40]) for x in q])

rrc_mesh._queue_lora(R, LB, ["<ann> bonsoir"])
q = sends()
check("#lora-mesh lines to it go over the door too, not the radio first",
      q and all(len(x) == 6 and type(x[5]).__name__ == "DoorInterface" for x in q), [(len(x), x[3]) for x in q])

rrc.open_chain_room()
check("in a chain: the Stump at the door isn't a sibling by its road (unchanged)",
      rrc.IN_CHAIN[0] and not rrc_mesh._wifi_sibling(LB))
print('FAILURES:', FAIL)
