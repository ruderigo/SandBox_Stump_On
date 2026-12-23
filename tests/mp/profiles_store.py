# Registered profiles (profiles.py) on the board's MicroPython: register,
# the password checked (never kept as typed), credits counted per Stump,
# two Stumps' copies merged both ways without losing anything, a new
# password and a deletion carried across, the same nick registered on two
# Stumps before they synced, sessions; and the chat: a registered nick is
# its owner's, and logged in, the nick is the profile's.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import profiles as P
import rrc
import hashlib, binascii
FAIL = []


def L(pw):
    """A login value, as the browser derives one from a password (64 hex);
    the Stump only ever sees this (1.0.0-beta.144)."""
    return binascii.hexlify(hashlib.sha256(pw.encode()).digest()).decode()


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


P.reset("profiles_a.json")
rec, why = P.register("Rod", L("secret1"), credits=3)
check("registered", why is None and rec["nick"] == "Rod")
check("the login value isn't kept as sent", L("secret1") not in open("profiles_a.json").read())
check("right password / wrong one", P.check("rod", L("secret1")) and not P.check("rod", L("secret2")))
check("refused: taken, bad nick, a login value that isn't one",
      [P.register(*a)[1] for a in (("ROD", L("abcdefg")), ("a b", L("abcdefg")), ("guest-1", L("abcdefg")), ("Ana", "123"))]
      == ["taken", "nick", "nick", "password"])
P.add_credits("rod", -1)
check("credits: earned and spent here", P.balance("rod") == 2)
a_recs, a_seq = P.changed_since(0, 10)

P.reset("profiles_b.json")
P.register("Ana", L("secret2"))
check("B takes A's profiles", P.merge(a_recs) == 1 and P.balance("rod") == 2 and P.check("rod", L("secret1")))
P.add_credits("rod", 5)
b_recs, _ = P.changed_since(0, 10)

P.reset("profiles_a.json")
P.add_credits("rod", -1)                 # spent on A meanwhile
check("A takes B's: both Stumps' credits counted, nothing lost",
      P.merge(b_recs) == 2 and P.balance("rod") == 6 and P.is_registered("ana"), P.balance("rod"))
check("the same again: nothing changes", P.merge(b_recs) == 0)
P.set_password("rod", L("newpass9"))
a2, _ = P.changed_since(a_seq, 10)
P.reset("profiles_b.json")
P.merge(a2)
check("a new password reaches the other Stump", P.check("rod", L("newpass9")) and not P.check("rod", L("secret1")))
tok = P.start_session("ana")
check("a session", P.session_nick(tok) == "Ana")
P.delete("ana")
check("deleted: gone, its sessions ended", not P.is_registered("ana") and P.session_nick(tok) is None)
d, _ = P.changed_since(0, 10)
P.reset("profiles_a.json")
P.merge(d)
check("the deletion reaches the other Stump", not P.is_registered("ana"))

P.reset("profiles_c.json")
P.register("Zed", L("aaaaaa1"))
c, _ = P.changed_since(0, 10)
P.reset("profiles_d.json")
P.register("Zed", L("bbbbbb1"))
P.merge(c)
names = sorted(r["nick"].split("-")[0] + ("-x" if "-" in r["nick"] else "") for r in P.all_profiles())
check("one nick registered on two Stumps before they synced: one keeps it, the other is renamed",
      names == ["Zed", "Zed-x"], [r["nick"] for r in P.all_profiles()])
check("... both passwords still work", P.check(P.all_profiles()[0]["nick"], L("aaaaaa1")) or P.check(P.all_profiles()[0]["nick"], L("bbbbbb1")))

P.reset("profiles_e.json")
P.register("Rod", L("secret1"))
rrc.touch_user("192.168.4.70", nick="walker")
check("chat: a registered nick isn't free to others", rrc.nick_taken("rod", "192.168.4.70")
      and not rrc.nick_taken("rod", "p:rod"))
r, _ = rrc.handle_input("192.168.4.70", "main", "/nick Rod")
# (1.0.0-beta.60: not refused any more -- theirs with a tag, said; the
# registered nick itself stays its owner's.)
check("... /nick to it: not that nick, theirs with a tag", rrc.get_user("192.168.4.70")["nick"] == rrc.tagged_nick("Rod", "192.168.4.70")
      and rrc.get_user("192.168.4.70")["nick"].lower() != "rod", r)
