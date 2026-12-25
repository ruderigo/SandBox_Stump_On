# Stumps that meet on the Wi-Fi (1.0.0-beta.152): introduced at once, on that
# road only; and one list of the whole Stump between them -- everyone, their
# room, away or not -- grouped, so ten Stumps don't drown each other.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import steady, time
import rrc, rrc_mesh, rooms, discovery, chain
from urns.transport import Transport
from urns.interfaces.door import DoorInterface, HELLO, ROAD_QUIET_S
rrc.LORA_NONE[0] = False
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:600]))
    if not c:
        FAIL.append(n)


SKIP = [0]
_ms = steady.ms                          # (steady.s() counts from it)
steady.ms = lambda: _ms() + SKIP[0] * 1000


class Sock:
    def sendto(self, *a):
        pass

    def settimeout(self, t):
        pass

    def close(self):
        pass


# -- Meeting at the door -------------------------------------------------
d = DoorInterface({"listen_ip": "127.0.0.1", "listen_port": 14243})
d._socket.close()
d._socket = Sock()
T = time.time()
d.accept(HELLO, ("192.168.0.50", 14243))
check("an app's hello: nothing to introduce", chain.take_road_events() == [])
d.accept(b"p" * 30, ("192.168.0.11", 14243))
d.accept(HELLO + b"ACK", ("192.168.0.11", 14243))
check("a Stump answers the knock, though its packets came first: introduced on this road",
      chain.take_road_events(T) == [d])
check("... not on every interface, the radio included", not chain.take_link_event())
d.accept(HELLO + b"ACK", ("192.168.0.11", 14243))
check("... once: the next knocks' answers change nothing", chain.take_road_events(T + 100) == [])
for i in range(12, 21):
    d.accept(HELLO + b"ACK", ("192.168.0.%d" % i, 14243))
check("nine more answer together: one introduction for all", chain.take_road_events(T + 200) == [d])
d.met["192.168.0.11"] -= ROAD_QUIET_S + 1
d.accept(HELLO + b"ACK", ("192.168.0.11", 14243))
check("one that left and came back: introduced again", chain.take_road_events(T + 300) == [d])
now = time.time()
chain._road["last"][id(d)] = now
chain.road_event(d)
check("just introduced: owed, not lost", chain.take_road_events(now + 1) == [] and chain.take_road_events(now + chain.ROAD_EVERY) == [d])

# -- Ten Stumps ----------------------------------------------------------
rrc.reset()
rooms.reset("/tmp/whole_list_rooms.json")
try:
    import os
    os.remove("/tmp/whole_list_rooms.json")
except OSError:
    pass


class WiFiSerialInterface:
    pass


CAPS = {"p": 2, "r": "1.0.0-beta.152", "rs": 1, "np": 1, "lj": 1, "wl": 1}
ST = ["%02x" % (0xa0 + i) * 16 for i in range(9)]
OLD, FAR = "0d" * 16, "fa" * 16


class Router:
    peers = {}
    delivery_destination = None

    def send_message(self, *a, **k):
        pass

    def packs_for(self, dest):
        return False


R = Router()
RADIO = WiFiSerialInterface()


def meet(h, name, iface, caps):
    Transport.path_table[bytes.fromhex(h)] = [0, b'', 1, 0, iface, None, 0]
    Transport.reachable_destinations[bytes.fromhex(h)] = 0
    rrc.mark_stump(h)
    discovery.heard(h, name, [], caps)
    R.peers[bytes.fromhex(h)] = {"name": name}


for i, h in enumerate(ST):
    meet(h, "Stump%d" % i, d, CAPS)
rrc_mesh._take_in_chain_stumps(R)
rooms.set_scope("bavard", "wifi")


def flush():
    """One pass to every Stump; what it sends: [(stump, text, road)]."""
    for h in list(rrc_mesh._peers):
        rrc_mesh._peers[h]["last_seen"] = steady.s()      # (their announces, every 2 minutes)
        rrc_mesh._flush_to_peer(R, h, rrc_mesh._peers[h])
    out = [(x[0 + 1].hex(), x[2], x[5] if len(x) > 5 else None) for x in rrc_mesh._send_queue]
    del rrc_mesh._send_queue[:]
    return out


def lists(out, what="[PEOPLE"):
    return [x for x in out if what in x[1]]


A, B, C = 'v' + 'a' * 20, 'v' + 'b' * 20, 'v' + 'c' * 20
rrc.touch_user(A, nick="alice", room="main")
rrc.touch_user(B, nick="bob", room="bavard")
out = flush()
check("the whole list goes to each of the nine, once, over the Wi-Fi road",
      sorted(x[0] for x in lists(out)) == sorted(ST) and all(x[2] is d for x in lists(out)), [(x[0][:2], x[1][:60]) for x in out])
check("... everyone with their room", "[PEOPLE] #bavard bob #main alice" in lists(out)[0][1], lists(out)[0][1])
check("... and no list per room beside it", lists(out, "[NAMES") == [], lists(out, "[NAMES")[:2])
SKIP[0] += 5
check("nothing changed: nothing sent", lists(flush()) == [])
rrc.touch_user(A, room="bavard")
rrc.touch_user(C, nick="carol", room="main")
check("changes seconds later wait", lists(flush()) == [])

sent = busy = 0
for i in range(120):                    # ten minutes, someone moving every 5 s
    SKIP[0] += 5
    rrc.touch_user(A, room=("main", "bavard")[i % 2])
    rrc.touch_user(B), rrc.touch_user(C)
    busy += 1
    sent += len(lists(flush()))
