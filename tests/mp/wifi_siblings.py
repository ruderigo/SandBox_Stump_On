# M1.3 (1.0.0-beta.122): a sibling Stump recognized by any road. Out of a
# chain, a Stump (by its beacon) reached over a Wi-Fi road -- the door,
# AutoInterface, UDP, TCP -- shares the rooms set -wifi or -lora, as a chain
# Stump does, and their lines go over that road. Bench, 17 Dec: LaBuche and
# qwerty met at each other's door with the chain off, but #bavard (-wifi)
# didn't cross: a room was shared only over an interface named "Chain".
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import rrc, rrc_mesh, rooms
rrc.LORA_NONE[0] = False
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


class DoorInterface:
    pass


class WiFiSerialInterface:          # the Heltec bridge: over Wi-Fi, but a radio
    pass


class ChainHubInterface:
    pass


from urns.transport import Transport
import discovery
rrc.reset()                         # no chain: no #wifi-mesh
rooms.reset("/tmp/wifi_siblings_rooms.json")
try:
    import os
    os.remove("/tmp/wifi_siblings_rooms.json")
except OSError:
    pass

QW = 'cd' * 16                      # qwerty, at the door
RADIO = 'ef' * 16                   # a Stump heard through a Heltec
for h, iface, name in ((QW, DoorInterface(), "qwerty"), (RADIO, WiFiSerialInterface(), "Far")):
    Transport.path_table[bytes.fromhex(h)] = [0, b'', 1, 0, iface, None, 0]
    Transport.reachable_destinations[bytes.fromhex(h)] = 0     # an announce heard: a path
    rrc.mark_stump(h)
    discovery.heard(h, name, [], {"p": 2, "r": "1.0.0-beta.122", "rs": 1, "np": 1, "lj": 1})


class Router:
    peers = {bytes.fromhex(QW): {"name": "qwerty"}, bytes.fromhex(RADIO): {"name": "Far"}}
    delivery_destination = None

    def send_message(self, dest, text, title="", fields=None, via=None, again=False):
        pass


def sends():
    out = list(rrc_mesh._send_queue)
    del rrc_mesh._send_queue[:]
    return out


R = Router()
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(QW)
check("no chain: the Stump at the door is taken in as a Stump", p is not None and p.get("stump"), p)
check("... a sibling for the rooms with a reach (it wasn't: no interface named \"Chain\")",
      rrc_mesh._wifi_sibling(QW) and rrc_mesh._room_chain(QW, p))
check("... a Stump heard through the Heltec bridge isn't (a radio, even over Wi-Fi)",
      not rrc_mesh._wifi_sibling(RADIO) and not rrc_mesh._room_chain(RADIO))

check("a room set -wifi", rooms.set_scope("bavard", "wifi"))
rrc_mesh._flush_rooms(R, QW, p)
q = sends()
check("... its reach told to the sibling, over the door",
      any(x[2].startswith("[ROOM] #bavard wifi") and len(x) == 6 and type(x[5]).__name__ == "DoorInterface" for x in q),
      [(x[2][:30], type(x[5]).__name__ if len(x) == 6 else None) for x in q])
rrc.post("bavard", "Bavard-vm7q", "L'Avare V, 3 · VALÈRE — Oui, monsieur.", bot=True)
rrc_mesh._flush_rooms(R, QW, p)
q = [x for x in sends() if x[3] == "#bavard"]
check("... its lines go to the sibling, one packet each, tied to the door",
      q and all(len(x) == 6 and type(x[5]).__name__ == "DoorInterface"
                and len((x[2] + x[3]).encode()) <= rrc_mesh.RADIO_CHUNK + 40 for x in q)
      and "Oui, monsieur." in "\n".join(x[2] for x in q), [(len(x), x[2][:40]) for x in q])
check("... and lines of #bavard from it are taken in", rooms.shares("bavard", QW, rrc_mesh._room_chain(QW, p)))

pr = rrc_mesh._get_peer(RADIO, "Far")
rrc_mesh._flush_rooms(R, RADIO, pr)
q = [x for x in sends() if x[3] == "#bavard"]
check("... not to the Stump behind the Heltec (-wifi isn't for the radio)", not q, q)

check("a room set -lora", rooms.set_scope("veillee", "lora"))
rrc_mesh._flush_rooms(R, QW, p)
sends()
rrc.post("veillee", "ann", "bonsoir")
rrc_mesh._flush_rooms(R, QW, p)
q = [x for x in sends() if x[3] == "#veillee"]
check("... its lines go to the sibling over the door too, as over the chain for a chain Stump",
      q and all(len(x) == 6 and type(x[5]).__name__ == "DoorInterface" for x in q), [(len(x), x[2][:40]) for x in q])

# In a chain: unchanged (a Stump at the door isn't a sibling; the chain's are)
rrc.open_chain_room()
check("in a chain: the Stump at the door isn't a sibling by its road (the chain decides, as before)",
      not rrc_mesh._wifi_sibling(QW))

print('FAILURES:', FAIL)
