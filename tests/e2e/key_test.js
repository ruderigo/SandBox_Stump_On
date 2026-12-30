// Your own key as text, as a file and as a QR code (1.0.0-beta.165):
// web/key.js against Python's Base32, the micro Reticulum and qr.py (itself
// checked against segno). node tests/e2e/key_test.js
"use strict";
const path = require("path"), cp = require("child_process");
const ROOT = path.resolve(__dirname, "..", "..");
globalThis.isSecureContext = true;
require(path.join(ROOT, "final_firmware", "web", "e2e.js"));
require(path.join(ROOT, "final_firmware", "web", "key.js"));
const K = globalThis.KEY, E = globalThis.E2E, FAIL = [];
function check(n, c, i) { console.log((c ? "PASS " : "FAIL ") + n + (c ? "" : "  " + JSON.stringify(i === undefined ? "" : i).slice(0, 400))); if (!c) FAIL.push(n); }
const PY = `
import sys, json, base64, os
sys.path[:0] = [${JSON.stringify(path.join(ROOT, "pc", "pc_compat"))}, ${JSON.stringify(path.join(ROOT, "final_firmware"))}]
import stump_host; stump_host.install(${JSON.stringify(path.join(ROOT, "final_firmware"))})
from urns.log import set_loglevel, LOG_NONE
set_loglevel(LOG_NONE)
from urns.identity import Identity
import qr
out = []
for i in range(12):
    p = Identity(); raw = p.get_private_key(); t = base64.b32encode(raw).decode()
    out.append({"raw": raw.hex(), "pub": p.get_public_key().hex(), "text": t, "qr": ["".join(str(b) for b in r) for r in qr.matrix(t)],
                "links": [[l, ["".join(str(b) for b in r) for r in qr.matrix(l)]] for l in ("lxma://" + raw[:16].hex() + ":" + p.get_public_key().hex(), "lxmf://" + raw[:16].hex())]})
print(json.dumps(out))
`;
(async () => {
  const r = cp.spawnSync(process.env.PYTHON || "python3", ["-c", PY], { encoding: "utf8" });
  if (r.status !== 0) throw new Error(r.stderr);
  const keys = JSON.parse(r.stdout.trim().split("\n").pop()), hex = (b) => E.hex(b);
  check("a key as text: Python's Base32, as Sideband writes it", keys.every((k) => K.toText(E.unhex(k.raw)) === k.text && k.text.length === 104));
  check("... and back", keys.every((k) => hex(K.fromText(k.text) || []) === k.raw));
  const k = keys[0], typed = k.text.toLowerCase().replace(/=+$/, "").match(/.{1,4}/g).join(" ") + "\n";
  check("... typed from paper: lower case, spaces, no '='", hex(K.fromText(typed) || []) === k.raw, typed);
  check("not a key: refused", [k.text.slice(1), k.text + "A", k.text.replace(/^./, "1"), "", "lxmf://" + k.text, k.text.slice(0, 102) + "B="]
        .every((t) => K.fromText(t) === null));
  check("a file: the bare 64 bytes (FireFly, Reticulum) or the text", hex(K.fromFile(E.unhex(k.raw)) || []) === k.raw
        && hex(K.fromFile(Buffer.from(k.text + "\n")) || []) === k.raw);
  check("... another file: refused", K.fromFile(Buffer.alloc(63)) === null && K.fromFile(Buffer.alloc(70000)) === null);
  check("the identity it gives is that key's", (await Promise.all(keys.map(async (k) => hex((await E.fromRaw(K.fromText(k.text))).pub) === k.pub))).every(Boolean));
  const off = keys.map((k, i) => K.matrix(k.text).map((r) => r.join("")).join("\n") === k.qr.join("\n") ? -1 : i).filter((i) => i >= 0);
  check("its QR code: module for module, qr.py's (12 keys)", off.length === 0, off);
  const same = (l) => K.matrix(l[0]).map((r) => r.join("")).join("\n") === l[1].join("\n");
  check("an address's too: the whole link, and the short one", keys.every((k) => k.links.every(same)));
  const who = { address: "a7".repeat(16), pub: k.pub };
  check("... the links apps read", K.link(who) === "lxma://" + who.address + ":" + k.pub && K.link(who, true) === "lxmf://" + who.address);
  const fp = await E.fromPassword("Lune", "lune-moon-41"), id = await E.newIdentity(true), lk = await E.lock(id, fp.unlock);
  check("a profile's key opens with its password", hex(await E.unlockRaw(lk, fp.unlock)) === hex(await E.rawOf(id)));
  check("... and not with another", (await E.unlockRaw(lk, (await E.fromPassword("Lune", "another-one")).unlock)) === null);
  const own = E.unhex(k.raw), lk2 = await E.lockRaw(own, fp.unlock);
  check("your own key locked for a new profile: the same key when it opens", hex((await E.unlock(lk2, fp.unlock)).pub) === k.pub);
  console.log("FAILURES: " + JSON.stringify(FAIL));
  process.exit(FAIL.length ? 1 : 0);
})().catch((e) => { console.log("FAIL crash " + e.stack); console.log("FAILURES: [\"crash\"]"); process.exit(1); });
