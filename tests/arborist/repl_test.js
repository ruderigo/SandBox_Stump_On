// Arborist's board side (scripts/arborist/repl.js) against a pretend board
// (board_sim.py: the REPL protocol, the code run by MicroPython's Unix port).
//   node repl_test.js <micropython> <scratch dir>
"use strict";
const { spawn } = require("child_process");
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const R = require(path.join(__dirname, "../../scripts/arborist/repl.js"));
const MP = process.argv[2], SCRATCH = process.argv[3], TEMPLATE = process.argv[4], FW = process.argv[5];
const FAIL = [];
function check(name, ok, info) {
  console.log((ok ? "PASS " : "FAIL ") + name + (ok ? "" : "  " + String(info === undefined ? "" : info).slice(0, 400)));
  if (!ok) FAIL.push(name);
}
const sha = (b) => crypto.createHash("sha256").update(b).digest("hex");

function board(root, extra) {
  fs.mkdirSync(root, { recursive: true });
  const p = spawn("python3", [path.join(__dirname, "board_sim.py"), "--root", root, "--micropython", MP].concat(extra || []),
                  { stdio: ["pipe", "pipe", "inherit"] });
  const repl = new R.Repl((u8) => new Promise((ok) => p.stdin.write(Buffer.from(u8), ok)));
  p.stdout.on("data", (d) => repl.feed(new Uint8Array(d)));
  p.on("exit", () => repl.closed(new Error("the board went away")));
  repl.stop = () => p.kill();
  return repl;
}

function someFiles() {
  const big = crypto.randomBytes(20000);                       // several chunks, and bytes of every value
  const files = [
    { path: "main.py", data: Buffer.from("print('hello from main')\n") },
    { path: "rrc.mpy", data: crypto.randomBytes(5000) },
    { path: "urns/crypto/pure25519/basic.mpy", data: big },
    { path: "urns/__init__.py", data: Buffer.from("") },
    { path: "web/opus.wasm", data: crypto.randomBytes(7001) },
  ];
  return files.map((f) => ({ path: f.path, data: new Uint8Array(f.data), sha256: sha(f.data) }));
}

async function scenario(name, extra, chunk) {
  const root = path.join(SCRATCH, name);
  fs.rmSync(root, { recursive: true, force: true });
  fs.mkdirSync(root, { recursive: true });
  fs.writeFileSync(path.join(root, "rrc.py"), "old source\n");             // shadowed by rrc.mpy: must go
  fs.mkdirSync(path.join(root, "urns"));
  fs.writeFileSync(path.join(root, "urns/__init__.mpy"), "stale");          // shadows the new __init__.py: must go
  fs.writeFileSync(path.join(root, "main.py"), "old main\n");
  const repl = board(root, extra);
  try {
    await R.prepare(repl, 8000);
    check(name + ": raw REPL entered" + (extra && extra.includes("--running") ? " (a running Stump stopped first)" : ""), true);
    const info = await R.boardInfo(repl);
    check(name + ": the board's MicroPython and .mpy version", /^\d+\.\d+\.\d+$/.test(info.release) && info.mpy === "6.3", JSON.stringify(info));
    const files = someFiles(), seen = [];
    await R.upload(repl, files, (d, t, p) => seen.push([d, t]), chunk);
    check(name + ": raw-paste " + (extra && extra.includes("--no-paste") ? "refused, plain raw used" : "used"),
          repl.rawPaste === !(extra && extra.includes("--no-paste")), repl.rawPaste);
    const same = files.every((f) => {
      const p = path.join(root, f.path);
      return fs.existsSync(p) && sha(fs.readFileSync(p)) === f.sha256;
    });
    check(name + ": every file arrived, byte for byte (folders made)", same);
    const left = [];
    (function walk(d) { for (const n of fs.readdirSync(d)) { const p = path.join(d, n); fs.statSync(p).isDirectory() ? walk(p) : left.push(path.relative(root, p)); } })(root);
    check(name + ": no .part left", !left.some((p) => p.endsWith(".part")), left);
    // Kit finding 15: the same files again -- none written (a WROVER's 1 MB
    // couldn't take opus.wasm twice); one changed -- only that one.
    const mt = fs.statSync(path.join(root, files[0].path)).mtimeMs;
    const again = await R.upload(repl, files, null, chunk);
    check(name + ": the same files again: none written, all skipped (and left as they were)",
          again.written === 0 && again.skipped === files.length && fs.statSync(path.join(root, files[0].path)).mtimeMs === mt, JSON.stringify(again));
    const changed = files.map((f, i) => i ? f : Object.assign({}, f, { data: new Uint8Array(Buffer.from("changed\n")), sha256: sha(Buffer.from("changed\n")) }));
    const one = await R.upload(repl, changed, null, chunk);
    check(name + ": one changed: only that one written", one.written === 1 && one.skipped === files.length - 1
          && fs.readFileSync(path.join(root, files[0].path), "utf8") === "changed\n", JSON.stringify(one));
    await R.upload(repl, files, null, chunk);
    fs.writeFileSync(path.join(root, "half.mpy.part"), "a write cut short");
    fs.writeFileSync(path.join(root, "pair.py"), "old"); fs.writeFileSync(path.join(root, "pair.mpy"), "new");
    const cleared = await R.clearLeftovers(repl);
    check(name + ": leftovers cleared when the room is short: a .part, a .py beside its .mpy; config.py and main.py kept",
          cleared >= 2 && !fs.existsSync(path.join(root, "half.mpy.part")) && !fs.existsSync(path.join(root, "pair.py"))
          && fs.existsSync(path.join(root, "pair.mpy")) && fs.existsSync(path.join(root, "main.py")), cleared);
    check(name + ": the .py a .mpy replaces is gone, and the .mpy a .py replaces",
          !fs.existsSync(path.join(root, "rrc.py")) && !fs.existsSync(path.join(root, "urns/__init__.mpy")), left);
    const total = files.reduce((a, f) => a + f.data.length, 0);
    check(name + ": progress goes up to the total", seen.length > 5 && seen[seen.length - 1][0] === total
          && seen.every((s, i) => !i || s[0] >= seen[i - 1][0]), JSON.stringify(seen.slice(-3)));
    // A file damaged on the way: refused, and the old one stays.
    fs.writeFileSync(path.join(root, "keep.py"), "the old one\n");
    let err = null;
    try { await R.upload(repl, [{ path: "keep.py", data: new Uint8Array(Buffer.from("new\n")), sha256: "0".repeat(64) }]); }
    catch (e) { err = e; }
    check(name + ": a file that arrives damaged: an error, the old file kept, no .part",
          err && /arrived damaged/.test(err.message) && fs.readFileSync(path.join(root, "keep.py"), "utf8") === "the old one\n"
          && !fs.existsSync(path.join(root, "keep.py.part")), err && err.message);
    const out = await repl.exec("print(1+1)\nraise ValueError('nope')\n");
    check(name + ": output and traceback come back apart", out.out.trim() === "2" && /ValueError: nope/.test(out.err), JSON.stringify(out));
    check(name + ": ... and the REPL still works after it", (await repl.run("print('again')")).trim() === "again");
  } catch (e) {
    check(name + ": ran through", false, e.stack + (e.tail ? "\n tail: " + JSON.stringify(e.tail) : ""));
  } finally { repl.stop(); }
}

