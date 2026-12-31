// Sealed DMs (1.0.0-beta.134, E4): the browser's e2e.js against the micro
// Reticulum (urns, what the Stumps run): a DM the browser seals opens
// there, signature checked; one sealed there opens here; tampering, the
// wrong key and a forged sender are refused. node tests/e2e/e2e_test.js
"use strict";
const path = require("path"), fs = require("fs"), cp = require("child_process");
const ROOT = path.resolve(__dirname, "..", "..");
globalThis.isSecureContext = true;
require(path.join(ROOT, "final_firmware", "web", "e2e.js"));
const E = globalThis.E2E;
const FAIL = [];
function check(n, c, i) { console.log((c ? "PASS " : "FAIL ") + n + (c ? "" : "  " + JSON.stringify(i === undefined ? "" : i).slice(0, 400))); if (!c) FAIL.push(n); }
function rns(cmd, arg) {
  const r = cp.spawnSync(process.env.PYTHON || "python3", [path.join(__dirname, "rns_side.py"), cmd], { input: JSON.stringify(arg || {}), encoding: "utf8" });
  if (r.status !== 0) throw new Error(r.stderr);
  return JSON.parse(r.stdout.trim().split("\n").pop());
}

function cat0(s) { return require("crypto").createHash("sha256").update(s).digest("hex"); }
(async () => {
  check("this runtime can seal (X25519, Ed25519)", await E.supported());
  const me = await E.newIdentity(), stump = rns("new");
  check("an identity: 64-byte public key, its LXMF address as the micro Reticulum works it out",
        me.pub.length === 64 && E.hex(await E.lxmfAddress(E.unhex(stump.pub))) === stump.address);
  const text = "Salut Rod, ça va ? ♪ — 🌲";
  const sealed = await E.seal(me, E.unhex(stump.pub), text);
  check("sealed: e2e1: then base64", E.isSealed(sealed) && !sealed.includes("Salut"), sealed.slice(0, 40));
  const opened = rns("open", { prv: stump.prv, sealed: sealed, sender_pub: E.hex(me.pub) });
  check("the micro Reticulum opens it: for its address, from mine, signature good, the text whole",
        opened.dest_ok && opened.src_ok && opened.sig_ok && opened.text === text && opened.title === "", opened);
  check("... an LXMF payload: [timestamp, title, content, fields]", Math.abs(opened.ts - Date.now() / 1000) < 60, opened.ts);

  // The other way: sealed by the micro Reticulum, opened here
  const from = rns("new");
  const back = rns("seal", { prv: from.prv, to_pub: E.hex(me.pub), text: "Bien reçu 🔒" });
  const got = await E.open(me, back.sealed, async (h) => h === from.address ? E.unhex(from.pub) : null);
  check("sealed by the micro Reticulum, opened in the browser, signature checked", got && got.text === "Bien reçu 🔒" && got.from === from.address, got);

  // Refusals
  const other = await E.newIdentity();
  check("not for me: null", (await E.open(other, sealed, async () => me.pub)) === null);
  let err = "";
  const raw = E.unb64(back.sealed.slice(5)); raw[raw.length - 5] ^= 1;
  try { await E.open(me, "e2e1:" + E.b64(raw), async () => E.unhex(from.pub)); } catch (e) { err = e.message; }
  // "alice, at this Stump" in the sealed part (1.0.0-beta.164)
  const at = { name: "Zoé", stump: "ab".repeat(16), sig: "cd".repeat(64) }, room = 287 - E.atSize(at);
  const lx = await E.open(me, await E.seal(me, me.pub, "x".repeat(room), 1000, at), async () => me.pub);
  const inside = await E.decryptWith(me, E.unb64((await E.seal(me, me.pub, "x", 1000, at)).slice(E.PREFIX.length)).slice(16)), fl = E.mpRead(inside.slice(80))[3];
  check("where they write from, in the message: name, Stump, signature", lx.text.length === room && Buffer.from(fl[0xfb] || "").toString() === "at"
        && Array.isArray(fl[0xfc]) && Buffer.from(fl[0xfc][0]).toString() === "Zoé" && E.hex(fl[0xfc][1]) === at.stump && E.hex(fl[0xfc][2]) === at.sig, fl);
  const len = async (t, a) => E.unb64((await E.seal(me, me.pub, t, 1000, a)).slice(E.PREFIX.length)).length;
  check("... and still one packet, as full as without it", await len("x".repeat(room), at) === await len("x".repeat(287)), [room, E.atSize(at)]);
  check("tampered: refused", /not for this key|decrypt/i.test(err) || err.length > 0, err);
  err = "";
  try { await E.open(me, back.sealed, async () => other.pub); } catch (e) { err = e.message; }
  check("a sender whose key doesn't match their address: refused", /doesn't match/.test(err), err);
  err = "";
  try { await E.open(me, back.sealed, async () => null); } catch (e) { err = e.message; }
  check("a sender unknown: refused (not shown as secure)", /unknown/.test(err), err);
  // A forged signature: sealed for me by someone claiming from's address
  const forger = await E.newIdentity();
  const fake = await E.seal(forger, me.pub, "I am from");
  err = "";
  try {
    const r2 = E.unb64(fake.slice(5));
    await E.open(me, fake, async () => E.unhex(from.pub));
  } catch (e) { err = e.message; }
  check("a forger's DM checked against someone else's key: refused", /doesn't match|bad signature/.test(err), err);

  const a = await E.safetyCode(me.pub, other.pub), b = await E.safetyCode(other.pub, me.pub);
  check("the safety code: the same from both sides, four groups of four digits", a === b && /^\d{4} \d{4} \d{4} \d{4}$/.test(a), [a, b]);
  check("... different for another pair", a !== await E.safetyCode(me.pub, forger.pub));
  check("a 400-character DM sealed: about 1.5 times bigger, under 1,100 characters",
        (await E.seal(me, other.pub, "x".repeat(400))).length < 1100, (await E.seal(me, other.pub, "x".repeat(400))).length);
  // The welcome portal's keys (1.0.0-beta.144): a login value and an unlock
  // value from the password; the identity locked and unlocked; the login
  // value the same without WebCrypto (/admin's reset on plain HTTP).
  const nodeCrypto = require("crypto");
  const te = new TextEncoder();
  check("SHA-256 without WebCrypto: as Node's, short and long",
        ["", "abc", "x".repeat(55), "y".repeat(64), "z".repeat(1000)].every((m) =>
          E.hex(E.jsSha256(te.encode(m))) === nodeCrypto.createHash("sha256").update(m).digest("hex")));
  check("PBKDF2 without WebCrypto: as Node's",
        E.hex(E.jsPbkdf2(te.encode("secret11"), te.encode("stump-login:rod"), 1000)) ===
        nodeCrypto.pbkdf2Sync("secret11", "stump-login:rod", 1000, 32, "sha256").toString("hex"));
  const lv = await E.loginValue(" Rod ", "secret11");
  check("the login value: PBKDF2-SHA256 of the password, salted with the nick (any case)",
        lv === nodeCrypto.pbkdf2Sync("secret11", "stump-login:rod", E.KDF_N, 32, "sha256").toString("hex") &&
        lv === await E.loginValue("rod", "secret11"), lv);
  const fresh = await E.newIdentity(true), v = await E.fromPassword("Rod", "secret11");
  const lk = await E.lock(fresh, v.unlock);
  const back2 = await E.unlock(lk, v.unlock);
  check("locked and unlocked: the same identity", back2 && E.hex(back2.pub) === E.hex(fresh.pub));
  check("... a wrong password doesn't open it", (await E.unlock(lk, (await E.fromPassword("Rod", "secret12")).unlock)) === null);
  check("... the unlock value isn't the login value (nothing sent opens it)",
        (await E.unlock(lk, await crypto.subtle.importKey("raw", E.unhex(lv), { name: "AES-GCM" }, false, ["decrypt"]))) === null);
  let held = true;
  try { await crypto.subtle.exportKey("pkcs8", back2.x.privateKey); } catch (e) { held = false; }
  check("... and held non-exportable once unlocked", !held);
  check("an unlocked identity seals and opens, both ways", (await E.open(back2, await E.seal(other, back2.pub, "hi"), async () => other.pub)).text === "hi"
        && (await E.open(other, await E.seal(back2, other.pub, "yo"), async () => back2.pub)).text === "yo");
  check("its private key is Reticulum's (64 bytes) and comes back as the same identity",
        E.hex((await E.fromRaw(await E.rawOf(fresh))).pub) === E.hex(fresh.pub));
  const v2 = await E.fromPassword("Rod", "newpass2"), lk2 = await E.relock(lk, v.unlock, v2.unlock);
  check("a new password: the same identity, locked again", E.hex((await E.unlock(lk2, v2.unlock)).pub) === E.hex(fresh.pub)
        && (await E.unlock(lk2, v.unlock)) === null);
  check("... not with a wrong old one", (await E.relock(lk, v2.unlock, v2.unlock)) === null);
  let guestHeld = true;
  try { await crypto.subtle.exportKey("pkcs8", (await E.newIdentity()).x.privateKey); } catch (e) { guestHeld = false; }
  check("a guest's identity is non-exportable", !guestHeld);
  // Voice notes (1.0.0-beta.158): whole, and in pieces of one LoRa packet
  const fs2 = 16 + 464, b64 = (r) => "e2e1:" + E.b64(r), them = E.unhex(stump.pub);
  const c2 = new Uint8Array(2250).map((_, i) => i * 7), opus = new Uint8Array(13400).map((_, i) => i * 5);
  const whole = rns("open", { prv: stump.prv, sealed: b64(await E.sealNote(me, them, { mode: 16, bits: opus }, "\u266a 15.0 s")), sender_pub: E.hex(me.pub) });
  check("a note sealed whole: LXMF's audio field, signature good", whole.sig_ok && whole.text === "\u266a 15.0 s" && whole.fields["7"][0] === 16 && whole.fields["7"][1] === E.hex(opus));
  for (const [mode, bits, most] of [[4, c2, 9], [16, opus, 52]]) {
    const ps = await E.sealPieces(me, them, { mode, bits }), got = ps.map((p) => rns("open", { prv: stump.prv, sealed: b64(p), sender_pub: E.hex(me.pub) }));
    check("mode " + mode + " in " + ps.length + " pieces, each fits one packet", ps.length <= most && ps.every((p) => p.length <= fs2), ps.map((p) => p.length));
    const part = (g) => mode === 16 ? g.fields["252"][4] : g.fields["7"][1];
    check("... numbered, signed, nothing lost", got.every((g, i) => g.sig_ok && g.fields["251"] === "vn" && g.fields["252"][1] === i && g.fields["252"][2] === ps.length
          && g.fields["252"][0] === got[0].fields["252"][0]) && got.map(part).join("") === E.hex(bits), got[0]);
    if (mode === 4) check("... each piece whole frames: a note of its own", got.every((g) => g.fields["7"][0] === 4 && part(g).length / 2 % 6 === 0));
  }
  const you = await E.newIdentity(), r1 = await E.openRaw(you, await E.sealNote(me, you.pub, { mode: 4, bits: c2 }, "x"), async () => me.pub);
  const r2 = await E.openRaw(you, (await E.sealPieces(me, you.pub, { mode: 16, bits: opus }))[1], async () => me.pub);
  check("opened in a browser: the note; a piece, its place", r1.voice.mode === 4 && E.hex(r1.voice.bits) === E.hex(c2) && r2.piece.i === 1 && r2.piece.mode === 16 && !r2.voice, r2);
  check("its length, from the sound itself", E.noteMs(4, c2) === 15000 && E.noteLabel(15000) === "\u266a 15.0 s" && E.noteMs(16, opus) === 0);
  const Opus = require(path.join(ROOT, "final_firmware", "web", "opus.js"));
  await Opus.load(fs.readFileSync(path.join(ROOT, "final_firmware", "web", "opus.wasm")));
  const real = Opus.encode(new Int16Array(16000 * 3).map((_, i) => Math.sin(i / 9) * 9000));
  check("... an Opus note's too, as opus.js says it", E.noteMs(16, real) === Math.floor(Opus.durationMs(real)) && Math.abs(E.noteMs(16, real) - 3000) < 100, [E.noteMs(16, real), Opus.durationMs(real)]);
  // By radio (1.0.0-beta.169): the recording cleaned up (web/voice.js), Opus smaller
  const Prep = require(path.join(ROOT, "final_firmware", "web", "voice.js"));
  const talk = (rate, secs, from, to) => Int16Array.from({ length: rate * secs }, (_, i) => {      // syllables between from and to, a hiss all along
    const t = i / rate, on = t > from && t < to && Math.sin(t * 9) > -0.3;
    return (on ? 7000 * Math.sin(2 * Math.PI * 180 * t) + 4000 * Math.sin(2 * Math.PI * 720 * t) : 0) + ((i * 7919 + (i * i) % 1013 * 31) % 801 - 400);
  });
  const rms = (a) => Math.sqrt(a.reduce((s, v) => s + v * v, 0) / a.length), spoken = talk(16000, 6, 1.5, 4.5), tidy = Prep.run(spoken, 16000);
  check("a recording for the radio: the silence at both ends cut", tidy.length > 16000 * 3 && tidy.length < 16000 * 3.8, tidy.length / 16000);
  check("... its hiss lower against the voice", rms(tidy.slice(0, 1200)) / rms(tidy) < 0.5 * rms(spoken.slice(0, 1200)) / rms(spoken), [rms(tidy.slice(0, 1200)) / rms(tidy), rms(spoken.slice(0, 1200)) / rms(spoken)]);
  check("... a quick word stays a note (0.6 s at least), and silence is no trouble", Prep.run(talk(8000, 1, 0.4, 0.6), 8000).length >= 4800 && Prep.run(new Int16Array(8000), 8000).every((v) => v === 0));
  const long = talk(16000, 15, 0, 15), big = Opus.encode(long), small = Opus.encode(long, true);
  check("Opus for the radio: smaller, as long, still a file every player reads", small.length < 0.85 * big.length && Opus.durationMs(small) === Opus.durationMs(big) && Opus.decode(small).length === Opus.decode(big).length, [small.length, big.length]);
  check("... fits in the pieces a note may have", (await E.sealPieces(me, you.pub, { mode: 16, bits: small })).length <= 64);
  // The stamp on the page's announce (1.0.0-beta.159), as Reticulum 1.6.2 checks it
  const nh = E.unhex(cat0("lxmf.delivery").slice(0, 20)), mat = Buffer.concat([Buffer.from(await E.lxmfAddress(me.pub)), Buffer.from(me.pub), Buffer.from(nh)]);
  const st = E.stampWork(new Uint8Array(mat), crypto.getRandomValues(new Uint8Array(14)));
  const dg = require("crypto").createHash("sha256").update(Buffer.concat([mat, Buffer.from(st)])).digest();
  check("a stamp worth 23.5 or more", st.length === 14 && dg.readUInt32BE(0) < Math.pow(2, 32 - 23.5), dg.toString("hex"));
  me.address = me.address || await E.lxmfAddress(me.pub);
  const an = Buffer.from(E.unhex(await E.announce(me, "alice", E.hex(st)))), rat = an.subarray(84, 116), sig = an.subarray(116, 180), ap = an.subarray(180);
  const pk = await crypto.subtle.importKey("raw", me.pub.slice(32), { name: "Ed25519" }, true, ["verify"]);
  check("... in the announce, signed with the rest; its own key as the ratchet", ap.length > 18 && ap[ap.length - 18] === 0xc1 && ap.subarray(-16, -2).equals(Buffer.from(st))
        && rat.equals(Buffer.from(me.pub.slice(0, 32))) && await crypto.subtle.verify({ name: "Ed25519" }, pk, sig, Buffer.concat([Buffer.from(me.address), an.subarray(0, 116), ap])));
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify({ ann: an.toString("hex"), addr: E.hex(me.address) }));
  console.log("FAILURES: " + JSON.stringify(FAIL));
  process.exit(FAIL.length ? 1 : 0);
})().catch((e) => { console.log("FAIL crashed  " + e.stack); process.exit(1); });
