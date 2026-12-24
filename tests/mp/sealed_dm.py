# Sealed DMs (1.0.0-beta.134, the end-to-end plan, E4): the Stump keeps
# each visitor's public key and LXMF address, tells a browser whether it
# still has its key (the poll's "e2e"), gives a key by nick or address,
# and carries a sealed DM whole -- longer than a plain one, never cut.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


import rrc, i18n
A, B = 'v' + 'a' * 20, 'v' + 'b' * 20
for c in (A, B):
    i18n.set_lang(c, 'en')


def web(path, body=b'', who=None, method=None):
    s, ct, b = req(path, body=body, headers=('Cookie: stump_v=' + who,) if who else (), method=method)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, b


from urns.identity import Identity
IDA, IDB, ID2 = Identity(), Identity(), Identity()


def give(who, ident, pub=None, challenge=None):
    """As a browser gives its key: the Stump's challenge, signed."""
    ch = challenge or web('/rrc/key?me=1', who=who)[1]["challenge"]
    pub = pub or ident.get_public_key().hex()
    return web('/rrc/key', (pub + ' ' + ident.sign(("stump-key:" + ch).encode()).hex()).encode(), who, 'POST')


web('/rrc/send', b'/nick alice', A, 'POST')
web('/rrc/send', b'/nick bob', B, 'POST')
check("before: the poll says the Stump has no key for this browser", web('/rrc/poll?room=main&since=0', who=A)[1].get("e2e") is False)

# A public key: 32 bytes X25519 + 32 bytes Ed25519
PUB = IDA.get_public_key().hex()
s, d = web('/rrc/key', PUB.encode(), A, 'POST')
check("a key without the proof it's theirs: refused (1.0.0-beta.147)", s.startswith('400') and not rrc.has_key(rrc.find_client_by_nick('alice')), (s, d))
s, d = give(B, IDB, pub=PUB)
check("... someone else's key, signed with one's own: refused", s.startswith('400') and not rrc.has_key(rrc.find_client_by_nick('bob')), (s, d))
s, d = give(B, IDA, challenge=web('/rrc/key?me=1', who=A)[1]["challenge"])
check("... a proof made for another visitor: refused", s.startswith('400') and not rrc.has_key(rrc.find_client_by_nick('bob')), (s, d))
s, d = give(A, IDA)
check("a browser gives its key", s.startswith('200') and d == {"ok": True}, (s, d))
check("... and the poll now says the Stump has it", web('/rrc/poll?room=main&since=0', who=A)[1].get("e2e") is True)
s, d = web('/rrc/key', b'not-a-key', B, 'POST')
check("anything but 64 bytes in hex is refused", s.startswith('400') and not rrc.has_key(rrc.find_client_by_nick('bob')), (s, d))
s, d = web('/rrc/key', (PUB[:-2]).encode(), B, 'POST')
check("... 63 bytes too", s.startswith('400'), s)

# The LXMF address, as Reticulum makes it
import hashlib
ih = hashlib.sha256(bytes.fromhex(PUB)).digest()[:16]
want = hashlib.sha256(hashlib.sha256(b"lxmf.delivery").digest()[:10] + ih).digest()[:16]
s, d = web('/rrc/key?nick=alice', who=B)
check("by nick: her key and her LXMF address (Reticulum's)", s.startswith('200') and d.get("pub") == PUB
      and d.get("addr") == want.hex() and d.get("nick") == "alice", (s, d, want.hex()))
s, d = web('/rrc/key?addr=' + want.hex(), who=B)
check("by LXMF address: the same", s.startswith('200') and d.get("nick") == "alice", (s, d))
s, d = web('/rrc/key?addr=' + want.hex().upper(), who=B)
check("... in capitals too", s.startswith('200'), s)
check("someone without a key: 404 (the DM goes unsealed)", web('/rrc/key?nick=bob', who=A)[0].startswith('404'))
check("someone not here: 404", web('/rrc/key?nick=nobody', who=A)[0].startswith('404'))
check("no question: 404", web('/rrc/key', who=A)[0].startswith('404'))

