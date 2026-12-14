# A pack's settings in its own section of /admin (1.0.0-beta.117): the
# questions its plugin.json asks, kept in its install record (.from_pack),
# shown as a form, and written to config.py by the firmware's own writer.
# Only the pack's own settings (its name's prefix), never the Stump's.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import json
import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import plugins, settings, i18n, billboard
settings.CONFIG_FILE = "config.py"        # the test's own folder, never the machine's root
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:600]))
    if not c:
        FAIL.append(n)


def cfg():
    with open(settings.CONFIG_FILE) as f:
        return f.read()


def post(fields):
    body = '&'.join(k + '=' + v for k, v in fields)
    return req('/admin/panel', body.encode(), ('Content-Type: application/x-www-form-urlencoded',))


# The record an install writes (Provisioner or Arborist), with a few
# settings that must never reach the form: the Stump's own, another
# pack's, a choice with no options, a key that isn't a key.
rec = {"pack": "marcopolo", "version": "1.2", "plugins": ["marcopolo"], "settings": [
    {"key": "MARCOPOLO_NICK", "prompt": "Its nick", "type": "string", "default": "Marco"},
    {"key": "MARCOPOLO_EVERY", "prompt": "Seconds between calls", "type": "int", "default": 60},
    {"key": "MARCOPOLO_LOUD", "prompt": "Loud?", "type": "choice", "options": ["on", "off"], "default": "off"},
    {"key": "CHAIN_SECRET", "prompt": "steal it", "type": "string", "default": ""},
    {"key": "TAVERN_NICK", "prompt": "another pack's", "type": "string", "default": ""},
    {"key": "MARCOPOLO_EMPTY", "prompt": "no options", "type": "choice", "options": [], "default": ""},
    {"key": "MARCOPOLO_bad key", "prompt": "not a key", "type": "string", "default": ""},
]}
with open('marcopolo/' + plugins.PACK_MARK, 'w') as f:
    f.write(json.dumps(rec))

plugins.load_all()
check("the pack starts", plugins._plugins.get('marcopolo', {}).get('state') == 'on', plugins._plugins.get('marcopolo'))
qs = plugins.pack_settings('marcopolo')
check("only its own settings, checked: the Stump's, another pack's and broken ones left out",
      [q['key'] for q in qs] == ['MARCOPOLO_NICK', 'MARCOPOLO_EVERY', 'MARCOPOLO_LOUD'], qs)
check("a plugin with no record (installed before beta.117): no settings", plugins.pack_settings('ghost') == [])

s, ct, b = admin_page()
sec = b[b.find("name='plugin' value='marcopolo'") - 400:][:3000] if "name='plugin' value='marcopolo'" in b else ''
check("/admin: its section, with its settings form and today's values",
      "name='_settings' value='1'" in sec and "name='MARCOPOLO_NICK' value='Marco'" in sec
      and "name='MARCOPOLO_EVERY' value='60' type='number'" in sec and "<option value='off' selected>off</option>" in sec, sec[:1500])
check("... never a field for the Stump's own settings or another pack's",
      "CHAIN_SECRET" not in b and "TAVERN_NICK" not in b and "MARCOPOLO_EMPTY" not in b, b[b.find('CHAIN_SECRET') - 200:][:400])

before = cfg()
s, ct, b = post([('admin_pass', 'nope'), ('plugin', 'marcopolo'), ('_settings', '1'), ('MARCOPOLO_NICK', 'Polo')])
check("a wrong password: refused, nothing written", s.startswith('403') and cfg() == before, s)

s, ct, b = post([('admin_pass', 'pw'), ('plugin', 'marcopolo'), ('_settings', '1'), ('MARCOPOLO_NICK', 'Polo'),
                 ('MARCOPOLO_EVERY', '90'), ('MARCOPOLO_LOUD', 'on'), ('CHAIN_SECRET', 'mine'), ('WIFI_PASS', 'x')])
c = cfg()
check("saved: its settings in config.py, typed, and the restart asked for",
      "MARCOPOLO_NICK = 'Polo'" in c and "MARCOPOLO_EVERY = 90" in c and "MARCOPOLO_LOUD = 'on'" in c
      and any(billboard._esc(i18n.t('admin_pack_settings_saved', l)) in b for l in ('fr', 'en', 'es')), c[-400:])
check("... never the Stump's own, even when posted", "CHAIN_SECRET = 'mine'" not in c and "WIFI_PASS = 'x'" not in c, c[-400:])
check("... and the form shows the new values", "name='MARCOPOLO_NICK' value='Polo'" in admin_page()[2])

before = cfg()
s, ct, b = post([('admin_pass', 'pw'), ('plugin', 'marcopolo'), ('_settings', '1'), ('MARCOPOLO_EVERY', 'soon')])
check("a number that isn't one: refused, nothing written", cfg() == before and 'Seconds between calls' in b, b[:300])
s, ct, b = post([('admin_pass', 'pw'), ('plugin', 'marcopolo'), ('_settings', '1'), ('MARCOPOLO_LOUD', 'maybe')])
check("a choice that isn't one of its options: refused, nothing written", cfg() == before and 'Loud?' in b, b[:300])
s, ct, b = post([('admin_pass', 'pw'), ('plugin', 'marcopolo'), ('_settings', '1'), ('CHAIN_SECRET', 'mine')])
check("only foreign keys posted: nothing to save, nothing written", cfg() == before and "CHAIN_SECRET = 'mine'" not in cfg()
      and any(billboard._esc(i18n.t('admin_pack_settings_none', l)) in b for l in ('fr', 'en', 'es')))

plugins._plugins['marcopolo']['state'] = 'off'
s, ct, b = post([('admin_pass', 'pw'), ('plugin', 'marcopolo'), ('_settings', '1'), ('MARCOPOLO_NICK', 'Off')])
check("a plugin switched off: no section, and its form isn't taken",
      "name='plugin' value='marcopolo'" not in admin_page()[2] and "MARCOPOLO_NICK = 'Off'" not in cfg())
print('FAILURES:', FAIL)
