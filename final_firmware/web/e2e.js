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
// The keys stay in this browser (IndexedDB), held non-exportable; only the
// public half is given to the Stump.
//
// Profiles (1.0.0-beta.144, the welcome portal; Rodrigo, 22 Dec): from the
// password the browser derives a login value, the only thing sent, and an
// unlock value, kept here, which locks the person's identity (AES-GCM) for
// the Stump to keep. Raw key bytes exist only to lock a new identity and
// to unlock it at login. The login value is also worked out without
// WebCrypto (a small SHA-256 below), for /admin's reset on plain HTTP.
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
  // An identity: {x: X25519 pair, e: Ed25519 pair, pub: 64 bytes}. Made
  // non-exportable unless it's about to be locked for a profile.
  async function newIdentity(exportable) {
    var x = await C.generateKey({ name: "X25519" }, !!exportable, ["deriveBits"]);
    var e = await C.generateKey({ name: "Ed25519" }, !!exportable, ["sign", "verify"]);
    return withPub({ x: x, e: e });
  }
  // Reticulum's private key (64 bytes: X25519's, then Ed25519's), as
  // Identity.get_private_key() -- from an exportable identity.
  async function rawOf(id) {
    var a = u8(await C.exportKey("pkcs8", id.x.privateKey)), b = u8(await C.exportKey("pkcs8", id.e.privateKey));
    return cat([a.slice(a.length - 32), b.slice(b.length - 32)]);
  }
  var P8X = unhex("302e020100300506032b656e04220420"), P8E = unhex("302e020100300506032b657004220420");
  function unb64url(s) { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "="; return unb64(s); }
  // An identity from those 64 bytes, held non-exportable.
  async function fromRaw(raw) {
    raw = u8(raw);
    if (raw.length !== 64) throw new Error("a Reticulum private key is 64 bytes");
    var xa = cat([P8X, raw.slice(0, 32)]), ea = cat([P8E, raw.slice(32)]);
    var xj = await C.exportKey("jwk", await C.importKey("pkcs8", xa, { name: "X25519" }, true, ["deriveBits"]));
    var ej = await C.exportKey("jwk", await C.importKey("pkcs8", ea, { name: "Ed25519" }, true, ["sign"]));
    var id = { x: { privateKey: await C.importKey("pkcs8", xa, { name: "X25519" }, false, ["deriveBits"]) },
               e: { privateKey: await C.importKey("pkcs8", ea, { name: "Ed25519" }, false, ["sign"]) },
               pub: cat([unb64url(xj.x), unb64url(ej.x)]) };
    id.address = await lxmfAddress(id.pub);
    return id;
  }

  // -- the password: a login value and an unlock value ---------------------
  var KDF_N = 50000;
  function kdfSalt(kind, nick) { return enc.encode("stump-" + kind + ":" + String(nick).trim().toLowerCase()); }
  // SHA-256, HMAC and PBKDF2 without WebCrypto (plain HTTP has none).
  var K256 = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,
    0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,
    0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,
    0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,
    0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  function jsSha256(m) {
    m = u8(m);
    var l = m.length, n = ((l + 9 + 63) >> 6) << 6, b = new Uint8Array(n), w = new Int32Array(64), i, j;
    b.set(m); b[l] = 0x80;
    var bits = l * 8; b[n - 4] = bits >>> 24; b[n - 3] = bits >>> 16; b[n - 2] = bits >>> 8; b[n - 1] = bits;
    b[n - 5] = Math.floor(l / 0x20000000);
    var h = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
    for (i = 0; i < n; i += 64) {
      for (j = 0; j < 16; j++) w[j] = (b[i + 4 * j] << 24) | (b[i + 4 * j + 1] << 16) | (b[i + 4 * j + 2] << 8) | b[i + 4 * j + 3];
      for (j = 16; j < 64; j++) {
        var x = w[j - 15], y = w[j - 2];
        var s0 = ((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3);
        var s1 = ((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10);
        w[j] = (w[j - 16] + s0 + w[j - 7] + s1) | 0;
      }
      var a = h[0], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], k = h[7], bb = h[1];
      for (j = 0; j < 64; j++) {
        var S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        var t1 = (k + S1 + ((e & f) ^ (~e & g)) + K256[j] + w[j]) | 0;
        var S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        var t2 = (S0 + ((a & bb) ^ (a & c) ^ (bb & c))) | 0;
        k = g; g = f; f = e; e = (d + t1) | 0; d = c; c = bb; bb = a; a = (t1 + t2) | 0;
      }
      h[0] = (h[0] + a) | 0; h[1] = (h[1] + bb) | 0; h[2] = (h[2] + c) | 0; h[3] = (h[3] + d) | 0;
      h[4] = (h[4] + e) | 0; h[5] = (h[5] + f) | 0; h[6] = (h[6] + g) | 0; h[7] = (h[7] + k) | 0;
    }
    var o = new Uint8Array(32);
    for (i = 0; i < 8; i++) { o[4 * i] = h[i] >>> 24; o[4 * i + 1] = h[i] >>> 16; o[4 * i + 2] = h[i] >>> 8; o[4 * i + 3] = h[i]; }
    return o;
  }
  function jsPbkdf2(pw, salt, n) {
    var key = u8(pw);
    if (key.length > 64) key = jsSha256(key);
    var ip = new Uint8Array(64), op = new Uint8Array(64);
    for (var i = 0; i < 64; i++) { ip[i] = (key[i] || 0) ^ 0x36; op[i] = (key[i] || 0) ^ 0x5c; }
    function hmac(m) { return jsSha256(cat([op, jsSha256(cat([ip, m]))])); }
    var u = hmac(cat([u8(salt), new Uint8Array([0, 0, 0, 1])])), t = u.slice();
    for (var r = 1; r < n; r++) { u = hmac(u); for (var j = 0; j < 32; j++) t[j] ^= u[j]; }
    return t;
  }
  async function loginValue(nick, password) {
    var pw = enc.encode(password), salt = kdfSalt("login", nick);
    if (C) {
      var k = await C.importKey("raw", pw, "PBKDF2", false, ["deriveBits"]);
      return hex(await C.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: salt, iterations: KDF_N }, k, 256));
    }
    return hex(jsPbkdf2(pw, salt, KDF_N));
  }
  async function unlockKey(nick, password) {
    var k = await C.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveKey"]);
    return C.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt: kdfSalt("unlock", nick), iterations: KDF_N },
                       k, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
  }
  // The identity the Stump keeps, locked again under a new password (the
  // raw bytes only in between); null: the old one doesn't open it.
  async function relock(locked, oldKey, newKey) {
    var raw;
    if (locked) {
      var b = unb64(locked);
      try { raw = u8(await C.decrypt({ name: "AES-GCM", iv: b.slice(0, 12) }, oldKey, b.slice(12))); }
      catch (e) { return null; }
    } else {
      raw = await rawOf(await newIdentity(true));       // none kept (the admin's reset): a new one
    }
    var iv = root.crypto.getRandomValues(new Uint8Array(12));
    return b64(cat([iv, u8(await C.encrypt({ name: "AES-GCM", iv: iv }, newKey, raw))]));
  }
  // {login, unlock}: what a password gives (both from its nick, too).
  async function fromPassword(nick, password) {
    return { login: await loginValue(nick, password), unlock: await unlockKey(nick, password) };
  }
  // The identity locked for the Stump to keep: base64 of iv (12) + sealed.
  async function lockRaw(raw, unlock) {
    var iv = root.crypto.getRandomValues(new Uint8Array(12));
    return b64(cat([iv, u8(await C.encrypt({ name: "AES-GCM", iv: iv }, unlock, raw))]));
  }
  async function lock(id, unlock) { return lockRaw(await rawOf(id), unlock); }
  // The identity back from what the Stump kept; null: not this password.
  // unlockRaw: its 64 bytes, to leave with (/profile, 1.0.0-beta.165).
  async function unlockRaw(locked, key) {
    var b = unb64(locked);
    try { return u8(await C.decrypt({ name: "AES-GCM", iv: b.slice(0, 12) }, key, b.slice(12))); }
    catch (e) { return null; }
  }
  async function unlock(locked, key) {
    var raw = await unlockRaw(locked, key);
    return raw && fromRaw(raw);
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

  // -- on LoRa (1.0.0-beta.156, letters.py) --------------------------------
  // The announce of this identity's own LXMF address, signed here: an app
  // told of it can check what this person writes, and write to them. Hex:
  // key, name hash, 5 random bytes and the time, ratchet, signature, [name,
  // null, []]. The ratchet (1.0.0-beta.159) is this same key once more:
  // Sideband and NomadNet write in one packet only to an address that has
  // one, else over a link, which nobody can answer here. Nothing changes in
  // how a message is sealed or opened.
  //
  // Its stamp (1.0.0-beta.159): Reticulum's proof of work on an announce,
  // which 1.6.2 refuses to do without. Made once per identity, in the
  // background, and kept here: 14 bytes such that SHA-256(address + key +
  // name hash + stamp) is worth 23.5 (12 million tries or so, seconds).
  function stampWork(mat, start) {
    var K = new Int32Array(64), n = 0, p = 2, i, w = new Int32Array(64), v = new Int32Array(8), LIM = Math.pow(2, 32 - 23.6);
    function prime(x) { for (var q = 2; q * q <= x; q++) if (x % q === 0) return false; return true; }
    for (; n < 64; p++) if (prime(p)) { var c = Math.pow(p, 1 / 3); K[n++] = ((c - Math.floor(c)) * 4294967296) | 0; }
    function block(h) {
      var x, y, t, u;
      for (i = 16; i < 64; i++) {
        x = w[i - 15]; y = w[i - 2];
        w[i] = (w[i - 16] + w[i - 7] + ((x >>> 7 | x << 25) ^ (x >>> 18 | x << 14) ^ (x >>> 3)) + ((y >>> 17 | y << 15) ^ (y >>> 19 | y << 13) ^ (y >>> 10))) | 0;
      }
      var a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], q = h[7];
      for (i = 0; i < 64; i++) {
        t = (q + ((e >>> 6 | e << 26) ^ (e >>> 11 | e << 21) ^ (e >>> 25 | e << 7)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
        u = (((a >>> 2 | a << 30) ^ (a >>> 13 | a << 19) ^ (a >>> 22 | a << 10)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        q = g; g = f; f = e; e = (d + t) | 0; d = c; c = b; b = a; a = (t + u) | 0;
      }
      v[0] = h[0] + a; v[1] = h[1] + b; v[2] = h[2] + c; v[3] = h[3] + d; v[4] = h[4] + e; v[5] = h[5] + f; v[6] = h[6] + g; v[7] = h[7] + q;
    }
    var m = new Uint8Array(128), dv = new DataView(m.buffer), base = new Int32Array(16);
    m.set(mat); m.set(start, 90); m[104] = 0x80; dv.setUint32(124, 104 * 8);
    for (i = 0; i < 16; i++) { w[i] = dv.getInt32(i * 4); base[i] = dv.getInt32(64 + i * 4); }
    block([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
    var mid = v.slice(), k, j;
    for (k = 0; k < 4294967296; k++) {
      for (j = 0; j < 16; j++) w[j] = base[j];
      w[9] = k;
      block(mid);
      if (v[0] >>> 0 < LIM) { dv.setUint32(100, k); return m.slice(90, 104); }
    }
    return null;
  }
  function keptStamp(me) {
    try { var s = root.localStorage.getItem("e2e-stamp:" + hex(me.address)); return s && s.length === 28 ? s : null; } catch (e) { return null; }
  }
  // Makes it when it's missing: true once there's a new one to announce.
  async function makeStamp(me) {
    if (keptStamp(me) || !root.Worker) return false;
    var name = (await sha256(enc.encode("lxmf.delivery"))).slice(0, 10), start = root.crypto.getRandomValues(new Uint8Array(14));
    var src = "onmessage=function(e){postMessage((" + stampWork.toString() + ")(e.data[0],e.data[1]));}";
    var url = root.URL.createObjectURL(new root.Blob([src], { type: "text/javascript" })), w = new root.Worker(url);
    try {
      var s = await new Promise(function (ok, no) {
        w.onmessage = function (e) { ok(e.data); };
        w.onerror = no;
        w.postMessage([cat([me.address, me.pub, name]), start]);
      });
      if (!s) return false;
      root.localStorage.setItem("e2e-stamp:" + hex(me.address), hex(s));
      return true;
    } finally { w.terminate(); root.URL.revokeObjectURL(url); }
  }
  async function announce(me, nick, stamp) {
    var name = (await sha256(enc.encode("lxmf.delivery"))).slice(0, 10), n = enc.encode(String(nick)).slice(0, 64);
    var rnd = root.crypto.getRandomValues(new Uint8Array(10)), t = Math.floor(Date.now() / 1000), i;
    for (i = 9; i > 4; i--) { rnd[i] = t & 255; t = Math.floor(t / 256); }
    var app = cat([new Uint8Array([0x93]), mpBin(n), new Uint8Array([0xc0, 0x90])]);
    stamp = stamp || keptStamp(me);
    if (stamp) app = cat([app, new Uint8Array([0xc1, 0]), unhex(stamp), new Uint8Array(2)]);    // (no link cost: no links here)
    var ratchet = me.pub.slice(0, 32);
    var sig = u8(await C.sign({ name: "Ed25519" }, me.e.privateKey, cat([me.address, me.pub, name, rnd, ratchet, app])));
    return hex(cat([me.pub, name, rnd, ratchet, sig, app]));
  }
  // The proof that a sealed DM which came by radio was opened here: the
  // hash of its packet, worked out from the message itself, and its
  // signature. "<hash> <signature>", hex.
  async function receipt(me, line) {
    var raw = unb64(line.slice(PREFIX.length));
    var h = await sha256(cat([new Uint8Array([0]), raw.slice(0, 16), new Uint8Array([0]), raw.slice(16)]));
    return hex(h) + " " + hex(await C.sign({ name: "Ed25519" }, me.e.privateKey, h));
  }
  // A text in pieces of at most `max` UTF-8 bytes, cut at a space when there's one.
  function pieces(text, max) {
    var out = [], cur = "", size = 0;
    Array.from(String(text)).forEach(function (c) {
      var n = enc.encode(c).length;
      if (size + n > max) {
        var at = cur.lastIndexOf(" ");
        if (c === " " || at < cur.length / 2) { out.push(cur); cur = ""; }
        else { out.push(cur.slice(0, at)); cur = cur.slice(at + 1); }
        size = enc.encode(cur).length;
      }
      cur += c; size += n;
    });
    if (cur.trim()) out.push(cur);
    return out.map(function (p) { return p.trim(); }).filter(function (p) { return p; });
  }
  // The bytes of the first `k` items of a msgpack list, as a list of k: an
  // app may add a stamp after LXMF's four, outside what it signed.
  function mpFirst(b, k) {
    if ((b[0] & 0xf0) !== 0x90 || (b[0] & 15) <= k) return b;
    var i = 1, v = new DataView(b.buffer, b.byteOffset, b.byteLength);
    function skip() {
      var t = b[i++], n, m = 1;
      if (t <= 0x7f || t >= 0xe0 || t === 0xc0 || t === 0xc2 || t === 0xc3) return;
      if ((t & 0xe0) === 0xa0) { i += t & 31; return; }
      if ((t & 0xf0) === 0x90) n = t & 15;
      else if ((t & 0xf0) === 0x80) { n = t & 15; m = 2; }
      else if (t === 0xc4 || t === 0xd9) { i += 1 + b[i]; return; }
      else if (t === 0xc5 || t === 0xda) { i += 2 + v.getUint16(i); return; }
      else if (t === 0xc6 || t === 0xdb) { i += 4 + v.getUint32(i); return; }
      else if (t === 0xdc || t === 0xde) { n = v.getUint16(i); i += 2; m = t === 0xde ? 2 : 1; }
      else { n = { 0xcc: 1, 0xd0: 1, 0xcd: 2, 0xd1: 2, 0xce: 4, 0xd2: 4, 0xca: 4, 0xcf: 8, 0xd3: 8, 0xcb: 8 }[t]; if (!n) throw new Error("msgpack type " + t); i += n; return; }
      for (var q = n * m; q > 0; q--) skip();
    }
    for (var j = 0; j < k; j++) skip();
    var o = b.slice(0, i); o[0] = 0x90 | k;
    return o;
  }

  // -- a DM: LXMF, signed, sealed -----------------------------------------
  async function seal(me, toPub, text, ts, at) {
    var p = mpPayload(ts || Date.now() / 1000, new Uint8Array(0), enc.encode(text));
    if (at) p = cat([p.slice(0, p.length - 1), atField(at)]);
    return PREFIX + b64(await sealRaw(me, toPub, p));
  }
  // "alice, at this Stump", signed by the Stump for this reader (letters.py
  // at_stamp, 1.0.0-beta.164), in LXMF's custom fields:
  // {0xFB: "at", 0xFC: [name, the Stump's address, its signature]}, bytes each.
  // Signed: "stump-at:<writer's address>:<reader's address>:<name>".
  function atField(at) {
    return cat([new Uint8Array([0x82, 0xcc, 0xfb, 0xa2, 0x61, 0x74, 0xcc, 0xfc, 0x93]),
                mpBin(enc.encode(at.name)), mpBin(unhex(at.stump)), mpBin(unhex(at.sig))]);
  }
  function atSize(at) { return at ? atField(at).length - 1 : 0; }
  async function sealRaw(me, toPub, payload) {
    var dest = await lxmfAddress(toPub), src = me.address;
    var hashed = cat([dest, src, payload]);
    var sig = u8(await C.sign({ name: "Ed25519" }, me.e.privateKey, cat([hashed, await sha256(hashed)])));
    return cat([dest, await encryptFor(toPub, cat([src, sig, payload]))]);
  }
  // -- voice notes (1.0.0-beta.158) ---------------------------------------
  // Whole: LXMF's audio field, [mode, sound], as FireFly and Sideband send.
  function sealNote(me, toPub, note, label) {
    var p = mpPayload(Date.now() / 1000, new Uint8Array(0), enc.encode(label));
    return sealRaw(me, toPub, cat([p.slice(0, p.length - 1), new Uint8Array([0x81, 7, 0x92, note.mode]), mpBin(note.bits)]));
  }
  // In pieces of one LoRa packet each, for an app: LXMF's custom fields say
  // which piece of which note, {0xFB: "vn", 0xFC: [note, i, n, mode]}. A
  // Codec 2 piece is a note of its own too, in the audio field (whole frames:
  // an app that doesn't put them together plays it); a piece of an Opus file
  // isn't, and goes as a fifth item instead.
  var PIECE_MAX = 303;                          // payload bytes one packet holds (letters.MAX_TEXT + 16)
  function piecePayload(id, i, n, mode, bits) {
    var p = mpPayload(Date.now() / 1000, new Uint8Array(0), enc.encode("\u266a " + (i + 1) + "/" + n)), opus = mode === 16;
    return cat([p.slice(0, p.length - 1), opus ? new Uint8Array([0x82]) : cat([new Uint8Array([0x83, 7, 0x92, mode]), mpBin(bits)]),
                new Uint8Array([0xcc, 0xfb, 0xa2, 0x76, 0x6e, 0xcc, 0xfc, opus ? 0x95 : 0x94, 0xce]), id, new Uint8Array([i, n, mode]),
                opus ? mpBin(bits) : new Uint8Array(0)]);
  }
  async function sealPieces(me, toPub, note) {
    var room = PIECE_MAX - piecePayload(new Uint8Array(4), 98, 99, note.mode, new Uint8Array(256)).length + 256;
    var bpf = { 3: 4, 4: 6, 5: 7, 6: 7, 7: 8, 8: 6, 9: 8 }[note.mode] || 1;
    room -= room % bpf;
    var n = Math.ceil(note.bits.length / room), id = root.crypto.getRandomValues(new Uint8Array(4)), out = [];
    for (var i = 0; i < n; i++)
      out.push(await sealRaw(me, toPub, piecePayload(id, i, n, note.mode, note.bits.slice(i * room, (i + 1) * room))));
    return out;
  }
  // What a message's fields hold: {voice: {mode, bits}} or {piece: {id, i, n, mode, bits}}.
  function sound(f) {
    if (!f || typeof f !== "object") return {};
    var a = f[7], c = f[0xfc], t = f[0xfb];
    if (t instanceof Uint8Array) t = dec.decode(t);
    var bits = Array.isArray(a) && a[1] instanceof Uint8Array ? a[1] : null;
    if (t === "vn" && Array.isArray(c) && c[2] > 0 && c[2] <= 64 && c[1] >= 0 && c[1] < c[2]) {
      if (!bits && c[4] instanceof Uint8Array) bits = c[4];
      if (bits) return { piece: { id: String(c[0]), i: c[1], n: c[2], mode: c[3], bits: bits } };
    }
    return bits ? { voice: { mode: a[0], bits: bits } } : {};
  }
  // How long a note is, in ms: Codec 2 from its size; Opus from its last
  // page's position (at 48 kHz) less the start to skip.
  function noteMs(mode, b) {
    var t = { 3: [4, 40], 4: [6, 40], 5: [7, 40], 6: [7, 40], 7: [8, 40], 8: [6, 20], 9: [8, 20] }[mode], i, last = 0;
    if (t) return Math.floor(b.length / t[0]) * t[1];
    if (mode !== 16 || b.length < 47) return 0;
    var v = new DataView(b.buffer, b.byteOffset, b.byteLength);
    for (i = 0; i + 27 <= b.length && v.getUint32(i) === 0x4f676753;) {
      if (v.getUint32(i + 6, true) !== 0xffffffff) last = v.getUint32(i + 6, true);
      var seg = b[i + 26], size = 0;
      for (var k = 0; k < seg; k++) size += b[i + 27 + k] || 0;
      i += 27 + seg + size;
    }
    return Math.max(0, Math.floor((last - v.getUint16(28 + 10, true)) / 48));
  }
  function noteLabel(ms) {
    var t = Math.floor((ms + 50) / 100);
    return "\u266a " + Math.floor(t / 10) + "." + (t % 10) + " s";
  }
  // {text, from (the sender's LXMF address, hex), ts}, or null: not
  // sealed for me. lookup(addressHex) -> the sender's 64-byte public key.
  // Throws when it opens but doesn't check out (signature, sender unknown).
  async function open(me, line, lookup) {
    if (!isSealed(line)) return null;
    return openRaw(me, unb64(line.slice(PREFIX.length)), lookup);
  }
  async function openRaw(me, raw, lookup) {
    raw = u8(raw);
    if (!same(raw.slice(0, 16), me.address)) return null;
    var inner = await decryptWith(me, raw.slice(16));
    var src = inner.slice(0, 16), sig = inner.slice(16, 80), payload = mpFirst(inner.slice(80), 4);
    var pub = await lookup(hex(src));
    if (!pub) throw new Error("sender's key unknown");
    pub = u8(pub);
    if (!same(await lxmfAddress(pub), src)) throw new Error("sender's key doesn't match their address");
    var hashed = cat([me.address, src, payload]), h = await sha256(hashed);
    var keys = await pubKeys(pub);
    if (!await C.verify({ name: "Ed25519" }, keys[1], sig, cat([hashed, h]))) throw new Error("bad signature");
    var p = mpRead(payload), s = sound(p[3]);
    return { text: dec.decode(u8(p[2])), from: hex(src), ts: p[0], pub: pub, id: hex(h), voice: s.voice, piece: s.piece };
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
  // "me": a guest's (reused as long as this browser keeps it); "p": the
  // profile logged in here, unlocked at login, dropped at logout; "o": a
  // guest's own key, brought at the welcome page and dropped by it, so the
  // next guest here isn't them (1.0.0-beta.165).
  function idb(op, val, name) {
    name = name || "me";
    return new Promise(function (ok, no) {
      var r = root.indexedDB.open("stump-e2e", 1);
      r.onupgradeneeded = function () { r.result.createObjectStore("k"); };
      r.onerror = function () { no(r.error); };
      r.onsuccess = function () {
        var tx = r.result.transaction("k", op === "get" ? "readonly" : "readwrite"), s = tx.objectStore("k");
        var q = op === "get" ? s.get(name) : op === "del" ? s.delete(name) : s.put(val, name);
        q.onsuccess = function () { ok(q.result); };
        q.onerror = function () { no(q.error); };
      };
    });
  }
  async function mine() {
    var own = await idb("get", null, "o");
    if (own) { var o = await held(own); o.own = true; return o; }
    var kept = await idb("get");
    if (kept && kept.x && kept.e) return withPub({ x: kept.x, e: kept.e });
    var id = await newIdentity(false);
    await idb("put", { x: id.x, e: id.e });
    return id;
  }
  // The profile's identity in this browser, or null (log in again).
  async function profileId(nick) {
    var kept = await idb("get", null, "p");
    if (!kept || String(kept.nick).toLowerCase() !== String(nick).toLowerCase()) return null;
    return held(kept);
  }
  async function held(kept) {
    var id = { x: { privateKey: kept.x }, e: { privateKey: kept.e }, pub: u8(kept.pub) };
    id.address = await lxmfAddress(id.pub);
    return id;
  }
  async function keepProfile(nick, id) {
    await idb("put", { nick: nick, x: id.x.privateKey, e: id.e.privateKey, pub: id.pub }, "p");
  }
  function dropProfile() { return idb("del", null, "p"); }
  function keepOwn(id) { return idb("put", { x: id.x.privateKey, e: id.e.privateKey, pub: id.pub }, "o"); }
  function dropOwn() { return idb("del", null, "o"); }

  // Shows the Stump this browser holds the key it gives (1.0.0-beta.147):
  // its challenge, signed. Hex.
  async function prove(id, challenge) {
    return hex(await C.sign({ name: "Ed25519" }, id.e.privateKey, enc.encode("stump-key:" + challenge)));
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
               sealNote: sealNote, sealPieces: sealPieces, openRaw: openRaw, noteMs: noteMs, noteLabel: noteLabel,
               prove: prove, rawOf: rawOf, fromRaw: fromRaw, loginValue: loginValue, fromPassword: fromPassword, lock: lock,
               unlock: unlock, lockRaw: lockRaw, unlockRaw: unlockRaw, relock: relock, profileId: profileId,
               keepProfile: keepProfile, dropProfile: dropProfile, keepOwn: keepOwn, dropOwn: dropOwn,
               jsSha256: jsSha256, jsPbkdf2: jsPbkdf2, KDF_N: KDF_N,
               atSize: atSize, isSealed: isSealed, safetyCode: safetyCode, lxmfAddress: lxmfAddress, identityHash: identityHash,
               encryptFor: encryptFor, decryptWith: decryptWith, hex: hex, unhex: unhex, b64: b64, unb64: unb64,
               mpRead: mpRead, announce: announce, makeStamp: makeStamp, stampWork: stampWork, receipt: receipt, pieces: pieces };
})(typeof window !== "undefined" ? window : globalThis);
