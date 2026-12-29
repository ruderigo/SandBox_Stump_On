# Opening a Stump over LoRa with one question (1.0.0-beta.163): /sync, what an
# app needs in two messages at most, one packet each, less what it has. And
# an answer to someone waiting leaves before the rooms' lines.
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


import billboard, features
Q = rrc_mesh._send_queue
phone, paul = Identity(), Identity()
PHONE, PAUL = [rrc._lxmf_address(x.get_public_key()) for x in (phone, paul)]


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


def ask(text, frm=PHONE):
    """What this app gets back: the messages, in the order they leave."""
    del Q[:]
    rrc_mesh.on_message(R, Msg(frm, text))
    return [x[2] for x in Q]


def hashes(line):
    return dict(x.split("=") for x in line.split()[3:])


for who, name in ((phone, "Odile"), (paul, "Paul")):
    put_announce(rrc._lxmf_address(who.get_public_key()), ann_of(who, name)[1], AIR)
web('/rrc/send', '/nick alice', method='POST')
web('/rrc/send', '/join tea', method='POST')

got = ask("/sync")
first = got[0].split("\n") if got else [""]
check("on opening: two messages, no landing line of its own", len(got) == 2 and first[0].startswith("[SYNC] #")
      and "\u2192" not in "".join(got), got)
check("... the room they're in, the voice rule, a hash of each part", first[0].split()[1:3] == ["#" + rrc_mesh._peers[PHONE.hex()]["room"], "off"]
      and sorted(hashes(first[0])) == ["b", "p", "r"], first[0])
check("... who's here first, as /people says it", first[1:] == rrc_mesh._people_answer(), first)
two = got[1].split("\n")
h = hashes(first[0])
check("... then the rooms, with how many are in each", two[0].startswith("[ROOMS %s] #main " % h["r"]) and "#tea 1" in two[0], two)
check("... and the billboard: nothing on it yet", two[1:] == ["[BOARD %s] 0" % h["b"]], two)

has = "/sync %(p)s %(r)s %(b)s" % h
got = ask(has)
check("nothing changed: one short line", len(got) == 1 and got[0] == first[0] and len(got[0]) < 60, got)

SKIP[0] += 60
billboard._append_entry("Lost\tcat, near the pond", "Grey.", "x")
billboard._append_entry("\u00c9t\u00e9 : " + "\u00e9" * 70, "", "x")
got = ask(has)
check("a new notice: that part only, how many and the newest", len(got) == 2 and got[1].startswith("[BOARD ") and " 2 #" in got[1]
      and "\u00c9t\u00e9" in got[1] and "[ROOMS" not in got[1] and "[PEOPLE]" not in got[0], got)
h = hashes(got[0])
SKIP[0] += 60
got = ask("/sync - %(r)s %(b)s" % h)
check("the first message lost, asked again: who's here only", len(got) == 1 and "[PEOPLE] " in got[0], got)
SKIP[0] += 60
check("nonsense for a hash: that part again, no error", len(ask("/sync zz \u00e9 " + "9" * 200 + " more")) == 2)

# A crowded Stump: still two packets
SKIP[0] += 60
for i in range(40):
    rrc.touch_user("v" + "%020d" % i, nick="visitor-%02d" % i, room="main")
for i in range(rrc.MAX_ROOMS):
    rrc.create_room("a-long-room-name-%02d" % i)
got = ask("/sync")
size = [len(x.encode()) for x in got]
check("a crowd: two messages, one packet each", len(got) == 2 and max(size) <= rrc_mesh.PEOPLE_BYTES
      and all(rrc_mesh._one_packet(R, PHONE, x) for x in got), size)
check("... said how many aren't listed, people and rooms", "\n[PEOPLE] +" in got[0] and ", +" in got[1].split("\n")[0], got)
SKIP[0] += 60
n = [len(ask("/sync")) for _ in range(6)]
check("asked again and again: a few answers, then a line that says later", n[:3] == [2, 2, 2] and n[3:] == [1, 1, 1]
      and Q[0][2] == "[SYNC] ?", (n, Q[0][2]))

features._f = None
SKIP[0] += 60
on = features.enabled
features.enabled = lambda n: n != "billboard"
got = ask("/sync")
check("no billboard here: said, and nothing about it", hashes(got[0].split("\n")[0])["b"] == "-" and "[BOARD" not in got[1], got)
features.enabled = on

# Answers first
del Q[:]
rrc_mesh._first[:] = [0, 0]
for i in range(6):
    Q.append((R, PAUL, "line %d" % i, "#main"))
rrc_mesh._answer(R, PHONE, [], ["one"])
rrc_mesh._answer(R, PAUL, [], ["two"])
rrc_mesh._answer(R, PHONE, [], ["three"])
order = []
while Q:
    order.append(rrc_mesh._next_item()[2])
check("answers leave before the rooms' lines, in the order they were asked", order == ["one", "two", "three"] + ["line %d" % i for i in range(6)], order)
for i in range(3):
    Q.append((R, PAUL, "line %d" % i, "#main"))
for i in range(10):
    rrc_mesh._answer(R, PHONE, [], ["a%d" % i])
order = [rrc_mesh._next_item()[2] for _ in range(13)]
check("someone asking all the time: the lines still go, one after four answers", order.index("line 0") <= 4 and order.index("line 1") <= 9
      and [x for x in order if x[0] == "a"] == ["a%d" % i for i in range(10)] and not Q, order)

# Every page in the theme's colours, a new one too
import theme, rrc_ui
base = "body{background:var(--bg); color:var(--text);}"
check("the loading screen and the welcome page wear the theme", base in theme.CSS
      and all(base in p and "data-theme=" in p for p in (rrc_ui.render_sync("en", []), rrc_ui.render_portal("en"))))
print('FAILURES:', FAIL)
