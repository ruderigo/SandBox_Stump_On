# One road per reach (1.0.0-beta.99): a room goes to another Stump of the
# chain by its reach, and every room of a reach takes the same road --
# #wifi-mesh and a room set -wifi, #lora-mesh and a room set -lora. Over the
# chain, each message is one packet (one tied to an interface can't be
# more): a room set -wifi went in batches of up to 1500 bytes, and anything
# over one packet was dropped ("too big for one packet") -- a long line, or
# two lines close together, never reached the other Stump (bench, 7 Dec:
# two of Bavard's long lines lost each way between LaBuche and qwerty).
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import rrc, rrc_mesh, rooms, i18n
rrc.LORA_NONE[0] = False
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


class ChainHubInterface:
    pass


from urns.transport import Transport
import discovery
rrc.reset()
rrc.open_chain_room()
rooms.reset("/tmp/scope_roads_rooms.json")
try:
    import os
    os.remove("/tmp/scope_roads_rooms.json")
except OSError:
    pass

LAPTOP = 'ab' * 16
Transport.path_table[bytes.fromhex(LAPTOP)] = [0, b'', 1, 0, ChainHubInterface(), None, 0]
rrc.mark_stump(LAPTOP)
discovery.heard(LAPTOP, "Laptop", [], {"p": 2, "r": "1.0.0-beta.99", "rs": 1, "np": 1})


class Router:
    peers = {bytes.fromhex(LAPTOP): {"name": "Laptop"}}
    delivery_destination = None

    def send_message(self, dest, text, title="", fields=None, via=None, again=False):
        pass


R = Router()
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(LAPTOP)
check("the chain's Stump is taken in, into #wifi-mesh", p and p["stump"] and p["room"] == "wifi-mesh", p)

check("the built-in rooms keep their reach: #main local, #wifi-mesh wifi, #lora-mesh lora",
      (rooms.scope("main"), rooms.scope("wifi-mesh"), rooms.scope("lora-mesh")) == ("local", "wifi", "lora"))
check("... and nobody changes it", not rooms.set_scope("wifi-mesh", "local") and not rooms.set_scope("main", "wifi")
      and rooms.scope("wifi-mesh") == "wifi")

LONG1 = ("Je le suis, montsir, obliger plus que beaucoup du bon nouvel que montsir m'afoir donné. (Seul, après "
         "avoir ôté sa barbe, et dépouillé l'habit de Flamand qu'il a par-dessus le sien.) Cela ne va pas mal. "
         "Quittons notre ajustement de Flamand, pour songer à d'autres machines;")
LONG2 = "et tâchons de semer tant de soupçons et de divisions entre le beau-père et le gendre, que cela rompe le mariage prétendu."


def sends():
    out = list(rrc_mesh._send_queue)
    del rrc_mesh._send_queue[:]
    return out


def one_packet_on_chain(q, title):
    return q and all(len(x) == 6 and type(x[5]).__name__ == "ChainHubInterface" and x[3] == title
                     and len((x[2] + x[3]).encode()) <= rrc_mesh.RADIO_CHUNK + 40 for x in q)


def carried(q):
    return "\n".join(x[2] for x in q)


# A room set -wifi: two long lines close together (as Bavard posts a long réplique)
check("a room set -wifi", rooms.set_scope("bavard", "wifi") and rooms.scope("bavard") == "wifi")
rrc_mesh._flush_rooms(R, LAPTOP, p)          # its scope told; the room newly shared
sends()
rrc.post("bavard", "Bavard-jg5d", LONG1, bot=True)
rrc.post("bavard", "Bavard-jg5d", LONG2, bot=True)
rrc_mesh._flush_rooms(R, LAPTOP, p)
q = sends()
check("-wifi: every piece is one packet, tied to the chain (it went as one batch of up to 1500 bytes, "
      "and was dropped)", one_packet_on_chain(q, "#bavard"), [(len(x[2].encode()), x[3]) for x in q])
text = carried(q)
check("... all the words get there, each piece filed under its nick",
      "".join(l[len("<Bavard-jg5d> "):] for l in text.split("\n")) == LONG1 + LONG2
      and all(l.startswith("<Bavard-jg5d> ") for l in text.split("\n")), text)

# #wifi-mesh, the same reach: the same road
rrc.touch_user('192.168.4.50', nick='bob', room='wifi-mesh')
rrc.post("wifi-mesh", "bob", LONG1)
rrc.post("wifi-mesh", "bob", LONG2)
rrc_mesh._flush_to_peer(R, LAPTOP, p)
q = [x for x in sends() if x[3] == "#wifi-mesh"]
check("#wifi-mesh takes the same road: one packet each, tied to the chain (a bigger batch went whole by "
      "any route, the radio included)", one_packet_on_chain(q, "#wifi-mesh"), [(len(x[2].encode()), x[3]) for x in q])
check("... all the words", "".join(l[len("<bob> "):] for l in carried(q).split("\n") if l.startswith("<bob> ")) == LONG1 + LONG2)

# A long DM to someone on the other Stump: every piece stays a DM
lines = ["[DM>rod] <ann> " + LONG1, "* bob " + LONG1, "[DM] <ann>: " + LONG1]
pieces = rrc_mesh._radio_pieces(lines)
flat = "\n".join(pieces).split("\n")
check("a long DM cut in pieces: each piece keeps \"[DM>rod] <ann> \" (the second landed in the room for everyone)",
      all(l.startswith("[DM>rod] <ann> ") or l.startswith("* bob ") or l.startswith("[DM] <ann>: ") for l in flat)
      and sum(1 for l in flat if l.startswith("[DM>rod] <ann> ")) > 1, flat)
check("... an action keeps \"* bob \", a DM to the Stump \"[DM] <ann>: \"",
      sum(1 for l in flat if l.startswith("* bob ")) > 1 and sum(1 for l in flat if l.startswith("[DM] <ann>: ")) > 1, flat)
check("... and every piece fits", all(len(x.encode()) <= rrc_mesh.RADIO_CHUNK for x in pieces), [len(x.encode()) for x in pieces])

# A chain Stump whose route goes over a radio for now: its route, the same pieces
Transport.path_table[bytes.fromhex(LAPTOP)] = [0, b'', 1, 0, object(), None, 0]
rrc.post("bavard", "Bavard-jg5d", LONG1, bot=True)
rrc_mesh._flush_rooms(R, LAPTOP, p)
q = [x for x in sends() if x[3] == "#bavard"]
check("-wifi, the route over a radio for now: its route anyway, in one-packet pieces (rather than lose the line)",
      q and all(len(x) == 4 and len((x[2] + x[3]).encode()) <= rrc_mesh.RADIO_CHUNK + 40 for x in q),
      [(len(x), len(x[2].encode())) for x in q])

print('FAILURES:', FAIL)
