# TribeNet, step 1 (1.0.0-beta.172): the gate on one Stump. The admin makes
# the tribe; everyone is in the lobby; a gatekeeper's one-time code lets one
# person in; what's inside shows to members only. Each way in is walked as a
# client walks it (the web server, an app on LoRa), and then everything a
# person in the lobby can ask for is asked, looking for words said inside.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady, time
import config
config.AUTH_ADMIN_PASSWORD = 'pw'
config.APP_HELLO = True
config.FEATURES = ("chat", "billboard", "files", "about")
import rrc, rrc_mesh, i18n, plugins, profiles, mods, guard, features, frontier, billboard, letters
frontier.reset(ROOT + '/frontier.json')
mods.reset(ROOT + '/mods.json')
profiles.reset(ROOT + '/profiles.json')
# A board stopped in its first minute (Arborist resets one each time it connects):
# the next start loads no packs, but the one that keeps a tribe's gate.
frontier.put({"by": "tribenet", "lobby": {"on": True, "room": "lobby", "wifi": True, "lora": True}, "mods": {}})
plugins._write_marker({'plugin': None})
RUNNING = plugins.load_all()
frontier.put(None)
plugins._rate_ok = lambda c: True
from tribenet import gate, install
gate.reset(ROOT + '/tribenet.json')
rrc.LORA_NONE[0] = False
rrc.NODE.update({'name': 'LaBuche', 'lxmf': '0' * 32})
guard.allow = lambda *a, **k: True            # (speed limits have their own tests)
barkeep.arrivals.ready = lambda: True
FAIL = []
SKIP = [0]
_s, _ms = steady.s, steady.ms
steady.s = lambda: _s() + SKIP[0]
steady.ms = lambda: _ms() + SKIP[0] * 1000


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:700]))
    if not c:
        FAIL.append(n)


PW = 'ab' * 32
PUB = '12' * 64


def profile(nick):
    """A profile, logged in: its cookie."""
    rec, why = profiles.register(nick, PW, locked='AAAA', pub=PUB)
    assert rec, why
    return 'stump_p=' + profiles.start_session(nick)


def web(path, who, body=b'', method=None):
    s, ct, b = req(path, body=body, headers=('Cookie: ' + who,) if who else (), method=method, secure=True)
    return s, b


def say(text, who):
    return json.loads(web('/rrc/send', who, text.encode(), 'POST')[1])


def poll(who, since=0):
    return json.loads(web('/rrc/poll?room=x&since=%d' % since, who)[1])


def admin(by, **f):
    f.update({'admin_pass': 'pw', 'plugin': 'tribenet'})
    b = '&'.join(k + '=' + barkeep._url_encode(v) for k, v in f.items())
    return web('/admin/panel', by, b.encode(), 'POST')[1]


check('a start cut short before: the pack that keeps the gate runs all the same', 'tribenet' in RUNNING and plugins._safe['on'], RUNNING)

# -- a wild Stump, in use -----------------------------------------------------------
ROD, ANA, ZOE = profile('Rod'), profile('Ana'), profile('Zoe')
GUEST, GID = 'stump_v=v' + 'a' * 20, 'v' + 'a' * 20
for c in ('p:rod', 'p:ana', 'p:zoe', GID):
    i18n.set_lang(c, 'en')
for w in (ROD, ANA, ZOE, GUEST):
    poll(w)
p = poll(GUEST)
check('a wild Stump: nothing of a gate anywhere', 'gate' not in p and p['room'] == 'main' and 'lobby' not in p['rooms'], p)
check('... its home page shows everything', all(x in web('/', GUEST)[1] for x in ("'/files'", "'/billboard'", "'/tools'", "'/about'")))
check('... and /enter says there is no tribe', "isn't a tribe" in str(say('/enter X', GUEST)['replies']))
say('/msg Ana kept from before', ROD)

