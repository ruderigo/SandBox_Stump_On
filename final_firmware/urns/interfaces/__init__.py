# µReticulum Interface Base Class

try:
    from keepalive import doing as _doing
except ImportError:
    def _doing(label):
        pass
from urns.mem import collect as _gc_collect
import time
from ..log import log, LOG_VERBOSE, LOG_DEBUG, LOG_ERROR

# The announce rate is measured in milliseconds on the ticks counter: a
# board's time.time() counts whole seconds (a burst within one second
# measured 0 announces/s) and its floats are single precision.
_ticks_ms = getattr(time, "ticks_ms", None) or (lambda: int(time.time() * 1000))
_ticks_diff = getattr(time, "ticks_diff", None) or (lambda a, b: a - b)



def _ticks():
    try:
        return time.ticks_ms()
    except AttributeError:
        return int(time.time() * 1000)


_ifac_said = [0]


def slow_ifac(what, t0):
    """A chain secret (IFAC) signs every packet out and checks every one
    in; how long that takes, said when slow (at most once a minute)."""
    try:
        ms = time.ticks_diff(time.ticks_ms(), t0)
    except AttributeError:
        ms = int(time.time() * 1000) - t0
    if ms > 150 and time.time() - _ifac_said[0] > 60:
        _ifac_said[0] = time.time()
        print("[chain secret] %s took %d ms" % (what, ms))


# ── Helpers the interfaces share (kept once here, 1.0.0-beta.113) ──

HDLC_FLAG     = 0x7E
HDLC_ESC      = 0x7D
HDLC_ESC_MASK = 0x20


def hdlc_escape(data):
    """Escape FLAG and ESC bytes in data (HDLC framing, as reference RNS)."""
    out = bytearray()
    for b in data:
        if b == HDLC_FLAG:
            out.append(HDLC_ESC)
            out.append(HDLC_FLAG ^ HDLC_ESC_MASK)
        elif b == HDLC_ESC:
            out.append(HDLC_ESC)
            out.append(HDLC_ESC ^ HDLC_ESC_MASK)
        else:
            out.append(b)
    return bytes(out)


def ip_of(addr):
    """The sender's address as text: a tuple on the ESP32, a raw sockaddr
    (family, port, 4 address bytes) on the Unix port the tests run on."""
    if isinstance(addr, tuple):
        return addr[0]
    try:
        return "%d.%d.%d.%d" % tuple(addr[4:8])
    except Exception:
        return None


