# The micro Reticulum's side of tests/e2e/e2e_test.js: opens what the
# browser sealed, and seals for the browser, as a Stump (or, in E5, an
# app) would. Run by the test with CPython (pc/pc_compat).
import sys, os, json, base64, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "pc", "pc_compat"), os.path.join(ROOT, "final_firmware")]
import stump_host
stump_host.install(os.path.join(ROOT, "final_firmware"))
from urns.log import set_loglevel, LOG_NONE
set_loglevel(LOG_NONE)
from urns.identity import Identity
from urns.destination import Destination
from urns import umsgpack


def lxmf_address(ident):
    return Destination.hash(ident, "lxmf", "delivery")


def pub_identity(pub):
    i = Identity(create_keys=False)
    i.load_public_key(pub)
    return i


cmd = sys.argv[1]
a = json.loads(sys.stdin.read())
if cmd == "new":
    i = Identity()
    print(json.dumps({"prv": i.get_private_key().hex(), "pub": i.get_public_key().hex(),
                      "address": lxmf_address(i).hex()}))
elif cmd == "open":
    # What the browser sealed for prv: decrypted, its signature checked
    # against the sender's public key, its payload read.
    me = Identity.from_bytes(bytes.fromhex(a["prv"]))
    raw = base64.b64decode(a["sealed"][len("e2e1:"):])
    dest, inner = raw[:16], me.decrypt(raw[16:])
    src, sig, payload = inner[:16], inner[16:80], inner[80:]
    sender = pub_identity(bytes.fromhex(a["sender_pub"]))
    hashed = dest + src + payload
    import hashlib
    ok = sender.validate(sig, hashed + hashlib.sha256(hashed).digest())
    p = umsgpack.unpackb(payload)
    print(json.dumps({"dest_ok": dest == lxmf_address(me), "src_ok": src == lxmf_address(sender), "sig_ok": bool(ok),
                      "text": p[2].decode(), "title": p[1].decode(), "fields": p[3] or {}, "ts": p[0]},
                     default=lambda b: bytes(b).hex()))
elif cmd == "seal":
    # A DM sealed by the micro Reticulum for the browser's identity, as
    # LXMF's propagated form: its address, then the sealed rest.
    me = Identity.from_bytes(bytes.fromhex(a["prv"]))
    to = pub_identity(bytes.fromhex(a["to_pub"]))
    dest, src = lxmf_address(to), lxmf_address(me)
    payload = umsgpack.packb([time.time(), b"", a["text"].encode(), {}])
    hashed = dest + src + payload
    import hashlib
    sig = me.sign(hashed + hashlib.sha256(hashed).digest())
    print(json.dumps({"sealed": "e2e1:" + base64.b64encode(dest + to.encrypt(src + sig + payload)).decode()}))
