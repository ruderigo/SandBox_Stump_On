# Finding Stumps on a Wi-Fi without knowing their address.
#
# A Stump on a home or office Wi-Fi gets its address from the router, and
# the router can change it (a computer Stump went .172 -> .175 -> .176 in a
# week). An app that remembered the address then talks to nothing. So
# every Stump -- the CAM and a computer alike -- answers a tiny question on
# the local network, and says where it is in its announce:
#
#   1. "Who's a Stump here?": a UDP datagram to port PORT (4244), sent as a
#      broadcast (255.255.255.255, or the subnet's) or straight to one
#      address. Its first bytes are QUERY ("STUMP?"); anything after them
#      is ignored (room for a version). Every Stump that hears it answers
#      the sender, unicast, with one JSON object (card()):
#        {"stump": 1, "name": "macOS", "lxmf": "<32 hex>",
#         "release": "1.0.0-beta.21", "http": ["http://192.168.0.176/"],
#         "here": "http://192.168.0.176/", "door": 4243}
#      "door" (1.0.0-beta.90): the UDP port where this Stump takes
#      Reticulum from the apps on its Wi-Fi; absent when it has none.
#      "up" (1.0.0-beta.139): seconds this run has been up; "reset": why
#      the run before ended ("power", "watchdog", "crash", "chip",
#      "planned", "stopped"), absent on a first start.
#      "lxmf" is the Stump's identity (its LXMF delivery address): it
#      never changes, so an app keeps a Stump by it, and finds its current
#      address again by asking. "http" lists every address it serves its
#      pages on; "here" is the one on the asker's network (or "").
#   2. Its announce: the "stump.node" beacon's data gains a fifth item, the
#      same "http" list, and the beacon goes out again soon after the
#      address changes (watch_loop).
#   3. GET /stumps.json (barkeep): this Stump's card and the other Stumps
#      it knows, each with the addresses its own beacon gave.
#
# Nothing to install, nothing to set on the router; a Wi-Fi that keeps its
# devices from seeing each other (some guest networks) blocks this, as it
# blocks everything else local.

import time
import steady              # how long since a Stump was heard (1.0.0-beta.110)

try:
    import ujson as json
except ImportError:
    import json

PORT = 4244
QUERY = b"STUMP?"
WATCH_S = 30            # how often the addresses are looked at
MAX_ANSWERS_PER_S = 5   # a flood of questions doesn't keep the Stump busy

WEB_PORT = 80           # set by barkeep once its server is up (8080 on a busy computer)
_state = {"urls": [], "sock": None, "answers": [], "error": None, "answered": 0}


def addresses():
    """This Stump's IPv4 addresses visitors can reach, now: on a computer,
    its hotspot address and its addresses on the networks it's on; on the
    CAM, its own access point and the Wi-Fi it joined."""
    out = []

    def add(ip):
        if ip and ip != "0.0.0.0" and not ip.startswith("127.") and ip not in out:
            out.append(ip)
    try:
        import stump_host
    except ImportError:
        stump_host = None
    if stump_host is not None:
        # No name lookups here: resolving the computer's own hostname can
        # hang for many seconds (macOS), and this runs every WATCH_S and on
        # every question. The hotspot address set in config.py, the
        # well-known hotspot addresses this computer holds, and the address
        # of its default route.
        want = stump_host.setting("PC_HOTSPOT_IP", "auto")
        if want and want != "auto":
            add(want)
        for ip in getattr(stump_host, "WELL_KNOWN", ()):
            if _is_mine(ip):
                add(ip)
        add(_route_ip())
        return out
    try:
        import network
        for itf in (network.STA_IF, network.AP_IF):
            w = network.WLAN(itf)
            if w.active() and (itf == network.AP_IF or w.isconnected()):
                add(w.ifconfig()[0])
    except Exception:
        pass
    return out


def _is_mine(ip):
    """Is this address one of this computer's? (Binding to it only works if
    so -- no name lookup.)"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind((ip, 0))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _route_ip():
    """The address of this computer's default route (sends nothing)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def urls(ips=None):
    port = "" if WEB_PORT in (80, None) else ":%d" % WEB_PORT
    return ["http://%s%s/" % (ip, port) for ip in (addresses() if ips is None else ips)]


