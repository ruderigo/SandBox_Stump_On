# What an app asks over LoRa (1.0.0-beta.159; Team FireFly Android): /key bob,
# who bob is on this Stump's word, his announce first; /people, everyone
# whatever their room. A browser's announce with a ratchet, for Sideband and
# NomadNet. And two phones out of each other's range, one Stump between them,
# on one radio.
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

B = 'v' + 'b' * 20
i18n.set_lang(B, 'en')
alice, phone, paul, wifi = Identity(), Identity(), Identity(), Identity()
PHONE, PAUL = [rrc._lxmf_address(x.get_public_key()) for x in (phone, paul)]
H = PHONE.hex()


def prove(cid, ident):
    return rrc.prove_key(cid, ident.get_public_key().hex(), ident.sign(("stump-key:" + rrc.key_challenge(cid)).encode()).hex())


def ask(text):
    peer = rrc_mesh._peers.get(H) or rrc_mesh._get_peer(H, "Odile")
    return rrc_mesh._handle(H, peer, text)[0]


web('/rrc/send', '/nick alice', method='POST'), web('/rrc/send', '/nick bob', who=B, method='POST')
prove(A, alice)
put_announce(*ann_of(phone, "Odile"), AIR), put_announce(*ann_of(paul, "Paul"), AIR)

# A browser's announce, as the page signs it now
pub = alice.get_public_key()
ALICE = rrc._lxmf_address(pub)
rnd, app = os.urandom(5) + int(time.time()).to_bytes(5, "big"), umsgpack.packb([b"alice", None, []])
ann = pub + rrc._LXMF_NAME + rnd + pub[:32] + alice.sign(ALICE + pub + rrc._LXMF_NAME + rnd + pub[:32] + app) + app
check("an announce with the ratchet: taken", letters.give(A, ann.hex()) and letters.has_ratchet(ann))
AIR.sent.clear()
r = ask("/key alice")
got = out(const.PKT_ANNOUNCE)
check("/key alice, in a browser: her announce, then her address, 'page'", r == ["[KEY] alice %s page" % ALICE.hex()] and [x.destination_hash for x in got] == [ALICE], (r, len(got)))
check("... marked as holding a ratchet, its signature good", got[0].context_flag == const.FLAG_SET and Identity.validate_announce(got[0]) and Identity.known_ratchets.get(ALICE), got[0].context_flag)
AIR.sent.clear()
r = ask("/key Paul")
check("/key Paul, on LoRa: 'app', his announce first", r == ["[KEY] Paul %s app" % PAUL.hex()] and [x.destination_hash for x in out(const.PKT_ANNOUNCE)] == [PAUL], r)
W = '10.0.0.9'
rrc.touch_user(W, nick="Wanda")
prove(W, wifi)
check("no key (bob), nobody, herself, an app on Wi-Fi only: '-'", [ask("/key " + n)[0] for n in ("bob", "nobody", "Odile", "Wanda")] ==
      ["[KEY] %s -" % n for n in ("bob", "nobody", "Odile", "Wanda")], [ask("/key " + n) for n in ("bob", "nobody", "Odile", "Wanda")])
SKIP[0] += 60
rrc.mark_stump('ef' * 16)
rrc_mesh._remote_seen('ef' * 16, "zoe", "macOS")
rrc_mesh._the_router[0] = R
check("someone on another Stump: being asked", ask("/key zoe@macOS") == ["[KEY] zoe@macOS ?"])
zoe = Identity()
rrc_mesh._from_stump('ef' * 16, {"nick": "macOS", "room": "wifi-mesh", "stump": True}, "[KEY] zoe " + rrc._b64(data=zoe.get_public_key()), R)
check("... her key known, the way to her not yet: still asked for", ask("/key zoe@macOS") == ["[KEY] zoe@macOS ?"])
put_announce(*ann_of(zoe, "zoe"), WIFI)
check("... then her address", ask("/key zoe@macOS") == ["[KEY] zoe@macOS %s page" % rrc._lxmf_address(zoe.get_public_key()).hex()], ask("/key zoe@macOS"))
SKIP[0] += 60
r = [ask("/key bob")[0] for i in range(14)]
check("asked too fast: 'ask again', no more work", r[0].endswith("-") and r[-1] == "[KEY] bob ?", r)

