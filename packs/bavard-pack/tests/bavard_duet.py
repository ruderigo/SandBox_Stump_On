# The Bavard pack (run it with tests/run.py beside this file): two bots in one process, on a fake
# clock and a fake Reticulum (announces in memory), through the real
# plugins.py, its posting budget and the real room. Alone they post
# numbers; once they hear each other, in a room that reaches other Stumps,
# they play the corpus like two people (1.4): no link, each answering when
# the other's line arrives in the room. A line that never arrives is
# repeated after a while; a long silence parts them; a partner that walks
# back in (restarted) starts over at once, from where the play was.
import sys, os, time, re
class _M: pass
_m = _M(); _m.aes = lambda *a, **k: None
sys.modules['ucryptolib'] = _m; sys.modules['cryptolib'] = _m
sys.path.insert(0, '.')
try:
    import uasyncio as asyncio
except ImportError:
    import asyncio

FAIL = []
def check(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else '  ' + repr(info)))
    if not cond: FAIL.append(name)

# A second copy of the plugin, so there are two bots (two names, two budgets).
os.system('rm -rf bavardb && cp -r bavard bavardb')

import config
config.BAVARD_NICK = 'Bavard'; config.BAVARDB_NICK = 'Bavard2'
config.BAVARD_ROOM = config.BAVARDB_ROOM = 'bavard'
config.BAVARD_PACE = config.BAVARDB_PACE = 'quick'
config.BAVARD_ON = config.BAVARDB_ON = 'on'      # (a test tool: off by default)

SD = os.getcwd() + '/sdx'
os.system('rm -rf %s && mkdir -p %s/shared %s/tools/bavard %s/home' % (SD, SD, SD, SD))
for f in ('plugins_state.json', 'plugins_loading'):
    try: os.remove(f)
    except OSError: pass
import fserv
fserv.SD_MOUNT = SD; fserv.SHARED_DIR = SD + '/shared'; fserv.TOOLS_DIR = SD + '/tools'
fserv.HOME_DIR = SD + '/home'; fserv.LEDGER_FILE = SD + '/l.json'; fserv.sd_ok = True

# A tiny corpus: two plays, so the bots also go from one to the next.
PLAYS = {
    'un': ('Pièce Une', [('S', 'I, 1'), ('ALCESTE', 'a1'), ('PHILINTE', 'p1'), ('ALCESTE', 'a2'),
                         ('ORONTE', 'o1'), ('ALCESTE', 'a3'), ('S', 'I, 2'), ('PHILINTE', 'p2'),
                         ('ORONTE', 'o2'), ('ORONTE', 'o3'), ('ALCESTE', 'a4')]),
    'deux': ('Pièce Deux', [('S', 'I, 1'), ('VALÈRE', 'v1'), ('ÉLISE', 'e1'), ('VALÈRE', 'v2'),
                            ('HARPAGON', 'h1'), ('ÉLISE', 'e2')]),
}
with open(SD + '/tools/bavard/plays.txt', 'w') as idx:
    for slug in ('un', 'deux'):
        title, recs = PLAYS[slug]
        n = len([r for r in recs if r[0] != 'S'])
        idx.write('%s\t%s\t%d\n' % (slug, title, n))
        with open(SD + '/tools/bavard/%s.txt' % slug, 'w') as f:
            f.write('T\t%s\n' % title)
            for who, text in recs:
                f.write(('S\t%s\n' % text) if who == 'S' else ('L\t%s\t%s\n' % (who, text)))
SCRIPT = []
for slug in ('un', 'deux'):
    SCRIPT += [(PLAYS[slug][0], w, t) for w, t in PLAYS[slug][1] if w != 'S']

import plugins

# ── a fake clock for the bots and the budget ──
class Clock:
    t = 0
    base = int(time.time())
    def ticks_ms(self): return self.t
    def ticks_add(self, a, b): return a + b
    def ticks_diff(self, a, b): return a - b
    def time(self): return self.base + self.t // 1000
    def time_ns(self): return (self.base * 1000 + self.t) * 1000000
    def gmtime(self, s=None): return time.gmtime(self.time() if s is None else s)
CLOCK = Clock()
plugins._now_ms = CLOCK.ticks_ms
import barkeep
barkeep.plugin_posts_reset()

class FakeAsync:
    async def sleep_ms(self, ms):
        CLOCK.t += int(ms)
        await asyncio.sleep(0)
    async def sleep(self, s):
        CLOCK.t += int(s * 1000)
        await asyncio.sleep(0)

