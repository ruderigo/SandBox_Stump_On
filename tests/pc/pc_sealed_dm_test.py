"""Sealed DMs in real browsers (1.0.0-beta.134, the end-to-end plan, E4).

A computer Stump on 127.0.0.1 (a secure context for a browser, as HTTPS
is), three Chromium visitors: alice and bob seal; carol's browser can't
(no e2e.js), as a visitor on plain HTTP or an older browser. alice's DM
to bob arrives open on bob's page, marked secure, while the Stump only
ever holds it sealed; alice's DM to carol goes unsealed, marked not
secure; both see the same safety code. Needs node and Playwright's
Chromium (skipped without)."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request
import stumplog

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import builtins
builtins.input = lambda *a: ""
import provisioner as P

PORT = 8131
FAIL = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:800]))
    if not cond:
        FAIL.append(name)


try:
    subprocess.run(["node", "-e", "require('playwright').chromium"], check=True, capture_output=True, timeout=60,
                   cwd=os.path.join(ROOT, "tests", "arborist"))
except Exception:
    print("SKIP (no node or Playwright here)")
    print("FAILURES []")            # what tests/run.py reads as passed
    sys.exit(0)

work = tempfile.mkdtemp(prefix="stump-sealed-")
folder = os.path.join(work, "Sealpc")
os.makedirs(folder)
P._pc_copy_firmware(P.STUMP_APP_DIR, folder)
cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
cfg += P._pc_config_block({"pc_hotspot_name": "Sealpc", "pc_heltec": "none"})
cfg += "\nNODE_NAME = 'Sealpc'\nDOOR_KNOCK = False\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = '127.0.0.1'\n" % PORT
open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)
url = "http://127.0.0.1:%d" % PORT


def start():
    s = stumplog.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            urllib.request.urlopen(url + "/rrc/poll", timeout=3).read()
            break
        except Exception:
            time.sleep(1)
    return s


def stop(s):
    s.terminate()
    try:
        s.communicate(timeout=10)
    except Exception:
        s.kill()


stump = start()
try:
    script = os.path.join(work, "browsers.js")
    open(script, "w").write(r"""
