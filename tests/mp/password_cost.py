# Password checks that can't hold up the CAM (milestone 4 of hardening),
# on the board's MicroPython: a profile's hashing gives everyone else a
# turn; all checks together are budgeted; wrong guesses lock the address
# AND the account (from many devices, the account still locks); /admin's
# door locks too, loosely, never for the computer itself; and through the
# web: register, log in, change the password, the admin's reset.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import profiles, guard, time, config
import hashlib, binascii
FAIL = []


def L(pw):
    """A login value, as the browser derives one from a password (1.0.0-beta.144)."""
    return binascii.hexlify(hashlib.sha256(pw.encode()).digest()).decode()


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


profiles.reset(ROOT + "/profiles_pwc.json")
profiles.register("Rod", L("secret11"))
profiles.register("Ana", L("secret22"))

# 1. The same answers, without blocking.
check("check_async: right and wrong, as check()",
      asyncio.run(profiles.check_async("rod", L("secret11"))) and not asyncio.run(profiles.check_async("rod", L("nope1234")))
      and not asyncio.run(profiles.check_async("nobody", L("secret11"))))
turns = [0]


async def ticker():
    while True:
        turns[0] += 1
        await asyncio.sleep(0)


async def during():
    t = asyncio.create_task(ticker())
    ok = await profiles.check_async("rod", L("secret11"))
    t.cancel()
    return ok