# /people
SKIP[0] += 60
rrc.touch_user(H, nick="Odile", room="lora-mesh")
rrc.create_room("bavard")
web('/rrc/send', '/join bavard', who=B, method='POST')
rrc.is_away, was = (lambda cid: cid == B), rrc.is_away
p = ask("/people")
check("/people: everyone, a line per room, * for away", "[PEOPLE] #bavard: bob*" in p and any(l.startswith("[PEOPLE] #main: ") and "alice" in l for l in p)
      and any(l.startswith("[PEOPLE] #lora-mesh: ") and "Odile" in l for l in p), p)
rrc.touch_user('ef' * 16, nick="macOS", room="wifi-mesh")
check("... Stumps aren't people", "macOS" not in [n for l in ask("/people") for n in l.replace(",", "").split()], ask("/people"))
for i in range(30):
    rrc.touch_user('v%020x' % i, nick="quelqu-un-de-long-%02d" % i, room="room-number-%d" % (i % 7))
p = ask("/people")
n = sum(len(l.split(": ")[1].split(", ")) for l in p if ": " in l)
check("a busy Stump: a limit, and how many aren't listed", len("\n".join(p)) <= rrc_mesh.PEOPLE_BYTES + 20 and p[-1].startswith("[PEOPLE] +")
      and n + int(p[-1].split("+")[1]) == len([x for x in rrc.people() if x[0] != "macOS"]), (len("\n".join(p)), p[-1], n))
rrc.is_away = was

# Asking who someone is isn't visiting (1.0.0-beta.164)
class Msg:
    signature_validated = True
    fields = {}
    timestamp = None

    def __init__(self, frm, text):
        self.source_hash, self.text = frm, text

    def content_as_string(self):
        return self.text

    def title_as_string(self):
        return ""


def says(text):
    del rrc_mesh._send_queue[:]
    rrc_mesh.on_message(R, Msg(NINA, text))
    return [x[2] for x in rrc_mesh._send_queue]


nina = Identity()
NINA = rrc._lxmf_address(nina.get_public_key())
put_announce(*ann_of(nina, "Nina"), AIR)
SKIP[0] += 100
lines = rrc._next_id[0]
r = says("/key alice")
check("/key from someone not here: answered, alone, no landing line", r == ["[KEY] alice %s page" % ALICE.hex()], r)
check("... and they're in no room, and nobody was told of them", NINA.hex() not in rrc_mesh._peers and rrc._next_id[0] == lines
      and not any("Nina" in l and "#" in l for l in ask("/people")), (list(rrc_mesh._peers), rrc._next_id[0] - lines))
says("/sync")
check("anything else still brings them in", NINA.hex() in rrc_mesh._peers)
seen, SKIP[0] = rrc_mesh._peers[NINA.hex()]["last_seen"], SKIP[0] + 60
says("/key alice")
check("already here: still in the same room, no longer for having asked", rrc_mesh._peers[NINA.hex()]["last_seen"] == seen)

# Two phones, one radio, out of range of each other
AIR.sent.clear()
q = Packet(letters._Raw(PAUL), os.urandom(120), const.PKT_DATA, header_type=const.HDR_2, transport_type=const.TRANSPORT_TRANSPORT,
           transport_id=Transport.identity.hash)
q.pack()
Transport.inbound(bytes(q.raw), AIR)
fwd = out(const.PKT_DATA)
check("phone to phone through the Stump: passed on, on the same radio", [x.destination_hash for x in fwd] == [PAUL], len(AIR.sent))
AIR.sent.clear()
if fwd:
    ph = fwd[0].get_hash()
    pr = Packet(letters._Raw(ph[:16]), paul.sign(ph), const.PKT_PROOF)
    pr.pack()
    Transport.inbound(bytes(pr.raw), AIR)
check("... and the receipt back", len(out(const.PKT_PROOF)) == 1, len(AIR.sent))
print('FAILURES:', FAIL)
