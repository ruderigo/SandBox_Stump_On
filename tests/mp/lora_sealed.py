# Sealed DMs with the apps on LoRa (1.0.0-beta.156, E5; letters.py): a DM a
# browser sealed leaves as one Reticulum packet the app opens by itself, from
# the writer's own address; the app's answer to that address reaches the
# browser sealed, and the proof is the browser's. And the 2 % cap.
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
s, d = web('/rrc/key?nick=Odile')
check("the phone heard by radio: its key is the one in its announce", s.startswith('200') and d == {
    "nick": "Odile", "pub": phone.get_public_key().hex(), "addr": PHONE.hex(), "via": "lora", "max": 287}, (s, d))
check("... by its address too", web('/rrc/key?addr=' + PHONE.hex())[1].get("nick") == "Odile")
check("the page's limit is the module's", rrc.LORA_TEXT == letters.MAX_TEXT, letters.MAX_TEXT)

# Out
AIR.sent.clear()
text = "x" * 287
S = seal(alice, phone.get_public_key(), text)
copy = b64(seal(alice, alice.get_public_key(), text))
s, d = web('/rrc/send', '/msg Odile ' + b64(S) + '\n' + copy, method='POST')
check("a sealed DM to it: on its way by radio, said so", d.get("held") == "lora" and d["replies"][0].startswith("[DM] <alice>: "), d)
SENT = d.get("sent_id")
flush()
anns, data = out(const.PKT_ANNOUNCE), out(const.PKT_DATA)
check("her address told first, as she signed it", len(anns) == 1 and anns[0].destination_hash == ALICE and anns[0].data == ANN
      and AIR.sent and (AIR.sent[0][0] & 3) == const.PKT_ANNOUNCE, len(anns))
check("... an announce any Reticulum node takes", anns and Identity.validate_announce(anns[0]))
check("... then the DM, one packet, 287 characters of text", len(data) == 1 and data[0].destination_hash == PHONE
      and data[0].data == S[16:] and len(data[0].raw) + 16 <= 500, [len(p.raw) for p in data])
m = LXMessage.unpack_from_bytes(PHONE + phone.decrypt(data[0].data)) if data else None
check("the app opens it: an ordinary LXMF message from alice, signature good", m is not None and m.content == text.encode()
      and m.source_hash == ALICE and m.signature_validated is True)
check("... on the road to it only, not on the Wi-Fi door", not [r for r in WIFI.sent if (r[0] & 3) == const.PKT_ANNOUNCE and ALICE in r])
AIR.sent.clear()
SKIP[0] += 45
go()
again = out(const.PKT_DATA)
check("no proof after 40 s: the same packet again, her address not told twice", len(again) == 1 and again[0].data == S[16:]
      and not out(const.PKT_ANNOUNCE))


def proof_for(p, ident):
    h = p.get_hash()
    q = Packet(letters._Raw(h[:16]), ident.sign(h), const.PKT_PROOF, create_receipt=False)
    q.pack()
    return bytes(q.raw)


Transport.inbound(proof_for(data[0], Identity()), AIR)
check("a proof signed by someone else: nothing", SENT in rrc.waiting(A), rrc.waiting(A))
Transport.inbound(proof_for(again[0], phone), AIR)
check("the phone's proof: arrived, no more waiting", SENT not in rrc.waiting(A) and not letters._out, (rrc.waiting(A), letters._out))
AIR.sent.clear()
SKIP[0] += 500
go()
check("... and never sent again", not AIR.sent)