def _same_net(a, b):
    """Same /24: on a home Wi-Fi or a Stump's own, close enough."""
    return a.split(".")[:3] == b.split(".")[:3]


def card(asker_ip=None):
    """What this Stump says about itself (see the top of this file)."""
    try:
        import rrc
        node = rrc.NODE or {}
        info = rrc.NODE_INFO or {}
    except ImportError:
        node, info = {}, {}
    try:
        from config import NODE_NAME as name
    except ImportError:
        name = node.get("name") or "Stump"
    ips = addresses()
    here = ""
    if asker_ip:
        for ip in ips:
            if _same_net(ip, asker_ip):
                here = urls([ip])[0]
                break
    out = {"stump": 1, "name": node.get("name") or name, "lxmf": node.get("lxmf") or "",
           "release": info.get("release") or "", "http": urls(ips), "here": here}
    door = door_port()
    if door:
        out["door"] = door       # Reticulum over UDP for the apps on this Wi-Fi (urns/interfaces/door.py)
    try:
        # How long it's been up and why it last restarted (1.0.0-beta.139):
        # a restart anywhere is seen from a laptop, no cable needed.
        import keepalive
        st = keepalive.status()
        out["up"] = st["uptime_s"]
        if st.get("last_reset"):
            out["reset"] = st["last_reset"]
    except Exception:
        pass
    return out


def door_port():
    """The UDP port of this Stump's door, or 0 when it has none."""
    try:
        from urns.transport import Transport
        for i in Transport.interfaces:
            if i.__class__.__name__ == "DoorInterface" and getattr(i, "online", False):
                return int(i.listen_port)
    except Exception:
        pass
    return 0


def answer(data, asker_ip):
    """The reply to one datagram, or None (not a question, or too many)."""
    if not bytes(data[:len(QUERY)]) == QUERY:
        return None
    now = steady.s()
    _state["answers"] = [t for t in _state["answers"] if now - t < 1]
    if len(_state["answers"]) >= MAX_ANSWERS_PER_S:
        return None
    _state["answers"].append(now)
    _state["answered"] += 1
    return json.dumps(card(asker_ip)).encode()


def _open():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    except Exception:
        pass
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    except Exception:
        pass
    s.bind(socket.getaddrinfo("0.0.0.0", PORT)[0][-1])
    s.setblocking(False)
    return s


def _ip_of(addr):
    from urns.interfaces import ip_of          # one copy, shared with the chain and the door
    return ip_of(addr)


async def loop():
    """Answers "who's a Stump here?" for as long as the Stump runs."""
    import uasyncio as asyncio
    try:
        s = _state["sock"] = _open()
        print("[discovery] answering on UDP port %d" % PORT)
    except Exception as e:
        _state["error"] = str(e)
        print("[discovery] not answering on UDP port %d: %s" % (PORT, e))
        return
    while True:
        try:
            data, addr = s.recvfrom(256)
        except OSError:
            await asyncio.sleep(0.2)
            continue
        except Exception:
            await asyncio.sleep(0.5)
            continue
        try:
            reply = answer(data, _ip_of(addr))
            if reply:
                s.sendto(reply, addr)
        except Exception as e:
            print("[discovery] couldn't answer:", e)
        await asyncio.sleep(0)


def changed():
    """True once each time the addresses differ from last time looked."""
    now = urls()
    if now != _state["urls"]:
        first = not _state["urls"]
        _state["urls"] = now
        _write_addresses()
        return not first
    return False


ADDRESSES_FILE = "addresses.json"


def _write_addresses():
    """On a computer (1.0.0-beta.140): its addresses now, in its own folder,
    for Arborist -- a page can't ask a Stump (no UDP, and the Stump's pages
    aren't readable from another page), but it can read a folder the person
    picks. {"name", "ips", "http"}; rewritten whenever they change."""
    try:
        import stump_host
    except ImportError:
        return                   # a board: no stump_host, nothing to write
    if not getattr(stump_host, "IS_PC", False):
        return
    try:
        import json, os
        path = os.path.join(stump_host.ROOT or ".", ADDRESSES_FILE)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"name": card().get("name") or "", "ips": addresses(), "http": list(_state["urls"])}, f)
        os.replace(tmp, path)
    except Exception as e:
        print("[discovery] couldn't write %s: %s" % (ADDRESSES_FILE, e))


