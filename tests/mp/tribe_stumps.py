# TribeNet, step 2 (1.0.0-beta.174): several Stumps, one tribe, on the board.
# This Stump is Oak; what Elm says is made here by hand, so that it can lie:
# no code, another one, a message played again, an old version of a thing.
# Real Stumps together: tests/pc/pc_tribe_test.py.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady
import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import rrc, rrc_mesh, i18n, plugins, profiles, mods, guard, frontier, discovery
frontier.reset(ROOT + '/frontier.json')
mods.reset(ROOT + '/mods.json')
profiles.reset(ROOT + '/profiles.json')
plugins.load_all()
from tribenet import gate, install, tribe
gate.reset(ROOT + '/tribenet.json')
OAK, ELM, FIR = '11' * 16, 'ee' * 16, 'ff' * 16
rrc.NODE.update({'name': 'Oak', 'lxmf': OAK})
guard.allow = lambda *a, **k: True            # (speed limits have their own tests)
FAIL, SKIP, SENT, MET = [], [0], [], []
_s = steady.s
steady.s = lambda: _s() + SKIP[0]
tribe._post = lambda h, d: SENT.append((h, json.loads(json.dumps(d)))) or True
rrc_mesh.tribe_met = lambda h, same=False: MET.append((h, same))


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:700]))
    if not c:
        FAIL.append(n)


def sent(t=None):
    """What Oak said since last asked."""
    out = [d for h, d in SENT if t is None or d.get('t') == t]
    del SENT[:]
    return out


def says(d, h=ELM):
    tribe.mail(h, json.dumps(d))


PUB = '12' * 64
rod = profiles.register('Rod', 'ab' * 32, locked='AAAA', pub=PUB)[0]
says({"t": "hi", "g": "0" * 8, "n": "a" * 16})
check("a Stump in no tribe says it's in none, and nothing else", [d["t"] for d in sent()] == ["bye"])
frontier.put({"by": "tribenet", "name": "Les Bois", "lobby": {"on": True, "room": "lobby", "wifi": True, "lora": True, "two": False}, "mods": {}})
K, G = tribe.secret(), tribe.tribe_id()
mac = tribe._mac

# -- the proof, both ways --
says({"t": "hi", "g": "0" * 8, "n": "a" * 16})
check("another tribe's Stump: not answered", sent() == [])
says({"t": "hi", "g": G, "n": "a" * 16, "b": "boot1"})
me = sent("me")[0]
check("one that says it's of this tribe is asked to prove it; Oak proves it too", me["p"] == mac(K, "me", "a" * 16, me["n"], ELM, OAK) and not tribe.proven(ELM), me)
says({"t": "ok", "p": mac("0" * 64, "ok", me["n"], "a" * 16, OAK, ELM)})
check("... with another code: still a stranger", not tribe.proven(ELM) and not frontier.stump_ok(ELM))
says({"t": "ok", "p": me["p"]})
check("... with Oak's own proof sent back: still a stranger", not tribe.proven(ELM))
says({"t": "ok", "p": mac(K, "ok", me["n"], "a" * 16, OAK, ELM)}, FIR)
check("... Elm's proof, said by Fir: Fir is a stranger", not tribe.proven(FIR))
says({"t": "ok", "p": mac(K, "ok", me["n"], "a" * 16, OAK, ELM)})
check("... with the tribe's: it's one of them", tribe.proven(ELM) and frontier.stump_ok(ELM) and MET == [(ELM, False)], MET)
d = sent("d")
check("and Oak gives the summary of what it has, with Elm's number and a count", d and d[0]["s"] == "a" * 16 and d[0]["q"] == 1, d)
check("the tribe's code is never said", K not in json.dumps(SENT) and K not in json.dumps(me))

# -- things, and their versions --
Q = [0]


def things(*e, **kw):
    Q[0] += 1
    says({"t": "e", "e": list(e), "s": kw.get("s", me["n"]), "q": kw.get("q", Q[0])}, kw.get("h", ELM))


