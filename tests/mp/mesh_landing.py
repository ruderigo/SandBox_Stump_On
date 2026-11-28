# Entering a Stump over LoRa costs less airtime and less waiting
# (1.0.0-beta.89, from a field test: FireFly Android to LaBuche at 800 m).
#  - The landing line, the greeting and a one-line answer (/names, what a
#    FireFly sends on entering) go as ONE message when they fit a packet.
#  - The greeting goes once per person since the Stump started, not at
#    every return after 5 quiet minutes.
#  - An answer goes out at once: the send loop is woken for it instead of
#    waiting up to 5 s for its next pass.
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
GREETING = "Bonjour Hi! I am Concierge, a bot, taking care of The Stump."
rrc_mesh.MESH_GREETING = GREETING


class Router:
    peers = {}
    sent = []

    def packs_for(self, dest):
        return False

    def packed_size(self, dest, text):
        return len(text.encode("utf-8"))

    def send_message(self, dest, text, title="", fields=None, via=None):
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


out = say(FF, "/names")
room = rrc_mesh._peers[FF]["room"]
check("first /names over LoRa: one message", len(out) == 1, out)
lines = out[0].split("\n") if out else []
check("... the landing line, the greeting, then the names, in that order",
      len(lines) == 3 and lines[0] == rrc.moved(room) and lines[1] == GREETING and room in lines[2], lines)

out = say(FF, "/names")
check("still here: /names again is just the names", len(out) == 1 and "\n" not in out[0] and GREETING not in out[0], out)

# Quiet past PEER_TIMEOUT: the Stump lets it go; it comes back.
rrc_mesh._peers[FF]["last_seen"] = time.time() - rrc_mesh.PEER_TIMEOUT - 60
rrc_mesh._prune_peers(time.time())
check("(gone after 5 quiet minutes)", FF not in rrc_mesh._peers)
out = say(FF, "/names")
lines = out[0].split("\n") if out else []
check("back after 5 quiet minutes: one message, the landing line and the names, no greeting again",
      len(out) == 1 and len(lines) == 2 and lines[0].startswith("→ #") and GREETING not in out[0], out)

# Someone else: greeted too, once.
F2 = "ab" * 16
out = say(F2, "/names")
check("another person is greeted", len(out) == 1 and GREETING in out[0], out)

# An answer of several lines stays a message of its own, the head before it.
F3 = "12" * 16
rrc.create_room("bavard")
out = say(F3, "/rooms")
check("a several-line answer (/rooms) on landing: the head in one message, then the answer whole",
      len(out) == 2 and out[0] == rrc.moved(rrc_mesh._peers[F3]["room"]) + "\n" + GREETING
      and not out[1].startswith("→") and "\n" in out[1], out)

# Too long for one packet: not forced together (that would open a link).
F4 = "34" * 16
rrc_mesh.MESH_GREETING = "x" * 200
big = Router.packed_size
Router.packed_size = lambda self, dest, text: big(self, dest, text) + 400
out = say(F4, "/names")
Router.packed_size = big
check("head and answer too big for one packet: two messages", len(out) == 2 and "\n" not in out[1], out)
rrc_mesh.MESH_GREETING = GREETING

# A plain line on landing: the head goes (one message), the line is said in the room.
F5 = "56" * 16
out = say(F5, "bonjour")
check("a first plain line: the landing line and the greeting in one message",
      len(out) == 1 and out[0].split("\n")[0].startswith("→ #") and GREETING in out[0], out)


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
