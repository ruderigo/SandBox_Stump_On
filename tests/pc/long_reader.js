// The person in a browser, for pc_long_answer_test.py: the page's own
// cryptography (web/e2e.js) over plain HTTP, without a browser. Prints ME
// {address}, then IN {text, from, ok} for each sealed DM opened.
"use strict";
globalThis.isSecureContext = true;
require(process.argv[2]);
const E = globalThis.E2E, S = process.argv[3], V = "v" + "ab12".repeat(5), H = { Cookie: "stump_v=" + V + "; stump_in=" + V };
(async () => {
  const me = await E.newIdentity(true), wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const give = async (stamp) => {
    const d = await (await fetch(S + "/rrc/key?me=1", { headers: H })).json();
    await fetch(S + "/rrc/key", { method: "POST", headers: H, body: E.hex(me.pub) + " " + (await E.prove(me, d.challenge)) + " " + (await E.announce(me, "Lune", stamp)) });
  };
  await fetch(S + "/rrc/poll?room=main&since=0", { headers: H });
  await give();
  // (what makeStamp does in a worker: Reticulum 1.6.2 refuses an announce without)
  const c = globalThis.crypto, name = Buffer.from(await c.subtle.digest("SHA-256", Buffer.from("lxmf.delivery"))).subarray(0, 10);
  const stamp = E.hex(E.stampWork(Buffer.concat([me.address, me.pub, name]), c.getRandomValues(new Uint8Array(14))));
  await give(stamp);
  console.log("ME " + JSON.stringify({ address: E.hex(me.address), stamped: !!stamp }));
  const lookup = async (addr) => { const r = await fetch(S + "/rrc/key?addr=" + addr, { headers: H }); const d = await r.json(); return d.pub ? E.unhex(d.pub) : null; };
  let last = 0;
  for (;;) {
    const d = await (await fetch(S + "/rrc/poll?room=main&since=0&dms=" + last, { headers: H })).json().catch(() => ({}));
    for (const m of d.dms || []) {
      if (m.id <= last) continue;
      last = m.id;
      if (!E.isSealed(m.body)) continue;
      let got = null;                      // (its writer's announce may still be on its way)
      for (let i = 0; i < 20 && !(got && got.text); i++) { if (i) await wait(1500); got = await E.open(me, m.body, lookup).catch((e) => ({ error: String(e) })); }
      console.log("IN " + JSON.stringify({ text: got.text, from: got.from, error: got.error }));
    }
    await wait(1000);
  }
})().catch((e) => { console.log("CRASH " + e.stack); process.exit(1); });