async def watch_loop():
    """The address changed (the router gave a new one): say so soon -- the
    beacon (with the new "http") and the LXMF announce go out again."""
    import uasyncio as asyncio
    changed()
    while True:
        await asyncio.sleep(WATCH_S)
        try:
            if changed():
                print("[discovery] this Stump's address is now %s" % ", ".join(_state["urls"]))
                import chain
                chain.link_event()
        except Exception:
            pass


# ── Knocking on the doors on this Wi-Fi (1.0.0-beta.119) ────────────────
#
# A board can't run Reticulum's local discovery (AutoInterface needs IPv6,
# MicroPython's ESP32 sockets are IPv4 only), so it opens the door
# (urns/interfaces/door.py) instead. But a door only answers: two boards on
# the same home Wi-Fi each waited for the other to knock, and never met
# without a chain (roadmap M1.2, the wild Stump). So, once a minute, a
# Stump with a door that has joined a Wi-Fi asks "who's a Stump here?" on
# it and says hello at every door that answers. Each learns the other (the
# hello one way, its ACK the other), and Reticulum carries the rest: the
# Stumps relay for each other like any two nodes on one network.
#
# Not on a Stump in a chain: its Stumps already link over the chain, and a
# second road beside it would let Reticulum route chain lines over the
# door (rrc_mesh counts a sibling only on a chain interface). TribeNet will
# take the chain's place. DOOR_KNOCK = False in config.py turns it off.

KNOCK_EVERY_S = 60      # how often the Stumps on this Wi-Fi are asked for and knocked on
KNOCK_FIRST_S = 5       # after the start: the Wi-Fi joined, the door open (15 before 1.0.0-beta.153)
KNOCK_SOON_S = (5, 8)   # then again, for the Stumps that weren't up yet; every KNOCK_EVERY_S after
KNOCK_GAP_S = 10        # a stranger at the door: asked for sooner, but not more often than this
_look = {"soon": False, "at": -999}


def look_soon():
    """Someone new is at the door: maybe a Stump that just came."""
    _look["soon"] = True

KNOCK_WAIT_S = 2.0      # how long the answers to one question are listened for
_knocked = {}           # ip -> {"name", "lxmf", "at"}: Stumps whose doors were knocked on
_stumps = {}            # ip -> steady.s(): every address that answered "STUMP?" as a Stump (beta.126)


def _door():
    """This Stump's door while it is up, or None. On a computer: its road to
    the boards (StumpRoadInterface, 1.0.0-beta.124), which knocks the same way."""
    try:
        from urns.transport import Transport
        for i in Transport.interfaces:
            if i.__class__.__name__ in ("DoorInterface", "StumpRoadInterface") and getattr(i, "online", False):
                return i
    except Exception:
        pass
    return None


def lan_ip():
    """This Stump's address on the Wi-Fi it joined (a home or office
    Wi-Fi, not its own hotspot), or None when it joined none."""
    try:
        import stump_host
    except ImportError:
        stump_host = None
    if stump_host is not None:
        return _route_ip()
    try:
        import network
        w = network.WLAN(network.STA_IF)
        if w.active() and w.isconnected():
            ip = w.ifconfig()[0]
            return ip if ip and ip != "0.0.0.0" else None
    except Exception:
        pass
    return None


def knock_wanted():
    """Knock only on a Stump that is in no chain, unless turned off."""
    try:
        import config
        if not getattr(config, "DOOR_KNOCK", True):
            return False
    except ImportError:
        pass
    try:
        import chain
        return chain.settings() is None
    except Exception:
        return True