# -- the admin makes the tribe -------------------------------------------------------
check('the admin is offered a tribe', "value='make'" in [h for n, t, h in plugins.admin_panels('en', 'pw') if n == 'tribenet'][0])
ans = admin(ROD, do='make', name='Les Bois')
check('the tribe is made', frontier.on() and 'Les Bois is made' in ans, ans[:300])
check('... the admin is in', frontier.inside('p:rod') and poll(ROD)['room'] == 'main')
for who, cid in ((ANA, 'p:ana'), (ZOE, 'p:zoe'), (GUEST, GID)):
    p = poll(who)
    check('... everyone else is in the lobby: ' + cid, p['room'] == 'lobby' and p['rooms'] == ['lobby'] and not p['gate']['in'], p)
check('... with what was theirs: their private messages', any('kept from before' in m['body'] for m in poll(ANA)['dms']))
check("... the access mode has left /admin", "name='auth_mode'" not in ans)

ans = admin(ROD, do='keeper', who='ana')
check('a gatekeeper is named, and is a member', frontier.gatekeeper('p:ana') and frontier.inside('p:ana') and poll(ANA)['room'] == 'main', ans[:200])
check('... a guest can\'t be one', 'passing guest' in admin(ROD, do='keeper', who=poll(GUEST)['nick']))

# -- inside: words nobody in the lobby may ever get -----------------------------------
SECRET = 'murmure'
say('/join ' + SECRET + 'room', ROD)
say('the ' + SECRET + ' line', ROD)
say('/topic ' + SECRET + ' topic', ROD)
say('/join main', ROD)
say('another ' + SECRET, ROD)
with open(fserv.SHARED_DIR + '/' + SECRET + '.txt', 'w') as f:
    f.write(SECRET)
billboard._append_entry(SECRET + ' title', SECRET + ' body', 'p:rod')
INNER = profile(SECRET + 'bob')                # a member, whose name is a secret too
i18n.set_lang('p:' + SECRET + 'bob', 'en')
gate.admit('p:' + SECRET + 'bob', 'Ana')
poll(INNER)
say('hello from ' + SECRET, INNER)
check('a member reads it', SECRET in json.dumps(poll(ANA)) and SECRET in web('/files', ANA)[1])


def leaks(where, got):
    check('the lobby never gets a word from inside: ' + where, SECRET not in str(got).lower(), got)


for who, name in ((GUEST, 'guest'), (ZOE, 'profile')):
    for path in ('/', '/files', '/files.json', '/files.json?q=' + SECRET[:3], '/billboard', '/billboard.json', '/download?f=x',
                 '/rrc', '/rrc/poll?room=main&since=0', '/rrc/poll?room=' + SECRET + 'room&since=0', '/node.json', '/stumps.json', '/plugins.json', '/hw.json',
                 '/tools', '/tools.json', '/about', '/profile', '/address', '/p/tribenet/', '/p/tribenet', '/chain.json',
                 '/rrc/key?nick=Rod', '/rrc/voice?for=Rod', '/rrc/voice?id=1'):
        s, b = web(path, who)
        leaks(name + ' ' + path, b.replace('/files.json?q=' + SECRET[:3], ''))
    for path in ('/files', '/files.json', '/billboard', '/billboard.json', '/download?f=' + SECRET + '.txt', '/p/tribenet/'):
        check(name + ': ' + path.split('?')[0] + ' is not there', web(path, who)[0].startswith('404'), web(path, who)[0])
    check(name + ': nor can anything be put there', web('/upload', who, b'x' * 10)[0].startswith('404') and web('/post', who, b'title=x')[0].startswith('404'))
    check(name + ': no tile, no link for it', "'/files'" not in web('/', who)[1] and "'/billboard'" not in web('/rrc', who)[1] and "'/tools'" in web('/', who)[1])
    for q in (SECRET, 'files', 'board'):
        leaks(name + ' asks the librarian', web('/chat', who, q.encode())[1].replace(SECRET, '', 1) if q == SECRET else web('/chat', who, q.encode())[1])
    for c in ('/rooms', '/names', '/who', '/join main', '/join newroom', '/part', '/topic', '/topic mine', '/board', '/post a | b', '/roles', '/bans',
              '/bans #' + SECRET[:3], '/kick #main Rod', '/mode #main', '/help', '/people', '/gate', '/letin Rod', '/putout Rod', '/whoami',
              '/lora', '/invite Rod', '!list', '!find murm', '/fshelp', '/me waves', 'hello lobby', '/msg Rod hi', '/msg nobody hi'):
        r = say(c, who)
        leaks(name + ' types ' + c, r)
    p = poll(who)
    leaks(name + ' reads the lobby', p)
    check(name + ': still in the lobby, whatever they typed', p['room'] == 'lobby' and p['rooms'] == ['lobby'], p['rooms'])
