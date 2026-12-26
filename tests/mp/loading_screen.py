# Starting and meeting (arrivals.py, 1.0.0-beta.153): the chat opens when the
# Stumps on this Wi-Fi are connected, when nobody's there, or after 30 s; a
# later one is said once; a newcomer waits for its introduction; a Stump says
# it's one in its message address's announce, with its name.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady, time
import rrc, rrc_mesh, discovery, arrivals, i18n, keepalive, admin_web
from urns.identity import Identity
from urns.destination import Destination
from urns.transport import Transport
from urns.interfaces.door import DoorInterface
from urns import lxmf, const
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:600]))
    if not c:
        FAIL.append(n)


SKIP = [0]
_ms = steady.ms
steady.ms = lambda: _ms() + SKIP[0] * 1000


def wait(s):
    for _ in range(s):
        SKIP[0] += 1
        arrivals.tick()
        rrc_mesh._let_in(steady.s())


class Sock:
    def sendto(self, *a):
        pass

    def settimeout(self, t):
        pass

    def close(self):
        pass


door = DoorInterface({"listen_ip": "127.0.0.1", "listen_port": 14243})
door._socket.close()
door._socket = Sock()
rrc.LORA_NONE[0] = False
A, B, C = "a1" * 16, "b2" * 16, "c3" * 16


def card(h, name):
    return {"stump": 1, "lxmf": h, "name": name}


def connect(h, name):
    """Its beacon heard (signed), over the door."""
    Transport.path_table[bytes.fromhex(h)] = [0, b'', 1, 0, door, None, 0]
    rrc.mark_stump(h)
    discovery.heard(h, name, [], {"r": "1.0.0-beta.153"})


def forget(h):
    Transport.path_table.pop(bytes.fromhex(h), None)


def page(who=None, path='/rrc'):
    return req(path, headers=('Cookie: stump_v=' + who + '; stump_in=' + who,) if who else ())


V = 'v' + 'a' * 20
i18n.set_lang(V, 'en')

check("a program that never started counting: open", arrivals.ready())
arrivals.begin()
s, ct, b = page(V)
t = b.decode() if isinstance(b, bytes) else b
check("just started: /rrc is the loading screen, for everyone", "<div id='sync'" in t and "synchronizing with its neighbours" in t and "id='rooms'" not in t, t[-300:])
check("... home stays open", "<div id='sync'" not in str(req('/')[2]))
check("... an open page is told, and shows it", json.loads(req('/rrc/poll?room=main&since=0', headers=('Cookie: stump_v=' + V + '; stump_in=' + V,))[2]).get("sync") == [])
app = json.loads(req('/rrc/poll?room=main&since=0')[2])
check("... an app isn't: it never waits", "sync" not in app and "arriving" not in app, app)
arrivals.looked()
wait(1)
check("nobody at the first look: not yet", not arrivals.ready())
arrivals.looked()
wait(1)
check("nobody at the second: open", arrivals.ready() and arrivals.summary()["why"] == "alone", arrivals.summary())

arrivals.begin()
arrivals.answered(card(A, "LaBuche"))
arrivals.answered(card(B, "macOS"))
arrivals.looked(), arrivals.looked()
wait(5)
check("two answered: the screen names them, waiting", arrivals.screen() == [["LaBuche", False], ["macOS", False]] and not arrivals.ready(), arrivals.screen())
connect(A, "LaBuche")
wait(1)
check("one connected", arrivals.screen() == [["LaBuche", True], ["macOS", False]] and not arrivals.ready(), arrivals.screen())
d = json.loads(req('/rrc/sync.json')[2])
check("... what the screen asks for", d == {"ready": False, "stumps": [["LaBuche", True], ["macOS", False]]}, d)
wait(3)
connect(B, "macOS")
wait(1)
m = arrivals.summary()
check("both: open, with how long it took and who was last", arrivals.ready() and m["why"] == "synced" and m["n"] == 2 and m["last"] == "macOS" and 9 <= m["s"] <= 12, m)
check("... on the starts card", "synced in" in admin_web._render_admin_starts("en") and "macOS last" in admin_web._render_admin_starts("en"), admin_web._render_admin_starts("en"))
check("... /rrc is the chat's again", "<div id='sync'" not in str(page(V)[2]))
check("... nothing said in #main about a start", not [x for x in rrc.since("main", 0) if x.get("arrival")])

arrivals.answered(card(C, "qwerty"))
p = json.loads(req('/rrc/poll?room=main&since=0', headers=('Cookie: stump_v=' + V + '; stump_in=' + V,))[2])
says = [x["arrival"] for x in p["messages"] if x.get("arrival")]
check("a Stump comes later: listed with its hourglass, said once, the chat stays open",
      p["arriving"] == ["qwerty"] and says == [["joining", "qwerty"]] and "sync" not in p, (p["arriving"], says))
