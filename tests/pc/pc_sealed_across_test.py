"""Sealed DMs between two Stumps, in real browsers (1.0.0-beta.147, E4 part C).

Two computer Stumps of a chain on two loopback addresses (secure contexts
for a browser, as HTTPS is), alice on the first and bob on the second. Each
opens a DM with nick@Stump: the key is asked of the other Stump, the DM
leaves sealed and opens there, the same code on both screens. Then the
page's own checks: a sealed DM sent again shows once, one signed by someone
else than the name it came under isn't shown. Linux only; needs node and
Playwright's Chromium (skipped without)."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request
import stumplog

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import builtins
builtins.input = lambda *a: ""
import provisioner as P

FIRST, SECOND = ("127.0.8.5", 8136, "Firstpc"), ("127.0.8.6", 8137, "Secondpc")
FAIL = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:2500]))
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

work = tempfile.mkdtemp(prefix="stump-across-")
nodes = []


def start(who, parent=None):
    ip, port, name = who
    folder = os.path.join(work, name)
    os.makedirs(folder)
    P._pc_copy_firmware(P.STUMP_APP_DIR, folder)
    cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
    cfg += P._pc_config_block({"pc_hotspot_name": name, "pc_heltec": "none",
                               "chain": {"enabled": True, "parent_ip": parent} if parent else {"enabled": True}})
    cfg += ("\nNODE_NAME = %r\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = %r\nCHAIN_ENABLED = True\n"
            "CHAIN_UPLINK_SSID = %r\nCHAIN_SECRET = 'across-secret'\n" % (name, port, ip, "(home)" if parent else ""))
    open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)
    nodes.append(stumplog.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stderr=subprocess.STDOUT, text=True))


def get(who, path):
    with urllib.request.urlopen("http://%s:%d%s" % (who[0], who[1], path), timeout=10) as r:
        return r.read().decode("utf-8", "replace")


def wait(cond, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            if cond():
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


SCRIPT = r"""
const { chromium } = require("playwright");
const [URL1, URL2] = process.argv.slice(2);
(async () => {
  const out = {};
  const browser = await chromium.launch();
  async function visitor(url, name) {
    const ctx = await browser.newContext();
    await ctx.addCookies([{ name: "stump_in", value: "1", url }]);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => { out.errors = (out.errors || []).concat(name + ": " + e.message); });
    await page.goto(url + "/rrc");
    for (const l of ["/nick " + name, "/join wifi-mesh"]) {
      await page.fill("#in", l); await page.press("#in", "Enter"); await page.waitForTimeout(1200);
    }
    await page.waitForFunction(() => !!window.ME, null, { timeout: 30000 }).catch(() => {});
    return page;
  }
  const alice = await visitor(URL1, "alice"), bob = await visitor(URL2, "bob");
  const knows = (p, n) => p.waitForFunction((n) => knownUsers.indexOf(n) >= 0, n, { timeout: 150000 }).then(() => true, () => false);
  out.met = [await knows(alice, "bob@Secondpc"), await knows(bob, "alice@Firstpc")];
  const status = (p) => p.evaluate(() => [document.getElementById("e2es").dataset.kind, document.getElementById("e2es").textContent]);
  const thread = (p, n) => p.evaluate((n) => (dmThreads[n] || []).map((m) => ({ body: m.body, secure: !!m.secure, kind: m.kind })), n);
  const lock = (p) => p.waitForFunction(() => document.getElementById("e2es").dataset.kind === "ok", null, { timeout: 40000 }).catch(() => {});
  const say = async (p, t) => { await p.fill("#in", t); await p.press("#in", "Enter"); };
  const has = (p, n, t) => p.waitForFunction(([n, t]) => (dmThreads[n] || []).some((m) => m.body === t), [n, t], { timeout: 60000 }).catch(() => {});
  // The first DM, typed at once: it waits for the key, then leaves sealed
  await say(alice, "/msg bob@Secondpc the cake is in the oven");
  await has(bob, "alice@Firstpc", "the cake is in the oven");
  out.bob_thread = await thread(bob, "alice@Firstpc");
  out.alice_thread = await thread(alice, "bob@Secondpc");
  await lock(alice); out.status_alice = await status(alice);
  await bob.evaluate(() => openDM("alice@Firstpc"));
  await lock(bob); out.status_bob = await status(bob);
  const long = "a long answer " + "é🎂x ".repeat(60);   // beyond a plain message once sealed
  await say(bob, long.trim());
  await has(alice, "bob@Secondpc", long.trim());
  out.alice_long = (await thread(alice, "bob@Secondpc")).some((m) => m.body === long.trim() && m.secure);
  out.long_info = [await thread(alice, "bob@Secondpc"), await thread(bob, "alice@Firstpc"), await status(bob)];
  // The largest DMs the page can make: 400 characters of Chinese, of joined emoji (1.0.0-beta.148)
  out.full = [];
  for (const c of ["漢", "👨‍👩‍👧‍👦"]) {
    const t = c.repeat(400).slice(0, c.length === 1 ? 400 : 396);
    await alice.evaluate(() => openDM("bob@Secondpc"));
    await say(alice, t);
    await has(bob, "alice@Firstpc", t);
    out.full.push((await thread(bob, "alice@Firstpc")).some((m) => m.body === t && m.secure));
  }
  // What the second Stump holds for bob: sealed
  const held = await bob.evaluate(async () => (await (await fetch("/rrc/poll?room=wifi-mesh&since=0")).json()).dms.map((m) => ({ id: m.id, body: m.body })));
  out.stump_holds = held.map((h) => h.body);
  // The same sealed DM again, under another id, its base64 written otherwise too: shown once
  out.twice = await bob.evaluate(async (raw) => {
    const n = "alice@Firstpc", box = dmThreads[n], before = box.length;
    for (const b of [raw, raw]) { const m = { id: 99000 + box.length, nick: n, body: b, kind: "dm" }; box.push(m); e2eOpen(m); }
    await new Promise((r) => setTimeout(r, 4000));
    return [before, dmThreads[n].length];
  }, held[0].body);
  // The same ids after a refresh: still shown
  await bob.reload();
  await has(bob, "alice@Firstpc", "the cake is in the oven");
  out.after_refresh = (await thread(bob, "alice@Firstpc")).filter((m) => m.body === "the cake is in the oven").length;
  // His own long answer too, once, marked sealed (1.0.0-beta.148)
  await has(bob, "alice@Firstpc", long.trim());
  out.mine_after_refresh = (await thread(bob, "alice@Firstpc")).filter((m) => m.body === long.trim()).map((m) => m.secure);
  out.mine_unread = await bob.evaluate(() => dmUnread["alice@Firstpc"] === Object.values(dmThreads["alice@Firstpc"]).filter((m) => !m.to && m.kind === "dm").length);
  // Live on alice's page: hers drawn once, though the Stump hands her copy back
  await alice.waitForTimeout(5000);
  out.mine_live = (await thread(alice, "bob@Secondpc")).filter((m) => m.body === "the cake is in the oven").length;
  // A DM that comes before its sender's key is known: closed, then opened by itself
  out.late = await bob.evaluate(async (raw) => {
    localStorage.clear();
    const n = "alice@Firstpc", ask = e2eAsk, m = { id: 99700, nick: n, body: raw, kind: "dm" };
    e2eAsk = () => Promise.resolve({ k: null });
    dmThreads[n].push(m); e2eOpen(m);
    await new Promise((r) => setTimeout(r, 1500));
    const closed = m.body; e2eAsk = ask; openDM(n);
    await new Promise((r) => setTimeout(r, 4000));
    return [closed !== "the cake is in the oven", m.body, !!m.secure];
  }, held[0].body);
  // Updated since the page was opened: loaded again, but not while something is being typed
  await bob.evaluate(() => { window.oldPage = 1; document.getElementById("in").value = "half a sent"; REL = "1.0.0-beta.1"; });
  await bob.waitForTimeout(5000);
  out.typing = await bob.evaluate(() => window.oldPage === 1 && document.getElementById("in").value);
  await bob.evaluate(() => { document.getElementById("in").value = ""; });
  await bob.waitForFunction(() => !window.oldPage && !!window.ME, null, { timeout: 20000 }).catch(() => {});
  out.reloaded = await bob.evaluate(() => [!window.oldPage, REL]);
  await bob.evaluate(() => { window.oldPage = 1; REL = "1.0.0-beta.1"; });
  await bob.waitForTimeout(5000);
  out.once = await bob.evaluate(() => window.oldPage === 1);
  out.refresh_info = await bob.evaluate(() => [Object.keys(dmThreads).map((k) => [k, dmThreads[k].map((m) => [m.id, m.body])]), localStorage.getItem("e2e-seen"), nick, !!ME]);
  // A voice note from alice to bob, on the other Stump (1.0.0-beta.158): with its sound, sealed
  await alice.evaluate(() => {
    const sr = 16000, n = sr * 2, buf = new ArrayBuffer(44 + n * 2), d = new DataView(buf);
    const s = (o, t) => { for (let i = 0; i < t.length; i++) d.setUint8(o + i, t.charCodeAt(i)); };
    s(0, "RIFF"); d.setUint32(4, 36 + n * 2, true); s(8, "WAVEfmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
    d.setUint32(24, sr, true); d.setUint32(28, sr * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); s(36, "data"); d.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) d.setInt16(44 + i * 2, Math.sin(i / 5) * 8000, true);
    sendVoiceFrom(buf, "bob@Secondpc");
  });
  await alice.waitForFunction(() => (dmThreads["bob@Secondpc"] || []).some((m) => m.local), null, { timeout: 30000 }).catch(() => {});
  await bob.waitForFunction(() => (dmThreads["alice@Firstpc"] || []).some((m) => m.voice), null, { timeout: 40000 }).catch(() => {});
  out.note_sent = await alice.evaluate(() => (dmThreads["bob@Secondpc"] || []).filter((m) => m.local).map((m) => [m.body, m.local.mode, E2E.hex(m.local.bits), !!m.secure]));
  out.note_got = await bob.evaluate(async () => {
    const m = (dmThreads["alice@Firstpc"] || []).find((m) => m.voice && !m.to);
    if (!m) return [Array.from(document.querySelectorAll("#log p")).map((p) => p.textContent).slice(-4)];
    const sealed = m.voice.sealed, raw = new Uint8Array(await (await fetch("/rrc/voice?id=" + m.id)).arrayBuffer());
    const v = await openNote(m);
    return [m.body, v.mode, E2E.hex(v.bits), !!m.secure, sealed, new TextDecoder("latin1").decode(raw).includes("OggS")];
  }).catch((e) => String(e));
  out.note_lines = await alice.evaluate(() => Array.from(document.querySelectorAll("#log p")).map((p) => p.textContent).slice(-4));
  // bob takes another nick: alice's conversation follows, padlock and all (1.0.0-beta.150)
  await alice.evaluate(() => openDM("bob@Secondpc"));
  await say(bob, "/nick robert");
  await alice.waitForFunction(() => viewingDM === "robert@Secondpc", null, { timeout: 40000 }).catch(() => {});
  await lock(alice);
  out.renamed = [await alice.evaluate(() => viewingDM), (await status(alice))[0], await alice.evaluate(() => (dmThreads["robert@Secondpc"] || []).some((m) => m.body === "the cake is in the oven"))];
  await say(alice, "still you");
  await has(bob, "alice@Firstpc", "still you");
  out.after_rename = (await thread(bob, "alice@Firstpc")).filter((m) => m.body === "still you");
  // Signed by alice, under mallory's name: not shown
  out.other = await bob.evaluate(async (raw) => {
    localStorage.removeItem("e2e-seen");
    const m = { id: 99500, nick: "mallory", body: raw, kind: "dm" };
    dmThreads["mallory"] = [m]; e2eOpen(m);
    await new Promise((r) => setTimeout(r, 4000));
    return [m.body, !!m.secure];
  }, held[0].body);
  console.log("OUT " + JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.log("OUT " + JSON.stringify({ crash: String(e && e.stack || e) })); process.exit(0); });
