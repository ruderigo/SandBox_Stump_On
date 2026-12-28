# Who's writing, after a restart (1.0.0-beta.159). A board keeps its routes,
# not its known keys: it had the way to a phone and not its key, dropped every
# answer to it, and called it "mesh-98cd", for good (Rodrigo's bench, 27 Dec).
# Both are in the signed announce kept with the route.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady, time
import rrc, rrc_mesh, letters, i18n
from urns import const, umsgpack
from urns.log import LOG_NONE, set_loglevel
from urns.transport import Transport
from urns.identity import Identity
from urns.destination import Destination
from urns.interfaces import Interface
from urns.packet import Packet
from urns.lxmf import LXMessage, LXMRouter
set_loglevel(LOG_NONE)
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:600]))
    if not c:
        FAIL.append(n)


# The test build has no AES: a stand-in that changes nothing. The real seal
# is tested in a browser (pc_lora_sealed) and in node (tests/e2e).
import urns.crypto.aes as _aes


class _NoAES:
    def __init__(self, *a):
        pass

    def encrypt(self, d):
        return bytes(d)

    decrypt = encrypt


_aes._aes_impl = _NoAES

SKIP = [0]
_ms = steady.ms
steady.ms = lambda: _ms() + SKIP[0] * 1000


class Air(Interface):
    def __init__(self, name):
        super().__init__(name)
        self.online = True
        self.sent = []

    def process_outgoing(self, raw):
        self.sent.append(bytes(raw))
        return True


Transport.identity = Identity()
Transport.transport_enabled = True
Transport.announce_inline = True
AIR, WIFI = Air("Heltec"), Air("Door")
Transport.interfaces[:] = [AIR, WIFI]
rrc.NODE_IDENTITY[0] = Transport.identity
R = LXMRouter(Transport.identity)
R.register_delivery_identity(Transport.identity, "LaBuche")
rrc_mesh.install_announce_handler(R)
A = 'v' + 'a' * 20
i18n.set_lang(A, 'en')


def web(path, body='', who=A, method=None):
    s, ct, b = req(path, body=body.encode(), headers=('Cookie: stump_v=' + who + '; stump_in=' + who,), method=method)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, b


def ann_of(ident, name, t=None):
    """What the browser signs (web/e2e.js announce)."""
    pub, addr = ident.get_public_key(), rrc._lxmf_address(ident.get_public_key())
    t = int(time.time()) if t is None else t
    rnd = os.urandom(5) + t.to_bytes(5, "big")
    app = umsgpack.packb([name.encode(), None, []])
    return addr, pub + rrc._LXMF_NAME + rnd + ident.sign(addr + pub + rrc._LXMF_NAME + rnd + app) + app


def put_announce(addr, data, iface):
    p = Packet(letters._Raw(addr), data, const.PKT_ANNOUNCE, context_flag=const.FLAG_UNSET)
    p.pack()
    Transport.inbound(bytes(p.raw), iface)


def seal(frm, to_pub, text):
    """A DM as the browser seals it: its address, then what one packet carries."""
    to = Identity(create_keys=False)
    to.load_public_key(to_pub)
    d, s = rrc._lxmf_address(to_pub), rrc._lxmf_address(frm.get_public_key())
    payload = umsgpack.packb([float(int(time.time())), b"", text.encode(), {}])
    hashed = d + s + payload
    return d + to.encrypt(s + frm.sign(hashed + Identity.full_hash(hashed)) + payload)


def b64(raw):
    return rrc.SEALED_PREFIX + rrc._b64(data=raw)


def go():
    asyncio.run(letters.run())


def flush():
    for h, r in list(rrc_mesh._reach.items()):
        if h not in rrc_mesh._peers:
            rrc_mesh._deliver_reach_dms(R, h, r)
    for h, p in list(rrc_mesh._peers.items()):
        rrc_mesh._flush_to_peer(R, h, p)
    go()


def out(kind):
    """The packets of a kind on the radio since last asked."""
    got = []
    for raw in AIR.sent:
        p = Packet(None, raw)
        p.unpack()
        if p.packet_type == kind:
            got.append(p)
    return got


letters.INTRO_GAP_S = 0

from urns.packet import Packet as _P
P, STUMP, BAD, LATE = Identity(), Identity(), Identity(), Identity()


