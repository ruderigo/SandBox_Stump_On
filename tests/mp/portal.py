# The welcome portal (1.0.0-beta.144; Rodrigo, 22 Dec; the E4 design) on the
# board's MicroPython: /rrc opens on it; a guest is firefly-xxxx and goes in
# with one tap; registering and logging in take a login value and the
# identity locked, never the password, on HTTPS only; a new password locks
# the identity again; the admin's reset drops it and the next login gives
# a new one; leaving goes back to the portal; /profile has no password form.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import json, hashlib, binascii
import profiles, rrc, guard, i18n
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


def L(pw):
    """A login value, as the browser derives one (64 hex)."""
    return binascii.hexlify(hashlib.sha256(pw.encode()).digest()).decode()


def cookies():
    return [l.split(': ', 1)[1] for l in LAST_HEAD[0].split('\r\n') if l.lower().startswith('set-cookie')]


def portal(path, secure=True, cookie=None, **f):
    h = ("Content-Type: application/json",) + (("Cookie: " + cookie,) if cookie else ())
    s, ct, b = req(path, body=json.dumps(f).encode(), headers=h, secure=secure)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, {"raw": b[-200:]}


profiles.reset(ROOT + "/profiles_portal.json")
guard.reset()
V = 'Cookie: stump_v=v' + 'e' * 20
i18n.set_lang('v' + 'e' * 20, 'en')

# 1. /rrc opens on the portal.
s, ct, b = req('/rrc', headers=(V,), secure=True)
check("/rrc without a session: the welcome portal", s.startswith('200') and "Continue as a guest" in b
      and "id='login'" in b and "id='register'" in b and "/e2e.js" in b and "id='log'" not in b, b[:300])
s, ct, b = req('/rrc', headers=(V,))
check("... on plain HTTP: the guest only, no login or register", "Continue as a guest" in b
      and "id='login'" not in b and "id='register'" not in b and "secure page only" in b, b[:300])

# 2. A guest, one tap.
s, ct, b = req('/portal/guest', body=b'x', headers=(V,))
check("continue as a guest: back to /rrc, past the portal (a cookie)", s.startswith('303')
      and "Location: /rrc" in LAST_HEAD[0] and any(c.startswith('stump_in=v' + 'e' * 20 + ';') for c in cookies()), LAST_HEAD[0])
s, ct, b = req('/rrc', headers=(V + '; stump_in=1',), secure=True)
check("... then /rrc is the chat", "id='log'" in b and "Continue as a guest" not in b, b[:200])
check("a guest's name is firefly-xxxx", rrc.default_nick('v' + 'e' * 20).startswith('firefly-')
      and rrc.is_default_nick('firefly-1a2b') and rrc.is_default_nick('guest-1a2b'), rrc.default_nick('x'))
check("... and a guest may still /nick (Rodrigo, 22 Dec)",
      rrc.handle_input('v' + 'e' * 20, 'main', '/nick wanderer') is not None
      and rrc.get_user('v' + 'e' * 20)['nick'] == 'wanderer', rrc.get_user('v' + 'e' * 20))

# 3. Register: a login value and the identity locked; the password never comes.
LK, PUB = "QUJD" * 30 + "RA==", "ab" * 64
s, d = portal('/portal/register', cookie='stump_v=v' + 'f' * 20, nick='Lune', login=L('lunepass'), lk=LK, pub=PUB)
cs = cookies()
check("register: ok, logged in (a Secure session cookie)", d.get('ok') and d.get('nick') == 'Lune'
      and any(c.startswith('stump_p=s') and 'Secure' in c for c in cs), (d, cs))
check("... the Stump keeps the login value's hash and the identity locked, with its public key",
      profiles.check('lune', L('lunepass')) and profiles.get('lune')['lk'] == LK and profiles.get('lune')['pub'] == PUB)
check("... its key not listed for sealed DMs yet: the chat page gives it, with its proof (1.0.0-beta.147)", rrc.key_of(nick='Lune') is None)
tok = [c for c in cs if c.startswith('stump_p=')][0].split(';')[0].split('=', 1)[1]
P = 'stump_p=' + tok
s, d = portal('/portal/register', nick='lune', login=L('other111'), lk=LK, pub=PUB)
check("a nick already registered: refused, pick another", not d.get('ok') and len(profiles.all_profiles()) == 1, d)
s, d = portal('/portal/register', nick='Moss', login='lunepass', lk=LK, pub=PUB)
check("a password sent as typed (not a login value): refused", not d.get('ok') and not profiles.is_registered('moss'), d)
s, d = portal('/portal/register', nick='Moss', login=L('mosspass'))
check("no identity sent: refused (an identity and a profile go together)", not d.get('ok')
      and not profiles.is_registered('moss'), d)
