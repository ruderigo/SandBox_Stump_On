# Knocking on the doors on this Wi-Fi (discovery.knock_round, door.knock;
# 1.0.0-beta.119): two boards on the same home Wi-Fi meet with no chain.
# Who is knocked on, who isn't, and what each door learns.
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
from urns.interfaces.door import DoorInterface, HELLO, PORT


class Sock:
    """A socket that records what's sent and hands out queued datagrams."""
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


def card(name, door=14243, stump=1):   # the test door's port
    c = {"stump": stump, "name": name, "lxmf": "ab" * 16, "release": "1.0.0-beta.119"}
    if door:
        c["door"] = door
    return json.dumps(c).encode()


def ip_sent(sent):
    from urns.interfaces import ip_of
    return [ip_of(a) for d, a in sent if d == HELLO]


d = DoorInterface({"listen_ip": "127.0.0.1", "listen_port": 14243})
d._socket.close()
d._socket = ds = Sock()

# ── the door's knock ───────────────────────────────────────────────────
check("a knock is a hello sent to the other Stump's door", d.knock("192.168.0.11") is True and ds.sent and ds.sent[0][0] == HELLO, ds.sent)
check("... and nobody is at this door yet (only an answer counts)", not d.peers, list(d.peers))
d.accept(HELLO + b"ACK", ("192.168.0.11", 14243))
check("its ACK: the other Stump is at this door now, and the ACK isn't answered",
      "192.168.0.11" in d.peers and len(ds.sent) == 1, (list(d.peers), ds.sent))
d.process_outgoing(b"p" * 30)
check("Reticulum packets then go to it", len(ds.sent) == 2 and ds.sent[1][0] == b"p" * 30, ds.sent)
d.peers.clear()
del ds.sent[:]
d.online = False
check("a door that is down doesn't knock", d.knock("192.168.0.11") is False and not ds.sent)
d.online = True

# ── one round: who is knocked on ───────────────────────────────────────
ME = "192.168.0.10"
replies = [
    (card("LaBuche"), ("192.168.0.11", discovery.PORT)),            # a Stump with a door: knocked on
    (card("me"), (ME, discovery.PORT)),                              # this Stump hearing its own question
    (card("elsewhere"), ("10.0.0.5", discovery.PORT)),               # another network
    (card("macOS", door=None), ("192.168.0.189", discovery.PORT)),   # a computer Stump: no door
    (card("odd", door=5000), ("192.168.0.12", discovery.PORT)),      # a door on another port
    (b"not json", ("192.168.0.13", discovery.PORT)),
    (card("x", stump=2), ("192.168.0.14", discovery.PORT)),          # not a Stump's card
    (card("LaBuche"), ("192.168.0.11", discovery.PORT)),             # the same one twice: knocked on once
    (card("qwerty"), ("192.168.0.20", discovery.PORT)),              # another Stump with a door
]
q = Sock(replies)
out = asyncio.run(discovery.knock_round(d, ME, sock=q, wait_s=0.5))
asked = [dd for dd, a in q.sent]
check("the question goes out as a broadcast and to the subnet", asked == [discovery.QUERY, discovery.QUERY], q.sent)
check("knocked on the two Stumps with a door on this network, once each", out == ["192.168.0.11", "192.168.0.20"], out)
check("... and nothing else: not itself, another network, no door, another port, a bad answer",
      ip_sent(ds.sent) == ["192.168.0.11", "192.168.0.20"], ip_sent(ds.sent))
k = discovery.knocked()
check("the Stumps knocked on are listed, with their names", sorted(x["name"] for x in k) == ["LaBuche", "qwerty"] and k[0]["heard_s"] >= 0, k)
check("a computer Stump (no door, it knocks on ours) is a Stump all the same (beta.126)",
      discovery.is_stump("192.168.0.189") and discovery.is_stump("192.168.0.11"), discovery._stumps)
check("... and what isn't a Stump's card, or is on another network, isn't",
      not discovery.is_stump("192.168.0.13") and not discovery.is_stump("192.168.0.14")
      and not discovery.is_stump("10.0.0.5") and not discovery.is_stump(ME), discovery._stumps)

# ── when a Stump knocks at all ─────────────────────────────────────────
import config
saved = getattr(config, "DOOR_KNOCK", None)
config.CHAIN_ENABLED = False
config.DOOR_KNOCK = True
check("a Stump in no chain knocks", discovery.knock_wanted() is True)
config.CHAIN_ENABLED = True
check("a Stump in a chain doesn't (its Stumps link over the chain)", discovery.knock_wanted() is False)
config.CHAIN_ENABLED = False
config.DOOR_KNOCK = False
check("DOOR_KNOCK = False turns it off", discovery.knock_wanted() is False)
config.DOOR_KNOCK = True
print('FAILURES:', FAIL)
