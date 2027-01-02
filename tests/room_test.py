# Does it fit on a WROVER? (1.0.0-beta.175; Rodrigo, 2 Jan 2027: TribeNet
# didn't, and no test knew.) Its flash leaves 1 MB for files. What Arborist
# puts there beside the Stump image is written to a real littlefs of that
# size, by MicroPython, with the room a Stump's own files take; then each
# pack, compiled as the release's zips have it. Arborist's own rule says
# whether there's room (repl.js uploadPlan: the files, the largest once
# more, 16 KB).
#   - with a card: the voice engines are on it, and every pack fits, all
#     of them together;
#   - without: the engines stay; the Stump can still be updated, and
#     TribeNet is refused before anything is written, not half installed.
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "image")]
import provisioner as P, build_arborist as B, build_release as R, stage
MP = os.environ.get("MICROPYTHON", "micropython")
# What a running one keeps (config.py, its identity, routes, settings; many
# small files): with this, as much room is left as on Rodrigo's WROVER with
# no pack on it, 80 KB (2 Jan 2027).
OWN = [11 * 1024] * 12
MARGIN = int(re.search(r"SPACE_MARGIN = (\d+)", (ROOT / "scripts/arborist/repl.js").read_text()).group(1))
FAIL = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(info)[:900]))
    if not ok:
        FAIL.append(name)


FILL = r'''
import os, sys, json
class Flash:
    def __init__(s, n): s.n, s.d = n, {}
    def readblocks(s, b, buf, off=0):
        x = s.d.get(b)
        for i in range(len(buf)): buf[i] = x[off + i] if x else 255
    def writeblocks(s, b, buf, off=0): s.d[b][off:off + len(buf)] = buf
    def ioctl(s, op, a):
        if op == 4: return s.n
        if op == 5: return 4096
        if op == 6: s.d[a] = bytearray(b'\xff' * 4096); return 0
import vfs
f = Flash(256)                              # 1 MB (image/partitions-stump.csv)
vfs.VfsLfs2.mkfs(f); vfs.mount(vfs.VfsLfs2(f), '/f')
def free():
    s = os.statvfs('/f')
    return (s[1] or s[0]) * s[3]
made = set()
for step in json.load(open(sys.argv[1])):
    before, ok = free(), True
    try:
        for path, src in step["files"]:
            d = ''
            for part in path.split('/')[:-1]:
                d += '/' + part
                if d not in made:
                    os.mkdir('/f' + d); made.add(d)
            with open('/f/' + path, 'wb') as o:
                if isinstance(src, int):
                    o.write(b'x' * src)
                else:
                    with open(src, 'rb') as i:
                        while 1:
                            b = i.read(2048)
                            if not b: break
                            o.write(b)
    except OSError as e:
        ok = repr(e)
    print('ROOM' + json.dumps([step["name"], before, free(), ok]))
'''


def fill(steps, tmp):
    (tmp / "fill.py").write_text(FILL)
    (tmp / "steps.json").write_text(json.dumps(steps))
    r = subprocess.run([MP, "-X", "heapsize=32M", str(tmp / "fill.py"), str(tmp / "steps.json")], capture_output=True, text=True, timeout=600)
    out = [json.loads(l[4:]) for l in r.stdout.splitlines() if l.startswith("ROOM")]
    check("a WROVER's storage, made here", len(out) == len(steps), r.stdout[-500:] + r.stderr[-500:])
    return {n: (before, after, ok) for n, before, after, ok in out}


