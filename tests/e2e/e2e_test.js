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
  console.log("FAILURES: " + JSON.stringify(FAIL));
  process.exit(FAIL.length ? 1 : 0);
})().catch((e) => { console.log("FAIL crashed  " + e.stack); process.exit(1); });
