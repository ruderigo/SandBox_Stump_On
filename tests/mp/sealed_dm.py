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


web('/rrc/send', b'/nick alice', A, 'POST')
web('/rrc/send', b'/nick bob', B, 'POST')
check("before: the poll says the Stump has no key for this browser", web('/rrc/poll?room=main&since=0', who=A)[1].get("e2e") is False)

# A public key from the test vector: 32 bytes X25519 + 32 bytes Ed25519
PUB = bytes(range(64)).hex()
s, d = web('/rrc/key', PUB.encode(), A, 'POST')
check("a browser gives its key", s.startswith('200') and d == {"ok": True}, (s, d))
check("... and the poll now says the Stump has it", web('/rrc/poll?room=main&since=0', who=A)[1].get("e2e") is True)
s, d = web('/rrc/key', b'not-a-key', B, 'POST')
check("anything but 64 bytes in hex is refused", s.startswith('400') and not rrc.has_key(rrc.find_client_by_nick('bob')), (s, d))
s, d = web('/rrc/key', (PUB[:-2]).encode(), B, 'POST')
check("... 63 bytes too", s.startswith('400'), s)

# The LXMF address, as Reticulum makes it
import hashlib
ih = hashlib.sha256(bytes(range(64))).digest()[:16]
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
sealed = rrc.SEALED_PREFIX + "Q" * 1200
web('/rrc/send', ('/msg bob ' + sealed).encode(), A, 'POST')
got = [m["body"] for m in web('/rrc/poll?room=main&since=0', who=B)[1].get("dms", [])]
check("a sealed DM of 1,205 characters arrives whole", sealed in got, [len(g) for g in got])
web('/rrc/send', ('/msg bob ' + "P" * 1200).encode(), A, 'POST')
got = [m["body"] for m in web('/rrc/poll?room=main&since=0', who=B)[1].get("dms", [])]
check("a plain one is cut as before (the whole line at 400)", any(g == "P" * (rrc.MAX_MESSAGE_LEN - len("/msg bob ")) for g in got), [len(g) for g in got])
web('/rrc/send', ('/msg bob ' + rrc.SEALED_PREFIX + "Z" * 3000).encode(), A, 'POST')
got = [m["body"] for m in web('/rrc/poll?room=main&since=0', who=B)[1].get("dms", [])]
check("a sealed one has its own ceiling (1,400)", all(len(g) <= rrc.SEALED_MAX_LEN for g in got), [len(g) for g in got])

# The Stump restarted: keys are in RAM only, so the browser gives it again
rrc._users[rrc.find_client_by_nick('alice')].pop("pub")
check("after a restart the poll says so (the browser gives its key again)",
      web('/rrc/poll?room=main&since=0', who=A)[1].get("e2e") is False)

s, ct, b = req('/e2e.js')
check("/e2e.js is served", s.startswith('200') and "javascript" in ct and "E2E" in b, (s, ct))
s, ct, b = req('/rrc')
check("the chat page loads it before its own script", "<script src='/e2e.js'></script>" in b
      and b.index("/e2e.js") < b.index("e2eStart();"), s)
print('FAILURES:', FAIL)
