"""The welcome portal in real browsers (1.0.0-beta.144; Rodrigo, 22 Dec; the
E4 design).

A computer Stump serving HTTPS on 443 with a certificate from your CA, and
Chromium visitors: Lune registers in one browser; the password never leaves
it (no request carries it, the Stump's file doesn't hold it); she logs in
from a second browser and has the same identity there; a wrong password
gets her nothing. A guest goes in with one tap as firefly-xxxx and seals a
DM to Lune, which opens on her second browser. Lune changes her password
and a third browser logs in with the new one, still the same identity. The
guest's "create a profile" goes back to the portal; on plain HTTP the
portal offers the guest only. Needs port 443 (as pc_https), cryptography,
node and Playwright's Chromium; on the CI a missing piece fails."""
import builtins, contextlib, io, json, os, socket, subprocess, sys, tempfile, time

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
HTTP_PORT = 8144


def cannot_run(why):
    if IN_CI:
        print("FAIL can't run on the CI: %s" % why)
        print("FAILURES ['%s']" % why.splitlines()[0].replace("'", ""))
        sys.exit(1)
    print("SKIP (%s)" % why)
    print("FAILURES []")
    sys.exit(0)


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:900]))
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

work = tempfile.mkdtemp(prefix="stump-portal-")
folder = os.path.join(work, "Stump")
os.makedirs(folder)
P._pc_copy_firmware(P.STUMP_APP_DIR, folder)
cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
cfg += P._pc_config_block({"pc_hotspot_name": "Portal", "pc_heltec": "none"})
cfg += "\nNODE_NAME = 'Portal'\nDOOR_KNOCK = False\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = '127.0.0.1'\n" % HTTP_PORT
open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)
ca = os.path.join(work, "ca")
with contextlib.redirect_stdout(io.StringIO()):
    P.make_ca(ca)
    P.pc_addresses = lambda: ["127.0.0.1"]
    P.issue_cert_pc(folder, ca)