def blocks(s):
    return -(-(s if isinstance(s, int) else os.path.getsize(s)) // 4096) * 4096


def need(files):
    sizes = [blocks(s) for _, s in files]
    return sum(sizes) + max(sizes) + MARGIN


with tempfile.TemporaryDirectory() as t:
    tmp = Path(t)
    cmd, ver = P._mpy_cross_cmd()
    check("mpy-cross is here, and makes what the boards load", bool(cmd) and ver == B.MICROPYTHON_MPY, ver)
    if cmd:
        frozen = set(n.rsplit(".", 1)[0] for n in stage.frozen_modules())
        mods, _ = B.compiled(B.board_files(), t)
        stump = []
        for path, data in mods:
            if path.endswith((".py", ".mpy")) and path not in P.MPY_SOURCE_ONLY and path.rsplit(".", 1)[0] in frozen:
                continue
            p = tmp / "stump" / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            stump.append((path, str(p)))
        engines = [f for f in stump if re.match(r"web/[^/]+\.wasm$", f[0])]
        rest = [f for f in stump if f not in engines] + [("rns/state%d" % i, n) for i, n in enumerate(OWN)]
        check("the voice engines, and the rest", len(engines) == 2 and len(rest) > 10, [f[0] for f in stump])
        packs = {}
        for d in sorted((ROOT / "packs").iterdir()):
            if (d / "pack.json").is_file():
                spec = json.loads((d / "pack.json").read_text(encoding="utf-8"))
                out = tmp / "p" / d.name
                out.mkdir(parents=True)
                made = [(f.relative_to(out / "compiled").as_posix(), str(f)) for f in R.compiled(d, spec, out) if f.suffix == ".mpy"]
                others = [(rel, str(d / rel)) for n in spec.get("plugins", []) for rel in P.plugin_files(d / n)
                          if P._belongs_on_board(rel) and not rel.endswith(".py")]
                packs[spec["name"]] = made + others
        check("every pack, compiled", len(packs) >= 8 and all(packs.values()), {k: len(v) for k, v in packs.items()})

        card = fill([{"name": "stump", "files": rest}] + [{"name": n, "files": f} for n, f in sorted(packs.items())], tmp)
        check("with a card: the Stump", card["stump"][2] is True, card["stump"])
        for n in sorted(packs):
            check("with a card: %s fits, after the others (%d KB needed, %d free)" % (n, need(packs[n]) // 1024, card[n][0] // 1024),
                  card[n][2] is True and need(packs[n]) <= card[n][0], card[n])
        print("  with a card and every pack, %d KB stay free" % (min(v[1] for v in card.values()) // 1024))
        bare = fill([{"name": "stump", "files": rest + engines}, {"name": "tribenet", "files": packs["tribenet"]}], tmp)
        room = bare["tribenet"][0]
        check("no card: about the room a real WROVER has (%d KB)" % (room // 1024), 64 * 1024 <= room <= 96 * 1024, bare)
        big = max(rest, key=lambda f: 0 if isinstance(f[1], int) else os.path.getsize(f[1]))
        check("no card: its largest file, %s, can be written anew in an update" % big[0], blocks(big[1]) + MARGIN <= room, (blocks(big[1]), room))
        check("no card: TribeNet would leave %d KB, too little for the Stump's own files; Arborist refuses it" % (bare["tribenet"][1] // 1024),
              need(packs["tribenet"]) > room and bare["tribenet"][1] < MARGIN, (need(packs["tribenet"]), bare))
    # The Provisioner's own code for it, run as on the board.
    b = tmp / "board"
    (b / "web").mkdir(parents=True)
    (b / "sd").mkdir()
    (b / "fserv.py").write_text("sd_ok = False\nSD_MOUNT = 'sd'\ndef mount_sd():\n    global sd_ok\n    sd_ok = True\n")
    (b / "web" / "opus.wasm").write_bytes(b"engine" * 3000)
    (b / "web" / "opus.js").write_text("js")
    (b / "over.py").write_text(P._ENGINES_OVER)
    r = subprocess.run([MP, "over.py"], cwd=b, capture_output=True, text=True)
    check("the Provisioner: the engines over to the card, whole, and off the board", "OVERweb/opus.wasm" in r.stdout and not (b / "web" / "opus.wasm").exists()
          and (b / "sd" / "web" / "opus.wasm").read_bytes() == b"engine" * 3000 and (b / "web" / "opus.js").exists(), r.stdout + r.stderr)
    (b / "frontier.json").write_text('{"by": "tribenet"}')
    check("... and it knows which pack keeps the gate", P.keeps_gate(b, ["tribenet"], True) and not P.keeps_gate(b, ["tavern"], True))
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
