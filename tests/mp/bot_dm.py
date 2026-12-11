# A DM to a plugin bot (1.0.0-beta.111; FireFly team's memo, 11 Dec).
#
# A phone in a pocket got "⊖ Bavard-jg5d" from qwerty every 10 minutes: it
# had sent Bavard-jg5d@qwerty one DM. LaBuche made the bot a DM contact from
# its room lines, dropped it at each of qwerty's names lists (bots aren't on
# them) and made it again at its next line -- starting its DM box from 0, so
# the one DM went to qwerty again, and qwerty bounced it again.
#  1. A contact made again keeps its place in its DM box: nothing twice.
#  2. On the bot's own Stump, a DM to the bot gets one answer, as the bot:
#     what it is (its pack's ABOUT), or that it's a bot, not a person, and
#     doesn't read DMs. Once per sender every 10 minutes.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import rrc, rrc_mesh, plugins, i18n
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


rrc.reset()
QWERTY = 'f5c62e14' * 4

# ── 1. On LaBuche: the one DM goes once ──
rrc.NODE = {"name": "LaBuche", "lxmf": "2f67b30c" * 4}
cid = rrc_mesh._remote_seen(QWERTY, "Bavard-jg5d", "qwerty")     # its line in #bavard
ok, _ = rrc.send_dm("rodphone", "Bavard-jg5d@qwerty", "salut")
check("a DM to Bavard-jg5d@qwerty is taken on LaBuche", ok)
first = rrc_mesh._remote_dm_lines(QWERTY)
check("... and goes to qwerty", first == ["[DM>Bavard-jg5d] <rodphone> salut"], first)
again = []
for _ in range(3):
    rrc_mesh._from_stump(QWERTY, {"nick": "qwerty", "stump": True, "room": rrc.CHAIN_ROOM},
                         "[NAMES] alice -", title="#wifi-mesh")               # no bots on it
    check("qwerty's names list drops the bot as a contact", "Bavard-jg5d@qwerty" not in rrc.reachable_nicks(),
          rrc.reachable_nicks())
    rrc_mesh._remote_seen(QWERTY, "Bavard-jg5d", "qwerty")                    # its next line
    again += rrc_mesh._remote_dm_lines(QWERTY)
check("dropped and made again three times: the DM doesn't go again (it went every time)", again == [], again)
ok, _ = rrc.send_dm("rodphone", "Bavard-jg5d@qwerty", "encore")
check("a new DM after that still goes, once",
      rrc_mesh._remote_dm_lines(QWERTY) == ["[DM>Bavard-jg5d] <rodphone> encore"])


# ── 2. On qwerty: the bot answers, once ──
class FakeInstall:
    VERSION = "1.6"
    ABOUT = {"fr": "un outil de test.", "en": "a test tool.", "es": "una herramienta de prueba."}


class FakeQuiet:
    VERSION = "1.0"


rrc.reset()
rrc.NODE = {"name": "qwerty", "lxmf": QWERTY}
i18n.DEFAULT_LANG = "en"         # answered in the Stump's language (fr by default)
for name, mod, nick in (("bavard", FakeInstall, "Bavard"), ("quiet", FakeQuiet, "Quiet")):
    rec = plugins._record(name, "setup")
    rec["state"] = "on"
    rec["module"] = mod
    rec["api"] = plugins.Api(name)
    rec["api"].nick = nick
    plugins._plugins[name] = rec
bot = rrc.bot_nick("Bavard")
LABUCHE = '2f67b30c' * 4
peer = {"nick": "LaBuche", "stump": True, "room": rrc.CHAIN_ROOM}


class Router:
    pass


R = Router()
del rrc_mesh._send_queue[:]
rrc_mesh._from_stump(LABUCHE, peer, "[DM>%s] <rodphone> salut" % bot, router=R, title="#wifi-mesh")
out = [x[2] for x in rrc_mesh._send_queue]
want = "[DM>rodphone] <%s> " % bot
check("a DM from another Stump to this Stump's bot: the bot answers, as itself (it was '⊖ %s' from the Stump)" % bot,
      len(out) == 1 and out[0].startswith(want) and "⊖" not in out[0], out)
check("... with what it is: a bot on this Stump, not a person, and its ABOUT",
      out and "qwerty" in out[0] and "a test tool." in out[0], out)
del rrc_mesh._send_queue[:]
for _ in range(3):
    rrc_mesh._from_stump(LABUCHE, peer, "[DM>%s] <rodphone> encore" % bot, router=R, title="#wifi-mesh")
check("the same sender again within 10 minutes: no more answers (no loop can flood a phone)",
      rrc_mesh._send_queue == [], [x[2] for x in rrc_mesh._send_queue])
rrc_mesh._from_stump(LABUCHE, peer, "[DM>%s] <carol> hello" % bot, router=R, title="#wifi-mesh")
check("someone else: answered too", len(rrc_mesh._send_queue) == 1)
del rrc_mesh._send_queue[:]
rrc_mesh._from_stump(LABUCHE, peer, "[DM>%s] <rodphone> hi" % rrc.bot_nick("Quiet"), router=R, title="#wifi-mesh")
out = [x[2] for x in rrc_mesh._send_queue]
check("a bot without ABOUT: it says it's a bot, not a person, and doesn't read private messages",
      len(out) == 1 and "not a person" in out[0] and "private messages" in out[0], out)
del rrc_mesh._send_queue[:]
rrc_mesh._from_stump(LABUCHE, peer, "[DM>ghost] <rodphone> hi", router=R, title="#wifi-mesh")
out = [x[2] for x in rrc_mesh._send_queue]
check("no one by that name, no bot either: still '⊖ ghost', from the Stump",
      out == ["[DM>rodphone] <qwerty> ⊖ ghost"], out)

# Someone on this Stump, /msg to its bot
A = '192.168.4.21'
rrc.touch_user(A, nick='alice', room='main')
i18n.set_lang(A, 'en')
r, _ = rrc.handle_input(A, 'main', '/msg %s hello' % bot)
check("/msg to a bot here: shown as sent (not '⊖')", r and r[0].startswith("[DM] <alice>"), r)
box = rrc.dms_since(A, 0)
check("... and the bot's answer is in alice's DMs, from the bot",
      len(box) == 1 and box[0]["nick"] == bot and "a test tool." in box[0]["body"], box)
plugins._plugins["bavard"]["state"] = "off"
r, _ = rrc.handle_input(A, 'main', '/msg %s hello' % bot)
check("a bot switched off: '⊖' as before", r and r[0].startswith("⊖"), r)
for name in ("bavard", "quiet"):
    plugins._plugins.pop(name, None)

print('FAILURES:', FAIL)
