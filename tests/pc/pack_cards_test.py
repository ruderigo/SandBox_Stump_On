# Every pack in this repo has the same card (1.0.0-beta.116, Rodrigo: "the
# about is clear about what it is, what it does, and how it does it --
# license stuff -- same format for all"): ABOUT in install.py with a title,
# what it does, its license, how to use it, in French, English and Spanish,
# within the limits the Stump cuts at (plugins.TITLE_MAX, ABOUT_MAX). And its
# three version numbers agree (install.py, plugin.json, pack.json).
import ast, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FAIL = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(info)[:400]))
    if not cond:
        FAIL.append(name)


packs = sorted(d for d in os.listdir(os.path.join(ROOT, "packs")) if d.endswith("-pack"))
check("the packs are found", len(packs) >= 7, packs)
for d in packs:
    pj = json.load(open(os.path.join(ROOT, "packs", d, "pack.json"), encoding="utf-8"))
    for name in pj.get("plugins", []):
        base = os.path.join(ROOT, "packs", d, name)
        tree = ast.parse(open(os.path.join(base, "install.py"), encoding="utf-8").read())
        consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and node.targets[0].id in ("ABOUT", "VERSION"):
                consts[node.targets[0].id] = ast.literal_eval(node.value)
        about = consts.get("ABOUT") or {}
        check("%s: a card with a title, what it does, its license, how to use it" % name,
              all(about.get(k) for k in ("title", "what", "license", "use")), sorted(about))
        check("%s: a title within 40 characters" % name,
              isinstance(about.get("title"), str) and 0 < len(about["title"]) <= 40, about.get("title"))
        for k in ("what", "license", "use"):
            v = about.get(k) or {}
            check("%s: %s in French, English and Spanish, each within 200 characters" % (name, k),
                  isinstance(v, dict) and sorted(v) == ["en", "es", "fr"] and all(0 < len(t) <= 200 for t in v.values()),
                  {l: len(t) for l, t in (v.items() if isinstance(v, dict) else [])})
        pl = json.load(open(os.path.join(base, "plugin.json"), encoding="utf-8"))
        check("%s: its version the same in install.py, plugin.json and pack.json" % name,
              consts.get("VERSION") == pl.get("version") == pj.get("version"),
              (consts.get("VERSION"), pl.get("version"), pj.get("version")))

print("FAILURES", FAIL)
sys.exit(1 if FAIL else 0)
