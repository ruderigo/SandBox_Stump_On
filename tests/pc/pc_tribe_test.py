"""Several Stumps as one tribe (TribeNet step 2, 1.0.0-beta.174), with real
computer Stumps on one network: Oak makes the tribe, Elm is linked with a
code, Fir stays wild beside them. Then, as a person sees it: a code sent on
one Stump and used on another, one list of people, one set of rooms, private
messages and roles across, nobody told which Stump anyone is at; Elm off and
on again while someone is put out; and nothing of it for Fir.

With "air" as an argument the same over a road that isn't Wi-Fi, as by radio."""
import builtins, json, os, shutil, subprocess, sys, tempfile, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
builtins.input = lambda *a: ""
import provisioner as P
sys.path.insert(0, HERE)
AIR = "air" in sys.argv[1:]
FAIL, KILL = [], []
WORK = tempfile.mkdtemp(prefix="stump-tribe2-")
BASE = 9400 if AIR else 9500


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:1500]), flush=True)
    if not cond:
        FAIL.append(name)


def until(f, secs=60, step=1):
    t = time.time()
    while time.time() - t < secs:
        try:
            v = f()
            if v:
                return v
        except Exception as e:
            until.last = e
        time.sleep(step)
    return None


def prof(nick, i):
    return {"nick": nick, "id": i, "v": 2, "pv": 1, "by": "x" + i, "c": {}, "del": 0, "lk": "", "pub": i * 16,
            "salt": "00" * 8, "hash": "00" * 32}


class Stump:
    """i: its number; the others are reached over one UDP link each way."""
    def __init__(s, i, name, people):
        s.i, s.name, s.port = i, name, BASE + 50 + i
        s.url = "http://127.0.0.1:%d" % s.port
        s.f = os.path.join(WORK, name)
        os.makedirs(s.f)
        P._pc_copy_firmware(P.STUMP_APP_DIR, s.f)
        shutil.copytree(os.path.join(ROOT, "packs", "tribenet-pack", "tribenet"), os.path.join(s.f, "tribenet"))
        cfg = open(os.path.join(ROOT, "tests", "config.py"), encoding="utf-8").read()
        cfg += P._pc_config_block({"pc_hotspot_name": name, "pc_heltec": "none"})
        cfg += ("\nNODE_NAME = %r\nDOOR_KNOCK = False\nPC_HTTP_PORT = %d\nPC_HOTSPOT_IP = '127.0.0.1'\nAUTH_ADMIN_PASSWORD = 'admin-pw'\n"
                "LOCAL_DISCOVERY = False\n" % (name, s.port))
        cfg += "CONFIG['interfaces'] = [%s]\n" % ", ".join(
            "{'type': 'UDPInterface', 'name': 'to%d', 'enabled': True, 'listen_ip': '127.0.0.1', 'listen_port': %d, "
            "'forward_ip': '127.0.0.1', 'forward_port': %d}" % (j, BASE + 10 * i + j, BASE + 10 * j + i) for j in range(3) if j != i)
        open(os.path.join(s.f, "config.py"), "w", encoding="utf-8").write(cfg)
        if AIR:
            p = os.path.join(s.f, "rrc_mesh.py")
            t = open(p, encoding="utf-8").read()
            assert '"UDPInterface", ' in t
            open(p, "w", encoding="utf-8").write(t.replace('"UDPInterface", ', "").replace("PEOPLE_LORA_S = 120", "PEOPLE_LORA_S = 20"))
        sd = os.path.join(s.f, "sd")
        os.makedirs(sd, exist_ok=True)
        json.dump({"me": "1122334%d" % i, "seq": len(people),
                   "p": {n.lower(): dict(prof(n, x), _s=k + 1) for k, (n, x) in enumerate(people)},
                   "s": {"s" + n.lower(): [n.lower(), 1] for n, x in people}}, open(os.path.join(sd, "profiles.json"), "w"))
        s.start()

    def start(s):
        s.log = open(os.path.join(WORK, s.name + ".log"), "a")
        s.p = subprocess.Popen([sys.executable, "-u", "stump_pc.py"], cwd=s.f, stdout=s.log, stderr=subprocess.STDOUT)
        KILL.append(s.p)
        if not until(lambda: json.loads(urllib.request.urlopen(s.url + "/node.json", timeout=3).read()).get("lxmf"), 90, 0.5):
            print(open(s.log.name).read()[-2000:])
            raise SystemExit("FAILURES ['%s did not start']" % s.name)

    def stop(s):
        s.p.terminate()
        s.p.wait()

    def text(s):
        return open(s.log.name, encoding="utf-8", errors="replace").read()