# In
S2 = seal(phone, alice.get_public_key(), "salut alice")
p = Packet(letters._Raw(ALICE), S2[16:])
p.pack()
AIR.sent.clear()
Transport.inbound(bytes(p.raw), AIR)
dms = [x for x in web('/rrc/poll?room=main&since=0')[1]["dms"] if x["nick"] == ""]
check("the phone's answer to her address: hers, still sealed, nobody named", len(dms) == 1 and dms[0]["body"] == b64(S2), dms)
check("... no proof before she opened it", not out(const.PKT_PROOF))
ph = Identity.full_hash(b"\x00" + S2[:16] + b"\x00" + S2[16:])
check("(the packet's hash, worked out from the message alone)", ph == p.get_hash())
B = 'v' + 'b' * 20
web('/rrc/poll?room=main&since=0', who=B)
check("someone else proving it: refused", web('/rrc/proof', ph.hex() + ' ' + alice.sign(ph).hex(), who=B, method='POST')[1] == {"ok": False})
check("her browser opened it: its proof goes back", web('/rrc/proof', ph.hex() + ' ' + alice.sign(ph).hex(), method='POST')[1] == {"ok": True})
pr = out(const.PKT_PROOF)
check("... one the app takes as delivered", len(pr) == 1 and pr[0].destination_hash == ph[:16] and phone and alice.validate(pr[0].data, ph))
check("... once", web('/rrc/proof', ph.hex() + ' ' + alice.sign(ph).hex(), method='POST')[1] == {"ok": False})
for bad in (b"x" * 40, b"y" * 480):
    q = Packet(letters._Raw(ALICE), bad)
    q.packed, q.raw = True, bytes([0, 0]) + ALICE + b"\x00" + bad
    Transport.inbound(q.raw, AIR)
check("junk sent to her address: not hers", len([x for x in web('/rrc/poll?room=main&since=0')[1]["dms"] if x["nick"] == ""]) == 1)

# A path asked for her address
AIR.sent.clear()
Transport._answer_path_request(ALICE, AIR, None, b"t")
pa = out(const.PKT_ANNOUNCE)
check("a path asked for her address: her announce, as an answer", len(pa) == 1 and pa[0].context == const.CTX_PATH_RESPONSE and pa[0].data == ANN)
put_announce(ALICE, ANN, AIR)
check("her own announce coming back: no road learned to her elsewhere", ALICE not in Transport.path_table)

# LoRa preferred, on Wi-Fi with a key
W = '10.0.0.9'
rrc.link_same(W, PHONE.hex())
rrc.touch_user(W, nick="Odile")
rrc.prove_key(W, phone.get_public_key().hex(), phone.sign(("stump-key:" + rrc.key_challenge(W)).encode()).hex())
check("on Wi-Fi too, Wi-Fi preferred: her key there", "via" not in web('/rrc/key?nick=Odile')[1] and rrc.holder_of(PHONE.hex()) == W)
rrc.set_prefer(PHONE.hex(), "lora")
check("LoRa preferred, on Wi-Fi: LoRa it is, and sealed", web('/rrc/key?nick=Odile')[1].get("via") == "lora" and rrc.holder_of(PHONE.hex()) == PHONE.hex())
AIR.sent.clear()
n = len(rrc.dms_since(W, 0, read=False))
web('/rrc/send', '/msg Odile ' + b64(seal(alice, phone.get_public_key(), "par radio")) + '\n' + copy, method='POST')
flush()
check("... the DM goes by radio, not in the Wi-Fi inbox", len(out(const.PKT_DATA)) == 1 and len(rrc.dms_since(W, 0, read=False)) == n)
rrc.drop_user(W)
s, d = web('/rrc/send', '/msg Odile ' + b64(PHONE + bytes(600)) + '\n' + copy, method='POST')
check("too long for one packet: refused, said, nothing kept", d["replies"][0].startswith("✗") and "sent_id" not in d, d)

# An app writing to her the old way, through the Stump
AIR.sent.clear()
letters._told.clear()
rrc_mesh._introduce(PHONE.hex(), "/msg alice bonjour")
rrc_mesh._introduce(PHONE.hex(), "/msg alice encore")
check("an app writes '/msg alice': it's told her address, once", [x.destination_hash for x in out(const.PKT_ANNOUNCE)] == [ALICE])