class M:
    timestamp, fields, receiving_interface = 0, {}, WIFI

    def __init__(self, src, ok=True, text="/names"):
        self.source_hash, self.signature_validated, self.text = src, ok, text

    def content_as_string(self):
        return self.text

    def title_as_string(self):
        return ""


def restart():
    Transport.save_path_table("pt.json")
    Transport.path_table.clear(), Transport.packet_cache.clear(), Identity.known_destinations.clear()
    R.peers.clear(), rrc_mesh._reach.clear(), rrc_mesh._peers.clear(), rrc_mesh._was.clear()
    rrc._reachable.clear(), rrc._stumps.clear()
    for u in [u for u in rrc._users if rrc._is_lxmf(u)]:
        rrc._users.pop(u)
    Transport.load_path_table("pt.json")


ADDR, ANN = ann_of(P, "FireFlyAndroid")
put_announce(ADDR, ANN, WIFI)
_s = LXMRouter(STUMP)
_s.register_delivery_identity(STUMP, "Voisine")
_s.is_stump = True
SADDR = rrc._lxmf_address(STUMP.get_public_key())
_app = _s._get_announce_app_data()
Transport.destinations[:] = [d for d in Transport.destinations if d.hash != SADDR]      # (another Stump's, not ours)
_rnd = os.urandom(5) + int(time.time()).to_bytes(5, "big")
_pub = STUMP.get_public_key()
put_announce(SADDR, _pub + rrc._LXMF_NAME + _rnd + STUMP.sign(SADDR + _pub + rrc._LXMF_NAME + _rnd + _app) + _app, WIFI)
BADDR, BANN = ann_of(BAD, "Menteur")
put_announce(BADDR, BANN, WIFI)
check("heard: a phone, and a Stump that isn't in the list of people", "FireFlyAndroid" in rrc.reachable_nicks() and rrc.is_stump(SADDR.hex()), rrc.reachable_nicks())
# One kept announce changed on the card: its signature no longer fits
e = Transport.path_table[BADDR]
raw = bytearray(Transport.get_cached(e[const.IDX_PT_ANNOUNCE]))
raw[-6] ^= 1
Transport.packet_cache[e[const.IDX_PT_ANNOUNCE]] = bytes(raw)

restart()
check("restarted: the way to the phone is kept", Transport.has_path(ADDR))
WIFI.sent.clear()
m = R.send_message(ADDR, "[DM] you: hi")
check("... an answer leaves, before it announces again", m is not None and len(WIFI.sent) == 1, (m, len(WIFI.sent)))
rrc_mesh.on_message(R, M(ADDR))
check("... its message comes under its name", rrc.nick_of(ADDR.hex()) == "FireFlyAndroid", rrc.nick_of(ADDR.hex()))
rrc_mesh.on_message(R, M(SADDR, text="<bavard> salut"))
check("a Stump that writes first: a Stump, by its name", rrc.is_stump(SADDR.hex()) and rrc.nick_of(SADDR.hex()) == "Voisine", rrc.nick_of(SADDR.hex()))
check("a kept announce whose signature doesn't fit: not believed, and not tried again", Identity.recall(BADDR) is None
      and Identity.recall_app_data(BADDR) is None and BADDR in Identity._route_bad)

# In before its name was known, then named
LADDR, LANN = ann_of(LATE, "Tardif")
h = LADDR.hex()
rrc_mesh.on_message(R, M(LADDR, ok=False))
SKIP[0] += rrc_mesh.WAIT_S + 1
rrc_mesh._let_in(steady.s())
rrc_mesh.on_message(R, M(LADDR))
old = rrc.nick_of(h)
check("never announced: in after a while, as mesh-xxxx", old == "mesh-" + h[:4], old)
put_announce(LADDR, LANN, AIR)
check("its announce comes: its name, and the conversations follow", rrc.nick_of(h) == "Tardif" and rrc.renames().get(old) == "Tardif", (rrc.nick_of(h), rrc.renames()))
rrc_mesh.rename(h, "Choisi")
put_announce(*ann_of(LATE, "Tardif", int(time.time()) + 400), AIR)
check("a name chosen since isn't changed back", rrc.nick_of(h) == "Choisi", rrc.nick_of(h))
print('FAILURES:', FAIL)
