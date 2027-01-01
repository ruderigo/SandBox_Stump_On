"""A tribe's gate in real browsers (TribeNet step 1, 1.0.0-beta.172).

A computer Stump on HTTPS with the TribeNet pack. Rod, its admin, makes the
tribe in /admin; Ana, named gatekeeper, lets people in from her page; a guest
in the lobby talks with her, taps the code she sends, makes a profile and is
in, without typing anything twice. What the lobby sees is read on the page
itself. Needs what pc_portal needs."""
import builtins, contextlib, io, json, os, shutil, socket, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
builtins.input = lambda *a: ""
import provisioner as P
sys.path.insert(0, HERE)
from own_network import own_network
own_network()          # port 443, with nobody else on it

FAIL = []
IN_CI = bool(os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"))
HTTP_PORT = 8147


def cannot_run(why):
    if IN_CI:
        print("FAIL can't run on the CI: %s" % why)
        print("FAILURES ['%s']" % why.splitlines()[0].replace("'", ""))
        sys.exit(1)
    print("SKIP (%s)" % why)
    print("FAILURES []")
    sys.exit(0)


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:2600]))
    if not cond:
        FAIL.append(name)


try:
    t = socket.socket()
    t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    t.bind(("0.0.0.0", 443))
    t.listen(1)
    t.close()
except OSError as e:
    cannot_run("port 443 can't be opened here: %s" % e)
try:
    import cryptography  # noqa: F401
except ImportError:
    cannot_run("no cryptography for the CA")
try:
    subprocess.run(["node", "-e", "require('playwright').chromium"], check=True, capture_output=True, timeout=60,
                   cwd=os.path.join(ROOT, "tests", "arborist"))
except Exception:
    cannot_run("no node or Playwright")

work = tempfile.mkdtemp(prefix="stump-tribe-")
folder = os.path.join(work, "Stump")
os.makedirs(folder)
P._pc_copy_firmware(P.STUMP_APP_DIR, folder)
shutil.copytree(os.path.join(ROOT, "packs", "tribenet-pack", "tribenet"), os.path.join(folder, "tribenet"))
cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
cfg += P._pc_config_block({"pc_hotspot_name": "LaBuche", "pc_heltec": "none"})
cfg += "\nNODE_NAME = 'LaBuche'\nDOOR_KNOCK = False\nAUTH_ADMIN_PASSWORD = 'admin-pw'\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = '127.0.0.1'\n" % HTTP_PORT
open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)
ca = os.path.join(work, "ca")
with contextlib.redirect_stdout(io.StringIO()):
    P.make_ca(ca)
    P.pc_addresses = lambda: ["127.0.0.1"]
    P.issue_cert_pc(folder, ca)