(async () => {
  await scenario("paste", []);
  await scenario("paste_small_window", ["--window", "32"], 1024);
  await scenario("plain", ["--no-paste"]);
  await scenario("running", ["--running"]);

  // The board going away (cable out) mid-way: an error, not a hang.
  const root = path.join(SCRATCH, "gone");
  const repl = board(root);
  await repl.enterRaw(8000);
  let err = null, t0 = 0;
  try { await R.upload(repl, someFiles(), (d) => { if (d && !t0) { t0 = Date.now(); repl.stop(); } }); } catch (e) { err = e; }
  check("cable pulled mid-upload: says so at once", err && /went away/.test(err.message) && Date.now() - t0 < 5000, err && err.message);

  // -- the form's answers -> settings (the rules of /admin and the Provisioner) --
  const base = { name: "Café du Coin", bot: "BarKeep", greeting: "", pw: "s3cret", pw2: "s3cret", opw: "", requireAdmin: true,
                 ssid: "", wpass: "", radio: "none", features: ["chat", "files"], theme: "paper", mode: "open", hotspot: "", chain: "none" };
  const S = (o) => R.settingsFrom(Object.assign({}, base, o));
  let r = S({});
  check("settings: a plain new Stump (admin password set, BarKeep's left off)", !r.error && r.values.NODE_NAME === "Café du Coin"
        && r.values.AUTH_ADMIN_PASSWORD === "s3cret" && !("FSERVBOT_OP_PASSWORD" in r.values) && r.values.CHAIN_ENABLED === false
        && r.values.HELTEC.enabled === false && r.values.SSID_NAME === null, JSON.stringify(r));
  check("settings: the address not in the Wi-Fi's name by default", r.values.SSID_INCLUDE_IP === false);
  check("settings: the Stump's language, French unless chosen (1.0.0-beta.67)", r.values.DEFAULT_LANG === "fr"
        && S({ lang: "en" }).values.DEFAULT_LANG === "en" && /Unknown language/.test(S({ lang: "de" }).error || ""));
  check("... read back from config.py (an older one without it: French)", R.answersFrom({ DEFAULT_LANG: "es" }).lang === "es"
        && R.answersFrom({}).lang === "fr" && R.answersFrom({ DEFAULT_LANG: "xx" }).lang === "fr");
  r = S({ hotspot: "Café du Coin", hotspotIp: true, defaultSsid: "Stump" });
  check("settings: the address in the Wi-Fi's name when ticked (it fits)", !r.error && r.values.SSID_INCLUDE_IP === true
        && R.hotspotName("Café du Coin", true, 4).name === "Café du Coin 192.168.4.1", JSON.stringify(r.error || r.values.SSID_INCLUDE_IP));
  r = S({ hotspot: "A very long café name here!", hotspotIp: true });
  check("settings: a name too long with its address: refused, how much too long", r.error && /7 characters too long/.test(r.error), r.error);
  r = S({ hotspot: "A very long café name here!", hotspotIp: false });
  check("... the same name without the address: fine", !r.error, r.error);
  const B0 = { radio: "ap", hotspot: "Café", hotspotIp: false, subnet: 4 };
  check("a Heltec on its Wi-Fi, nothing that pairs it changed: no warning",
        R.heltecPairBreaks(B0, { radio: "ap", hotspot: "Café", hotspotIp: false, subnet: "4", ssid: "New home" }, "Stump").length === 0);
  const brk = R.heltecPairBreaks(B0, { radio: "ap", hotspot: "Café 2", hotspotIp: true, subnet: "9" }, "Stump");
  check("... its Wi-Fi's name, the address in it, its number changed: each said, the Heltec's address too", brk.length === 4 && brk[2] === "its number"
        && /192\.168\.4\.200 to 192\.168\.9\.200/.test(brk[3]), JSON.stringify(brk));
  // Rodrigo, 16 Dec: "whatever IP we choose, it should be it"; "arborist doesn't guess, we choose".
  const B1 = R.answersFrom({ SSID_NAME: "Café", CHAIN_SUBNET: 4, HELTEC_WIFI: "home", HELTEC: { enabled: true, host: "192.168.4.2" } });
  check("LaBuche's case: on the shared Wi-Fi at 192.168.4.2, saved as such: read back on the shared Wi-Fi, at .4.2 (not the Stump's own)",
        B1.radio === "lan" && B1.hhost === "192.168.4.2", JSON.stringify(B1));
  r = S({ radio: "lan", hhost: "192.168.4.2", ssid: "Bob's Glitch" });
  check("... saved: the address as typed, and the choice beside it", !r.error && r.values.HELTEC.host === "192.168.4.2" && r.values.HELTEC_WIFI === "home",
        JSON.stringify(r.error || r.values));
  const B2 = R.answersFrom({ SSID_NAME: "Café", CHAIN_SUBNET: 4, HELTEC_WIFI: "stump", HELTEC: { enabled: true, host: "192.168.4.2" } });
  check("on the Stump's own Wi-Fi at .2: read back there, at .2", B2.radio === "ap" && B2.aphost === "192.168.4.2", JSON.stringify(B2));
  r = S({ radio: "ap", aphost: B2.aphost });
  check("... saved unchanged: still .2, the choice beside it, no warning", !r.error && r.values.HELTEC.host === "192.168.4.2" && r.values.HELTEC_WIFI === "stump"
        && R.heltecPairBreaks(B2, { radio: "ap", hotspot: "Café", hotspotIp: false, subnet: "4", aphost: "192.168.4.2" }, "Stump").length === 0,
        JSON.stringify(r.error || r.values.HELTEC));
  const mv = R.heltecPairBreaks(B2, { radio: "ap", hotspot: "Café", hotspotIp: false, subnet: "4", aphost: "192.168.4.200" }, "Stump");
  check("... changed to .200: saved at .200, and said (the Heltec is set up again)", S({ radio: "ap", aphost: "192.168.4.200" }).values.HELTEC.host === "192.168.4.200"
        && mv.length === 1 && /192\.168\.4\.2 to 192\.168\.4\.200/.test(mv[0]), JSON.stringify(mv));
  check("... any address kept as typed (.57); blank: .200", S({ radio: "ap", aphost: "192.168.4.57" }).values.HELTEC.host === "192.168.4.57"
        && S({ radio: "ap", aphost: "" }).values.HELTEC.host === "192.168.4.200");
  const B0n = R.answersFrom({ SSID_NAME: "Café", CHAIN_SUBNET: 4, HELTEC: { enabled: true, host: "192.168.4.2" } });
  check("a Stump saved before the choice was: nothing chosen, the address in both fields", B0n.radio === "" && B0n.hhost === "192.168.4.2"
        && B0n.aphost === "192.168.4.2" && B0n.heltecKeep.host === "192.168.4.2", JSON.stringify(B0n));
  r = S({ radio: "", heltecKeep: B0n.heltecKeep });
  check("... saved without choosing: the Heltec left exactly as it was, no choice written", !r.error && r.values.HELTEC.enabled === true
        && r.values.HELTEC.host === "192.168.4.2" && !("HELTEC_WIFI" in r.values), JSON.stringify(r.error || r.values.HELTEC));
  check("... a Heltec on the router, or none: no warning (it doesn't join this Wi-Fi)",
        R.heltecPairBreaks({ radio: "lan", hotspot: "Café", subnet: 4 }, { radio: "lan", hotspot: "Other", subnet: "9" }, "Stump").length === 0
        && R.heltecPairBreaks({ radio: "none", hotspot: "Café", subnet: 4 }, { radio: "none", hotspot: "Other", subnet: "9" }, "Stump").length === 0);
  r = S({ subnet: "7" });
  check("its number on a Stump on its own (1.0.0-beta.64): written, the address follows it", !r.error && r.values.CHAIN_SUBNET === 7
        && r.values.CHAIN_ENABLED === false, JSON.stringify(r.error || r.values.CHAIN_SUBNET));
  check("... no number given: 4, as before", S({}).values.CHAIN_SUBNET === 4);
  check("the address follows the number (192.168.<number>.1)", R.apAddress(9) === "192.168.9.1" && R.hotspotName("X", true, 9).name === "X 192.168.9.1");
  r = S({ opw: "barkeep99" });
  check("settings: both passwords, independent (as the Provisioner)", !r.error && r.values.AUTH_ADMIN_PASSWORD === "s3cret"
        && r.values.FSERVBOT_OP_PASSWORD === "barkeep99", JSON.stringify(r));
  r = S({ pw: "", pw2: "", opw: "barkeep99" });
  check("settings: the fserv bot's password alone: refused, a new Stump needs its admin one (1.0.0-beta.58, as the Provisioner)",
        /admin password/.test(r.error || ""), JSON.stringify(r));
  r = S({ samePw: true, opw: "ignored1" });
  check("settings: the same password for the fserv bot", !r.error && r.values.FSERVBOT_OP_PASSWORD === "s3cret", JSON.stringify(r));
  r = S({ pw: "", pw2: "", opw: "" });
  check("settings: a new Stump with neither password: refused", /admin password|BarKeep/.test(r.error || ""), JSON.stringify(r));
  r = S({ opw: "barkeep99", opw2: "barkeep98" });
  check("the fserv bot's password typed twice differently: refused", r.error && /aren't the same/.test(r.error), r.error);
  r = S({ opw: "ab" });
  check("settings: too-short fserv bot password: refused", /fserv bot's password/.test(r.error || ""), JSON.stringify(r));
  const errs = [
    [{ name: "" }, /name/], [{ name: "x".repeat(21) }, /name/], [{ pw: "abc", pw2: "abc" }, /password/], [{ pw2: "other" }, /aren't the same/],
    [{ wpass: "longenough" }, /no Wi-Fi name/], [{ ssid: "Home", wpass: "short" }, /8 to 63/],
    [{ radio: "lan", hhost: "300.1.1.1", ssid: "Home" }, /address/], [{ radio: "lan", hhost: "192.168.1.50" }, /home Wi-Fi/],
    [{ chain: "first", channel: "14", secret: "s" }, /channel/], [{ chain: "member", upSsid: "", subnet: "5" }, /joins/],
    [{ chain: "member", upSsid: "LaBuche-Stump.web.app", subnet: "1" }, /2 to 254/], [{ subnet: "255" }, /2 to 254/], [{ chain: "first", channel: "6", secret: "a'b" }, /quotes/],
    [{ greeting: "x".repeat(201) }, /greeting/], [{ theme: "neon" }, /theme/],
  ];
  const bad = errs.filter(([o, re]) => !re.test(S(o).error || ""));
  check("settings: each wrong answer refused, with why (" + errs.length + ")", !bad.length, JSON.stringify(bad.map(([o]) => [o, S(o)])));
  r = S({ requireAdmin: false, hasPw: true, hasOpPw: true, pw: "", pw2: "", opw: "" });
  check("settings: blank passwords on a Stump that has them: both kept (not written)", !r.error
        && !("AUTH_ADMIN_PASSWORD" in r.values) && !("FSERVBOT_OP_PASSWORD" in r.values), JSON.stringify(r));
  r = S({ requireAdmin: false, hasPw: true, hasOpPw: true, pw: "", pw2: "", opw: "newbar99" });
  check("settings: change only the BarKeep password, admin kept", !r.error && !("AUTH_ADMIN_PASSWORD" in r.values)
        && r.values.FSERVBOT_OP_PASSWORD === "newbar99", JSON.stringify(r));
  r = S({ chain: "member", upSsid: "LaBuche-Stump.web.app", upPass: "", subnet: "7", secret: "abc", radio: "ap" });
  check("settings: a chain member, its Heltec on its own Wi-Fi at 192.168.<its number>.200 (past what the hotspot hands out)",
        !r.error && r.values.CHAIN_SUBNET === 7 && r.values.CHAIN_CHANNEL === 0 && r.values.HELTEC.host === "192.168.7.200"
        && r.values.HELTEC.enabled && r.values.CHAIN_PARENT_IP === "", JSON.stringify(r));
  r = S({ chain: "lan", ssid: "Home", wpass: "homepass1", parentIp: "192.168.0.173", subnet: "8", secret: "sec" });
  check("settings: a member over the router (CHAIN_PARENT_IP): the home Wi-Fi as its uplink", !r.error && r.values.CHAIN_PARENT_IP === "192.168.0.173"
        && r.values.CHAIN_UPLINK_SSID === "Home" && r.values.CHAIN_UPLINK_PASS === "homepass1" && r.values.CHAIN_SUBNET === 8
        && r.values.CHAIN_CHANNEL === 0, JSON.stringify(r));
  r = S({ requireAdmin: false, hasPw: true, keepWifiPass: true, chain: "lan", ssid: "Home", wpass: "", parentIp: "192.168.0.173", subnet: "8", secret: "sec" });
  check("... its Wi-Fi password kept (not typed again): copied on the board", !r.error && r.values.CHAIN_UPLINK_PASS === "\u0000WIFI_PASS", JSON.stringify(r));
  const lanErrs = [[{ chain: "lan", ssid: "Home", parentIp: "192.168.0.173", subnet: "8", secret: "" }, /secret/],
                   [{ chain: "lan", ssid: "", parentIp: "192.168.0.173", subnet: "8", secret: "s" }, /home Wi-Fi/],
                   [{ chain: "lan", ssid: "Home", parentIp: "nope", subnet: "8", secret: "s" }, /address/],
                   [{ chain: "lan", ssid: "Home", parentIp: "192.168.0.173", subnet: "1", secret: "s" }, /2 to 254/]];
  const lanBad = lanErrs.filter(([o, re]) => !re.test(S(o).error || ""));
  check("settings: a router member's wrong answers refused (no secret, no home Wi-Fi, an address, the number)", !lanBad.length,
        JSON.stringify(lanBad.map(([o]) => [o, S(o)])));
  check("answers from a router member's config.py: read back as one", R.answersFrom({ CHAIN_ENABLED: true, CHAIN_PARENT_IP: "192.168.0.173",
        CHAIN_UPLINK_SSID: "Home", CHAIN_SUBNET: 8, HELTEC: { enabled: true, host: "192.168.8.2" } }).chain === "lan"
        && R.answersFrom({ CHAIN_ENABLED: true, CHAIN_UPLINK_SSID: "X", CHAIN_SUBNET: 8, HELTEC_WIFI: "stump", HELTEC: { enabled: true, host: "192.168.8.2" } }).radio === "ap");
  r = S({ chain: "first", channel: "6", secret: "" });
  check("settings: the first Stump, no secret: allowed, with a warning", !r.error && r.values.CHAIN_SUBNET === 4 && r.values.CHAIN_CHANNEL === 6
        && r.warn.some((w) => /secret/.test(w)), JSON.stringify(r));

  // -- on a board: written by the firmware's settings.py, read back -----------
  {
    const root = path.join(SCRATCH, "settings");
    fs.rmSync(root, { recursive: true, force: true });
    fs.mkdirSync(root, { recursive: true });
    fs.copyFileSync(TEMPLATE, path.join(root, "config.py"));
    fs.copyFileSync(path.join(FW, "settings.py"), path.join(root, "settings.py"));
    fs.copyFileSync(path.join(FW, "lora_boards.py"), path.join(root, "lora_boards.py"));
    fs.copyFileSync(path.join(FW, "store.py"), path.join(root, "store.py"));
    // radio.py as-is, but its SETTINGS_FILE made board-root-relative so the Unix
    // port writes it in the sim's cwd (on a real board "/radio.json" is littlefs root).
    fs.writeFileSync(path.join(root, "radio.py"),
      fs.readFileSync(path.join(FW, "radio.py"), "utf8").replace('SETTINGS_FILE = "/radio.json"', 'SETTINGS_FILE = "radio.json"'));
    const tplText = fs.readFileSync(TEMPLATE, "utf8");
    const repl = board(root, ["--running"]);
    try {
      await R.prepare(repl, 8000);
      const want = S({ name: "L'Atelier \"2\"", opw: "barkeep99", ssid: "Home Net", wpass: "pa'ss\\word", radio: "lan", hhost: "192.168.1.50",
                       features: ["chat", "about"], theme: "oled", mode: "hybrid", hotspot: "Atelier", bot: "Bob",
                       greeting: "Hi, I'm Bob", chain: "member", upSsid: "First-Stump", upPass: "upPass12", subnet: "9", secret: "s3cr3t" });
      await R.writeSettings(repl, want.values);
      const cfg = fs.readFileSync(path.join(root, "config.py"), "utf8");
      const kept = tplText.split("\n").filter((l) => l.startsWith("#") && l.length > 20);
      check("written: the file's comments and other lines kept", kept.length > 20 && kept.every((l) => cfg.includes(l)), kept.filter((l) => !cfg.includes(l)).slice(0, 3));
      check("written: the old one kept as config.py.bak", fs.readFileSync(path.join(root, "config.py.bak"), "utf8") === tplText);
      const got = await R.readSettings(repl);
      const a = R.answersFrom(got);
      check("read back: what was written", a.name === "L'Atelier \"2\"" && a.ssid === "Home Net" && a.radio === "lan" && a.hhost === "192.168.1.50"
            && a.features.join() === "chat,about" && a.theme === "oled" && a.mode === "hybrid" && a.hotspot === "Atelier" && a.bot === "Bob"
            && a.greeting === "Hi, I'm Bob" && a.chain === "member" && a.upSsid === "First-Stump" && a.upPass === "upPass12" && a.subnet === 9
            && a.secret === "s3cr3t" && a.hasPw && a.hasOpPw && a.hasWifiPass, JSON.stringify(a));
      check("read: the passwords not sent to the page, only whether they're set", !("AUTH_ADMIN_PASSWORD" in got)
            && !("FSERVBOT_OP_PASSWORD" in got) && !("WIFI_PASS" in got)
            && !JSON.stringify(got).includes("pa'ss") && !JSON.stringify(got).includes("barkeep99"), JSON.stringify(got));
      const py = (await repl.run("import config as c\nprint(repr((c.WIFI_PASS, c.AUTH_ADMIN_PASSWORD, c.FSERVBOT_OP_PASSWORD, c.CHAIN_CHANNEL, c.SSID_INCLUDE_IP)))\n")).trim();
      check("... the two passwords are independent, as MicroPython reads them", py === "(\"pa'ss\\\\word\", 's3cret', 'barkeep99', 0, False)", py);
      // Changed again: blank passwords stay, the BarKeep one changes, a chain left.
      const again = R.settingsFrom(Object.assign({}, a, { requireAdmin: false, keepWifiPass: true, pw: "", pw2: "", opw: "newbar",
                                                          wpass: "", chain: "none", radio: "ap" }));
      await R.writeSettings(repl, again.values);
      const py2 = (await repl.run("import config as c\nb=[i for i in c.CONFIG['interfaces'] if i['name']=='Heltec Bridge'][0]\n" +
                                  "print(repr((c.WIFI_PASS, c.AUTH_ADMIN_PASSWORD, c.FSERVBOT_OP_PASSWORD, c.CHAIN_ENABLED, b['target_host'], b['enabled'])))\n")).trim();
      check("changed again: admin + Wi-Fi kept, BarKeep changed, out of the chain (its number kept: its Wi-Fi stays 192.168.9.1), Heltec on its Wi-Fi",
            py2 === "(\"pa'ss\\\\word\", 's3cret', 'newbar', False, '192.168.9.200', True)", py2);
      // A member over the router, its Wi-Fi password not typed again: the
      // home Wi-Fi's copied into CHAIN_UPLINK_PASS on the board.
      const lan = R.settingsFrom(Object.assign({}, a, { requireAdmin: false, keepWifiPass: true, pw: "", pw2: "", opw: "",
                                                        wpass: "", chain: "lan", parentIp: "192.168.0.173", subnet: "8", secret: "sec" }));
      await R.writeSettings(repl, lan.values);
      const py3 = (await repl.run("import sys\nsys.modules.pop('config', None)\nimport config as c\n" +
                                  "print(repr((c.CHAIN_PARENT_IP, c.CHAIN_UPLINK_SSID, c.CHAIN_UPLINK_PASS, c.CHAIN_SUBNET)))\n")).trim();
      check("a router member, its Wi-Fi password kept: copied on the board into CHAIN_UPLINK_PASS",
            py3 === "('192.168.0.173', 'Home Net', \"pa'ss\\\\word\", 8)", py3);
      // What a setup reads from the board starting (1.0.0-beta.60).
  {
    const ok = R.bootSummary("[mem] at boot: heap 4077 KB, 93 KB in use\nConnected! IP: 192.168.0.181 (esp32)\n" +
                             "[1][NOTE] Chain: linked to the Stump above at 192.168.0.173\n[2][NOTE] WiFi Serial connected to 192.168.0.223:7633\n[web] serving on port 80\n");
    check("boot: its home address, the chain linked, its Heltec reached, its memory", ok.home === "192.168.0.181" && ok.chain.linked === "192.168.0.173"
          && ok.heltec.ok === "192.168.0.223" && ok.heapKB === 4077 && ok.serving, JSON.stringify(ok));
    const bad = R.bootSummary("WiFi unavailable (WiFi connection timed out: the password is wrong)\n" +
                              "[3][WARN] Chain: no answer from the Stump above at 192.168.0.170 yet: is that its address\n" +
                              "[4][ERR] WiFi Serial initial connect failed: [Errno 113] EHOSTUNREACH\n");
    check("boot: why not: the Wi-Fi's password, the Stump above silent, the Heltec unreachable", !bad.home && bad.homeWhy === "the password is wrong"
          && bad.chain.noAnswer === "192.168.0.170" && bad.heltec.fail === "[Errno 113] EHOSTUNREACH" && !bad.heltec.ok, JSON.stringify(bad));
    const root = R.bootSummary("[chain] root on 192.168.4.1, channel 11 and on 192.168.0.173 (the Wi-Fi it joined)\n[5][NOTE] Chain: 192.168.0.179 joined below this one\n" +
                               "[6][WARN] Chain hello from 192.168.0.190 refused (wrong chain secret)\n");
    check("boot: a first Stump: its home address, who linked below, who was refused", root.home === "192.168.0.173" && root.chain.root
          && root.chain.below.join() === "192.168.0.179" && root.chain.refused.join() === "192.168.0.190", JSON.stringify(root));
    const o = R.offers([{ name: "LaBuche", ip: "192.168.0.173", role: "root", lan_ip: "192.168.0.173", ap_ip: "192.168.4.1",
                          stumps: [["LaBuche8", ["http://192.168.0.179/", "http://192.168.8.1/"]]], heltecs: ["192.168.0.222"] },
                        { name: "LaBuche10", ip: "192.168.0.180", role: "member", ap_ip: "192.168.10.1", heltecs: ["192.168.0.223"] },
                        { name: "LaBuche5", ip: "192.168.0.185", role: "member", ap_ip: "192.168.5.1", heltecs: [] }], "192.168.0.50");
    check("offers: the first Stump; the numbers taken and the next free; the Heltec addresses taken and the next free",
          o.roots.length === 1 && o.roots[0].name === "LaBuche" && o.numbers.join() === "4,5,8,10" && o.number === 6
          && o.heltecs.join() === "192.168.0.222,192.168.0.223" && o.heltec === "192.168.0.224", JSON.stringify(o));
    const cid = await R.chainIdOf("abc");
    check("chainIdOf: as chain.py makes it (sha256 of stump-chain:<secret>, 6 bytes)", cid === "29ea9d39caf0", cid);
  }
  // -- the radio (the CAM's host-controlled Heltec settings) --
      check("no radio saved yet: readRadio is null", (await R.readRadio(repl)) === null);
      const rf = R.radioFrom({ freqMhz: "915", bandwidth: 250000, sf: 10, cr: 7, txpower: 17 });
      check("radioFrom: MHz -> Hz, the canonical dict", !rf.error && rf.values.frequency === 915000000
            && rf.values.bandwidth === 250000 && rf.values.sf === 10 && rf.values.cr === 7 && rf.values.txpower === 17, JSON.stringify(rf));
      check("writeRadio reports it saved", (await R.writeRadio(repl, rf.values)) === true);
      check("written to /radio.json by the firmware's radio.save", fs.existsSync(path.join(root, "radio.json")));
      const back = await R.readRadio(repl);
      check("readRadio: what was written", back && ["frequency", "bandwidth", "sf", "cr", "txpower"].every((k) => back[k] === rf.values[k]), JSON.stringify(back));
      check("radioAnswers: back to the form (Hz -> MHz)", R.radioAnswers(back).freqMhz === "915"
            && R.radioAnswers(back).bandwidth === 250000 && R.radioAnswers(back).sf === 10, JSON.stringify(R.radioAnswers(back)));
      const rerr = [
        [{ freqMhz: "99", bandwidth: 125000, sf: 8, cr: 5, txpower: 22 }, /frequency/],
        [{ freqMhz: "868.8", bandwidth: 999, sf: 8, cr: 5, txpower: 22 }, /bandwidth/],
        [{ freqMhz: "868.8", bandwidth: 125000, sf: 13, cr: 5, txpower: 22 }, /spreading/],
        [{ freqMhz: "868.8", bandwidth: 125000, sf: 8, cr: 9, txpower: 22 }, /coding/],
        [{ freqMhz: "868.8", bandwidth: 125000, sf: 8, cr: 5, txpower: 30 }, /TX power/],
      ];
      check("radioFrom refuses out-of-range values", rerr.every(([o, re]) => re.test(R.radioFrom(o).error || "")),
            JSON.stringify(rerr.filter(([o, re]) => !re.test(R.radioFrom(o).error || "")).map(([o]) => [o, R.radioFrom(o)])));
      // config.py, whole: read, put back; something that isn't Python: refused.
      const file = await R.readConfigFile(repl);
      check("its config.py read whole, byte for byte", Buffer.from(file).equals(fs.readFileSync(path.join(root, "config.py"))));
      const before = fs.readFileSync(path.join(root, "config.py"));
      let err = null;
      try { const junk = new Uint8Array(Buffer.from("NODE_NAME = 'x\n")); await R.putConfigFile(repl, junk, sha(junk)); } catch (e) { err = e; }
      check("a file put back that isn't Python: refused, the board's kept", err && /not Python/.test(err.message)
            && fs.readFileSync(path.join(root, "config.py")).equals(before), err && err.message);
      const mine = new Uint8Array(Buffer.from(tplText));
      await R.putConfigFile(repl, mine, sha(mine));
      check("a config.py put back: on it as it is, the old one as .bak", fs.readFileSync(path.join(root, "config.py"), "utf8") === tplText
            && fs.readFileSync(path.join(root, "config.py.bak")).equals(before));
      fs.writeFileSync(path.join(root, "config.py"), "NODE_NAME = 'x'\nCONFIG = {'interfaces': []}\n");
      err = null;
      try { await R.writeSettings(repl, S({}).values); } catch (e) { err = e; }
      check("a config.py with no Heltec Bridge to set: says so", err && /Heltec Bridge/.test(err.message), err && err.message);
    } catch (e) {
      check("settings on a board: ran through", false, e.stack + (e.traceback ? "\n" + e.traceback : ""));
    } finally { repl.stop(); }
  }

  // -- the SD card: status, wipe, a pack, the Tools page ------------------------
  {
    const root = path.join(SCRATCH, "card");
    fs.rmSync(root, { recursive: true, force: true });
    const card = path.join(root, "card");                       // the card, inside the board's folder
    for (const d of ["shared/sub", "tools/provisioner", "home"]) fs.mkdirSync(path.join(card, d), { recursive: true });
    fs.writeFileSync(path.join(card, "shared/a.txt"), "x".repeat(100));
    fs.writeFileSync(path.join(card, "shared/sub/b.txt"), "y".repeat(30));
    fs.writeFileSync(path.join(card, "tools/provisioner/Stump-1.0.0-beta.1.zip"), "old zip");
    fs.writeFileSync(path.join(card, "fserv_ledger.json"), "{}");
    R.CARD.root = "card"; R.CARD.mount = "";
    // Packs made the Provisioner's way (hash_pack), zipped as a release does.
    const { spawnSync } = require("child_process");
    const mk = spawnSync("python3", ["-c", `
import sys, json, zipfile, shutil
from pathlib import Path
sys.path.insert(0, ${JSON.stringify(path.join(FW, ".."))})
import provisioner as P
out = Path(sys.argv[1])
def make(name, plugin, tamper=False):
    d = out / (name + "-pack")
    shutil.rmtree(d, ignore_errors=True)
    (d / plugin).mkdir(parents=True)
    (d / "tools").mkdir()
    (d / "home").mkdir()
    (d / plugin / "install.py").write_text("def setup(stump):\\n    pass\\n")
    (d / plugin / "README.md").write_text("# readme\\n")
    pre = plugin.upper() + "_"
    (d / plugin / "plugin.json").write_text(json.dumps({"plugin": plugin, "title": plugin, "version": "1.0", "wizard": {"note": "n", "prompts": [
        {"key": pre + "ON", "prompt": "On?", "type": "choice", "options": ["off", "on"], "default": "off", "writes_to": "config.py"},
        {"key": pre + "ROOM", "prompt": "Room", "type": "string", "default": "lobby", "writes_to": "config.py", "advanced": True},
        {"key": pre + "EVERY", "prompt": "Every", "type": "int", "default": 60, "min": 10, "max": 3600, "writes_to": "config.py", "advanced": True},
        {"key": "CHAIN_SECRET", "prompt": "x", "type": "string", "default": "pwned", "writes_to": "config.py"},
        {"key": "WIFI_PASS", "prompt": "x", "type": "string", "default": "pwned", "writes_to": "config.py"},
        {"key": "OTHER_THING", "prompt": "x", "type": "string", "default": "x", "writes_to": "config.py"}]}}))
    (d / "tools" / "README.md").write_text("# " + name + " tools\\n")
    (d / "tools" / "thing.bin").write_bytes(bytes(range(256)) * 20)
    (d / "home" / "banner.txt").write_text("hello")
    (d / "pack.json").write_text(json.dumps({"name": name, "version": "1.0", "author": "t", "license": "MIT",
        "plugins": [plugin], "theme": {"name": name, "label": name, "colors": {"--bg": "#000"}}}))
    P.hash_pack(d)
    if tamper:
        (d / "tools" / "thing.bin").write_bytes(b"swapped")
    z = out / (name + "-pack-1.0.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(d.rglob("*")):
            if f.is_file():
                zf.write(f, d.name + "/" + f.relative_to(d).as_posix())
make("demo", "demo")
make("bad", "badplug", tamper=True)
make("clash", "fservbot")
# As the release makes it, its modules compiled (scripts/build_release.py).
sys.path.insert(0, str(Path(P.__file__).parent / "scripts"))
import build_release as BR, tempfile
if P._mpy_cross_cmd()[0]:
    for name, hurt in (("comp", ""), ("hurt", "x")):
        make(name, name)
        d = out / (name + "-pack")
        with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(out / (name + "-pack-1.0.zip"), "a") as zf:
            for f in BR.compiled(d, json.loads((d / "pack.json").read_text()), Path(t)):
                zf.writestr(d.name + "/" + f.relative_to(t).as_posix(), f.read_bytes() + (hurt.encode() if f.suffix == ".mpy" else b""))
with zipfile.ZipFile(out / "climb.zip", "w") as zf:
    zf.writestr("../evil.txt", "x")
`, root], { encoding: "utf8" });
    check("test packs made", mk.status === 0, mk.stderr);
    const zipOf = (n) => new Uint8Array(fs.readFileSync(path.join(root, n)));
    const repl = board(root);
    try {
      await R.prepare(repl, 8000);
      const st = await R.cardStatus(repl);
      check("card status: present, its size, what's in each folder", st.present && st.total > 0 && st.free > 0
            && JSON.stringify(st.dirs.shared) === "[130,2]" && st.dirs.tools[1] === 1 && st.dirs[""][1] === 1, JSON.stringify(st));
      const known = { core: ["rrc", "barkeep", "fserv"], builtin: ["fservbot", "stumpid"] };
      const demo = await R.packFrom(await R.readZip(zipOf("demo-pack-1.0.zip")), known);
      check("a pack: read and checked, its parts sorted out", demo.plan && demo.plan.plugins.map((f) => f.path).join() === "demo/install.py"
            && demo.plan.card.map((f) => f.path).sort().join() === "home/banner.txt,tools/demo/README.md,tools/demo/thing.bin"
            && demo.plan.theme.name === "demo", JSON.stringify(demo.error || demo.plan && demo.plan.card.map((f) => f.path)));
      const bad = await R.packFrom(await R.readZip(zipOf("bad-pack-1.0.zip")), known);
      check("a pack with a file changed after it was hashed: refused", bad.error && /changed since/.test(bad.error), JSON.stringify(bad.error));
      const clash = await R.packFrom(await R.readZip(zipOf("clash-pack-1.0.zip")), known);
      check("a pack replacing a built-in plugin: refused", clash.error && /built-in plugin/.test(clash.error), JSON.stringify(clash.error));
      let zerr = null;
      try { await R.readZip(zipOf("climb.zip")); } catch (e) { zerr = e; }
      check("a zip with a path that climbs out: refused whole", zerr && /climbs out/.test(zerr.message), zerr && zerr.message);
      const Q = demo.plan.questions;
      check("a pack's questions: its own settings only (DEMO_...), the Stump's refused (CHAIN_SECRET, WIFI_PASS, another prefix)",
            Q.length === 1 && Q[0].prompts.map((q) => q.key).join() === "DEMO_ON,DEMO_ROOM,DEMO_EVERY"
            && demo.plan.refused.sort().join() === "CHAIN_SECRET,OTHER_THING,WIFI_PASS", JSON.stringify([Q, demo.plan.refused]));
      let pv = R.packValues(Q, {}, {});
      check("... nothing changed, nothing on the board: the shown one's default written, the optional ones left to the plugin",
            JSON.stringify(pv.values) === '{"DEMO_ON":"off"}', JSON.stringify(pv));
      pv = R.packValues(Q, { DEMO_ON: { value: "on", touched: true } }, { DEMO_ON: "off", DEMO_ROOM: "kept" });
      check("... changed here: written; one already on the board and not changed: kept", JSON.stringify(pv.values) === '{"DEMO_ON":"on"}', JSON.stringify(pv));
      pv = R.packValues(Q, {}, { DEMO_ON: "on" });
      check("... a reinstall with nothing changed: nothing written (on stays on)", JSON.stringify(pv.values) === "{}", JSON.stringify(pv));
      check("... checked: a choice from its options, a whole number in its range",
            /one of off, on/.test(R.packValues(Q, { DEMO_ON: { value: "maybe", touched: true } }, {}).error || "")
            && /whole number/.test(R.packValues(Q, { DEMO_EVERY: { value: "ten", touched: true } }, {}).error || "")
            && /10 to 3600/.test(R.packValues(Q, { DEMO_EVERY: { value: "5", touched: true } }, {}).error || "")
            && R.packValues(Q, { DEMO_EVERY: { value: "120", touched: true } }, { DEMO_ON: "on" }).values.DEMO_EVERY === 120);
      fs.mkdirSync(path.join(root, "demo"), { recursive: true });
      fs.writeFileSync(path.join(root, "demo/install.mpy"), "stale compiled copy");
      await R.installPack(repl, demo.plan);
      const th = JSON.parse(fs.readFileSync(path.join(root, "themes.json"), "utf8"));
      fs.writeFileSync(path.join(root, "config.py"), "NODE_NAME = 'Demo'\nDEMO_ROOM = 'kept'\n");
      for (const f of ["settings.py", "store.py", "lora_boards.py"]) fs.copyFileSync(path.join(FW, f), path.join(root, f));
      const cur = await R.packCurrent(repl, ["DEMO_ON", "DEMO_ROOM", "DEMO_EVERY"]);
      check("its settings on the board read (only what's there)", JSON.stringify(cur) === '{"DEMO_ROOM":"kept"}', JSON.stringify(cur));
      const wv = R.packValues(Q, { DEMO_ON: { value: "on", touched: true } }, cur);
      await R.writeSettings(repl, wv.values);
      const cfgD = fs.readFileSync(path.join(root, "config.py"), "utf8");
      check("... the answer written into config.py, what was there kept, nothing of the Stump's touched",
            /DEMO_ON = 'on'/.test(cfgD) && /DEMO_ROOM = 'kept'/.test(cfgD) && /NODE_NAME = 'Demo'/.test(cfgD) && !/pwned|CHAIN_SECRET|WIFI_PASS/.test(cfgD), cfgD);
      check("installed: the plugin on the flash (no README, no plugin.json), an old compiled copy gone",
            fs.existsSync(path.join(root, "demo/install.py")) && !fs.existsSync(path.join(root, "demo/README.md"))
            && !fs.existsSync(path.join(root, "demo/plugin.json")) && !fs.existsSync(path.join(root, "demo/install.mpy")));
      check("... its tools in their section, its home files, its theme",
            fs.readFileSync(path.join(card, "tools/demo/thing.bin")).length === 5120 && fs.existsSync(path.join(card, "home/banner.txt"))
            && th.demo && th.demo.colors["--bg"] === "#000");
      // Its pack recorded, listed, removed (1.0.0-beta.75).
      const rec = JSON.parse(fs.readFileSync(path.join(root, "demo/" + R.PACK_MARK), "utf8"));
      check("installed: its pack recorded in its folder (version, Tools section, home files, theme)",
            rec.pack === "demo" && rec.version === "1.0" && rec.plugins.join() === "demo" && rec.tools.join() === "tools/demo"
            && rec.home.join() === "banner.txt" && rec.theme === "demo", JSON.stringify(rec));
      check("... with its questions as its settings, for its section of /admin (1.0.0-beta.117)",
            (rec.settings || []).map((q) => q.key).join() === "DEMO_ON,DEMO_ROOM,DEMO_EVERY"
            && rec.settings.every((q) => q.type && "default" in q), JSON.stringify(rec.settings));
      let have = await R.listPacks(repl, ["fservbot", "stumpid"]);
      check("its packs read: the pack, with its record; nothing of the Stump's own", have.length === 1 && have[0].name === "demo"
            && have[0].record.version === "1.0" && have[0].plugins.join() === "demo", JSON.stringify(have));
      fs.mkdirSync(path.join(card, "plugins/demo"), { recursive: true });
      fs.writeFileSync(path.join(card, "plugins/demo/data.json"), "{}");
      const big = new Uint8Array(60000);
      for (let i = 0; i < big.length; i++) big[i] = (i * 7919 + 13) & 255;
      fs.writeFileSync(path.join(card, "plugins/demo/big.bin"), big);
      const ls = await R.listPackData(repl, have[0]);
      check("its saved data listed with sizes, for the backup question (1.0.0-beta.117): only plugins/demo",
            JSON.stringify(ls.map((f) => f.path + ":" + f.size).sort()) === JSON.stringify(["plugins/demo/big.bin:60000", "plugins/demo/data.json:2"]),
            JSON.stringify(ls));
      const prog = [];
      const bk = await R.readPackData(repl, have[0], (d, t, p) => prog.push([d, t]), ls);
      check("... read back whole, one file at a time in pieces (1.0.0-beta.117), with progress",
            bk["plugins/demo/data.json"] === "e30=" && Buffer.from(bk["plugins/demo/big.bin"], "base64").equals(Buffer.from(big))
            && Object.keys(bk).length === 2 && prog.length >= 4 && prog[prog.length - 1][0] === 60002 && prog[0][1] === 60002,
            JSON.stringify(prog));
      fs.unlinkSync(path.join(card, "plugins/demo/big.bin"));
      await R.removePack(repl, have[0], false);
      check("removed, what it keeps kept: the plugin gone; its data, Tools section, home file and theme stay",
            !fs.existsSync(path.join(root, "demo")) && fs.existsSync(path.join(card, "plugins/demo/data.json"))
            && fs.existsSync(path.join(card, "tools/demo/thing.bin")) && fs.existsSync(path.join(card, "home/banner.txt"))
            && JSON.parse(fs.readFileSync(path.join(root, "themes.json"), "utf8")).demo);
      check("... and not listed any more", (await R.listPacks(repl, ["fservbot", "stumpid"])).length === 0);
      await R.installPack(repl, demo.plan);
      have = await R.listPacks(repl, ["fservbot", "stumpid"]);
      await R.removePack(repl, have[0], true);
      check("removed with what it keeps: its data, Tools section, home file and theme gone too",
            !fs.existsSync(path.join(root, "demo")) && !fs.existsSync(path.join(card, "plugins/demo"))
            && !fs.existsSync(path.join(card, "tools/demo")) && !fs.existsSync(path.join(card, "home/banner.txt"))
            && !JSON.parse(fs.readFileSync(path.join(root, "themes.json"), "utf8")).demo);
      // A tampered record (1.0.0-beta.84): it could have emptied the card.
      // Only the pack's own places go; everything else stays. Every entry is
      // relative, so even without the fix this reaches no further than the
      // test's own folder (never "/").
      await R.installPack(repl, demo.plan);
      const crafted = { pack: "demo", version: "1.0", plugins: ["demo"], theme: { x: 1 },
                        tools: ["tools/", "tools", "tools/..", "tools/../home", "tools/provisioner", "tools/firefly", "../shared", "", "tools/demo"],
                        home: ["", ".", "..", "../", "../tools/provisioner/provisioner.py", "sub/dir", ".hidden", "banner.txt"] };
      fs.writeFileSync(path.join(root, "demo/" + R.PACK_MARK), JSON.stringify(crafted));
      const keep = ["home/index.html", "home/sub/dir", "home/.hidden", "tools/provisioner/provisioner.py", "tools/firefly/README.md", "notes.txt"];
      for (const k of keep) { fs.mkdirSync(path.dirname(path.join(card, k)), { recursive: true }); fs.writeFileSync(path.join(card, k), "mine"); }
      have = await R.listPacks(repl, ["fservbot", "stumpid"]);
      await R.removePack(repl, have[0], true);
      check("a tampered pack record: only the pack's own places go (its plugin, tools/demo, home/banner.txt); the rest of the card and the flash stay",
            !fs.existsSync(path.join(root, "demo")) && !fs.existsSync(path.join(card, "tools/demo")) && !fs.existsSync(path.join(card, "home/banner.txt"))
            && keep.every(k => fs.existsSync(path.join(card, k))) && fs.existsSync(path.join(root, "config.py")),
            keep.filter(k => !fs.existsSync(path.join(card, k))));
      for (const k of keep) fs.rmSync(path.join(card, k));
      await R.installPack(repl, demo.plan);
      // The Tools page.
      const tools = [["tools/provisioner/provisioner.py", "print('p')\n"], ["tools/provisioner/Stump-1.0.0-beta.9.zip", "new zip"],
                     ["tools/firefly/README.md", "# FireFly\n"]].map(([p, d]) => ({ path: p, data: new Uint8Array(Buffer.from(d)), sha256: sha(Buffer.from(d)) }));
      const ft = await R.fillTools(repl, tools);
      check("the Tools page filled; the older firmware zip gone", ft.byReader.length === 0
            && fs.readFileSync(path.join(card, "tools/provisioner/Stump-1.0.0-beta.9.zip"), "utf8") === "new zip"
            && !fs.existsSync(path.join(card, "tools/provisioner/Stump-1.0.0-beta.1.zip")) && fs.existsSync(path.join(card, "tools/firefly/README.md")));
      // A WROVER's voice engines (1.0.0-beta.175): off the board, onto its card.
      const W = (n) => path.join(root, "web", n), C = (n) => path.join(card, "web", n), E = (d) => ({ data: new Uint8Array(Buffer.from(d)), sha256: sha(Buffer.from(d)) });
      fs.mkdirSync(path.join(root, "web"), { recursive: true });
      fs.mkdirSync(path.join(card, "web"), { recursive: true });
      fs.writeFileSync(W("opus.wasm"), "opus engine ".repeat(900)); fs.writeFileSync(W("codec2.wasm"), "codec2 old"); fs.writeFileSync(W("opus.js"), "js");
      fs.writeFileSync(C("codec2.wasm"), "something cut short");
      const ov = await R.enginesOver(repl);
      check("the voice engines over to the card: whole there, a damaged one there replaced, gone from the board; the rest of web/ stays",
            ov.card && ov.moved.length === 2 && fs.readFileSync(C("opus.wasm"), "utf8") === "opus engine ".repeat(900) && fs.readFileSync(C("codec2.wasm"), "utf8") === "codec2 old"
            && !fs.existsSync(W("opus.wasm")) && !fs.existsSync(W("codec2.wasm")) && fs.existsSync(W("opus.js")) && fs.readdirSync(path.join(card, "web")).length === 2, JSON.stringify(ov));
      const upd = [Object.assign({ path: "web/codec2.wasm" }, E("codec2 new")), Object.assign({ path: "web/opus.js" }, E("js 2"))];
      fs.writeFileSync(W("codec2.wasm"), "codec2 old");
      const ec = await R.enginesToCard(repl, { machine: "Generic ESP32 module with SPIRAM with ESP32" }, upd);
      check("an update: a new engine goes to the card, never to the board; the other files are left to copy",
            ec.card && ec.files.length === 1 && ec.files[0].path === "web/opus.js" && fs.readFileSync(C("codec2.wasm"), "utf8") === "codec2 new" && !fs.existsSync(W("codec2.wasm")));
      const s3 = await R.enginesToCard(repl, { machine: "Generic ESP32S3 module with Octal-SPIRAM with ESP32S3" }, upd);
      check("... an S3-CAM has the room: on the board, as before", s3.files.length === 2 && !s3.card);
      // The pack's compiled modules, when they're for this board and of these sources.
      const good = Object.assign({}, demo.plan, { mpy: "6.3", plugins: demo.plan.plugins.map((f) => Object.assign({}, f, { mpy: Object.assign({ path: f.path.replace(/py$/, "mpy") }, E("M")) })) });
      await R.installPack(repl, good, null, "6.3");
      check("a pack with compiled modules for this board: those, and no source beside them", fs.existsSync(path.join(root, "demo/install.mpy")) && !fs.existsSync(path.join(root, "demo/install.py")));
      await R.installPack(repl, good, null, "6.2");
      check("... for another MicroPython: the source, and no compiled copy beside it", !fs.existsSync(path.join(root, "demo/install.mpy")) && fs.existsSync(path.join(root, "demo/install.py")));
      if (fs.existsSync(path.join(root, "comp-pack-1.0.zip"))) {
        const cp = (await R.packFrom(await R.readZip(zipOf("comp-pack-1.0.zip")), known)).plan, hp = (await R.packFrom(await R.readZip(zipOf("hurt-pack-1.0.zip")), known)).plan;
        check("a release's zip: its compiled modules read, each checked; one that doesn't match isn't used, its source is",
              cp.mpy === "6.3" && cp.plugins.filter((f) => /\.py$/.test(f.path)).every((f) => f.mpy && /\.mpy$/.test(f.mpy.path)) && hp.plugins.every((f) => !f.mpy), JSON.stringify(cp.plugins.map((f) => [f.path, !!f.mpy])));
      } else check("mpy-cross here, for a release's zip", false);
      // TribeNet keeps the gate: said before it's removed.
      const gate = { name: "tribenet", plugins: ["tribenet"] }, FJ = path.join(root, "frontier.json");
      const g0 = await R.keepsGate(repl, gate);
      fs.writeFileSync(FJ, JSON.stringify({ by: "tribenet", lobby: {} }));
      check("whether a pack keeps this Stump's gate: only in a tribe, only that pack", !g0 && await R.keepsGate(repl, gate) && !(await R.keepsGate(repl, { name: "demo", plugins: ["demo"] })));
      fs.rmSync(FJ);
      const n1 = await R.wipeCard(repl, "shared");
      check("wipe the shared files: they go, the folder stays, the rest stays", n1 === 2 && fs.existsSync(path.join(card, "shared"))
            && fs.readdirSync(path.join(card, "shared")).length === 0 && fs.existsSync(path.join(card, "tools/demo/thing.bin")), n1);
      const n2 = await R.wipeCard(repl, "all");
      check("wipe the whole card: nothing left on it; the flash untouched", n2 > 3 && fs.readdirSync(card).length === 0
            && fs.existsSync(path.join(root, "demo/install.py")), n2 + " " + fs.readdirSync(card));
      fs.rmSync(card, { recursive: true, force: true });
      const none = await R.cardStatus(repl);
      fs.writeFileSync(path.join(root, "web/opus.wasm"), "here");
      const nc = await R.enginesToCard(repl, { machine: "ESP32" }, [{ path: "web/opus.wasm", data: new Uint8Array(4), sha256: "0" }]);
      check("no card: the voice engines stay on the board", !nc.card && nc.files.length === 1 && fs.existsSync(path.join(root, "web/opus.wasm")), JSON.stringify(nc.card));
      let nerr = null;
      try { await R.wipeCard(repl, "all"); } catch (e) { nerr = e; }
      check("no card: status says so, a wipe says so", none.present === false && nerr && /No SD card/.test(nerr.message), JSON.stringify(none));
    } catch (e) {
      check("the card on a board: ran through", false, e.stack + (e.traceback ? "\n" + e.traceback : ""));
    } finally { repl.stop(); R.CARD.root = "/sd"; }
  }

  // -- an update removes the files the release no longer has (1.0.0-beta.74) ---
  {
    const root = path.join(SCRATCH, "retired");
    fs.rmSync(root, { recursive: true, force: true });
    fs.mkdirSync(path.join(root, "lib"), { recursive: true });
    fs.mkdirSync(path.join(root, "meter"), { recursive: true });
    fs.mkdirSync(path.join(root, "fservbot"), { recursive: true });
    for (const [p, d] of [["flasher_ui.mpy", "old"], ["lib/ed25519_fast_xtensawin.mpy", "old"], ["config.py", "NODE_NAME = 'Kept'\n"],
                          ["rooms.json", "{}"], ["meter/install.py", "def setup(s):\n pass\n"], ["meter/old.py", "a pack's"],
                          ["fservbot/install.mpy", "x"], ["fservbot/gone.mpy", "old"]])
      fs.writeFileSync(path.join(root, p), d);
    const repl = board(root);
    try {
      await R.prepare(repl, 8000);
      const gone = await R.removeRetired(repl, ["flasher_ui.py", "flasher_ui.mpy", "lib/ed25519_fast_xtensawin.mpy",
                                                "meter/old.py", "fservbot/gone.mpy"], ["fservbot", "stumpid"]);
      check("an update: the files the release no longer has go (a .mpy, one in a folder, one in a built-in plugin)",
            !fs.existsSync(path.join(root, "flasher_ui.mpy")) && !fs.existsSync(path.join(root, "lib/ed25519_fast_xtensawin.mpy"))
            && !fs.existsSync(path.join(root, "fservbot/gone.mpy")) && gone.length === 3, JSON.stringify(gone));
      check("... its settings, its data and a pack's own file stay",
            fs.existsSync(path.join(root, "config.py")) && fs.existsSync(path.join(root, "rooms.json"))
            && fs.readFileSync(path.join(root, "meter/old.py"), "utf8") === "a pack's" && fs.existsSync(path.join(root, "fservbot/install.mpy")));
      check("... nothing to remove: nothing asked of the board", (await R.removeRetired(repl, [], [])).length === 0);
    } catch (e) {
      check("retired files on a board: ran through", false, e.stack + (e.traceback ? "\n" + e.traceback : ""));
    } finally { repl.stop(); }
  }

  // -- the identity keepsake (1.0.0-beta.76) --------------------------------------
  {
    const root = path.join(SCRATCH, "identity");
    fs.rmSync(root, { recursive: true, force: true });
    fs.mkdirSync(path.join(root, "rns"), { recursive: true });
    const mine = crypto.randomBytes(64), mail = crypto.randomBytes(64);
    fs.writeFileSync(path.join(root, "rns/identity"), mine);
    fs.writeFileSync(path.join(root, "pn_mailbox_identity"), mail);
    const repl = board(root);
    try {
      await R.prepare(repl, 8000);
      const files = await R.readIdentity(repl);
      check("a board's identity read: its keys and its mailbox", files && Buffer.from(files["rns/identity"]).equals(mine)
            && Buffer.from(files["pn_mailbox_identity"]).equals(mail));
      const text = await R.keepsake(files, "Bob's Glitch", "1.0.0-beta.76");
      const kp = path.join(SCRATCH, "Bob.stump-identity");
      fs.writeFileSync(kp, text);
      const py = require("child_process").spawnSync("python3", ["-c",
        "import sys; sys.path.insert(0, sys.argv[2]); import provisioner as P; f, n = P.read_identity_source(sys.argv[1]);" +
        " print(n, f['rns/identity'].hex(), P.identity_fingerprint(f))", kp, path.join(__dirname, "../..")], { encoding: "utf8" });
      check("... saved as the Provisioner saves it: it reads the file, the same identity and fingerprint",
            py.status === 0 && py.stdout.trim() === "Bob's Glitch " + mine.toString("hex") + " " + (await R.identityFingerprint(files)), py.stdout + py.stderr);
      const other = crypto.randomBytes(64);
      const pk = require("child_process").spawnSync("python3", ["-c",
        "import sys; sys.path.insert(0, sys.argv[2]); import provisioner as P; sys.stdout.buffer.write(P.keepsake_bytes({'rns/identity': bytes.fromhex(sys.argv[1])}, 'Gearn'))",
        other.toString("hex"), path.join(__dirname, "../..")]);
      const back = R.readKeepsake(pk.stdout.toString("utf8"));
      check("... and the Provisioner's keepsake reads here", back.files && Buffer.from(back.files["rns/identity"]).equals(other) && back.name === "Gearn",
            JSON.stringify(back.error || back.name));
      await R.putIdentity(repl, back.files);
      check("brought back onto the board: its identity there, the mailbox left from the other Stump gone",
            fs.readFileSync(path.join(root, "rns/identity")).equals(other) && !fs.existsSync(path.join(root, "pn_mailbox_identity")));
      check("a file that isn't one, or damaged: said", /isn't a saved/.test(R.readKeepsake("{}").error)
            && /isn't whole/.test(R.readKeepsake(JSON.stringify({ stump_identity: 1, files: { "rns/identity": "AAAA" } })).error));
      check("its file name, from the Stump's name (no characters a disk refuses)", R.keepsakeName('Bob/s "Glitch"') === "Bob_s _Glitch_.stump-identity");
      // A garbled read (1.0.0-beta.84: a CAM's serial): thrown, never taken
      // as no identity. A flipped character in the file, then an answer cut short.
      const realRun = repl.run.bind(repl);
      for (const [what, garble] of [["the file", o => o.replace(/ID\{"rns\/identity": \["(.)/, (m, c) => 'ID{"rns/identity": ["' + (c === "A" ? "B" : "A"))],
                                    ["the board's answer", o => o.replace(/ID\{.*/, 'ID{"rns/ident')]]) {
        repl.run = async (code) => { const o = await realRun(code); return /^ID\{/m.test(o) ? garble(o) : o; };
        let err = null, got = "none";
        try { got = await R.readIdentity(repl); } catch (e) { err = e; }
        repl.run = realRun;
        check("a garbled read of a board's identity (" + what + "): thrown, not taken as none", err && err.unreadable && /nothing changed/.test(err.message), err ? err.message : got);
      }
      check("... the same identity with another mailbox key isn't the same (it is saved first)",
            await R.sameIdentity({ "rns/identity": other }, { "rns/identity": other })
            && !(await R.sameIdentity({ "rns/identity": other, "pn_mailbox_identity": mail }, { "rns/identity": other, "pn_mailbox_identity": Buffer.alloc(64, 7) }))
            && !(await R.sameIdentity({ "rns/identity": other, "pn_mailbox_identity": mail }, { "rns/identity": other })));
    } catch (e) {
      check("the identity on a board: ran through", false, e.stack + (e.traceback ? "\n" + e.traceback : ""));
    } finally { repl.stop(); }
  }

  // -- the Heltec's Wi-Fi: RNode serial commands, to a fake RNode ---------------
  {
    function fakeRNode(opts) {
      opts = opts || {};
      const eeprom = new Uint8Array(256).fill(0xFF), cfg = new Uint8Array(0x50).fill(0xFF), sent = [];
      eeprom[0xBA] = 0x00;
      const out = new R.KissReader();
      const io = { sent: sent, reader: new R.KissReader(), sleep: (ms) => R.sleep(Math.min(ms, 5)), reset: false };
      function reply(cmd, data) { io.reader.feed(R.kissFrame(cmd, Array.from(data))); }
      const handle = new R.KissReader();
      handle._got = function (f) {
        sent.push(f);
        const d = f.data;
        if (opts.silent) return;
        if (f.cmd === 0x08 && d[0] === 0x73) reply(0x08, [0x46]);
        else if (f.cmd === 0x50) reply(0x50, [1, 82]);
        else if (f.cmd === 0x51) reply(0x51, eeprom);
        else if (f.cmd === 0x6D) { if (!opts.old) reply(0x6D, cfg); }
        else if (f.cmd === 0x6B) { cfg.fill(0xFF, 0x00, 0x21); d.forEach((b, i) => { if (i < 33) cfg[i] = b; }); }
        else if (f.cmd === 0x6C) { cfg.fill(0xFF, 0x21, 0x42); d.forEach((b, i) => { if (i < 33) cfg[0x21 + i] = b; }); }
        else if (f.cmd === 0x84) { if (!opts.dropIp) d.forEach((b, i) => { cfg[0x42 + i] = b; }); }
        else if (f.cmd === 0x85) d.forEach((b, i) => { cfg[0x46 + i] = b; });
        else if (f.cmd === 0x6A) eeprom[0xBA] = d[0];
        else if (f.cmd === 0x55 && d[0] === 0xF8) io.reset = true;
      };
      io.write = async (u8) => { handle.feed(u8); };
      return io;
    }
    check("KISS frames: FEND and FESC in the data escaped", Buffer.from(R.kissFrame(0x6B, [0x41, 0xC0, 0xDB])).toString("hex") === "c06b41dbdcdbddc0");
    let plan = R.heltecWifiPlan({ ssid: "Café du Coin 192.168.4.1", psk: "", ip: "192.168.4.200" });
    check("the Heltec's Wi-Fi: an open Wi-Fi, its name (UTF-8) and address (192 escaped: it is the frame marker), as rnodeconf sends them",
          !plan.error && plan.open && plan.frames.length === 5 && plan.frames[0][1] === 0x6B && plan.frames[1][1] === 0x6C
          && Buffer.from(plan.frames[1]).toString("hex") === "c06c00c0" && Buffer.from(plan.frames[2]).toString("hex") === "c084dbdca804c8c0"
          && Buffer.from(plan.frames[4]).toString("hex") === "c06a01c0", JSON.stringify(plan.error));
    check("... checked: a name too long, a short password, an address that isn't one",
          /1 to 32/.test(R.heltecWifiPlan({ ssid: "x".repeat(33), ip: "192.168.4.200" }).error)
          && /8 to 32/.test(R.heltecWifiPlan({ ssid: "Home", psk: "short", ip: "192.168.0.222" }).error)
          && /looks like/.test(R.heltecWifiPlan({ ssid: "Home", ip: "192.168.4" }).error));
    let io = fakeRNode();
    let res = await R.heltecSetWifi(io, plan);
    check("set up on an RNode: it said hello, kept the name, the address, open, station mode; then restarted",
          res.ok && res.fw === "1.82" && res.after.ssid === "Café du Coin 192.168.4.1" && res.after.ip === "192.168.4.200"
          && res.after.hasPsk === false && res.after.mode === "station" && res.after.nm === "255.255.255.0" && io.reset
          && res.before.ssid === "" && res.before.mode === "off", JSON.stringify(res));
    plan = R.heltecWifiPlan({ ssid: "Home Net", psk: "pa'ss1234", ip: "192.168.0.222" });
    io = fakeRNode();
    res = await R.heltecSetWifi(io, plan);
    check("... the home Wi-Fi, with its password", res.ok && res.after.hasPsk === true && res.after.ip === "192.168.0.222");
    io = fakeRNode({ dropIp: true });
    res = await R.heltecSetWifi(io, R.heltecWifiPlan({ ssid: "X", ip: "192.168.4.200" }));
    check("... settings that didn't stick: not ok, no restart", !res.ok && !io.reset, JSON.stringify(res.after));
    let err = null;
    try { await R.heltecSetWifi(fakeRNode({ old: true }), R.heltecWifiPlan({ ssid: "X", ip: "192.168.4.200" })); } catch (e) { err = e; }
    check("an RNode firmware without Wi-Fi settings: says to update it first", err && /doesn't take Wi-Fi settings/.test(err.message), err && err.message);
    err = null;
    try { await R.heltecSetWifi(fakeRNode({ silent: true }), R.heltecWifiPlan({ ssid: "X", ip: "192.168.4.200" })); } catch (e) { err = e; }
    check("something else on the port (no RNode hello): says which board to choose", err && /No answer from an RNode/.test(err.message), err && err.message);
  }

  const sum = R.bootSummary("ESP-ROM\r\nMicroPython v1.28.0 on 2026\r\nProject Stump -- Beta A (1.0.0-beta.38)\r\n[watchdog] armed: x\r\n" +
                            "WiFi unavailable (no AP)\r\nTraceback (most recent call last):\r\nOSError: [Errno 19] ENODEV\r\n[web] serving on 192.168.4.1:80\r\n");
  check("what it said at start, summed up", sum.release === "1.0.0-beta.38" && sum.micropython === "v1.28.0" && sum.serving
        && sum.problems.length === 2 && sum.notes.some((n) => /WiFi unavailable/.test(n)), JSON.stringify(sum));
  
  // -- the room an update takes (kit finding 15) -------------------------------
  {
    const f = (p, n, h) => ({ path: p, data: new Uint8Array(n), sha256: h || "a".repeat(64) });
    const files = [f("web/opus.wasm", 333000, "1".repeat(64)), f("rrc.mpy", 20000, "2".repeat(64)), f("new.mpy", 5000, "3".repeat(64))];
    const have = { files: { "web/opus.wasm": ["1".repeat(64), 333000], "rrc.mpy": ["9".repeat(64), 18000] }, free: 60000 };
    const plan = R.uploadPlan(files, have);
    check("an update's plan: opus.wasm already there and the same is skipped; the room it needs: what it adds + the largest + a margin",
          plan.skip.length === 1 && plan.write.length === 2 && plan.need === (0 + 8192) + 20480 + 16384 && !plan.short, JSON.stringify({ need: plan.need, short: plan.short }));
    const fresh = R.uploadPlan(files, { files: {}, free: 300000 });
    check("... with nothing there and 300 KB free: short (opus.wasm alone needs 333 KB)", fresh.short && fresh.need > 300000, fresh.need);
    // Not enough room even after the leftovers: said before anything is written.
    const said = [];
    const stub = { run: async (code) => {
      said.push(code);
      if (/print\('HAVE'/.test(code)) return 'HAVE{"files":{},"free":100000}';
      if (/GONE/.test(code)) return "GONE3";
      if (/print\('USE'/.test(code)) return 'USE{"bavard/":250000,"web/":540000,"rns/":90000,"config.py":4000}';
      throw new Error("wrote something: " + code.slice(0, 60));
    } };
    let err = null;
    try { await R.upload(stub, files); } catch (e) { err = e; }
    check("a full board: stopped before writing anything, and says what takes the room",
          err && /storage is full/.test(err.message) && /Nothing was written/.test(err.message) && /web\/ 527 KB/.test(err.message)
          && /bavard\/ 244 KB/.test(err.message) && /3 leftovers/.test(err.message) && !said.some((c) => /a2b_base64/.test(c)), err && err.message);
    // Filling up while writing (a board fuller than it said): plain words, the old one kept.
    const stub2 = { run: async (code) => {
      if (/print\('HAVE'/.test(code)) return 'HAVE{"files":{},"free":10000000}';
      if (/a2b_base64/.test(code)) throw new Error("Traceback (most recent call last):\nOSError: 28");
      return "";
    } };
    err = null;
    try { await R.upload(stub2, [f("web/opus.wasm", 4000, "1".repeat(64))]); } catch (e) { err = e; }
    check("OSError 28 while writing: \"the board's storage filled up\", which file, the old one still there",
          err && /storage filled up while writing web\/opus\.wasm/.test(err.message) && /old one is still there/.test(err.message), err && err.message);
  }
  // -- announce stamps made here (1.0.0-beta.95) ------------------------------
  {
    // The search itself: a found stamp checks with Node's own SHA-256.
    const material = new Uint8Array(crypto.randomBytes(90));
    const st = await R.findStamp(material, { cost: 16, workers: 0 });
    const d = crypto.createHash("sha256").update(Buffer.concat([Buffer.from(material), Buffer.from(st)])).digest();
    check("a stamp found here: 14 bytes, its SHA-256 after the material starts with the zero bits asked",
          st.length === 14 && d[0] === 0 && d[1] === 0, Buffer.from(st).toString("hex"));
    check("... and stampOk agrees (and refuses a wrong one)", (await R.stampOk(material, st, 16)) && !(await R.stampOk(material, new Uint8Array(14), 16)));
    for (const len of [40, 64, 90, 120]) {             // materials across the block boundaries
      const m = new Uint8Array(crypto.randomBytes(len)), s2 = await R.findStamp(m, { cost: 10, workers: 0 });
      check("... a material of " + len + " bytes", await R.stampOk(m, s2, 10));
    }
    // On a pretend board that lists three destinations and has one stamp already.
    const root = path.join(SCRATCH, "stamps");
    fs.rmSync(root, { recursive: true, force: true });
    fs.mkdirSync(path.join(root, "rns"), { recursive: true });
    const wanted = {}, have = {};
    const mats = [0, 1, 2].map(() => crypto.randomBytes(90));
    mats.forEach((m, i) => { wanted[crypto.randomBytes(16).toString("hex")] = m.toString("hex"); });
    const keys = Object.keys(wanted);
    have[keys[0]] = Buffer.from(await R.findStamp(new Uint8Array(mats[0]), { cost: 12, workers: 0 })).toString("hex");
    have["ffffffffffffffffffffffffffffffff"] = "00".repeat(14);     // another identity's: kept as it is
    fs.writeFileSync(path.join(root, "rns/stamps_wanted.json"), JSON.stringify(wanted));
    fs.writeFileSync(path.join(root, "rns/stamps.json"), JSON.stringify(have));
    const repl = board(root, ["--running"]);
    try {
      await R.prepare(repl, 8000);
      const seen = [];
      const res = await R.makeStamps(repl, (i, n, dest, tries) => seen.push([i, n, dest]), { cost: 12, workers: 0 });
      check("makeStamps: the board's list read, the two missing made, the one it had kept",
            res.listed === 3 && res.made === 2 && res.had === 1, JSON.stringify(res));
      const after = JSON.parse(fs.readFileSync(path.join(root, "rns/stamps.json"), "utf8"));
      let good = 0;
      for (let i = 0; i < 3; i++) if (await R.stampOk(new Uint8Array(mats[i]), Buffer.from(after[keys[i]] || "", "hex"), 12)) good++;
      check("... rns/stamps.json on the board has all three, each one checks", good === 3, JSON.stringify(after));
      check("... and what else was in it is kept", after["ffffffffffffffffffffffffffffffff"] === "00".repeat(14));
      check("... progress said for each one made", seen.some((x) => x[0] === 0) && seen.some((x) => x[0] === 1) && seen.every((x) => x[1] === 2));
      const again = await R.makeStamps(repl, null, { cost: 12, workers: 0 });
      check("again: nothing missing, nothing written", again.made === 0 && again.had === 3, JSON.stringify(again));
      fs.rmSync(path.join(root, "rns/stamps_wanted.json"));
      const none = await R.makeStamps(repl, null, { cost: 12, workers: 0 });
      check("a board with no list yet (it hasn't started once): nothing done, said as listed 0", none.listed === 0 && none.made === 0);
    } finally { repl.stop(); }
    const sum = R.bootSummary("[web] serving\n[stamps] 5 destination(s) to announce, 0 stamped\n[stamps] 6 destination(s) to announce, 0 stamped\n");
    check("bootSummary: the Stump's last announce count", sum.stamps && sum.stamps.listed === 6 && sum.stamps.stamped === 0, JSON.stringify(sum.stamps));
    check("... none said: null", R.bootSummary("[web] serving\n").stamps === null);
  }
  {
    // HTTPS from your own CA (1.0.0-beta.130): the Provisioner's --make-ca,
    // --issue-cert and --install-cert, in the browser; the same files.
    const { X509Certificate } = crypto;
    const ca = await R.makeCA();
    const xc = new X509Certificate(ca.cert);
    check("makeCA: a CA, 10 years, its key PKCS#8", xc.ca && /BEGIN PRIVATE KEY/.test(ca.key) && /^Stump CA \d{4}-\d\d-\d\d [0-9a-f]{4}$/.test(ca.name)
          && Math.round((Date.parse(xc.validTo) - Date.now()) / 864e5) === 3650, xc.validTo);
    const c = await R.loadCA(ca.cert, ca.key);
    const leaf = await R.issueCert(c, ["192.168.0.10", "192.168.6.1", "192.168.0.10", null], "qwerty");
    const x = new X509Certificate(leaf.fullchain);
    const span = (Date.parse(x.validTo) - Date.parse(x.validFrom)) / 864e5;
    check("issueCert: signed by the CA, for both addresses once each", x.checkIssued(xc) && x.verify(xc.publicKey)
          && x.subjectAltName === "IP Address:192.168.0.10, IP Address:192.168.6.1" && !x.ca, x.subjectAltName);
    check("... under Apple's 825 days, a server certificate", span < 825 && span > 823, span);
    check("... the chain: the Stump's, then the CA's", (leaf.fullchain.match(/BEGIN CERTIFICATE/g) || []).length === 2
          && leaf.fullchain.trim().endsWith(ca.cert.trim()));
    check("... what the board keeps", JSON.stringify(leaf.info.ips) === '["192.168.0.10","192.168.6.1"]' && leaf.info.host === null
          && Math.abs(leaf.info.not_after * 1000 - Date.parse(x.validTo)) < 2000, JSON.stringify(leaf.info));
    check("certInfo / installInfo: an address certificate", JSON.stringify(R.installInfo(leaf.fullchain)) === JSON.stringify(leaf.info));
    let msg = "";
    try { await R.loadCA(ca.cert, (await R.makeCA()).key); } catch (e) { msg = e.message; }
    check("loadCA: another CA's key refused", /isn't this CA's key/.test(msg), msg);
    msg = "";
    try { await R.loadCA(leaf.fullchain, leaf.key); } catch (e) { msg = e.message; }
    check("loadCA: a Stump's certificate isn't a CA", /isn't a CA/.test(msg), msg);
    msg = "";
    try { R.installInfo(ca.cert); } catch (e) { msg = e.message; }
    check("installInfo: a CA's certificate refused", /CA's own certificate/.test(msg) && /Give it a certificate/.test(msg), msg);
    msg = "";
    try { await R.issueCert(c, [null], ""); } catch (e) { msg = e.message; }
    check("issueCert: no address, nothing made", /no address/.test(msg), msg);
    // The Provisioner's CA, used here (STUMP_PYCA: made by tests/arborist_test.py)
    if (process.env.STUMP_PYCA) {
      const pc = fs.readFileSync(path.join(process.env.STUMP_PYCA, "ca.pem"), "utf8");
      const p = await R.loadCA(pc, fs.readFileSync(path.join(process.env.STUMP_PYCA, "ca-key.pem"), "utf8"));
      const l2 = await R.issueCert(p, ["10.1.2.3"], "LaBuche");
      check("the Provisioner's CA, here: its Stump's certificate checks", new X509Certificate(l2.fullchain).verify(new X509Certificate(pc).publicKey));
    }
    const out = path.join(SCRATCH, "jsca");
    fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(path.join(out, "ca.pem"), ca.cert);
    fs.writeFileSync(path.join(out, "ca-key.pem"), ca.key);
    // Onto a board: /tls/, the CA too
    const root = path.join(SCRATCH, "tls");
    const repl = board(root);
    try {
      await R.prepare(repl, 8000);
      await R.putCert(repl, leaf, ca.cert);
      const rd = (n) => fs.readFileSync(path.join(root, "tls", n), "utf8");
      check("putCert: the chain, its key, info.json and the CA on the board's /tls/",
            rd("fullchain.pem") === leaf.fullchain && rd("privkey.pem") === leaf.key && rd("ca.pem") === ca.cert
            && JSON.parse(rd("info.json")).ips.length === 2);
    } catch (e) { check("putCert: ran through", false, e.stack); }
    finally { repl.stop(); }
  }
  console.log("FAILURES: " + JSON.stringify(FAIL));
  process.exit(FAIL.length ? 1 : 0);
})();
