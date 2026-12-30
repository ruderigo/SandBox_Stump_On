// Project Stump -- key.js: your own key, in and out (1.0.0-beta.165;
// Rodrigo, 22 and 30 Dec 2026; Part B of the E4 design).
//
// A key is a Reticulum private key: 64 bytes, X25519's then Ed25519's.
// As text and in a QR code, it's their Base32, alone (104 characters, "="
// at the end), as Sideband writes it; as a file, the 64 bytes, as
// Reticulum and FireFly keep it. No passphrase: whoever holds it is that
// person. Everything here is made in the page: the Stump never sees it.
//
// Loaded by the welcome page and /profile only, not by the chat.
"use strict";
(function (root) {
  var ABC = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

  function toText(raw) {
    var out = "", v = 0, n = 0;
    for (var i = 0; i < raw.length; i++) {
      v = (v << 8) | raw[i]; n += 8;
      while (n >= 5) { n -= 5; out += ABC[(v >> n) & 31]; v &= (1 << n) - 1; }
    }
    if (n) out += ABC[(v << (5 - n)) & 31];
    while (out.length % 8) out += "=";
    return out;
  }
  // The 64 bytes, or null. Spaces, line breaks and lower case are fine: a
  // key may have been typed from paper.
  function fromText(t) {
    t = String(t).replace(/\s+/g, "").replace(/=+$/, "").toUpperCase();
    if (t.length !== 103) return null;
    var out = new Uint8Array(64), v = 0, n = 0, k = 0;
    for (var i = 0; i < t.length; i++) {
      var c = ABC.indexOf(t[i]);
      if (c < 0) return null;
      v = (v << 5) | c; n += 5;
      if (n >= 8) { n -= 8; if (k < 64) out[k++] = (v >> n) & 255; v &= (1 << n) - 1; }
    }
    return k === 64 && v === 0 ? out : null;
  }
  // From a file: the bare 64 bytes, or the key as text.
  function fromFile(bytes) {
    if (bytes.length === 64) return new Uint8Array(bytes);
    if (bytes.length > 1000) return null;
    var s = ""; for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
    return fromText(s);
  }

  // -- the QR code ----------------------------------------------------------
  // qr.py's encoder (ISO/IEC 18004, after Project Nayuki's, MIT), for one
  // size: a key's 104 characters are always version 6 (41 modules), error
  // correction M. The same modules as qr.py's: tests/e2e/key_test.js.
  var N = 41, ECL = 16, BLOCKS = 4, DATA = 108;
  function mul(x, y) { var z = 0; for (var i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >> 7) * 0x11D); z ^= ((y >> i) & 1) * x; } return z; }
  function words(text) {
    var bits = [];
    function put(v, n) { for (var i = n - 1; i >= 0; i--) bits.push((v >> i) & 1); }
    put(4, 4); put(text.length, 8);
    for (var i = 0; i < text.length; i++) put(text.charCodeAt(i), 8);
    put(0, Math.min(4, DATA * 8 - bits.length));
    while (bits.length % 8) bits.push(0);
    for (var pad = 0xEC; bits.length < DATA * 8; pad ^= 0xEC ^ 0x11) put(pad, 8);
    var data = [];
    for (i = 0; i < bits.length; i += 8) data.push(parseInt(bits.slice(i, i + 8).join(""), 2));
    var div = [], j, r = 1;
    for (i = 0; i < ECL; i++) div.push(i === ECL - 1 ? 1 : 0);
    for (i = 0; i < ECL; i++) {
      for (j = 0; j < ECL; j++) { div[j] = mul(div[j], r); if (j + 1 < ECL) div[j] ^= div[j + 1]; }
      r = mul(r, 2);
    }
    var len = DATA / BLOCKS, blocks = [];
    for (var b = 0; b < BLOCKS; b++) {
      var dat = data.slice(b * len, (b + 1) * len), ecc = div.map(function () { return 0; });
      dat.forEach(function (x) {
        var f = x ^ ecc.shift(); ecc.push(0);
        for (var k = 0; k < ECL; k++) ecc[k] ^= mul(div[k], f);
      });
      blocks.push(dat.concat(ecc));
    }
    var out = [];
    for (i = 0; i < len + ECL; i++) for (b = 0; b < BLOCKS; b++) out.push(blocks[b][i]);
    return out;
  }
  var MASKS = [
    function (x, y) { return (x + y) % 2; }, function (x, y) { return y % 2; }, function (x) { return x % 3; },
    function (x, y) { return (x + y) % 3; }, function (x, y) { return (Math.floor(x / 3) + (y >> 1)) % 2; },
    function (x, y) { return x * y % 2 + x * y % 3; }, function (x, y) { return (x * y % 2 + x * y % 3) % 2; },
    function (x, y) { return ((x + y) % 2 + x * y % 3) % 2; }];
  function grid(w, mask) {
    var m = [], f = [], x, y, i;
    for (y = 0; y < N; y++) { m.push(new Array(N).fill(0)); f.push(new Array(N).fill(0)); }
    function fn(x, y, d) { m[y][x] = d ? 1 : 0; f[y][x] = 1; }
    function box(cx, cy, r, light) {
      for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) {
        var px = cx + dx, py = cy + dy;
        if (px >= 0 && px < N && py >= 0 && py < N) fn(px, py, light.indexOf(Math.max(Math.abs(dx), Math.abs(dy))) < 0);
      }
    }
    for (i = 0; i < N; i++) { fn(6, i, i % 2 === 0); fn(i, 6, i % 2 === 0); }
    box(3, 3, 4, [2, 4]); box(N - 4, 3, 4, [2, 4]); box(3, N - 4, 4, [2, 4]); box(34, 34, 2, [1]);
    var r = mask;
    for (i = 0; i < 10; i++) r = (r << 1) ^ ((r >> 9) * 0x537);
    var fmt = (mask << 10 | r) ^ 0x5412, b = function (i) { return (fmt >> i) & 1; };
    for (i = 0; i < 6; i++) fn(8, i, b(i));
    fn(8, 7, b(6)); fn(8, 8, b(7)); fn(7, 8, b(8));
    for (i = 9; i < 15; i++) fn(14 - i, 8, b(i));
    for (i = 0; i < 8; i++) fn(N - 1 - i, 8, b(i));
    for (i = 8; i < 15; i++) fn(8, N - 15 + i, b(i));
    fn(8, N - 8, 1);
    i = 0;
    for (var right = N - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      var up = ((right + 1) & 2) === 0;
      for (var v = 0; v < N; v++) {
        y = up ? N - 1 - v : v;
        for (var j = 0; j < 2; j++) {
          x = right - j;
          if (!f[y][x] && i < w.length * 8) { m[y][x] = (w[i >> 3] >> (7 - (i & 7))) & 1; i++; }
        }
      }
    }
    for (y = 0; y < N; y++) for (x = 0; x < N; x++) if (!f[y][x] && MASKS[mask](x, y) === 0) m[y][x] ^= 1;
    return m;
  }
  function penalty(m) {
    var score = 0, x, y, dark = 0;
    function add(h, run) { if (h[0] === 0) run += N; h.unshift(run); h.length = 7; }
    function count(h) {
      var c = h[1], core = c > 0 && h[2] === c && h[4] === c && h[5] === c && h[3] === c * 3;
      return (core && h[0] >= c * 4 && h[6] >= c ? 1 : 0) + (core && h[6] >= c * 4 && h[0] >= c ? 1 : 0);
    }
    [0, 1].forEach(function (down) {
      for (var a = 0; a < N; a++) {
        var color = 0, run = 0, h = [0, 0, 0, 0, 0, 0, 0];
        for (var b = 0; b < N; b++) {
          var v = down ? m[b][a] : m[a][b];
          if (v === color) { run++; if (run === 5) score += 3; else if (run > 5) score++; }
          else { add(h, run); if (!color) score += count(h) * 40; color = v; run = 1; }
        }
        if (color) { add(h, run); run = 0; }
        add(h, run + N); score += count(h) * 40;
      }
    });
    for (y = 0; y < N; y++) for (x = 0; x < N; x++) {
      dark += m[y][x];
      if (y < N - 1 && x < N - 1 && m[y][x] === m[y][x + 1] && m[y][x] === m[y + 1][x] && m[y][x] === m[y + 1][x + 1]) score += 3;
    }
    return score + (Math.ceil(Math.abs(dark * 20 - N * N * 10) / (N * N)) - 1) * 10;
  }
  function matrix(text) {
    var w = words(text), best = null, low = 0;
    for (var k = 0; k < 8; k++) { var m = grid(w, k), s = penalty(m); if (!best || s < low) { best = m; low = s; } }
    return best;
  }
  // Dark on white whatever the theme, with its light border (4 modules).
  function svg(text) {
    var m = matrix(text), d = "", z = N + 8;
    m.forEach(function (row, y) {
      for (var x = 0; x < N; x++) if (row[x]) { var s = x; while (x < N && row[x]) x++; d += "M" + (s + 4) + " " + (y + 4) + "h" + (x - s) + "v1h-" + (x - s) + "z"; }
    });
    return "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 " + z + " " + z + "' shape-rendering='crispEdges'>" +
           "<path fill='#fff' d='M0 0h" + z + "v" + z + "h-" + z + "z'/><path fill='#000' d='" + d + "'/></svg>";
  }

  // -- on paper ---------------------------------------------------------------
  // [page width, height, margin, QR code's side] in mm, and the text's size
  // in points. "small": the QR code, the name and a short warning only.
  var SIZES = {
    letter: { page: [215.9, 279.4], margin: 18, qr: 90, pt: 12 },
    a4: { page: [210, 297], margin: 18, qr: 90, pt: 12 },
    r80: { page: [80, 170], margin: 4, qr: 60, pt: 9 },
    r58: { page: [58, 165], margin: 5, qr: 46, pt: 8 },
    l4x6: { page: [101.6, 152.4], margin: 5, qr: 50, pt: 8 },
    l2x1: { page: [57.15, 31.75], margin: 2, qr: 27, pt: 7, small: true }
  };
  function sheet(size, who, text, T) {
    var z = SIZES[size], d = root.document, el = d.createElement("div");
    el.id = "keysheet"; if (z.small) el.className = "small";
    function add(tag, cls, t) { var x = d.createElement(tag); x.className = cls; x.textContent = t; el.appendChild(x); return x; }
    var q = add("div", "kq", ""); q.innerHTML = svg(text);
    if (z.small) {
      add("b", "kn", who.nick); add("p", "", T.paper_short);
    } else {
      el.insertBefore(add("h1", "", T.paper_title), q);
      el.insertBefore(add("b", "kn", who.nick), q);
      add("p", "kw", T.paper_warn);
      add("p", "", T.paper_back);
      add("p", "", T.paper_text);
      add("p", "kt", text.replace(/=+$/, "").match(/.{1,4}/g).join(" "));
      add("p", "", T.paper_addr);
      add("p", "kt", who.address);
    }
    var s = d.createElement("style");
    s.id = "keystyle";
    s.textContent = "#keysheet{display:none}@page{size:" + z.page[0] + "mm " + z.page[1] + "mm;margin:0}" +      // (no margin of the page's: browsers print the date and the site there)
      "@media print{html,body{background:#fff!important;margin:0!important;padding:0!important;max-width:none!important;min-height:0!important;height:auto!important}" +
      "body::before,body::after{display:none!important}body>*{display:none!important}" +
      "body>#keysheet{display:block!important;box-sizing:border-box;padding:" + z.margin + "mm;color:#000;font:" + z.pt + "pt/1.35 sans-serif;text-align:center;overflow-wrap:anywhere}" +
      "#keysheet h1{font-size:1.5em;color:#000;margin:0 0 .2em}#keysheet p{margin:.5em 0;color:#000;font-size:1em}#keysheet .kn{font-size:1.4em;color:#000}" +
      "#keysheet .kw{font-weight:bold;border:1.5pt solid #000;padding:.4em}#keysheet .kt{font-family:monospace;overflow-wrap:break-word}" +
      "#keysheet .kq svg{width:" + z.qr + "mm;height:" + z.qr + "mm;display:block;margin:2mm auto}" +
      "body>#keysheet.small{display:grid!important;grid-template-columns:" + z.qr + "mm 1fr;column-gap:1mm;text-align:left;align-content:center}" +
      "#keysheet.small .kq{grid-row:1/3}#keysheet.small .kq svg{margin:0}#keysheet.small .kn{align-self:end;overflow-wrap:anywhere}#keysheet.small p{margin:0}}";
    return [s, el];
  }
  function clear() { ["keysheet", "keystyle"].forEach(function (i) { var e = root.document.getElementById(i); if (e) e.remove(); }); }
  // Puts the sheet in this page, which prints it alone; never shown on the
  // screen. It stays until the next one or until the page closes: a phone
  // may say "printed" before it has drawn it.
  function print(size, who, text, T) {
    clear();
    sheet(size, who, text, T).forEach(function (e) { root.document.body.appendChild(e); });
    root.print();
  }

  // -- the camera ---------------------------------------------------------------
  // Chrome on Android and on a Mac reads QR codes by itself; Firefox, Safari
  // and an iPhone don't: there, the file or the text.
  async function canScan() {
    try {
      return !!(root.navigator.mediaDevices && root.BarcodeDetector &&
                (await root.BarcodeDetector.getSupportedFormats()).indexOf("qr_code") >= 0);
    } catch (e) { return false; }
  }
  // Looks through the camera in video until a key passes: found(raw).
  // Returns the function that stops it; refused() if the camera is.
  function scan(video, found, refused) {
    var on = true, stream = null;
    function stop() { on = false; if (stream) stream.getTracks().forEach(function (t) { t.stop(); }); stream = null; video.srcObject = null; }
    root.navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(async function (s) {
      stream = s;
      if (!on) { stop(); return; }
      video.srcObject = s; await video.play();
      var eye = new root.BarcodeDetector({ formats: ["qr_code"] });
      while (on) {
        var codes = await eye.detect(video).catch(function () { return []; });
        for (var i = 0; on && i < codes.length; i++) { var raw = fromText(codes[i].rawValue); if (raw) { stop(); found(raw); return; } }
        await new Promise(function (r) { setTimeout(r, 200); });
      }
    }).catch(function () { if (on) { stop(); refused(); } });
    return stop;
  }

  // -- the two screens ------------------------------------------------------------
  function $(id) { return root.document.getElementById(id); }
  // The welcome page: "Use my own key". Read here, it's either a guest's
  // for this visit, or the new profile's (KEY.own, the register form).
  function portal(T) {
    var box = $("own"), f = $("ownf"), stop = null;
    function say(t) { $("osay").textContent = t || ""; }
    function camera(on) { $("cam").hidden = !on; $("scan").textContent = on ? T.scan_stop : T.scan; if (!on && stop) { stop(); stop = null; } }
    async function take(raw) {
      root.KEY.own = null; $("ownok").hidden = true; $("rkey").textContent = "";
      if (!raw) { say(T.not_key); return; }
      var id = await root.E2E.fromRaw(raw);
      root.KEY.own = raw; say(T.ready.replace("{addr}", root.E2E.hex(id.address))); $("ownok").hidden = false;
      $("rkey").textContent = T.reg.replace("{addr}", root.E2E.hex(id.address));
    }
    function refused() { say(T.not_key); }
    f.elements.key.oninput = function () { var t = this.value; if (t.trim()) take(fromText(t)).catch(refused); else { say(""); root.KEY.own = null; $("ownok").hidden = true; $("rkey").textContent = ""; } };
    f.elements.file.onchange = function () {
      var file = this.files[0]; if (!file) return;
      if (file.size > 1000) { take(null); return; }
      file.arrayBuffer().then(function (b) { return take(fromFile(new Uint8Array(b))); }).catch(refused);
    };
    canScan().then(function (ok) { $("scan").hidden = !ok; $("noscan").hidden = ok; });
    $("scan").onclick = function () {
      if (stop) { camera(false); return; }
      camera(true); say(T.scanning);
      stop = scan($("cam"), function (raw) { camera(false); take(raw).catch(refused); }, function () { camera(false); say(T.no_camera); });
    };
    box.ontoggle = function () { if (!box.open) camera(false); };
    f.onsubmit = function (e) {
      e.preventDefault(); if (!root.KEY.own) { say(T.not_key); return; }
      var nick = f.elements.nick.value.trim(), go = $("ownok").querySelector("button"), same = "same-origin";
      go.disabled = true; say(T.working);
      root.E2E.fromRaw(root.KEY.own).then(root.E2E.keepOwn)
        .then(function () { return root.fetch("/portal/guest", { method: "POST", redirect: "manual", credentials: same }); })
        .then(function () { if (nick) return root.fetch("/rrc/send", { method: "POST", body: "/nick " + nick, credentials: same }); })
        .then(function () { root.location.href = "/rrc"; })
        .catch(function () { go.disabled = false; say("?"); });
    };
    box.hidden = false;
  }
  // /profile: leaving with your key. The profile's password opens it here,
  // in the page; "Log out" asks first.
  function leave(T, nick) {
    var box = $("take"), f = $("takef"), tools = $("keytools"), out = $("logoutf"), who = null, text = "";
    function say(t) { $("tsay").textContent = t || ""; }
    out.onsubmit = function (e) {
      e.preventDefault(); box.open = true; $("outgo").hidden = false; box.scrollIntoView();
      f.elements.pw.focus();
    };
    $("outgo").onclick = function () { out.submit(); };      // (no submit event: really out)
    f.onsubmit = function (e) {
      e.preventDefault(); say(T.working);
      var E = root.E2E, pw = f.elements.pw.value, unlock;
      E.fromPassword(nick, pw).then(function (v) {
        unlock = v.unlock;
        return root.fetch("/portal/mine", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}", credentials: "same-origin" });
      }).then(function (r) { return r.json(); }).then(function (d) { return d.ok && d.lk ? E.unlockRaw(d.lk, unlock) : null; })
        .then(async function (raw) {
          if (!raw) { say(T.unlock_failed); return; }
          who = { nick: nick, address: E.hex((await E.fromRaw(raw)).address), raw: raw }; text = toText(raw);
          f.reset(); f.hidden = true; tools.hidden = false; say("");
        }).catch(function () { say("?"); });
    };
    $("kshow").onclick = function () { var q = $("kqr"); q.innerHTML = q.hidden ? svg(text) : ""; q.hidden = !q.hidden; this.textContent = q.hidden ? T.show : T.hide; };
    $("kprint").onclick = function () { print($("ksize").value, who, text, T); };
    $("kfile").onclick = function () {
      var a = root.document.createElement("a"), u = root.URL.createObjectURL(new root.Blob([who.raw], { type: "application/octet-stream" }));
      a.href = u; a.download = nick + ".identity"; a.click(); setTimeout(function () { root.URL.revokeObjectURL(u); }, 60000);
      say(T.saved.replace("{file}", a.download));
    };
    $("kcopy").onclick = function () { root.navigator.clipboard.writeText(text).then(function () { say(T.copied); }, function () { say("?"); }); };
  }

  root.KEY = { own: null, portal: portal, leave: leave, toText: toText, fromText: fromText, fromFile: fromFile, matrix: matrix, svg: svg,
               SIZES: SIZES, print: print, clear: clear, canScan: canScan, scan: scan };
})(typeof window !== "undefined" ? window : globalThis);