# From one app on LoRa to another, through the Stump (1.0.0-beta.158): the
# other's own announce, as it came, so the rest goes to them directly
paul = Identity()
PAUL, PANN = ann_of(paul, "Paul")
put_announce(PAUL, PANN, AIR)
# (Reticulum also passes his announce on by itself, after a random pause: once
# in 256 it's none, and the packet counted below. CI, 30 Dec 2026.)
Transport.announce_table.clear()
AIR.sent.clear()
rrc_mesh._introduce(PHONE.hex(), "/msg Paul bonjour")
rrc_mesh._introduce(PHONE.hex(), "/msg Paul encore")
pa = out(const.PKT_ANNOUNCE)
check("an app writes '/msg Paul', on LoRa too: it's told his address, once, signed by him",
      [(x.destination_hash, bytes(x.data)) for x in pa] == [(PAUL, PANN)] and "Paul" in rrc.reachable_nicks(), (len(pa), rrc.reachable_nicks()))
rrc_mesh._introduce(PAUL.hex(), "/msg Paul moi")
check("... never his own", not [x for x in out(const.PKT_ANNOUNCE)][1:])

# The key answers, signed
N = "00112233445566778899aabbccddeeff"
s, d = web('/rrc/key?nick=alice&n=' + N)
check("a key asked with a random number: signed by this Stump", Transport.identity.validate(bytes.fromhex(d.get("sig", "")), (
    "stump-key-of:%s:%s:%s" % (N, d["nick"], d["pub"])).encode()), d)
check("... not without one", "sig" not in web('/rrc/key?nick=alice')[1] and "sig" not in web('/rrc/key?nick=alice&n=zz')[1])

# Her key announcing itself from an app elsewhere, later
_, later = ann_of(alice, "alice", int(time.time()) + 60)
put_announce(ALICE, later, AIR)
check("the same key announced later by an app: her messages go there now", ALICE not in letters._addrs and ALICE in Transport.path_table)

# Between Stumps
KH = 'ef' * 16
letters.give(A, ANN.hex())
Transport.path_table.pop(ALICE, None)
check("another Stump asks for the phone's key: told it's on LoRa, then the key", rrc_mesh._key_text("Odile") ==
      "[KEYVIA] Odile lora\n[KEYVOICE] Odile off\n[KEY] Odile " + rrc._b64(data=phone.get_public_key()), rrc_mesh._key_text("Odile"))
rrc_mesh._remote_seen(KH, "carol", "Rover")
rrc_mesh._ask_key("@" + KH + ":carol", steady.s())
carol = Identity().get_public_key()
rrc_mesh._key_line(None, KH, "[KEYVIA] carol lora")
rrc_mesh._key_line(None, KH, "[KEY] carol " + rrc._b64(data=carol))
d = web('/rrc/key?nick=carol@Rover')[1]
check("... and the other way: the page cuts there too", d.get("via") == "lora" and d.get("max") == 287 and d.get("pub") == carol.hex(), d)
check("... known by her address", web('/rrc/key?addr=' + rrc._lxmf_address(carol).hex())[1].get("nick") == "carol@Rover")
AIR.sent.clear()
del letters._out[:]
rrc_mesh._sealed_in(None, KH, "carol@Rover", "Odile", b64(seal(alice, phone.get_public_key(), "de loin")))
flush()
letters.ASK_S = 0
go()
check("a sealed DM from another Stump for the phone here: by radio, as it is", len(out(const.PKT_DATA)) == 1, letters._out)
AIR.sent.clear()
letters._told.clear()
rrc_mesh._key_line(None, KH, "[KEYTO] " + ALICE.hex() + " " + PHONE.hex())
rrc_mesh._key_line(None, KH, "[KEYTO] " + ALICE.hex() + " " + "12" * 16)
check("a Stump asks that the phone be told an address: told, once; nobody unknown", len(out(const.PKT_ANNOUNCE)) == 1)

