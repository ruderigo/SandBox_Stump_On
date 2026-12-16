# The door: Reticulum for the apps on this Stump's Wi-Fi.
#
# A Stump with a radio hears the mesh; a FireFly on the same Wi-Fi (the
# Stump's own, or the home network both are on) could only reach the
# Stump's pages. So a message for that FireFly, sent from the park over
# LoRa, stopped at the Stump: the sender fell back to the propagation node
# and the FireFly collected it at its next sync, up to half an hour later
# (LaBuche and an R36MAX on one home Wi-Fi, Nov 28 2026).
#
# The door is a plain Reticulum UDP link for those apps. This Stump relays
# (transport is on), so an app at the door is reached from the radio in
# seconds, and reaches it.
#
#   - One UDP port (PORT, 4243) on every address of the Stump.
#   - Who is at the door: whoever sent something, from its first packet.
#     An app is sent to at ITS address on PORT, whatever port it sent
#     from -- so a standard Reticulum UDPInterface (listen and forward on
#     PORT) works as it is, with nothing of ours.
#   - An app stays at the door however long it is quiet: a standard
#     Reticulum app sends nothing by itself while it only listens, and a
#     message for it must still reach it. Only when a 17th comes does the
#     quietest go (MAX_PEERS). A packet to an app that left costs one
#     datagram on the Wi-Fi.
#   - The hello (a datagram starting with HELLO; the Stump answers
#     HELLO + b"ACK") is how an app checks the Stump is still there.
#     FireFly says it every 20 s or so. Nobody has to.
#   - No secret: the people on this Wi-Fi already reach the Stump's chat.
#     The chain (chain.py) is another thing: that one links Stumps, and
#     takes a secret.
#   - Not on a computer Stump with local discovery on: Reticulum's
#     AutoInterface already does this there.
#
# The Stump says it has a door in its answer to "STUMP?" (discovery.py):
# "door": 4243.

import time
from .udp import UDPInterface, _resolve_addr
from . import ip_of
from ..log import log, LOG_DEBUG, LOG_NOTICE

PORT = 4243
HELLO = b"STUMPDOOR1"
MAX_PEERS = 16        # a board's memory; the quietest goes when a 17th comes, and only then


class DoorInterface(UDPInterface):
    """Every app on this Stump's Wi-Fi that has sent something."""

    def __init__(self, config):
        config.setdefault("name", "Wi-Fi door")
        config.setdefault("listen_ip", "0.0.0.0")
        config.setdefault("listen_port", PORT)
        config.setdefault("bitrate", 2000000)
        # forward_ip is unused (each app is sent to directly); set so the
        # base class doesn't go looking for a broadcast address.
        config.setdefault("forward_ip", "127.0.0.1")
        super().__init__(config)
        self.peers = {}            # ip -> [addr, last heard]

    @property
    def no_peers(self):
        """Nobody at the door: Transport skips it quietly."""
        return not self.peers

    def _learn(self, ip):
        now = time.time()
        p = self.peers.get(ip)
        if p is None:
            if len(self.peers) >= MAX_PEERS:
                del self.peers[min(self.peers, key=lambda k: self.peers[k][1])]
            log("Door: " + ip + " is at the door", LOG_NOTICE)
            self.peers[ip] = [_resolve_addr(ip, self.listen_port), now]
        else:
            p[1] = now

    def accept(self, data, addr):
        ip = ip_of(addr)
        if ip is None:
            return False
        self._learn(ip)
        if data[:len(HELLO)] == HELLO:
            if data[len(HELLO):len(HELLO) + 3] != b"ACK":
                try:
                    # The answer goes back where the hello came from.
                    self._socket.sendto(HELLO + b"ACK", addr)
                    self._socket.settimeout(0)
                except Exception:
                    pass
            return False           # a hello isn't a Reticulum packet
        return True

    def knock(self, ip):
        """Says hello at another Stump's door, on this door's port: a Stump
        on the same Wi-Fi that discovery's knock found (1.0.0-beta.119). It
        learns this Stump from the hello; this door learns it from its ACK
        (accept), so only a door that answers is kept. Nothing is learned
        here: an address that doesn't answer costs one datagram a round."""
        if not self.online or not self._socket:
            return False
        try:
            self._socket.sendto(HELLO, _resolve_addr(ip, self.listen_port))
            self._socket.settimeout(0)
            return True
        except Exception as e:
            log("Door knock on " + ip + " failed: " + str(e), LOG_DEBUG)
            return False

    def process_outgoing(self, data):
        if not self.online or not self._socket or not self.peers:
            return False
        now = time.time()
        sent = False
        data = self.ifac_sign(data)
        for ip in list(self.peers):
            addr = self.peers[ip][0]
            try:
                self._socket.sendto(data, addr)
                self._socket.settimeout(0)
                sent = True
            except Exception as e:
                log("Door send to " + ip + " failed: " + str(e), LOG_DEBUG)
        if sent:
            self.txb += len(data)
            self.tx += 1
            self._last_activity = now
            if self._first_tx_time == 0:
                self._first_tx_time = now
        return sent

    def here(self):
        """[{"ip", "heard_s"}], newest first: who is at the door."""
        now = time.time()
        return [{"ip": ip, "heard_s": int(now - v[1])}
                for ip, v in sorted(self.peers.items(), key=lambda kv: -kv[1][1])]
