# A private message arrives once, whatever is lost on the way
# (1.0.0-beta.162; claude/review-delivery-2026-12-28.md): sent again it's
# another packet, the way is asked for again, and a repeat is only one from
# the same person. And its limits.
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
alice, phone = Identity(), Identity()
PHONE = rrc._lxmf_address(phone.get_public_key())
ALICE = rrc._lxmf_address(alice.get_public_key())
web('/rrc/send', '/nick alice', method='POST')
ch = web('/rrc/key?me=1')[1]["challenge"]
_, ANN = ann_of(alice, "alice")
sig = alice.sign(("stump-key:" + ch).encode()).hex()
bad = bytearray(ANN)
bad[3] ^= 1
web('/rrc/key', alice.get_public_key().hex() + ' ' + sig + ' ' + bytes(bad).hex(), method='POST')
check("an announce for another key than hers: not kept", not letters._addrs and rrc.has_key(A))
s, d = web('/rrc/key', alice.get_public_key().hex() + ' ' + sig + ' ' + ANN.hex(), method='POST')
check("her browser gives its key and its address's announce", d == {"ok": True} and ALICE in letters._addrs, (s, d))
check("... told to nobody yet", not out(const.PKT_ANNOUNCE))

# The phone, heard by radio
put_announce(PHONE, ann_of(phone, "Odile")[1], AIR)


def sends():
    return [bytes(p.data) for p in out(const.PKT_DATA) if p.destination_hash == PHONE]


def asked(addr):
    """Path requests for addr on the radio (Reticulum's: the address asked for comes first)."""
    return [p for p in out(const.PKT_DATA) if bytes(p.data[:16]) == addr]


# The stamp of a path request is worked out in the background: none here
from urns import stamps
stamps.pr_want = lambda material, done: (done(bytes(stamps.STAMP_LEN)), False)[1]

S = [seal(alice, phone.get_public_key(), "salut") for _ in range(4)]
other = seal(alice, alice.get_public_key(), "salut")
copy = b64(other)
post = '/msg Odile ' + b64(S[0]) + '\n' + copy + ''.join('\n' + b64(x) for x in S[1:])

# 1. Sent again: never the same packet
AIR.sent.clear()
s, d = web('/rrc/send', post, method='POST')
ID = d.get("sent_id")
check("a DM with the same one sealed again: taken, on its way", d.get("held") == "lora", d)
check("... nothing of it kept in the box, nor given to a page", not any("alt" in m for m in rrc._dms.get(PHONE.hex(), []) if m["id"] <= rrc_mesh._reach.get(PHONE.hex(), {}).get("last_dm_id", 0)))
flush()
check("the first goes first", sends() == [S[0][16:]], len(sends()))
check("... the way isn't asked for: it was only just sent", not asked(PHONE))
for i in (45, 85, 165):
    SKIP[0] += i
    go()
check("no proof: each time another packet of the same message", sends() == [x[16:] for x in S], len(sends()))
check("... and the way asked for again each time", len(asked(PHONE)) == 3, len(asked(PHONE)))
last = [p for p in out(const.PKT_DATA) if p.destination_hash == PHONE][-1]
h = last.get_hash()
q = Packet(letters._Raw(h[:16]), phone.sign(h), const.PKT_PROOF, create_receipt=False)
q.pack()
Transport.inbound(bytes(q.raw), AIR)
check("the proof of any of them: arrived", ID not in rrc.waiting(A) and not letters._out, rrc.waiting(A))

# 2. Posted again: one DM, for its sender only
n = len(rrc._dms[PHONE.hex()])
s, d = web('/rrc/send', post, method='POST')
check("the very same one posted again (no answer came): one DM, the same number", d.get("sent_id") == ID
      and d["replies"][0].startswith("[DM] <alice>: ") and len(rrc._dms[PHONE.hex()]) == n, (d, n))
MAL, BOB = 'v' + 'm' * 20, 'v' + 'b' * 20
bob = Identity()
web('/rrc/send', '/nick mallory', who=MAL, method='POST')
web('/rrc/send', '/nick bob', who=BOB, method='POST')
ch = web('/rrc/key?me=1', who=BOB)[1]["challenge"]
web('/rrc/key', bob.get_public_key().hex() + ' ' + bob.sign(("stump-key:" + ch).encode()).hex(), who=BOB, method='POST')
T = b64(seal(alice, bob.get_public_key(), "pour bob"))
web('/rrc/send', '/msg bob ' + T, who=MAL, method='POST')
web('/rrc/send', '/msg bob ' + T, method='POST')
got = [m["nick"] for m in web('/rrc/poll?room=main&since=0', who=BOB)[1]["dms"]]
check("the same sealed DM from two names: two DMs", len(got) == 2 and got[0] != "alice" and got[1] == "alice", got)