# ── a fake Reticulum: announces and links in memory ──
HEX = {'bavard': 'aa' * 16, 'bavardb': 'bb' * 16}
NET, ANN, QUEUE = {}, [], []
WIRE = [True]                     # False: packets are lost, silently

class FakeDoor:
    def __init__(self, plugin):
        self.plugin = plugin; self.hexhash = HEX[plugin]; self._on_link = None
        NET[self.hexhash] = self
    def on_link(self, fn): self._on_link = fn
    def handle(self, path, fn): pass
    def announce(self, app_data=None):
        for pl, fn in ANN:
            if pl != self.plugin:
                QUEUE.append(lambda fn=fn: fn(self.hexhash, app_data))
        return True

class End:
    def __init__(self): self.peer = None; self.cb = None; self.open = True; self.close_cb = None
    def send(self, data):
        if not self.open: return False
        if WIRE[0]:
            p = self.peer
            QUEUE.append(lambda: p.cb and p.cb(bytes(data)))
        return True
    def on_packet(self, fn): self.cb = fn
    def on_close(self, fn): self.close_cb = fn
    def is_open(self): return self.open
    ident = None
    def remote_hex(self): return self.ident
    def close(self):
        if self.open:
            self.open = self.peer.open = False
            if self.peer.close_cb: QUEUE.append(self.peer.close_cb)

LINKS = [0]
def fake_node(self, app, *aspects): return FakeDoor(self.name)
def fake_on_announce(self, app, aspects, fn): ANN.append((self.name, fn))
def fake_connect(self, dest_hex, app, aspects, identify=False):
    a, b = End(), End(); a.peer, b.peer = b, a
    if identify:
        b.ident = 'id-' + HEX.get(self.name, '??')     # what the called side sees
    door = NET[dest_hex]; LINKS[0] += 1
    QUEUE.append(lambda: door._on_link(b))
    return a
plugins.Api.node = fake_node
plugins.Api.on_announce = fake_on_announce
plugins.Api.connect = fake_connect

# Every post the budget sees, accepted or not.
POSTS, REFUSED = [], [0]          # what was posted; how many were refused (the heap)
_real_post = plugins._post
def spy(plugin, nick, room, text, wait=True):
    ok = _real_post(plugin, nick, room, text, wait)
    if ok:
        POSTS.append((CLOCK.t, plugin, text, ok))
    else:
        REFUSED[0] += 1
    return ok
plugins._post = spy

running = plugins.load_all()
check('both bots loaded', 'bavard' in running and 'bavardb' in running, (running, plugins.status()))
import bavard.install as A
import bavardb.install as B
for mod in (A, B):
    mod.time = CLOCK
    mod.asyncio = FakeAsync()
    mod._st['started'] = 0
    mod._st['next_ms'] = 0

# What each bot sees of the room: LOSE[bot] drops the lines it returns
# True for, as if they never arrived from the other Stump.
LOSE = {}
def view_of(mod):
    real = mod._room_lines
    def view():
        return [(n, t) for n, t in real() if not (LOSE.get(mod) and LOSE[mod](t))]
    return view
for mod in (A, B):
    mod._room_lines = view_of(mod)

class lose_once:
    """Drops the first line ending in "— words", once."""
    def __init__(self, words):
        self.words, self.hit = words, [0]
    def __call__(self, text):
        if not self.hit[0] and text.endswith('— ' + self.words):
            self.hit[0] = 1
            return True
        return False

def pump():
    while QUEUE:
        QUEUE.pop(0)()

DUE = {'ann': 0, 'flush': 0}
async def run(seconds, announce=True, bots=None):
    end = CLOCK.t + seconds * 1000
    while CLOCK.t < end:
        for mod in (bots or (A, B)):
            await mod._tick()
            pump()
        # The node's other timers, by time gone by (a bot's turn can jump
        # the clock by minutes).
        if announce and CLOCK.t - DUE['ann'] >= 60000:
            DUE['ann'] = CLOCK.t
            for mod in (A, B): mod._announce()
            pump()
        if CLOCK.t - DUE['flush'] >= 10000:
            DUE['flush'] = CLOCK.t
            for mod in (A, B): mod._flush(); mod._save_state()
        CLOCK.t += 1000

