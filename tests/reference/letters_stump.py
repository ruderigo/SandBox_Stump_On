"""A Stump's side of sealed DMs with an app (letters.py), on its own Reticulum (urns).
Run by test_letters.py:  python letters_stump.py FOLDER   (a copy of final_firmware with pc_compat in it)
alice's browser is played here: her key, her announce, what she seals, opens and proves."""
import os, sys, time
HERE = sys.argv[1]
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, "pc_compat"), HERE]
import stump_host
stump_host.install(HERE)
import uasyncio as asyncio
from urns import umsgpack
from urns.identity import Identity
from urns.lxmf import LXMRouter
from urns.reticulum import Reticulum
import rrc, rrc_mesh, letters

rns = Reticulum()
rns.config = {"enable_transport": True, "interfaces": [
    {"type": "DoorInterface", "name": "air", "enabled": True, "listen_ip": "127.0.21.1", "listen_port": 5001}]}
rns.setup_interfaces()
router = LXMRouter(identity=rns.identity)
router.register_delivery_identity(rns.identity, display_name="LaBuche")
rrc_mesh.install_announce_handler(router)
A = "v" + "a" * 20
# A test identity and the stamp the page's code made for it (web/e2e.js
# stampWork): Reticulum 1.6.2 takes no announce without one.
alice = Identity.from_bytes(bytes.fromhex("405a56b0c336a77e9ec5d2b7d3c51b60256b2f8df55a507567adf289872630737fe36fe0cdbef3f0b8da839feaf6f174eacd6c4e5493974aa4ed76f8d9b36da7"))
STAMP = bytes.fromhex("a685947127169aba46930185484b")
pub, addr = alice.get_public_key(), rrc._lxmf_address(alice.get_public_key())
rrc.touch_user(A, nick="alice")
rrc.prove_key(A, pub.hex(), alice.sign(("stump-key:" + rrc.key_challenge(A)).encode()).hex())
rnd = os.urandom(5) + int(time.time()).to_bytes(5, "big")
app = umsgpack.packb([b"alice", None, []]) + b"\xc1\x00" + STAMP + b"\x00\x00"
ratchet = pub[:32]                      # (her own key once more: web/e2e.js, 1.0.0-beta.159)
assert letters.give(A, (pub + rrc._LXMF_NAME + rnd + ratchet + alice.sign(addr + pub + rrc._LXMF_NAME + rnd + ratchet + app) + app).hex())
print("ALICE", addr.hex(), flush=True)


def seal(to, text):
    d = rrc._lxmf_address(to.get_public_key())
    p = umsgpack.packb([time.time(), b"", text.encode(), {}])
    h = d + addr + p
    return rrc.SEALED_PREFIX + rrc._b64(data=d + to.encrypt(addr + alice.sign(h + Identity.full_hash(h)) + p))


async def main():
    asyncio.create_task(rns.run())
    said, proved, seen = False, False, 0
    while True:
        await asyncio.sleep(0.5)
        for h in list(rrc._reachable):
            if not said and rrc.lora_key(h):
                said = True
                for t in ("x" * letters.MAX_TEXT, "deux"):
                    letters.queue(h, {"nick": "alice", "body": seal(Identity.recall(bytes.fromhex(h)), t), "t0": rrc._steady_ms()})
        await letters.run()
        for m in rrc.dms_since(A, seen):
            seen = m["id"]
            raw = rrc._b64(text=m["body"][len(rrc.SEALED_PREFIX):])
            x = alice.decrypt(raw[16:])
            src, sig, p = x[:16], x[16:80], x[80:]
            v = umsgpack.unpackb(p)
            ok = Identity.recall(src).validate(sig, raw[:16] + src + p + Identity.full_hash(raw[:16] + src + p))
            print("ALICE OPENED", v[2].decode(), ok, len(v), flush=True)
            ph = Identity.full_hash(b"\x00" + raw[:16] + b"\x00" + raw[16:])
            print("PROOF", letters.prove(A, ph.hex(), alice.sign(ph).hex()), flush=True)
        if said and not proved and not letters._out:
            print("ALL PROVED", flush=True)
            proved = True


asyncio.run(main())