def knocked():
    """[{"ip", "name", "lxmf", "heard_s"}], newest first: the Stumps whose
    doors this Stump knocked on (each answered "STUMP?" with a door)."""
    now = steady.s()
    return [{"ip": ip, "name": v["name"], "lxmf": v["lxmf"], "heard_s": int(now - v["at"])}
            for ip, v in sorted(_knocked.items(), key=lambda kv: -kv[1]["at"])]


def is_stump(ip):
    """Whether ip is a Stump: it answered "STUMP?" as one, door or no door
    (a computer's road has none, 1.0.0-beta.124). A Stump that meshes with
    this one is a Stump (Rodrigo, 18 Dec), whichever side knocked first."""
    return ip in _stumps or ip in _knocked


# The seam on which Stumps to knock on (M1.6, plugins.Api.knock_filter):
# fn(card) -> bool, card the Stump's STUMP? answer. None: every Stump.
KNOCK_FILTER = [None]


def _knock_ok(card):
    fn = KNOCK_FILTER[0]
    if fn is None:
        return True
    try:
        return bool(fn(card))
    except Exception as e:
        print("[discovery] the pack's knock filter failed:", e)
        return False


async def knock_round(door, me, sock=None, wait_s=KNOCK_WAIT_S):
    """Asks "who's a Stump here?" on the network of `me` (this Stump's
    address on the Wi-Fi it joined) and knocks on the door of every Stump
    that answers with one on the same port: never itself, never another
    network. The addresses knocked on."""
    import uasyncio as asyncio
    import socket
    own = None
    if sock is None:
        sock = own = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception:
            pass
        sock.setblocking(False)
    out = []
    try:
        prefix = me.rsplit(".", 1)[0]
        for dest in ("255.255.255.255", prefix + ".255"):
            try:
                sock.sendto(QUERY, socket.getaddrinfo(dest, PORT)[0][-1])
            except Exception:
                pass
        mine = addresses() + [me]
        t0 = steady.ms()
        while steady.ms() - t0 < wait_s * 1000:
            try:
                data, addr = sock.recvfrom(1024)
            except OSError:
                await asyncio.sleep(0.1)
                continue
            ip = _ip_of(addr)
            if not ip or ip in out or ip in mine or not _same_net(ip, me):
                continue
            try:
                c = json.loads(bytes(data))
            except Exception:
                continue
            if not isinstance(c, dict) or c.get("stump") != 1:
                continue
            _stumps[ip] = steady.s()            # a Stump, whether or not it has a door to knock on
            try:
                import arrivals
                if _knock_ok(c):
                    arrivals.answered(c)
            except Exception as e:
                print("[arrivals]", e)
            if c.get("door") != door.listen_port:
                continue
            if not _knock_ok(c):
                continue                    # a pack chose not to (M1.6)
            if door.knock(ip):
                out.append(ip)
                if ip not in _knocked:
                    print("[discovery] knocked on %s's door (%s)" % (c.get("name") or "a Stump", ip))
                _knocked[ip] = {"name": str(c.get("name") or "")[:32],
                                "lxmf": str(c.get("lxmf") or "")[:32], "at": steady.s()}
    finally:
        if own is not None:
            try:
                own.close()
            except Exception:
                pass
    return out


async def knock_loop():
    """Knocks on the doors on this Wi-Fi for as long as the Stump runs."""
    import uasyncio as asyncio
    import arrivals
    if _door() is None or not lan_ip() or not knock_wanted():
        arrivals.nobody_to_ask()          # no Wi-Fi joined, or a chain: the chat opens at once
    await asyncio.sleep(KNOCK_FIRST_S)
    turn = 0
    while True:
        try:
            door = _door()
            me = lan_ip()
            if door is not None and me and knock_wanted():
                if hasattr(door, "forget_quiet"):
                    door.forget_quiet()       # a computer's road: boards that went away
                _look["soon"], _look["at"] = False, steady.s()
                await knock_round(door, me)
                arrivals.looked()
            else:
                arrivals.nobody_to_ask()
        except Exception as e:
            print("[discovery] knock:", e)
        wait = KNOCK_SOON_S[turn] if turn < len(KNOCK_SOON_S) else KNOCK_EVERY_S
        turn += 1
        t0 = steady.s()
        while steady.s() - t0 < wait:
            await asyncio.sleep(1)
            if _look["soon"] and steady.s() - _look["at"] >= KNOCK_GAP_S:
                break


