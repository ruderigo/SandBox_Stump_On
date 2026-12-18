# M1.6 (1.0.0-beta.125, Plugin API 5): seams between Stumps for packs.
# A test pack sets a code on the hello (the road between Stumps), chooses
# which Stumps to knock on, and stops #wifi-mesh from opening by itself.
# Apps and Stumps from before the seam: a plain hello, taken as apps.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


try:
    import ujson as json
except ImportError:
    import json
import uasyncio as asyncio
import plugins, rrc, rrc_mesh, discovery
from urns.interfaces import door as doormod
from urns.interfaces.door import DoorInterface, StumpRoadInterface, HELLO


class Sock:
    def __init__(self, replies=()):
        self.sent = []
        self.replies = list(replies)

    def sendto(self, data, addr):
        self.sent.append((bytes(data), addr))

    def recvfrom(self, n):
        if not self.replies:
            raise OSError(11)
        return self.replies.pop(0)

    def settimeout(self, t):
        pass

    def close(self):
        pass


def new_door(cls=DoorInterface):
    d = cls({"listen_ip": "127.0.0.1", "listen_port": 14243})
    d._socket.close()
    d._socket = Sock()
    return d


# No pack: nothing changes
d = new_door()
d.knock("192.168.0.10")
check("no pack: a knock is the plain hello, as before", d._socket.sent[-1][0] == HELLO, d._socket.sent)
d.accept(HELLO + b"Sanything", ("192.168.0.10", 14243))
check("... and any Stump's hello is taken", "192.168.0.10" in d.peers)

# A test pack
CODE = b"tribe-1234"
api = plugins.Api("tribetest")
api.hello(lambda: CODE, lambda ip, proof: proof == CODE)
try:
    plugins.Api("other").hello(lambda: b"", lambda i, p: True)
    check("a second pack can't take the hello", False)
except ValueError:
    check("a second pack can't take the hello", True)

d = new_door()
d.knock("192.168.0.11")
check("with the pack: a knock carries the Stump mark and the code", d._socket.sent[-1][0] == HELLO + b"S" + CODE, d._socket.sent)
d.accept(HELLO + b"S" + CODE, ("192.168.0.11", 14243))
check("a Stump with the code is taken at the door", "192.168.0.11" in d.peers)
check("... and answered with this Stump's code", d._socket.sent[-1][0] == HELLO + b"ACK" + b"S" + CODE, d._socket.sent[-1])
n = len(d._socket.sent)
d.accept(HELLO + b"Swrong", ("192.168.0.12", 14243))
check("a Stump with a wrong code isn't taken, nor answered", "192.168.0.12" not in d.peers and len(d._socket.sent) == n
      and "192.168.0.12" in d.refused, (list(d.peers), d._socket.sent[n:]))
check("... its packets are dropped", d.accept(b"reticulum packet", ("192.168.0.12", 14243)) is False and "192.168.0.12" not in d.peers)
d.accept(HELLO + b"S" + CODE, ("192.168.0.12", 14243))
check("... until it shows the code", "192.168.0.12" in d.peers and "192.168.0.12" not in d.refused)
d.accept(HELLO + b"ACK" + b"Swrong", ("192.168.0.13", 14243))
check("an answer to our knock with a wrong code: not taken", "192.168.0.13" not in d.peers and "192.168.0.13" in d.refused)
d.accept(HELLO, ("192.168.0.20", 14243))
check("an app's plain hello: taken, as before", "192.168.0.20" in d.peers and d._socket.sent[-1][0] == HELLO + b"ACK", d._socket.sent[-1])
d.accept(HELLO + b"ACK", ("192.168.0.21", 14243))
check("a Stump from before the seam (plain ACK): taken, as an app (backward compatible)", "192.168.0.21" in d.peers)

r = new_door(StumpRoadInterface)
r.accept(HELLO + b"ACK" + b"Swrong", ("192.168.0.30", 14243))
r.accept(HELLO + b"ACK" + b"S" + CODE, ("192.168.0.31", 14243))
check("a computer's road: the board with the code on the road, the wrong one not",
      "192.168.0.31" in r.peers and "192.168.0.30" not in r.peers, list(r.peers))

# Which Stumps to knock on
api.knock_filter(lambda card: card.get("name") != "Outsider")
q = Sock([(json.dumps({"stump": 1, "name": "LaBuche", "door": 14243}).encode(), ("192.168.0.11", discovery.PORT)),
          (json.dumps({"stump": 1, "name": "Outsider", "door": 14243}).encode(), ("192.168.0.40", discovery.PORT))])
out = asyncio.run(discovery.knock_round(new_door(), "192.168.0.10", sock=q, wait_s=0.5))
check("the knock filter: the pack's choice of Stumps", out == ["192.168.0.11"], out)

# The rooms that open by themselves
rrc.reset()
api.auto_open(lambda room: room != rrc.CHAIN_ROOM)


def _door_class():
    class DoorInterface:            # the type name rrc_mesh reads, without a socket
        pass
    return DoorInterface


DoorIface = _door_class()
from urns.transport import Transport
QW = 'cd' * 16
Transport.path_table[bytes.fromhex(QW)] = [0, b'', 1, 0, DoorIface(), None, 0]
Transport.reachable_destinations[bytes.fromhex(QW)] = 0
rrc.mark_stump(QW)
discovery.heard(QW, "qwerty", [], {"p": 2, "r": "1.0.0-beta.125", "rs": 1})


class Router:
    peers = {bytes.fromhex(QW): {"name": "qwerty"}}
    delivery_destination = None

    def send_message(self, *a, **k):
        pass


rrc_mesh._take_in_chain_stumps(Router())
check("the pack stops #wifi-mesh from opening by itself", not rrc.room_exists(rrc.CHAIN_ROOM), rrc.room_names())
api.auto_open(lambda room: room != rrc.MESH_ROOM)
rrc.LORA_NONE[0] = lambda: False
rrc_mesh._take_in_chain_stumps(Router())
check("... and with #wifi-mesh allowed, it opens; #lora-mesh, refused, isn't listed",
      rrc.room_exists(rrc.CHAIN_ROOM) and rrc.MESH_ROOM not in rrc.room_names(), rrc.room_names())
print('FAILURES:', FAIL)
