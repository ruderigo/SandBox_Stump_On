# Stamps (1.0.0-beta.92): the Stump makes every stamp Reticulum 1.6 makes
# -- announces (announce_stamp), path requests and link requests -- and,
# closed, refuses other nodes' traffic without one. urns/stamps.py.
import sys, time, os
exec(open(sys.argv[1] + '/harness.py').read())
from urns.log import LOG_NONE, set_loglevel
from urns import const, stamps, dstamp
from urns.transport import Transport
from urns.identity import Identity
from urns.destination import Destination
from urns.packet import Packet
from urns.interfaces import Interface
set_loglevel(LOG_NONE)
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


def zeros(d):
    n = 0
    for b in d:
        if b == 0:
            n += 8
            continue
        while not b & 0x80:
            n += 1
            b <<= 1
        break
    return n


# ── What a stamp is worth ─────────────────────────────────────────────
# Reticulum 1.6.1's own verdicts (RNS.Stamps.stamp_valid) on stamps near
# each cost, for the material bytes(range(32)).
M = bytes(range(32))
VECTORS = [('59bae8b6e87a58f43a8a5c91be37', 832, False), ('55a4592dcc88394f27ecc6b48f12', 832, False),
           ('e62052c474d34e7a858a80c6bef8', 832, True), ('82a5c4d9044af4139516177f5d80', 832, True),
           ('4a44fddef412d0343a478cd6f3ed', 3200, False), ('148c821101661dc27494ec2716d5', 3200, False),
           ('13ca2256ba37841aedee819900e2', 3200, True), ('711c5275e94f88b54b67c36016af', 3200, True),
           ('127885f545cb8a04ccef8a248092', 4045, False), ('bac926fc56c3d6d0172afc69761b', 4045, False),
           ('d360df563b20407b442fdbf2d05e', 4045, True), ('9c1e38ec809c5da90121359d0a50', 4045, True)]
bad = [v for v in VECTORS if stamps.ok(M, bytes.fromhex(v[0]), v[1]) != v[2]]
check("a cost with a fraction (3.25, 12.5, 15.8): the same verdicts as Reticulum 1.6.1", not bad, bad)
check("the costs, in 1/256ths, are Reticulum's", (stamps.LXMF_LINK_COST_FP, stamps.LR_COST_FP, stamps.PR_COST_FP,
      stamps.DEST_COST_FP) == (832, 3200, 4045, 6016))
check("... written for people", [stamps.fp_str(x) for x in (832, 3200, 4045, 6016, 6400, 0)] == ["3.25", "12.5", "15.8", "23.5", "25", "0"],
      [stamps.fp_str(x) for x in (832, 3200, 4045, 6016, 6400, 0)])
whole = True
for i in range(200):
    s = os.urandom(14)
    z = zeros(stamps._sha256(M + s))
    for c in (1, 2, 3, 5, 8):
        if stamps.ok(M, s, c * 256) != (z >= c):
            whole = False
check("a whole cost: that many zero bits to start with", whole)
check("a cost of 0: anything passes", stamps.ok(M, b"\xff" * 14, 0))
check("on an announce: the fraction, then the whole part", stamps.fp_bytes(3200) == b"\x0c\x80" and stamps.fp_from_bytes(b"\x0c\x80") == 3200
      and dstamp.ext(b"s" * 14, 832)[-2:] == bytes((0x40, 3)))

# ── Path requests ─────────────────────────────────────────────────────


class Sink(Interface):
    def __init__(self, name):
        super().__init__(name)
        self.online = True
        self.sent = []

    def process_outgoing(self, raw):
        self.sent.append(bytes(raw))
        return True

    def __str__(self):
        return self.name


def requests(iface):
    """The path requests sent on this interface: their data."""
    out = []
    for raw in iface.sent:
        p = Packet(None, raw)
        if p.unpack() and p.destination_hash == PR_HASH:
            out.append(bytes(p.data))
    return out


def work():
    n = 0
    while stamps.pr_pending() and n < 100000:
        stamps.pr_step(50)
        n += 1


Transport.identity = Identity()
Transport.transport_enabled = True
Transport.announce_inline = True
A, B = Sink("air"), Sink("Wi-Fi door")
Transport.interfaces[:] = [A, B]
Transport._register_control_destinations()
PR_HASH = Destination.hash(None, "rnstransport", "path", "request")
stamps.set_mode("hybrid")
stamps.PR_COST_FP = 8 * 256 + 128            # 8.5: light, so the test is quick

