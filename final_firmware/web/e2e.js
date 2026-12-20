// Sealed DMs in the browser (1.0.0-beta.134, the end-to-end plan, E4).
//
// Each person has a Reticulum identity made here: an X25519 key to receive
// and an Ed25519 key to sign, so an LXMF address of their own. A DM is an
// LXMF message, signed, and sealed to the recipient's identity the way
// Reticulum seals (Identity.encrypt: an ephemeral X25519 key, HKDF-SHA256
// salted with the recipient's identity hash, AES-256-CBC, HMAC-SHA256).
// What travels is LXMF's propagated form -- the recipient's address, then
// the sealed source, signature and payload -- so a Stump carries it, and
// later hands it to an app (E5), without being able to open it.
//
// The browser's own crypto (WebCrypto) does all of it: X25519 and Ed25519
// need Chrome 133/137, Safari 17, Firefox 130, and a secure page (HTTPS).
// The keys stay in this browser (IndexedDB), never sent; only the public
// half is given to the Stump.
(function (root) {
  "use strict";
  var C = root.crypto && root.crypto.subtle;
  var enc = new TextEncoder(), dec = new TextDecoder();
  var PREFIX = "e2e1:";

  function cat(parts) {
    var n = 0, i;
    for (i = 0; i < parts.length; i++) n += parts[i].length;
    var o = new Uint8Array(n), at = 0;
    for (i = 0; i < parts.length; i++) { o.set(parts[i], at); at += parts[i].length; }
    return o;
  }
  function u8(b) { return b instanceof Uint8Array ? b : new Uint8Array(b); }
  function hex(b) { return Array.prototype.map.call(u8(b), function (x) { return ("0" + x.toString(16)).slice(-2); }).join(""); }
  function unhex(s) { var o = new Uint8Array(s.length / 2); for (var i = 0; i < o.length; i++) o[i] = parseInt(s.substr(2 * i, 2), 16); return o; }
  function b64(b) { var s = "", a = u8(b); for (var i = 0; i < a.length; i++) s += String.fromCharCode(a[i]); return btoa(s); }
  function unb64(s) { var t = atob(s), o = new Uint8Array(t.length); for (var i = 0; i < t.length; i++) o[i] = t.charCodeAt(i); return o; }
  function same(a, b) { if (a.length !== b.length) return false; var d = 0; for (var i = 0; i < a.length; i++) d |= a[i] ^ b[i]; return d === 0; }
  async function sha256(b) { return u8(await C.digest("SHA-256", b)); }

  // Reticulum's addresses: the identity hash (the public key's SHA-256,
  // 16 bytes) and its lxmf.delivery destination.
  async function identityHash(pub) { return (await sha256(pub)).slice(0, 16); }
  async function lxmfAddress(pub) {
    var name = (await sha256(enc.encode("lxmf.delivery"))).slice(0, 10);
    return (await sha256(cat([name, await identityHash(pub)]))).slice(0, 16);
  }

  // -- msgpack, the little LXMF's payload needs -------------------------
  function mpBin(b) {
    b = u8(b);
    if (b.length < 256) return cat([new Uint8Array([0xc4, b.length]), b]);
    if (b.length < 65536) return cat([new Uint8Array([0xc5, b.length >> 8, b.length & 255]), b]);
    throw new Error("too big");
  }
  function mpPayload(ts, title, content) {
    var f = new Uint8Array(9), v = new DataView(f.buffer);
    f[0] = 0xcb; v.setFloat64(1, ts);
    return cat([new Uint8Array([0x94]), f, mpBin(title), mpBin(content), new Uint8Array([0x80])]);
  }
  function mpRead(b) {
    b = u8(b); var i = 0, v = new DataView(b.buffer, b.byteOffset, b.byteLength);
    function n(k) { var o = b.slice(i, i + k); i += k; return o; }
    function one() {
      var t = b[i++];
      if (t <= 0x7f) return t;
      if (t >= 0xe0) return t - 256;
      if ((t & 0xf0) === 0x90) return arr(t & 15);
      if ((t & 0xf0) === 0x80) return map(t & 15);
      if ((t & 0xe0) === 0xa0) return dec.decode(n(t & 31));
      switch (t) {
        case 0xc0: return null; case 0xc2: return false; case 0xc3: return true;
        case 0xc4: return n(b[i++]);
        case 0xc5: { var l = v.getUint16(i); i += 2; return n(l); }
        case 0xc6: { var l2 = v.getUint32(i); i += 4; return n(l2); }
        case 0xca: { var f = v.getFloat32(i); i += 4; return f; }
        case 0xcb: { var d = v.getFloat64(i); i += 8; return d; }
        case 0xcc: return b[i++];
        case 0xcd: { var a = v.getUint16(i); i += 2; return a; }
        case 0xce: { var c = v.getUint32(i); i += 4; return c; }
        case 0xd9: return dec.decode(n(b[i++]));
        case 0xda: { var s = v.getUint16(i); i += 2; return dec.decode(n(s)); }
        case 0xdc: { var q = v.getUint16(i); i += 2; return arr(q); }
        case 0xde: { var r = v.getUint16(i); i += 2; return map(r); }
      }
      throw new Error("msgpack type " + t);
    }
    function arr(k) { var o = []; while (k--) o.push(one()); return o; }
    function map(k) { var o = {}; while (k--) { var key = one(); o[key] = one(); } return o; }
    return one();
  }

  // -- keys ---------------------------------------------------------------
  // An identity: {x: X25519 pair, e: Ed25519 pair, pub: 64 bytes}.
  async function newIdentity() {
    var x = await C.generateKey({ name: "X25519" }, true, ["deriveBits"]);
    var e = await C.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]);
    return withPub({ x: x, e: e });
  }
  async function withPub(id) {
    id.pub = cat([u8(await C.exportKey("raw", id.x.publicKey)), u8(await C.exportKey("raw", id.e.publicKey))]);
    id.address = await lxmfAddress(id.pub);
    return id;
  }
  function pubKeys(pub) {
    pub = u8(pub);
    if (pub.length !== 64) throw new Error("a Reticulum public key is 64 bytes");
    return Promise.all([C.importKey("raw", pub.slice(0, 32), { name: "X25519" }, true, []),
                        C.importKey("raw", pub.slice(32), { name: "Ed25519" }, true, ["verify"])]);
  }

  // -- Reticulum's seal (Identity.encrypt / decrypt) -----------------------
  async function tokenKeys(shared, salt) {
    var ikm = await C.importKey("raw", shared, "HKDF", false, ["deriveBits"]);
    var k = u8(await C.deriveBits({ name: "HKDF", hash: "SHA-256", salt: salt, info: new Uint8Array(0) }, ikm, 512));
    return {
      sign: await C.importKey("raw", k.slice(0, 32), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]),
      aes: await C.importKey("raw", k.slice(32), { name: "AES-CBC" }, false, ["encrypt", "decrypt"])
    };
  }
  async function encryptFor(pub, plain) {
    var keys = await pubKeys(pub), eph = await C.generateKey({ name: "X25519" }, true, ["deriveBits"]);
    var shared = u8(await C.deriveBits({ name: "X25519", public: keys[0] }, eph.privateKey, 256));
    var k = await tokenKeys(shared, await identityHash(pub));
    var iv = root.crypto.getRandomValues(new Uint8Array(16));
    var ct = u8(await C.encrypt({ name: "AES-CBC", iv: iv }, k.aes, plain));
    var mac = u8(await C.sign("HMAC", k.sign, cat([iv, ct])));
    return cat([u8(await C.exportKey("raw", eph.publicKey)), iv, ct, mac]);
  }
  async function decryptWith(id, sealed) {
    sealed = u8(sealed);
    if (sealed.length < 32 + 16 + 16 + 32) throw new Error("too short");
    var peer = await C.importKey("raw", sealed.slice(0, 32), { name: "X25519" }, true, []);
    var shared = u8(await C.deriveBits({ name: "X25519", public: peer }, id.x.privateKey, 256));
    var k = await tokenKeys(shared, await identityHash(id.pub));
    var body = sealed.slice(32), iv = body.slice(0, 16), ct = body.slice(16, body.length - 32);
    if (!await C.verify("HMAC", k.sign, body.slice(body.length - 32), cat([iv, ct]))) throw new Error("not for this key");
    return u8(await C.decrypt({ name: "AES-CBC", iv: iv }, k.aes, ct));
  }

  // -- a DM: LXMF, signed, sealed -----------------------------------------
  async function seal(me, toPub, text, ts) {
    var dest = await lxmfAddress(toPub), src = me.address;
    var payload = mpPayload(ts || Date.now() / 1000, new Uint8Array(0), enc.encode(text));
    var hashed = cat([dest, src, payload]);
    var sig = u8(await C.sign({ name: "Ed25519" }, me.e.privateKey, cat([hashed, await sha256(hashed)])));
    return PREFIX + b64(cat([dest, await encryptFor(toPub, cat([src, sig, payload]))]));
  }
  // {text, from (the sender's LXMF address, hex), ts}, or null: not
  // sealed for me. lookup(addressHex) -> the sender's 64-byte public key.
  // Throws when it opens but doesn't check out (signature, sender unknown).
  async function open(me, line, lookup) {
    if (!isSealed(line)) return null;
    var raw = unb64(line.slice(PREFIX.length));
    if (!same(raw.slice(0, 16), me.address)) return null;
    var inner = await decryptWith(me, raw.slice(16));
    var src = inner.slice(0, 16), sig = inner.slice(16, 80), payload = inner.slice(80);
    var pub = await lookup(hex(src));
    if (!pub) throw new Error("sender's key unknown");
    pub = u8(pub);
    if (!same(await lxmfAddress(pub), src)) throw new Error("sender's key doesn't match their address");
    var hashed = cat([me.address, src, payload]);
    var keys = await pubKeys(pub);
    if (!await C.verify({ name: "Ed25519" }, keys[1], sig, cat([hashed, await sha256(hashed)]))) throw new Error("bad signature");
    var p = mpRead(payload);
    return { text: dec.decode(u8(p[2])), from: hex(src), ts: p[0], pub: pub };
  }
  function isSealed(line) { return typeof line === "string" && line.indexOf(PREFIX) === 0; }

  // The code two people compare (Signal's safety number, shorter): from
  // both public keys, the same whichever side reads it.
  async function safetyCode(a, b) {
    a = u8(a); b = u8(b);
    var first = hex(a) < hex(b) ? [a, b] : [b, a];
    var h = await sha256(cat(first)), out = [];
    for (var i = 0; i < 4; i++) out.push(("0000" + (((h[2 * i] << 8) | h[2 * i + 1]) % 10000)).slice(-4));
    return out.join(" ");
  }

  // -- this browser's identity, kept in IndexedDB ---------------------------
  function idb(op, val) {
    return new Promise(function (ok, no) {
      var r = root.indexedDB.open("stump-e2e", 1);
      r.onupgradeneeded = function () { r.result.createObjectStore("k"); };
      r.onerror = function () { no(r.error); };
      r.onsuccess = function () {
        var tx = r.result.transaction("k", op === "get" ? "readonly" : "readwrite"), s = tx.objectStore("k");
        var q = op === "get" ? s.get("me") : s.put(val, "me");
        q.onsuccess = function () { ok(q.result); };
        q.onerror = function () { no(q.error); };
      };
    });
  }
  async function mine() {
    var kept = await idb("get");
    if (kept && kept.x && kept.e) return withPub({ x: kept.x, e: kept.e });
    var id = await newIdentity();
    await idb("put", { x: id.x, e: id.e });
    return id;
  }

  // Whether this browser can seal: a secure page and the two curves.
  async function supported() {
    if (!C || !root.isSecureContext) return false;
    try {
      await C.generateKey({ name: "X25519" }, true, ["deriveBits"]);
      await C.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]);
      return true;
    } catch (e) { return false; }
  }

  root.E2E = { PREFIX: PREFIX, supported: supported, mine: mine, newIdentity: newIdentity, seal: seal, open: open,
               isSealed: isSealed, safetyCode: safetyCode, lxmfAddress: lxmfAddress, identityHash: identityHash,
               encryptFor: encryptFor, decryptWith: decryptWith, hex: hex, unhex: unhex, b64: b64, unb64: unb64,
               mpRead: mpRead };
})(typeof window !== "undefined" ? window : globalThis);