member = lambda k: k in gate.load()["m"]
things(["m/h:" + "ab" * 16, 1, "eeeeeeee", {"n": "Kim", "by": "Eli", "a": 1}])
check("a member let in at Elm is one here", member("h:" + "ab" * 16))
things(["m/h:" + "cd" * 16, 1, "eeeeeeee", {"n": "Mal"}], s="0" * 16)
check("the wrong number: not taken, and Elm is asked to prove it anew", not member("h:" + "cd" * 16) and [d["t"] for d in sent()] == ["hi"])
things(["m/h:" + "cd" * 16, 1, "ffffffff", {"n": "Mal"}], h=FIR)
check("from a stranger: not taken", not member("h:" + "cd" * 16))
old = Q[0] + 1
things(["m/h:" + "ab" * 16, 2, "eeeeeeee", None])
check("put out at Elm: out here", not member("h:" + "ab" * 16))
things(["m/h:" + "ab" * 16, 3, "eeeeeeee", {"n": "Kim"}], q=old)
check("a message played again: not taken", not member("h:" + "ab" * 16))
things(["m/h:" + "ab" * 16, 1, "ffffffff", {"n": "Kim"}])
check("an older version, from a Stump that was off: doesn't bring them back", not member("h:" + "ab" * 16))
things(["r/h:" + "09" * 16, 1, "eeeeeeee", {"label": "Ann", "by": "admin", "op": ["main"], "mod": []}], q=Q[0] + 5)
Q[0] += 1
things(["b/main/h:" + "08" * 16, 1, "eeeeeeee", {"label": "Mal", "by": "Ann"}], q=Q[0] + 1)
m = mods._load()
check("two that overtook each other: both taken", ("h:" + "09" * 16) in m["roles"] and ("h:" + "08" * 16) in m["bans"].get("main", {}), m)
Q[0] += 10
things(["z/what", 1, "eeeeeeee", 1], ["m/zz", 1, "eeeeeeee", {}], ["m/h:x"], 7, ["s", 1, "eeeeeeee", {"lobby": 3}], ["l/main", "x", None, None])
check("things that make no sense: nothing happens", not member("zz") and frontier.settings()["name"] == "Les Bois"
      and frontier.settings()["lobby"]["room"] == "lobby")

# -- a change here, in the same moment something comes in --
tribe.tick()
sent()
gate.load()["m"]["h:" + "07" * 16] = {"n": "Lea", "by": "Rod"}
gate.save()
things(["m/h:" + "06" * 16, 1, "eeeeeeee", {"n": "Tim"}])
tribe.tick()
told = [x[0] for d in sent("e") for x in d["e"]]
check("what changed here is told all the same, and what came isn't told back", "m/h:" + "07" * 16 in told and "m/h:" + "06" * 16 not in told, told)
tribe.tick()
check("... once", sent("e") == [])

# -- the summaries --
Q[0] += 1
says({"t": "d", "b": tribe.summary(), "s": me["n"], "q": Q[0]})
check("the same summary: nothing to give", sent() == [])
Q[0] += 1
says({"t": "d", "b": "0" * len(tribe.summary()), "s": me["n"], "q": Q[0]})
got = sent()
check("another: what differs is given, and the summary in return, once", any(d["t"] == "e" for d in got) and [d.get("r") for d in got if d["t"] == "d"] == [1], [d["t"] for d in got])
every = [x for d in got if d["t"] == "e" for x in d["e"]]
check("... a removed member too, as removed", ["m/h:" + "ab" * 16, 2, "eeeeeeee", None] in every, [x for x in every if x[0][:2] == "m/"])

# -- started again --
SKIP[0] += 30                 # (Oak asked too, above: of two asking at once, one is answered)
says({"t": "hi", "g": G, "n": "c" * 16, "b": "boot1"})
two = sent("me")[0]
says({"t": "ok", "p": mac(K, "ok", two["n"], "c" * 16, OAK, ELM)})
says({"t": "hi", "g": G, "n": "d" * 16, "b": "boot2"})
three = sent("me")[0]
says({"t": "ok", "p": mac(K, "ok", three["n"], "d" * 16, OAK, ELM)})
check("proven twice since one start: the rooms go on; started again: from now", MET[1:] == [(ELM, True), (ELM, False)], MET)
sent()

# -- linking a Stump --
code = tribe.new_code(10)
n = "b" * 16
says({"t": "j", "n": n, "p": mac("AAAA-BBBB-CCCC", "join", n, FIR, OAK)}, FIR)
check("a Stump with the wrong code: no answer", sent() == [])
bare = tribe._codes[-1][0]
says({"t": "j", "n": n, "p": mac(bare, "join", n, ELM, OAK)}, FIR)
check("... with the proof another Stump made: no answer", sent() == [])
says({"t": "j", "n": n, "p": mac(bare, "join", n, FIR, OAK)}, FIR)
a = sent("jy")
check("... with the right one: the tribe's code, hidden", len(a) == 1 and a[0]["k"] != K and tribe._mask(bare, n, a[0]["k"]) == K, a)
SKIP[0] += 11 * 60
says({"t": "j", "n": n, "p": mac(bare, "join", n, FIR, OAK)}, FIR)
check("... after its time: no answer", sent() == [])

# -- leaving --
says({"t": "bye"})
check("Elm says it left: outside again", not tribe.proven(ELM) and not frontier.stump_ok(ELM) and ELM not in gate.load()["st"])
print('FAILURES', FAIL)