print("     ten Stumps, ten busy minutes: %d list messages out, %.1f a minute" % (sent, sent / 10))
check("someone moving every 5 s for ten minutes: two lists a minute to each at most", 0 < sent <= 9 * 21, sent)
SKIP[0] += rrc_mesh.PEOPLE_MIN_S
flush()
quiet = 0
for i in range(120):
    SKIP[0] += 5
    for v in (A, B, C):
        rrc.touch_user(v)
    quiet += len(lists(flush()))
check("nobody moves for ten minutes: the refresh alone", quiet <= 9, quiet)

SKIP[0] += rrc.AWAY_S + 5
out = lists(flush())
check("someone quiet: said as away", out and "!alice" in out[0][1] and "!bob" in out[0][1], out[:1])

# -- Who doesn't get it --------------------------------------------------
meet(OLD, "Vieux", d, {"p": 2, "r": "1.0.0-beta.151", "rs": 1, "np": 1})
meet(FAR, "Loin", RADIO, CAPS)
rrc_mesh._take_in_chain_stumps(R)
rrc_mesh._get_peer(FAR, "Loin")["stump"] = True
rrc.touch_user(B, room="bavard")
SKIP[0] += rrc_mesh.PEOPLE_MIN_S
out = flush()
check("an older Stump: the lists per room, as before",
      not [x for x in lists(out) if x[0] == OLD] and [x for x in lists(out, "[NAMES") if x[0] == OLD], [x[1][:50] for x in out if x[0] == OLD])
check("a Stump reached by radio: never the whole list", not [x for x in lists(out) if x[0] == FAR])

# -- Read on the other side ----------------------------------------------
H = ST[0]
peer = rrc_mesh._peers[H]
who = peer["nick"]


def get(text, title="#main"):
    rrc_mesh._from_stump(H, peer, text, R, title)


def far(nick):
    p = [x for x in rrc.people() if x[0] == nick + "@" + who]
    return p[0][1:] if p else None


for r in ("main", "bavard"):
    rrc._rooms[r][:] = []
get("[PEOPLE] #bavard zoe #lora-mesh !yan #main rod~3f2a91bc")
check("their people, each with their room, away or not",
      (far("rod"), far("zoe"), far("yan")) == (["main", 0], ["bavard", 0], ["lora-mesh", 1]), rrc.people())
check("... contacts, for a DM", all(n + "@" + who in rrc.reachable_nicks() for n in ("rod", "zoe", "yan")))
check("/names: zoe in #bavard, shared; not rod in #main, which is each Stump's own",
      "zoe@" + who in rrc.names_in_room("bavard") and "rod@" + who not in rrc.names_in_room("main"), rrc.names_in_room("main"))
check("... nothing of it shown as chat", not rrc.since("main", 0) and not rrc.since("bavard", 0))
get("<Bavard-x1y2> bonsoir", "#bavard")
rrc_mesh._rkeys["@" + H + ":rod"] = {"pub": "00" * 64, "at": steady.s()}
get("[PEOPLE] #bavard rod~3f2a91bc")
check("rod changes room: still there, his new room", far("rod") == ["bavard", 0], rrc.people())
check("the others left: off the list", far("zoe") is None and "yan@" + who not in rrc.reachable_nicks())
check("a bot, on no list, heard just now: still a contact", "Bavard-x1y2@" + who in rrc.reachable_nicks(), rrc.reachable_nicks())
get("<rod> coucou", "#bavard")
check("a line of his doesn't lose his room", far("rod") == ["bavard", 0])
get("[PEOPLE] -")
check("rod leaves, someone here writes with him: off the list, the conversation kept",
      far("rod") is None and "rod@" + who not in rrc.reachable_nicks() and "@" + H + ":rod" in rrc_mesh._remote)
get("[PEOPLE 1/2] #main ann")
check("half a list: not used yet", far("ann") is None)
get("[PEOPLE 2/2] #main ben #bavard !cat")
check("... whole, with its second half", (far("ann"), far("ben"), far("cat")) == (["main", 0], ["main", 0], ["bavard", 1]), rrc.people())
get("[PEOPLE 2/2] #main eve")
check("a second half alone: ignored", far("eve") is None and far("ann") == ["main", 0])
for bad in ("[PEOPLE", "[PEOPLE x/2] #main a", "[PEOPLE 0/0] #main a", "[PEOPLE] #<b> eve", "[PEOPLE] #main <i>eve</i> a@b", "[PEOPLE] eve !", "[PEOPLE 1/2"):
    get(bad)
check("nonsense: no one made up, nothing shown", not [p for p in rrc.people() if "eve" in p[0] or "<" in p[0]] and not rrc.since("main", 0), rrc.people())

# -- A long list ---------------------------------------------------------
for i in range(30):
    rrc.touch_user("v%020d" % i, nick="une-personne-%02d" % i, room=("main", "bavard", "wifi-mesh")[i % 3])
L = rrc_mesh._people_lines(rrc_mesh.RADIO_CHUNK)
check("thirty people: in parts, each fits a packet", len(L) > 1 and all(len(x.encode()) <= rrc_mesh.RADIO_CHUNK for x in L), [len(x) for x in L])
rrc._users.clear()
for x in L:
    get(x)
n = len([p for p in rrc.people() if p[0].startswith("une-personne-")])
check("... all read back, in their rooms", n == 30 and far("une-personne-04") == ["bavard", 0], n)
print('FAILURES:', FAIL)
