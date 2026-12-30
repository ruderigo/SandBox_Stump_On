"""Private messages when things get lost (1.0.0-beta.162).

The bench as it is: a browser's Stump with no radio, another Stump with one,
an LXMF app behind it, and an air that loses what this test tells it to.
Real page, real Stumps. Each message must arrive, once, and the page must say
the truth about it: a packet lost, a receipt lost, an answer to the page
lost, a Stump restarted, a page refreshed. Linux only; needs node and Playwright's Chromium
(skipped without). From claude/review-delivery-2026-12-28.md."""
import json, os, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.request
import stumplog

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import builtins
builtins.input = lambda *a: ""
import provisioner as P

WEB, RADIO = ("127.0.26.5", 8166, "Wifipc"), ("127.0.26.6", 8167, "Radiopc")
UDP = 5281                               # Stump listens, Stump sends to, app listens, app sends to
FAIL = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:1500]), flush=True)
    if not cond:
        FAIL.append(name)


ok = sys.platform.startswith("linux")
try:
    subprocess.run(["node", "-e", "require('playwright').chromium"], check=True, capture_output=True, timeout=60,
                   cwd=os.path.join(ROOT, "tests", "arborist"))
except Exception:
    ok = False
if not ok:
    print("SKIP (needs Linux, node and Playwright)")
    print("FAILURES []")            # what tests/run.py reads as passed
    sys.exit(0)

work = tempfile.mkdtemp(prefix="stump-lossy-")
procs = {}


class Air:
    """The radio between the Stump and the app: passes packets on, except the
    next one of the kind it's told to lose."""
    KINDS = ("DATA", "ANNOUNCE", "LINK", "PROOF")

    def __init__(self):
        self.lose, self.lost = None, 0
        self.a, self.b = [socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in range(2)]
        self.a.bind(("127.0.0.1", UDP + 1))
        self.b.bind(("127.0.0.1", UDP + 3))
        for s, way, to in ((self.a, "down", UDP + 2), (self.b, "up", UDP)):
            threading.Thread(target=self.carry, args=(s, way, to), daemon=True).start()

    def carry(self, s, way, to):
        while True:
            d, _ = s.recvfrom(4096)
            # (a path request is DATA too, but short)
            if self.lose == (way, self.KINDS[d[0] & 3]) and (d[0] & 3 or len(d) > 120):
                self.lose, self.lost = None, self.lost + 1
                continue
            time.sleep(0.05)
            s.sendto(d, ("127.0.0.1", to))


def folder_for(name):
    f = os.path.join(work, name)
    os.makedirs(f)
    P._pc_copy_firmware(P.STUMP_APP_DIR, f)
    return f


def make(who, parent=None, air=False):
    ip, port, name = who
    cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
    cfg += P._pc_config_block({"pc_hotspot_name": name, "pc_heltec": "none",
                               "chain": dict({"enabled": True}, **({"parent_ip": parent} if parent else {}))})
    cfg += ("\nNODE_NAME = %r\nDOOR_KNOCK = False\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = %r\nCHAIN_ENABLED = True\n"
            "CHAIN_UPLINK_SSID = %r\nCHAIN_SECRET = 'lossy-secret'\n" % (name, port, ip, "(home)" if parent else ""))
    if air:
        cfg += ("CONFIG['interfaces'] = [{'type': 'UDPInterface', 'name': 'air', 'enabled': True, 'listen_ip': '127.0.0.1', "
                "'listen_port': %d, 'forward_ip': '127.0.0.1', 'forward_port': %d}]\n" % (UDP, UDP + 1))
    open(os.path.join(folder_for(name), "config.py"), "w", encoding="utf-8").write(cfg)


