# Sealed voice notes (1.0.0-beta.158): whole for browsers, here or on another
# Stump; in numbered pieces for LoRa, one on the air at a time; the sender's
# own copy; the admin's word on what goes by radio; LoRa to LoRa through
# /msg: the app is told the other one's address.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady
import rrc, rrc_mesh, discovery, i18n, letters, settings
from urns.identity import Identity
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


NOW = [1000]
steady.s = lambda: NOW[0]
H = 'ab' * 16
A, B = 'v' + 'a' * 20, 'v' + 'b' * 20
IDA, IDB, APP, APP2, ROD = Identity(), Identity(), Identity(), Identity(), Identity()
for v in (A, B):
    i18n.set_lang(v, 'en')


class Router:
    peers = {}
    delivery_destination = None


R = Router()
rrc_mesh._the_router[0] = R
Q = rrc_mesh._send_queue


def web(path, body=b'', who=None, method=None):
    s, ct, b = req(path, body=body, headers=('Cookie: stump_v=' + who + '; stump_in=' + who,), method=method)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, b


def addr(i):
    return rrc._lxmf_address(i.get_public_key())


def give(who, ident):
    ch = web('/rrc/key?me=1', who=who)[1]["challenge"]
    return web('/rrc/key', (ident.get_public_key().hex() + ' ' + ident.sign(("stump-key:" + ch).encode()).hex()).encode(), who, 'POST')


def note(ident, n=3000):
    return addr(ident) + bytes([7]) * n


def blob(ident, k, n=440):
    return b''.join(bytes([(n + 16) >> 8, (n + 16) & 255]) + addr(ident) + bytes([i + 1]) * n for i in range(k))


def later(s=10):
    NOW[0] += s


def on_lora(ident, nick):
    h = addr(ident).hex()
    Identity.remember(b"\x00" * 32, bytes.fromhex(h), ident.get_public_key())
    rrc.set_reachable(h, nick)
    return h


web('/rrc/send', b'/nick alice', A, 'POST'), web('/rrc/send', b'/nick bob', B, 'POST')
give(A, IDA), give(B, IDB)

# -- whole, to a browser here
check("bob in a browser: Opus, whole", web('/rrc/voice?for=bob', who=A)[1] == {"mode": 16})
raw = note(IDB)
s, d = web('/rrc/voice?to=bob&sealed=1&ms=2000', raw, A, 'POST')
check("a sealed note taken", d["replies"] == ["[DM] <alice>: ♪ 2.0 s"], d)
m = [x for x in web('/rrc/poll?room=main&since=0', who=B)[1]["dms"]][-1]
check("bob's poll: a sealed note, its length, no codec told", m["voice"].get("sealed") is True and "mode" not in m["voice"] and m["voice"]["ms"] == 2000 and m["nick"] == "alice", m)
check("... its bytes as they came", rrc.find_dm(B, m["id"])["audio"][1] == raw and web('/rrc/voice?id=%d' % m["id"], who=B)[0].startswith('200')
      and web('/rrc/voice?id=%d' % m["id"], who=A)[0].startswith('404'))
s, d = web('/rrc/voice?sealed=me&ms=2000', note(IDA), A, 'POST')
own = [x for x in web('/rrc/poll?room=main&since=0', who=A)[1]["dms"] if x.get("to")]
check("alice's own copy, sealed to her: kept with her DMs", d.get("sent_id") and [x["to"] for x in own] == ["bob"] and own[0]["voice"].get("sealed"), (d, own))
check("... once per note", "sent_id" not in web('/rrc/voice?sealed=me&ms=2000', note(IDA), A, 'POST')[1])
check("again at once: slowed down, as an unsealed one", web('/rrc/voice?to=bob&sealed=1&ms=2000', raw, A, 'POST')[1]["replies"][0].startswith('⧗'))
later()
check("16 seconds: refused", "15" in web('/rrc/voice?to=bob&sealed=1&ms=16000', raw, A, 'POST')[1]["replies"][0])
web('/rrc/voice?to=bob&sealed=1&ms=2000', raw, A, 'POST')
check("a copy sealed to someone else isn't kept", "sent_id" not in web('/rrc/voice?sealed=me&ms=2000', note(IDB), A, 'POST')[1])

