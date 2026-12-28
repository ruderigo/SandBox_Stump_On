# /admin's Stamps and announcing card (1.0.0-beta.93): out of Stump
# settings and into On the air, with a tile; hybrid or closed saved from
# it on its own; what the stamps did, in words (no raw try counts). And
# the radio's ages in /hw.json, worked out on the Stump's own clock (the
# page took the browser's clock minus a board's 2000-based one: a
# billion seconds), shifted when the board learns the time.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


import time
import config
config.AUTH_ADMIN_PASSWORD = 'pw'
import i18n, settings, radio
from urns import stamps, dstamp
settings.CONFIG_FILE = "config.py"
i18n.set_lang('192.168.4.50', 'en')

s, ct, b = admin_page()
air = b.split("Stump settings")[0] if "Stump settings" in b else b
check("the card is under On the air, before Stump settings", "id='c-stamps'" in b and "id='c-stamps'" in air, b[:200])
setup = b[b.find("id='c-setup'"):]
setup = setup[:setup.find("</details></details>") if "</details></details>" in setup else 4000]
check("... and no longer inside Stump settings", "name='announce_min'" not in b[b.find("id='c-setup'"):b.find("id='c-people'")])
check("hybrid and closed shown as a choice, hybrid ticked", "name='stamps' value='hybrid' checked" in b
      and "name='stamps' value='closed'>" in b and "Hybrid" in b and "Closed" in b)
check("a tile for it, linking to the card", "href='#c-stamps'" in b and "stamps · " in b, b[:1500])

ch, bad = settings.parse_air_form({"announce_min": "7", "stamps": "closed"})
check("the card's form alone: timer, LXMF stamps, closed", bad is None and ch == {"REANNOUNCE_INTERVAL": 420,
      "LXMF_STAMPS": False, "STAMPS": "closed"}, (ch, bad))
check("... a bad timer refused", settings.parse_air_form({"announce_min": "0"})[1] == "announce_min")
cfg = open("config.py").read()
tok = login()
s, ct, b = req('/admin/air', body=b"admin_pass=pw&announce_min=2&stamps=closed")
check("saved from the card: closed at once, kept in config.py", s.startswith("200") and stamps.mode() == "closed"
      and "STAMPS = 'closed'" in open("config.py").read(), (s, stamps.mode(), b[:300]))
check("... Stump settings untouched (name still there)", "NODE_NAME" in open("config.py").read())
s, ct, b = req('/admin/air', body=b"admin_pass=wrong&announce_min=2&stamps=hybrid")
check("without the password: refused", s.startswith("403") and stamps.mode() == "closed")
s, ct, b = admin_page()
check("closed: what it refused is listed", "Refused (closed)" in b and "Refused without a stamp" in b)
req('/admin/air', body=b"admin_pass=pw&announce_min=2&stamps=hybrid")
# Voice notes to LoRa, in the same card (1.0.0-beta.158); a config.py from
# before it has no such line.
import rrc
open("config.py", "w").write("\n".join(l for l in cfg.split("\n") if not l.startswith("VOICE_LORA")))
s, ct, b = admin_page()
check("voice notes to LoRa: none ticked, Codec 2 and Opus offered", "name='voice_lora' value='off' checked" in b
      and "name='voice_lora' value='opus'>" in b and "name='voice_lora' value='codec2'>" in b)
req('/admin/air', body=b"admin_pass=pw&announce_min=2&stamps=hybrid&voice_lora=codec2")
check("... Codec 2: at once, and kept in config.py", rrc.VOICE_LORA[0] == "codec2" and "VOICE_LORA = 'codec2'" in open("config.py").read(), rrc.VOICE_LORA)
check("... shown ticked", "name='voice_lora' value='codec2' checked" in admin_page()[2])
rrc.set_voice_lora("off")
open("config.py", "w").write(cfg)

# What the stamps did, in words.
stamps.stats.update({"pr_made": 4, "pr_ms": 10000, "pr_dropped": 0, "lr_made": 2, "lr_missed": 1})
dstamp._wanted.clear(); dstamp._stamps.clear()
dstamp._wanted["aa" * 16] = b"m1"; dstamp._wanted["bb" * 16] = b"m2"; dstamp._stamps["aa" * 16] = b"s"
dstamp._job.update({"dest": "bb" * 16, "tries": (1 << dstamp.COST) // 4, "ms": 60000})
s, ct, b = admin_page()
check("announces: 1 of 2, a share of the usual work and the time left, no raw count",
      "1 of 2 stamped; the next: 25% of the usual work" in b and "more at this pace" in b
      and str((1 << dstamp.COST) // 4) not in b, [l for l in b.split("<tr>") if "stamped" in l][:2])
check("path requests: how many, and how long each", "4 stamped, 2.5 s each on average" in b)
check("link requests: stamped, and sent without", "2 stamped" in b and "1 sent without (took too long)" in b)
dstamp._stamps["bb" * 16] = b"s"
s, ct, b = admin_page()
check("all stamped: said so", "all 2 destinations stamped, kept" in b)

# The radio's ages.
class FakeRadio:
    name = "Heltec"
    def __init__(self):
        self.hw = {"since": time.time() - 125, "last_rx": time.time() - 4}
    def status(self):
        return {"state": "online", "name": self.name, "since": self.hw["since"], "last_rx": self.hw["last_rx"]}
fr = FakeRadio()
real = radio.bridges
radio.bridges = lambda: [fr]
h = radio.hw()["radios"][0]
check("/hw.json: the ages, on the Stump's clock", 124 <= h["since_s"] <= 127 and 3 <= h["last_rx_s"] <= 6, h)
from urns.transport import Transport
Transport.interfaces.append(fr)
before = time.time()
Transport._shift_clocks(946684800, before + 3600)
Transport.interfaces.remove(fr)
class Jumped:                      # the clock as it reads after the jump
    @staticmethod
    def time():
        return time.time() + 946684800
radio.time = Jumped
h = radio.hw()["radios"][0]
radio.time = time
check("... the board learns the time (its clock jumps 30 years): the ages stay right", 124 <= h["since_s"] <= 127, h)
radio.bridges = real
s, ct, b = admin_page()
check("the page reads the ages, not its own clock", "ago(r.last_rx_s)" in b or "hwlive" not in b)
print('FAILURES:', FAIL)
