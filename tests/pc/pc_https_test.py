"""HTTPS on a computer Stump (1.0.0-beta.141).

A computer Stump with a certificate from your CA (the Provisioner's
--issue-cert --pc) serves HTTPS on 443: the log says so, a client that
trusts only that CA gets the chat over it, twice on one kept connection,
and /ca gives the CA. Before beta.141 it said "certificate or key rejected"
(Python's ssl took the certificate's text for a file name). Needs port 443:
root, or ip_unprivileged_port_start (the CI sets it). On the CI a missing
piece fails; elsewhere it skips."""
import builtins, contextlib, http.client, io, os, socket, ssl, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
builtins.input = lambda *a: ""
import provisioner as P
sys.path.insert(0, HERE)
from own_network import own_network
own_network()          # port 443, with nobody else on it

FAIL = []
# On GitHub (CI) nothing is skipped: what this test needs is set up there,
# so a missing piece fails, naming it (Rodrigo, 22 Dec). On someone's own
# computer, where 443 often can't be opened, it skips.
IN_CI = bool(os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"))


def cannot_run(why):
    if IN_CI:
        print("FAIL can't run on the CI: %s" % why)
        print("FAILURES ['%s']" % why.splitlines()[0].replace("'", ""))
        sys.exit(1)
    print("SKIP (%s)" % why)
    print("FAILURES []")
    sys.exit(0)


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:800]))
    if not cond:
        FAIL.append(name)


try:
    # As the Stump opens it: every address (its asyncio server reuses the
    # address too). Checking 127.0.0.1 alone missed a 443 already held at
    # another address on a CI runner (22 Dec): then say who holds it.
    t = socket.socket()
    t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    t.bind(("0.0.0.0", 443))
    t.listen(1)
    t.close()
except OSError as e:
    who = ""
    try:
        who = subprocess.run(["ss", "-ltnp", "sport = :443"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        pass
    cannot_run("port 443 can't be opened here: %s%s" % (e, ("\n" + who) if who else ""))
try:
    import cryptography  # noqa: F401
except ImportError:
    cannot_run("no cryptography for the CA")

work = tempfile.mkdtemp(prefix="stump-https-")
folder = os.path.join(work, "Stump")
os.makedirs(folder)
P._pc_copy_firmware(P.STUMP_APP_DIR, folder)
cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
cfg += P._pc_config_block({"pc_hotspot_name": "Mac", "pc_heltec": "none"})
cfg += "\nNODE_NAME = 'Mac'\nPC_HTTP_PORT = 8143\nPC_HOTSPOT_IP = '127.0.0.1'\n"
open(os.path.join(folder, "config.py"), "w", encoding="utf-8").write(cfg)
ca = os.path.join(work, "ca")
with contextlib.redirect_stdout(io.StringIO()):
    P.make_ca(ca)
    P.pc_addresses = lambda: ["127.0.0.1"]
    issued = P.issue_cert_pc(folder, ca)
check("--issue-cert --pc: the certificate in its tls/", issued and os.path.exists(os.path.join(folder, "tls", "fullchain.pem")))

logp = os.path.join(work, "log.txt")
log = open(logp, "w")
node = subprocess.Popen([sys.executable, "-u", "stump_pc.py"], cwd=folder, stdout=log, stderr=subprocess.STDOUT)
try:
    t0, text = time.time(), ""
    while time.time() - t0 < 60 and "[web] serving on port" not in text:
        time.sleep(1)
        text = open(logp, encoding="utf-8", errors="replace").read()
    web = [l for l in text.splitlines() if l.startswith("[web]")]
    check("its log: HTTPS on 443 for its address", any("HTTPS on 443 for 127.0.0.1" in l for l in web), web)
    ctx = ssl.create_default_context(cafile=os.path.join(ca, "ca.pem"))      # trusts only your CA
    got = []
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 443, context=ctx, timeout=20)
        for path in ("/rrc", "/rrc/poll?room=main&since=0"):
            c.request("GET", path)
            r = c.getresponse()
            got.append((path, r.status, r.getheader("Connection"), len(r.read())))
        c.close()
    except Exception as e:
        got.append(("error", repr(e)))
    check("a client trusting only your CA: the chat over HTTPS (certificate valid for the address)",
          got and got[0][:2] == ("/rrc", 200) and got[0][3] > 1000, got)
    check("... and a poll on the same kept connection", len(got) == 2 and got[1][1] == 200
          and (got[0][2] or "").lower() == "keep-alive", got)
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 443, context=ctx, timeout=20)
        c.request("GET", "/ca.pem")
        r = c.getresponse()
        body = r.read()
        check("/ca.pem: your CA, for phones", r.status == 200 and b"BEGIN CERTIFICATE" in body
              and body.strip() == open(os.path.join(ca, "ca.pem"), "rb").read().strip(), r.status)
    except Exception as e:
        check("/ca.pem: your CA, for phones", False, repr(e))
finally:
    node.terminate()
    try:
        node.wait(timeout=15)
    except Exception:
        node.kill()
    log.close()
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