far = bytes(range(16))
Transport.request_path(far)
check("a path request waits for its stamp: nothing sent yet", not requests(A) and stamps.pr_pending() == 1)
Transport.request_path(far)
check("... and asking again meanwhile adds nothing", stamps.pr_pending() == 1)
work()
ra, rb = requests(A), requests(B)
check("stamped, it goes out on every interface", len(ra) == 1 and len(rb) == 1, (len(ra), len(rb)))
d = ra[0] if ra else b""
check("as Reticulum 1.6 writes it: destination, our id, a tag, 0xC1 0x00 and the 14-byte stamp (64 bytes)",
      len(d) == 64 and d[:16] == far and d[16:32] == Transport.identity.hash and d[48] == 0xC1 and d[49] == 0, d.hex())
check("... the stamp is worth the cost for that destination and tag", stamps.pr_ok(d[:16], d[32:48], d[48:]))

# What isn't a stamp is checked at a real one's cost: at the light one above,
# any 14 bytes pass once in 362 (this test failed on it 8 times, December 2026).
LIGHT, REAL = stamps.PR_COST_FP, 40 * 256


def worthless(dest, tag, ext):
    stamps.PR_COST_FP = REAL
    try:
        return not stamps.pr_ok(dest, tag, ext)
    finally:
        stamps.PR_COST_FP = LIGHT


check("... and for no other tag", worthless(d[:16], bytes(16), d[48:]))
check("counted", stamps.stats["pr_made"] >= 1 and stamps.stats["pr_tries"] >= 1)
Transport.request_path(far)
work()
check("the next request has its own tag and its own stamp", len(requests(A)) == 2 and requests(A)[1][32:] != d[32:])
for i in range(stamps.PR_QUEUE_MAX + 3):
    Transport.request_path(bytes([i]) * 16)
check("no more than a few wait at once", stamps.pr_pending() == stamps.PR_QUEUE_MAX and stamps.stats["pr_dropped"] == 3,
      (stamps.pr_pending(), stamps.stats["pr_dropped"]))
work()
Transport._pr_stamping.clear()


def arrives(data, on):
    p = Packet(None, b"")
    p.receiving_interface = on
    Transport.path_request_handler(data, p)


def stamped_request(dest, tid=None):
    tag = os.urandom(16)
    got = []
    stamps.pr_want(stamps.pr_material(dest, tag), got.append)
    work()
    return dest + (tid or os.urandom(16)) + tag + stamps.pr_ext(got[0]), tag


# A request for a path we don't know, from the air: passed on at the door.
unknown = os.urandom(16)
del A.sent[:]; del B.sent[:]
Transport.discovery_path_requests.clear()
data, tag = stamped_request(unknown)
arrives(data, A)
rb = requests(B)
check("another node's stamped request is passed on with its own tag and stamp: no work here",
      len(rb) == 1 and rb[0][32:48] == tag and rb[0][48:] == data[48:] and not requests(A) and not stamps.pr_pending(),
      (len(rb), stamps.pr_pending()))
unknown2 = os.urandom(16)
del B.sent[:]
tag2 = os.urandom(16)
arrives(unknown2 + os.urandom(16) + tag2, A)
rb = requests(B)
check("hybrid: an unstamped request (Reticulum before 1.6) is passed on too, marked as unstamped (0xC1 0xFF)",
      len(rb) == 1 and rb[0][32:48] == tag2 and rb[0][48:50] == b"\xc1\xff" and rb[0][50:] == bytes(14), rb)
check("... the mark is no stamp", worthless(unknown2, tag2, rb[0][48:]))

stamps.set_mode("closed")
check("closed", stamps.mode() == "closed" and stamps.CLOSED[0])
del B.sent[:]
Transport.discovery_path_requests.clear()
n0 = stamps.stats["refused_prs"]
arrives(os.urandom(16) + os.urandom(16) + os.urandom(16), A)
arrives(os.urandom(16) + os.urandom(16), A)
u3 = os.urandom(16)
stamps.PR_COST_FP = REAL
arrives(u3 + os.urandom(16) + os.urandom(16) + stamps.pr_ext_relayed(), A)
arrives(u3 + os.urandom(16) + os.urandom(16) + stamps.pr_ext(os.urandom(14)), A)
check("closed: a request without a stamp, marked unstamped, or with a wrong one is dropped",
      not requests(B) and stamps.stats["refused_prs"] == n0 + 4, (len(requests(B)), stamps.stats["refused_prs"] - n0))
stamps.PR_COST_FP = LIGHT
data, tag = stamped_request(os.urandom(16))
arrives(data, A)
check("... a stamped one is taken", len(requests(B)) == 1)
stamps.set_mode("hybrid")

