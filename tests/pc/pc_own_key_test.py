"""Your own key in and out, in real browsers (1.0.0-beta.165; Rodrigo, 22 and
30 Dec; Part B of the E4 design).

A computer Stump serving HTTPS on 443, and Chromium visitors. Lune registers;
"Log out" first offers her key; the wrong password doesn't open it, hers does.
She takes it as a file (the bare 64 bytes), as text (Sideband's Base32), as a
QR code, and on paper: each size prints one page of that size, with nothing
else of the page on it. Back in other browsers with the file, the text or the
camera (Chromium on Linux has no QR reader: the test's own stands in for it),
she's the same identity, as a guest or as a new profile. Leaving takes the key
out of the browser: the next guest there is someone else. The key never goes
to the Stump. Needs what pc_portal needs."""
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
HTTP_PORT = 8165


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

work = tempfile.mkdtemp(prefix="stump-ownkey-")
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
PW = "lune-moon-41"
try:
    t0, text = time.time(), ""
    while time.time() - t0 < 60 and "HTTPS on 443" not in text:
        time.sleep(1)
        text = open(logp, encoding="utf-8", errors="replace").read()
    check("the Stump serves HTTPS", "HTTPS on 443" in text, text[-800:])
    script = os.path.join(work, "browsers.js")
    open(script, "w").write(r"""
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const [S, PW, WORK] = process.argv.slice(2), WORDS = JSON.parse(process.argv[5]);
(async () => {
  const out = { errors: [], sent: [], pages: {} };
  const browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] });
  async function open(name, init) {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true, acceptDownloads: true, locale: "en-US", permissions: ["clipboard-read", "clipboard-write", "camera"] });
    if (init) await ctx.addInitScript(init);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => out.errors.push(name + ": " + e.message));
    page.on("request", (r) => { const d = r.postData(); if (d) out.sent.push(d); out.sent.push(r.url()); });
    await page.goto(S + "/lang?set=en&next=/rrc");
    return { ctx, page };
  }
  const meOf = (p) => p.waitForFunction(() => window.ME, null, { timeout: 30000 }).then(() => p.evaluate(() => [E2E.hex(ME.pub), !!ME.own, window.nick])).catch(() => null);
  const said = (p, id, was) => p.waitForFunction(([i, w]) => { const t = document.getElementById(i).textContent; return t.length > 3 && t.indexOf("\u2026") < 0 && t !== w; }, [id, was || ""], { timeout: 30000 })
    .then(() => p.textContent("#" + id)).catch(() => null);
  const a = (await open("a")).page;
  await a.waitForSelector("#own:not([hidden])");
  await a.fill("#register input[name=nick]", "Lune"); await a.fill("#register input[name=pw]", PW); await a.fill("#register input[name=pw2]", PW);
  await a.click("#register button"); await a.waitForSelector("#log", { timeout: 30000 });
  out.a = await meOf(a);
  await a.goto(S + "/profile");
  await a.click("#logoutf button"); await a.waitForTimeout(500);
  out.asked = await a.evaluate(() => ({ still: location.pathname, open: document.getElementById("take").open, out: !document.getElementById("outgo").hidden, tools: !document.getElementById("keytools").hidden }));
  await a.fill("#takef input", "not-her-password"); await a.click("#takef button");
  out.wrong = [await said(a, "tsay"), await a.evaluate(() => !document.getElementById("keytools").hidden)];
  await a.fill("#takef input", PW); await a.click("#takef button"); await a.waitForSelector("#keytools:not([hidden])", { timeout: 30000 });
  const [dl] = await Promise.all([a.waitForEvent("download"), a.click("#kfile")]);
  const keyfile = path.join(WORK, "k.identity"); await dl.saveAs(keyfile);
  out.file = [dl.suggestedFilename(), fs.readFileSync(keyfile).toString("hex")];
  await a.click("#kcopy"); await a.waitForTimeout(300);
  out.text = await a.evaluate(() => navigator.clipboard.readText());
  await a.click("#kshow");
  out.qr = await a.evaluate((t) => { const p = document.querySelector("#kqr svg"); return !!p && p.outerHTML.indexOf(new DOMParser().parseFromString(KEY.svg(t), "image/svg+xml").querySelectorAll("path")[1].getAttribute("d")) > 0; }, out.text);
  await a.evaluate(() => { window.print = () => { window.printed = (window.printed || 0) + 1; }; });
  for (const z of await a.$$eval("#ksize option", (o) => o.map((x) => x.value))) {
    await a.selectOption("#ksize", z); await a.click("#kprint");
    const pdf = await a.pdf({ preferCSSPageSize: true });
    fs.writeFileSync(path.join(WORK, z + ".pdf"), pdf);
    const t = pdf.toString("latin1");
    out.pages[z] = [(t.match(/\/Type\s*\/Page\b(?!s)/g) || []).length, (t.match(/\/MediaBox\s*\[([^\]]*)\]/) || [])[1]];
    await a.emulateMedia({ media: "print" });
    out.pages[z].push(await a.evaluate(() => { const s = document.getElementById("keysheet");
      return [[...document.body.children].filter((e) => e !== s && getComputedStyle(e).display !== "none").length, s.innerText,
        [...s.querySelectorAll("section")].map((p) => [p.className, p.querySelectorAll("svg path")[1].getAttribute("d")])]; }));
    await a.emulateMedia({ media: null });
  }
  // The other languages' words, longer, under the longest name: still one page.
  out.fits = [];
  for (const l of Object.keys(WORDS)) for (const z of Object.keys(out.pages)) {
    await a.evaluate(([z, t, T]) => KEY.print(z, { nick: "WWMMWWMMWWMMWWMM", address: "a".repeat(32), pub: "b".repeat(128) }, t, T), [z, out.text, WORDS[l]]);
    const n = ((await a.pdf({ preferCSSPageSize: true })).toString("latin1").match(/\/Type\s*\/Page\b(?!s)/g) || []).length;
    if (n !== (z[0] === "l" && z !== "letter" ? 2 : 1)) out.fits.push([l, z, n]);
  }
  // What each code should be: the key, and her address's links.
  out.codes = await a.evaluate(async (t) => { const d = (x) => KEY.svg(x).split(" d='")[2].split("'")[0], id = await E2E.fromRaw(KEY.fromText(t)),
    h = E2E.hex(id.address), p = E2E.hex(id.pub); return { id: d(t), ad: d("lxma://" + h + ":" + p), small: d("lxmf://" + h) }; }, out.text);
  out.printed = await a.evaluate(() => { dispatchEvent(new Event("afterprint")); return [window.printed, document.querySelectorAll("#keysheet").length, getComputedStyle(document.getElementById("keysheet")).display]; });
  await a.click("#outgo"); await a.waitForLoadState();
  await a.goto(S + "/rrc"); out.a_out = await a.evaluate(() => !!document.getElementById("register"));
  // Back with the file, as a guest with a nick.
  const b = (await open("b")).page;
  await b.click("#own summary");
  await b.setInputFiles("#ownf input[name=file]", { name: "x.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  out.notkey = [await said(b, "osay"), await b.isVisible("#ownok")];
  await b.setInputFiles("#ownf input[name=file]", keyfile);
  out.ready = await said(b, "osay", out.notkey[0]);
  await b.fill("#ownf input[name=nick]", "Wren"); await b.click("#ownok button"); await b.waitForSelector("#log", { timeout: 30000 });
  await b.waitForTimeout(3000);
  out.b = await meOf(b);
  await b.reload(); out.b_again = await meOf(b);
  await b.click("#me-btn"); out.b_link = await b.textContent("#pop a.pv");
  await b.click("#pop a.pv"); await b.waitForSelector("form[action='/portal/guest']", { timeout: 15000 }); await b.waitForTimeout(500);
  await b.click("form[action='/portal/guest'] button"); await b.waitForSelector("#log", { timeout: 30000 });
  out.b_next = await meOf(b);
  // With the text, typed from paper, for a new profile.
  const c = (await open("c")).page;
  await c.click("#own summary");
  await c.fill("#ownf textarea", out.text.toLowerCase().replace("=", "").match(/.{1,4}/g).join(" "));
  out.c_says = await said(c, "rkey");
  await c.fill("#register input[name=nick]", "Moss"); await c.fill("#register input[name=pw]", PW + "x"); await c.fill("#register input[name=pw2]", PW + "x");
  await c.click("#register button"); await c.waitForSelector("#log", { timeout: 30000 });
  out.c = await meOf(c);
  // With the camera.
  const d = (await open("d", "window.BarcodeDetector = class { static async getSupportedFormats() { return ['qr_code']; } async detect(v) { return v.videoWidth ? [{ rawValue: 'http://not.a.key/' }, { rawValue: " + JSON.stringify(out.text) + " }] : []; } };")).page;
  await d.click("#own summary"); await d.click("#scan");
  await d.waitForSelector("#ownok:not([hidden])", { timeout: 15000 });
  out.d_cam = await d.evaluate(() => [document.getElementById("cam").hidden, document.getElementById("cam").srcObject === null]);
  await d.click("#ownok button"); await d.waitForSelector("#log", { timeout: 30000 });
  out.d = await meOf(d);
  const e = (await open("e")).page; await e.click("#own summary");
  out.e_scan = [await e.isVisible("#scan"), await e.isVisible("#noscan"), await e.evaluate(() => "BarcodeDetector" in window)];
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.log(JSON.stringify({ crash: String(e) })); process.exit(1); });
""")
    words = subprocess.run([sys.executable, "-c", """
import sys, json
sys.path[:0] = sys.argv[1:3]
import stump_host; stump_host.install(sys.argv[2])
import i18n
K = {"paper_id": "paper_id", "paper_address": "paper_address", "paper_cut": "paper_cut", "paper_give": "paper_give",
     "paper_give_short": "paper_give_short", "paper_warn": "take_warn", "paper_back": "paper_back",
     "paper_text": "paper_text", "paper_short": "paper_short"}
print(json.dumps({l: {k: i18n.t(v, l) for k, v in K.items()} for l in ("fr", "en", "es")}))""",
                            os.path.join(ROOT, "pc", "pc_compat"), os.path.join(ROOT, "final_firmware")],
                           capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
    r = subprocess.run(["node", script, "https://127.0.0.1", PW, work, words],
                       capture_output=True, text=True, timeout=400, cwd=os.path.join(ROOT, "tests", "arborist"))
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        out = {"crash": (r.stdout + r.stderr)[-1500:]}
    check("the browsers ran", "crash" not in out, out.get("crash"))
    if "crash" not in out:
        import base64
        pub = out["a"][0]
        check("'Log out' offers the key first, still logged in", out["asked"] == {"still": "/profile", "open": True, "out": True, "tools": False}, out["asked"])
        check("the wrong password doesn't open it", out["wrong"][0] and out["wrong"][1] is False, out["wrong"])
        raw = bytes.fromhex(out["file"][1])
        check("the file: the bare 64 bytes, named after her", len(raw) == 64 and out["file"][0] == "Lune.identity", out["file"][0])
        check("the text: their Base32, as Sideband writes it", out["text"] == base64.b32encode(raw).decode(), len(out["text"]))
        check("the QR code on the screen holds that text", out["qr"] is True)
        want = {"letter": (215.9, 279.4), "a4": (210, 297), "r80": (80, 262), "r58": (58, 245), "l4x6": (101.6, 152.4), "l2x1": (57.15, 31.75)}
        for z, (w, h) in want.items():
            n, box, (others, words, codes) = out["pages"].get(z, [0, "", [9, "", []]])
            labels = z in ("l4x6", "l2x1")
            b = [float(x) for x in (box or "0 0 0 0").split()]
            check("printed on %s: %s of that size, nothing else of the page" % (z, "two labels" if labels else "one page"), n == (2 if labels else 1) and others == 0 and "Lune" in words
                  and abs(b[2] - w / 25.4 * 72) < 1.5 and abs(b[3] - h / 25.4 * 72) < 1.5, (n, box, others, words[:80]))
            check("... two QR codes: ID, her key; ADDRESS, her address", codes == [["kid", out["codes"]["id"]],
                  ["kad", out["codes"]["small" if z == "l2x1" else "ad"]]] and "ID" in words and "ADDRESS" in words
                  and ("Cut here" in words) != labels, words[:200])
        check("... in the three languages, the longest name", out["fits"] == [], out["fits"])
        check("... one sheet at a time, never shown on the screen", out["printed"] == [24, 1, "none"], out["printed"])
        r = subprocess.run([sys.executable, "-c", """
import sys, hashlib
sys.path[:0] = sys.argv[1:3]
import stump_host; stump_host.install(sys.argv[2])
h = lambda b: hashlib.sha256(b).digest()
print(h(h(b"lxmf.delivery")[:10] + h(bytes.fromhex(sys.argv[3]))[:16])[:16].hex())""",
                            os.path.join(ROOT, "pc", "pc_compat"), os.path.join(ROOT, "final_firmware"), pub], capture_output=True, text=True)
        addr = r.stdout.strip()
        check("her address as every app writes it (1.0.0-beta.166): on each sheet but the small label", len(addr) == 32
              and all((addr in v[2][1]) == (z != "l2x1") for z, v in out["pages"].items()), (addr, out["pages"]["r80"][2][1][-120:]))
        check("... and on the welcome page, once a key is read", addr in (out["ready"] or "") and addr in (out["c_says"] or ""), (out["ready"], out["c_says"]))
        check("then really out", out["a_out"] is True)
        check("another file: not a key", out["notkey"][0] and out["notkey"][1] is False, out["notkey"])
        check("back with the file: the same identity, a guest under the nick given", out["b"] == [pub, True, "Wren"], (pub, out["b"]))
        check("... still so after a refresh", out["b_again"] == [pub, True, "Wren"], out["b_again"])
        check("... 'leave' takes the key out of the browser: the next guest is someone else", "Leave" in out["b_link"]
              and out["b_next"] and out["b_next"][0] != pub and out["b_next"][1] is False, (out["b_link"], out["b_next"]))
        check("with the text typed from paper, a new profile: the same identity", out["c_says"] and out["c"] == [pub, False, "Moss"], (out["c_says"], out["c"]))
        check("with the camera: another code passed over, the key read, the camera off", out["d_cam"] == [True, True] and out["d"][:2] == [pub, True], (out["d_cam"], out["d"]))
        check("a browser that can't read QR codes says so, without the button", out["e_scan"][2] or out["e_scan"] == [False, True, False], out["e_scan"])
        bare = out["text"].rstrip("=")
        sent = " ".join(out["sent"])
        check("the key never went to the Stump", bare not in sent and raw.hex() not in sent and base64.b64encode(raw).decode()[:40] not in sent
              and PW not in sent)
        check("no errors in the pages", not out["errors"], out["errors"])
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