connect(C, "qwerty")
wait(2)
says = [x["arrival"] for x in rrc.since("main", 0) if x.get("arrival")]
check("... then connected, said", says == [["joining", "qwerty"], ["connected", "qwerty"]] and arrivals.arriving() == [], says)
forget(C)
wait(3)
arrivals.answered(card(C, "qwerty"))
connect(C, "qwerty")
wait(2)
check("... it blinks: not said again", len([x for x in rrc.since("main", 0) if x.get("arrival")]) == 2)

arrivals.begin()
forget(A), forget(B), forget(C)
arrivals.answered(card(A, "LaBuche"))
arrivals.looked(), arrivals.looked()
wait(28)
check("one never connects: the screen waits", not arrivals.ready())
wait(3)
check("... 30 s: open all the same, it stays listed with its hourglass", arrivals.ready() and arrivals.summary()["why"] == "late" and arrivals.arriving() == ["LaBuche"], arrivals.summary())
wait(arrivals.FORGET_S)
check("... it stops answering: off the list", arrivals.arriving() == [])

rrc._rooms["main"][:] = []
for i in range(40):
    arrivals.answered(card("%032x" % (i + 1), "<b>faux%d</b>" % i))
for bad in ({}, {"lxmf": "zz" * 16, "name": "x"}, {"lxmf": None}, {"lxmf": "ab"}):
    arrivals.answered(bad)
n = [x for x in rrc.since("main", 0) if x.get("arrival")]
check("a flood of false answers: a short list, a few lines, no markup", len(arrivals.screen()) <= arrivals.MAX_WAITING and len(n) <= arrivals.SAY_MAX
      and not [x for x in arrivals.screen() if "<" in x[0]], (len(arrivals.screen()), len(n)))
check("... and nobody became a Stump", not [h for h in rrc._stumps if h.startswith("0000")])

# -- "I'm a Stump", in the message address's announce --------------------
me = lxmf.LXMRouter(identity=Identity())
me.register_delivery_identity(me.identity, display_name="CAM")
other = lxmf.LXMRouter(identity=Identity())
other.register_delivery_identity(other.identity, display_name="Voisine")
plain = other._get_announce_app_data()
other.is_stump = True
marked = other._get_announce_app_data()
check("a Stump's announce says so, a person's doesn't; packed text still said",
      lxmf.says_stump(marked) and not lxmf.says_stump(plain) and lxmf.reads_packed(marked) == lxmf.reads_packed(plain)
      and not lxmf.says_stump(b"") and not lxmf.says_stump(b"\x93\x01\x02\x03") and not rrc.app_tag_in(marked))
o = other.delivery_destination


class Packet:
    data = other.identity.get_public_key() + bytes(o.name_hash)
    receiving_interface = door


rrc_mesh.on_announce(me, o.hash, marked, Packet())
h = o.hash.hex()
check("... heard: a Stump at once, never a person in the list", rrc.is_stump(h) and h not in rrc_mesh._reach and "Voisine" not in rrc.reachable_nicks(), rrc.reachable_nicks())

# Its beacon alone gives the key its messages are signed with
from urns import umsgpack
ID5 = Identity()
P5 = Destination.hash(ID5, "lxmf", "delivery")


