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

# The seam on the hello between Stumps (1.0.0-beta.124 + M1.6, plugins.Api
# .hello): a pack sets prove() -> bytes and check(ip, proof) -> bool. With
# a prove set, a Stump's knock and its answer to a Stump's knock carry
# STUMP_MARK + the proof; an app's plain hello stays as it was. A Stump
# whose marked hello fails check is refused at this door: not learned, its
# packets dropped, until it passes. No pack: no mark, nothing changes. A
# Stump from before the seam says a plain hello, so it's taken as an app
# (Rodrigo, 18 Dec: backward compatible, the new feature once it's updated).
STUMP_MARK = b"S"
PROOF_MAX = 64
SEAMS = {"prove": None, "check": None}


def _proof():
    """STUMP_MARK + the pack's proof, or b"" with no pack."""
    fn = SEAMS["prove"]
    if fn is None:
        return b""
    try:
        p = fn() or b""
        if isinstance(p, str):
            p = p.encode()
        return STUMP_MARK + bytes(p)[:PROOF_MAX]
    except Exception as e:
        log("Door: the pack's proof failed: " + str(e), LOG_NOTICE)
        return STUMP_MARK


def _passes(ip, proof):
    """The pack's check on a Stump's proof; True with no pack."""
    fn = SEAMS["check"]
    if fn is None:
        return True
    try:
        return bool(fn(ip, bytes(proof)))
    except Exception as e:
        log("Door: the pack's check failed: " + str(e), LOG_NOTICE)
        return False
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
        self.refused = {}          # ip -> when: Stumps the pack's check refused (M1.6)
        self.met = {}              # ip -> last ACK to a knock: only a Stump is knocked on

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
            try:
                import discovery
                discovery.look_soon()
            except Exception:
                pass
            self.peers[ip] = [_resolve_addr(ip, self.listen_port), now]
        else:
            p[1] = now

    def _met(self, ip):
        """A Stump answered this one's knock. The first time, or back after a
        while: introduce this Stump on this road now (1.0.0-beta.152). The
        introduction made at the start left before anyone was at the door,
        and the next came half an hour later: meanwhile each listed the
        other as a person."""
        now = time.time()
        last = self.met.get(ip)
        if last is None and len(self.met) >= MAX_PEERS:
            del self.met[min(self.met, key=self.met.get)]
        self.met[ip] = now
        if last is None or now < last or now - last > ROAD_QUIET_S:
            try:
                import chain
                chain.road_event(self)
            except Exception as e:
                log("Door: introduction to " + ip + ": " + str(e), LOG_DEBUG)

    def _refuse(self, ip):
        """A Stump whose marked hello failed the pack's check (M1.6)."""
        if ip not in self.refused:
            log("Door: " + ip + " refused (the pack's check)", LOG_NOTICE)
        self.refused[ip] = time.time()
        self.peers.pop(ip, None)

    def _stump_hello(self, ip, rest):
        """rest: what follows HELLO (or HELLO+ACK). A marked one goes
        through the pack's check; True if this Stump may be learned."""
        if rest[:1] != STUMP_MARK:
            return True                    # an app's hello, or a Stump from before the seam
        if not _passes(ip, rest[1:]):
            self._refuse(ip)
            return False
        self.refused.pop(ip, None)
        return True

    def accept(self, data, addr):
        ip = ip_of(addr)
        if ip is None:
            return False
        if data[:len(HELLO)] == HELLO:
            rest = data[len(HELLO):]
            if rest[:3] == b"ACK":
                if self._stump_hello(ip, rest[3:]):
                    self._learn(ip)
                    self._met(ip)
            elif self._stump_hello(ip, rest):
                self._learn(ip)
                try:
                    # The answer goes back where the hello came from; to a
                    # Stump's marked hello, with this Stump's proof.
                    self._socket.sendto(HELLO + b"ACK" + (_proof() if rest[:1] == STUMP_MARK else b""), addr)
                    self._socket.settimeout(0)
                except Exception:
                    pass
            return False           # a hello isn't a Reticulum packet
        if ip in self.refused:
            return False           # refused by the pack's check, until it passes
        self._learn(ip)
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
            self._socket.sendto(HELLO + _proof(), _resolve_addr(ip, self.listen_port))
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


# How long a Stump on the road stays without answering: three knock rounds
# (discovery.KNOCK_EVERY_S is 60 s). Each round's ACK keeps it.
ROAD_QUIET_S = 180


class StumpRoadInterface(DoorInterface):
    """A computer's road to the boards on its Wi-Fi (1.0.0-beta.124, M1.5).

    A computer Stump reaches apps over AutoInterface and has no door; a
    board can't do AutoInterface (no IPv6). This interface, on the door's
    port, knocks on the boards' doors (discovery.knock_loop) and talks only
    with the Stumps that answered: a hello's ACK puts one on the road,
    nothing else does. It isn't shown in this Stump's STUMP? card, so apps
    keep AutoInterface alone: one road per app. A board that stops
    answering for ROAD_QUIET_S is dropped, and taken back when it answers
    again, at its new address if it changed. One interface for every board:
    a board's door always answers on this port, so there can be only one."""

    def __init__(self, config):
        config.setdefault("name", "Stumps on this Wi-Fi")
        super().__init__(config)

    def accept(self, data, addr):
        ip = ip_of(addr)
        if ip is None:
            return False
        if data[:len(HELLO)] == HELLO:
            rest = data[len(HELLO):]
            if rest[:3] == b"ACK" and self._stump_hello(ip, rest[3:]):
                self._learn(ip)        # a Stump that answered our knock
                self._met(ip)
            return False               # a hello isn't a Reticulum packet
        if ip not in self.peers:
            return False               # only the Stumps on the road
        self.peers[ip][1] = time.time()
        return True

    def forget_quiet(self, now=None):
        """Drops the Stumps that haven't answered for ROAD_QUIET_S; the
        addresses dropped."""
        now = time.time() if now is None else now
        gone = [ip for ip, v in self.peers.items() if now - v[1] > ROAD_QUIET_S]
        for ip in gone:
            del self.peers[ip]
            self.met.pop(ip, None)
            log("Road: " + ip + " stopped answering", LOG_NOTICE)
        return gone
