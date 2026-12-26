"""The loading screen (arrivals.py, 1.0.0-beta.153), on a real computer Stump.

A Stump that answered on its Wi-Fi never connects: the screen shows it, opens
after 30 s, and it stays listed with its hourglass. While the screen is up,
two apps that reach only this Stump (two FireFlies too far apart, each on its
own road to it) write to each other through it, and an app's own requests to
the Stump are answered: only the browser's chat waits. The browser part needs
node and Playwright's Chromium (left out without). Linux only."""
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request
import stumplog

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import builtins
builtins.input = lambda *a: ""
import provisioner as P

IP, PORT, FAIL = "127.0.12.1", 8171, []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:2000]))
    if not cond:
        FAIL.append(name)


if not sys.platform.startswith("linux"):
    print("SKIP (needs loopback addresses: Linux)")
    print("FAILURES []")
    sys.exit(0)

APP = r'''
import os, sys, json, time, threading
HERE, MY, MYPORT, TO, TOPORT, NAME = sys.argv[1:7]
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, "pc_compat"), HERE]
import stump_host
stump_host.install(HERE)
import uasyncio as asyncio
from urns.reticulum import Reticulum
from urns.lxmf import LXMRouter
rns = Reticulum()
rns.config = {"enable_transport": False, "interfaces": [{"type": "UDPInterface", "name": "road", "enabled": True,
              "listen_ip": MY, "listen_port": int(MYPORT), "forward_ip": TO, "forward_port": int(TOPORT)}]}
rns.setup_interfaces()
router = LXMRouter(identity=rns.identity)
dest = router.register_delivery_identity(rns.identity, display_name=NAME)
print("ME " + dest.hexhash, flush=True)
router.register_delivery_callback(lambda m: print("IN " + json.dumps([m.source_hash.hex(), m.content_as_string()]), flush=True))
cmds = []
threading.Thread(target=lambda: [cmds.append(l.strip()) for l in sys.stdin], daemon=True).start()


async def main():
    async def drive():
        n = 0
        while True:
            if n % 15 == 0:
                router.announce()
            n += 1
            await asyncio.sleep(0.2)
            while cmds:
                h, _, t = cmds.pop(0).partition(" ")
                router.send_message(bytes.fromhex(h), t)
    asyncio.create_task(drive())
    await rns.run()

asyncio.run(main())
'''

JS = r'''
const { chromium } = require("playwright");
(async () => {
  const URL = process.argv[2], out = {};
  const b = await chromium.launch(), c = await b.newContext(), p = await c.newPage();
  const errors = []; p.on("pageerror", (e) => errors.push(String(e)));
  const t0 = Date.now();
  await p.goto(URL + "/rrc");
  await p.waitForSelector("#sync .who", { timeout: 15000 }).catch(() => {});
  out.screen = await p.evaluate(() => (document.getElementById("sync") || {}).innerText || "");
  out.form = await p.evaluate(() => !!document.querySelector("form[action='/portal/guest']"));
  await p.waitForSelector("form[action='/portal/guest'] button", { timeout: 45000 }).catch(() => {});
  out.waited = (Date.now() - t0) / 1000;
  await p.click("form[action='/portal/guest'] button");
  await p.waitForSelector("#in", { timeout: 15000 });
  await p.waitForTimeout(5000);
  out.coming = await p.evaluate(() => Array.from(document.querySelectorAll("#stump-section .coming")).map((e) => e.textContent));
  out.over = await p.evaluate(() => !!document.getElementById("sync"));
  // The Stump restarts under an open chat: the same screen, over it, then the chat as it was
  console.log("BEFORE " + await p.evaluate(() => window.nick));
  await p.waitForFunction(() => document.getElementById("log").innerText.includes("ligne 14"), null, { timeout: 20000 }).catch(() => {});
  await p.waitForFunction(() => Object.values(window.dmThreads).flat().length > 0, null, { timeout: 10000 }).catch(() => {});
  out.old_id = await p.evaluate(() => window.lastId);
  await p.fill("#in", "half a sent");
  console.log("RESTART");
  await p.waitForSelector("#sync .who", { timeout: 40000 }).catch(() => {});
  out.again = await p.evaluate(() => (document.getElementById("sync") || {}).innerText || "");
  await p.waitForFunction(() => !document.getElementById("sync"), null, { timeout: 45000 }).catch(() => {});
  out.after = await p.evaluate(() => [!!document.getElementById("sync"), (document.getElementById("in") || {}).value]);
  // What was written since the restart shows, once each, without a refresh (1.0.0-beta.155)
  await p.waitForTimeout(4000);
  const seen = () => p.evaluate(() => ({ dms: Object.values(window.dmThreads).flat().map((m) => m.body),
    log: document.getElementById("log").innerText, id: window.lastId }));
  out.since = await seen();
  await p.fill("#in", "/msg " + await p.evaluate(() => Object.keys(window.dmThreads)[0]) + " ma reponse");
  await p.press("#in", "Enter");
  await p.waitForTimeout(5000);
  out.mine = await seen();
  out.errors = errors;
  await b.close();
  console.log("OUT" + JSON.stringify(out));
})().catch((e) => { console.log("OUT" + JSON.stringify({ crash: String(e) })); process.exit(1); });
'''

