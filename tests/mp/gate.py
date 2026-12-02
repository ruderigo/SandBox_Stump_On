# The gate (1.0.0-beta.94): closed, every way in asks the same, and what
# it refuses never reaches anything inside. The leaks it closes, found on
# the bench with a beta.90 Wrover and a closed beta.92 S3:
#  - a link to one of the Stump's destinations was taken without a stamp
#    until that destination's own announce stamp was made (hours on a
#    board): the Bavard pack on the Wrover linked straight in;
#  - a message whose sender the Stump couldn't check (its announce refused
#    for want of a stamp) reached rrc_mesh, which took it as chat because
#    the Wi-Fi access mode was open: the Wrover's lines showed on the S3;
#  - a key heard while the Stump was hybrid counted once it was closed.
# And the chain: its secret is checked on hellos only, so it is a door
# like the others.
import sys, os, time
exec(open(sys.argv[1] + '/harness.py').read())
from urns.log import LOG_NONE, set_loglevel
from urns import const, stamps, dstamp, lxmf, umsgpack
from urns.transport import Transport
from urns.identity import Identity
from urns.destination import Destination
from urns.packet import Packet
from urns.interfaces import Interface
from urns.link import Link
from urns.crypto.hashes import sha256
set_loglevel(LOG_NONE)
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


class Sink(Interface):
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
AIR, CHAIN, DOOR = Sink("LoRa"), Sink("Chain hub"), Sink("Wi-Fi door")
Transport.interfaces[:] = [AIR, CHAIN, DOOR]
Transport._register_control_destinations()

tmp = "/tmp/gate-test-%d" % os.urandom(2)[0]
try:
    os.mkdir(tmp)
except OSError:
    pass
dstamp._dir[0] = tmp
dstamp.COST = 10
stamps.DEST_COST_FP = 9 * 256 + 128          # 9.5: light, so the test is quick
stamps.PR_COST_FP = 6 * 256


def unregister(d):
    Transport.destinations[:] = [x for x in Transport.destinations if x is not d]


def announce_of(dest, app_data=None, stamped=True, on=AIR):
    """Another node's announce as this Stump receives it."""
    if stamped:
        dstamp.want(dest)
        while dstamp.want(dest) is None:
            dstamp.step(50)
    else:
        dstamp._stamps.pop(dest.hash.hex(), None)
        dstamp._wanted.pop(dest.hash.hex(), None)
    pkt = dest.announce(app_data=app_data, send=False)
    pkt.pack()
    p = Packet(None, pkt.raw)
    p.unpack()
    p.receiving_interface = on
    return p


def node(app="lxmf", aspect="delivery"):
    """Another node's destination: its identity, and an IN copy to announce
    from (not one of this Stump's)."""
    ident = Identity()
    d = Destination(ident, Destination.IN, Destination.SINGLE, app, aspect)
    unregister(d)
    return ident, d


# ── 1. Links: always the destination's cost, closed ───────────────────
me = Identity()
r = lxmf.LXMRouter(identity=me)
mine = r.register_delivery_identity(me, display_name="Stump")
pack = Destination(me, Destination.IN, Destination.SINGLE, "bavard", "bot")
dstamp._stamps.pop(pack.hash.hex(), None)
check("(this Stump's pack destination has no announce stamp of its own yet)", dstamp.want(pack) is None
      or not dstamp._stamps.get(pack.hash.hex()))
dstamp._stamps.pop(pack.hash.hex(), None)
pack.link_cost_fp = 4 * 256                   # a light cost, so the stamped key below is quick


def link_request(dest, pub, sig, on):
    o = Destination(dest.identity, Destination.OUT, Destination.SINGLE, "bavard", "bot")
    pk = Packet(o, pub + sig, const.PKT_LINKREQUEST)
    pk.pack()
    p = Packet(None, pk.raw)
    p.unpack()
    p.receiving_interface = on
    return p


stamps.set_mode("closed")
sig = os.urandom(32)
anykey = os.urandom(32)
while stamps.lr_ok(pack.hash, sig, anykey, pack.link_cost()):
    anykey = os.urandom(32)
Link._recent_creations = []
n0 = stamps.stats["refused_lrs"]
lk = Link(pack, link_request(pack, anykey, sig, CHAIN))
check("closed: a link without a stamped key is refused even before the destination's own stamp is made "
      "(the Bavard duet linked straight in)", lk.status == Link.CLOSED and stamps.stats["refused_lrs"] == n0 + 1,
      (lk.status, stamps.stats["refused_lrs"] - n0))