s, d = portal('/portal/register', secure=False, nick='Moss', login=L('mosspass'), lk=LK, pub=PUB)
check("on plain HTTP: refused", s.startswith('403') and not profiles.is_registered('moss'), (s, d))

# 4. The chat, logged in: the page knows the profile (its identity is unlocked in the browser).
s, ct, b = req('/rrc', headers=('Cookie: ' + P,), secure=True)
check("/rrc logged in: the chat, told the profile's name", "id='log'" in b and 'var PROFILE="Lune"' in b, b[:200])

# 5. Log in: the locked identity handed back.
s, d = portal('/portal/login', nick='LUNE', login=L('lunepass'))
check("log in: the locked identity and its public key handed back", d.get('ok') and d.get('lk') == LK
      and d.get('pub') == PUB and d.get('nick') == 'Lune', d)
# One session per profile (Rodrigo, 23 Dec, 1.0.0-beta.145): the new login
# ends the other device's session; its page goes back to the portal.
old_tok = P.split('=', 1)[1]
check("a new login ends the profile's other session", profiles.session_nick(old_tok) is None, old_tok)
s, ct, b = req('/rrc/poll?room=main&since=0', headers=('Cookie: ' + P,), secure=True)
check("... that browser's poll says it isn't logged in any more (its page goes to the portal)",
      json.loads(b).get('registered') is False, b[:200])
s, d = portal('/portal/login', nick='Lune', login=L('lunepass'))
P = 'stump_p=' + [c for c in cookies() if c.startswith('stump_p=')][0].split(';')[0].split('=', 1)[1]
s, d = portal('/portal/mine', cookie=P)
check("its own page gets the locked identity without a new login", d.get('ok') and d.get('lk') == LK
      and profiles.session_nick(P.split('=', 1)[1]) == 'Lune', d)

# 6. A new password: the same identity, locked again.
s, d = portal('/portal/password', cookie=P, old=L('wrongone'), login=L('lunepas2'), lk='TkVX')
check("a new password with the wrong old one: refused", not d.get('ok') and profiles.check('lune', L('lunepass')), d)
s, d = portal('/portal/password', cookie=P, old=L('lunepass'), login=L('lunepas2'), lk='TkVX')
check("a new password: the identity locked again, same public key", d.get('ok') and profiles.check('lune', L('lunepas2'))
      and profiles.get('lune')['lk'] == 'TkVX' and profiles.get('lune')['pub'] == PUB, d)
P = 'stump_p=' + [c for c in cookies() if c.startswith('stump_p=')][0].split(';')[0].split('=', 1)[1]

# 7. The admin's reset: the identity dropped; the next login makes a new one.
form = 'admin_pass=pw&nick=Lune&login=' + L('adminpw1') + '&action=reset'
s, ct, b = req('/admin/profiles', body=form.encode(), headers=("Content-Type: application/x-www-form-urlencoded",))
check("the admin's reset: a login value from the admin's browser, the identity dropped",
      profiles.check('lune', L('adminpw1')) and profiles.get('lune')['lk'] == '' and profiles.get('lune')['pub'] == '', b[-200:])
s, d = portal('/portal/login', nick='Lune', login=L('adminpw1'))
check("... the next login: no identity handed back", d.get('ok') and d.get('lk') == '', d)
P = 'stump_p=' + [c for c in cookies() if c.startswith('stump_p=')][0].split(';')[0].split('=', 1)[1]
s, d = portal('/portal/identity', cookie=P, lk=LK, pub='cd' * 64)
check("... its browser's new identity kept", d.get('ok') and profiles.get('lune')['pub'] == 'cd' * 64)
s, d = portal('/portal/identity', cookie=P, lk='TkVX', pub='ef' * 64)
check("... and only once: an identity isn't replaced that way", not d.get('ok') and profiles.get('lune')['pub'] == 'cd' * 64)
s, ct, b = req('/admin/profiles', body=b'admin_pass=pw&nick=Lune&pw=typed123&action=reset',
               headers=("Content-Type: application/x-www-form-urlencoded",))