# A sealed DM: longer than a plain message may be, carried whole
# Sealed to bob's key: since beta.135 the Stump delivers a sealed DM by the
# address it's sealed to (its first 16 bytes), and keeps it when nobody here
# holds that key.
PUBB = IDB.get_public_key()
give(B, IDB)
sealed = rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(PUBB) + bytes(880))
sealed = sealed[:1205]
web('/rrc/send', ('/msg bob ' + sealed).encode(), A, 'POST')
got = [m["body"] for m in web('/rrc/poll?room=main&since=0', who=B)[1].get("dms", [])]
check("a sealed DM of 1,205 characters arrives whole", sealed in got, [len(g) for g in got])
web('/rrc/send', ('/msg bob ' + "P" * 1200).encode(), A, 'POST')
got = [m["body"] for m in web('/rrc/poll?room=main&since=0', who=B)[1].get("dms", [])]
check("a plain one is cut as before (the whole line at 400)", any(g == "P" * (rrc.MAX_MESSAGE_LEN - len("/msg bob ")) for g in got), [len(g) for g in got])
web('/rrc/send', ('/msg bob ' + rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(PUBB) + bytes(2500))).encode(), A, 'POST')
got = [m["body"] for m in web('/rrc/poll?room=main&since=0', who=B)[1].get("dms", [])]
check("a sealed one has its own ceiling (1,900)", len(got) == 3 and all(len(g) <= rrc.SEALED_MAX_LEN for g in got), [len(g) for g in got])

# The Stump restarted: keys are in RAM only, so the browser gives it again
rrc._users[rrc.find_client_by_nick('alice')].pop("pub")
check("after a restart the poll says so (the browser gives its key again)",
      web('/rrc/poll?room=main&since=0', who=A)[1].get("e2e") is False)

s, ct, b = req('/e2e.js')
check("/e2e.js is served", s.startswith('200') and "javascript" in ct and "E2E" in b, (s, ct))
s, ct, b = req('/rrc', headers=('Cookie: stump_in=1',))      # past the welcome portal (1.0.0-beta.144)
check("the chat page loads it (alone, asking again when busy) and then starts sealing",
      "loadScript('/e2e.js').then(e2eStart" in b and "<script src=" not in b, s)

# ---- Waiting for their reader (1.0.0-beta.135) ----
# A sealed DM for a key nobody here holds now waits: in memory when the
# propagation node is off, on the SD card when it's on; it's handed to the
# browser that gives that key, whatever its name.
FAIL_BEFORE = len(FAIL)
import propagation, os
C, D = 'v' + 'c' * 20, 'v' + 'd' * 20
for c in (C, D):
    i18n.set_lang(c, 'en')
web('/rrc/send', b'/nick carol', C, 'POST')
PUB2 = ID2.get_public_key()
ADDR2 = rrc._lxmf_address(PUB2)


def sealed_for(addr, filler):
    return rrc.SEALED_PREFIX + rrc._b64(data=addr + filler)


def inbox(who):
    return [(m["nick"], m["body"]) for m in web('/rrc/poll?room=main&since=0', who=who)[1].get("dms", [])]


check("the address a sealed DM is for: its first 16 bytes", rrc.sealed_to(sealed_for(ADDR2, b"x" * 80)) == ADDR2.hex())
check("... not a sealed DM: none", rrc.sealed_to(rrc.SEALED_PREFIX + "!!") is None)

# Off: in memory
propagation._enabled = False
s1 = sealed_for(ADDR2, b"one" * 30)
s, d = web('/rrc/send', ('/msg dave ' + s1).encode(), C, 'POST')
check("nobody holds that key: kept, said to the sender (in memory: the node is off)",
      d["replies"][0].startswith("[DM] <carol>: ") and "until this Stump" not in d["replies"][1]
      and "as long as this Stump doesn't restart" in d["replies"][1], d)
check("... waiting in memory, for that address", [h["body"] for h in rrc._held.get(ADDR2.hex(), [])] == [s1])