last = stamps.refusals()[0]
check("... named for /admin: a link, to which destination, by which way in",
      last["what"] == "link" and last["who"] == pack.hash.hex() and last["way"] == "Chain hub", last)
prv, pub, found = stamps.lr_key(pack.hash, sig, pack.link_cost(), 30000)
Link._recent_creations = []
lk = Link(pack, link_request(pack, pub, sig, AIR))
check("... a link whose key is stamped for its cost is taken", found and lk.status != Link.CLOSED, lk.status)
stamps.set_mode("hybrid")
Link._recent_creations = []
lk = Link(pack, link_request(pack, anykey, sig, AIR))
check("hybrid: any link, as before", lk.status != Link.CLOSED)

# ── 1b. A change of the Stump's security leaves no rights behind ──────
# (1.0.0-beta.95.) On the bench, 2 Dec: the Bavard duet linked while the
# S3 was hybrid kept going for hours after it was set to closed -- the gate
# only looked at new links. Now going closed closes every link that
# wouldn't pass it, and while closed the Stump calls no node it knows only
# from hybrid.
from urns.link import OutgoingLink
hybrid_link = lk                                      # came in unstamped while hybrid
check("(a link that came in while hybrid remembers it wasn't stamped)", lk.stamp_ok is False)
Link._recent_creations = []
good_link = Link(pack, link_request(pack, pub, sig, AIR))
check("(... and one whose key was stamped for the closed cost remembers that)", good_link.stamp_ok is True)
for l in (hybrid_link, good_link):
    l.status = Link.ACTIVE
    if l not in Transport.active_links:
        Transport.active_links.append(l)
old_peer, old_d = node("bavard", "bot")               # its announce heard while hybrid, unstamped
stamps.set_mode("hybrid")
Identity.validate_announce(announce_of(old_d, stamped=False))
new_peer, new_d = node("bavard", "bot")
Identity.validate_announce(announce_of(new_d))


def outgoing(to):
    o = object.__new__(OutgoingLink)
    o.status, o.link_id, o.pending_requests = OutgoingLink.PENDING, os.urandom(16), {}
    o.destination = Destination(to.identity, Destination.OUT, Destination.SINGLE, "bavard", "bot")
    o._channel, o.incoming_resources, o.outgoing_resources = None, [], []
    o.closed = []
    o.closed_callback = lambda link: o.closed.append(1)
    Transport.pending_links.append(o)
    return o


call_old, call_new = outgoing(old_d), outgoing(new_d)
told = []
hybrid_link.send = lambda data, context=0: told.append((bytes(data), context))   # (this harness has no AES)
stamps.set_mode("closed")
check("going closed: the link that came in unstamped while hybrid is closed (the duet that went on)",
      hybrid_link.status == Link.CLOSED, hybrid_link.status)
check("... the other side told (a link close sent on it)", told == [(hybrid_link.link_id, const.CTX_LINKCLOSE)], told)
check("... one that came in stamped for the cost stays open", good_link.status == Link.ACTIVE, good_link.status)
check("... a call this Stump made to a node known only from hybrid is closed (its pack told)",
      call_old.status == OutgoingLink.CLOSED and call_old.closed == [1])
check("... one to a node known from a stamped announce stays", call_new.status != OutgoingLink.CLOSED)
check("... each closed one named for /admin", [x["what"] for x in stamps.refusals()[:2]] == ["link closed", "link closed"],
      stamps.refusals()[:3])
check("... and counted", stamps.stats["closed_links"] == 2, stamps.stats["closed_links"])
n0 = stamps.stats["refused_calls"]
check("closed: calling a node known only from hybrid isn't allowed", not stamps.call_ok(old_d.hash)
      and stamps.stats["refused_calls"] == n0 + 1 and stamps.refusals()[0]["what"] == "call")
check("... one known from a stamped announce is", stamps.call_ok(new_d.hash))
stamps.set_mode("hybrid")
check("hybrid: any call", stamps.call_ok(old_d.hash))
stamps.set_mode("hybrid")
n0 = stamps.stats["closed_links"]
stamps.set_mode("hybrid")
check("set to hybrid again (no change of security upward): nothing closed", stamps.stats["closed_links"] == n0)
# A pack's call (Api.connect) to a node known only from hybrid, closed: refused, the pack told.
import plugins
plugins._net[0] = me
stamps.set_mode("closed")
calls = []
_ep = Transport.ensure_path
Transport.ensure_path = lambda h, go, on_timeout=None: go()
rem = plugins.Remote("bavard", old_d.hash.hex(), "bavard", ("bot",), False)
rem.on_close(lambda: calls.append("closed"))
rem.request("/hello", b"", lambda resp: calls.append(resp))
check("closed: a pack's call to a node known only from hybrid isn't made; its request fails and it's told",
      rem.link is None and None in calls and "closed" in calls, (rem.link, calls))