logp = os.path.join(work, "log.txt")
log = open(logp, "w")
node = subprocess.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stdout=log, stderr=subprocess.STDOUT)
PW = "forest-moon-41"
SHOTS = os.environ.get("TRIBE_SHOTS", "")
try:
    t0, text = time.time(), ""
    while time.time() - t0 < 60 and "HTTPS on 443" not in text:
        time.sleep(1)
        text = open(logp, encoding="utf-8", errors="replace").read()
    check("the Stump serves HTTPS", "HTTPS on 443" in text, text[-800:])
    script = os.path.join(work, "browsers.js")
    open(script, "w").write(r"""
const { chromium } = require("playwright");
const [S, H, PW, SHOTS] = process.argv.slice(2);
const pages = {};
(async () => {
  const out = { errors: [] };
  const browser = await chromium.launch();
  const shot = async (p, n) => { if (SHOTS) await p.screenshot({ path: SHOTS + "/" + n + ".png", fullPage: true }); };
  async function open(name, path, size) {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: size || { width: 420, height: 860 }, locale: "en-US" });
    const page = pages[name] = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push(name + ": " + e.message));
    await page.goto(S + "/lang?set=en&next=/rrc");
    await page.goto(S + (path || "/rrc"));
    return page;
  }
  async function register(p, nick) {
    await p.waitForSelector("#register button");
    await p.fill("#register input[name=nick]", nick);
    await p.fill("#register input[name=pw]", PW);
    await p.fill("#register input[name=pw2]", PW);
    await p.click("#register button");
    await p.waitForSelector("#log", { timeout: 30000 });
    await p.waitForFunction(() => window.ME, null, { timeout: 30000 });
  }
  const room = (p, r) => p.waitForFunction((r) => window.room === r, r, { timeout: 20000 }).then(() => true, () => false);
  const type = async (p, t) => { await p.waitForFunction(() => !document.getElementById("in").disabled); await p.fill("#in", t); await p.press("#in", "Enter"); };
  const panel = (p, f) => p.evaluate(async (f) => {
    const b = new URLSearchParams(Object.assign({ admin_pass: "admin-pw", plugin: "tribenet" }, f));
    const r = await fetch("/admin/panel", { method: "POST", body: b });
    return new DOMParser().parseFromString(await r.text(), "text/html").body.innerText.slice(0, 400);
  }, f);
  const rod = await open("rod"); await register(rod, "Rod");
  const ana = await open("ana"); await register(ana, "Ana");
  const guest = await open("guest");
  await guest.click("form[action='/portal/guest'] button");
  await guest.waitForSelector("#log", { timeout: 30000 });
  await guest.waitForFunction(() => window.ME, null, { timeout: 30000 });
  await type(rod, "said before the tribe");
  // The admin makes it, in /admin itself, by hand.
  const adm = pages.adm = await rod.context().newPage();
  await adm.goto(S + "/admin");
  await adm.fill("input[type=password]", "admin-pw");
  await adm.press("input[type=password]", "Enter");
  await adm.waitForSelector("#c-pp-tribenet");
  await adm.click("#c-pp-tribenet > summary");
  await shot(adm, "1-admin-before");
  await adm.fill("#c-pp-tribenet input[name=name]", "Les Bois");
  await adm.click("#c-pp-tribenet form button");
  await adm.waitForSelector("text=Les Bois is made", { timeout: 20000 }).catch(() => {});
  await adm.waitForLoadState("load");
  out.made = await adm.evaluate(() => document.body.innerText.slice(0, 300));
  await adm.click("#c-pp-tribenet > summary").catch(() => {});
  await adm.waitForTimeout(300);
  out.open = await adm.evaluate(() => document.getElementById("c-pp-tribenet").open);
  if (!out.open) await adm.click("#c-pp-tribenet > summary");
  await adm.fill("#c-pp-tribenet input[name=who]:not([type=hidden])", "Ana");
  await adm.click("#c-pp-tribenet form:has(input[value=keeper]) button");
  await adm.waitForSelector("text=Ana is a gatekeeper", { timeout: 20000 }).catch(() => {});
  out.keeper = await adm.evaluate(() => document.body.innerText.slice(0, 200));
  await adm.waitForLoadState("load");
  await adm.evaluate(() => { document.getElementById("c-pp-tribenet").open = true; });
  if (SHOTS) await (await adm.$("#c-pp-tribenet")).screenshot({ path: SHOTS + "/2-admin-after.png" });
  out.rooms = [await room(rod, "main"), await room(ana, "main"), await room(guest, "lobby")];
  await type(rod, "only for members");
  await guest.waitForTimeout(6000);
  out.lobby = await guest.evaluate(() => ({ text: document.body.innerText, topic: document.getElementById("topic").textContent,
    links: [...document.querySelectorAll("header a")].map((a) => a.getAttribute("href")) }));
  await shot(guest, "3-lobby");
  await guest.evaluate(() => openDM("Ana"));
  await guest.waitForTimeout(1500);
  await type(guest, "may I come in?");
  await ana.waitForFunction(() => Object.values(window.dmThreads).flat().some((m) => m.body === "may I come in?"), null, { timeout: 20000 }).catch(() => {});
  out.asked = await ana.evaluate(() => Object.values(window.dmThreads).flat().map((m) => [m.body, !!m.secure]));
  // Ana's page, from her profile's menu.
  await ana.click("#me-btn");
  await shot(ana, "4-ana-menu");
  out.menu = await ana.evaluate(() => [...document.querySelectorAll("#pop a")].map((a) => [a.getAttribute("href"), a.textContent]));
  const gate = await ana.context().newPage();
  await gate.goto(S + "/p/tribenet/");
  await gate.selectOption("select[name=time]", "6h");
  await shot(gate, "5-gate");
  await gate.click("form:has(input[value=let]) button");
  await gate.waitForSelector("[role=status]");
  out.sent = await gate.evaluate(() => document.querySelector("[role=status]").textContent);
  await shot(gate, "6-gate-sent");
  // The guest taps the code.
  await guest.waitForSelector("button.act", { timeout: 20000 }).catch(() => {});
  await shot(guest, "7-code");
  await guest.click("button.act").catch((e) => out.errors.push("tap: " + e.message));
  await guest.waitForTimeout(1500);
  out.tapped = await guest.evaluate(() => document.getElementById("log").innerText);
  await shot(guest, "8-tapped");
  await guest.click("#me-btn");
  await guest.click("#pop a.pv");
  await register(guest, "Gus");
  out.in = await room(guest, "main");
  await guest.waitForTimeout(2500);
  out.inside = await guest.evaluate(() => document.body.innerText);
  await shot(guest, "9-in");
  // A member's home page, opened on plain HTTP as people type it, moves to
  // HTTPS, where the Stump knows them.
  const home = await ana.context().newPage();
  await home.goto(H + "/").catch(() => {});
  await home.waitForURL("https://**", { timeout: 10000 }).catch(() => {});
  await home.waitForSelector("a.tile", { timeout: 10000 }).catch(() => {});
  out.home = { url: home.url(), tiles: await home.evaluate(() => [...document.querySelectorAll("a.tile")].map((a) => a.getAttribute("href"))) };
  await shot(home, "10-home-member");
  const other = await open("other", "/");
  await other.goto(S + "/");
  out.other = await other.evaluate(() => [...document.querySelectorAll("a.tile")].map((a) => a.getAttribute("href")));
  await shot(other, "11-home-lobby");
  // Put out, from the page.
  await gate.reload();
  await gate.evaluate(() => { const b = [...document.querySelectorAll(".panel p")].find((p) => p.textContent.indexOf("Gus") === 0); b.nextElementSibling.querySelector("button").click(); });
  out.out = await room(guest, "lobby");
  await guest.waitForTimeout(1000);
  out.after = await guest.evaluate(() => document.getElementById("log").innerText);
  console.log(JSON.stringify(out));
  await browser.close();
})().catch(async (e) => {
  const at = [];
  for (const [n, p] of Object.entries(pages)) at.push(n + " " + p.url() + " " + await p.evaluate(() => document.body.innerText.slice(0, 300)).catch((x) => String(x)));
  console.log(JSON.stringify({ crash: String(e) + "\n" + at.join("\n--\n") })); process.exit(1); });
""")
    r = subprocess.run(["node", script, "https://127.0.0.1", "http://127.0.0.1:%d" % HTTP_PORT, PW, SHOTS],
                       capture_output=True, text=True, timeout=400, cwd=os.path.join(ROOT, "tests", "arborist"))
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        out = {"crash": (r.stdout + r.stderr)[-1500:]}
    check("the browsers ran", "crash" not in out, (out.get("crash") or "")[:2500])
    get = lambda k: out.get(k) or ""
    check("the admin makes the tribe in /admin, and is in it", "Les Bois is made" in get("made") and "You're a member" in get("made"), get("made"))
    check("... names a gatekeeper", "Ana is a gatekeeper" in get("keeper"), get("keeper"))
    check("the admin and the gatekeeper are in #main, the guest in the lobby", out.get("rooms") == [True, True, True], out.get("rooms"))
    lob = out.get("lobby") or {"text": "", "topic": "", "links": []}
    check("the lobby: what's said inside isn't there, nor who is", "only for members" not in lob["text"] and "said before" not in lob["text"]
          and "Rod" not in lob["text"], lob["text"])
    check("... the gatekeeper is, marked as one, and the topic says it", "Ana gatekeeper" in lob["text"].replace("\n", " ") and "Ana" in lob["topic"]
          and lob["text"].count("talk to a gatekeeper") == 2, lob)
    check("... no link to what's behind the gate", "/files" not in lob["links"] and "/billboard" not in lob["links"] and "/tools" in lob["links"], lob["links"])
    check("the guest writes to her, sealed", ["may I come in?", True] in (out.get("asked") or []), out.get("asked"))
    check("her page is in her menu", ["/p/tribenet/", "The gate: let people in"] in (out.get("menu") or []), out.get("menu"))
    check("she sends a code from it", "code sent to" in get("sent") and "6 h" in get("sent"), get("sent"))
    check("the guest taps it: right, and a profile is what's missing", "One thing left, your profile" in get("tapped"), get("tapped"))
    check("... the profile made, they're in", out.get("in") is True and "#files" not in get("inside"), get("inside"))
    home = out.get("home") or {"url": "", "tiles": []}
    check("a member's home page on HTTP goes to HTTPS, where everything shows", home["url"].startswith("https://") and "/files" in home["tiles"]
          and "/p/tribenet/" in home["tiles"], home)
    check("someone else's home page: no files, no billboard", "/files" not in (out.get("other") or ["/files"]) and "/rrc" in out["other"]
          and "/billboard" not in out["other"] and "/p/tribenet/" not in out["other"], out.get("other"))
    check("put out from the page: back in the lobby, what was on the screen gone", out.get("out") is True and "only for members" not in get("after"), get("after"))
    check("no errors in the pages", not out.get("errors"), out.get("errors"))
finally:
    node.terminate()
    try:
        node.wait(timeout=15)
    except Exception:
        node.kill()
    log.close()
log_text = open(logp, encoding="utf-8", errors="replace").read()
check("no tracebacks in the Stump's log", "Traceback" not in log_text, log_text[log_text.find("Traceback"):][:1500])
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