check('... no room was made from the lobby', not rrc.room_exists('newroom'), rrc.room_names())
bob = SECRET + 'bob'
a, b = str(say('/msg ' + bob + ' hi', GUEST)['replies']), str(say('/msg nobody hi', GUEST)['replies'])
check('someone inside and nobody at all: the same answer', a.replace(bob, 'X') == b.replace('nobody', 'X'), (a, b))
k1, k2 = web('/rrc/key?nick=' + bob, GUEST), web('/rrc/key?nick=nobody', GUEST)
check('... and for their key', k1 == k2, (k1, k2))
addr = rrc._lxmf_address(bytes.fromhex(PUB)).hex()
rrc._users['p:' + bob].update({'pub': PUB, 'addr': addr})
sealed = rrc.SEALED_PREFIX + rrc._b64(data=bytes.fromhex(addr) + b'\x01' * 120)
n = len(rrc._dms.get('p:' + bob, []))
say('/msg Ana ' + sealed, GUEST)
check('a message sealed to someone inside, sent with a gatekeeper\'s name on it: refused',
      len(rrc._dms.get('p:' + bob, [])) == n and not rrc._held.get(addr), rrc._dms.get('p:' + bob))
v = web('/rrc/voice?to=Ana&sealed=1&ms=2000', GUEST, bytes.fromhex(addr) + b'\x02' * 200, 'POST')[1]
check('... and a voice note', len(rrc._dms.get('p:' + bob, [])) == n and '[DM]' not in v, v)

# -- what the lobby is for ------------------------------------------------------------
p = poll(GUEST)
names = [x[0] for x in p['people']]
check('in the lobby: those there, and the gatekeeper, always', 'Ana' in names and 'Zoe' in names and 'Rod' not in names, names)
check('... where she is isn\'t said', [x for x in p['people'] if x[0] == 'Ana'][0][1] == 'lobby')
check('... the topic says who to talk to', 'Ana' in p['topic'] and 'Les Bois' in p['topic'], p['topic'])
say('bonjour', GUEST)
check('they talk together', any(m['body'] == 'bonjour' for m in poll(ZOE)['messages']))
say('/msg Ana let me in please', GUEST)
say('/msg Zoe salut', GUEST)
check('... write to the gatekeeper, and to each other', any('let me in' in m['body'] for m in poll(ANA)['dms']) and any('salut' in m['body'] for m in poll(ZOE)['dms']))
check('the lobby is open to a member too, who stays as long as she likes',
      say('/join lobby', ANA)['room'] == 'lobby' and poll(ANA)['room'] == 'lobby' and poll(ANA)['room'] == 'lobby')
rrc._users['p:ana']['last_seen'] = -10 ** 6
rrc._users.pop('p:ana')
p = poll(GUEST)
check('a gatekeeper who isn\'t here still shows, as away', ['Ana', 'lobby', 1] in p['people'] and '\U0001f319' in p['topic'], (p['people'], p['topic']))
k = json.loads(web('/rrc/key?nick=Ana', GUEST)[1])
check('... with her key, to write to her sealed', k.get('pub') == PUB and k.get('gone'), k)
say('/join main', ANA)

# -- a code ---------------------------------------------------------------------------
def code_of(who):
    got = [m['body'] for m in poll(who)['dms'] if '/enter ' in m['body']]
    return got[-1].split('/enter ')[1][:9] if got else None


