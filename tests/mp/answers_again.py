# An answer to an app on LoRa, again until its receipt (1.0.0-beta.160): it
# went once, and lost on the air the app waited for nothing (Rodrigo's bench,
# 28 Dec: "who's here" on three Stumps, one answered at the second try).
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

phone, stump = Identity(), Identity()
PHONE, ANN = ann_of(phone, "Odile")
STUMP, SANN = ann_of(stump, "Voisine")
put_announce(PHONE, ANN, AIR), put_announce(STUMP, SANN, AIR)
rrc.mark_stump(STUMP.hex())
rrc_mesh._get_peer(PHONE.hex(), "Odile")


def data():
    return out(const.PKT_DATA)


def after(s):
    SKIP[0] += s
    return R.resend_due()


def receipt(p):
    """The phone's proof of one packet."""
    h = p.get_hash()
    q = Packet(letters._Raw(h[:16]), phone.sign(h), const.PKT_PROOF)
    q.pack()
    Transport.inbound(bytes(q.raw), AIR)


def clear():
    AIR.sent.clear()
    R._agains = []


clear()
rrc_mesh._send_item((R, PHONE, "[PEOPLE] #main: alice"))
check("an answer goes", len(data()) == 1)
check("... and waits: not again before 10 s", after(5) == 0 and len(data()) == 1)
check("no receipt: once more after 10 s", after(6) == 1 and len(data()) == 2)
a, b = [phone.decrypt(bytes(x.data)) for x in data()]
check("... the same message: the app shows it once", a == b and b"[PEOPLE]" in a)
check("... then after 20 s, then 40, then no more", [after(15), after(6), after(30), after(11), after(60), after(600)] == [0, 1, 0, 1, 0, 0] and len(data()) == 4
      and not R._agains, (len(data()), R._agains))
clear()
rrc_mesh._send_item((R, PHONE, "hi"))
receipt(data()[0])
check("the receipt comes: never again", after(11) == 0 and after(100) == 0 and len(data()) == 1 and not R._agains, len(data()))
clear()
rrc_mesh._send_item((R, PHONE, "hi"))
after(11)
seen = []
rrc_mesh._proof_back, was = (lambda h: seen.append(h)), rrc_mesh._proof_back
receipt(data()[1])
rrc_mesh._proof_back = was
check("the second one's receipt is enough, and says the phone is here", after(100) == 0 and len(data()) == 2 and seen == [PHONE.hex()], (len(data()), seen))
clear()
rrc_mesh._send_item((R, PHONE, "hi"))
first = data()[0]
after(11)
receipt(first)
check("the first one's, late: enough too", after(100) == 0 and len(data()) == 2, len(data()))
clear()
rrc_mesh._send_item((R, PHONE, "<bob> salut", "#lora-mesh"))
rrc_mesh._send_item((R, STUMP, "[NAMES] a b"))
check("a room's lines, and another Stump: once, as before", after(11) == 0 and len(data()) == 2, len(data()))
clear()
rrc_mesh._send_item((R, PHONE, "<bob> salut\n[DM] <bob>: psst", "#lora-mesh", None, None, True))
check("... a private message among them: again", after(11) == 1)
clear()
for i in range(40):
    rrc_mesh._send_item((R, PHONE, "n%d" % i))
check("no more than 32 waited for", len(R._agains) == 32)
# /people and /key in one packet each, on a busy Stump
clear()
for i in range(40):
    rrc.touch_user('v%020x' % i, nick="quelqu-un-de-long-%02d" % i, room="main")
p = "\n".join(rrc_mesh._people_answer())
m = R.send_message(PHONE, p)
from urns.lxmf import LXMessage
check("/people on a busy Stump: one packet, and how many more", m.method == LXMessage.OPPORTUNISTIC and "[PEOPLE] +" in p and "quelqu" in p, (len(p), p))
# Two parts of an answer: the second one after the first one's receipt, or
# after ROOM_S (1.0.0-beta.168: sent at once, it met the receipt on the air)
import steady


def two(to, answered):
    """How long each part waited for its turn, in ms, and what went out. (The
    wait alone: signing takes seconds when the machine is busy.)"""
    clear()
    letters._room.clear()
    rrc_mesh._send_queue[:] = [(R, to, "one"), (R, to, "two")]
    rrc_mesh._first[0], rrc_mesh._budget[0] = 0, 8
    waits, room = [], letters.room

    async def timed(h):
        t = steady.ms()
        if waits and answered:
            receipt(data()[0])
        await room(h)
        waits.append(steady.ms() - t)
    letters.room = timed
    asyncio.run(rrc_mesh._drain("test"))
    letters.room = room
    return waits, len(data())


letters.ROOM_S = 60
w, n = two(PHONE, True)
check("the second part goes once the first one's receipt is in", n == 2 and w[1] < 30000, (w, n))
letters.ROOM_S = 2
w, n = two(PHONE, False)
check("... no receipt: after 2 s", n == 2 and w[0] < 1000 and w[1] >= 1800, (w, n))
letters.ROOM_S = 60
w, n = two(STUMP, False)
check("... to another Stump: no wait, as before", n == 2 and w[1] < 30000, (w, n))
print('FAILURES:', FAIL)