const { chromium } = require("playwright");
const URL = process.argv[2];
(async () => {
  const out = {};
  const browser = await chromium.launch();
  out.busy = {};
  async function visitor(name, noSeal, busy) {
    const ctx = await browser.newContext();
    // Past the welcome portal as a guest (1.0.0-beta.144; tests/pc/pc_portal_test.py has the portal)
    await ctx.addCookies([{ name: "stump_in", value: "1", url: URL }]);
    if (noSeal) await ctx.route("**/e2e.js", (r) => r.fulfill({ status: 404, body: "" }));
    // A busy Stump (beta.136): the first answers for these are 503
    if (busy) for (const [f, n] of Object.entries(busy)) {
      let left = n;
      await ctx.route("**/" + f, (r) => {
        if (left > 0) { left--; out.busy[f] = (out.busy[f] || 0) + 1;
          return r.fulfill({ status: 503, headers: { "Retry-After": "2" }, body: "busy\n" }); }
        return r.continue();
      });
    }
    const page = await ctx.newPage();
    page.on("pageerror", (e) => { out.errors = (out.errors || []).concat(name + ": " + e.message); });
    await page.goto(URL + "/rrc");
    await page.fill("#in", "/nick " + name);
    await page.press("#in", "Enter");
    await page.waitForTimeout(800);
    return { ctx, page };
  }
  const alice = await visitor("alice", false, { "e2e.js": 2, "opus.js": 1, "opus.wasm": 1 }), bob = await visitor("bob"), carol = await visitor("carol", true);
  for (const v of [alice, bob]) await v.page.waitForFunction(() => window.ME !== null && window.ME !== undefined, null, { timeout: 30000 }).catch(() => {});
  out.alice_me = await alice.page.evaluate(() => !!window.ME);
  await alice.page.waitForTimeout(1500);
  out.keys = await alice.page.evaluate(async () => {
    const r = await fetch("/rrc/key?nick=bob"); return r.ok ? (await r.json()) : null;
  });
  await alice.page.fill("#in", "/msg bob the cake is in the oven");
  await alice.page.press("#in", "Enter");
  await alice.page.fill("#in", "/msg carol the cake is in the fridge");
  await alice.page.press("#in", "Enter");
  await alice.page.waitForTimeout(1000);
  out.alice_threads = await alice.page.evaluate(() => ({ bob: (dmThreads["bob"] || []).map((m) => ({ body: m.body, secure: !!m.secure })),
                                                         carol: (dmThreads["carol"] || []).map((m) => ({ body: m.body, secure: !!m.secure })) }));
  // No mark on each DM since beta.135: the thread's status says it
  out.marks = await alice.page.evaluate(() => document.querySelectorAll("#log .e2e").length);
  // bob: the DM, opened here
  await bob.page.waitForFunction(() => (window.dmThreads["alice"] || []).some((m) => m.secure), null, { timeout: 20000 }).catch(() => {});
  out.bob_thread = await bob.page.evaluate(() => (window.dmThreads["alice"] || []).map((m) => ({ body: m.body, secure: !!m.secure })));
  await bob.page.evaluate(() => openDM("alice"));
  await bob.page.waitForTimeout(1500);
  out.bob_lines = await bob.page.evaluate(() => Array.from(document.querySelectorAll("#log p")).map((e) => e.textContent));
  // What the Stump holds for bob: sealed
  out.stump_holds = await bob.page.evaluate(async () => (await (await fetch("/rrc/poll?room=main&since=0")).json()).dms.map((m) => m.body));
  // carol: unsealed, not secure
  await carol.page.waitForFunction(() => (window.dmThreads["alice"] || []).length > 0, null, { timeout: 20000 }).catch(() => {});
  out.carol_thread = await carol.page.evaluate(() => (window.dmThreads["alice"] || []).map((m) => ({ body: m.body, secure: !!m.secure })));
  await carol.page.evaluate(() => openDM("alice"));
  await carol.page.waitForTimeout(500);
  out.carol_status = await carol.page.evaluate(() => [document.getElementById("e2es").dataset.kind, document.getElementById("e2es").textContent]);
  // A voice note while the Stump is busy for the engine (503 once each)
  await alice.page.evaluate(() => openDM("bob"));
  out.voice = await alice.page.evaluate(async () => {
    const sr = 16000, n = sr, buf = new ArrayBuffer(44 + n * 2), d = new DataView(buf);
    const w = (o, s) => { for (let i = 0; i < s.length; i++) d.setUint8(o + i, s.charCodeAt(i)); };
    w(0, "RIFF"); d.setUint32(4, 36 + n * 2, true); w(8, "WAVEfmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
    d.setUint32(24, sr, true); d.setUint32(28, sr * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); w(36, "data"); d.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) d.setInt16(44 + i * 2, Math.sin(i / 5) * 8000, true);
    sendVoiceFrom(buf, "bob");
    await new Promise((r) => setTimeout(r, 9000));
    return { sent: (dmThreads["bob"] || []).some((m) => m.local), lines: Array.from(document.querySelectorAll("#log p")).map((p) => p.textContent).slice(-3) };
  });
  await bob.page.waitForFunction(() => (window.dmThreads["alice"] || []).some((m) => m.voice), null, { timeout: 10000 }).catch(() => {});
  out.bob_voice = await bob.page.evaluate(() => (window.dmThreads["alice"] || []).some((m) => m.voice));
  // The safety code, the same on both sides, in the thread's status
  const status = (p) => p.evaluate(() => [document.getElementById("e2es").dataset.kind, document.getElementById("e2es").textContent]);
  await alice.page.evaluate(() => openDM("bob"));
  await alice.page.waitForTimeout(1500);
  out.status_alice = await status(alice.page);
  out.status_bob = await status(bob.page);
  // bob leaves; the Stump restarts (its keys are in memory: gone)
  await bob.page.close();
  console.log("RESTART");
  await new Promise((ok) => process.stdin.once("data", ok));
  await alice.page.waitForTimeout(5000);           // alice's polls find the Stump again and give her key
  await alice.page.fill("#in", "/nick alice");     // a restart gives guests new names (as before)
  await alice.page.press("#in", "Enter");
  await alice.page.waitForTimeout(1500);
  out.alice_key_back = await alice.page.evaluate(async () => (await fetch("/rrc/key?nick=alice")).ok);
  await alice.page.evaluate(() => openDM("bob"));
  await alice.page.waitForFunction(() => document.getElementById("e2es").dataset.kind === "wait", null, { timeout: 10000 }).catch(() => {});
  out.status_waiting = await status(alice.page);
  await alice.page.fill("#in", "back soon? the cake is ready");
  await alice.page.press("#in", "Enter");
  await alice.page.waitForTimeout(1000);
  out.alice_held_lines = await alice.page.evaluate(() => Array.from(document.querySelectorAll("#log p")).map((e) => e.textContent).slice(-2));
  out.held_on_stump = await alice.page.evaluate(async () => (await fetch("/rrc/key?nick=bob")).status);
  // Said on the message itself: still there after leaving the thread; its time is alice's clock's (1.0.0-beta.149)
  const mark = () => alice.page.evaluate(() => { const p = Array.from(document.querySelectorAll("#log p.dm")).pop(); return p ? [p.textContent, (p.querySelector(".t") || {}).textContent, !!p.querySelector(".held")] : null; });
  out.mark = await mark();
  out.clock = await alice.page.evaluate(() => { const d = new Date(), h = (x) => ("0" + x).slice(-2); return [h(d.getHours()) + ":" + h(d.getMinutes()), h(new Date(d - 60000).getHours()) + ":" + h(new Date(d - 60000).getMinutes())]; });
  await alice.page.waitForTimeout(3000);
  await alice.page.evaluate(() => { const real = Date.now; Date.now = () => real() + 185000; openDM("nobody"); openDM("bob"); });
  out.mark_later = await mark();
  await alice.page.reload();
  await alice.page.waitForFunction(() => (window.dmThreads["bob"] || []).some((m) => m.secure), null, { timeout: 20000 }).catch(() => {});
  await alice.page.evaluate(() => openDM("bob"));
  out.mark_reload = await mark();
  // bob is back, in the same browser
  const bob2 = await bob.ctx.newPage();
  bob2.on("pageerror", (e) => { out.errors = (out.errors || []).concat("bob2: " + e.message); });
  await bob2.goto(URL + "/rrc");
  await bob2.fill("#in", "/nick bob");
  await bob2.press("#in", "Enter");
  await bob2.waitForFunction(() => Object.values(window.dmThreads).some((t) => t.some((m) => m.secure)), null, { timeout: 20000 }).catch(() => {});
  out.bob_after = await bob2.evaluate(() => Object.keys(window.dmThreads).map((k) => dmThreads[k].map((m) => ({ from: k, body: m.body, secure: !!m.secure }))).flat());
  await alice.page.waitForFunction(() => document.getElementById("e2es").dataset.kind === "ok", null, { timeout: 10000 }).catch(() => {});
  out.status_after = await status(alice.page);
  await alice.page.waitForFunction(() => !document.querySelector("#log .held"), null, { timeout: 10000 }).catch(() => {});
  out.mark_after = await mark();
  // Here, away, gone (1.0.0-beta.151, claude/design-presence.md)
  const list = () => alice.page.evaluate(() => Array.from(document.querySelectorAll("#user-section .dm-entry, #dm-section .dm-entry")).map((e) => e.textContent));
  const line = () => alice.page.evaluate(() => document.getElementById("e2es").textContent);
  await carol.page.fill("#in", "/nick carol"); await carol.page.press("#in", "Enter");      // (the Stump restarted: names start again)
  await carol.page.waitForTimeout(1500);
  await carol.page.fill("#in", "/join salon"); await carol.page.press("#in", "Enter");
  await alice.page.waitForTimeout(6000);
  out.list_here = await list();
  await carol.page.reload();
  await alice.page.waitForTimeout(36000);
  out.list_refreshed = await list();
  // Off the screen (a locked phone), then back: what the page tells the Stump (1.0.0-beta.152)
  const asked = [];
  carol.page.on("request", (r) => { if (r.url().includes("/rrc/poll")) asked.push(r.url().includes("hid=1")); });
  const show = (hidden) => carol.page.evaluate((h) => {
    Object.defineProperty(document, "hidden", { configurable: true, get: () => h });
    document.dispatchEvent(new Event("visibilitychange"));
  }, hidden);
  await carol.page.waitForTimeout(5000); out.asked_seen = asked.splice(0);
  await show(true); await carol.page.waitForTimeout(5000); out.asked_hidden = asked.splice(0);
  await show(false); await carol.page.waitForTimeout(1000); out.asked_back = asked.splice(0);
  // (carol's requests go through the test's own hands for e2e.js: Playwright 1.56, GitHub's, then
  // loses what a page sends as it closes -- hers alone, both runs of 25 Dec. No longer from here.)
  await carol.ctx.unroute("**/e2e.js");
  await carol.page.goto("about:blank"); await bob2.goto("about:blank");
  await alice.page.waitForTimeout(6000);
  out.list_away = await list(); out.line_away = await line();
  await alice.page.fill("#in", "are you there?"); await alice.page.press("#in", "Enter");
  await alice.page.waitForTimeout(4000);
  out.mark_away = await mark();
  await alice.page.waitForTimeout(34000);
  out.list_gone = await list(); out.line_gone = await line(); out.kind_gone = (await status(alice.page))[0];
  await bob2.goto(URL + "/rrc");
  await bob2.waitForFunction(() => (window.dmThreads.alice || []).some((m) => m.body === "are you there?"), null, { timeout: 20000 }).catch(() => {});
  await alice.page.waitForTimeout(5000);
  out.back = [await bob2.evaluate(() => nick), await bob2.evaluate(() => (window.dmThreads.alice || []).some((m) => m.body === "are you there?" && m.secure)), await mark(), await line()];
  console.log("OUT" + JSON.stringify(out));
  await browser.close();
  process.exit(0);
})().catch((e) => { console.log("OUT" + JSON.stringify({ crash: e.stack })); process.exit(0); });
""")
    nodep = subprocess.Popen(["node", script, url], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, cwd=os.path.join(ROOT, "tests", "arborist"))
    lines = []
    for l in nodep.stdout:
        lines.append(l)
        if l.strip() == "RESTART":
            stop(stump)
            stump = start()
            nodep.stdin.write("go\n")
            nodep.stdin.flush()
    nodep.wait(timeout=60)
    line = [l for l in lines if l.startswith("OUT")]
    out = json.loads(line[-1][3:]) if line else {"crash": "".join(lines)[-3000:]}
    check("the browsers ran", "crash" not in out and not out.get("errors"), out.get("crash") or out.get("errors"))
    check("a busy Stump (503 twice for e2e.js): alice's browser asked again and seals all the same",
          out.get("busy", {}).get("e2e.js") == 2 and out.get("alice_me") is True, (out.get("busy"), out.get("alice_me")))
    check("bob's browser gave the Stump its public key (128 hex) and LXMF address",
          out.get("keys") and len(out["keys"]["pub"]) == 128 and len(out["keys"]["addr"]) == 32, out.get("keys"))
    th = out.get("alice_threads") or {}
    check("alice sees her DM to bob marked secure (in her words), to carol not secure",
          any(m["secure"] and m["body"] == "the cake is in the oven" for m in th.get("bob", []))
          and any(not m["secure"] and m["body"] == "the cake is in the fridge" for m in th.get("carol", []))
          and out.get("marks") == 0, (th, out.get("marks")))
    check("bob's browser opened it: the text, secure", any(m["secure"] and m["body"] == "the cake is in the oven"
                                                       for m in out.get("bob_thread", [])), out.get("bob_thread"))
    check("... the Stump only ever held it sealed", out.get("stump_holds") and all(b.startswith("e2e1:") and "oven" not in b
                                                                                for b in out["stump_holds"]), out.get("stump_holds"))
    check("carol (her browser can't seal): the DM unsealed, readable, marked not secure",
          any(m["body"] == "the cake is in the fridge" and not m["secure"] for m in out.get("carol_thread", []))
          and out.get("carol_status", [""])[0] == "no", (out.get("carol_thread"), out.get("carol_status")))
    check("a voice note with the engine busy once (opus.js, opus.wasm): sent, no 'connection problem'",
          out.get("busy", {}).get("opus.js") == 1 and out.get("busy", {}).get("opus.wasm") == 1
          and (out.get("voice") or {}).get("sent") and not any("connection" in l for l in out["voice"]["lines"]),
          (out.get("busy"), out.get("voice")))
    check("... and bob gets it", out.get("bob_voice") is True)
    import re
    codes = [re.findall(r"\d{4} \d{4} \d{4} \d{4}", (out.get(k) or ["", ""])[1]) for k in ("status_alice", "status_bob")]
    check("the thread's status: 🔒 and the code, the same on both sides",
          (out.get("status_alice") or [""])[0] == "ok" and (out.get("status_bob") or [""])[0] == "ok"
          and codes[0] and codes[0] == codes[1], (out.get("status_alice"), out.get("status_bob")))
    check("after the Stump restarted, alice's browser gave its key again by itself", out.get("alice_key_back") is True)
    check("bob gone: alice's thread says ⏳ waiting for his key", (out.get("status_waiting") or [""])[0] == "wait"
          and "bob" in out["status_waiting"][1], out.get("status_waiting"))
    check("... her DM is sealed with the key she remembers and kept (in memory: propagation is off)",
          any("⏳" in l and "bob" in l for l in out.get("alice_held_lines", [])), out.get("alice_held_lines"))
    mark, later, again, after = [out.get(k) or ["", "", None] for k in ("mark", "mark_later", "mark_reload", "mark_after")]
    check("... the ⏳ is on the message, which has a time: alice's own clock", mark[2] is True and "cake is ready" in mark[0]
          and mark[1] in out.get("clock", []), (mark, out.get("clock")))
    check("... three minutes later, the thread left and opened again: the ⏳ still there, the same time", later[2] is True and later[1] == mark[1], (mark, later))
    check("... and after a refresh", again[2] is True and "cake is ready" in again[0] and again[1] in out.get("clock", []), again)
    check("... delivered: the ⏳ goes by itself, the thread left open", after[2] is False and "cake is ready" in after[0] and after[1] == again[1], after)
    check("bob back in the same browser: it arrives from alice, opened, secure",
          any(m["secure"] and m["from"] == "alice" and m["body"] == "back soon? the cake is ready" for m in out.get("bob_after", [])), out.get("bob_after"))
    MOON = "\U0001F319"
    check("carol, in another room: in alice's list, with her room", "carol #salon" in out.get("list_here", []), out.get("list_here"))
    check("... after a refresh too", "carol #salon" in out.get("list_refreshed", []), out.get("list_refreshed"))
    check("a page off the screen says so as it goes on asking, and says at once it's back",
          out.get("asked_seen") and not any(out["asked_seen"]) and out.get("asked_hidden") and out["asked_hidden"][-1] is True
          and out.get("asked_back") and out["asked_back"][-1] is False, [out.get(k) for k in ("asked_seen", "asked_hidden", "asked_back")])
    check("their pages closed: away at once, still listed", MOON + " carol #salon" in out.get("list_away", []) and MOON + " bob" in out.get("list_away", []), out.get("list_away"))
    check("... the padlock stays, with the moon", "\U0001F512" in out.get("line_away", "") and MOON in out.get("line_away", ""), out.get("line_away"))
    check("... a DM to bob says it waits", (out.get("mark_away") or ["", "", None])[2] is True and "are you there?" in out["mark_away"][0], out.get("mark_away"))
    check("half a minute later: gone, carol off the list, bob's thread kept with its padlock", not [x for x in out.get("list_gone", []) if "carol" in x or MOON in x]
          and "bob" in out.get("list_gone", []) and out.get("kind_gone") == "ok" and MOON not in out.get("line_gone", ""), (out.get("list_gone"), out.get("line_gone")))
    back = out.get("back") or ["", False, ["", "", None], ""]
    check("bob comes back: his name, the DM, the ⏳ gone", back[0] == "bob" and back[1] is True and back[2][2] is False and "\U0001F512" in back[3], back)
    check("... and alice's thread goes back to 🔒 by itself", (out.get("status_after") or [""])[0] == "ok", out.get("status_after"))
finally:
    stop(stump)
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