# On: on the SD card
store = sys.argv[1] + '/pn_test'
try:
    os.mkdir(store)
except OSError:
    pass
propagation.STORE_DIR = store
propagation.PENDING_DIR = store + '/pending'
try:
    os.mkdir(propagation.PENDING_DIR)
except OSError:
    pass
propagation._enabled = True
s2 = sealed_for(ADDR2, b"two" * 30)
s, d = web('/rrc/send', ('/msg dave ' + s2).encode(), C, 'POST')
check("node on: kept on the SD card", "SD card" in d["replies"][1], d)
files = [n for n in os.listdir(store) if n != 'pending']
check("... one file in the propagation store, marked as a browser's, unstamped (local)",
      len(files) == 1 and "_e2e" in files[0] and files[0].endswith("_local"), files)
# A restart: the store is read back from the card, memory is gone
rrc._held.pop(ADDR2.hex(), None)
propagation._entries.clear()
propagation._load_store()
check("... still there after the store is read back (a restart)", len(propagation._entries) == 1)

# dave's browser arrives, with whatever name, and gives that key
web('/rrc/send', b'/nick dave2', D, 'POST')
s1b = sealed_for(ADDR2, b"three" * 20)
propagation._enabled = False
web('/rrc/send', ('/msg dave ' + s1b).encode(), C, 'POST')      # one more, in memory
s, dd = give(D, ID2)
got = inbox(D)
check("his browser gives the key: both arrive, from carol, sealed as sent",
      ("carol", s2) in got and ("carol", s1b) in got, got)
check("... and nothing waits any more", not rrc._held.get(ADDR2.hex()) and not propagation._entries
      and [n for n in os.listdir(store) if n != 'pending'] == [])

# Present now: a sealed DM goes to whoever holds the key, whatever name it was sent to
s3 = sealed_for(ADDR2, b"four" * 25)
s, d = web('/rrc/send', ('/msg dave ' + s3).encode(), C, 'POST')
check("the key's holder is here (as dave2): delivered to him, not kept",
      d["replies"] and d["replies"][0].startswith("[DM] <carol>: ") and len(d["replies"]) == 1
      and ("carol", s3) in inbox(D), d)
s, d = web('/rrc/send', ('/msg dave ' + rrc.SEALED_PREFIX + "%%%%").encode(), C, 'POST')
check("a sealed DM that isn't one: refused", d["replies"] == [i18n.t("e2e_bad_seal", "en")], d)
# ── Kept DMs: as old as when they were written, said to their sender (1.0.0-beta.149) ──
F, G = 'v' + 'f' * 20, 'v' + 'g' * 20
i18n.set_lang(F, 'en')
IDF, IDG = Identity(), Identity()
web('/rrc/send', b'/nick fay', F, 'POST')
give(F, IDF)


def poll_of(who):
    return web('/rrc/poll?room=main&since=0', who=who)[1]


def sends(text, who=F, ident=IDF):
    own = rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(ident.get_public_key()) + os.urandom(60))
    return web('/rrc/send', ('/msg gus ' + text + '\n' + own).encode(), who, 'POST')[1]


for on, where in ((False, "ram"), (True, "sd")):
    propagation._enabled = on
    g = sealed_for(rrc._lxmf_address(IDG.get_public_key()), os.urandom(80))
    d = sends(g)
    check("kept (%s): said with the answer, and by the sender's polls" % where, d.get("held") == where
          and poll_of(F)["held"] == {str(d["sent_id"]): where}, (d, poll_of(F)["held"]))
    check("... the copy itself carries nothing of it", not [k for k in poll_of(F)["dms"][-1] if k in ("w", "wk", "t0")], poll_of(F)["dms"][-1])
    real = rrc._steady_ms
    rrc._steady_ms = lambda: real() + 3 * 3600 * 1000
    clock = rrc.unix_now
    rrc.unix_now = lambda: clock() + 26 * 365 * 86400          # the admin sets the Stump's date meanwhile: no matter
    rrc._users.pop(rrc.find_client_by_nick('gus'), None)
    web('/rrc/send', b'/nick gus', G, 'POST')
    give(G, IDG)
    last = [m for m in poll_of(G)["dms"] if m["body"] == g]
    check("... delivered three hours later: three hours old, not new", len(last) == 1 and 10800 <= last[0]["age"] < 10860, last)
    check("... and its sender's page told: nothing waits", poll_of(F)["held"] == {})
    rrc._steady_ms, rrc.unix_now = real, clock
    rrc._users.pop(rrc.find_client_by_nick('gus'), None)
