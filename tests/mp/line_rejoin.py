# A cut line, whole again (1.0.0-beta.101). Bench, 8 Dec, both Stumps on
# beta.100: every word of Bavard's long répliques arrived, but as four or
# five lines each starting "<Bavard-vm7q@LaBuche>", cut mid-word ("je n" /
# "e me dédis"). Now cut at a space, and to a Stump whose beacon says "lj"
# each piece is marked "[+id 2/4] ": that Stump holds them and shows one
# line. A piece lost: after a minute, what came is shown with "…".
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady
import time
import rrc, rrc_mesh, discovery
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


rrc.reset()
rrc.open_chain_room()
LONG = ("[2026-12-08 20:41:21.560Z] Le Misanthrope IV, 1 · PHILINTE — «Non, messieurs, disoit-il, je ne me dédis point. "
        "/ »Et tomberai d'accord de tout, hors de ce point. / »De quoi s'offense-t-il? et que veut-il me dire? / »Y va-t-il "
        "de sa gloire à ne pas bien écrire? / »Que lui fait mon avis, qu'il a pris de travers? / »On peut être honnête "
        "homme, et faire mal des vers:")
LINE = "<Bavard-vm7q> " + LONG

# Cut at a space, for everyone
plain = rrc_mesh._radio_pieces([LINE])
flat = "\n".join(plain).split("\n")
check("cut in pieces, each with its nick, all the words", len(flat) > 2 and all(l.startswith("<Bavard-vm7q> ") for l in flat)
      and "".join(l[len("<Bavard-vm7q> "):] for l in flat) == LONG, flat)
check("... at a space: no word split between two pieces (it was \"je n\" / \"e me dédis\"), the space starting the next",
      all(l[len("<Bavard-vm7q> "):].startswith(" ") for l in flat[1:]) and not any(l.endswith(" ") for l in flat),
      [l[-12:] for l in flat])
check("... and no piece is marked for a Stump that doesn't put them back together", "[+" not in "\n".join(plain))

# Marked for one that does
marked = rrc_mesh._radio_pieces([LINE], joined=True)
mflat = "\n".join(marked).split("\n")
of = len(mflat)
check("marked pieces: \"<nick> [+id n/of] \", the same id, in order",
      of > 2 and all(l.startswith("<Bavard-vm7q> [+") for l in mflat)
      and len(set(l.split(" ")[1] for l in mflat)) == 1
      and [l.split(" ")[2].rstrip("]") for l in mflat] == ["%d/%d" % (i + 1, of) for i in range(of)], mflat)
check("... every text still one packet", all(len(t.encode()) <= rrc_mesh.RADIO_CHUNK for t in marked),
      [len(t.encode()) for t in marked])
check("... a short line isn't marked", rrc_mesh._radio_pieces(["<bob> hi"], joined=True) == ["<bob> hi"])

# Received: one line
LAPTOP = 'ab' * 16
peer = {"nick": "LaBuche", "room": "wifi-mesh", "stump": True}


def last_id():
    """Where the room is now (its newest line's id): a room keeps its last
    60 lines only, so counting them stops working after a while."""
    m = rrc.since("wifi-mesh", 0)
    return m[-1]["id"] if m else 0


def arrive(text):
    """A packet's text as the other Stump reads it: on_message trims it
    (content_as_string().strip()). Leaving that out hid "bonnesorte"
    (bench, 8 Dec, beta.101)."""
    rrc_mesh._from_stump(LAPTOP, peer, text.strip(), None, "#wifi-mesh")


def last_posts(n):
    return [(m["nick"], m["body"]) for m in rrc.since("wifi-mesh", 0)][-n:]


before = last_id()
for t in marked:
    arrive(t)
got = rrc.since("wifi-mesh", before)
check("received: one line, whole, under its nick@stump (it was four or five)",
      len(got) == 1 and got[0]["nick"] == "Bavard-vm7q@LaBuche" and got[0]["body"] == LONG, [(m["nick"], m["body"][:40]) for m in got])

marked = rrc_mesh._radio_pieces([LINE], joined=True)
before = last_id()
for t in reversed(marked):
    arrive(t)
got = rrc.since("wifi-mesh", before)
check("... in any order", len(got) == 1 and got[0]["body"] == LONG)

ACT = "* bob " + LONG
before = last_id()
for t in rrc_mesh._radio_pieces([ACT], joined=True):
    arrive(t)
got = rrc.since("wifi-mesh", before)
check("... an action too", len(got) == 1 and got[0]["body"] == LONG and got[0].get("kind") == "action", got[-1:])

ORGON = ("<Bavard-vm7q> [2026-12-08 21:52:43.815Z] Le Tartuffe I, 5 · ORGON — Dorine... Mon beau-frère, attendez, je vous "
         "prie. / Vous voulez bien souffrir, pour m'ôter de souci, / Que je m'informe un peu des nouvelles d'ici. / Tout "
         "s'est-il, ces deux jours, passé de bonne sorte? / Qu'est-ce qu'on fait céans? comme est-ce qu'on s'y porte?")