# -- bob leaves: kept sealed, then handed over
later()
rrc.drop_user(B)
rrc._dms.pop(B, None)
d = web('/rrc/voice?to=bob&sealed=1&ms=3000', raw, A, 'POST')[1]
c = web('/rrc/voice?sealed=me&ms=3000', note(IDA), A, 'POST')[1]
check("bob gone: kept for his key, said on alice's copy", d["replies"][0].startswith("[DM] <alice>") and c.get("held") == "ram", (d, c))
web('/rrc/send', b'/nick bob', B, 'POST'), give(B, IDB)
v = [x for x in web('/rrc/poll?room=main&since=0', who=B)[1]["dms"] if x.get("voice")]
check("... back: it's in his box, and alice's copy says so", len(v) == 1 and v[0]["voice"]["ms"] == 3000 and c["sent_id"] not in rrc.waiting(A), (v, rrc.waiting(A)))

# -- to LoRa: pieces
later()
P = on_lora(APP, "Odile")
del letters._out[:]
check("to LoRa: none, until the admin says otherwise (1.0.0-beta.161)", rrc.VOICE_LORA[0] == "off" and "no" in web('/rrc/voice?for=Odile', who=A)[1])
rrc.set_voice_lora("codec2")
check("Odile on LoRa: Codec 2, in pieces", web('/rrc/voice?for=Odile', who=A)[1] == {"mode": 9, "lora": True})
d = web('/rrc/voice?to=Odile&sealed=p&ms=9000&part=0', blob(APP, 3), A, 'POST')[1]
d2 = web('/rrc/voice?to=Odile&sealed=p&ms=9000&part=1', blob(APP, 2), A, 'POST')[1]
check("a note in five pieces, two requests: all on their way", d["replies"][0] == d2["replies"][0] == "[DM] <alice>: ♪ 9.0 s" and len(letters._out) == 5
      and len(set(x["g"] for x in letters._out)) == 1, (d, d2, len(letters._out)))
c = web('/rrc/voice?sealed=me&ms=9000', note(IDA), A, 'POST')[1]
check("alice's copy: on its way by radio", c.get("held") == "lora", c)
for x in list(letters._out)[:4]:
    letters._arrived(x)
check("... still, with four proofs of five", rrc.waiting(A).get(c["sent_id"]) == "lora")
letters._arrived(letters._out[0])
check("... and not after the fifth", c["sent_id"] not in rrc.waiting(A), rrc.waiting(A))
later()
check("pieces for someone else's key mixed in, or too big: refused", all(
    "[DM]" not in web('/rrc/voice?to=Odile&sealed=p&ms=9000&part=0', b, A, 'POST')[1]["replies"][0]
    for b in (blob(APP, 1) + blob(IDB, 1), blob(APP, 1, 500), blob(APP, 1)[:-1], b'')) and not letters._out)

# One piece on the air at a time
import uasyncio as asyncio
sent = []


class Pkt:
    def __init__(self, dest, data, **k):
        self.data, self.receipt = data, None

    def send(self):
        sent.append(self.data[:1])


real, letters.Packet = letters.Packet, Pkt
letters.Transport.has_path, was = (lambda h: True), letters.Transport.has_path
letters._ready = lambda x, now: False
web('/rrc/voice?to=Odile&sealed=p&ms=9000&part=0', blob(APP, 3), A, 'POST')
asyncio.run(letters.run()), asyncio.run(letters.run())
check("the radio: one piece, then its proof is waited for", len(sent) == 1, sent)
letters._arrived(letters._out[0])
asyncio.run(letters.run())
check("... then the next", len(sent) == 2, sent)
later(letters.PACE_S + 1)
asyncio.run(letters.run())
check("... or after a while without one", len(sent) == 3, sent)
letters.Packet, letters.Transport.has_path = real, was
del letters._out[:]