class Who:
    """A browser: its cookie, at one Stump."""
    def __init__(s, at, cookie):
        s.at, s.h = at, {"Cookie": cookie}

    def http(s, path, body=None):
        r = urllib.request.Request(s.at.url + path, data=body.encode() if body else None, headers=s.h)
        return urllib.request.urlopen(r, timeout=30).read().decode()

    def poll(s):
        return json.loads(s.http("/rrc/poll?room=x&since=0"))

    def say(s, t):
        r = json.loads(s.http("/rrc/send", t))["replies"]
        if "one command at a time" in str(r):           # (a pack's, every 1.5 s: as a person, again)
            time.sleep(2)
            r = json.loads(s.http("/rrc/send", t))["replies"]
        return r

    def people(s):
        return {p[0]: p[1] for p in s.poll()["people"]}

    def admin(s, **f):
        f.update({"admin_pass": "admin-pw", "plugin": "tribenet"})
        return s.http("/admin/panel", "&".join(k + "=" + urllib.request.quote(v) for k, v in f.items()))

    def hears(s, t, secs=90):
        return until(lambda: any(t in m["body"] for m in s.poll()["messages"]), secs)

    def mail(s, t, secs=90):
        return until(lambda: next((m for m in s.poll()["dms"] if t in m["body"]), None), secs)


def prefs(*ws):
    for w in ws:
        w.http("/lang?set=en&next=/address")
        w.poll()