before = last_id()
for t in rrc_mesh._radio_pieces([ORGON], joined=True):
    arrive(t)
got = rrc.since("wifi-mesh", before)
check("the bench's ORGON line, through the trim a message gets: whole, every space kept (it read \"bonnesorte\")",
      len(got) == 1 and got[0]["body"] == ORGON[len("<Bavard-vm7q> "):], [m["body"] for m in got])
for k in range(40):
    # As long as a line can be (rrc.MAX_MESSAGE_LEN), words of every length
    line = ("<b> " + " ".join(("mot%d" % (i * 7 + k)) * (1 + (i + k) % 5) for i in range(60)))[:4 + rrc.MAX_MESSAGE_LEN].rstrip()
    before = last_id()
    for t in rrc_mesh._radio_pieces([line], joined=True):
        arrive(t)
    got = rrc.since("wifi-mesh", before)
    if not (len(got) == 1 and got[0]["body"] == line[4:]):
        break
check("... and 40 long lines of every word length, the same", len(got) == 1 and got[0]["body"] == line[4:],
      (k, [m["body"][:80] for m in got]))

# A piece lost
marked = rrc_mesh._radio_pieces([LINE], joined=True)
mflat = "\n".join(marked).split("\n")
before = last_id()
for i, l in enumerate(mflat):
    if i != 1:
        arrive(l)
check("a piece missing: nothing shown yet (held)", not rrc.since("wifi-mesh", before) and len(rrc_mesh._joins) == 1)
rrc_mesh.rejoin_tick(steady.s() + 30)
check("... still held at 30 s", not rrc.since("wifi-mesh", before))
rrc_mesh.rejoin_tick(steady.s() + rrc_mesh.JOIN_WAIT_S + 1)
got = rrc.since("wifi-mesh", before)
first, third = mflat[0].split("] ", 1)[1], mflat[2].split("] ", 1)[1]
check("... after a minute: what came, \"…\" where the piece is (never vanishes quietly)",
      len(got) == 1 and got[0]["body"].startswith(first.strip()) and " … " in got[0]["body"] and third.strip() in got[0]["body"]
      and not rrc_mesh._joins, [m["body"][:120] for m in got])

# Held lines are bounded
for k in range(rrc_mesh.JOIN_HELD_MAX + 5):
    t = rrc_mesh._radio_pieces(["<n%d> %s" % (k, LONG)], joined=True)[0]
    rrc_mesh._from_stump(LAPTOP, peer, t, None, "#wifi-mesh")
check("no more than a few cut lines held at once (the oldest filed as they are)", len(rrc_mesh._joins) <= rrc_mesh.JOIN_HELD_MAX)
rrc_mesh.rejoin_tick(steady.s() + 999)

# Something that only looks like a mark is a line
before = last_id()
rrc_mesh._from_stump(LAPTOP, peer, "<zoe> [+ this is just how I write", None, "#wifi-mesh")
rrc_mesh._from_stump(LAPTOP, peer, "<zoe> [+xx 9/3] nine of three", None, "#wifi-mesh")
got = rrc.since("wifi-mesh", before)
check("a line that only looks like a mark is shown as it is", len(got) == 2 and got[0]["body"] == "[+ this is just how I write"
      and got[1]["body"] == "[+xx 9/3] nine of three", [m["body"] for m in got])

# Said in the beacon; the wifi road marks for such a Stump only
check("this Stump's beacon says it puts a cut line back together (\"lj\")", discovery.caps().get("lj") == 1)


class ChainHubInterface:
    pass


from urns.transport import Transport
Transport.path_table[bytes.fromhex(LAPTOP)] = [0, b'', 1, 0, ChainHubInterface(), None, 0]


class Router:
    peers = {}
    delivery_destination = None


discovery.heard(LAPTOP, "LaBuche", [], {"p": 2, "r": "1.0.0-beta.100", "np": 1})
del rrc_mesh._send_queue[:]
rrc_mesh._queue_wifi(Router(), LAPTOP, [LINE], "#wifi-mesh")
check("to a Stump before beta.101: plain pieces (cut at a space)", "[+" not in "\n".join(x[2] for x in rrc_mesh._send_queue)
      and len(rrc_mesh._send_queue) > 1)
discovery.heard(LAPTOP, "LaBuche", [], {"p": 2, "r": "1.0.0-beta.101", "np": 1, "lj": 1})
del rrc_mesh._send_queue[:]
rrc_mesh._queue_wifi(Router(), LAPTOP, [LINE], "#wifi-mesh")
check("... to one whose beacon says \"lj\": marked", all("] " in x[2] and "[+" in x[2] for x in rrc_mesh._send_queue))
del rrc_mesh._send_queue[:]
print('FAILURES:', FAIL)