Transport.ensure_path = _ep
for x in (call_old, call_new):
    if x in Transport.pending_links:
        Transport.pending_links.remove(x)
stamps.set_mode("hybrid")


# ── 2. Messages: only from a sender known from a stamped announce ─────
got = []
r.register_delivery_callback(got.append)


class Pkt:
    def __init__(self, on):
        self.receiving_interface = on
        self.proved = 0

    def prove(self):
        self.proved += 1


def message_from(ident, src_hash, text, on=AIR):
    four = umsgpack.packb([time.time(), b"", text.encode(), {}])
    hashed = mine.hash + src_hash + four
    s = ident.sign(hashed + sha256(hashed))
    m = lxmf.LXMessage.unpack_from_bytes(mine.hash + src_hash + s + four)
    m.receiving_interface = on
    return m


def take(m, on=AIR):
    p = Pkt(on)
    del got[:]
    r._take_in(m, "", p)
    return bool(got), p.proved


wrover, wd = node()                           # an older Stump: announces without a stamp
s3, sd = node()                               # one that stamps
asked = []
_rp = Transport.request_path
Transport.request_path = lambda h, *a, **k: asked.append(bytes(h))

stamps.set_mode("hybrid")
check("hybrid: the older Stump's announce (no stamp) is taken", Identity.validate_announce(announce_of(wd, stamped=False)))
check("... and remembered as unstamped", wd.hash in Identity.known_destinations and not Identity.stamped(wd.hash))
check("... a stamped one, remembered as stamped", Identity.validate_announce(announce_of(sd)) and Identity.stamped(sd.hash))
delivered, proved = take(message_from(wrover, wd.hash, "hello from the Wrover"))
check("hybrid: its message is taken, as before (rrc_mesh decides by the access mode)", delivered and proved == 1)

stamps.set_mode("closed")
n0 = stamps.stats["refused_msgs"]
delivered, proved = take(message_from(wrover, wd.hash, "hello again", CHAIN), CHAIN)
check("closed: a message from a sender whose key came from an unstamped announce (heard while hybrid) stops at the gate",
      not delivered and stamps.stats["refused_msgs"] == n0 + 1)
check("... not even proved: the sender isn't told it arrived", proved == 0)
check("... its announce asked for, once", asked == [wd.hash], asked)
check("... named for /admin", stamps.refusals()[0]["what"] == "message" and stamps.refusals()[0]["who"] == wd.hash.hex()
      and stamps.refusals()[0]["way"] == "Chain hub", stamps.refusals()[0])
take(message_from(wrover, wd.hash, "and again"))
check("... asked again within the minute: not again", asked == [wd.hash], asked)
stranger, xd = node()
delivered, _ = take(message_from(stranger, xd.hash, "nobody knows me"))
check("closed: from a sender never heard (nothing to check it with): stops at the gate", not delivered)
delivered, proved = take(message_from(s3, sd.hash, "stamped, from the S3"))
check("closed: from a sender known from a stamped announce: taken and proved", delivered and proved == 1)
check("closed: the older Stump's announce is refused, by the chain too (a door like the others)",
      not Identity.validate_announce(announce_of(wd, stamped=False, on=CHAIN))
      and stamps.refusals()[0]["what"] == "announce" and stamps.refusals()[0]["way"] == "Chain hub")
check("... and it stays unstamped (its key isn't worth more for being heard again)", not Identity.stamped(wd.hash))
check("once it announces with a stamp (updated), it's stamped", Identity.validate_announce(announce_of(wd)) and Identity.stamped(wd.hash))
delivered, _ = take(message_from(wrover, wd.hash, "updated now"))
check("... and its messages are taken", delivered)
check("closed: an unstamped announce from it now is refused and changes nothing",
      not Identity.validate_announce(announce_of(wd, stamped=False)) and Identity.stamped(wd.hash))
stamps.set_mode("hybrid")
Identity.validate_announce(announce_of(wd, stamped=False))
check("hybrid, an unstamped announce from it: back to unstamped (what its last announce was)", not Identity.stamped(wd.hash))
stamps.set_mode("closed")

# ── 3. The propagation node's own deliveries go through the gate too ──
import propagation
propagation._router = r
propagation.stats.setdefault("local", 0)
four = umsgpack.packb([time.time(), b"", b"left at the mailbox", {}])
hashed = mine.hash + xd.hash + four
lxm_plain = xd.hash + stranger.sign(hashed + sha256(hashed)) + four
lxm = mine.hash + lxm_plain


