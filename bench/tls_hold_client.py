"""The laptop half of bench/tls_hold_probe.py (1.0.0-beta.136).

    python3 bench/tls_hold_client.py HOST [COUNT] [SECONDS] [PORT] [PATH]

Opens COUNT HTTPS connections to HOST:8443 one after another (30 by
default), keeps every one, and asks on each every 2 s for SECONDS (120),
as browsers poll on their kept connections. Prints how long each handshake
took, which connections were refused or dropped, and how many are still
answering at the end. The certificate isn't checked (the probe's own is a
throwaway).

PORT and PATH (22 Dec): 8443 and "/" by default, for tls_hold_probe.py. To
measure a real Stump instead, on its HTTPS port, asking what a chat page
asks every 2 s:

    python3 bench/tls_hold_client.py 192.168.0.10 20 240 443 "/rrc/poll?room=main&since=0"

Raise its limits for the test in its config.py first (CONN_MAX,
CONN_PER_CLIENT, CONN_KEEP_MAX, CONN_KEEP_PER_CLIENT; conn.py): one laptop
is one address, and a board takes 6 from one address. An answer other than
200 (503 busy) counts as dropped."""
import socket, ssl, sys, threading, time

HOST = sys.argv[1] if len(sys.argv) > 1 else "192.168.4.1"
COUNT = int(sys.argv[2]) if len(sys.argv) > 2 else 30
SECONDS = int(sys.argv[3]) if len(sys.argv) > 3 else 120
PORT = int(sys.argv[4]) if len(sys.argv) > 4 else 8443
PATH = sys.argv[5] if len(sys.argv) > 5 else "/"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
alive = {}
lock = threading.Lock()


def ask(s, i):
    path = PATH if PATH != "/" else "/?c=%d" % i
    s.sendall(b"GET %s HTTP/1.1\r\nHost: %s\r\nConnection: keep-alive\r\n\r\n" % (path.encode(), HOST.encode()))
    data = b""
    while b"\r\n\r\n" not in data:
        got = s.recv(1024)
        if not got:
            raise OSError("closed by the board")
        data += got
    head, rest = data.split(b"\r\n\r\n", 1)
    status = head.split(b"\r\n", 1)[0]
    if b" 200 " not in status + b" ":
        raise OSError("answered %s" % status.decode("latin-1"))
    n = int([l for l in head.split(b"\r\n") if l.lower().startswith(b"content-length")][0].split(b":")[1])
    while len(rest) < n:
        got = s.recv(1024)
        if not got:
            raise OSError("closed by the board")
        rest += got


def keep(i, s, until):
    try:
        while time.time() < until:
            time.sleep(2)
            ask(s, i)
    except Exception as e:
        with lock:
            alive[i] = "dropped after %.0f s: %s" % (time.time() - started, e)
        return
    with lock:
        alive[i] = "answering"


started = time.time()
until = started + SECONDS
threads = []
times = []
for i in range(1, COUNT + 1):
    t0 = time.time()
    try:
        raw = socket.create_connection((HOST, PORT), timeout=15)
        s = ctx.wrap_socket(raw, server_hostname=HOST)
        ask(s, i)
        hs = time.time() - t0
        times.append(hs)
        print("connection %2d: open in %.2f s" % (i, hs))
        t = threading.Thread(target=keep, args=(i, s, until), daemon=True)
        t.start()
        threads.append(t)
    except Exception as e:
        print("connection %2d: REFUSED or failed after %.2f s: %s" % (i, time.time() - t0, e))
        alive[i] = "refused"

print("\nHolding them; asking on each every 2 s for %d s..." % SECONDS)
for t in threads:
    t.join()
answering = [i for i, v in alive.items() if v == "answering"]
print("\n%d of %d still answering at the end." % (len(answering), COUNT))
for i in sorted(alive):
    if alive[i] != "answering":
        print("  connection %d: %s" % (i, alive[i]))
if times:
    st = sorted(times)
    print("Opening a connection: fastest %.2f s, median %.2f s, slowest %.2f s." % (st[0], st[len(st) // 2], st[-1]))
print("RESULT: %d connections held and answering" % len(answering))