def start(who):
    ip, port, name = who
    procs[name] = stumplog.Popen([sys.executable, "-u", "stump_pc.py"], cwd=os.path.join(work, name), stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            if json.loads(urllib.request.urlopen("http://%s:%d/node.json" % (ip, port), timeout=3).read()).get("lxmf"):
                return
        except Exception:
            pass
        time.sleep(1)


def restart(who):
    procs[who[2]].kill()
    procs[who[2]].wait()
    start(who)


JS = r"""
const { chromium } = require("playwright");
const SITE = process.argv[1], WHO = "Odile";
const rl = require("readline").createInterface({ input: process.stdin });
(async () => {
  const browser = await chromium.launch(), errors = [], pages = {};
  async function visitor(name) {
    const ctx = await browser.newContext();
    await ctx.addCookies([{ name: "stump_in", value: "1", url: SITE }]);
    const p = pages[name] = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(name + ": " + e.message));
    await p.goto(SITE + "/rrc");
    await p.fill("#in", "/nick " + name); await p.press("#in", "Enter");
    await p.waitForFunction(() => window.ME, null, { timeout: 30000 }).catch(() => {});
    await p.waitForFunction((n) => window.nick === n, name, { timeout: 15000 }).catch(() => {});
  }
  for (const n of ["alice", "bob", "carol"]) await visitor(n);
  const a = pages.alice;
  const say = async (p, t) => {
    await p.waitForFunction(() => !document.getElementById("in").disabled, null, { timeout: 60000 });
    await p.fill("#in", t); await p.press("#in", "Enter");
  };
  const DO = {
    me: () => a.evaluate(() => E2E.hex(ME.address)),
    users: () => a.evaluate(() => lastUsers),
    open: async (n) => { await a.evaluate((n) => openDM(n), n); await a.waitForFunction(() => document.getElementById("e2es").dataset.kind === "ok", null, { timeout: 30000 }).catch(() => {});
      return a.evaluate(() => document.getElementById("e2es").dataset.kind); },
    say: (t) => say(a, t),
    marks: () => a.evaluate(() => document.querySelectorAll("#log .held").length),
    nick: () => a.evaluate(() => nick),
    thread: (n) => a.evaluate((n) => (dmThreads[n] || []).map((m) => m.body), n),
    reload: async () => { await a.reload(); await a.waitForTimeout(7000); return a.evaluate((n) => (dmThreads[n] || []).map((m) => m.body), WHO); },
    // the page's POST reaches the Stump and its answer doesn't come back; or it never leaves
    lostAnswer: async (t) => {
      let n = 0;
      await a.route("**/rrc/send", async (r) => { if (n++) return r.fallback(); await r.fetch().catch(() => {}); await r.abort(); });
      await say(a, t); await a.waitForTimeout(8000); await a.unroute("**/rrc/send"); return n; },
    noWay: async (t) => {
      await a.route("**/rrc/send", (r) => r.abort());
      await say(a, t); await a.waitForFunction(() => !document.getElementById("in").disabled, null, { timeout: 60000 });
      const box = await a.inputValue("#in"); await a.unroute("**/rrc/send"); await a.fill("#in", ""); return box; },
    // Sealed by alice for bob: again and again, as an app does; and from two names
    repeat: async () => {
      const pub = await pages.bob.evaluate(() => E2E.hex(ME.pub)), post = (p, l) => p.evaluate((l) => fetch("/rrc/send", { method: "POST", body: l }).then((r) => r.json()), l);
      const seal = (t, ts) => a.evaluate(([pub, t, ts]) => E2E.seal(ME, E2E.unhex(pub), t, ts), [pub, t, ts]);
      const ts = Date.now() / 1000;
      for (let i = 0; i < 3; i++) { await post(a, "/msg bob " + await seal("three times", ts)); await a.waitForTimeout(2500); }
      const s = await seal("mine", ts + 1);
      await post(pages.carol, "/msg bob " + s); await a.waitForTimeout(4000);
      await post(a, "/msg bob " + s); await a.waitForTimeout(6000);
      return pages.bob.evaluate(() => Object.fromEntries(Object.entries(dmThreads).map(([k, v]) => [k, v.map((m) => [m.body, !!m.secure])]))); },
    taken: async (n) => { await say(pages.carol, "/nick " + n); await a.waitForTimeout(3000); return pages.carol.evaluate(() => nick); },
    errors: () => errors,
  };
  console.log("> " + JSON.stringify("ready"));
  for await (const l of rl) {
    const [c, ...x] = JSON.parse(l);
    let r; try { r = await DO[c](...x); } catch (e) { r = "ERROR " + e; }
    console.log("> " + JSON.stringify(r === undefined ? null : r));
  }
})().catch((e) => { console.log("> " + JSON.stringify("CRASH " + e)); process.exit(0); });
"""


def until(f, secs, step=1):
    t0 = time.time()
    while time.time() - t0 < secs:
        if f():
            return True
        time.sleep(step)
    return False


js = app = None
try:
    air = Air()
    make(RADIO, air=True)
    make(WEB, parent=RADIO[0])
    start(RADIO)
    start(WEB)
    d = folder_for("app")
    shutil.copy(os.path.join(HERE, "lxmf_app.py"), d)
    app = subprocess.Popen([sys.executable, "-u", "lxmf_app.py", d, "Odile", "127.0.0.1", str(UDP + 2), "127.0.0.1", str(UDP + 3)],
                           cwd=d, env=dict(os.environ, APP_TAG="stump:firefly/test"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True)
    lines = []
    threading.Thread(target=lambda: [lines.append(l.strip()) for l in app.stdout], daemon=True).start()

    def tell(c):
        app.stdin.write(c + "\n")
        app.stdin.flush()

    def got(t):
        return len([1 for l in list(lines) if l.startswith("IN ") and json.loads(l[3:])["text"] == t])

    until(lambda: any(l.startswith("ME ") for l in lines), 40)
    js = subprocess.Popen(["node", "-e", JS, "http://%s:%d" % WEB[:2]], cwd=os.path.join(ROOT, "tests", "arborist"), text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    guard = threading.Timer(840, js.kill)
    guard.daemon = True
    guard.start()

    def answer():
        for l in js.stdout:
            if l.startswith("> "):
                return json.loads(l[2:])
            print("page:", l.rstrip()[:300])
        return "CRASH (the page is gone)"

    def page(*c):
        js.stdin.write(json.dumps(c) + "\n")
        js.stdin.flush()
        return answer()

    check("the pages open", answer() == "ready")
    tell("announce")
    check("the app, behind the other Stump's radio, is listed", until(lambda: "Odile" in page("users"), 120, 2), page("users"))
    me = page("me")
    check("🔒 with it", page("open", "Odile") == "ok")
    page("say", "un")
    check("nothing lost: it arrives, once", until(lambda: got("un") and not page("marks"), 60) and got("un") == 1, (got("un"), lines[-5:]))

    home = json.loads(urllib.request.urlopen("http://%s:%d/node.json" % WEB[:2], timeout=5).read())["lxmf"]
    ats = [json.loads(l[3:]) for l in lines if l.startswith("AT ")]
    check("the first message says who writes and from which Stump, signed by it", ats == [{"text": "un", "name": "alice", "stump": home, "ok": True}], ats)

    air.lose = ("down", "DATA")
    page("say", "deux")
    check("a message lost on the radio, behind another Stump: it arrives all the same",
          until(lambda: got("deux") and not page("marks"), 150) and got("deux") == 1 and air.lost == 1, (got("deux"), page("marks"), air.lost))
    air.lose = ("up", "PROOF")
    page("say", "trois")
    check("only its receipt lost: shown once in the app, and no ⏳ left",
          until(lambda: got("trois") and not page("marks"), 150) and got("trois") == 1 and air.lost == 2, (got("trois"), page("marks"), air.lost))

    tell("write %s %s" % (me, json.dumps("quatre")))
    until(lambda: "quatre" in page("thread", "Odile"), 30)
    page("say", "cinq")
    until(lambda: got("cinq"), 60)
    was = page("thread", "Odile")
    check("a refresh: the thread in the same order", was[-2:] == ["quatre", "cinq"] and page("reload") == was, (was, page("thread", "Odile")))

    page("open", "Odile")
    check("... and only that one: it arrived", len([1 for l in lines if l.startswith("AT ")]) == 1, [l for l in lines if l.startswith("AT ")])
    n = page("lostAnswer", "six")
    check("the Stump's answer to the page lost: sent again by itself, once in the app and on the page",
          until(lambda: got("six"), 60) and got("six") == 1 and page("thread", "Odile").count("six") == 1 and n == 2, (n, got("six"), page("thread", "Odile")))
    check("a message that can't leave: its words come back in the box", page("noWay", "sept mots que je ne veux pas perdre") == "sept mots que je ne veux pas perdre")

    r = page("repeat")
    check("the same message sealed three times by its sender: shown once", [x[0] for x in r.get("alice", [])].count("three times") == 1, r)
    check("the same sealed message from two names: shown under its writer's only", all("mine" not in x[0] for x in r.get("carol", [])), r)
    check("... once, sealed", ["mine", True] in r.get("alice", []), r)

    restart(RADIO)
    until(lambda: any("Radiopc" in u for u in page("users")), 90, 2)
    time.sleep(10)
    page("open", "Odile")
    page("say", "huit")
    check("the radio Stump restarted: a message still gets to the app", until(lambda: got("huit") and not page("marks"), 200, 2) and got("huit") == 1,
          (got("huit"), page("marks")))

    restart(WEB)
    time.sleep(15)                       # (the page has noticed)
    check("the browser's Stump restarted: a guest's chosen name comes back", until(lambda: page("nick") == "alice" and "alice" in page("users"), 60, 2),
          (page("nick"), page("users")))
    long = " ".join("mot%03d" % i for i in range(50))
    page("open", "Odile")
    page("say", long)
    check("... and a long text right after still gets to the app, whole", until(lambda: not page("marks") and " ".join(
        t for t in (json.loads(l[3:])["text"] for l in list(lines) if l.startswith("IN ")) if t.startswith("mot")) == long, 200, 2),
        [l[-60:] for l in lines[-4:]])
    check("a name in use can't be taken", page("taken", "alice") not in ("alice", None), page("taken", "alice"))
    check("no error on any page", page("errors") == [], page("errors"))
finally:
    for x in [js, app] + list(procs.values()):
        if x is not None:
            x.kill()
    if FAIL:
        for n, x in procs.items():
            print("== " + n, *x.output().splitlines()[-25:], sep="\n  ")
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL)
