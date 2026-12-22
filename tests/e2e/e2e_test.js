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
  console.log("FAILURES: " + JSON.stringify(FAIL));
  process.exit(FAIL.length ? 1 : 0);
})().catch((e) => { console.log("FAIL crashed  " + e.stack); process.exit(1); });