"""

try:
    start(FIRST)
    wait(lambda: get(FIRST, "/node.json"), 90)
    start(SECOND, parent=FIRST[0])
    up = wait(lambda: get(FIRST, "/node.json") and get(SECOND, "/node.json"), 90)
    check("both Stumps start", up)
    if up:
        js = os.path.join(work, "across.js")
        open(js, "w").write(SCRIPT)
        env = dict(os.environ, NODE_PATH=os.path.join(ROOT, "tests", "arborist", "node_modules") + os.pathsep + os.environ.get("NODE_PATH", ""))
        r = subprocess.run(["node", js] + ["http://%s:%d" % w[:2] for w in (FIRST, SECOND)],
                           capture_output=True, text=True, timeout=540, env=env)
        line = [l for l in r.stdout.splitlines() if l.startswith("OUT ")]
        o = json.loads(line[0][4:]) if line else {"crash": r.stdout + r.stderr}
        check("the browsers ran, no error on a page", not o.get("crash") and not o.get("errors"), o.get("crash") or o.get("errors"))
        check("each is a DM contact on the other Stump", o.get("met") == [True, True], o.get("met"))
        cake = {"body": "the cake is in the oven", "secure": True, "kind": "dm"}
        check("alice's first DM, sent before her Stump had bob's key: opened on bob's page, sealed on the way",
              cake in o.get("bob_thread", []), o.get("bob_thread"))
        check("... and marked so on hers", cake in o.get("alice_thread", []), o.get("alice_thread"))
        a, b = o.get("status_alice", ["", ""]), o.get("status_bob", ["", ""])
        code = lambda t: "".join(c for c in t.split(":", 1)[-1].split(".")[0] if c.isalnum())
        check("the lock on both screens, with the same code", a[0] == b[0] == "ok" and code(a[1]) and code(a[1]) == code(b[1]), (a, b))
        check("a long answer comes back whole, sealed", o.get("alice_long") is True, o.get("long_info"))
        check("400 characters of Chinese, and of joined emoji: whole, sealed", o.get("full") == [True, True], o.get("full"))
        check("the Stump holds them sealed", o.get("stump_holds") and all(x.startswith("e2e1:") for x in o["stump_holds"]), o.get("stump_holds"))
        t = o.get("twice", [0, 1])
        check("the same sealed DM sent again: shown once", t[0] == t[1], t)
        check("... and a refresh still shows it", o.get("after_refresh") == 1, (o.get("after_refresh"), o.get("refresh_info")))
        check("... his own answer too, once, marked sealed, not counted as unread",
              o.get("mine_after_refresh") == [True] and o.get("mine_unread") is True, (o.get("mine_after_refresh"), o.get("mine_unread")))
        check("... and on the page that sent it, a DM is drawn once", o.get("mine_live") == 1, o.get("mine_live"))
        check("a DM that came before its sender's key: opened by itself once the key is there",
              o.get("late") == [True, "the cake is in the oven", True], o.get("late"))
        check("the Stump updated since the page was opened: not reloaded while typing", o.get("typing") == "half a sent", o.get("typing"))
        check("... then loaded again, once", (o.get("reloaded") or [0])[0] is True and str(o["reloaded"][1]).startswith("1.0.0-beta.")
              and o["reloaded"][1] != "1.0.0-beta.1" and o.get("once") is True, (o.get("reloaded"), o.get("once")))
        n, g = (o.get("note_sent") or [[]])[0], o.get("note_got") or []
        check("a voice note to bob on the other Stump: its sound whole, sealed, signed by alice", len(n) == 4 and n[1] == 16 and n[3] is True
              and g[:4] == n and g[4:] == [True, False], (str(n)[:80], str(g)[:200], o.get("note_lines")))
        check("bob takes another nick: alice's conversation goes on under it, with the padlock", o.get("renamed") == ["robert@Secondpc", "ok", True], o.get("renamed"))
        check("... and her next DM reaches him, sealed", o.get("after_rename") == [{"body": "still you", "secure": True, "kind": "dm"}], o.get("after_rename"))
        check("signed by alice under another name: not shown, said whose it is",
              "cake" not in o.get("other", ["cake"])[0] and "alice" in o["other"][0] and o["other"][1] is False, o.get("other"))
finally:
    for n in nodes:
        n.terminate()
    for n in nodes:
        try:
            tail = n.communicate(timeout=10)[0] or ""
        except Exception:
            n.kill()
            tail = ""
        if FAIL:
            print("---- a Stump's log\n" + tail[-3000:])
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL)
