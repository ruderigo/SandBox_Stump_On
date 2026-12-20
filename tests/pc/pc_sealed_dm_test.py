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
cfg += "\nNODE_NAME = 'Sealpc'\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = '127.0.0.1'\n" % PORT
open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)
stump = stumplog.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stderr=subprocess.STDOUT, text=True)
try:
    url = "http://127.0.0.1:%d" % PORT
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            urllib.request.urlopen(url + "/rrc/poll", timeout=3).read()
            break
        except Exception:
            time.sleep(1)
    script = os.path.join(work, "browsers.js")
    open(script, "w").write(r"""
const { chromium } = require("playwright");
const URL = process.argv[2];
(async () => {
  const out = {};
  const browser = await chromium.launch();
  async function visitor(name, noSeal) {
    const ctx = await browser.newContext();
    if (noSeal) await ctx.route("**/e2e.js", (r) => r.fulfill({ status: 404, body: "" }));
    const page = await ctx.newPage();
    page.on("pageerror", (e) => { out.errors = (out.errors || []).concat(name + ": " + e.message); });
    await page.goto(URL + "/rrc");
    await page.fill("#in", "/nick " + name);
    await page.press("#in", "Enter");
    await page.waitForTimeout(800);
    return { ctx, page };
  }
  const alice = await visitor("alice"), bob = await visitor("bob"), carol = await visitor("carol", true);
  for (const v of [alice, bob]) await v.page.waitForFunction(() => window.ME !== null && window.ME !== undefined, null, { timeout: 20000 });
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
  out.alice_marks = await alice.page.evaluate(() => { openDM("bob"); return Array.from(document.querySelectorAll("#log .e2e")).map((e) => e.className); });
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
  out.carol_marks = await carol.page.evaluate(() => Array.from(document.querySelectorAll("#log .e2e")).map((e) => e.className));
  // The safety code, the same on both sides
  await alice.page.evaluate(() => openDM("bob"));
  await alice.page.waitForTimeout(1500);
  const codeOf = (p) => p.evaluate(() => (Array.from(document.querySelectorAll("#log p")).map((e) => e.textContent).find((t) => /\d{4} \d{4} \d{4} \d{4}/.test(t)) || "").replace(/^.*?(\d{4} \d{4} \d{4} \d{4}).*$/, "$1"));
  out.code_alice = await codeOf(alice.page);
  out.code_bob = await codeOf(bob.page);
  console.log("OUT" + JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.log("OUT" + JSON.stringify({ crash: e.stack })); process.exit(0); });
""")
    r = subprocess.run(["node", script, url], capture_output=True, text=True, timeout=180,
                       cwd=os.path.join(ROOT, "tests", "arborist"))
    line = [l for l in r.stdout.splitlines() if l.startswith("OUT")]
    out = json.loads(line[-1][3:]) if line else {"crash": r.stdout[-2000:] + r.stderr[-2000:]}
    check("the browsers ran", "crash" not in out and not out.get("errors"), out.get("crash") or out.get("errors"))
    check("bob's browser gave the Stump its public key (128 hex) and LXMF address",
          out.get("keys") and len(out["keys"]["pub"]) == 128 and len(out["keys"]["addr"]) == 32, out.get("keys"))
    th = out.get("alice_threads") or {}
    check("alice sees her DM to bob marked secure (in her words), to carol not secure",
          any(m["secure"] and m["body"] == "the cake is in the oven" for m in th.get("bob", []))
          and any(not m["secure"] and m["body"] == "the cake is in the fridge" for m in th.get("carol", []))
          and out.get("alice_marks") == ["e2e ok"], (th, out.get("alice_marks")))
    check("bob's browser opened it: the text, secure", any(m["secure"] and m["body"] == "the cake is in the oven"
                                                       for m in out.get("bob_thread", [])), out.get("bob_thread"))
    check("... the Stump only ever held it sealed", out.get("stump_holds") and all(b.startswith("e2e1:") and "oven" not in b
                                                                                for b in out["stump_holds"]), out.get("stump_holds"))
    check("carol (her browser can't seal): the DM unsealed, readable, marked not secure",
          any(m["body"] == "the cake is in the fridge" and not m["secure"] for m in out.get("carol_thread", []))
          and out.get("carol_marks") and all("no" in c for c in out["carol_marks"]), (out.get("carol_thread"), out.get("carol_marks")))
    check("the safety code: shown to both, the same", out.get("code_alice") and out.get("code_alice") == out.get("code_bob")
          and len(out["code_alice"]) == 19, (out.get("code_alice"), out.get("code_bob")))
finally:
    stump.terminate()
    try:
        stump.communicate(timeout=10)
    except Exception:
        pass
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
