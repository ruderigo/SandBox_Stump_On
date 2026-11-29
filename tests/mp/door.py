# The door (urns/interfaces/door.py, 1.0.0-beta.90): Reticulum for the apps
# on this Stump's Wi-Fi, so a FireFly there is reached from the radio at
# once. Who is at the door, for how long, and what the Stump says of it.
import sys, time
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


from urns.interfaces import door
from urns.interfaces.door import DoorInterface, HELLO, KEEP_S, MAX_PEERS, PORT
from urns.transport import Transport


class Sock:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append((bytes(data), addr))

    def settimeout(self, t):
        pass

    def close(self):
        pass


d = DoorInterface({"listen_ip": "127.0.0.1", "listen_port": 14243})
check("the door opens, on its own port by default", d.online and PORT == 4243 and str(d) == "Wi-Fi door", (d.online, str(d)))
d._socket.close()
d._socket = s = Sock()
check("nobody at the door: nothing is sent, and Transport is told so", d.no_peers and d.process_outgoing(b"x" * 20) is False and not s.sent)

A, B = ("192.168.0.50", 50000), ("192.168.0.51", 4243)
check("a Reticulum packet from an app: taken, and the app is at the door", d.accept(b"\x00" * 30, A) is True and "192.168.0.50" in d.peers)
check("it is answered at ITS address on the door's port, whatever port it sent from",
      d.process_outgoing(b"p" * 25) is True and len(s.sent) == 1 and s.sent[0][0] == b"p" * 25, s.sent)
del s.sent[:]

check("a hello is not a Reticulum packet", d.accept(HELLO, B) is False)
check("... it is answered where it came from, and the app is at the door",
      s.sent == [(HELLO + b"ACK", B)] and "192.168.0.51" in d.peers, s.sent)
del s.sent[:]
check("a stray ACK is not answered (no ping-pong)", d.accept(HELLO + b"ACK", B) is False and not s.sent, s.sent)
d.process_outgoing(b"q" * 25)
check("a packet goes to everyone at the door", len(s.sent) == 2, s.sent)
del s.sent[:]

# Quiet: kept KEEP_S after the last thing heard, hello or packet.
d.peers["192.168.0.50"][1] = time.time() - KEEP_S + 30
d.peers["192.168.0.51"][1] = time.time() - KEEP_S - 5
d.process_outgoing(b"r" * 25)
check("an app is kept 10 minutes after the last thing heard from it, then forgotten",
      KEEP_S == 600 and list(d.peers) == ["192.168.0.50"] and len(s.sent) == 1, (list(d.peers), len(s.sent)))
d.accept(HELLO, B)
check("a hello brings it back", "192.168.0.51" in d.peers)
check("who is at the door, newest first", [p["ip"] for p in d.here()] == ["192.168.0.51", "192.168.0.50"], d.here())

# A board's memory: at most MAX_PEERS, the quietest goes.
d.peers.clear()
for n in range(MAX_PEERS):
    d.accept(HELLO, ("10.0.0.%d" % n, 4243))
    d.peers["10.0.0.%d" % n][1] = time.time() - (MAX_PEERS - n)        # 10.0.0.0 is the quietest
d.accept(HELLO, ("10.0.1.1", 4243))
check("one more than it holds: the quietest goes", len(d.peers) == MAX_PEERS and "10.0.0.0" not in d.peers and "10.0.1.1" in d.peers,
      sorted(d.peers))

# What the Stump says: its answer to "STUMP?" names the door while it is up.
import discovery
saved = list(Transport.interfaces)
del Transport.interfaces[:]
check("no door: the Stump's card says nothing of one", "door" not in discovery.card("192.168.0.9"), discovery.card("192.168.0.9"))
Transport.interfaces.append(d)
check("a door: the card gives its port", discovery.card("192.168.0.9").get("door") == 14243, discovery.card("192.168.0.9"))
d.online = False
check("a door that is down isn't offered", "door" not in discovery.card("192.168.0.9"))
del Transport.interfaces[:]
Transport.interfaces.extend(saved)
print('FAILURES:', FAIL)
