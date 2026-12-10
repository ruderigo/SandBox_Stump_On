# No time crosses the chain (1.0.0-beta.109). Beta.105 to beta.108 let a
# sibling with the real time send it, signed with the chain secret; it's
# gone: the Stump's time doesn't matter, and a cloned Stump carrying the
# secret could have pushed its time to all its siblings. An older sibling's
# time message is still dropped quietly (its first byte carries Reticulum's
# access-code flag).
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


from urns.transport import Transport
import urns.interfaces.chain as chain
from urns.interfaces.chain import ChainHubInterface, ChainUplinkInterface, HELLO_MAGIC, _hello_tag, _ack_tag

SECRET = "s3cret"
S = SECRET.encode()
HUB_IP, KID = "192.168.4.1", "192.168.4.23"


class Sock:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append((bytes(data), addr))

    def settimeout(self, t):
        pass


hub = ChainHubInterface({"listen_ip": HUB_IP, "listen_port": 4242, "secret": SECRET})
hub._socket = Sock()
hub.accept(HELLO_MAGIC + _hello_tag(S, KID, HUB_IP), (KID, 5555))
check("a good hello: only the answer (no time after it)", len(hub._socket.sent) == 1
      and hub._socket.sent[0][0][:len(HELLO_MAGIC) + 3] == HELLO_MAGIC + b"ACK", hub._socket.sent)

up = ChainUplinkInterface({"listen_ip": KID, "listen_port": 0, "forward_ip": HUB_IP, "forward_port": 4242, "secret": SECRET})
up._socket = Sock()
up.accept(HELLO_MAGIC + b"ACK" + _ack_tag(S, KID, HUB_IP), (HUB_IP, 4242))
up._socket = Sock()
up.hello()
check("the Stump below: a hello only, even once the one above proved the secret", len(up._socket.sent) == 1, up._socket.sent)

check("no time code left in the chain", not hasattr(chain, "TIME_MAGIC") and not hasattr(chain, "_take_time")
      and not hasattr(Transport, "take_sibling_time"))

old = b"\xffSTUMPTIME1" + (1796838000).to_bytes(8, "big") + b"\x00" * 16


class Plain:
    ifac_signing_key = None


before = Transport.clock_unix()
check("a time message from a beta.105-108 sibling: dropped by Reticulum (the access-code flag), the clock untouched",
      Transport._ifac_validate(old, Plain()) is None and Transport.clock_unix() - before < 5)
print('FAILURES:', FAIL)