ok = asyncio.run(during())
check("while it hashes, everyone else gets turns (it used to hold the Stump the whole time)",
      ok and turns[0] >= profiles.ROUNDS // profiles.YIELD_EVERY - 1, turns[0])

# 2. All checks together, budgeted.
guard.reset()
guard.PW_BUDGET = 3
got = [asyncio.run(barkeep._profile_pw("rod", L("secret11"), "10.0.1.%d" % i)) for i in range(5)]
check("all checks together: past the budget, 'wait' -- and no hashing done for it",
      [g[0] for g in got[:3]] == [True] * 3 and got[3] == (False, 2) and got[4] == (False, 2), got)
guard.PW_BUDGET = 1000

# 3. Wrong guesses lock the address and the account.
guard.reset()
for i in range(5):
    asyncio.run(barkeep._profile_pw("rod", L("wrong%03d" % i), "10.0.2.%d" % i))      # five devices, one try each
ok, wait = asyncio.run(barkeep._profile_pw("rod", L("secret11"), "10.0.2.99"))
check("five wrong passwords for rod from five devices: rod is locked, even from a new one",
      not ok and wait > 0, (ok, wait))
ok, wait = asyncio.run(barkeep._profile_pw("ana", L("secret22"), "10.0.2.99"))
check("... another account isn't", ok and wait == 0, (ok, wait))
guard.reset()
for i in range(5):
    asyncio.run(barkeep._profile_pw("ana" if i % 2 else "rod", L("bad%05d" % i), "10.0.3.1"))
ok, wait = asyncio.run(barkeep._profile_pw("ana", L("secret22"), "10.0.3.1"))
check("one device guessing at several accounts: that device is locked", not ok and wait > 0, (ok, wait))

# 4. /admin's door: loosely, across addresses; never the computer itself.
guard.reset()
for i in range(barkeep.ADMIN_LOCK_AFTER):
    barkeep._check_admin_pw("nope", "10.0.4.%d" % i)
check("/admin: wrong passwords from many devices lock the door for a new one",
      not barkeep._check_admin_pw("pw", "10.0.4.200"), guard._fails.get("door:admin"))
check("... but never for the computer the Stump runs on", barkeep._check_admin_pw("pw", "127.0.0.1"))
guard.reset()
check("... and a handful of wrong ones from anywhere don't lock it",
      [barkeep._check_admin_pw("nope", "10.0.5.%d" % i) for i in range(4)] and barkeep._check_admin_pw("pw", "10.0.5.99"))

# 5. Through the web, end to end: the welcome portal (1.0.0-beta.144) takes
# a login value and the identity locked, as JSON, on HTTPS only.
guard.reset()
import json as _json


def portal(path, secure=True, **f):
    s, ct, b = req(path, body=_json.dumps(f).encode(), headers=("Content-Type: application/json",), secure=secure)
    try:
        return s, _json.loads(b)
    except ValueError:
        return s, {"raw": b[-300:]}


LK, PUB = "QUJD" * 30 + "RA==", "cd" * 64
s, d = portal("/portal/register", nick="Kim", login=L("kimpass1"), lk=LK, pub=PUB)
check("register at the portal: the profile exists, its login value works, its identity kept locked",
      d.get("ok") and profiles.check("kim", L("kimpass1")) and not profiles.check("kim", L("other123"))
      and profiles.get("kim")["lk"] == LK and "stump_p=" in LAST_HEAD[0], (s, d))
s, d = portal("/portal/login", nick="Kim", login=L("kimpass1"))
check("log in at the portal: the locked identity handed back", d.get("ok") and d.get("lk") == LK and d.get("pub") == PUB, d)
s, d = portal("/portal/login", nick="Kim", login=L("nope1111"))
check("... a wrong one: refused, nothing handed back", not d.get("ok") and "lk" not in d, d)
s, d = portal("/portal/login", secure=False, nick="Kim", login=L("kimpass1"))
check("... on plain HTTP: refused (profiles are HTTPS only)", s.startswith("403") and not d.get("ok"), (s, d))

# 6. One address's share (1.0.0-beta.168): what it does wrong costs the others
# nothing.
guard.reset()
guard.PW_BUDGET = 10
for i in range(60):
    asyncio.run(barkeep._profile_pw("ana", L("bad%05d" % i), "10.0.6.1"))
ok, wait = asyncio.run(barkeep._profile_pw("kim", L("kimpass1"), "10.0.6.2"))
check("an address locked out goes on trying: someone else still logs in", ok and wait == 0, (ok, wait))
guard.reset()
guard.PW_BUDGET = 1000
made = [bool(portal("/portal/register", nick="Many%d" % i, login=L("manypass%d" % i), lk=LK, pub=PUB)[1].get("ok")) for i in range(14)]
check("new profiles from one address: ten an hour, then it's said", made == [True] * 10 + [False] * 4, made)
real = guard._clock
guard._clock = lambda: real() + 3601 * 1000
check("... an hour later, again", portal("/portal/register", nick="Later", login=L("laterpass"), lk=LK, pub=PUB)[1].get("ok"))
guard._clock = real

# 7. A lock stays until its time, whoever else tries what.
guard.reset()
for i in range(barkeep.ADMIN_LOCK_AFTER):
    barkeep._check_admin_pw("nope", "10.0.7.%d" % i)
for i in range(5):
    asyncio.run(barkeep._profile_pw("rod", L("wrong%03d" % i), "10.0.8.%d" % i))
for i in range(300):
    asyncio.run(barkeep._profile_pw("nobody%d" % i, L("x%07d" % i), "10.1.%d.%d" % (i // 250, i % 250)))
check("300 names nobody has, from 300 addresses: /admin's lock holds", guard.locked("door:admin") > 0, len(guard._fails))
check("... and rod's", guard.locked("nick:rod") > 0)
check("... in bounded memory", len(guard._fails) <= guard.MAX_KEYS, len(guard._fails))
guard.reset()
for i in range(barkeep.ADMIN_LOCK_AFTER - 1):
    barkeep._check_admin_pw("nope", "10.0.7.%d" % i)
for i in range(300):
    asyncio.run(barkeep._profile_pw("nobody%d" % i, L("x%07d" % i), "10.1.%d.%d" % (i // 250, i % 250)))
barkeep._check_admin_pw("nope", "10.0.7.99")
check("... wrong tries at /admin aren't forgotten either", guard.locked("door:admin") > 0)
guard.PW_BUDGET = 1000
print('FAILURES:', FAIL)
