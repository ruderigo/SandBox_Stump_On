# The Canopy pack (packs/canopy-pack, 1.0.0-beta.164): a look studio in /admin.
# A check per ticket it was accepted on (claude/canopy-tickets.md): it changes
# nothing before Apply, never takes a home page's place by itself, Reset gives
# everything back and lasts, nothing is written for nothing, in three languages.
import sys, os
exec(open(sys.argv[1] + '/harness.py').read())
import plugins, theme, store, fserv, barkeep, i18n
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:700]))
    if not c:
        FAIL.append(n)


wrote = []
_save, _open = store.save_json, open


def save_json(p, d, *a):
    wrote.append(p)
    return _save(p, d, *a)


store.save_json = save_json


def read(p):
    try:
        with _open(p, 'rb') as f:
            return f.read()
    except OSError:
        return None


HOME, HCFG = fserv.HOME_DIR + '/home.html', fserv.HOME_DIR + '/home.json'
MINE, MCFG = '<h1>Chez nous</h1><p>L\u2019\u00e9t\u00e9</p>'.encode(), b'{"place": "right", "height": 200, "hidden": false}'
try:
    os.mkdir(fserv.HOME_DIR)
except OSError:
    pass
with _open(HOME, 'wb') as f:
    f.write(MINE)
with _open(HCFG, 'wb') as f:
    f.write(MCFG)
look0 = (theme.CSS, barkeep.STYLE, theme.site_theme(), theme.admin_choice())
page0 = req('/')[2]


def look():
    return (theme.CSS.rstrip(), barkeep.STYLE.rstrip(), theme.site_theme(), theme.admin_choice()) == (look0[0].rstrip(), look0[1].rstrip()) + look0[2:]


# The board's own memory ("/canopy_look.json") is this computer's disk here:
# those two files go in the test's folder.
import canopy.install as c
c.FF, c.MF = 'flash_look.json', 'flash_meta.json'
plugins.load_all()
check("(the pack that runs is the one whose files were moved)", sys.modules['canopy.install'].FF == 'flash_look.json')
from canopy.strings import STRINGS


def start_again():
    """A restart, for the pack: what's in memory is gone, the files stay."""
    theme.CSS, barkeep.STYLE = look0[:2]
    c._state, c._applied = None, False
    del wrote[:]
    c.setup(c._stump)


check("the pack starts", plugins._plugins.get('canopy', {}).get('state') == 'on', plugins._plugins.get('canopy'))
check("installed: the home page is untouched", read(HOME) == MINE and read(HCFG) == MCFG)
check("installed: no page looks different, nothing written", look() and req('/')[2] == page0 and not [p for p in wrote if 'canopy' in p or 'theme' in p], wrote)

FORM = {"canopy_action": "apply_all", "homeMode": "venue-kiosk", "font": "field-mono", "texture": "dot-matrix", "homeShow": "1", "place": "left",
        "height": "300", "c_bg": "#123456", "c_text": "#ffffff", "nodeTitle": "<b>Nous</b>", "kioskShowSchedule": "1", "kioskRows": "09:00 | Caf\u00e9 | <script>"}
said = c._handle_panel(dict(FORM), "fr")
new = read(HOME)
check("Apply: the look and the home page", "canopy:start" in theme.CSS and theme.site_theme() == "forest-canopy" and "Caf\u00e9".encode() in new and new != MINE, (said, "canopy:start" in theme.CSS, theme.site_theme(), new[:900]))
check("... what's typed is text, not HTML", b"<b>Nous" not in new and b"<script>" not in new, new[:400])
start_again()
check("a restart: still applied, and nothing written", "canopy:start" in theme.CSS and read(HOME) == new and not wrote, wrote)
c._handle_panel(dict(FORM, kioskHeading="Encore"), "fr")
check("applied again: the page kept is still the owner's own", b"Encore" in read(HOME))
c._handle_panel({"canopy_action": "reset"}, "fr")
check("Reset: the owner's page and its place are back, to the byte", read(HOME) == MINE and read(HCFG) == MCFG, (read(HOME), read(HCFG)))
check("... and the look", look(), (theme.site_theme(), theme.admin_choice()))
start_again()
check("... and it lasts after a restart", look() and "canopy:start" not in theme.CSS and read(HOME) == MINE and not wrote, wrote)

os.remove(HOME), os.remove(HCFG)
c._handle_panel(dict(FORM), "en")
c._handle_panel({"canopy_action": "reset"}, "en")
check("no home page before: none after Reset", read(HOME) is None, read(HOME))
c._handle_panel({"canopy_action": "reset"}, "en")
check("Reset twice: no harm", read(HOME) is None and look())
with _open(HOME, 'wb') as f:
    f.write(MINE)
c._handle_panel({"canopy_action": "reset"}, "en")
check("a page made since, then Reset: not touched", read(HOME) == MINE, read(HOME))

check("every string in the three languages", all(sorted(v) == ["en", "es", "fr"] and all(v.values()) for v in STRINGS.values()),
      [k for k, v in STRINGS.items() if len(v) != 3])
fr, en = c._render_panel("fr", ""), c._render_panel("en", "")
left = [v["en"] for v in STRINGS.values() if v["en"] != v["fr"] and len(v["en"]) > 9 and v["en"] in fr and v["en"] in en]
check("the studio in French: none of its English left", not left, left)
print('FAILURES:', FAIL)