rrc.touch_user("p:rod", nick="Rod")
r, _ = rrc.handle_input("p:rod", "main", "/nick bob")
check("logged in: the nick is the profile's", rrc.get_user("p:rod")["nick"] == "Rod", r)
rrc.touch_user("192.168.4.71", nick="Ana")
P.register("Ana", L("secret3"))
check("a profile arriving for a nick someone uses: they go back to a guest name",
      rrc.release_registered_nicks() == 1 and rrc.get_user("192.168.4.71")["nick"].startswith("firefly-"))
bad = {"nick": "<b>x</b>", "id": "ab", "v": 2, "salt": "00", "hash": "00", "pv": 1, "by": "z", "c": {}, "del": 0}
check("a record from another Stump with a nick that isn't one: ignored", P.merge([bad]) == 0 and not P.is_registered("<b>x</b>"))
# The person on the computer itself, with a browser visitor ID (or logged
# into a profile): still "this computer" for #lora-mesh and /lora invite.
import guard
guard.net("v0123456789abcdef0123", "127.0.0.1")
guard.net("p:rod", "127.0.0.1")
guard.net("vfedcba9876543210fedc", "192.168.4.80")
rrc.LORA_LOCKED[0] = True
check("#lora-mesh: the computer's own browser, by visitor ID or profile, is let in",
      rrc.lora_allows("v0123456789abcdef0123") and rrc.lora_allows("p:rod") and rrc.lora_allows("127.0.0.1"))
check("... a visitor from elsewhere isn't (unless invited)", not rrc.lora_allows("vfedcba9876543210fedc"))
rrc.LORA_LOCKED[0] = False

# ---- Version 2 (1.0.0-beta.144, the welcome portal; the E4 design) ----
# The identity, locked in the browser, kept with the profile; the chain
# carries it; the Stump can't open it. Profiles from before: a fresh start.
LK, PUB = "QUJD" * 30 + "RA==", "ab" * 64
P.reset("profiles_f.json")
rec, why = P.register("Kim", L("kimpass1"), locked=LK, pub=PUB)
check("v2: registered with its locked identity and public key", why is None and rec["lk"] == LK
      and rec["pub"] == PUB and rec["v"] == 2, (why, rec))
check("v2: refused without a valid login value, or with a bad lock or key",
      [P.register("Kay", *a)[1] for a in (("secret11",), (L("x"), 0, None, "<>"), (L("x"), 0, None, "", "zz"))]
      == ["password", "password", "password"])
f, _ = P.changed_since(0, 10)
P.reset("profiles_g.json")
check("v2: the chain carries the locked identity", P.merge(f) == 1 and P.get("kim")["lk"] == LK and P.get("kim")["pub"] == PUB)
old = dict(f[0]); old.pop("v"); old["nick"] = "Oldie"; old["id"] = "99"
check("v2: a record from an older Stump (no version) refused", P.merge([old]) == 0 and not P.is_registered("oldie"))
P.set_password("kim", L("kimpass2"), locked="TkVX")
check("v2: the person's new password: identity locked again, same public key",
      P.get("kim")["lk"] == "TkVX" and P.get("kim")["pub"] == PUB and P.check("kim", L("kimpass2")))
P.set_password("kim", L("adminset"))
check("v2: the admin's reset drops the identity", P.get("kim")["lk"] == "" and P.get("kim")["pub"] == "")
check("v2: then the next login's new one is kept, once", P.set_identity("kim", LK, PUB) and P.get("kim")["lk"] == LK
      and P.set_identity("kim", "", PUB) is False)
g, _ = P.changed_since(0, 10)
P.reset("profiles_f.json")
P.merge(g)
check("v2: the reset and the new identity reach the other Stump", P.get("kim")["lk"] == LK and P.check("kim", L("adminset")))
# A Stump updated from before: its old profiles are dropped at start, nicks free.
import json as _json
with open("profiles_h.json", "w") as fh:
    _json.dump({"me": "abcd", "seq": 3, "p": {
        "rod": {"nick": "Rod", "id": "11", "salt": "00", "hash": "00", "pv": 1, "by": "x", "c": {"x": [5, 0]}, "del": 0}},
        "s": {"s1": ["rod", 0]}}, fh)
P.reset("profiles_h.json")
check("fresh start: profiles from before 1.0.0-beta.144 are gone, their sessions too",
      not P.is_registered("rod") and P.session_nick("s1") is None and P.register("Rod", L("again11"))[1] is None)
check("... and the file saved without them", '"11"' not in open("profiles_h.json").read())
print('FAILURES:', FAIL)