work = tempfile.mkdtemp(prefix="stump-arrivals-")
procs = []


def folder(name):
    f = os.path.join(work, name)
    os.makedirs(f)
    P._pc_copy_firmware(P.STUMP_APP_DIR, f)
    return f


S = folder("stump")
cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
cfg += P._pc_config_block({"pc_hotspot_name": "Middle", "pc_heltec": "none", "chain": {"enabled": False}})
cfg += ("\nNODE_NAME = 'Middle'\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = %r\nCHAIN_ENABLED = False\nCONFIG['interfaces'] = ["
        "{'type': 'UDPInterface', 'name': 'road A', 'enabled': True, 'listen_ip': %r, 'listen_port': 5311, 'forward_ip': '127.0.12.2', 'forward_port': 5312},"
        "{'type': 'UDPInterface', 'name': 'road B', 'enabled': True, 'listen_ip': %r, 'listen_port': 5321, 'forward_ip': '127.0.12.3', 'forward_port': 5322}]\n"
        % (PORT, IP, IP, IP))
open(os.path.join(S, "config.py"), "w", encoding="utf-8").write(cfg)
# A neighbour that answers "who's a Stump here?" and is never connected: what
# discovery's look around would have found on a Wi-Fi.
with open(os.path.join(S, "discovery.py"), "a", encoding="utf-8") as f:
    f.write("\n\nasync def knock_loop():\n    import arrivals\n    import uasyncio as asyncio\n    while True:\n"
            "        await asyncio.sleep(2)\n        arrivals.answered({'lxmf': 'ab' * 16, 'name': 'LaBuche'})\n        arrivals.looked()\n")


def start():
    p = stumplog.Popen([sys.executable, "-u", "stump_pc.py"], cwd=S, stderr=subprocess.STDOUT, text=True)
    procs.append(p)
    return p


def get(path):
    with urllib.request.urlopen("http://%s:%d%s" % (IP, PORT, path), timeout=10) as r:
        return r.read().decode("utf-8", "replace")


def say(text):
    with urllib.request.urlopen("http://%s:%d/rrc/send" % (IP, PORT), data=text.encode(), timeout=10) as r:
        return json.loads(r.read())


def up(secs=60):
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            return json.loads(get("/rrc/sync.json"))
        except Exception:
            time.sleep(0.3)
    return None