check('someone in the lobby can\'t make one', 'gatekeepers' in str(say('/letin Zoe', GUEST)['replies']) and not gate.codes())
check('nor a member who isn\'t a gatekeeper', 'gatekeepers' in str(say('/letin Zoe', INNER)['replies']))
check('a time that makes no sense is refused', '/letin' in str(say('/letin Zoe 9d', ANA)['replies']) and not gate.codes())
r = say('/letin Zoe 6h', ANA)['replies']
check('the gatekeeper sends one', 'code sent to Zoe' in str(r) and '6 h' in str(r), r)
c = code_of(ZOE)
check('... by private message, to her alone', c and len(c) == 9 and not code_of(GUEST) and c not in json.dumps(poll(ANA)['messages']), c)
check('... someone else can\'t use it', "doesn't work" in str(say('/enter ' + c, GUEST)['replies']) and not frontier.inside(GID))
check('a wrong one does nothing', "doesn't work" in str(say('/enter AAAA-AAAA', ZOE)['replies']) and not frontier.inside('p:zoe'))
gate.save()
gate._db[0] = None                                          # the Stump restarts
SKIP[0] += 3600
r = say('/enter ' + c.lower().replace('-', ' '), ZOE)
p = poll(ZOE)
check('hers works, after a restart, typed her way', frontier.inside('p:zoe') and p['room'] == 'main' and p['gate']['in'], (r, p['room']))
check('... once', c not in str(gate.load()['c']))
check('... and she sees the inside', SECRET in json.dumps(p) and web('/files', ZOE)[0].startswith('200'))

say('/letin ' + poll(GUEST)['nick'], ANA)
c = code_of(GUEST)
SKIP[0] += 86400 + 60
r = say('/enter ' + c, GUEST)
check('a code past its time is no use', "doesn't work" in str(r['replies']) and not frontier.inside(GID), r)
poll(ANA)
say('/letin ' + poll(GUEST)['nick'] + ' 1d', ANA)
c = code_of(GUEST)
say('/putout ' + poll(GUEST)['nick'], ANA)
check('nor one that was cancelled', "doesn't work" in str(say('/enter ' + c, GUEST)['replies']))

# -- a guest: the code, then a profile ---------------------------------------------------
say('/letin ' + poll(GUEST)['nick'] + ' 1d', ANA)
c = code_of(GUEST)
r = say('/enter ' + c, GUEST)['replies']
check('a guest is told a profile is missing, and isn\'t in yet', 'profile' in str(r) and not frontier.inside(GID), r)
body = json.dumps({'nick': 'Gus', 'login': PW, 'lk': 'AAAA', 'pub': '34' * 64}).encode()
s, ct, b = req('/portal/register', body=body, headers=('Cookie: ' + GUEST,), secure=True)
check('... their profile made, they\'re in', '"ok": true' in b and frontier.inside('p:gus'), b)
GUS = 'stump_p=' + profiles.start_session('Gus')
i18n.set_lang('p:gus', 'en')
check('... at the chat\'s door', poll(GUS)['room'] == 'main')
g2, gid2 = 'stump_v=v' + 'b' * 20, 'v' + 'b' * 20
i18n.set_lang(gid2, 'en')
poll(g2)
body = json.dumps({'nick': 'Nobody2', 'login': PW, 'lk': 'AAAA', 'pub': '35' * 64}).encode()
req('/portal/register', body=body, headers=('Cookie: ' + g2,), secure=True)
check('a profile without a code is in the lobby', profiles.get('Nobody2') and not frontier.inside('p:nobody2'))

# -- put out ------------------------------------------------------------------------------
check('a gatekeeper can\'t put out the admin', 'only the admin' in str(say('/putout Rod', ANA)['replies']) and frontier.inside('p:rod'))
say('/putout Gus', ANA)
p = poll(GUS)
check('put out: back in the lobby at once', p['room'] == 'lobby' and not p['gate']['in'], p['room'])
leaks('someone put out', dict(p, renamed={}))
say('/letin Gus', ANA)
say('/enter ' + code_of(GUS), GUS)
check('... and in again with a new code', frontier.inside('p:gus'))
mods._load()['roles']['p:gus'] = {'label': 'Gus', 'op': ['main'], 'mod': []}
check('an op isn\'t put out by a gatekeeper', 'only the admin' in str(say('/putout Gus', ANA)['replies']) and frontier.inside('p:gus'))
check('... by the admin, yes', 'back in the lobby' in admin(ROD, do='out', who='p:gus') and not frontier.inside('p:gus'))
check('... and from the lobby he is nobody\'s op', 'members' in str(say('/kick #main Zoe', GUS)['replies']))
say('/letin Gus', ANA)
c = code_of(GUS)
mods._load()['roles'].clear()
r = say('/ban pw #main Gus', ROD)
check('banned: his code is gone, and no new one is made', 'p:gus' not in gate.load()['c'] and 'code sent' not in str(say('/letin Gus', ANA)['replies']) and not gate.codes(), r)
say('/enter ' + c, GUS)
check('... the old one is no use', not frontier.inside('p:gus'))
say('/unban pw #main Gus', ROD)
poll(GUS)
check('... the ban lifted, he still needs one', not frontier.inside('p:gus'))