# 3. The extra ones: for the same person, a few, and only with their DM
web('/rrc/send', '/msg Odile ' + b64(seal(alice, phone.get_public_key(), "deux")) + '\n' + copy + '\n' + T + '\n' + b64(S[1]) + '\nhello\n' + b64(S[2]), method='POST')
got = [m.get("alt") for m in rrc._dms[PHONE.hex()]][-1]
check("one sealed to someone else, or not sealed: left out; three lines at most", got == [b64(S[1])], got)
rrc.split_copy('/msg Odile ' + b64(S[0]) + '\n' + copy + '\n' + b64(S[1]))
rrc.send_dm("mallory", "Odile", b64(seal(bob, phone.get_public_key(), "x")))
check("... never with another DM", "alt" not in rrc._dms[PHONE.hex()][-1])
flush()
for i in range(40):
    letters.queue(PHONE.hex(), {"nick": "alice", "body": b64(S[0]), "t0": rrc._steady_ms(), "alt": [b64(S[1])]})
check("kept for %d DMs at most, the newest" % letters.MAX_ALT, len([x for x in letters._out if x["alt"]]) == letters.MAX_ALT
      and letters._out[-1]["alt"], len([x for x in letters._out if x["alt"]]))
del letters._out[:]

# 4. Kept for someone the Stump doesn't know: asked for, a few in all
SKIP[0] += 4000
AIR.sent.clear()
ghost = Identity()
GHOST = rrc._lxmf_address(ghost.get_public_key())
G = b64(seal(alice, ghost.get_public_key(), "tu es l\u00e0 ?"))
d = web('/rrc/send', '/msg ghost ' + G + '\n' + copy[:-8] + 'AAAAAAA=', method='POST')[1]
check("a DM for someone it lost: kept, and they're asked for", "[DM]" in d["replies"][0] and len(asked(GHOST)) == 1, (d, len(asked(GHOST))))
web('/rrc/send', '/msg ghost ' + G, method='POST')
check("... once, and one DM kept", len(asked(GHOST)) == 1 and len(rrc._held.get(GHOST.hex(), [])) == 1, rrc._held.get(GHOST.hex()))
AIR.sent.clear()
some = [Identity() for _ in range(12)]
for i in some:
    rrc.hold_sealed("mallory", rrc._lxmf_address(i.get_public_key()).hex(), b64(seal(bob, i.get_public_key(), "x")))
n = len([1 for i in some if asked(rrc._lxmf_address(i.get_public_key()))])
check("a flood of made-up addresses: a few questions on the air, no more", n <= rrc.SEEK_BURST, n)

# 5. ... and once they're heard, on its way isn't arrived
AIR.sent.clear()
gid = d.get("sent_id")
check("(waiting for them)", rrc.waiting(A).get(gid) in ("ram", "sd"), rrc.waiting(A))
put_announce(GHOST, ann_of(ghost, "ghost")[1], AIR)
flush()
sent = [p for p in out(const.PKT_DATA) if p.destination_hash == GHOST]
check("heard: it leaves, and is said on its way, not arrived", len(sent) == 1 and rrc.waiting(A).get(gid) == "lora", (len(sent), rrc.waiting(A)))
h = sent[0].get_hash()
q = Packet(letters._Raw(h[:16]), ghost.sign(h), const.PKT_PROOF, create_receipt=False)
q.pack()
Transport.inbound(bytes(q.raw), AIR)
check("... arrived with their app's proof", gid not in rrc.waiting(A), rrc.waiting(A))

# 6. [KEY] alone in its message (an app reads nothing else in it)
del rrc_mesh._send_queue[:]
rrc_mesh._answer(R, PHONE, ["\u2192 #main"], ["[KEY] alice " + ALICE.hex() + " page"])
rrc_mesh._answer(R, PHONE, ["\u2192 #main"], ["hello"])
check("the answer to /key is a message of its own; the others ride with the landing line as before",
      [x[2] for x in rrc_mesh._send_queue] == ["\u2192 #main", "[KEY] alice " + ALICE.hex() + " page", "\u2192 #main\nhello"], [x[2] for x in rrc_mesh._send_queue])

# 7. Who's writing, said inside the message (1.0.0-beta.164): for a FireFly on
# LoRa, signed by this Stump for that reader, until it has arrived once
SKIP[0] += 100
zoe, sam = Identity(), Identity()
ZOE, SAM = [rrc._lxmf_address(x.get_public_key()) for x in (zoe, sam)]
put_announce(ZOE, ann_of(zoe, "zoe")[1], AIR)
put_announce(SAM, ann_of(sam, "sam")[1], AIR)
rrc.mark_app(ZOE.hex())


