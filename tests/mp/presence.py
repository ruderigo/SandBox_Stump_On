# Here, away, gone (1.0.0-beta.151, claude/design-presence.md): someone quiet
# in a browser is away after 2 minutes, still listed and written to; gone
# after 30, or half a minute after their page closed. The list is the whole
# Stump's. The key of someone who left is kept: what they sent can still be
# checked, and a DM to them stays sealed.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import os
import steady
import rrc, i18n
from urns.identity import Identity
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:600]))
    if not c:
        FAIL.append(n)


SKIP = [0]
_ms = steady.ms                          # (steady.s() counts from it)
steady.ms = lambda: _ms() + SKIP[0] * 1000
A, B, C = 'v' + 'a' * 20, 'v' + 'b' * 20, 'v' + 'c' * 20
IDA, IDB = Identity(), Identity()
for v in (A, B, C):
    i18n.set_lang(v, 'en')


def web(path, body=b'', who=None, method=None):
    s, ct, b = req(path, body=body, headers=('Cookie: stump_v=' + who + '; stump_in=' + who,), method=method)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, b


def poll(who, room="main"):
    return web('/rrc/poll?room=%s&since=0' % room, who=who)[1]


def say(who, text):
    return web('/rrc/send', text.encode(), who, 'POST')[1]


def give(who, ident):
    ch = web('/rrc/key?me=1', who=who)[1]["challenge"]
    return web('/rrc/key', (ident.get_public_key().hex() + ' ' + ident.sign(("stump-key:" + ch).encode()).hex()).encode(), who, 'POST')


def sealed(ident):
    return rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(ident.get_public_key()) + os.urandom(60))


def where(who, nick):
    p = [x for x in poll(who)["people"] if x[0] == nick]
    return p[0][1:] if p else None


say(A, '/nick alice'), say(B, '/nick bob')
give(A, IDA), give(B, IDB)
say(B, '/join bavardage')
p = poll(A)
check("the list is the whole Stump's: bob, in another room, with his room", ["bob", "bavardage", 0] in p["people"] and ["alice", "main", 0] in p["people"], p["people"])
check("... \"users\" is still the room's, for apps", "bob" not in p["users"] and "alice" in p["users"], p["users"])

SKIP[0] += rrc.AWAY_S + 5
check("two quiet minutes: away, still listed", where(A, "bob") == ["bavardage", 1], where(A, "bob"))
S = sealed(IDB)
d = say(A, '/msg bob ' + S + '\n' + sealed(IDA))
check("a DM to him: taken, and said to wait for him", d.get("held") == "away" and poll(A)["held"] == {str(d["sent_id"]): "away"}, d)
check("... the copy carries nothing of it", not [k for k in poll(A)["dms"][-1] if k in ("w", "wc", "wk")])
SKIP[0] += rrc.USER_TIMEOUT
check("past the five minutes that dropped him before: still there", where(A, "bob") == ["bavardage", 1])
got = [m for m in poll(B)["dms"] if m["body"] == S]
check("he's back: reads it, here again, nothing waits", len(got) == 1 and got[0]["age"] >= rrc.USER_TIMEOUT and where(A, "bob") == ["bavardage", 0]
      and poll(A)["held"] == {}, (got, where(A, "bob"), poll(A)["held"]))