class Interface:
    # Interface modes
    MODE_FULL = 0x01
    MODE_POINT_TO_POINT = 0x02
    MODE_ACCESS_POINT = 0x03
    MODE_ROAMING = 0x04
    MODE_BOUNDARY = 0x05
    MODE_GATEWAY = 0x06

    # Pathing affinity (RNS 1.4.1). When the same announce reaches us over two
    # interfaces at the same hop count, the one with higher gravity wins the
    # path. Positive raises affinity, negative lowers it; 0 is neutral.
    DEFAULT_GRAVITY = 0

    def __init__(self, name="Interface"):
        self.name = name
        self.online = False
        self.enabled = True
        self.mode = Interface.MODE_FULL
        self.gravity = Interface.DEFAULT_GRAVITY
        self.bitrate = 0
        self.mtu = 500
        # Directed-routing attributes (used by Transport relay forwarding).
        # HW_MTU = largest single RNS packet this interface can carry on the
        # wire; used for link-MTU clamping at transit. OUT/IN gate egress/ingress.
        # Guard so a subclass class-attribute default (e.g. TCP's 16384) wins.
        if not hasattr(self, "HW_MTU"):
            self.HW_MTU = 500
        self.OUT = True
        self.IN = True
        # False on radio interfaces (LoRa, an RNode over serial or Wi-Fi):
        # Transport then caps how much file-transfer data it relays onto
        # them (Transport.BULK_*), so big transfers between Stumps chained
        # over Wi-Fi never spill onto the shared radio channel.
        self.bulk_ok = True

        # Statistics
        self.rxb = 0
        self.txb = 0
        self.rx = 0
        self.tx = 0

        # Signal info
        self.rssi = None
        self.snr = None

        self._last_activity = 0

        # IFAC (Interface Access Code) — set up via setup_ifac()
        self.ifac_signing_key = None
        self.ifac_key = None
        self.ifac_size = 0

        # Ingress announce control (reference RNS; 1.0.0-beta.146): see
        # should_ingress_limit() and const.IC_*. On the radio only (Rodrigo,
        # 23 Dec): there anyone with a radio can flood. Elsewhere a Stump
        # announcing its destinations together at boot (0.2 s apart: a
        # burst) had them held over 6 minutes by the Stump it meets.
        # Radio interfaces turn it on (wifi_serial, lora, e32).
        self.created = time.time()
        self.ingress_control = False
        self.ic_burst_active = False
        self.ic_burst_activated = 0
        self.ic_held_release = 0
        self.held_announces = {}
        self.ia_freq = []

    # -- ingress announce control (reference RNS Interface) ---------------
    def age(self):
        return time.time() - self.created

    def received_announce(self):
        from .. import const
        self.ia_freq.append(_ticks_ms())
        if len(self.ia_freq) > const.IA_FREQ_SAMPLES:
            self.ia_freq.pop(0)

    def incoming_announce_frequency(self):
        """Announces per second, over the last IA_FREQ_SAMPLES and until now."""
        q = self.ia_freq
        if len(q) < 2:
            return 0
        ms = _ticks_diff(_ticks_ms(), q[0])           # the samples' span, until now
        return len(q) * 1000.0 / max(ms, 1)

    def should_ingress_limit(self):
        """In a burst of incoming announces: hold those for unknown destinations."""
        if not self.ingress_control:
            return False
        from .. import const
        threshold = const.IC_BURST_FREQ_NEW if self.age() < const.IC_NEW_TIME else const.IC_BURST_FREQ
        freq = self.incoming_announce_frequency()
        now = time.time()
        if self.ic_burst_active:
            if freq < threshold and now > self.ic_burst_activated + const.IC_BURST_HOLD:
                self.ic_burst_active = False
                self.ic_held_release = now + const.IC_BURST_PENALTY
            return True
        if freq > threshold:
            self.ic_burst_active = True
            self.ic_burst_activated = now
            return True
        return False

    def hold_announce(self, packet):
        """Kept for later: a newer one for the same destination replaces it;
        full, a new destination's is dropped (reference)."""
        from .. import const
        d = packet.destination_hash
        if d in self.held_announces or len(self.held_announces) < const.MAX_HELD_ANNOUNCES:
            self.held_announces[d] = packet

    def release_held_announce(self):
        """The held announce to let in now (the fewest hops), or None: still
        in a burst, its penalty not over, or announces still coming fast."""
        if not self.held_announces or self.should_ingress_limit():
            return None
        from .. import const
        now = time.time()
        if now < self.ic_held_release:
            return None
        threshold = const.IC_BURST_FREQ_NEW if self.age() < const.IC_NEW_TIME else const.IC_BURST_FREQ
        if self.incoming_announce_frequency() >= threshold:
            return None
        d = min(self.held_announces, key=lambda k: self.held_announces[k].hops)
        self.ic_held_release = now + const.IC_HELD_RELEASE_INTERVAL
        return self.held_announces.pop(d)

    def setup_ifac(self, config):
        """Derive IFAC keys from network_name/passphrase in config."""
        from .. import const
        network_name = config.get("networkname")
        passphrase = config.get("passphrase")
        if network_name is None and passphrase is None:
            return

        from ..crypto.hashes import sha256
        from ..crypto.hkdf import hkdf
        from ..crypto import Ed25519PrivateKey
        import gc

        ifac_origin = b""
        if network_name:
            ifac_origin += sha256(network_name.encode("utf-8"))
        if passphrase:
            ifac_origin += sha256(passphrase.encode("utf-8"))

        ifac_origin_hash = sha256(ifac_origin)
        self.ifac_key = hkdf(
            length=64,
            derive_from=ifac_origin_hash,
            salt=const.IFAC_SALT,
        )
        self.ifac_size = config.get("ifac_size", const.IFAC_DEFAULT_SIZE)
        _gc_collect()

        # Only need Ed25519 signing key (second 32 bytes of ifac_key)
        self.ifac_signing_key = Ed25519PrivateKey.from_private_bytes(self.ifac_key[32:])
        _gc_collect()

        log("IFAC enabled on " + self.name + " (size=" + str(self.ifac_size) + ")", LOG_DEBUG)

    def process_incoming(self, data):
        """Called when data arrives on this interface"""
        self.rxb += len(data)
        self.rx += 1
        self._last_activity = time.time()

        from ..transport import Transport
        _doing("a packet from " + self.name)
        Transport.inbound(data, self)

    def ifac_sign(self, data):
        """Apply IFAC signing + masking if configured. Called by subclass process_outgoing."""
        if self.ifac_signing_key is None:
            return data

        import gc
        from ..crypto.hkdf import hkdf

        t0 = _ticks()
        ifac = self.ifac_signing_key.sign(data)[-self.ifac_size:]
        _gc_collect()

        mask = hkdf(length=len(data) + self.ifac_size,
                     derive_from=ifac, salt=self.ifac_key)

        new_raw = bytearray(len(data) + self.ifac_size)
        new_raw[0] = data[0] | 0x80
        new_raw[1] = data[1]
        new_raw[2:2 + self.ifac_size] = ifac
        new_raw[2 + self.ifac_size:] = data[2:]

        isz = self.ifac_size
        new_raw[0] = (new_raw[0] ^ mask[0]) | 0x80
        new_raw[1] = new_raw[1] ^ mask[1]
        for i in range(2 + isz, len(new_raw)):
            new_raw[i] = new_raw[i] ^ mask[i]

        _gc_collect()
        slow_ifac("signing a packet for " + self.name, t0)
        log("IFAC signed " + str(len(new_raw)) + "B on " + self.name, LOG_DEBUG)
        return bytes(new_raw)

    def process_outgoing(self, data):
        """Send data out through this interface. Override in subclass."""
        raise NotImplementedError

    def close(self):
        """Shutdown the interface"""
        self.online = False
        self.enabled = False

    def __str__(self):
        return self.name
