"""A long answer from Sideband or NomadNet to someone in a browser (1.0.0-beta.168).

Reticulum's own library and LXMF's own router (what both apps are made of), a
computer Stump with its mailbox (propagation node) on, and a person whose page's
cryptography runs in node (long_reader.js). A short answer goes in one packet. A
long one asks for a link, which only the browser could open: LXMF gives up, then,
as both apps do by default, leaves it at the propagation node they found by
themselves, the Stump. The Stump hands it, still sealed, to the person: it opens
there, whole, from its writer. Needs rns, lxmf and node."""
import builtins, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
builtins.input = lambda *a: ""
import provisioner as P
import RNS, LXMF

IP, PORT, RNS_PORT = "127.0.0.1", 8168, 42168
FAIL = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:900]), flush=True)
    if not cond:
        FAIL.append(name)


def wait(cond, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        if cond():
            return True
        time.sleep(0.5)
    return bool(cond())


work = tempfile.mkdtemp(prefix="stump-long-")
os.makedirs(os.path.join(work, "rns"))
open(os.path.join(work, "rns", "config"), "w").write("""[reticulum]
  enable_transport = False
  share_instance = No
[logging]
  loglevel = 2
[interfaces]
  [[stump]]
    type = TCPServerInterface
    enabled = yes
    listen_ip = 127.0.0.1
    listen_port = %d
""" % RNS_PORT)
folder = os.path.join(work, "Stump")
os.makedirs(folder)
P._pc_copy_firmware(P.STUMP_APP_DIR, folder)
cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
cfg += P._pc_config_block({"pc_hotspot_name": "x", "pc_heltec": "none"})
cfg += ("\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = %r\nNODE_NAME = 'Souche'\nPROPAGATION_NODE = True\n"
        "CONFIG['interfaces'].append({'type': 'TCPClientInterface', 'name': 'ref', 'enabled': True,"
        " 'target_host': '127.0.0.1', 'target_port': %d})\n") % (PORT, IP, RNS_PORT)
open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)

rns = RNS.Reticulum(os.path.join(work, "rns"))
router = LXMF.LXMRouter(storagepath=os.path.join(work, "lxmf"))
me = router.register_delivery_identity(RNS.Identity(), display_name="Sid")


class Mailboxes:
    """Sideband's PropagationNodeDetector: the first one heard is used."""
    aspect_filter = "lxmf.propagation"

    def received_announce(self, destination_hash, announced_identity, app_data):
        if app_data and LXMF.pn_announce_data_is_valid(app_data) and router.get_outbound_propagation_node() is None:
            router.set_outbound_propagation_node(destination_hash)


RNS.Transport.register_announce_handler(Mailboxes())
log = open(os.path.join(work, "stump.out"), "w")
stump = subprocess.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stdout=log, stderr=subprocess.STDOUT)
reader, said = None, []
states = {}


def answer(to, text):
    """What Sideband does (sideband/core.py, message_notification): a failed
    message is tried again through the propagation node."""
    who = RNS.Destination(RNS.Identity.recall(to), RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
    m = LXMF.LXMessage(who, me, text, desired_method=LXMF.LXMessage.OPPORTUNISTIC)
    m.try_propagation_on_fail = True

    def done(m):
        states[text] = (m.state, m.method)
        if m.state == LXMF.LXMessage.FAILED and m.try_propagation_on_fail:
            m.try_propagation_on_fail = None
            m.delivery_attempts = 0
            if hasattr(m, "next_delivery_attempt"):
                del m.next_delivery_attempt
            m.packed = None
            m.desired_method = LXMF.LXMessage.PROPAGATED
            router.handle_outbound(m)
    m.register_delivery_callback(done)
    m.register_failed_callback(done)
    router.handle_outbound(m)


try:
    def up():
        try:
            return urllib.request.urlopen("http://%s:%d/node.json" % (IP, PORT), timeout=3).status == 200
        except Exception:
            return False
    check("the computer Stump runs, its mailbox on", wait(up, 60))
    made = subprocess.run([sys.executable, os.path.join(ROOT, "provisioner.py"), "--stamp-announces", folder, "--wait", "30"],
                          cwd=ROOT, stdin=subprocess.DEVNULL, timeout=300).returncode == 0
    check("its announce stamps made here", made)
    # (Its mailbox says it's there 10 s after the start, then every half hour:
    # started again, that's with its stamp, as on any day but the first.)
    stump.terminate()
    stump.wait(20)
    stump = subprocess.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    check("started again", wait(up, 60))
    reader = subprocess.Popen(["node", os.path.join(HERE, "long_reader.js"), os.path.join(ROOT, "final_firmware", "web", "e2e.js"),
                               "http://%s:%d" % (IP, PORT)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    threading.Thread(target=lambda: [said.append(l.strip()) for l in reader.stdout], daemon=True).start()
    check("someone in a browser there, with their own address", wait(lambda: any(l.startswith("ME ") for l in said), 120), said)
    lune = bytes.fromhex(json.loads([l for l in said if l.startswith("ME ")][0][3:])["address"])
    router.announce(me.hash)

    def known():
        if not RNS.Transport.has_path(lune):
            RNS.Transport.request_path(lune)
            time.sleep(3)
        return RNS.Identity.recall(lune) is not None and RNS.Transport.has_path(lune)
    check("the app finds that address, with Reticulum %s" % RNS.__version__, wait(known, 90))
    got = lambda: [json.loads(l[3:]) for l in said if l.startswith("IN ")]
    check("it found a mailbox by itself: the Stump's", wait(lambda: router.get_outbound_propagation_node() is not None, 60))
    answer(lune, "short answer")
    check("a short answer: opened on the page", wait(lambda: any(m.get("text") == "short answer" and m.get("from") == me.hash.hex() for m in got()), 60), (got(), said[-3:]))
    LONG = "Le sentier monte derri\u00e8re la for\u00eat, l\u00e0 o\u00f9 les b\u00fbches s\u00e8chent. " * 20
    t0 = time.time()
    answer(lune, LONG)
    ok = wait(lambda: any(m.get("text") == LONG for m in got()), 420)
    check("a long answer (%d characters): opened on the page, whole, from its writer" % len(LONG),
          ok and [m for m in got() if m.get("text") == LONG][0].get("from") == me.hash.hex(), (states.get(LONG), [str(m)[:200] for m in got()]))
    print("(it took %d s)" % (time.time() - t0))
    time.sleep(5)
    check("... once", sum(m.get("text") == LONG for m in got()) == 1)
    log.flush()
    out = open(os.path.join(work, "stump.out"), encoding="utf-8", errors="replace").read()
    check("the Stump never had its text", "sentier" not in out and not any(
        b"sentier" in open(os.path.join(d, f), "rb").read() for d, _, fs in os.walk(folder) for f in fs))
    check("no tracebacks in the Stump's log", "Traceback" not in out, out[-900:])
finally:
    for p in (reader, stump):
        if p is not None:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
    log.close()
    if FAIL:
        # What the Stump said, without its Reticulum's every packet.
        print("\n".join(l for l in open(os.path.join(work, "stump.out"), encoding="utf-8", errors="replace").read().splitlines()
                        if "[DBG" not in l and "[VERB" not in l)[-3500:])
    shutil.rmtree(work, ignore_errors=True)
print("FAILURES", FAIL, flush=True)
os._exit(1 if FAIL else 0)