# The page asks, but isn't on the screen (1.0.0-beta.152): a locked phone on
# its charger goes on asking every few seconds
def asks(who, secs, hid):
    d = None
    for i in range(secs // 10):
        SKIP[0] += 10
        d = web('/rrc/poll?room=main&since=0' + ('&hid=1' if hid else ''), who=who)[1]
    return d


asks(B, 60, True)
check("a page off the screen for a minute: still here", where(A, "bob") == ["bavardage", 0])
asks(B, 80, True)
check("... for two, though it goes on asking: away", where(A, "bob") == ["bavardage", 1], where(A, "bob"))
S2 = sealed(IDB)
d = say(A, '/msg bob ' + S2 + '\n' + sealed(IDA))
asks(B, 20, True)
check("a DM reaches his page, but he hasn't looked: it still waits",
      d.get("held") == "away" and poll(A)["held"] == {str(d["sent_id"]): "away"}, (d, poll(A)["held"]))
asks(B, 10, False)
check("he looks: here again, nothing waits", where(A, "bob") == ["bavardage", 0] and poll(A)["held"] == {}, poll(A)["held"])
for i in range(20):
    asks(B, 10, i % 2)
check("two pages of his, one on the screen: here", where(A, "bob") == ["bavardage", 0])

# The page closes
web('/rrc/bye', who=B, method='POST')
poll(B)
check("his page closed: away at once, though a request of its comes in after its goodbye", where(A, "bob") == ["bavardage", 1])
SKIP[0] += 10
poll(B)
SKIP[0] += rrc.BYE_S + 5
check("... only a refresh: still here", where(A, "bob") == ["bavardage", 0], where(A, "bob"))
web('/rrc/bye', who=B, method='POST')
SKIP[0] += rrc.BYE_S + 5
check("closed for good: gone half a minute later", where(A, "bob") is None)
s, k = web('/rrc/key?nick=bob', who=A)
check("... his key still known, said to be gone's", s.startswith('200') and k["pub"] == IDB.get_public_key().hex() and k["gone"] is True, (s, k))
s, k = web('/rrc/key?addr=' + rrc._lxmf_address(IDB.get_public_key()).hex(), who=A)
check("... by address too (who signed a DM of his)", s.startswith('200') and k["nick"] == "bob", (s, k))
S = sealed(IDB)
d = say(A, '/msg bob ' + S + '\n' + sealed(IDA))
check("... a DM to him waits, sealed", d.get("held") == "ram", d)
p = poll(B)
check("he's back: his nick and room again", p["nick"] == "bob" and p["room"] == "bavardage", (p["nick"], p["room"]))
s, k = web('/rrc/key?nick=bob', who=A)
check("... his key known while his page gives it again", s.startswith('200') and k["pub"] == IDB.get_public_key().hex(), (s, k))
give(B, IDB)
check("... and his DM delivered", [m["body"] for m in poll(B)["dms"]].count(S) == 1 and poll(A)["held"] == {})
check("... not marked gone any more", "gone" not in web('/rrc/key?nick=bob', who=A)[1])

# Someone takes the name meanwhile
SKIP[0] += rrc.GONE_S + 5
poll(A)
check("half an hour quiet: gone", where(A, "bob") is None)
say(C, '/nick bob')
s, k = web('/rrc/key?nick=bob', who=A)
check("another bob, without a key: not given the first one's", s.startswith('404'), (s, k))
check("... the first one's still found by its address", web('/rrc/key?addr=' + rrc._lxmf_address(IDB.get_public_key()).hex(), who=A)[0].startswith('200'))
check("the first one back: the name is taken, the default one", poll(B)["nick"] == rrc.default_nick(B), poll(B)["nick"])

# Leaving by the portal (a guest who logs into a profile): the bench of 25 Dec
give(B, IDB)
web('/portal/leave', who=B, method='POST')
nick = rrc.default_nick(B)
check("a guest leaves by the portal: off the list at once, the key kept", where(A, nick) is None
      and web('/rrc/key?nick=' + nick, who=A)[1].get("gone") is True)
SKIP[0] += rrc.DM_TTL_SECONDS + 5
check("72 hours later: forgotten", web('/rrc/key?nick=' + nick, who=A)[0].startswith('404'))

# Not for apps nor LoRa; bounded
rrc.touch_user('10.0.0.7', nick='app')
rrc.touch_user('ab' * 16, nick='radio')
rrc.goodbye('10.0.0.7')
SKIP[0] += rrc.AWAY_S + 5
check("an app, someone on LoRa: never away", not rrc.is_away('10.0.0.7') and not rrc.is_away('ab' * 16))
SKIP[0] += rrc.USER_TIMEOUT
poll(A)
check("... gone after five quiet minutes, as before", '10.0.0.7' not in rrc._users and 'ab' * 16 not in rrc._users)

# An app's key is kept when it leaves, like a browser's (1.0.0-beta.154,
# Rodrigo's bench, 26 Dec: the padlock went when the phone changed Stump)
IDP = Identity()
PUB, LX = IDP.get_public_key().hex(), rrc._lxmf_address(IDP.get_public_key()).hex()
APP = '10.0.0.8'


def app_in(at):
    rrc.link_same(at, LX)
    rrc.touch_user(at, nick='phone')
    return rrc.prove_key(at, PUB, IDP.sign(("stump-key:" + rrc.key_challenge(at)).encode()).hex())


def phone_key():
    return web('/rrc/key?nick=phone', who=A)


check("an app gives its key", app_in(APP) and phone_key()[1].get("pub") == PUB)
SKIP[0] += rrc.USER_TIMEOUT + 5
poll(A)
check("the app left: its key still known, said to be gone's", APP not in rrc._users
      and phone_key()[1].get("pub") == PUB and phone_key()[1].get("gone") is True, phone_key())
S = sealed(IDP)
d = say(A, '/msg phone ' + S + '\n' + sealed(IDA))
check("... a DM to it waits, sealed", d.get("held") == "ram", d)
import rrc_mesh
check("... another Stump asking is told the key, not that there's none", rrc_mesh._key_text('phone') == "[KEY] phone " + rrc._b64(data=IDP.get_public_key()),
      rrc_mesh._key_text('phone'))
rrc.set_reachable(LX, 'phone')
check("... still heard over Reticulum: its key all the same", phone_key()[1].get("pub") == PUB, phone_key())
rrc.touch_user(APP, nick='visitor')
check("someone else at its address, under another name: not given its key", web('/rrc/key?nick=visitor', who=A)[0].startswith('404'))
rrc.drop_user(APP)
rrc.set_prefer(LX, "lora")
check("LoRa preferred: LoRa it is, no padlock for a Wi-Fi key", phone_key()[0].startswith('404'), phone_key())
rrc.drop_reachable(LX)
check("... nor when it isn't heard", phone_key()[0].startswith('404'), phone_key())
check("... what it signed can still be checked", web('/rrc/key?addr=' + LX, who=A)[0].startswith('200'))
rrc.set_prefer(LX, "wifi")
check("back, at another address: its key, its DM, not gone any more", app_in('10.0.0.9') and "gone" not in phone_key()[1]
      and [m["body"] for m in rrc.dms_since('10.0.0.9', 0)].count(S) == 1, phone_key())
rrc.set_reachable(LX, 'phone')
rrc.set_prefer(LX, "lora")
check("here on Wi-Fi, LoRa preferred: LoRa it is", rrc.find_client_by_nick('phone') == LX and phone_key()[0].startswith('404'), phone_key())
rrc.set_prefer(LX, "wifi")
rrc.drop_reachable(LX)
rrc.drop_user('10.0.0.9')
SKIP[0] += rrc.DM_TTL_SECONDS + 5
check("72 hours later: forgotten", phone_key()[0].startswith('404'), phone_key())
for i in range(80):
    v = 'v%020x' % i
    rrc.touch_user(v, nick='n%d' % i)
    rrc._users[v]["pub"], rrc._users[v]["addr"] = 'ff' * 64, '%032x' % i
    rrc.drop_user(v)
check("the ones who left: bounded", len(rrc._past) == rrc.MAX_PAST, len(rrc._past))

# -- The other Stumps, listed whatever the room (1.0.0-beta.157) ---------
rrc.create_room('wifi-mesh')
say(A, 'still here')
S1 = 'ab' * 16
rrc.mark_stump(S1)
rrc.touch_user(S1, nick='Voisine', room='wifi-mesh')
d1, d2 = poll(A), poll(A, 'wifi-mesh')
check("a Stump in #wifi-mesh: listed from #main too", 'Voisine' in d1["stumps"] and 'Voisine' in d1["users"], (d1["stumps"], d1["users"]))
check("... and once in its own room", d2["users"].count('Voisine') == 1, d2["users"])
check("... not in #main's own list (/names, its count)", 'Voisine' not in rrc.users_in_room('main') and 'Voisine' in rrc.users_in_room('wifi-mesh'))

# -- Leaving, with a request of theirs still on its way (1.0.0-beta.168) ----
# It came in after the "leave", and signed them in again, under the same name.
rrc.drop_user(B)
D = 'v' + 'd' * 20
i18n.set_lang(D, 'en')
poll(D)
nd = rrc.get_user(D)["nick"]
check("a guest, listed", where(A, nd) is not None)
web('/portal/leave', b'{}', D, 'POST')
check("... leaves: gone at once", where(A, nd) is None, where(A, nd))
late = poll(D)
check("... his page's last request, just after: still gone", where(A, nd) is None and nd not in rrc.users_in_room('main'), (where(A, nd), late))
web('/rrc/bye', b'', D, 'POST')
check("... its goodbye too", where(A, nd) is None, where(A, nd))
web('/portal/guest', b'', D, 'POST')
poll(D)
check("... back as a guest at once: listed", where(A, rrc.get_user(D)["nick"]) is not None)
print('FAILURES:', FAIL)
