"""A standard Reticulum + LXMF app (what Sideband and FireFly run), on the radio side of a Stump.
Run by test_letters.py:  python letters_app.py DIR
Prints "GOT <from> <length or text> <signature good>"; answers the second message to the address
it came from, and prints "DELIVERED" once that one is proven."""
import os, sys, threading, time
work = sys.argv[1]
cfg = os.path.join(work, "app")
os.makedirs(cfg)
open(os.path.join(cfg, "config"), "w").write("""[reticulum]
  enable_transport = No
  share_instance = No
[logging]
  loglevel = 2
[interfaces]
  [[Stump]]
    type = UDPInterface
    enabled = yes
    listen_ip = 127.0.0.1
    listen_port = 5001
    forward_ip = 127.0.21.1
    forward_port = 5001
""")
import RNS, LXMF
# Its own aren't made (a minute of work); alice's is asked for, as Reticulum
# 1.6.2 does by default (1.0.0-beta.159).
RNS.Transport.STAMP_DESTINATIONS = False
RNS.Transport.STAMP_PRS = False
RNS.Transport.STAMPS_ENFORCED = True
RNS.Transport.LR_STAMPS_ENFORCED = False
RNS.Reticulum(cfg)
router = LXMF.LXMRouter(storagepath=os.path.join(cfg, "lxmf"))
me = router.register_delivery_identity(RNS.Identity(), display_name="Odile")


def answer(to):
    dest = RNS.Destination(RNS.Identity.recall(to), RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
    # As Sideband (core.py send_message) and NomadNet (Conversation.send) choose:
    # one packet only to an address that announced a ratchet, else a link, which
    # a browser's address can't take (1.0.0-beta.159).
    one = not router.delivery_link_available(to) and RNS.Identity.current_ratchet_id(to) is not None
    print("METHOD", "packet" if one else "link", flush=True)
    m = LXMF.LXMessage(dest, me, "bien recu", desired_method=LXMF.LXMessage.OPPORTUNISTIC if one else LXMF.LXMessage.DIRECT)
    m.register_delivery_callback(lambda x: print("DELIVERED", flush=True))
    m.register_failed_callback(lambda x: print("FAILED", flush=True))
    router.handle_outbound(m)


def got(m):
    t = m.content_as_string()
    print("GOT", m.source_hash.hex(), t if len(t) < 40 else len(t), m.signature_validated, flush=True)
    if t == "deux":
        threading.Timer(1, answer, (m.source_hash,)).start()


router.register_delivery_callback(got)
router.announce(me.hash)
print("UP", flush=True)
while True:
    time.sleep(1)