# -- the same name, someone else -------------------------------------------------------------
profiles.delete('Zoe')
ZOE2 = profile('Zoe')
check('a member\'s profile deleted, its name taken by someone else: not a member', not frontier.inside('p:zoe'))

# -- the gatekeeper's page ---------------------------------------------------------------------
poll(GUEST), poll(ZOE2)
s, b = web('/p/tribenet/', ANA)
check('a gatekeeper\'s page: the lobby and the members', s.startswith('200') and 'Zoe' in b and bob in b, b[:400])
check('... without anyone\'s id', GID not in b and GID[1:] not in b and 'p:zoe' not in b)
check('... its card on her home page, on nobody else\'s', '/p/tribenet/' in web('/', ANA)[1] and '/p/tribenet/' not in web('/', INNER)[1]
      and '/p/tribenet/' not in web('/', GUEST)[1])
ref = install._ref('p:zoe')
s, b = web('/p/tribenet/', ANA, ('do=let&time=30m&who=' + ref).encode())
check('... a code sent from it', 'code sent to Zoe' in b and gate.codes().get('p:zoe'), b[:300])
s, b = web('/p/tribenet/', ANA, ('do=out&who=' + ref).encode())
check('... and cancelled', 'cancelled' in b and not gate.codes().get('p:zoe'), b[:300])
check('... nobody else can post to it', web('/p/tribenet/', INNER, ('do=let&time=30m&who=' + ref).encode())[0].startswith('404') and not gate.codes())

# -- the modules -----------------------------------------------------------------------------------
b = admin(ROD, do='modules', m_files='all', m_billboard='off', m_about='tribe', m_tools='tribe')
check('files for everyone', web('/files', GUEST)[0].startswith('200') and frontier.open_to('files') == 'all')
check('... the billboard off, for members too', web('/billboard', ROD)[0].startswith('404') and not features.enabled('billboard'))
check('... About and tools for the tribe', all(web(x, GUEST)[0].startswith('404') and web(x, ROD)[0].startswith('200') for x in ('/about', '/tools')))
check('... and the admin told what that means for FireFly', "can&#39;t download FireFly" in b or "can't download FireFly" in b, b[-200:])
check('the home page and the way in stay open', all(web(x, GUEST)[0].startswith('200') for x in ('/', '/rrc', '/address', '/profile')))
admin(ROD, do='modules', m_files='tribe', m_billboard='tribe', m_about='all', m_tools='all')
check('... and back', features.enabled('billboard') and web('/files', GUEST)[0].startswith('404'))

# -- over LoRa ------------------------------------------------------------------------------------------
class Msg:
    signature_validated = True
    via_propagation = False
    fields = {}

    def __init__(self, h, text, title='', ok=True):
        self.source_hash, self.text, self.title, self.signature_validated = bytes.fromhex(h), text, title, ok

    def content_as_string(self):
        return self.text

    def title_as_string(self):
        return self.title


class Router:
    delivery_destination = None
    peers = {}

    def packed_size(self, dest, text):
        return len(text)


R = Router()
APP, FAR = 'c4' * 16, 'd5' * 16
i18n.set_lang(APP, 'en')
rrc_mesh._stale_age = lambda m: None


def air(h, text, title='', ok=True):
    """What `h` is sent back for a message of theirs, then with the next pass."""
    del rrc_mesh._send_queue[:]
    rrc_mesh._first[:] = [0, 0]
    rrc_mesh.on_message(R, Msg(h, text, title, ok))
    if h in rrc_mesh._peers:
        rrc_mesh._flush_to_peer(R, h, rrc_mesh._peers[h])
    out = [q[2] for q in rrc_mesh._send_queue if q[0] != 'lb' and q[1] == bytes.fromhex(h)]
    del rrc_mesh._send_queue[:]
    return out


