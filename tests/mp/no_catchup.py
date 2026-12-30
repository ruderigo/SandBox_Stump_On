# No catch-up between Stumps (1.0.0-beta.114, Rodrigo, 12 Dec: "you only
# start seeing the content from when you are entering in a room"). A Stump,
# new or back, got the last 5 lines of #wifi-mesh and of a room set -wifi or
# -lora, and the last 5 minutes of #lora-mesh: now it gets only what's said
# from when it comes in, as a person already did.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import os
import rrc, rrc_mesh, rooms, discovery
from urns.transport import Transport
rrc.LORA_NONE[0] = False
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


class ChainHubInterface:
    pass


rrc.reset()
rrc.open_chain_room()
try:
    os.remove("/tmp/no_catchup_rooms.json")
except OSError:
    pass
rooms.reset("/tmp/no_catchup_rooms.json")
rooms.set_scope("bavard", "wifi")
rrc.touch_user('192.168.4.21', nick='alice', room='bavard')
for i in range(7):
    rrc.post("wifi-mesh", "alice", "before w%d" % i)
    rrc.post("bavard", "alice", "before b%d" % i)
    rrc.post("lora-mesh", "ana", "before l%d" % i)

LAPTOP = 'ab' * 16
Transport.path_table[bytes.fromhex(LAPTOP)] = [0, b'', 1, 0, ChainHubInterface(), None, 0]
rrc.mark_stump(LAPTOP)
discovery.heard(LAPTOP, "Laptop", [], {"p": 2, "r": "1.0.0-beta.114", "rs": 1, "np": 1, "lj": 1})


class Router:
    peers = {bytes.fromhex(LAPTOP): {"name": "Laptop"}}
    delivery_destination = None

    def send_message(self, dest, text, title="", fields=None, via=None, again=False):
        pass

    def packs_for(self, d):
        return False


R = Router()


def sent():
    out = " | ".join(x[2] for x in rrc_mesh._send_queue)
    del rrc_mesh._send_queue[:]
    return out


rrc_mesh._peers.clear()
del rrc_mesh._send_queue[:]
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(LAPTOP)
check("the Stump is taken in", p is not None and p.get("stump"))
check("a Stump just found starts #lora-mesh from now (the last 5 minutes before)",
      rrc.since("lora-mesh", p.get("lora_sent_id", 0)) == [], rrc.since("lora-mesh", p.get("lora_sent_id", 0)))
rrc_mesh._flush_to_peer(R, LAPTOP, p)
out = sent()
check("... and gets nothing said before it came: not #wifi-mesh, #bavard or #lora-mesh (the last 5 of each before)",
      "before" not in out, out)

rrc.post("wifi-mesh", "alice", "after w")
rrc.post("bavard", "alice", "after b")
rrc_mesh._flush_to_peer(R, LAPTOP, p)
out = sent()
check("... then what's said from there on, in both rooms", "after w" in out and "after b" in out, out)

# #bavard stops being shared with it, and is again: from then on
rooms.set_scope("bavard", "local")
rrc_mesh._flush_to_peer(R, LAPTOP, p)
sent()
rrc.post("bavard", "alice", "while away")
rooms.set_scope("bavard", "wifi")
rrc_mesh._flush_to_peer(R, LAPTOP, p)
out = sent()
check("a room shared again: what was said meanwhile doesn't go (it did: 'back, it gets what it missed')",
      "while away" not in out, out)
rrc.post("bavard", "alice", "back again")
rrc_mesh._flush_to_peer(R, LAPTOP, p)
out = sent()
check("... and what's said after it does", "back again" in out, out)

# A Stump that drops and comes back: a new start, nothing from meanwhile
rrc_mesh._peers.pop(LAPTOP, None)
rrc.post("wifi-mesh", "alice", "during the drop")
rrc.post("lora-mesh", "ana", "during the drop")
rrc_mesh._take_in_chain_stumps(R)
p = rrc_mesh._peers.get(LAPTOP)
check("a Stump back after a drop starts #lora-mesh from now (it resumed where it left off)",
      rrc.since("lora-mesh", p.get("lora_sent_id", 0)) == [], rrc.since("lora-mesh", p.get("lora_sent_id", 0)))
rrc_mesh._flush_to_peer(R, LAPTOP, p)
out = sent()
check("... and gets nothing from meanwhile, in #wifi-mesh or #lora-mesh",
      "during the drop" not in out, out)

print('FAILURES:', FAIL)