d = sends(sealed_for(rrc._lxmf_address(PUBB), os.urandom(80)))
check("one whose reader is here: nothing kept", "held" not in d and poll_of(F)["held"] == {}, d)
propagation._enabled = False

# ── The sender's own copy (1.0.0-beta.148): the same box, the same rules ──
E = 'v' + 'e' * 20
i18n.set_lang(E, 'en')
IDE = Identity()
web('/rrc/send', b'/nick erin', E, 'POST')
give(E, IDE)
ecid = rrc.find_client_by_nick('erin')


def copy_of(n=80):
    return rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(IDE.get_public_key()) + os.urandom(n))


def mine():
    return [m for m in web('/rrc/poll?room=main&since=0', who=E)[1]["dms"]]


c = copy_of()
body = rrc.SEALED_PREFIX + rrc._b64(data=rrc._lxmf_address(PUBB) + bytes(90))
s, d = web('/rrc/send', ('/msg BOB ' + body + '\n' + c).encode(), E, 'POST')
got = mine()
check("a DM sent with its copy: the copy comes back to the sender, under the name it went to",
      len(got) == 1 and got[0]["body"] == c and got[0]["to"] == "bob" and got[0]["nick"] == "erin" and got[0]["s"] is True
      and got[0]["id"] == d.get("sent_id"), (d, got))
last = web('/rrc/poll?room=main&since=0', who=B)[1]["dms"][-1]
check("... the reader gets the DM alone, not the copy", last["body"] == body and "to" not in last, last)
web('/rrc/send', ('/msg bob in the clear\n' + copy_of()).encode(), E, 'POST')
last = web('/rrc/poll?room=main&since=0', who=B)[1]["dms"][-1]
check("one that went unsealed: its copy says so", last["body"] == "in the clear" and mine()[-1]["s"] is False, (last, mine()[-1]))
n = len(mine())
s, d = web('/rrc/send', ('/msg nobodyhere hi\n' + copy_of()).encode(), E, 'POST')
check("one that didn't go: no copy kept", len(mine()) == n and "sent_id" not in d, d)
web('/rrc/send', ('/msg bob hi\nnot sealed').encode(), E, 'POST')
check("a copy that isn't sealed: not kept", len(mine()) == n)
web('/rrc/send', ('/msg bob hi\n' + rrc.SEALED_PREFIX + "A" * 2400).encode(), E, 'POST')
check("... nor one over the limit", len(mine()) == n)
rrc.send_dm("bob", "erin", "the oldest")
first = mine()[0]["id"]
for i in range(rrc.MAX_DMS_PER_USER // 2):
    rrc.send_dm("bob", "erin", "in %d" % i)
    rrc.keep_sent(ecid, "/msg bob x", copy_of(20), [rrc.dm_line("erin", "x")])
got = mine()
check("sent and received share one queue of %d: the oldest out first" % rrc.MAX_DMS_PER_USER,
      len(got) == rrc.MAX_DMS_PER_USER and got[0]["id"] > first and got[-1].get("to") == "bob"
      and len([m for m in got if m.get("to")]) == rrc.MAX_DMS_PER_USER // 2 and [m["id"] for m in got] == sorted(m["id"] for m in got),
      (len(got), got[0]))
old_age = rrc._age_s
rrc._age_s = lambda t0: rrc.DM_TTL_SECONDS + 1
check("after 72 hours: both gone", mine() == [])
rrc._age_s = old_age
check("the poll names this Stump's release", "rel" in web('/rrc/poll?room=main&since=0', who=E)[1])

print('FAILURES:', FAIL)