try:
    oak = Stump(0, "Oak", [("Rod", "aaaa0001"), ("Ana", "aaaa0002"), ("Zoe", "aaaa0003")])
    elm = Stump(1, "Elm", [("Eli", "bbbb0001"), ("Max", "bbbb0002"), ("Zoe", "bbbb0003")])
    fir = Stump(2, "Fir", [("Fay", "cccc0001")])
    rod, ana, zoe = [Who(oak, "stump_p=s" + n) for n in ("rod", "ana", "zoe")]
    eli, mx = [Who(elm, "stump_p=s" + n) for n in ("eli", "max")]
    fay = Who(fir, "stump_p=sfay")
    gus = Who(elm, "stump_v=v" + "a" * 20 + "; stump_in=v" + "a" * 20)
    prefs(rod, ana, zoe, eli, mx, fay, gus)
    check("before: the three hear each other, wild", until(lambda: all(len(json.loads(w.http("/stumps.json"))["stumps"]) == 2 for w in (rod, eli, fay)), 90))

    # -- the tribe, and a second Stump linked to it
    rod.admin(do="make", name="Les Bois")
    rod.admin(do="keeper", who="Ana")
    check("Oak makes the tribe", rod.poll()["gate"]["in"] and ana.poll()["gate"]["me"])
    bad = eli.admin(do="link", code="AAAA-BBBB-CCCC")
    time.sleep(8)
    check("a wrong code links nothing", "gate" not in eli.poll(), bad[:200])
    page = rod.admin(do="newcode", min="10")
    code = page.split("The code is ")[1][:14]
    eli.admin(do="link", code=code)
    check("Elm is linked with the code", until(lambda: eli.poll().get("gate", {}).get("in"), 60), elm.text()[-1500:])
    check("... everyone there in the lobby, but its admin", mx.poll()["room"] == "lobby" and gus.poll()["room"] == "lobby" and eli.poll()["room"] == "main")
    check("... with the tribe's settings and gatekeeper", until(lambda: "Les Bois" in mx.poll()["topic"] and mx.poll()["gate"]["keepers"] == ["Ana"], 60), mx.poll()["topic"])
    check("... the home page of both has the tribe's name", until(lambda: "<h1>Les Bois</h1>" in eli.http("/") and "<h1>Les Bois</h1>" in rod.http("/"), 30))

    # -- one place
    ppl = until(lambda: (lambda a, b: a if set(a) == set(b) and {"Rod", "Ana", "Eli", "Max"} <= set(a) else None)(rod.people(), eli.people()), 150)
    check("one list of people, the same on both, no Stump named", ppl and not any("@" in n for n in ppl), (rod.people(), eli.people()))
    check("... no Stump in it, nor under 'Stumps'", ppl and not {"Oak", "Elm", "Fir"} & set(ppl) and rod.poll()["stumps"] == [], ppl)
    check("in Elm's lobby: those there, and Ana, who is at Oak; not Rod", set(mx.people()) >= {"Max", "Ana"} and "Rod" not in mx.people(), mx.people())
    rod.say("hello from under the oak")
    check("one #main", eli.hears("hello from under the oak"))
    m = [m for m in eli.poll()["messages"] if "under the oak" in m["body"]]
    check("... said by Rod, nothing more", [x["nick"] for x in m] == ["Rod"], m)
    eli.say("/join glade")
    eli.say("a new room")
    check("a room opened on one is there on the other", until(lambda: "glade" in rod.poll()["rooms"], 90))
    eli.say("/topic birds")
    rod.say("/join glade")
    check("... with its topic", until(lambda: "birds" in rod.poll()["topic"], 90), rod.poll()["topic"])
    eli.say("/msg Rod psst")
    got = rod.mail("psst")
    check("a private message across, from Eli, nothing more", got and got["nick"] == "Eli", got)
    rod.say("/msg Eli yes?")
    check("... and back", (eli.mail("yes?") or {}).get("nick") == "Rod")

    # -- a gatekeeper at Oak lets in people who are at Elm
    mx.say("/msg Ana may I come in?")
    check("from Elm's lobby to the gatekeeper at Oak", (ana.mail("may I come in?") or {}).get("nick") == "Max")
    check("... not to Rod, who is inside", "Rod" in str(mx.say("/msg Rod hey")) and not until(lambda: any("hey" == x["body"] for x in rod.poll()["dms"]), 6))
    until(lambda: mx.poll() and "Max" in ana.http("/p/tribenet/"), 200)
    check("her page shows who waits at Elm", "Max" in ana.http("/p/tribenet/"))
    r = ana.say("/letin Max 6h")
    got = mx.mail("/enter ")
    check("she sends Max a code", got and got["nick"] == "Ana", (r, got))
    mx.say("/enter " + got["body"].split("/enter ")[1][:9])
    check("... he's in, at Elm", until(lambda: mx.poll()["gate"]["in"], 30))
    check("... and a member at Oak too", until(lambda: "Max" in ana.http("/p/tribenet/").split("Members")[1], 60))
    max_oak = Who(oak, "stump_p=smax")
    guest = gus.poll()["nick"]
    until(lambda: gus.poll() and guest in ana.people(), 200)
    r = ana.say("/letin " + guest)
    got = gus.mail("/enter ")
    check("a guest at Elm gets one too", got, (guest, r, gus.poll()["nick"], ana.people(), gus.poll()["dms"]))

    # -- the same name on both, before they were one
    zoes = until(lambda: sorted(k for k in json.load(open(os.path.join(oak.f, "sd", "profiles.json")))["p"] if k.startswith("zoe")) == ["zoe", "zoe-bbbb"], 60)
    check("two Zoes, each with her own profile on both Stumps", zoes)

    # -- an op, a ban, across
    rod.say("/op admin-pw #glade Eli")
    eli.say("/join glade")
    check("Eli, at Elm, is made op from Oak", until(lambda: "@Eli" in str(eli.say("/names")), 60), eli.say("/names"))
    zoe.poll()
    ana.say("/letin Zoe")
    c = zoe.mail("/enter ") or {"body": "/enter none"}
    zoe.say("/enter " + c["body"].split("/enter ")[1][:9])
    zoe.say("/join glade")
    until(lambda: zoe.poll() and eli.people().get("Zoe") == "glade", 200)
    eli.say("/kick #glade Zoe noise")
    check("... and puts Zoe, at Oak, out of his room", until(lambda: zoe.poll()["room"] == "main", 60), zoe.poll()["room"])
    until(lambda: zoe.poll() and "Zoe" in eli.people(), 200)
    ban = eli.say("/ban admin-pw #main Zoe")
    check("a ban at Elm holds at Oak", until(lambda: zoe.poll().get("banned"), 60), (ban, sorted(eli.people())))

    # -- Elm off; someone put out meanwhile; Elm back
    elm.stop()
    ana.say("/putout Max")
    rod.say("while Elm was off")
    time.sleep(3)
    elm.start()
    check("Elm back: Max, put out while it was off, is in the lobby there", until(lambda: mx.poll()["room"] == "lobby" and not mx.poll()["gate"]["in"], 120), mx.poll()["gate"])
    check("... a member before it was off still is", eli.poll()["gate"]["in"])
    check("... the two are one again", until(lambda: ana.poll() and "Eli" in rod.people() and "Rod" in eli.people(), 240), (rod.people(), eli.people()))
    eli.say("/join main")
    rod.say("/join main")
    eli.say("I am back")
    check("... and hear each other", rod.hears("I am back"))
    check("... nothing from while it was off", not any("while Elm was off" in x["body"] for x in eli.poll()["messages"]))

    # -- the settings are the tribe's
    eli.admin(do="modules", m_files="off", m_billboard="all", m_about="all", m_tools="all")
    check("a module switched off at Elm is off at Oak", until(lambda: "files" not in json.loads(rod.http("/node.json"))["features"], 60))

    # -- Fir, wild, beside them
    p = dict(fay.poll(), stumps=0)
    p["people"] = [x for x in p["people"] if x[0] not in ("Oak", "Elm")]      # (that they are there is public)
    p["users"] = [x for x in p["users"] if x not in ("Oak", "Elm")]
    check("Fir hears nothing of it: no line, no name, no room", not any(w in json.dumps(p) for w in ("under the oak", "Eli", "glade", "Ana", "Max", "firefly")), p)
    fay.say("/msg Rod@Oak hello?")
    time.sleep(6)
    check("... nor do they hear Fay", not any("hello?" in x["body"] for x in rod.poll()["dms"]) and "Fay" not in str(rod.people()))

    # -- Elm leaves
    eli.admin(do="leave", sure="1")
    check("Elm leaves: wild again", "gate" not in eli.poll())
    check("... and Oak carries on without it", until(lambda: "Eli" not in rod.people(), 60) and rod.poll()["gate"]["in"], rod.people())
    for s in (oak, elm, fir):
        check("no tracebacks in %s's log" % s.name, "Traceback" not in s.text() and "on_message error" not in s.text() and "[frontier]" not in s.text(),
              [l for l in s.text().splitlines() if "rror" in l or "[frontier]" in l or "Traceback" in l][:5])
except Exception as e:
    import traceback
    check("the test ran", False, traceback.format_exc()[-1500:])
finally:
    for p in KILL:
        p.kill()
    if os.environ.get("KEEP"):
        print(WORK)
    else:
        shutil.rmtree(WORK, ignore_errors=True)
print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
