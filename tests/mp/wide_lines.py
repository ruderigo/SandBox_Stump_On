# Long lines of wide characters between Stumps (1.0.0-beta.112, code review
# of 10 Dec, item 5).
#
# A long line is cut into one-packet pieces. The cut took half the room in
# characters, as if no character were over 2 bytes: a line of emoji (4 bytes
# each) came out in pieces of 372 bytes, CJK (3) in 285 -- with the room's
# title, over the 295 a packet holds, and a piece over that sent on the
# chain is dropped ("too big for one packet"). Now it's cut by bytes.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
import rrc_mesh
from urns.lxmf import LXMessage
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:300]))
    if not c:
        FAIL.append(n)


seed = [7]


def rnd(n):
    seed[0] = (seed[0] * 1103515245 + 12345) & 0x7fffffff
    return seed[0] % n


ROOM = 400                       # the longest line the chat takes
bodies = {
    "French": "".join("éàçœ ù"[rnd(6)] if rnd(4) else "e" for _ in range(ROOM)),
    "CJK": "".join(chr(0x4e00 + rnd(3000)) for _ in range(ROOM)),
    "emoji": "".join(chr(0x1F300 + rnd(500)) for _ in range(ROOM)),
    "mixed": "".join((chr(0x1F300 + rnd(500)), "a", "é", "汉", " ")[rnd(5)] for _ in range(ROOM)),
}
ONE_PACKET = LXMessage.ENCRYPTED_PACKET_MAX_CONTENT
TITLE = len("#bavard".encode()) + 8          # the room's title and msgpack's own bytes, generously
for name, body in bodies.items():
    line = "<Bavard-vm7q> " + body
    for joined in (False, True):
        ps = rrc_mesh._radio_pieces([line], joined=joined)
        sizes = [len(p.encode()) for p in ps]
        how = "to a Stump that rejoins" if joined else "to an older Stump"
        check("%s, %s: every piece at most %d bytes (one packet with its title)" % (name, how, rrc_mesh.RADIO_CHUNK),
              max(sizes) <= rrc_mesh.RADIO_CHUNK and max(sizes) + TITLE <= ONE_PACKET, sizes)
        if joined:
            back = None
            for p in ps:
                for piece in p.split("\n"):
                    got = rrc_mesh._rejoin("ab" * 16, piece, 0)
                    if got is not None:
                        back = got
            check("%s: put back together, the line whole" % name, back == line,
                  (len(back or ""), len(line)))

ascii_line = "<Bavard-vm7q> " + " ".join("word%d" % i for i in range(70))
n = len(rrc_mesh._radio_pieces([ascii_line], joined=True))
check("a 400-character line of plain letters: 3 pieces or fewer (it took 4, half the room left empty)",
      n <= 3, n)

print('FAILURES:', FAIL)
