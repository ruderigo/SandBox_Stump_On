"""Sealed DMs between a browser and an app on LoRa (1.0.0-beta.156, E5).

A computer Stump, a real browser (alice), and an LXMF app (Odile) reached
over a UDP link standing in for the radio. What alice writes reaches the app
as an ordinary LXMF message from her own address, its signature good; a long
one in pieces; the app's answer to that address opens on her page, in
Odile's thread, and the app gets its proof once it did. The Stump holds
nothing it can read. Then the same with the app on another Stump's radio,
alice's Stump having none. Needs node and Playwright's Chromium (skipped without)."""
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request
import stumplog

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import builtins
builtins.input = lambda *a: ""
import provisioner as P

PORT = 8157
UDP = 5261
FAIL = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:900]), flush=True)
    if not cond:
        FAIL.append(name)


try:
    subprocess.run(["node", "-e", "require('playwright').chromium"], check=True, capture_output=True, timeout=60,
                   cwd=os.path.join(ROOT, "tests", "arborist"))
except Exception:
    print("SKIP (no node or Playwright here)")
    print("FAILURES []")            # what tests/run.py reads as passed
    sys.exit(0)

work = tempfile.mkdtemp(prefix="stump-lorasealed-")


def folder_for(name):
    f = os.path.join(work, name)
    os.makedirs(f)
    P._pc_copy_firmware(P.STUMP_APP_DIR, f)
    return f


