# M1.5 (1.0.0-beta.124): a computer and a board on the same Wi-Fi. The
# computer has AutoInterface and no door; its road to the boards
# (StumpRoadInterface) knocks on their doors and talks only with the
# Stumps that answered. Not shown in its STUMP? card. A board that stops
# answering is dropped, and taken back when it answers again.
import sys, time
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


try:
    import ujson as json
except ImportError:
    import json
import uasyncio as asyncio
import discovery
from urns.interfaces import door as doormod
from urns.interfaces.door import StumpRoadInterface, HELLO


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


def card(name, door=14243):
    c = {"stump": 1, "name": name, "lxmf": "ab" * 16, "release": "1.0.0-beta.124"}
    if door:
        c["door"] = door
    return json.dumps(c).encode()


r = StumpRoadInterface({"listen_ip": "127.0.0.1", "listen_port": 14243})
r._socket.close()
r._socket = rs = Sock()
MAC = "192.168.0.189"

q = Sock([(card("LaBuche"), ("192.168.0.11", discovery.PORT)),
          (card("qwerty"), ("192.168.0.10", discovery.PORT)),
          (card("another Mac", door=None), ("192.168.0.50", discovery.PORT))])
out = asyncio.run(discovery.knock_round(r, MAC, sock=q, wait_s=0.5))
check("the computer knocks on the boards' doors (not on a Stump with no door)", out == ["192.168.0.11", "192.168.0.10"], out)
check("... nobody on the road until one answers", not r.peers, list(r.peers))

check("an app sending to this port: not taken (apps keep AutoInterface)",
      r.accept(b"reticulum packet", ("192.168.0.77", 14243)) is False and "192.168.0.77" not in r.peers)
check("... nor a hello from someone (the computer isn't a door)",
      r.accept(HELLO, ("192.168.0.77", 14243)) is False and "192.168.0.77" not in r.peers and not rs.sent[2:], rs.sent[2:])
check("a board's ACK puts it on the road", r.accept(HELLO + b"ACK", ("192.168.0.11", 14243)) is False and "192.168.0.11" in r.peers)
check("... its Reticulum packets are taken", r.accept(b"reticulum packet", ("192.168.0.11", 14243)) is True)
del rs.sent[:]
r.process_outgoing(b"p" * 30)
check("... and the computer's go to it only", [a for d, a in rs.sent] and all(d == b"p" * 30 for d, a in rs.sent) and len(rs.sent) == 1, rs.sent)

now = time.time()
r.peers["192.168.0.11"][1] = now - doormod.ROAD_QUIET_S - 1
check("a board quiet past three rounds is dropped", r.forget_quiet(now) == ["192.168.0.11"] and not r.peers, list(r.peers))
r.accept(HELLO + b"ACK", ("192.168.0.12", 14243))
check("... and taken back when it answers again, at its new address", "192.168.0.12" in r.peers, list(r.peers))

check("not shown in the computer's STUMP? card (only a board's door is)", not discovery.door_port(), discovery.door_port())
print('FAILURES:', FAIL)