# -- the admin's word
later()
ch = settings.parse_air_form({"announce_min": "2", "stamps": "hybrid", "voice_lora": "opus"})[0]
check("/admin: the choice read; an unknown one ignored", ch.get("VOICE_LORA") == "opus" and "VOICE_LORA" not in settings.parse_air_form(
    {"announce_min": "2", "voice_lora": "mp3"})[0], ch)
rrc.set_voice_lora("opus")
check("Opus: said to the page", web('/rrc/voice?for=Odile', who=A)[1] == {"mode": 16, "lora": True})
rrc.set_voice_lora("off")
no = web('/rrc/voice?for=Odile', who=A)[1].get("no", "")
check("none: the page is told why, and a note refused, sealed or not", "LoRa" in no and not letters._out and all(
    web(u, b, A, 'POST')[1]["replies"] == [no] for u, b in (('/rrc/voice?to=Odile&sealed=p&ms=9000&part=0', blob(APP, 2)),
                                                            ('/rrc/voice?to=Odile&mode=4', bytes(6 * 50)))), no)
check("... bob in his browser still gets his", web('/rrc/voice?for=bob', who=A)[1] == {"mode": 16})
rrc.set_voice_lora("codec2")

# -- between Stumps
CAPS = {"p": 2, "r": "1.0.0-beta.157", "np": 1, "lj": 1, "ks": 1}
rrc.mark_stump(H)
rrc_mesh._remote_seen(H, "Rod", "LaBuche")
discovery.heard(H, "LaBuche", [], dict(CAPS))
check("this Stump's beacon says it takes notes (\"vs\")", discovery.caps().get("vs") == 1)
old = web('/rrc/voice?for=Rod@LaBuche', who=A)[1]
check("an older Stump there: said, not sent without its sound", "no" in old and web('/rrc/voice?to=Rod@LaBuche&mode=4', bytes(300), A, 'POST')[1]["replies"] == [old["no"]], old)
CAPS["vs"] = 1
discovery.heard(H, "LaBuche", [], dict(CAPS))
check("its key asked for first", web('/rrc/voice?for=Rod@LaBuche', who=A)[1] == {"asking": True})
peer = {"nick": "LaBuche", "room": "wifi-mesh", "stump": True}
key = rrc._b64(data=ROD.get_public_key())
rrc_mesh._from_stump(H, peer, "[KEY] Rod " + key, R)
rrc_mesh._wifi_road = lambda d: None
check("a Stump reached by radio only: the radio's rule, whole", web('/rrc/voice?for=Rod@LaBuche', who=A)[1] == {"mode": 9})
rrc_mesh._wifi_road = lambda d: "door"
check("on Wi-Fi: Opus", web('/rrc/voice?for=Rod@LaBuche', who=A)[1] == {"mode": 16})
del Q[:]
raw = note(ROD)
later()
d = web('/rrc/voice?to=Rod@LaBuche&sealed=1&ms=2000', raw, A, 'POST')[1]
lines = rrc_mesh._remote_dm_lines(H)
out = [q for q in Q if len(q) > 4 and q[4]]
check("a sealed note leaves with its sound, sealed", d["replies"][0] == "[DM] <alice>: ♪ 2.0 s" and not lines and len(out) == 1
      and out[0][2] == "[DM>Rod] <alice> ♪ 2.0 s" and out[0][4][0xFC][:3] == ["w", 2000, raw], (d, lines, out))
later()
web('/rrc/voice?to=Rod@LaBuche&mode=4', bytes(6 * 50), A, 'POST')
del Q[:]
rrc_mesh._remote_dm_lines(H)
check("one that isn't sealed too: LXMF's audio field", [q[4] for q in Q if len(q) > 4 and q[4]] == [{7: [4, bytes(300)]}], Q[:])