logp = os.path.join(work, "log.txt")
log = open(logp, "w")
node = subprocess.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stdout=log, stderr=subprocess.STDOUT)
PW, PW2 = "lune-moon-41", "lune-sun-52"
try:
    t0, text = time.time(), ""
    while time.time() - t0 < 60 and "HTTPS on 443" not in text:
        time.sleep(1)
        text = open(logp, encoding="utf-8", errors="replace").read()
    check("the Stump serves HTTPS", "HTTPS on 443" in text, text[-800:])
    script = os.path.join(work, "browsers.js")
    open(script, "w").write(r"""
const { chromium } = require("playwright");
const [S, H, PW, PW2] = process.argv.slice(2);
(async () => {
  const out = { errors: [], sent: [] };
  const browser = await chromium.launch();
  async function open(name, url, path) {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push(name + ": " + e.message));
    page.on("request", (r) => { const d = r.postData(); if (d) out.sent.push(d); });
    await page.goto(url + (path || "/rrc"));
    return { ctx, page };
  }
  const meOf = (p) => p.waitForFunction(() => window.ME, null, { timeout: 30000 })
    .then(() => p.evaluate(() => E2E.hex(ME.pub))).catch(() => null);
  async function login(page, pw) {
    await page.waitForSelector("#login button");
    await page.fill("#login input[name=nick]", "Lune");
    await page.fill("#login input[name=pw]", pw);
    await page.click("#login button");
  }
  // 0. Pressed before the page's script is there: nothing goes, the address least of all.
  const early = await (await browser.newContext({ ignoreHTTPSErrors: true })).newPage();
  const gone = [];
  early.on("request", (r) => gone.push(r.url() + " " + (r.postData() || "")));
  await early.route("**/e2e.js", () => {});              // (never comes)
  await early.goto(S + "/rrc", { waitUntil: "commit" });
  await early.waitForSelector("#register button", { state: "attached" });
  for (const f of ["register", "login"]) {
    await early.evaluate(([f, pw]) => { const e = document.getElementById(f).elements; e.nick.value = "Lune"; e.pw.value = pw; if (e.pw2) e.pw2.value = pw; }, [f, PW]);
    await early.focus("#" + f + " input[name=pw]");
    await early.keyboard.press("Enter");
    await early.evaluate((f) => { const b = document.querySelector("#" + f + " button[type=submit]"); b.disabled = false; b.click(); }, f);
    await early.waitForTimeout(500);
  }
  out.early = { url: early.url(), gone };
  // 1. Lune registers in her first browser.
  const a = await open("a", S);
  out.portal = await a.page.evaluate(() => ({ guest: !!document.querySelector("form[action='/portal/guest']"),
    login: !!document.getElementById("login"), register: !!document.getElementById("register"), chat: !!document.getElementById("log") }));
  await a.page.waitForSelector("#register button");
  await a.page.fill("#register input[name=nick]", "Lune");
  await a.page.fill("#register input[name=pw]", PW);
  await a.page.fill("#register input[name=pw2]", PW);
  await a.page.click("#register button");
  await a.page.waitForURL("**/rrc", { timeout: 30000 }).catch(() => {});
  out.a_me = await meOf(a.page);
  out.a_nick = await a.page.evaluate(() => window.nick).catch(() => null);
  // 2. A wrong password in a second browser: nothing.
  const b = await open("b", S);
  await login(b.page, "not-her-password");
  await b.page.waitForFunction(() => (document.getElementById("lsay").textContent || "").length > 3 &&
                                     document.getElementById("lsay").textContent.indexOf("…") < 0, null, { timeout: 30000 }).catch(() => {});
  out.wrong = await b.page.evaluate(() => ({ said: document.getElementById("lsay").textContent, chat: !!document.getElementById("log") }));
  // 3. The right one: the same identity there.
  await login(b.page, PW);
  await b.page.waitForSelector("#log", { timeout: 30000 }).catch(() => {});
  out.b_me = await meOf(b.page);
  // One session per profile (1.0.0-beta.145): the first browser's page goes back to the portal.
  await a.page.waitForSelector("#register", { timeout: 20000 }).catch(() => {});
  out.a_back = await a.page.evaluate(() => !!document.getElementById("register") && !document.getElementById("log"));
  // 4. A guest, one tap, seals a DM to Lune; it opens in her second browser.
  const g = await open("g", S);
  await g.page.click("form[action='/portal/guest'] button");
  await g.page.waitForSelector("#log", { timeout: 30000 }).catch(() => {});
  out.g_nick = await g.page.evaluate(() => window.nick).catch(() => null);
  out.g_me = await meOf(g.page);
  await g.page.waitForTimeout(1500);
  await g.page.fill("#in", "/msg Lune hello from a guest");
  await g.page.press("#in", "Enter");
  await b.page.waitForFunction(() => Object.values(window.dmThreads).some((t) => t.some((m) => m.secure)), null, { timeout: 30000 }).catch(() => {});
  out.b_got = await b.page.evaluate(() => Object.values(window.dmThreads).flat().map((m) => ({ body: m.body, secure: !!m.secure })));
  // Her answer: there in the next browser she logs in from (1.0.0-beta.148)
  await b.page.fill("#in", "/msg " + out.g_nick + " hello back");
  await b.page.press("#in", "Enter");
  await b.page.waitForTimeout(4000);
  // 5. A new password, in /profile; a third browser logs in with it: the same identity.
  await b.page.goto(S + "/profile");
  await b.page.click("summary");
  await b.page.fill("#pwchange input[name=old]", PW);
  await b.page.fill("#pwchange input[name=pw]", PW2);
  await b.page.fill("#pwchange input[name=pw2]", PW2);
  await b.page.click("#pwchange button");
  await b.page.waitForFunction(() => (document.getElementById("pwsay").textContent || "").length > 3 &&
                                     document.getElementById("pwsay").textContent.indexOf("…") < 0, null, { timeout: 30000 }).catch(() => {});
  out.changed = await b.page.evaluate(() => document.getElementById("pwsay").textContent);
  const c = await open("c", S);
  await login(c.page, PW2);
  await c.page.waitForSelector("#log", { timeout: 30000 }).catch(() => {});
  out.c_me = await meOf(c.page);
  await c.page.waitForFunction(() => Object.values(window.dmThreads).flat().filter((m) => m.secure).length > 1, null, { timeout: 20000 }).catch(() => {});
  out.c_thread = await c.page.evaluate((n) => (window.dmThreads[n] || []).map((m) => [m.nick, m.body, !!m.secure]), out.g_nick);
  // Her second browser, left on /profile, goes back to the portal too (1.0.0-beta.147)
  await b.page.waitForSelector("#register", { timeout: 20000 }).catch(() => {});
  out.b_back = await b.page.evaluate(() => !!document.getElementById("register") && !document.getElementById("pwchange"));
  // 6. The guest's "create a profile": back to the portal.
  await g.page.click("#me-btn");
  await g.page.click("#pop a.pv");
  await g.page.waitForSelector("#register", { timeout: 15000 }).catch(() => {});
  out.g_back = await g.page.evaluate(() => !!document.getElementById("register"));
  // The guest gone, Lune logs in on yet another browser: the guest's DM still opens (1.0.0-beta.151)
  const d = await open("d", S);
  await login(d.page, PW2);
  await d.page.waitForSelector("#log", { timeout: 30000 }).catch(() => {});
  await d.page.waitForFunction((n) => window.dmThreads && (dmThreads[n] || []).filter((m) => m.secure).length > 1, out.g_nick, { timeout: 20000 }).catch(() => {});
  await d.page.evaluate((n) => openDM(n), out.g_nick);
  await d.page.waitForFunction(() => document.getElementById("e2es").dataset.kind === "ok", null, { timeout: 10000 }).catch(() => {});
  out.d_thread = await d.page.evaluate((n) => (window.dmThreads[n] || []).map((m) => [m.nick, m.body, !!m.secure]), out.g_nick);
  out.d_status = await d.page.evaluate(() => [document.getElementById("e2es").dataset.kind, document.getElementById("e2es").textContent]);
  // 7. Plain HTTP (a browser that doesn't take the certificate stays there): the guest only.
  const h = await open("h", H, "/rrc?plain=1");
  out.http = await h.page.evaluate(() => ({ guest: !!document.querySelector("form[action='/portal/guest']"),
    login: !!document.getElementById("login"), register: !!document.getElementById("register") }));
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.log(JSON.stringify({ crash: String(e) })); process.exit(1); });
""")
    r = subprocess.run(["node", script, "https://127.0.0.1", "http://127.0.0.1:%d" % HTTP_PORT, PW, PW2],
                       capture_output=True, text=True, timeout=400, cwd=os.path.join(ROOT, "tests", "arborist"))
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        out = {"crash": (r.stdout + r.stderr)[-1500:]}
    check("the browsers ran", "crash" not in out, out.get("crash"))
    check("/rrc opens on the portal: guest, log in, register", out.get("portal") == {"guest": True, "login": True,
          "register": True, "chat": False}, out.get("portal"))
    early = out.get("early") or {"url": "?", "gone": [PW]}
    check("pressed before the page was ready: the password goes nowhere", "?" not in early["url"] and not any(PW in x for x in early["gone"]), early)
    check("registered: in the chat as Lune, with an identity", out.get("a_nick") == "Lune" and out.get("a_me"),
          (out.get("a_nick"), out.get("a_me")))
    check("the password never left the browser", not any(PW in d or PW2 in d for d in out.get("sent", [])),
          [d[:80] for d in out.get("sent", []) if PW in d or PW2 in d])
    store = ""
    for p in (os.path.join(folder, "sd", "profiles.json"), os.path.join(folder, "profiles.json")):
        if os.path.exists(p):
            store += open(p).read()
    check("... nor is it on the Stump; the identity is kept locked, its public key beside it",
          '"lune"' in store and PW not in store and (out.get("a_me") or "-") in store, store[:300])
    check("a wrong password: refused, no way in", out.get("wrong", {}).get("chat") is False
          and len(out.get("wrong", {}).get("said", "")) > 3, out.get("wrong"))
    check("logged in from another browser: the same identity", out.get("b_me") and out.get("b_me") == out.get("a_me"),
          (out.get("a_me"), out.get("b_me")))
    check("logged in on a second browser: the first one's session ends, its page back at the portal",
          out.get("a_back") is True, out.get("a_back"))
    check("a guest: firefly-xxxx, with its own identity", str(out.get("g_nick", "")).startswith("firefly-")
          and out.get("g_me") and out.get("g_me") != out.get("a_me"), (out.get("g_nick"), out.get("g_me")))
    check("the guest's DM to Lune: opened in her second browser, sealed", any(m["secure"] and m["body"] == "hello from a guest"
          for m in out.get("b_got", [])), out.get("b_got"))
    check("a new password: said, and a third browser logs in with it -- still the same identity",
          len(out.get("changed") or "") > 3 and out.get("c_me") == out.get("a_me"), (out.get("changed"), out.get("c_me")))
    check("... with both halves of the conversation: the DM received and the one she sent", out.get("c_thread") == [
          [out.get("g_nick"), "hello from a guest", True], ["Lune", "hello back", True]], out.get("c_thread"))
    check("... and the page left open on /profile goes back to the portal", out.get("b_back") is True, out.get("b_back"))
    check("the guest gone, Lune on another browser again: his DM still opens", out.get("d_thread") == [
          [out.get("g_nick"), "hello from a guest", True], ["Lune", "hello back", True]], out.get("d_thread"))
    check("... the thread keeps its padlock, and says he left", (out.get("d_status") or [""])[0] == "ok"
          and any(w in out["d_status"][1] for w in ("parti", "left", "se fue")), out.get("d_status"))
    check("the guest's 'create a profile': back to the portal", out.get("g_back") is True, out.get("g_back"))
    check("on plain HTTP: the guest only", out.get("http") == {"guest": True, "login": False, "register": False}, out.get("http"))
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