def window_max(plugin, span_ms=60000):
    """Most lines a bot got posted in any sliding window of span_ms."""
    ts = [t for t, pl, _, ok in POSTS if pl == plugin and ok]
    best, j = 0, 0
    for i in range(len(ts)):
        while ts[i] - ts[j] >= span_ms:
            j += 1
        best = max(best, i - j + 1)
    return best

def budget_held(since=0):
    """BarKeep's budget: 6 lines in ANY rolling minute (plugin API 4)."""
    return all(window_max(name) <= barkeep.PLUGIN_POSTS_PER_MIN for name in ('bavard', 'bavardb'))

def molière(since=0):
    """(bot, speaker, line) of the play lines posted since, in order."""
    out = []
    for t, pl, text, ok in POSTS:
        if ok and t >= since and ' · ' in text:
            rest = text.partition('] ')[2].partition(' · ')[2]
            who, _, line = rest.partition(' — ')
            out.append((pl, who, line))
    return out

want = [(w, l) for _, w, l in SCRIPT]
def in_order(said, start=None):
    """The play in order, nothing skipped: (ok, repeats). A line said again
    (a cue repeated, "...and then?": each bot's own last line, a few lines
    back when the other said several) is a repeat, not a fault."""
    if not said:
        return False, 0
    k = want.index(said[0]) if start is None else start
    reps, recent = 0, []
    for line in said:
        if line == want[k % len(want)]:
            recent = (recent + [line])[-8:]
            k += 1
        elif line in recent:
            reps += 1
        else:
            return False, (reps, line, want[k % len(want)])
    return True, reps

# ── 1. alone: numbers; and in a room that stays on this Stump, no duet ──
import rooms
rooms.reset(os.getcwd() + '/rooms.json')
asyncio.run(run(600))
D4 = r'\d\d\d\d'   # MicroPython's re has no {n}
pat = re.compile(r'^\[~?' + D4 + r'-\d\d-\d\d \d\d:\d\d:\d\d\.\d\d\dZ\] #(\d\d\d\d\d\d) ('
                 + '-'.join([D4] * 4) + ')$')
bad, seqs, seen = [], {}, {}
for t, pl, x, ok in POSTS:
    if not ok:
        continue
    m = pat.match(x)
    if m is None:
        bad.append(x)
        continue
    seqs.setdefault(pl, []).append(int(m.group(1)))
    seen.setdefault(pl, set()).add(m.group(2))
check('numbers: every line well formed', seqs and not bad, bad[:3])
for name in ('bavard', 'bavardb'):
    sq = seqs.get(name, [])
    check('numbers %s: seq 1..n, no gap' % name, sq and sq == list(range(1, len(sq) + 1)), sq[:10])
    check('numbers %s: all distinct' % name, len(seen.get(name, ())) == len(sq))
del bad, seqs, seen
check('the budget refused some (quick pace)', REFUSED[0] > 0 and A._st['dropped'] + B._st['dropped'] == REFUSED[0])
check('the budget held (alone)', budget_held(), (window_max('bavard'), window_max('bavardb')))
check('they heard each other, announced at once', A._heard.get(HEX['bavardb']) and B._heard.get(HEX['bavard']))
check('... but #bavard stays on this Stump: no duet, each says "x"', A._st['mode'] == 'solo' and B._st['mode'] == 'solo'
      and A._state() == 'x' and A._heard[HEX['bavardb']][2] == 'x', (A._st['mode'], A._state()))

# ── 2. the room reaches other Stumps: Molière, like two people ──
check('#bavard set to wifi', rooms.set_scope('bavard', 'wifi') and rooms.scope('bavard') == 'wifi')
t_duet = CLOCK.t
asyncio.run(run(1800))
check('duet', A._st['mode'] == 'duet' and B._st['mode'] == 'duet', (A._st['mode'], B._st['mode']))
check('no link, ever (1.4)', LINKS[0] == 0, LINKS)
said = [(w, l) for _, w, l in molière(t_duet)]
ok, reps = in_order(said, 0)
check('the plays in order from the start, nothing lost or repeated', ok and reps == 0 and len(said) > len(want), (reps, said[:12], len(said)))
sides = {}
for pl, w, _ in molière(t_duet):
    sides.setdefault(w, set()).add(pl)