# ── Announces ─────────────────────────────────────────────────────────
tmp = "/tmp/stamps2-test-%d" % (os.urandom(2)[0])
try:
    os.mkdir(tmp)
except OSError:
    pass
dstamp._dir[0] = tmp
dstamp.COST = 10
stamps.DEST_COST_FP = 9 * 256 + 128          # 9.5, light


def announce_of(dest, app_data=b"Aleph node", bare=False):
    if bare:                                  # (the maker may have stamped it meanwhile: it works on whatever is listed)
        dstamp._stamps.pop(dest.hash.hex(), None)
    pkt = dest.announce(app_data=app_data, send=False)
    pkt.pack()
    p = Packet(None, pkt.raw)
    p.unpack()
    return p


def stamped_dest(app="nomadnetwork", aspect="node"):
    d = Destination(Identity(), Destination.IN, Destination.SINGLE, app, aspect)
    Transport.destinations[:] = [x for x in Transport.destinations if x is not d]
    dstamp.want(d)
    while dstamp.want(d) is None:
        dstamp.step(50)
    return d


plain = Destination(Identity(), Destination.IN, Destination.SINGLE, "nomadnetwork", "node")
Transport.destinations[:] = [x for x in Transport.destinations if x is not plain]
check("hybrid: an announce without a stamp is taken", Identity.validate_announce(announce_of(plain, bare=True)))
st = stamped_dest()
p = announce_of(st)
check("... and a stamped one; it asks nothing of links (cost 0), so none is kept",
      Identity.validate_announce(p) and st.hash not in Identity.link_costs and p.data[-2:] == b"\x00\x00")

stamps.set_mode("closed")
plain2 = Destination(Identity(), Destination.IN, Destination.SINGLE, "nomadnetwork", "node")
Transport.destinations[:] = [x for x in Transport.destinations if x is not plain2]
n0 = stamps.stats["refused_announces"]
check("closed: an announce without a stamp is refused", not Identity.validate_announce(announce_of(plain2, bare=True))
      and plain2.hash not in Identity.known_destinations and stamps.stats["refused_announces"] == n0 + 1)
check("... from a node already known too", not Identity.validate_announce(announce_of(plain, bare=True)))
st2 = stamped_dest()
p = announce_of(st2)
check("... a stamped one is taken, its name read without the stamp",
      Identity.validate_announce(p) and Identity.recall_app_data(st2.hash) == b"Aleph node")
check("closed, our own destinations still ask nothing of links (1.0.0-beta.98: admitted at the door, a node "
      "isn't asked again on each link): the announce says 0", p.data[-2:] == b"\x00\x00" and st2.hash not in Identity.link_costs,
      (p.data[-2:], Identity.link_costs.get(st2.hash)))
# Another node's announce asking a link cost (Reticulum's 12.5, LXMF's 3.25
# for a mailbox) is still read and kept: this Stump stamps its calls to it.
st2.link_cost = lambda: 3200
p = announce_of(st2)
check("another node that asks 12.5 of links: said in its announce, read and kept by who hears it",
      p.data[-2:] == bytes((0x80, 12)) and Identity.validate_announce(p) and Identity.link_costs.get(st2.hash) == 3200,
      (p.data[-2:], Identity.link_costs.get(st2.hash)))
del st2.link_cost
mb = stamped_dest("lxmf", "delivery")
mb.link_cost = lambda: 832
p = announce_of(mb, None)
check("... 3.25 for a mailbox, as LXMF asks", p.data[-2:] == bytes((0x40, 3)) and Identity.validate_announce(p)
      and Identity.link_costs.get(mb.hash) == 832)
del mb.link_cost
dstamp.COST = 1                               # a stamp worth almost nothing
weak = stamped_dest()
while stamps.ok(dstamp.material(weak), dstamp.want(weak), stamps.DEST_COST_FP):
    weak = stamped_dest()
dstamp.COST = 10
p = announce_of(weak)
n0 = stamps.stats["refused_announces"]
check("... a stamp that isn't worth the cost is refused like none",
      p.data[-18] == 0xC1 and not Identity.validate_announce(p) and stamps.stats["refused_announces"] == n0 + 1)
stamps.set_mode("hybrid")
p = announce_of(st2)
check("hybrid again: our announces ask nothing of links, and who hears it forgets the cost",
      p.data[-2:] == b"\x00\x00" and Identity.validate_announce(p) and st2.hash not in Identity.link_costs)

# ── Link requests ─────────────────────────────────────────────────────
from urns.link import Link, OutgoingLink
import urns.link as linkmod
sig = os.urandom(32)
prv, pub, found = stamps.lr_key(mb.hash, sig, 832, 20000)
check("a link key that is a stamp worth 3.25 for this destination", found and stamps.lr_ok(mb.hash, sig, pub, 832)
      and prv.public_key().public_bytes() == pub)