class Msg:
    signature_validated = True
    source_hash, timestamp = bytes.fromhex(H), 0

    def __init__(self, fields, text):
        self.fields, self.text = fields, text

    def content_as_string(self):
        return self.text

    def title_as_string(self):
        return ""


rrc_mesh._hold_newcomer = lambda *a: False           # (known already)
Router.peers = {bytes.fromhex(H): {"name": "LaBuche"}}


def came(text, fields, signed=True):
    del Q[:]
    m = Msg(fields, text)
    m.signature_validated = signed
    rrc_mesh.on_message(R, m)              # where a message comes in, as from the radio or the Wi-Fi
    return True


def bobs():
    return [x for x in rrc._dms.get(B, []) if "audio" in x]


n0 = len(bobs())
SV = {0xFB: "stump-sv", 0xFC: ["w", 2500, note(IDB), ""]}
check("from there, sealed: in bob's box, from rod@LaBuche", came("[DM>bob] <rod> ♪ 2.5 s", SV) and len(bobs()) == n0 + 1
      and bobs()[-1]["nick"] == "rod@LaBuche" and bobs()[-1].get("sv") == 1, bobs())
came("[DM>bob] <rod> ♪ 2.0 s", {7: [4, bytes(6 * 50)]})
check("... and unsealed, with its sound", len(bobs()) == n0 + 2 and bobs()[-1]["audio"][:2] == [4, bytes(300)], len(bobs()))
came("[DM>nobody] <rod> ♪ 2.0 s", {7: [4, bytes(300)]})
check("nobody by that name: told back", len(Q) == 1 and Q[0][2].startswith("[DM>rod] <") and "nobody" in Q[0][2], Q[:])
came("[DM>Odile] <rod> ♪ 9.0 s", {0xFB: "stump-sv", 0xFC: ["p", 9000, blob(APP, 4), "g"]})
check("pieces for Odile on this Stump's radio: on their way", len(letters._out) == 4 and letters._out[0]["from"] == "rod@LaBuche", len(letters._out))
del letters._out[:]
rrc.set_voice_lora("off")
came("[DM>Odile] <rod> ♪ 9.0 s", {0xFB: "stump-sv", 0xFC: ["p", 9000, blob(APP, 4), "g"]})
check("... not when this admin says none: told back", not letters._out and len(Q) == 1 and "LoRa" in Q[0][2], Q[:])
rrc.set_voice_lora("codec2")
bad = len(bobs())
came("[DM>bob] <rod> ♪ 2.5 s", SV, signed=False)
check("a note nobody signed: not taken", len(bobs()) == bad)
for f in ({0xFB: "stump-sv", 0xFC: ["w", 2500, b"x"]}, {0xFB: "stump-sv", 0xFC: 5}, {0xFB: "stump-sv", 0xFC: ["w", 99999, note(IDB)]},
          {0xFB: "stump-sv", 0xFC: ["w", 2500, bytes(20000)]}, {0xFB: "stump-sv", 0xFC: ["p", 2500, b"\xff\xff123"]}):
    came("[DM>bob] <rod> x", f)
check("nonsense from another Stump: dropped", len(bobs()) == bad and not letters._out)
rrc_mesh._from_stump(H, peer, "[KEYVIA] Rod lora\n[KEYVOICE] Rod opus\n[KEY] Rod " + key, R)
check("rod is on that Stump's radio: its admin's codec, in pieces", web('/rrc/voice?for=Rod@LaBuche', who=A)[1] == {"mode": 16, "lora": True},
      web('/rrc/voice?for=Rod@LaBuche', who=A))

# -- LoRa to LoRa through this Stump
told = []
letters.introduce = lambda a, h: told.append((a, h)) or True
P2 = on_lora(APP2, "Paul")
rrc_mesh._introduce(P2, "/msg Odile salut")
check("Paul writes /msg Odile over LoRa: his app is told her address", told == [(P, P2)], told)
rrc_mesh._introduce(P2, "/msg Paul salut")
check("... not his own", len(told) == 1)
print('FAILURES:', FAIL)