got = air(APP, '')
check('an app lands in the lobby, and is told whom to talk to', rrc_mesh._peers[APP]['room'] == 'lobby' and '#lobby' in str(got) and 'Ana' in str(got), got)
for c in ('/rooms', '/names', '/people', '/sync - - -', '/key ' + bob[:0] + 'Rod', '/join main', '/join another', '#main hello', '#' + SECRET[:3] + 'x hello', '/part', '/board',
          '/help', '/msg Rod hi', '/topic', '/roles', 'hello', '/gate'):
    leaks('an app sends ' + c, air(APP, c))
check('... never out of the lobby', rrc_mesh._peers[APP]['room'] == 'lobby' and not rrc.room_exists('another'))
check('... "#main hello" stays in the lobby', not any('hello' == m['body'] for m in rrc.since('main', 0)))
rrc.post('main', 'Rod', SECRET + ' while the app listens')
leaks('a line said inside', air(APP, '/names'))
nick = rrc_mesh._peers[APP]['nick']
air(APP, '/msg Ana I have a FireFly')
say('/letin ' + nick, ANA)
code = next((m['body'] for m in rrc._dms.get(APP, []) if '/enter ' in m['body']), '')
check('the code goes to the app', code, rrc._dms.get(APP))
got = air(APP, '/enter ' + code.split('/enter ')[1][:9])
check('... which comes in, to the room apps are in', frontier.inside(APP) and rrc_mesh._peers[APP]['room'] == rrc.MESH_ROOM and '#' + rrc.MESH_ROOM in str(got), got)
rrc.post(rrc.MESH_ROOM, 'Rod', 'welcome in')
check('... and hears it', 'welcome in' in str(air(APP, '/names')))
check('a message nobody can check is not a member\'s', air(APP, SECRET, ok=False) == [] and SECRET not in str(rrc.since(rrc.MESH_ROOM, 0)[-1]['body']))
NEW = 'e6' * 16
air(NEW, 'first word', ok=False)
check('someone never heard announcing: their first word waits for their introduction', NEW in rrc_mesh._waiting and NEW not in rrc_mesh._peers)
from urns.lxmf import LXMessage


def known(m):
    m.signature_validated = True
    return True


_chk, LXMessage.check_message = LXMessage.check_message, known
rrc_mesh._let_in(steady.s() + 31)
LXMessage.check_message = _chk
check('... then is said in the lobby', any(m['body'] == 'first word' for m in rrc.since('lobby', 0)) and rrc_mesh._peers[NEW]['room'] == 'lobby')
air('e7' * 16, 'who am I', ok=False)
rrc_mesh._let_in(steady.s() + 31)
check('... and if it never comes, isn\'t', not any(m['body'] == 'who am I' for m in rrc.since('lobby', 0)) and 'e7' * 16 not in rrc_mesh._peers)
say('/putout ' + nick, ANA)
check('put out: the lobby again, and nothing more', rrc_mesh._peers[APP]['room'] == 'lobby')
rrc.post(rrc.MESH_ROOM, 'Rod', SECRET + ' after')
leaks('an app put out', air(APP, '/names'))

# -- another Stump: outside, all of it -------------------------------------------------------------------
n = [len(rrc.since(r, 0)) for r in rrc.room_names()]
people = rrc.people()
for text, title in (('<eve> hi from over there', '#' + rrc.MESH_ROOM), ('[NAMES] eve bob', '#' + rrc.MESH_ROOM), ('[PEOPLE 1/1] main: eve', '#' + rrc.MESH_ROOM),
                    ('[ROOM] #x lora 1', '#x')):
    air(FAR, text, title)
