# Entering a Stump over LoRa: one packet and its proof (1.0.0-beta.91, from a
# field test: close to a minute to enter LaBuche at 800 m, a direct message
# quick at the same distance).
#  - A person over LoRa lands in #lora-mesh: it isn't said. A landing line
#    only when it's another room.
#  - No greeting over LoRa (people ask /help).
#  - Nothing from before they came: the room's lines start when they land,
#    and when they /join.
#  - So an app's "I'm here", a message with no text, gets no answer.
#  - An answer goes out at once: the send loop is woken for it instead of
#    waiting up to 5 s for its next pass (1.0.0-beta.89).
import sys, time
exec(open(sys.argv[1] + '/harness.py').read())
import rrc, rrc_mesh, i18n
import uasyncio as asyncio
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:600]))
    if not c:
        FAIL.append(n)


rrc.LORA_NONE[0] = False                   # a Stump with a radio


class Router:
    peers = {}
    sent = []

    def packs_for(self, dest):
        return False

    def packed_size(self, dest, text):
        return len(text.encode("utf-8"))

    def send_message(self, dest, text, title="", fields=None, via=None, again=False):
        self.sent.append((bytes(dest).hex(), text, title))
        return None


class Msg:
    signature_validated = True
    via_propagation = False
    fields = None

    def __init__(self, src, text):
        self.source_hash = bytes.fromhex(src)
        self.text = text
        self.timestamp = time.time()

    def title_as_string(self):
        return ""

    def content_as_string(self):
        return self.text


R = Router()
Q = rrc_mesh._send_queue
FF = "cd" * 16


def say(src, text):
    del Q[:]
    rrc_mesh.on_message(R, Msg(src, text))
    return [item[2] for item in Q if bytes(item[1]).hex() == src]


# Lines said in the room before anyone came over LoRa.
for n in range(6):
    rrc.post(rrc.MESH_ROOM, "zoe", "from before %d" % n)

out = say(FF, "")
room = rrc_mesh._peers[FF]["room"]
check("an app's \"I'm here\" (no text): in #lora-mesh, and no answer at all", room == rrc.MESH_ROOM and out == [], (room, out))
del Q[:]
rrc_mesh._flush_to_peer(R, FF, rrc_mesh._peers[FF])
check("... nothing from before they came is sent", not [i for i in Q if bytes(i[1]).hex() == FF], Q[:])
rrc.post(rrc.MESH_ROOM, "zoe", "said after")
del Q[:]
rrc_mesh._flush_to_peer(R, FF, rrc_mesh._peers[FF])
got = [i[2] for i in Q if bytes(i[1]).hex() == FF]
check("... what's said from then on is", len(got) == 1 and "said after" in got[0] and "from before" not in got[0], got)

out = say(FF, "/names")
check("/names when asked (the app's refresh): just the names, one message", len(out) == 1 and "\n" not in out[0] and "→" not in out[0], out)

# Quiet past PEER_TIMEOUT: the Stump lets it go; it comes back.
rrc_mesh._peers[FF]["last_seen"] = time.time() - rrc_mesh.PEER_TIMEOUT - 60
rrc_mesh._prune_peers(time.time())
check("(gone after 5 quiet minutes)", FF not in rrc_mesh._peers)
out = say(FF, "")
check("back after 5 quiet minutes, in #lora-mesh: no answer again", out == [] and rrc_mesh._peers[FF]["room"] == rrc.MESH_ROOM, out)

# An older app still asks /names on entering: it gets the names, nothing else.
F2 = "ab" * 16
out = say(F2, "/names")
check("an older app's /names on entering: the names alone, no landing line, no greeting",
      len(out) == 1 and "\n" not in out[0] and not out[0].startswith("→"), out)

# Another room than #lora-mesh: said.
F3 = "12" * 16
rrc.create_room("bavard")
say(F3, "")
rrc.post("bavard", "zoe", "said in bavard before")
out = say(F3, "/join bavard")
del Q[:]
rrc_mesh._flush_to_peer(R, F3, rrc_mesh._peers[F3])
check("/join: nothing from before in the new room either", not [i for i in Q if bytes(i[1]).hex() == F3], Q[:])
rrc_mesh._peers[F3]["last_seen"] = time.time() - rrc_mesh.PEER_TIMEOUT - 60
rrc_mesh._prune_peers(time.time())
out = say(F3, "")
check("back within the hour, put back in the room they were in: that is said (it isn't #lora-mesh)",
      rrc_mesh._peers[F3]["room"] == "bavard" and out == [rrc.moved("bavard")], (rrc_mesh._peers[F3]["room"], out))

# A plain line on landing: said in the room, no answer.
F5 = "56" * 16
out = say(F5, "bonjour")
check("a first plain line: said in the room, nothing sent back", out == [], out)


# -- the answer goes out at once ------------------------------------------------
async def at_once():
    rrc_mesh._wake[0] = asyncio.Event()
    del R.sent[:]
    t0 = time.ticks_ms()
    task = asyncio.create_task(rrc_mesh._sleep_or_answer(asyncio, 5))
    await asyncio.sleep(0.2)
    check("(nothing sent while nothing is asked)", not R.sent, R.sent)
    say(FF, "/names")                                   # queues the answer and wakes the loop
    await asyncio.sleep(0.3)
    waited = time.ticks_diff(time.ticks_ms(), t0)
    check("an answer is sent at once, not at the next 5 s pass", len(R.sent) == 1 and waited < 2000, (R.sent, waited))
    # A burst: at most SENDS_PER_PASS early sends between two passes.
    del R.sent[:]
    for n in range(rrc_mesh.SENDS_PER_PASS + 4):
        Q.append((R, bytes.fromhex(FF), "line %d" % n))
    rrc_mesh._answer_now()
    await asyncio.sleep(1.5)
    check("a burst: no more early sends than a pass allows, the rest wait for the pass",
          len(R.sent) == rrc_mesh.SENDS_PER_PASS - 1 and len(Q) == 5, (len(R.sent), len(Q)))
    task.cancel()

asyncio.run(at_once())
del Q[:]
print('FAILURES:', FAIL)
