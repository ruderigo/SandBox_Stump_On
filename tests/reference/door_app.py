"""A standard Reticulum + LXMF app (what FireFly runs), with one plain UDP interface.
Run by test_door.py:  python door_app.py ROLE DIR [QUIET_S]
  H: the handheld, at the Stump's door on the Wi-Fi. It announces once, then only listens.
  P: the phone, on the radio side. It writes to H at once, then again after QUIET_S.
Prints "H GOT <text>" / "P DELIVERED <text> <seconds>" / "P FAILED <text>"."""
import os, sys, time
role, work = sys.argv[1], sys.argv[2]
quiet_s = float(sys.argv[3]) if len(sys.argv) > 3 else 0
# On one machine every app sends from 127.0.0.1, so that is where the Stump answers H.
listen, port = {"H": ("127.0.0.1", 4243), "P": ("127.0.0.1", 5001)}[role]
cfg = os.path.join(work, role)
os.makedirs(cfg)
open(os.path.join(cfg, "config"), "w").write(f"""[reticulum]
  enable_transport = No
  share_instance = No
[logging]
  loglevel = 2
[interfaces]
  [[Stump]]
    type = UDPInterface
    enabled = yes
    listen_ip = {listen}
    listen_port = {port}
    forward_ip = 127.0.21.1
    forward_port = {port}
""")
import RNS, LXMF
# Reticulum 1.6.1 makes a stamp (proof of work) before a new address's first
# announce goes out, and before each path request. These apps are new at each
# run, so how long that took decided this test: 10 to 40 seconds here, over a
# minute on the CI's runners. Both are switched off: this test is about the
# door, not about stamps. In code, because 1.6.1 reads "stamp_destinations =
# no" in the config without acting on it (it only ever switches them on).
# From 1.6.2 an app that makes no stamps also refuses other apps' traffic
# without them, so enforcing is switched off with them: on both sides, or
# the other app's unstamped announce is thrown away (2 Dec 2026).
# DOOR_STAMPS=on (the closed-Stump test): left as Reticulum has them, on.
if os.environ.get("DOOR_STAMPS") != "on":
    RNS.Transport.STAMP_DESTINATIONS = False
    RNS.Transport.STAMP_PRS = False
    RNS.Transport.STAMPS_ENFORCED = False
    RNS.Transport.LR_STAMPS_ENFORCED = False
RNS.Reticulum(cfg)
router = LXMF.LXMRouter(storagepath=os.path.join(cfg, "lxmf"))
me = router.register_delivery_identity(RNS.Identity(), display_name=role)
router.register_delivery_callback(lambda m: print(role, "GOT", m.content_as_string(), flush=True))
addr = os.path.join(work, role + ".addr")
open(addr + ".tmp", "w").write(me.hash.hex())
os.rename(addr + ".tmp", addr)
router.announce(me.hash)
print(role, "UP", flush=True)
if role == "H":
    while True:
        time.sleep(1)

h_file = os.path.join(work, "H.addr")
while not os.path.exists(h_file):
    time.sleep(0.2)
h = bytes.fromhex(open(h_file).read())


# With stamps on, Reticulum 1.6.1 makes every stamp in one worker, one job
# at a time: the path request's stamp (cost 15.8, quick) can wait behind
# this app's own first announce stamp (cost 25: seconds to minutes on a
# busy machine). So the route can take that long to ask for.
PATH_WAIT = 300 if os.environ.get("DOOR_STAMPS") == "on" else 40


def send(text):
    t0 = time.time()
    while not RNS.Transport.has_path(h) and time.time() - t0 < PATH_WAIT:
        RNS.Transport.request_path(h)
        time.sleep(2)
    ident = RNS.Identity.recall(h)
    if ident is None:
        print("P FAILED", text, "(no route to H)", flush=True)
        return
    dest = RNS.Destination(ident, RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
    m = LXMF.LXMessage(dest, me, text, desired_method=LXMF.LXMessage.OPPORTUNISTIC)
    state = {}
    m.register_delivery_callback(lambda x: state.setdefault("ok", time.time()))
    m.register_failed_callback(lambda x: state.setdefault("failed", True))
    router.handle_outbound(m)
    t1 = time.time()
    while not state and time.time() - t1 < 90:
        time.sleep(0.1)
    if "ok" in state:
        print("P DELIVERED", text, "%.1f" % (state["ok"] - t0), flush=True)
    else:
        print("P FAILED", text, flush=True)


send("right-away")
time.sleep(quiet_s)
send("after-quiet")
print("P DONE", flush=True)
os._exit(0)
