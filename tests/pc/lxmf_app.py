# An LXMF app near a Stump (a FireFly or Sideband on LoRa, as far as the Stump
# can tell), on the Stump's own urns, over a UDP link standing in for the
# radio. Used by pc_lora_sealed_test.py: python3 lxmf_app.py FOLDER NAME
# LISTEN_IP LISTEN_PORT STUMP_IP STUMP_PORT. Commands on stdin: "announce",
# "write <address> <json text>"; prints ME, IN {...}, DELIVERED <text>.
import os, sys, json, threading
HERE, NAME, LIP, LPORT, SIP, SPORT = sys.argv[1:7]
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, "pc_compat"), HERE]
import stump_host
stump_host.install(HERE)
import uasyncio as asyncio
from urns.reticulum import Reticulum
from urns.lxmf import LXMRouter

rns = Reticulum()
rns.config = {"enable_transport": False, "interfaces": [
    {"type": "UDPInterface", "name": "air", "enabled": True, "listen_ip": LIP, "listen_port": int(LPORT),
     "forward_ip": SIP, "forward_port": int(SPORT)}]}
rns.setup_interfaces()
router = LXMRouter(identity=rns.identity)
dest = router.register_delivery_identity(rns.identity, display_name=NAME)
print("ME " + dest.hexhash, flush=True)
router.register_delivery_callback(lambda m: print("IN " + json.dumps(
    {"from": m.source_hash.hex(), "text": m.content_as_string(), "ok": bool(m.signature_validated)}), flush=True))
router.register_announce_callback(lambda h, name: print("HEARD %s %s" % (h.hex(), name), flush=True))
cmds = []


def read_stdin():
    for line in sys.stdin:
        cmds.append(line.rstrip("\n"))


threading.Thread(target=read_stdin, daemon=True).start()


async def drive():
    while True:
        await asyncio.sleep(0.2)
        while cmds:
            c = cmds.pop(0)
            try:
                if c == "announce":
                    router.announce()
                elif c.startswith("write "):
                    _, to, text = c.split(" ", 2)
                    m = router.send_message(bytes.fromhex(to), json.loads(text))
                    rc = getattr(getattr(m, "packet", None), "receipt", None)
                    if rc is not None:
                        rc.set_timeout(60)
                        rc.set_delivery_callback(lambda r, t=text: print("DELIVERED " + t, flush=True))
                    print("SENT " + text, flush=True)
            except Exception as e:
                print("ERR %r" % e, flush=True)


async def main():
    asyncio.create_task(drive())
    await rns.run()


asyncio.run(main())