class Beacon:
    data = ID5.get_public_key() + Identity.full_hash(b"stump.node")[:const.NAME_HASH_LENGTH // 8]
    receiving_interface = door


rrc_mesh._note_stump_beacon(me, umsgpack.packb(["stump", 1, "Cadette", P5, [], {}]), Beacon())
got = Identity.recall(P5)
check("a Stump's beacon: its messages can be checked from the first", got is not None and got.get_public_key() == ID5.get_public_key())
P6 = Destination.hash(Identity(), "lxmf", "delivery")
rrc_mesh._note_stump_beacon(me, umsgpack.packb(["stump", 1, "Menteuse", P6, [], {}]), Beacon())
check("... not for an address that isn't its own", Identity.recall(P6) is None and not rrc.is_stump(P6.hex()))

# -- The waiting area ----------------------------------------------------
class Msg:
    def __init__(self, src, text, ok=False):
        self.source_hash, self.text, self.signature_validated, self.fields = src, text, ok, {}
        self.timestamp = time.time()

    def content_as_string(self):
        return self.text

    def title_as_string(self):
        return ""


def heard(nick):
    return [x["body"] for r in rrc.room_names() for x in rrc.since(r, 0) if x["nick"] == nick]


p1 = lxmf.LXMRouter(identity=Identity())
p1.register_delivery_identity(p1.identity, display_name="Rosalie")
P1 = p1.delivery_destination.hash
rrc_mesh.on_message(me, Msg(P1, "bonjour"))
rrc_mesh.on_message(me, Msg(P1, "encore"))
wait(3)
check("an unknown sender: in no room, no list, not as mesh-xxxx", P1.hex() not in rrc_mesh._peers and not [n for n in rrc.reachable_nicks() + rrc.users_in_room("lora-mesh") if n.startswith("mesh-")])
Packet.data = p1.identity.get_public_key() + bytes(p1.delivery_destination.name_hash)
me.peers[P1] = {"name": "Rosalie"}
rrc_mesh.on_announce(me, P1, p1._get_announce_app_data(), Packet())
wait(1)
check("introduced: in, under their name, nothing lost, in order", heard("Rosalie") == ["bonjour", "encore"], heard("Rosalie"))
P2 = b"\x77" * 16
rrc_mesh.on_message(me, Msg(P2, "sans nom"))
wait(rrc_mesh.WAIT_S - 2)
check("never introduced: waits", P2.hex() not in rrc_mesh._peers)
wait(3)
check("... 30 s, then in as before", P2.hex() in rrc_mesh._peers and [n for n in rrc.users_in_room("lora-mesh") if n.startswith("mesh-")], rrc.users_in_room("lora-mesh"))
rrc_mesh.on_message(me, Msg(P2, "deux"))
check("... known now: doesn't wait again", P2.hex() not in rrc_mesh._waiting)
P3 = b"\x78" * 16
rrc_mesh.on_message(me, Msg(P3, "je suis annonce", ok=True))
check("someone whose announce is known: in at once", P3.hex() in rrc_mesh._peers)

# ... and the signature of what waited is checked once the key is known
from urns import umsgpack
from urns.identity import Identity as _I


def wire(signer, text):
    """A message from p4's address, signed by `signer`."""
    body = umsgpack.packb([time.time(), b"", text.encode(), {}])
    part = me.delivery_destination.hash + P4 + body
    import hashlib
    return lxmf.LXMessage.unpack_from_bytes(me.delivery_destination.hash + P4 + signer.sign(part + hashlib.sha256(part).digest()) + body)


ID4 = Identity()
p1.display_name = "Odile"
_odile = p1._get_announce_app_data()
P4 = Destination.hash(ID4, "lxmf", "delivery")
good, forged = wire(ID4, "c'est moi"), wire(Identity(), "faux")
check("(their key isn't known yet)", not good.signature_validated and good.unverified_reason == lxmf.LXMessage.SOURCE_UNKNOWN)
rrc_mesh.on_message(me, good), rrc_mesh.on_message(me, forged)
_I.remember(b"\0" * 32, P4, ID4.get_public_key())
me.peers[P4] = {"name": "Odile"}
Packet.data = ID4.get_public_key() + bytes(o.name_hash)
rrc_mesh.on_announce(me, P4, _odile, Packet())
wait(1)
check("introduced: theirs comes in, checked; a forged one is dropped", heard("Odile") == ["c'est moi"] and good.signature_validated, heard("Odile"))

for i in range(30):
    for k in range(20):
        rrc_mesh._hold_newcomer(me, Msg(bytes([i + 100]) * 16, "x"), (bytes([i + 100]) * 16).hex())
check("a flood of newcomers: a bounded wait", len(rrc_mesh._waiting) <= rrc_mesh.WAIT_PEOPLE and all(len(w["msgs"]) <= rrc_mesh.WAIT_LINES for w in rrc_mesh._waiting.values()))

# -- /nick counts as a chat line: said in the room, told to other Stumps ---
W = 'v' + 'c' * 20


def nick(n):
    return json.loads(req('/rrc/send', body=('/nick ' + n).encode(), headers=('Cookie: stump_v=' + W + '; stump_in=' + W,), method='POST')[2])["replies"]


SKIP[0] += 60
rrc.CHAT_EVERY, rrc.CHAT_BURST = 2, 3          # (the tests' config turns the limit off)
r = [nick("essai%d" % i) for i in range(rrc.CHAT_BURST + 2)]
check("a few /nick at once: fine; more: slower, please", not any(r[:rrc.CHAT_BURST]) and all(r[rrc.CHAT_BURST:])
      and rrc.get_user(W)["nick"] == "essai%d" % (rrc.CHAT_BURST - 1), (r, rrc.get_user(W)))
SKIP[0] += 10
check("... a moment later, changed again", not nick("carole") and rrc.get_user(W)["nick"] == "carole", rrc.get_user(W))
print('FAILURES:', FAIL)