check('another Stump\'s lines, names and rooms stay out', [len(rrc.since(r, 0)) for r in rrc.room_names()] == n and rrc.people() == people and FAR not in rrc_mesh._peers)
a, b = air(FAR, '[DM>Rod] <eve> hi'), air(FAR, '[DM>nobody] <eve> hi')
check('... a private message from there: no one by that name, whoever it\'s for', a and a[0].replace('Rod', 'X') == b[0].replace('nobody', 'X'), (a, b))
from urns.identity import Identity
from urns import umsgpack
far = Identity()
src = rrc._lxmf_address(far.get_public_key())
_recall = Identity.recall
Identity.recall = staticmethod(lambda d, *a, **k: far if bytes(d) == src else _recall(d, *a, **k))


class Dest:
    hash = b'0' * 16


R.delivery_destination = Dest
rrc_mesh._lb["router"] = R
rrc.mark_stump(src.hex())


def broadcast(seq):
    t = '<eve> by radio to all'
    rrc_mesh._lb_in(umsgpack.packb([b'lb1', src, b'boot', seq, t, far.sign(rrc_mesh._lb_signed(src, b'boot', seq, t))]), None)
    return any('by radio to all' in m['body'] for m in rrc.since(rrc.MESH_ROOM, 0))


check('... nor a broadcast of theirs on the radio', not broadcast(1) and src.hex() not in rrc_mesh._peers)
_ok, frontier.stump_ok = frontier.stump_ok, lambda h: True
check('... (which does come in without a gate)', broadcast(2))
frontier.stump_ok = _ok
frontier._sweep(())
Identity.recall, R.delivery_destination = _recall, None
rrc._stumps.clear()
check('... and that Stump isn\'t listed', rrc.stump_nicks() == [])

# -- no lobby: nobody new, members stay --------------------------------------------------------------------
admin(ROD, do='lobby', room='lobby', reach='off')
p = poll(GUEST)
check('no lobby: nothing at all for a stranger', p['rooms'] == [] and p['people'] == [] and p['messages'] == [] and 'nobody new' in p['topic'], p)
check('... nor in an app, said once', 'nobody new' in str(air(APP, 'hello')) and air(APP, 'hello') == [])
check('... a member as before', SECRET in json.dumps(poll(ROD)))
admin(ROD, do='lobby', room='salon', reach='two')
check('two lobbies, by another name', poll(GUEST)['room'] == 'salon' and not rrc.room_exists('lobby'))
air(APP, '')
check('... the apps\' own', rrc_mesh._peers[APP]['room'] == 'salon-lora', rrc_mesh._peers[APP]['room'])
check('... each sees its own people', nick not in [x[0] for x in poll(GUEST)['people']])
check('a room that exists can\'t become the lobby', 'exists already' in admin(ROD, do='lobby', room='main', reach='both'))

# -- the pack isn't running: closed, not open ----------------------------------------------------------------
plugins.set_enabled('tribenet', False)
check('the pack switched off: the gate is closed, to members too', not frontier.inside('p:rod') and poll(ROD)['room'].startswith('salon'))
leaks('with the pack off', web('/files', GUEST))
check('... and /admin says so, with the way to open it', 'name=\'plugin\' value=\'frontier\'' in __import__('admin_web')._render_admin_health('en', 'pw'))
plugins.set_enabled('tribenet', True)
check('... on again, everyone is where they were', frontier.inside('p:rod') and frontier.inside('p:ana'))
frontier._st[0] = None
with open(frontier.FILE, 'w') as f:
    f.write('{"by": "tri')
check('its settings unreadable: closed as well', frontier.on() and not frontier.offers(GID, 'files'))

# -- wild again -------------------------------------------------------------------------------------------------
frontier.put({"by": "tribenet", "name": "Les Bois", "mods": {}, "lobby": {"on": True, "room": "lobby", "wifi": True, "lora": True, "two": False}})
admin(ROD, do='leave')
check('leaving takes a yes', frontier.on())
admin(ROD, do='leave', sure='1')
p = poll(GUEST)
check('the tribe left: a wild Stump as before', not frontier.on() and 'gate' not in p and p['room'] == 'main' and 'lobby' not in p['rooms'], p)
check('... what was said inside is gone', SECRET not in json.dumps(p['messages']), p['messages'])
check('... nobody is a member of anything if there is a tribe again', gate.load()['m'] == {} and gate.load()['c'] == {})
check("... and the access mode is back", __import__('settings').has_access_modes())

print('FAILURES', FAIL)
