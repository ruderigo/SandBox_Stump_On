r"""
How many HTTPS connections can this board hold open at once, and what do
they cost in memory? (1.0.0-beta.136, the capacity measurement.)

Browsers keep their HTTPS connections open (the chat since beta.133), so
what limits a Stump is how many it can hold at once, not handshakes alone.
This serves HTTPS and keeps every connection open, answering each request on
it, the way the chat's kept connections work. Every 5 s it prints how many are
open and the free memory: the MicroPython heap and each of ESP-IDF's memory
regions (the network stack's buffers live there, not in the heap).

    1. Stop the Stump first, so its own connections don't count:
         mpremote connect PORT exec "import machine; machine.reset()"   (then Ctrl-C at boot)
       or start the board in safe mode.
    2. mpremote connect PORT run bench/tls_hold_probe.py
       It opens the board's own Wi-Fi if it isn't up ("StumpBench", no
       password) and serves https://<its address>:8443/ for 5 minutes.
    3. From a laptop on that Wi-Fi:
         python3 bench/tls_hold_client.py 192.168.4.1 30
       It opens 30 connections one after another, keeps them all, and asks
       on each every 2 s, as a browser polls.
    4. Paste both outputs. Reboot the board afterwards.

The board's image sets how many sockets exist in all (CONFIG_LWIP_MAX_SOCKETS:
10 before beta.136, 32 since): past that, new connections are refused and
the client says so. One is taken by the listening socket itself.

Uses the Stump's certificate (/tls) when installed, else tls_probe.py's
throwaway one (the client doesn't check it).
"""
import time, gc, sys
if "" not in sys.path:
    sys.path.insert(0, "")
import network
import uasyncio as asyncio

PORT = 8443
RUN_S = 300
open_now = [0]
peak = [0]
served = [0]
failed = [0]
hs_ms = []

# tls_probe.py's throwaway certificate, for "stump-probe.invalid": public,
# good for nothing but this measurement.
PROBE_CERT = """-----BEGIN CERTIFICATE-----
MIIBTTCB9aADAgECAgEBMAoGCCqGSM49BAMCMB4xHDAaBgNVBAMME3N0dW1wLXBy
b2JlLmludmFsaWQwIBcNMjYwMTAxMDAwMDAwWhgPMjA1NTEyMjUwMDAwMDBaMB4x
HDAaBgNVBAMME3N0dW1wLXByb2JlLmludmFsaWQwWTATBgcqhkjOPQIBBggqhkjO
PQMBBwNCAARakxmKSwJi7Y0RAJQ63l38+hvDHmolu7q1dgOzllh4KlB1SXNCrJ5n
tIO4qcTdqV4yA+XACM26MwY6BSeEXBKQoyIwIDAeBgNVHREEFzAVghNzdHVtcC1w
cm9iZS5pbnZhbGlkMAoGCCqGSM49BAMCA0cAMEQCIAQH9evImz5TF9fM2c/52Zy9
BGhkCOQddXkF1cQI1F/9AiArgW1tj5gnGjS9Y2+vncbGmU1PuohEbJw/7+yRQIt2
hg==
-----END CERTIFICATE-----"""
PROBE_KEY = """-----BEGIN EC PRIVATE KEY-----
MHcCAQEEIG0RIcsoQUAsL+rrz/zECLdwC8xJuwUKfgMNsD6RuxozoAoGCCqGSM49
AwEHoUQDQgAEWpMZiksCYu2NEQCUOt5d/Pobwx5qJbu6tXYDs5ZYeCpQdUlzQqye
Z7SDuKnE3aleMgPlwAjNujMGOgUnhFwSkA==
-----END EC PRIVATE KEY-----"""


def certificate():
    try:
        with open("/tls/fullchain.pem", "rb") as f:
            cert = f.read()
        with open("/tls/privkey.pem", "rb") as f:
            key = f.read()
        return cert, key, "the Stump's installed certificate"
    except OSError:
        return PROBE_CERT.encode(), PROBE_KEY.encode(), "the probe's throwaway certificate"


def wifi():
    ap = network.WLAN(network.AP_IF)
    if not ap.active() or ap.ifconfig()[0] == "0.0.0.0":
        ap.active(True)
        try:
            ap.config(essid="StumpBench", authmode=network.AUTH_OPEN)
        except Exception:
            pass
    return ap.ifconfig()[0]


def regions():
    """ESP-IDF's memory regions: [(free KB, total KB)]."""
    try:
        import esp32
        return [(r[1] // 1024, r[0] // 1024) for r in esp32.idf_heap_info(esp32.HEAP_DATA)]
    except Exception:
        return []


def memory():
    gc.collect()
    rs = regions()
    return "heap %d KB free; IDF regions free/total KB: %s" % (
        gc.mem_free() // 1024, ", ".join("%d/%d" % r for r in rs) or "n/a")


async def handle(reader, writer):
    t0 = time.ticks_ms()
    counted = False
    try:
        while True:
            first = await reader.readline()
            if not first:
                break
            if not counted:
                hs_ms.append(time.ticks_diff(time.ticks_ms(), t0))   # the handshake happens on the first read
                counted = True
                open_now[0] += 1
                peak[0] = max(peak[0], open_now[0])
            while True:
                line = await reader.readline()
                if not line or line in (b"\r\n", b"\n"):
                    break
            body = b"ok %d\n" % open_now[0]
            await writer.awrite(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: "
                                + str(len(body)).encode() + b"\r\nConnection: keep-alive\r\n\r\n" + body)
            served[0] += 1
    except Exception as e:
        failed[0] += 1
        print("connection failed:", e)
    finally:
        if counted:
            open_now[0] -= 1
        try:
            await writer.aclose()
        except Exception:
            pass


async def main():
    try:
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    except (ImportError, AttributeError) as e:
        print("RESULT: this MicroPython can't serve TLS (%s)" % e)
        return
    cert, key, where = certificate()
    ctx.load_cert_chain(cert, key)
    ip = wifi()
    print("Using %s. Before: %s" % (where, memory()))
    await asyncio.start_server(handle, "0.0.0.0", PORT, ssl=ctx)
    print("Serving https://%s:%d/ for %d s, keeping connections open." % (ip, PORT, RUN_S))
    t_end = time.ticks_add(time.ticks_ms(), RUN_S * 1000)
    lowest = None
    while time.ticks_diff(t_end, time.ticks_ms()) > 0:
        await asyncio.sleep(5)
        m = memory()
        free = gc.mem_free()
        lowest = free if lowest is None else min(lowest, free)
        print("%3d open (peak %d), %d answered, %d failed; %s" % (open_now[0], peak[0], served[0], failed[0], m))
    hs = sorted(hs_ms) or [0]
    print("\nPeak %d connections open at once; %d answered; %d failed." % (peak[0], served[0], failed[0]))
    print("Handshake: fastest %d ms, median %d ms, slowest %d ms." % (hs[0], hs[len(hs) // 2], hs[-1]))
    print("Lowest heap free: %d KB. Now: %s" % ((lowest or 0) // 1024, memory()))
    print("RESULT: held %d HTTPS connections at once" % peak[0])


asyncio.run(main())
