# Sealed DMs between Stumps (1.0.0-beta.147, E4 part C): the key of someone
# on another Stump is asked for when it's needed, only of a Stump whose
# beacon says it answers ("ks"); an answer is believed only from the Stump
# that was asked; a sealed DM leaves sealed, whole, and arrives with whoever
# holds its key, or waits for them.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady
import rrc, rrc_mesh, discovery, i18n
from urns.identity import Identity
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


H, OTHER = 'ab' * 16, 'cd' * 16
peer = {"nick": "LaBuche", "room": "wifi-mesh", "stump": True}
other = {"nick": "Evil", "room": "wifi-mesh", "stump": True}
A = 'v' + 'a' * 20
i18n.set_lang(A, 'en')
NOW = [1000]
steady.s = lambda: NOW[0]


class Router:
    peers = {}
    delivery_destination = None


R = Router()
rrc_mesh._the_router[0] = R
Q = rrc_mesh._send_queue


def web(path, body=b'', who=None, method=None):
    s, ct, b = req(path, body=body, headers=('Cookie: stump_v=' + who,) if who else (), method=method)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, b


def sent():
    out = [(x[1].hex(), x[2]) for x in Q]
    del Q[:]
    return out


def sealed_for(pub, n=880):
    return rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(pub) + bytes([7]) * n)


web('/rrc/send', b'/nick alice', A, 'POST')
rrc_mesh._remote_seen(H, "Rod", "LaBuche")
rod = Identity().get_public_key()
line = "[KEY] Rod " + rrc._b64(data=rod)
del Q[:]

check("this Stump's beacon says it answers key questions (\"ks\")", discovery.caps().get("ks") == 1)
discovery.heard(H, "LaBuche", [], {"p": 2, "r": "1.0.0-beta.146", "np": 1, "lj": 1})
s, d = web('/rrc/key?nick=Rod@LaBuche', who=A)
check("a Stump before beta.147: never asked (it would post the line in a room)", s.startswith('404') and not d.get("asking") and not sent(), (s, d))

discovery.heard(H, "LaBuche", [], {"p": 2, "r": "1.0.0-beta.147", "np": 1, "lj": 1, "ks": 1})
# Its beacon missed (1.0.0-beta.148): asked all the same, under a title an older Stump drops
kept = discovery._known.pop(H)
rrc_mesh._rkeys.clear()
s, d = web('/rrc/key?nick=Rod@LaBuche', who=A)
item = Q[-1] if Q else None
check("no beacon heard from that Stump yet: asked all the same", d.get("asking") is True and item and item[2] == "[KEY?] Rod" and item[3] == rrc_mesh.KEY_TITLE, (d, item))
sent()
discovery._known[H] = kept
rrc_mesh._rkeys.clear()
n0 = [len(rrc.since(r, 0)) for r in ("main", "wifi-mesh", "lora-mesh")]
rrc_mesh._from_stump(H, peer, "[NEWER?] Rod", R, rrc_mesh.KEY_TITLE)
check("... a line a Stump doesn't know, under that title: in no room", [len(rrc.since(r, 0)) for r in ("main", "wifi-mesh", "lora-mesh")] == n0)
rrc_mesh._from_stump(H, peer, line, R)
s, d = web('/rrc/key?nick=Rod@LaBuche', who=A)
check("an answer nobody asked for is ignored; the DM opened: their Stump is asked", s.startswith('404') and d.get("asking") is True
      and sent() == [(H, "[KEY?] Rod")], (s, d))
web('/rrc/key?nick=Rod@LaBuche', who=A)
check("... once, however often the page looks", not sent())
rrc_mesh._from_stump(OTHER, other, line, R)
check("another Stump answering in its place: ignored", web('/rrc/key?nick=Rod@LaBuche', who=A)[1].get("asking") is True)
before = len(rrc.since("wifi-mesh", 0))
rrc_mesh._from_stump(H, peer, "[KEY] Rod AAAA", R)
rrc_mesh._from_stump(H, peer, "[KEY] Rod %%%%", R)
check("not a key: ignored", web('/rrc/key?nick=Rod@LaBuche', who=A)[1].get("asking") is True)
for l in rrc_mesh._radio_pieces([line], joined=True):
    rrc_mesh._from_stump(H, peer, l, R)
s, d = web('/rrc/key?nick=rod@labuche', who=A)
check("the answer: his key and address, under nick@Stump", s.startswith('200') and d == {
    "nick": "Rod@LaBuche", "pub": rod.hex(), "addr": rrc._lxmf_address(rod).hex()}, (s, d))