check("the admin's reset with a password as typed: refused", profiles.check('lune', L('adminpw1')), b[-200:])

s, ct, b = req('/profile', headers=('Cookie: ' + P,), secure=True)
check("/profile logged in: the new password is turned into a login value in the page",
      "id='pwchange'" in b and "/e2e.js" in b and "action='/profile/password'" not in b, b[-400:])
check("... and leaving with your key: opened in the page, nothing posted (1.0.0-beta.165)", "id='take'" in b and "/key.js" in b
      and 'KEY.leave(' in b and ',"Lune")' in b and "id='logoutf'" in b, b[-900:])
i18n.set_lang('v' + 'e' * 20, 'en')
s, ct, b = req('/rrc', headers=(V,), secure=True)
check("your own key: offered at the portal, on HTTPS", "id='own'" in b and "/key.js" in b and "OWN_TEXT" not in b, b[:300])
s, ct, b = req('/rrc', headers=(V,))
check("... not on plain HTTP", "id='own'" not in b and "/key.js" not in b)

# 8. Leaving: back to the portal.
s, d = portal('/portal/leave', cookie=P)
cs = cookies()
check("leaving: both cookies cleared", d.get('ok') and any(c.startswith('stump_p=;') and 'Max-Age=0' in c for c in cs)
      and any(c.startswith('stump_in=;') and 'Max-Age=0' in c for c in cs), cs)

# 9. /profile: no password form for the Stump to read.
s, ct, b = req('/profile', headers=(V,), secure=True)
check("/profile not logged in: a link to the portal, no form posting a password",
      "href='/rrc'" in b and "/profile/login" not in b and "/profile/register" not in b and "name='pw'" not in b, b[-400:])
# ── Two browsers of one laptop are two guests, whatever cookie is lost (1.0.0-beta.150) ──
import rrc


def jar():
    return dict(c.split(';')[0].split('=', 1) for c in cookies())


def poll(ck=None):
    return json.loads(req('/rrc/poll?room=main&since=0', headers=('Cookie: ' + ck,) if ck else ())[2])


def one():
    """A new browser through the portal: its cookies."""
    req('/rrc')
    j = jar()
    req('/portal/guest', headers=('Cookie: stump_v=' + j['stump_v'],), method='POST')
    j.update(jar())
    return j


a, b = one(), one()
check("the portal's cookie carries the guest's own ID", a['stump_in'] == a['stump_v'] and a['stump_v'] != b['stump_v'], (a, b))
na, nb = poll('stump_in=' + a['stump_in'])["nick"], poll('stump_in=' + b['stump_in'])["nick"]
check("both lost their visitor cookie: still two guests, each the one it was",
      na == rrc.default_nick(a['stump_v']) and nb == rrc.default_nick(b['stump_v']) and na != nb, (na, nb))
poll('stump_in=' + a['stump_in'])
check("... and given it again", jar().get('stump_v') == a['stump_v'], cookies())
req('/rrc/send', body=b'/nick anna', headers=('Cookie: stump_in=' + a['stump_in'],), method='POST')
check("... a /nick in one leaves the other alone", poll('stump_in=' + a['stump_in'])["nick"] == "anna" and poll('stump_in=' + b['stump_in'])["nick"] == nb)
got = []
for i in range(2):          # past the portal before beta.150 ("1"), the visitor cookie gone
    n = poll('stump_in=1')["nick"]
    j = jar()
    got.append((n, j.get('stump_v'), j.get('stump_in')))
check("past the portal since before this release: each given an ID of its own, in both cookies",
      got[0][0] != got[1][0] and all(v and v == p and n == rrc.default_nick(v) for n, v, p in got), got)
req('/rrc', headers=('Cookie: stump_in=1; stump_v=' + a['stump_v'],))
check("... with its visitor cookie: the portal's is brought up to date", jar().get('stump_in') == a['stump_v'], cookies())
rrc.touch_user('127.0.0.1', nick='app')
rrc.touch_user('10.0.0.1', nick='app')
ip = [u for u in rrc._users if '.' in u and u != '10.0.0.1']
v = 'v' + '9' * 20
check("a browser doesn't take over the nick of an app at its address", poll('stump_v=' + v)["nick"] == rrc.default_nick(v), ip)

print('FAILURES:', FAIL)