def caps():
    """What this Stump is and has, for the others (the beacon's sixth item,
    kept short: it goes over LoRa too): {"p": chain protocol, "r": release,
    "m": access mode, "rad": radio online, "s": [storage kind, free MB],
    "pl": [plugins]}. The groundwork for the chain sharing work (storage)."""
    out = {}
    try:
        import chain
        out["p"] = chain.PROTO
    except Exception:
        out["p"] = 2
    try:
        import rrc
        out["r"] = (rrc.NODE_INFO or {}).get("release") or ""
    except Exception:
        out["r"] = ""
    try:
        import sys
        core = sys.modules.get("stumpid.core")
        out["m"] = getattr(core, "AUTH_MODE", "open") if core else "open"
    except Exception:
        out["m"] = "open"
    try:
        import radio
        st = radio.hw()["state"]
        out["rad"] = st == "online"
        out["rh"] = st != "none"          # it has a radio, online or not (1.0.0-beta.38)
    except Exception:
        out["rad"] = False
    out["lb"] = 1                         # takes #lora-mesh broadcasts (rrc_mesh, 1.0.0-beta.58)
    out["rs"] = 1                         # rooms with a scope (rooms.py, 1.0.0-beta.62)
    out["np"] = 1                         # takes a long names list in parts, "[NAMES 1/2] ..." (rrc_mesh, 1.0.0-beta.70)
    out["ks"] = 1                         # answers "[KEY?] rod" with rod's public key (rrc_mesh, 1.0.0-beta.147)
    out["wl"] = 1                         # takes the whole Stump's list, "[PEOPLE] ..." (rrc_mesh, 1.0.0-beta.152)
    out["vs"] = 1                         # takes voice notes from another Stump, sealed or not (rrc_mesh, 1.0.0-beta.158)
    out["lj"] = 1                         # puts a cut line back together, "[+id 2/4] ..." (rrc_mesh, 1.0.0-beta.101)
    try:
        import chain
        cid = chain.chain_id() if chain.settings() else None
        if cid:
            out["ch"] = cid               # which chain (its /chain.json id, no secret): shared rooms from the first beacon (1.0.0-beta.63)
    except Exception:
        pass
    try:
        import frontier
        tr = frontier.beacon()
        if tr:
            out["tr"] = tr                # which tribe (1.0.0-beta.174): an app shows its Stumps as one
    except Exception:
        pass
    try:
        import fserv
        if fserv.sd_ok:
            total, free, _ = fserv.get_storage_stats()
            try:
                import stump_host  # noqa: F401
                kind = "pc"
            except ImportError:
                kind = "sd"
            out["s"] = [kind, int(free // (1024 * 1024))]
        else:
            out["s"] = ["none", 0]
    except Exception:
        out["s"] = ["none", 0]
    try:
        import plugins
        out["pl"] = [n for n in plugins._order if plugins._active(n)][:8]
    except Exception:
        out["pl"] = []
    out["b"] = BOOT                       # this boot (since 1.0.0-beta.43)
    return out


def beacon_data(version, node_name, lxmf_hash):
    """The "stump.node" beacon's announce data: ["stump", version, name,
    <16-byte LXMF hash>, [web addresses], caps()] (msgpack). Older Stumps
    read the first four or five items and ignore the rest."""
    from urns import umsgpack
    try:
        http = urls()
    except Exception:
        http = []
    try:
        c = caps()
    except Exception:
        c = {}
    return umsgpack.packb(["stump", version, node_name, bytes(lxmf_hash), http, c])


# This boot, in the beacon ("b"): a Stump that hears another's change knows
# that one restarted -- and forgot everyone -- so it introduces itself again,
# as to a Stump it never met (rrc_mesh). Random, so a CAM with its clock not
# set yet has one too.
try:
    import os as _os
    BOOT = "".join("%02x" % b for b in _os.urandom(3))
except Exception:
    BOOT = "%06x" % (int(time.time() * 1000) & 0xFFFFFF)


def restarted(lxmf_hex, c):
    """True when a Stump heard before now beacons another boot."""
    old = _known.get(lxmf_hex)
    if not old or not isinstance(c, dict) or not c.get("b"):
        return False
    before = (old.get("caps") or {}).get("b")
    return bool(before) and before != c.get("b")


# Other Stumps, from their beacons: LXMF hex -> {"name", "http", "at", "caps"}.
_known = {}
KNOWN_MAX = 64


def same_place(a, b):
    """The same address on a home network in both lists: one device (a
    Stump's own Wi-Fi, 192.168.<n>.1, doesn't count: every first Stump
    has 192.168.4.1)."""
    def homes(urls):
        out = set()
        for u in urls or []:
            h = str(u).split("//")[-1].split("/")[0].split(":")[0]
            if h and not (h.startswith("192.168.") and h.endswith(".1")):
                out.add(h)
        return out
    return bool(homes(a) & homes(b))


def heard(lxmf_hex, name, http, c=None):
    if not lxmf_hex:
        return
    _known[lxmf_hex] = {"name": name or "", "http": [str(u) for u in (http or [])][:6], "at": steady.s(),
                        "caps": c if isinstance(c, dict) else {}}
    if len(_known) > KNOWN_MAX:
        oldest = sorted(_known.items(), key=lambda kv: kv[1]["at"])[0][0]
        del _known[oldest]
    _say_version(lxmf_hex)


_said = set()


def _say_version(lxmf_hex):
    """Once per Stump per boot: a log line when another Stump speaks an
    older or newer chain protocol than this one."""
    if lxmf_hex in _said:
        return
    v = _known[lxmf_hex]
    try:
        import chain
        mine = chain.PROTO
    except Exception:
        return
    theirs = _int((v["caps"] or {}).get("p"), 1)
    if theirs != mine:
        _said.add(lxmf_hex)
        print("[chain] %s speaks chain protocol %d, this Stump %d (%s): %s" % (
            v["name"] or lxmf_hex[:8], theirs, mine, (v["caps"] or {}).get("r") or "an older release",
            "update it" if theirs < mine else "update this one"))


def _int(x, default):
    try:
        return int(x) if not isinstance(x, bool) else default
    except Exception:
        return default


def chain_stumps():
    """The other Stumps heard, for /chain.json and /admin: name, LXMF,
    release, chain protocol (1 when their beacon doesn't say: before
    1.0.0-beta.35), access mode, radio, storage, plugins, heard_s."""
    now = steady.s()
    out = []
    for k, v in sorted(_known.items(), key=lambda kv: -kv[1]["at"]):
        c = v.get("caps") if isinstance(v.get("caps"), dict) else {}
        s = c.get("s") if isinstance(c.get("s"), (list, tuple)) and len(c.get("s")) == 2 else None
        pl = c.get("pl") if isinstance(c.get("pl"), (list, tuple)) else []
        out.append({"name": v["name"], "lxmf": k, "release": str(c.get("r") or "")[:40],
                    "proto": max(1, _int(c.get("p"), 1)),
                    "mode": str(c.get("m") or "")[:12], "radio": bool(c.get("rad")),
                    "has_radio": bool(c.get("rh") or c.get("rad")),
                    "storage": {"kind": str(s[0])[:8], "free_mb": max(0, _int(s[1], 0))} if s else None,
                    "plugins": [str(p)[:24] for p in pl][:8],
                    # its chain id (beacon "ch", 1.0.0-beta.63), None if in none or older
                    "chain": str(c.get("ch"))[:16] if c.get("ch") else None,
                    "heard_s": int(now - v["at"])})
    return out


def directory():
    """GET /stumps.json: this Stump, then the others it heard (newest first)."""
    others = sorted(_known.items(), key=lambda kv: -kv[1]["at"])
    return {"self": card(), "stumps": [{"name": v["name"], "lxmf": k, "http": v["http"],
                                         "heard_s": int(steady.s() - v["at"])} for k, v in others]}