check('each character always the same bot', all(len(v) == 1 for v in sides.values()), sides)
check('the two who answer each other most on different bots (1.5: ORONTE with PHILINTE, both answering ALCESTE)', sides.get('ALCESTE') == {'bavard'}
      and sides.get('PHILINTE') == {'bavardb'} and sides.get('ORONTE') == {'bavardb'}
      and sides.get('VALÈRE') == {'bavard'} and sides.get('ÉLISE') == {'bavardb'}, sides)
check('went on to the next play and round again', A._st['plays_done'] + B._st['plays_done'] >= 3,
      (A._st['plays_done'], B._st['plays_done']))
check('scene and play in the line', any('Pièce Une I, 2 · PHILINTE — p2' in p[2] for p in POSTS), '')
check('numbers stopped during the duet', not [p for p in POSTS if p[0] > t_duet + 120000 and '#' in p[2] and p[3]])
check('the budget held (duet)', budget_held(t_duet), (window_max('bavard'), window_max('bavardb')))
check('reply time measured (the partner\'s line arriving)', A._st['reply_ms'] is not None and B._st['reply_n'] > 0
      and A._st['reply_max_ms'] >= A._st['reply_ms'], (A._st['reply_ms'], B._st['reply_n']))
check('nothing repeated, missed or stalled', A._st['repeats'] + B._st['repeats'] + A._st['missed'] + B._st['missed']
      + A._st['stalls'] + B._st['stalls'] == 0)

# ── 3. a line that never arrives: its speaker says it again ("...and then?") ──
async def to_line(words, limit=900):
    end = CLOCK.t + limit * 1000
    while CLOCK.t < end and not (A._cur['i'] < A._count() and A._line(A._cur['i'])[1] == words):
        await run(1)
asyncio.run(to_line('p1'))
LOSE[A] = lose_once('p1')                  # B's PHILINTE line never reaches A
t3 = CLOCK.t
asyncio.run(run(240))
check('the line was lost on its way', LOSE[A].hit[0] == 1)
check('B said it again after the patience (90 s), and only once', B._st['repeats'] == 1 and A._st['missed'] == 0,
      (B._st['repeats'], A._st['missed']))
check('... A, waiting too, said its own last line again', A._st['repeats'] == 1, A._st['repeats'])
ok, reps = in_order([(w, l) for _, w, l in molière(t_duet)], 0)
check('... and the play went on from there: in order, only those repeats', ok and reps == 2, reps)
ts = [t for t, pl, x, o in POSTS if t >= t3 - 5000 and x.endswith('— p1')]
nx = [t for t, pl, x, o in POSTS if ts and t > ts[0] and x.endswith('— a2')]
check('... the play moved on about 90 s after the line was lost, not 5 minutes', ts and nx and 85000 <= nx[0] - ts[0] <= 100000,
      (ts[:2], nx[:1]))
check('still a duet, no stall', A._st['mode'] == 'duet' and B._st['stalls'] == 0)

# ── 3b. a line lost, but the next one arrives: the jump is counted, no wait ──
asyncio.run(to_line('a4'))
reps0 = A._st['repeats'] + B._st['repeats']
LOSE[B] = lose_once('a4')                  # A says a4, then v1 of the next play, in a row; B misses a4
asyncio.run(run(240))
check('B missed one line and carried on from the next, nobody waited', LOSE[B].hit[0] == 1 and B._st['missed'] == 1
      and A._st['repeats'] + B._st['repeats'] == reps0, (B._st['missed'], A._st['repeats'] + B._st['repeats'] - reps0))
ok, reps = in_order([(w, l) for _, w, l in molière(t_duet)], 0)
check('... still in order', ok, reps)

# ── 4. a long silence: they part (counted), then meet again where it was ──
LOSE[A] = LOSE[B] = lambda t: True          # nothing arrives, either way
stalls0, ends0, duets0 = A._st['stalls'] + B._st['stalls'], A._st['link_drops'], A._st['links']
asyncio.run(run(200, announce=False))
check('silence for 3 minutes: the one waiting gives up, a stall counted (1.3: 5 minutes)',
      A._st['stalls'] + B._st['stalls'] == stalls0 + 1 and A._st['link_drops'] == ends0 + 1, (A._st['stalls'], B._st['stalls']))
check('... and they start again from where they were (heard each other)', A._st['links'] == duets0 + 1, A._st['links'])
LOSE.clear()
t_back = CLOCK.t
asyncio.run(run(600))
check('together again', A._st['mode'] == 'duet' and B._st['mode'] == 'duet', (A._st['mode'], B._st['mode']))
ok, reps = in_order([(w, l) for _, w, l in molière(t_duet)], 0)
check('the play picks up where it was: in order, nothing skipped', ok and molière(t_back), reps)