check("... and nothing in the room", len(rrc.since("wifi-mesh", 0)) == before)
NOW[0] += rrc_mesh.KEY_FRESH_S + 1
s, d = web('/rrc/key?nick=Rod@LaBuche', who=A)
check("two minutes later: asked again, the known one used meanwhile", s.startswith('200') and sent() == [(H, "[KEY?] Rod")])

# No key, no answer
rrc_mesh._remote_seen(H, "carol", "LaBuche")
web('/rrc/key?nick=carol@LaBuche', who=A)
rrc_mesh._from_stump(H, peer, "[KEY] carol -", R)
s, d = web('/rrc/key?nick=carol@LaBuche', who=A)
check("someone with no key: said, not asked for ever", s.startswith('404') and not d.get("asking"), d)
rrc_mesh._remote_seen(H, "dave", "LaBuche")
web('/rrc/key?nick=dave@LaBuche', who=A)
NOW[0] += rrc_mesh.KEY_WAIT_S + 1
check("no answer: the page stops waiting after 20 s", not web('/rrc/key?nick=dave@LaBuche', who=A)[1].get("asking"))
check("nobody known by that name: gone", web('/rrc/key?nick=zed@LaBuche', who=A)[1].get("gone") is True)
check("... and someone here without a key: neither", web('/rrc/key?nick=alice', who=A)[1] == {"error": "unknown"})
sent()

# Out
S = sealed_for(rod)
s, d = web('/rrc/send', ('/msg Rod@LaBuche ' + S).encode(), A, 'POST')
check("a sealed DM to him: sent on, not kept here", d["replies"] == ["[DM] <alice>: " + S] and not rrc._held, d)
out = rrc_mesh._remote_dm_lines(H)
check("... it leaves as it is, sealed", out == ["[DM>Rod] <alice> " + S], out)
s, d = web('/rrc/send', ('/msg zed@LaBuche ' + sealed_for(Identity().get_public_key())).encode(), A, 'POST')
check("a sealed DM to nobody known there: said, not kept for ever", not rrc._held and "[DM]" not in d["replies"][0], d)

LONGNAME, LONGSTUMP = "N" * 16, "S" * 16
rrc_mesh._remote_seen(H, LONGNAME, LONGSTUMP)
S = sealed_for(rod, 1403)
web('/rrc/send', ('/msg %s@%s ' % (LONGNAME, LONGSTUMP) + S).encode(), A, 'POST')
out = rrc_mesh._remote_dm_lines(H)
check("the longest seal (%d) to the longest name@Stump: not cut" % len(S), 1885 <= len(S) <= rrc.SEALED_MAX_LEN
      and out == ["[DM>%s] <alice> " % LONGNAME + S], (len(S), [len(l) for l in out]))

# In
alice = Identity()
cid = rrc.find_client_by_nick("alice")
ch = web('/rrc/key?me=1', who=A)[1]["challenge"]
web('/rrc/key', (alice.get_public_key().hex() + ' ' + alice.sign(("stump-key:" + ch).encode()).hex()).encode(), A, 'POST')
S = sealed_for(alice.get_public_key())
pieces = "\n".join(rrc_mesh._radio_pieces(["[DM>alice] <Rod> " + S], joined=True)).split("\n")
for l in pieces:
    rrc_mesh._from_stump(H, peer, l.strip(), R)
got = [(m["nick"], m["body"]) for m in rrc.dms_since(cid, 0)]
check("one for alice, cut in %d pieces on the way: whole, from Rod@LaBuche" % len(pieces), len(pieces) > 1 and got == [("Rod@LaBuche", S)],
      [(n, len(b)) for n, b in got])
sent()
OLD = Identity().get_public_key()
S = sealed_for(OLD, 80)
rrc_mesh._from_stump(H, peer, "[DM>alice] <Rod> " + S, R)
check("sealed to a key she no longer has: kept sealed", [h["body"] for h in rrc._held.get(rrc._lxmf_address(OLD).hex(), [])] == [S])
check("... and their Stump told her key now", sent() == [(H, "[KEY] alice " + rrc._b64(data=alice.get_public_key()))])

# Asked
rrc_mesh._from_stump(H, peer, "[KEY?] alice", R)
check("asked for alice's key: answered", sent() == [(H, "[KEY] alice " + rrc._b64(data=alice.get_public_key()))])
rrc_mesh._from_stump(H, peer, "[KEY?] nobody", R)
check("... for someone without one: \"-\"", sent() == [(H, "[KEY] nobody -")])
for i in range(60):
    rrc_mesh._from_stump(OTHER, other, "[KEY?] alice", R)
check("... a flood of questions: a few answers only", len(sent()) <= 21)
sent()
# A new nick (1.0.0-beta.150): told where someone writes with them, and followed
web('/rrc/send', b'/nick alicia', A, 'POST')
out = [(x[1].hex(), x[2], x[3]) for x in Q]
check("alice's new nick: told to the Stumps where someone writes with her", (H, "[NICK] alice alicia", rrc_mesh.KEY_TITLE) in out
      and not [o for o in out if o[0] == '77' * 16], out)