class Opened:                                 # (this harness has no AES: the decryption is taken as done)
    def decrypt(self, c):
        return c


del got[:]
n0 = stamps.stats["refused_msgs"]
propagation._deliver_here(lxm, Opened(), False)
check("closed: a message left at this Stump's propagation node by a sender it can't vouch for: refused there too "
      "(that path went straight to the chat)", not got and stamps.stats["refused_msgs"] == n0 + 1, (got, stamps.stats["refused_msgs"] - n0))

# ── 4. #lora-mesh broadcasts between Stumps ───────────────────────────
import rrc, rrc_mesh
rrc.LORA_NONE[0] = False
rrc.reset()


class Router:
    peers = {}
    delivery_destination = mine

    def send_message(self, *a, **k):
        pass


rrc_mesh._lb["router"] = Router()
boot = b"\x01\x02\x03\x04"


def lb(ident, h, seq, text):
    s = ident.sign(rrc_mesh._lb_signed(h, boot, seq, text))
    return umsgpack.packb([b"lb1", h, boot, seq, text, s])


def lines():
    return [m["body"] for m in rrc.since(rrc.MESH_ROOM, 0) if m.get("kind") != "system"]


old, od = node()
stamps.set_mode("hybrid")
Identity.validate_announce(announce_of(od, stamped=False))
rrc.mark_stump(od.hash.hex())
stamps.set_mode("closed")


class On:
    receiving_interface = AIR


n0 = stamps.stats["refused_lbs"]
rrc_mesh._lb_in(lb(old, od.hash, 1, "<ann> from an older Stump"), On())
check("closed: a broadcast signed by a Stump known only from an unstamped announce: not shown",
      "from an older Stump" not in lines() and stamps.stats["refused_lbs"] == n0 + 1, lines())
Identity.validate_announce(announce_of(od))
rrc_mesh._lb_in(lb(old, od.hash, 2, "<ann> stamped now"), On())
check("... once its announce is stamped: shown", "stamped now" in lines(), lines())

# ── 5. On flash: the stamped mark is kept; an older file reads unstamped ─
Identity.storagepath = tmp
Identity.save_known_destinations()
keep = dict(Identity.known_destinations)
Identity.known_destinations.clear()
Identity.load_known_destinations()
check("saved and loaded: who announced with a stamp is still known so", Identity.stamped(sd.hash) and Identity.stamped(od.hash)
      and not Identity.stamped(xd.hash))
import json
with open(tmp + "/known_destinations.json") as f:
    data = json.load(f)
for k in data:
    data[k] = data[k][:4]                     # as beta.93 wrote it
with open(tmp + "/known_destinations.json", "w") as f:
    json.dump(data, f)
Identity.known_destinations.clear()
Identity.load_known_destinations()
check("a file from before beta.94 loads, everyone unstamped until they announce again",
      sd.hash in Identity.known_destinations and not Identity.stamped(sd.hash))
Identity.known_destinations.clear()
Identity.known_destinations.update(keep)
check("this Stump's own destinations count as known (its own messages, its own broadcasts)", Identity.stamped(mine.hash))

# ── 6. /admin names what the gate refused ─────────────────────────────
import admin_web, i18n
T = lambda k, **kw: i18n.t(k, "en", **kw)
html = admin_web._stamps_telemetry(T, "en")
check("/admin, closed: the counts include messages and broadcasts",
      "Refused without a stamp" in html and "message(s)" in html and "broadcast(s)" in html, html[-600:])
check("... and the last refusals, newest first, with the way in and how long ago",
      "Last refused" in html and "#lora-mesh broadcast from" in html and "by LoRa" in html and "ago" in html, html[-900:])
line = admin_web._refused_lines(T, "en", [{"what": "link", "who": pack.hash.hex(), "way": "Chain hub", "age_s": 125}])
check("... a link named by this Stump's destination it was for", line.startswith("link to bavard.bot &lt;" + pack.hash.hex()[:8])
      and "by Chain hub" in line and "2 min ago" in line, line)
stamps.set_mode("hybrid")
check("hybrid: no refusals listed", "Last refused" not in admin_web._stamps_telemetry(T, "en"))

Transport.request_path = _rp
for f in (dstamp.STAMPS_FILE, dstamp.WANTED_FILE, "known_destinations.json"):
    try:
        os.remove(tmp + "/" + f)
    except OSError:
        pass
print("FAILURES:", FAIL)