# ── 5. B restarts: A sees it walk back in and starts over at once ──
drops = A._st['link_drops']
B._peer.clear(); B._heard.clear(); B._duets.clear(); B._play.clear()
B._st.update({'mode': 'solo', 'hello': False, 'hold_until': 0})
t5 = CLOCK.t
asyncio.run(run(1, announce=False))
check('B walked in free: A ended the duet at once', A._st['link_drops'] == drops + 1, (drops, A._st['link_drops']))
asyncio.run(run(30, announce=False))
check('... and they are a duet again within seconds (1.3: 5 minutes)', A._st['mode'] == 'duet' and B._st['mode'] == 'duet',
      (A._st['mode'], B._st['mode']))
asyncio.run(run(300))
ok, reps = in_order([(w, l) for _, w, l in molière(t_duet)], 0)
check('... from where the play was: in order', ok and molière(t5), reps)

# ── 6. Pause and Resume: the partner sees it leave; kept across a restart ──
B._panel_post({'do': 'pause'}, 'en')
pump()
check('B paused: says "x", A back to numbers', B._state() == 'x' and A._st['mode'] == 'solo', (B._state(), A._st['mode']))
t6 = CLOCK.t
asyncio.run(run(120))
check('... A alone says its numbers', [p for p in POSTS if p[0] > t6 and p[1] == 'bavard' and '#' in p[2] and p[3]])
check('... pause saved', '"paused": true' in open(SD + '/plugins/bavardb/state.json').read())
B._st['paused'] = False; B._st['paused_set'] = False
B._load_state()
check('... and back after a restart, even with BAVARD_ON = "on"', B._st['paused'] is True)
B._panel_post({'do': 'resume'}, 'en')
check('resume saved', '"paused": false' in open(SD + '/plugins/bavardb/state.json').read())
asyncio.run(run(120))
check('resumed: a duet again', A._st['mode'] == 'duet' and B._st['mode'] == 'duet')

# ── 7. no link and no older protocol ──
a, b = End(), End(); a.peer, b.peer = b, a
NET[HEX['bavardb']]._on_link(b)
check('a call to a Bavard\'s door is closed', not b.open)
B._announce_heard('ee' * 16, b'bavard/1|Old|f')
check('a 1.3 announce is not a partner', 'ee' * 16 not in B._heard)
check('still no link made by anyone', LINKS[0] == 0, LINKS)

# ── 8. what's left on the card and on the page ──
A._flush(); B._flush(); A._dirty[0] = True; A._save_state()
logs = [n for n in os.listdir(SD + '/plugins/bavard') if n.startswith('log-')]
kinds = set()
if logs:
    with open(SD + '/plugins/bavard/' + logs[0]) as f:
        for line in f:
            kinds.add(line[:6])
check('transcript on the card, OK and DROP lines', {'OK   [', 'DROP [', '--   ['} <= kinds, (logs, kinds))
check('state saved', '"cur"' in open(SD + '/plugins/bavard/state.json').read())
st = A._stats()
check('stats', st['log_lines_lost'] == 0 and st['mode'] == 'duet' and st['partner']['nick'] == B._room_nick()
      and st['posted'] > 0 and st['errors'] == 0 and st['reply_avg_ms'] is not None and 'lines_missed' in st, st)
check('no tick errors on B', B._st['errors'] == 0, B._st['errors'])
class Req: lang = 'en'
html = A._page(Req())
check('page', 'Bavard' in html and 'Pièce' in html and 'ms' in html, html[:200])
code, js, ct = A._stats_json(Req())
check('stats.json', code == 200 and '"lines_played"' in js and '"repeats"' in js and ct == 'application/json')
print('most lines in a sliding minute: %d (budget %d in any minute)' % (
    max(window_max('bavard'), window_max('bavardb')), barkeep.PLUGIN_POSTS_PER_MIN))
print('lines played: %d, reply avg %s ms, repeats %d, missed %d, stalls %d' % (
    st['lines_played'] + B._st['lines_played'], st['reply_avg_ms'], A._st['repeats'] + B._st['repeats'],
    A._st['missed'] + B._st['missed'], A._st['stalls'] + B._st['stalls']))
print('FAILURES:', FAIL)