# An app that's gone: looked for a few times, then not until it's heard
del letters._out[:]
Transport.path_table.pop(PHONE, None)
Transport.reachable_destinations.pop(PHONE, None)
letters.queue(PHONE.hex(), {"nick": "alice", "body": b64(seal(alice, phone.get_public_key(), "tu es la ?")), "t0": rrc._steady_ms()})
AIR.sent.clear()
for _ in range(30):
    SKIP[0] += 200
    go()
check("an app that's gone: looked for four times in 100 minutes, not for ever", len(out(const.PKT_DATA)) <= 4
      and letters._out[0]["tries"] == 4 and letters._out[0]["next"] is None, (len(AIR.sent), letters._out))
AIR.sent.clear()
put_announce(PHONE, ann_of(phone, "Odile", int(time.time()) + 90)[1], AIR)
go()
check("... heard again: the DM goes", [x.destination_hash for x in out(const.PKT_DATA)] == [PHONE], len(AIR.sent))

# The 2 % cap on relayed announces, on the Heltec
from urns.interfaces.wifi_serial import WiFiSerialInterface
w = WiFiSerialInterface({"name": "H", "target_host": "192.168.4.2", "target_port": 4242,
                         "bandwidth": 125000, "spreadingfactor": 8, "codingrate": 5})
check("the Heltec's interface has a bitrate (SF8/125 kHz/CR5: 3125 bps)", abs(w.bitrate - 3125) < 1, w.bitrate)
w.sf = 12
w._update_bitrate()
check("... new radio settings: a new bitrate", abs(w.bitrate - 12 * 125000 / 4096 * 0.8) < 1, w.bitrate)
w.sf = 8
w._update_bitrate()
w._announce_allowed_at = 0
ok1, ok2 = Transport._announce_airtime_ok(w, 200), Transport._announce_airtime_ok(w, 200)
check("the 2 % cap applies there: one relayed announce, then a wait of 50 times its airtime",
      ok1 and not ok2 and abs((w._announce_allowed_at - time.time()) - 200 * 8 / 3125 / 0.02) <= 2, (ok1, ok2))
w._announce_allowed_at = time.time() + 10 * 3600
check("a clock set back since: relaying isn't held for hours", Transport._announce_airtime_ok(w, 200))
w2 = WiFiSerialInterface({"name": "H2", "target_host": "192.168.4.3", "target_port": 4242, "bitrate": 0})
check("a bitrate of 0 in its config still turns the cap off", w2.bitrate == 0 and Transport._announce_airtime_ok(w2, 200))

# After a restart: a Stump's name from its last announce, kept with its key
far = Identity()
FAR = rrc._lxmf_address(far.get_public_key())
put_announce(FAR, ann_of(far, "Childn")[1], AIR)
R.peers.clear()
check("a Stump known before a restart: by its name at once, no announce needed", rrc_mesh._known_name(R, FAR.hex()) == "Childn", rrc_mesh._known_name(R, FAR.hex()))
check("... one never heard: no name", rrc_mesh._known_name(R, "77" * 16) is None)

# Relayed announces over the cap wait their turn on the radio; the Wi-Fi isn't held
AIR.bitrate, WIFI.bitrate = 3125, 10000000
Transport.announce_table.clear()
AIR.sent.clear()
WIFI.sent.clear()
some = [Identity() for _ in range(4)]
for i in some:
    put_announce(rrc._lxmf_address(i.get_public_key()), ann_of(i, "x")[1], Air("Door2"))
for e in Transport.announce_table.values():
    e[const.IDX_AT_RTMO] = 0
Transport._service_announce_table()
wifi = [Packet(None, r) for r in WIFI.sent]
check("four announces at once: all four on the Wi-Fi, one on the radio, three waiting there",
      len(wifi) == 4 and len(AIR.sent) == 1 and len(AIR._announce_queue) == 3, (len(wifi), len(AIR.sent), len(AIR._announce_queue)))