def at_for(nick, who=A):
    return web('/rrc/key?nick=' + nick, who=who)[1].get("at")


def holds(at, writer, reader):
    return Transport.identity.validate(bytes.fromhex(at["sig"]), ("stump-at:%s:%s:%s" % (writer.hex(), reader.hex(), at["name"])).encode())


at = at_for("zoe")
check("the page gets it with zoe's key: her name, this Stump", at and at["name"] == "alice"
      and at["stump"] == rrc._lxmf_address(Transport.identity.get_public_key()).hex(), at)
check("... signed by this Stump, for alice's address and zoe's", holds(at, ALICE, ZOE))
check("... no use to another reader, nor from another writer", not holds(at, ALICE, SAM) and not holds(at, rrc._lxmf_address(bob.get_public_key()), ZOE))
check("an app that isn't a FireFly: nothing, it wouldn't read it", at_for("sam") is None)
check("to someone in a browser: nothing, they're on the Stump", at_for("bob") is None)
check("someone who hasn't shown their key here: nothing", at_for("zoe", who='v' + 'n' * 20) is None)
AIR.sent.clear()
d = web('/rrc/send', '/msg zoe ' + b64(seal(alice, zoe.get_public_key(), "bonjour")) + '\n' + copy, method='POST')[1]
flush()
sent = [p for p in out(const.PKT_DATA) if p.destination_hash == ZOE]
check("only her message goes, nothing beside it", len(sent) == 1 and zoe.decrypt(sent[0].data)[:16] == ALICE, len(sent))
check("no receipt yet: the next one says it too", at_for("zoe") == at)
h = sent[0].get_hash()
q = Packet(letters._Raw(h[:16]), zoe.sign(h), const.PKT_PROOF, create_receipt=False)
q.pack()
Transport.inbound(bytes(q.raw), AIR)
check("arrived: not said again", at_for("zoe") is None)
web('/rrc/send', '/nick alix', method='POST')
new = at_for("zoe")
check("another name: said again, with it", new and new["name"] == "alix" and holds(new, ALICE, ZOE), new)
web('/rrc/send', '/nick alice', method='POST')
SKIP[0] += letters.AT_S + 10
rrc.touch_user(A)
put_announce(ZOE, ann_of(zoe, "zoe")[1], AIR)
check("a signature only when it's needed: a few in a row, then none", len([1 for i in range(30) if (web('/rrc/send', '/nick a%d' % i, method='POST'), at_for("zoe"))[1]]) <= 12)
# -- In the order they were written (1.0.0-beta.169) -------------------------
# Rodrigo, 31 Dec: the first message to the phone was lost, the second came,
# and the first only minutes later.


def texts():
    """What's on the air for zoe since last asked, opened."""
    got = [zoe.decrypt(p.data) for p in out(const.PKT_DATA) if p.destination_hash == ZOE]
    AIR.sent.clear()
    return [next((t for t in ("un", "deux", "trois", "seul") if ("<%s>" % t).encode() in g), "?") for g in got]


def on_air():
    return [p for p in out(const.PKT_DATA) if p.destination_hash == ZOE]


def write(t):
    letters.queue(ZOE.hex(), {"nick": "alice", "body": b64(seal(alice, zoe.get_public_key(), "<%s>" % t)), "t0": rrc._steady_ms()})


def proof(p):
    h = p.get_hash()
    q = Packet(letters._Raw(h[:16]), zoe.sign(h), const.PKT_PROOF, create_receipt=False)
    q.pack()
    Transport.inbound(bytes(q.raw), AIR)


def fresh():
    del letters._out[:]
    letters._room.clear()
    AIR.sent.clear()


letters.ROOM_S = 0
fresh()
write("un"), go()
check("one sent, no receipt", texts() == ["un"])
SKIP[0] += 15
go()
check("... on its own, not again yet", texts() == [])
write("deux"), go()
check("a second one written: the first goes again just before it", texts() == ["un", "deux"])
SKIP[0] += 15
write("trois"), go()
p = on_air()
check("... and a third: the oldest, then the new one", texts() == ["un", "trois"])
SKIP[0] += 30
proof(p[-1])
check("a receipt for the third says the phone hears: the bridge is woken", letters.NEXT[0])
go()
check("... the two still waiting go at once, in order", texts() == ["un", "deux"])
fresh()
write("seul"), go()
AIR.sent.clear()
times = 0
for i in range(200):                      # heard every 10 s for half an hour, never a receipt
    SKIP[0] += 10
    letters.heard(ZOE.hex()), go()
    times += len(on_air())
    AIR.sent.clear()
check("never receipted, the phone heard all the time: a few tries, further and further apart, none given up", 5 <= times <= 14 and len(letters._out) == 1, (times, len(letters._out)))
print('FAILURES:', FAIL)