check("... and not for another", not stamps.lr_ok(os.urandom(16), sig, pub, 20 * 256))
prv, pub, found = stamps.lr_key(mb.hash, sig, 40 * 256, 30)
check("a cost out of reach: past the time limit the last key is given, unstamped", not found and len(pub) == 32)

del A.sent[:]; del B.sent[:]
out = Destination(mb.identity, Destination.OUT, Destination.SINGLE, "lxmf", "delivery")
Identity.link_costs[out.hash] = 832
l = OutgoingLink(out)
check("a link to a destination that asks 3.25 goes with a stamped key",
      l.stamped is True and stamps.lr_ok(out.hash, l._sig_pub_bytes, l._pub_bytes, 832))
Identity.link_costs.pop(out.hash, None)
l2 = OutgoingLink(out)
check("... to one that asks nothing: an ordinary key", l2.stamped is None and l2.stamp_cost == 0)
for x in (l, l2):
    if x in Transport.pending_links:
        Transport.pending_links.remove(x)


def link_request(dest, pub, sig):
    o = Destination(dest.identity, Destination.OUT, Destination.SINGLE, dest._app_name, "delivery" if dest._app_name == "lxmf" else "node")
    pk = Packet(o, pub + sig, const.PKT_LINKREQUEST)
    pk.pack()
    p = Packet(None, pk.raw)
    p.unpack()
    p.receiving_interface = A
    return p


stamps.set_mode("closed")
Link._recent_creations = []
n0 = stamps.stats["refused_lrs"]
anykey = os.urandom(32)
while stamps.lr_ok(mb.hash, sig, anykey, 3200):
    anykey = os.urandom(32)
lk = Link(mb, link_request(mb, anykey, sig))
check("closed: a link request whose key is no stamp is taken (1.0.0-beta.98: no stamp asked of links; "
      "an identified caller must be admitted, tests/mp/gate.py)",
      lk.status != Link.CLOSED and stamps.stats["refused_lrs"] == n0, lk.status)
fresh = Destination(Identity(), Destination.IN, Destination.SINGLE, "nomadnetwork", "node")
Link._recent_creations = []
lk = Link(fresh, link_request(fresh, anykey, sig))
check("... to a destination without its own announce stamp yet too", lk.status != Link.CLOSED)
stamps.set_mode("hybrid")
Link._recent_creations = []
lk = Link(mb, link_request(mb, anykey, sig))
check("hybrid: any link request is taken", lk.status != Link.CLOSED)

# Every destination it announces, listed from the start (1.0.0-beta.95):
# a pack's door is listed before its first announce, so a flasher can make
# all the stamps right after the first start.
import json
door = Destination(Identity(), Destination.IN, Destination.SINGLE, "bavard", "bot")   # never announced
out = Destination(Identity(), Destination.OUT, Destination.SINGLE, "lxmf", "delivery")
check("(the door hasn't announced: not listed yet)", door.hash.hex() not in dstamp._wanted)
added = dstamp.want_all()
check("want_all: a destination that hasn't announced yet is listed", door.hash.hex() in dstamp._wanted and added >= 1, added)
check("... with its stamp material", dstamp._wanted[door.hash.hex()] == dstamp.material(door))
check("... an outgoing one (another node's) and a plain one aren't",
      out.hash.hex() not in dstamp._wanted and not any(d.hash.hex() in dstamp._wanted for d in Transport.destinations
                                                       if d.type == Destination.PLAIN))
with open(tmp + "/" + dstamp.WANTED_FILE) as f:
    check("... and the list on flash has it, for Arborist and the Provisioner", door.hash.hex() in json.load(f))
check("want_all again: nothing new, nothing written", dstamp.want_all() == 0)
held = dstamp._dir[0]
dstamp._dir[0] = None
d2 = Destination(Identity(), Destination.IN, Destination.SINGLE, "tavern", "room")
dstamp.want_all()
dstamp._dir[0] = held
d3 = Destination(Identity(), Destination.IN, Destination.SINGLE, "simple", "door")
dstamp.want_all()
with open(tmp + "/" + dstamp.WANTED_FILE) as f:
    listed = json.load(f)
check("one listed before the folder was known is still written once it is",
      d2.hash.hex() in listed and d3.hash.hex() in listed, sorted(listed))

for f in (dstamp.STAMPS_FILE, dstamp.WANTED_FILE):
    try:
        os.remove(tmp + "/" + f)
    except OSError:
        pass
print("FAILURES", FAIL)