Transport._service_capped()
check("... none before its turn", len(AIR.sent) == 1)
for _ in range(6):
    AIR._announce_allowed_at = 0
    for e in Transport.announce_table.values():
        e[const.IDX_AT_RTMO] = 0
    Transport._service_announce_table()
    Transport._service_capped()
heard = [r[18:34] for r in AIR.sent]
check("... then each in its turn, once: none lost", sorted(heard) == sorted(rrc._lxmf_address(i.get_public_key()) for i in some)
      and not AIR._announce_queue, (len(heard), len(set(heard))))
# -- Long texts an app left at this Stump's mailbox (1.0.0-beta.168) -------
import propagation
propagation.STORE_DIR = ROOT + '/pn'
propagation.PENDING_DIR = ROOT + '/pn/pending'
os.mkdir(propagation.STORE_DIR)
os.mkdir(propagation.PENDING_DIR)
MU = Identity()
MUA = rrc._lxmf_address(MU.get_public_key())
M = 'v' + 'e' * 20
i18n.set_lang(M, 'en')


def left(n, to=None, tail=b"\x00" * 32):
    return (to or MUA) + os.urandom(n) + tail


def longs():
    return [m["body"] for m in rrc._dms.get(M, []) if len(m["body"]) > rrc.SEALED_MAX_LEN]


def proves():
    rrc.touch_user(M, nick="Mu")
    rrc.prove_key(M, MU.get_public_key().hex(), MU.sign(("stump-key:" + rrc.key_challenge(M)).encode()).hex())


early = left(2500)
propagation._accept(early)
check("a long text left for someone not here: kept", len(propagation._entries) == 1 and not longs())
proves()
check("... theirs when they come, whole, still sealed, and gone from the card",
      longs() == [rrc.SEALED_PREFIX + rrc._b64(data=early[:-32])] and not propagation._entries, (len(longs()), len(propagation._entries)))
now_ = left(3000)
propagation._accept(now_)
check("... at once when they're here", longs()[1:] == [rrc.SEALED_PREFIX + rrc._b64(data=now_[:-32])], len(longs()))
propagation._accept(left(9000))
check("one too big for a page (a file): stays for an app", len(longs()) == 2 and len(propagation._entries) == 1)
propagation._accept(left(2500, to=PHONE))
check("someone on LoRa: their app collects its own", len(propagation._entries) == 2)
for i in range(14):
    propagation._accept(left(2000 + i))
check("many: the latest ten kept in memory", len(longs()) == rrc.MAIL_LONG, len(longs()))

# The stamp of an upload, as today's LXMF makes it (1.3: over the message's id
# itself) and as older ones did (the id expanded).
cost = propagation.STAMP_COST
propagation.STAMP_COST, propagation.WORKBLOCK_ROUNDS, propagation._workblock = 11, 4, None      # light, so the test is quick
lxm = left(500, tail=b"")
tid = Identity.full_hash(lxm)


def stamp_over(block):
    while True:
        st = os.urandom(32)
        if int.from_bytes(Identity.full_hash(block + st), "big") <= 1 << (256 - propagation._min_cost()):
            return st


from urns.crypto.hkdf import hkdf
old = b"".join(hkdf(length=256, derive_from=tid, salt=Identity.full_hash(tid + umsgpack.packb(n)), context=None) for n in range(4))
check("a stamp as LXMF 1.3 makes it: taken", asyncio.run(propagation._check_stamp(lxm + stamp_over(tid))))
check("... as an older LXMF made it: taken too", asyncio.run(propagation._check_stamp(lxm + stamp_over(old))))
propagation.STAMP_COST = 60
check("... none worth it: refused", not asyncio.run(propagation._check_stamp(lxm + os.urandom(32))))
propagation.STAMP_COST = cost
print('FAILURES:', FAIL)