def stump_at(ip, port, name, air=None, parent=None, chain=False):
    """A computer Stump; air: the UDP port standing in for its radio."""
    f = folder_for(name)
    cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
    cfg += P._pc_config_block(dict({"pc_hotspot_name": name, "pc_heltec": "none"}, **(
        {"chain": dict({"enabled": True}, **({"parent_ip": parent} if parent else {}))} if chain else {})))
    cfg += "\nNODE_NAME = %r\nDOOR_KNOCK = False\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = %r\n" % (name, port, ip)
    if chain:
        cfg += "CHAIN_ENABLED = True\nCHAIN_UPLINK_SSID = %r\nCHAIN_SECRET = 'radio-secret'\n" % ("(home)" if parent else "")
    if air:
        cfg += ("CONFIG['interfaces'] = [{'type': 'UDPInterface', 'name': 'air', 'enabled': True, 'listen_ip': '127.0.0.1', "
                "'listen_port': %d, 'forward_ip': '127.0.0.1', 'forward_port': %d}]\n" % (air, air + 1))
    cfg += '\nVOICE_LORA = "codec2"\n'              # (off unless an admin turns it on: 1.0.0-beta.161)
    open(os.path.join(f, "config.py"), "w", encoding="utf-8").write(cfg)
    p = stumplog.Popen([sys.executable, "-u", "stump_pc.py"], cwd=f, stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            info = json.loads(urllib.request.urlopen("http://%s:%d/node.json" % (ip, port), timeout=3).read())
            if info.get("lxmf"):
                return p, info["lxmf"]
        except Exception:
            pass
        time.sleep(1)
    return p, None


JS = r"""
const { chromium } = require("playwright");
const SITE = process.argv[2], WHO = process.argv[3];
(async () => {
  const out = { errors: [] };
  const browser = await chromium.launch();
  const ctx = await browser.newContext();
  await ctx.addCookies([{ name: "stump_in", value: "1", url: SITE }]);
  const p = await ctx.newPage();
  p.on("pageerror", (e) => out.errors.push(e.message));
  const go = () => new Promise((ok) => process.stdin.once("data", ok));
  await p.goto(SITE + "/rrc");
  await p.fill("#in", "/nick alice");
  await p.press("#in", "Enter");
  await p.waitForFunction(() => window.ME, null, { timeout: 30000 }).catch(() => {});
  await p.waitForTimeout(3000);
  out.me = await p.evaluate(() => E2E.hex(ME.address));
  console.log("ALICE " + out.me);
  await go();                                              // the app has announced itself
  await p.waitForFunction((w) => window.lastUsers.includes(w), WHO, { timeout: 150000 }).catch(() => {});
  await p.evaluate((w) => openDM(w), WHO);
  const status = () => p.evaluate(() => [document.getElementById("e2es").dataset.kind, document.getElementById("e2es").textContent]);
  await p.waitForFunction(() => document.getElementById("e2es").dataset.kind === "ok", null, { timeout: 15000 }).catch(() => {});
  out.status = await status();
  const thread = () => p.evaluate((w) => (dmThreads[w] || []).map((m) => [m.nick, m.body, !!m.secure]), WHO);
  const say = async (t) => { await p.fill("#in", t); await p.press("#in", "Enter"); };
  await say("Salut Odile, on se voit au parc ?");
  await p.waitForTimeout(1200);
  out.mark = await p.evaluate(() => { const e = document.querySelector("#log .held"); return e && e.textContent; });
  await p.waitForFunction(() => !document.querySelector("#log .held"), null, { timeout: 30000 }).catch(() => {});
  out.mark_after = await p.evaluate(() => !!document.querySelector("#log .held"));
  // 400 characters, some of them two bytes: in pieces
  out.long = ("Le sentier monte derrière la forêt, là où les bûches sèchent été comme hiver. ".repeat(6)).slice(0, 399).trim();
  await say(out.long);
  await p.waitForTimeout(12000);
  out.sent = await thread();
  console.log("SENT");
  await go();                                              // the app answers to alice's address
  await p.waitForFunction((w) => (dmThreads[w] || []).filter((m) => m.nick === w).length > 1, WHO, { timeout: 30000 }).catch(() => {});
  await p.waitForTimeout(1500);
  // A 5 s voice note to the app: Codec 2, sealed, in pieces; and hers, in two
  await p.evaluate((w) => {
    const sr = 16000, n = sr * 5, buf = new ArrayBuffer(44 + n * 2), d = new DataView(buf);
    const s = (o, t) => { for (let i = 0; i < t.length; i++) d.setUint8(o + i, t.charCodeAt(i)); };
    s(0, "RIFF"); d.setUint32(4, 36 + n * 2, true); s(8, "WAVEfmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
    d.setUint32(24, sr, true); d.setUint32(28, sr * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); s(36, "data"); d.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) d.setInt16(44 + i * 2, Math.sin(i / 5) * 8000, true);
    sendVoiceFrom(buf, w);
  }, WHO);
  await p.waitForFunction((w) => (dmThreads[w] || []).some((m) => m.local), WHO, { timeout: 30000 }).catch(() => {});
  out.note_mark = await p.evaluate(() => { const e = document.querySelector("#log .held"); return e && e.textContent; });
  await p.waitForTimeout(12000);
  out.note_mark_after = await p.evaluate(() => !!document.querySelector("#log .held"));
  out.note = await p.evaluate((w) => (dmThreads[w] || []).filter((m) => m.local).map((m) => [m.nick, m.body, m.local.mode, m.local.bits.length, E2E.hex(m.local.bits), !!m.secure]), WHO);
  console.log("NOTE");
  await go();
  out.theirs = await p.evaluate((w) => (dmThreads[w] || []).filter((m) => m.local && m.nick === w).map((m) => [m.body, m.local.bits.length, !!m.secure]), WHO);
  out.log = await p.evaluate(() => Array.from(document.querySelectorAll("#log p")).map((e) => e.textContent));
  out.thread = await thread();
  out.names = await p.evaluate(() => Object.keys(dmThreads));
  out.holds = await p.evaluate(async () => (await (await fetch("/rrc/poll?room=main&since=0")).json()).dms.map((m) => [m.nick, m.to || "", m.body.slice(0, 5)]));
  // Her address's stamp, made in the background, kept, announced (1.0.0-beta.159)
  await p.waitForFunction(() => !!localStorage.getItem("e2e-stamp:" + E2E.hex(ME.address)), null, { timeout: 300000 }).catch(() => {});
  out.stamp = await p.evaluate(async () => [(localStorage.getItem("e2e-stamp:" + E2E.hex(ME.address)) || "").length, E2E.unhex(await E2E.announce(ME, "alice")).length,
    (await fetchRetry("/rrc/key", { method: "POST", body: E2E.hex(ME.pub) + " " + await E2E.prove(ME, (await (await fetch("/rrc/key?me=1")).json()).challenge) + " " + await E2E.announce(ME, "alice") })).status]);
  await p.reload();
  await p.waitForFunction((w) => (window.dmThreads && dmThreads[w] || []).length > 5, WHO, { timeout: 20000 }).catch(() => {});
  await p.waitForTimeout(1500);
  out.reloaded = await thread();
  // The note she sent, from her own sealed copy: opened when played
  out.copy = await p.evaluate(async (w) => {
    const m = (dmThreads[w] || []).find((m) => m.voice && m.to);
    return m ? [m.voice.sealed, (await openNote(m)).bits.length, m.body] : null;
  }, WHO).catch((e) => String(e));
  console.log("RESULT " + JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.log("RESULT " + JSON.stringify({ crash: String(e) })); process.exit(0); });
"""

procs = []


def scenario(url, where):
    who = "Odile"
    print("== " + where, flush=True)
    app_dir = folder_for("app-" + where)
    shutil.copy(os.path.join(HERE, "lxmf_app.py"), app_dir)
    app = subprocess.Popen([sys.executable, "-u", "lxmf_app.py", app_dir, "Odile", "127.0.0.1", str(UDP + 1), "127.0.0.1", str(UDP)],
                           cwd=app_dir, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    got = []
    threading.Thread(target=lambda: [got.append(l.strip()) for l in app.stdout], daemon=True).start()

    def tell(c):
        app.stdin.write(c + "\n")
        app.stdin.flush()

    def lines(prefix):
        return [l for l in got if l.startswith(prefix)]

    def until(prefix, n, secs):
        end = time.time() + secs
        while time.time() < end and len(lines(prefix)) < n:
            time.sleep(0.3)
        return lines(prefix)

    until("ME ", 1, 40)
    js = subprocess.Popen(["node", "-e", JS.replace("process.argv[2]", "process.argv[1]").replace("process.argv[3]", "process.argv[2]"), url, who],
                          cwd=os.path.join(ROOT, "tests", "arborist"), text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out, alice, first = {}, "", []
    guard = threading.Timer(600, js.kill)
    guard.daemon = True                  # (it must not keep the test running once it's over)
    guard.start()
    for l in js.stdout:
        if l.startswith("ALICE "):
            alice = l.split()[1]
            tell("announce")
            time.sleep(3)
            js.stdin.write("go\n"), js.stdin.flush()
        elif l.startswith("SENT"):
            first = [json.loads(x[3:]) for x in lines("IN ")]
            for t in ("Oui, à midi !", "Apporte le café."):
                tell("write %s %s" % (alice, json.dumps(t)))
                time.sleep(4)
            js.stdin.write("go\n"), js.stdin.flush()
        elif l.startswith("NOTE"):
            tell("voice " + alice)
            time.sleep(9)
            js.stdin.write("go\n"), js.stdin.flush()
        elif l.startswith("RESULT "):
            out = json.loads(l[7:])
            break                        # (node waits on its stdin: it never ends by itself)
        elif "rror" in l:
            print(l.rstrip()[:300])
    check("the pages ran, no error", out and not out.get("crash") and not out.get("errors"), out)
    check("alice's thread with the app on LoRa: 🔒 and the code", (out.get("status") or [""])[0] == "ok", out.get("status"))
    check("... her message marked as sent by radio, no receipt yet", "radio" in (out.get("mark") or ""), out.get("mark"))
    check("... then the app's proof: no mark any more", out.get("mark_after") is False, out)
    check("the app got it from her own address, signature good, not from the Stump", first[:1] == [
        {"from": alice, "text": "Salut Odile, on se voit au parc ?", "ok": True}], (alice, got))
    check("400 characters: two pieces, in order, nothing lost", len(first) == 3 and all(x["from"] == alice and x["ok"] for x in first)
          and " ".join(x["text"] for x in first[1:]) == out.get("long"), (first, out.get("long")))
    check("... shown as two on her page", [m[1] for m in out.get("sent") or []] == [x["text"] for x in first], out.get("sent"))
    theirs = [m for m in out.get("thread") or [] if m[0] == who]
    check("the app's answers open on her page, in Odile's thread, sealed", theirs == [
        [who, "Oui, à midi !", True], [who, "Apporte le café.", True], [who, "♪ 2.0 s", True]] and out.get("names") == [who], (out.get("thread"), out.get("names")))
    check("... and the app is told they were opened", len(until("DELIVERED ", 2, 10)) == 2, got)
    check("the Stump holds them sealed only", out.get("holds") and all(x[2] == "e2e1:" or x[2] == "♪ 5.0" for x in out["holds"]), out.get("holds"))
    v, note = [json.loads(x[6:]) for x in lines("VOICE ")], (out.get("note") or [[0] * 6])[0]
    check("alice's voice note reaches the app in Codec 2 pieces, from her, signed", v and note[2] == 9 and all(x["from"] == alice and x["ok"] and x["audio"][0] == 9 for x in v)
          and len(v) == v[0]["of"][2] and note[5] is True, (v, note))
    check("... numbered, and whole once put together", "".join(x["audio"][1] for x in sorted(v, key=lambda x: x["of"][1])) == note[4], (len(v), note[3]))
    check("her page made its announce's stamp and kept it", (out.get("stamp") or [0])[0] == 28 and out["stamp"][2] == 200, out.get("stamp"))
    if where == "here":
        check("... said as sent by radio until every piece is there", "radio" in (out.get("note_mark") or "") and out.get("note_mark_after") is False, (out.get("note_mark"), out.get("note_mark_after")))
    check("the app's own note, in two pieces: one on her page, with its sound", out.get("theirs") == [["♪ 2.0 s", 300, True]], (out.get("theirs"), out.get("log")))
    check("... and hers comes back after a refresh, sealed, and plays", out.get("copy") == [True, note[3], "♪ 5.0 s"], out.get("copy"))
    check("after a refresh: the same thread, once each", sorted(map(str, out.get("reloaded") or [])) == sorted(map(str, out.get("thread") or [])), (out.get("reloaded"), out.get("thread")))
    if FAIL:
        print("APP:", *got[-30:], sep="\n  ")
    for x in (js, app):
        x.kill()


try:
    s1, _ = stump_at("127.0.0.1", PORT, "Lorapc", air=UDP)
    procs.append(s1)
    scenario("http://127.0.0.1:%d" % PORT, "here")
    s1.kill()
    s1.wait()
    if sys.platform.startswith("linux"):             # (two loopback addresses)
        time.sleep(1)
        procs.append(stump_at("127.0.24.5", PORT + 1, "Wifipc", chain=True)[0])
        s2, _ = stump_at("127.0.24.6", PORT + 2, "Radiopc", air=UDP, parent="127.0.24.5", chain=True)
        procs.append(s2)
        scenario("http://127.0.24.5:%d" % (PORT + 1), "across")
finally:
    for x in procs:
        x.kill()
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL)