sent()
web('/rrc/send', b'/nick alice', A, 'POST')
check("... and the next one", (H, "[NICK] alicia alice") in sent())
web('/rrc/send', ('/msg Rod@LaBuche ' + sealed_for(rod, 60)).encode(), A, 'POST')
rrc_mesh._remote_dm_lines(H)
n0 = len(rrc.since("wifi-mesh", 0))
rrc_mesh._from_stump(H, peer, "[NICK] Rod Rodrigo", R, rrc_mesh.KEY_TITLE)
s, d = web('/rrc/key?nick=Rodrigo@LaBuche', who=A)
check("Rod is Rodrigo now, on LaBuche: the same contact, his key known at once", s.startswith('200') and d["pub"] == rod.hex(), (s, d))
check("... the old name gone, the pages told, nothing in a room", web('/rrc/key?nick=Rod@LaBuche', who=A)[1].get("gone") is True
      and web('/rrc/poll?room=main&since=0', who=A)[1]["renamed"].get("Rod@LaBuche") == "Rodrigo@LaBuche"
      and len(rrc.since("wifi-mesh", 0)) == n0)
check("... what was sent isn't sent again", rrc_mesh._remote_dm_lines(H) == [])
web('/rrc/send', ('/msg Rodrigo@LaBuche ' + sealed_for(rod, 61)).encode(), A, 'POST')
check("... the next DM goes to the new name", [l[:20] for l in rrc_mesh._remote_dm_lines(H)] == ["[DM>Rodrigo] <alice>"])
for bad in ("[NICK] Rodrigo", "[NICK] Rodrigo a b", "[NICK] Rodrigo <b>", "[NICK] nobody else"):
    rrc_mesh._from_stump(H, peer, bad, R)
rrc_mesh._from_stump(OTHER, other, "[NICK] Rodrigo stolen", R)
check("a malformed one, or from another Stump: nothing changes", web('/rrc/key?nick=Rodrigo@LaBuche', who=A)[0].startswith('200'))
sent()
# Rodrigo leaves LaBuche (1.0.0-beta.151): off the list, the conversation stays
rrc_mesh._remote_seen(H, "ulla", "LaBuche")
for n in ("Rodrigo", "ulla"):
    rrc_mesh._remote["@" + H + ":" + n.lower()]["rooms"] = {"wifi-mesh"}
rrc_mesh._from_stump(H, peer, "[NAMES] ", R, "#wifi-mesh")
s, d = web('/rrc/key?nick=Rodrigo@LaBuche', who=A)
check("someone alice writes with leaves their Stump: not listed, their key still known", "Rodrigo@LaBuche" not in rrc.reachable_nicks()
      and s.startswith('200') and d.get("gone") is True, (s, d, rrc.reachable_nicks()))
check("... someone nobody writes with: forgotten", rrc.find_client_by_nick("ulla@LaBuche") is None)
S = sealed_for(rod, 62)
d = web('/rrc/send', ('/msg Rodrigo@LaBuche ' + S).encode(), A, 'POST')[1]
check("... a DM still goes to his Stump, sealed, which keeps it", rrc_mesh._remote_dm_lines(H) == ["[DM>Rodrigo] <alice> " + S], d)
rrc_mesh._key_line(R, H, "[KEY] Rodrigo -")
check("... his Stump saying \"no key\" now: his stays his", web('/rrc/key?nick=Rodrigo@LaBuche', who=A)[0].startswith('200'))
rrc_mesh._remote_seen(H, "Rodrigo", "LaBuche")
check("... back: listed again", "Rodrigo@LaBuche" in rrc.reachable_nicks())
sent()
for i in range(rrc_mesh.MAX_REMOTE_KEYS + 10):
    rrc_mesh._remote_seen(H, "p%d" % i, "LaBuche")
    rrc_mesh.remote_key("@" + H + ":p%d" % i)
check("keys kept: bounded", len(rrc_mesh._rkeys) <= rrc_mesh.MAX_REMOTE_KEYS, len(rrc_mesh._rkeys))
THIRD = 'ef' * 16
discovery.heard(THIRD, "Vieille", [], {"p": 2, "lj": 1})
check("a Stump whose last beacon is from before beta.147: not asked", not rrc_mesh._answers_keys(THIRD))
rrc_mesh._from_stump(THIRD, {"nick": "Vieille", "room": "wifi-mesh", "stump": True}, "[KEY?] alice", R)
check("... until it speaks of keys itself (updated, its new beacon missed)", rrc_mesh._answers_keys(THIRD))
print('FAILURES:', FAIL)