class App:
    def __init__(self, name, ip, port, to):
        f = folder(name)
        open(os.path.join(f, "app.py"), "w").write(APP)
        self.got = []
        self.p = subprocess.Popen([sys.executable, "-u", "app.py", f, ip, str(port), IP, str(to), name], cwd=f, text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        procs.append(self.p)
        threading.Thread(target=lambda: [self.got.append(l.strip()) for l in self.p.stdout], daemon=True).start()

    def me(self):
        for _ in range(200):
            for l in list(self.got):
                if l.startswith("ME "):
                    return l[3:]
            time.sleep(0.1)

    def inbox(self):
        return [json.loads(l[3:]) for l in list(self.got) if l.startswith("IN ")]

    def write(self, h, text):
        self.p.stdin.write(h + " " + text + "\n")
        self.p.stdin.flush()


try:
    a, b = App("Ann", "127.0.12.2", 5312, 5311), App("Ben", "127.0.12.3", 5322, 5321)
    ha, hb = a.me(), b.me()
    stump = start()
    first = up()
    check("the Stump starts: its chat isn't open yet", first and first["ready"] is False, first)
    app = json.loads(get("/rrc/poll?room=main&since=0"))
    check("an app's request is answered meanwhile, with nothing about waiting", app.get("room") == "main" and "sync" not in app, app)
    t0, sent, open_at = time.time(), 0, None
    while time.time() - t0 < 25 and not (a.inbox() and b.inbox()):
        if time.time() - t0 >= 4 * (sent + 1):
            sent += 1
            a.write(hb, "de Ann a Ben %d" % sent)
            b.write(ha, "de Ben a Ann %d" % sent)
        time.sleep(0.2)
    still = json.loads(get("/rrc/sync.json"))
    check("two FireFlies that reach only this Stump write to each other through it, both ways",
          any(h == ha and "de Ann" in t for h, t in b.inbox()) and any(h == hb and "de Ben" in t for h, t in a.inbox()), (a.got[-4:], b.got[-4:]))
    check("... while its loading screen is still up", still["ready"] is False, still)

    try:
        subprocess.run(["node", "-e", "require('playwright').chromium"], check=True, capture_output=True, timeout=60,
                       cwd=os.path.join(ROOT, "tests", "arborist"))
        browser = True
    except Exception:
        browser = False
        print("(no Playwright: the browser part is left out)")
    if browser:
        stump.kill()
        stump.wait()
        stump = start()
        up()
        js = os.path.join(ROOT, "tests", "arborist", "_arrivals_tmp.js")
        open(js, "w").write(JS)
        lines, guest, wrote = [], "", []
        try:
            n = subprocess.Popen(["node", js, "http://%s:%d" % (IP, PORT)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                 cwd=os.path.dirname(js))
            for l in n.stdout:
                lines.append(l)
                if l.startswith("BEFORE "):
                    guest = l.split()[1]
                    say("/msg %s avant" % guest)
                    for i in range(15):
                        say("ligne %d" % i)
                if l.strip() == "RESTART":
                    stump.kill()
                    stump.wait()
                    stump = start()
                    up()
                    for _ in range(40):              # (the page's guest is known again once it has asked)
                        if guest in json.loads(get("/rrc/poll?room=main&since=0"))["users"]:
                            break
                        time.sleep(0.5)
                    wrote = [say("/msg %s apres 1" % guest), say("dans la salle"), say("/msg %s apres 2" % guest)]
            n.wait(timeout=60)
        finally:
            os.remove(js)
        o = [l for l in lines if l.startswith("OUT")]
        out = json.loads(o[-1][3:]) if o else {"crash": "".join(lines)[-1500:]}
        check("the browser ran", "crash" not in out and not out.get("errors"), out)
        s = out.get("screen", "")
        check("the loading screen names the Stump it waits for, and no way in", "⏳" in s and "LaBuche" in s and out.get("form") is False, out)
        check("... it opens by itself, 30 s after the start at most", 15 < out.get("waited", 0) < 36, out.get("waited"))
        check("... then the Stump that never came is in the list, with its hourglass", out.get("coming") == ["⏳ LaBuche"] and out.get("over") is False, out)
        check("a restart under an open chat: the same screen over it", "LaBuche" in out.get("again", ""), out.get("again"))
        check("... then the chat as it was, what was being typed too", out.get("after") == [False, "half a sent"], out.get("after"))
        since, mine = out.get("since") or {}, out.get("mine") or {}
        check("(the page had counted further than the Stump has since its restart)", out.get("old_id", 0) > 15, (out.get("old_id"), since))
        check("written since the restart: the DMs show, once each, after the one from before", since.get("dms") == ["avant", "apres 1", "apres 2"], (since, wrote))
        check("... the room's line too, once", since.get("log", "").count("dans la salle") == 1, since)
        check("... then a DM sent from the page: once", mine.get("dms") == ["avant", "apres 1", "apres 2", "ma reponse"], mine)
finally:
    for p in procs:
        try:
            p.kill()
        except Exception:
            pass
    time.sleep(0.5)
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
