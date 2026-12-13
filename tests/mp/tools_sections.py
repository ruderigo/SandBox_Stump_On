# The sectioned Tools page: loose tools from older cards moved into their
# folders, one section per folder (title and summary from its README.md),
# /tools.json, and /tool?f= one folder deep and no further.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


T = fserv.TOOLS_DIR
def put(rel, data=b'x'):
    open(T + '/' + rel, 'wb').write(data)
def tree():
    out = []
    for n in sorted(os.listdir(T)):
        if fserv._is_dir(T + '/' + n):
            out += [n + '/' + m for m in sorted(os.listdir(T + '/' + n))]
        else:
            out.append(n)
    return out

# A card as an older Provisioner left it: everything loose.
for n in ("provisioner.py", "README.md", "LICENSE", "Stump_Beta_A.zip",
          "FireFly-Android-0.2.11.apk", "FireFly-RK3326-0.6.2.zip",
          "rnfs-install.sh", "my-notes.txt"):
    put(n)
os.mkdir(T + '/bavard'); put('bavard/avare.txt', b'newer')       # a pack's section, in its folder
moved = fserv.migrate_tools()
t = tree()
check("loose tools moved into folders", moved == 6, (moved, t))
check("provisioner folder", all(x in t for x in ("provisioner/provisioner.py", "provisioner/LICENSE",
      "provisioner/Stump_Beta_A.zip", "provisioner/Stump-README.md")), t)
check("firefly folder", "firefly/FireFly-Android-0.2.11.apk" in t, t)
check("a pack's own folder left as it is", open(T + '/bavard/avare.txt').read() == 'newer')
check("unknown files stay loose: rnfs's too, no longer known (1.0.0-beta.116)",
      "my-notes.txt" in t and "rnfs-install.sh" in t and not any(x.startswith("rnfs/") for x in t), t)
check("second run moves nothing", fserv.migrate_tools() == 0)

open(T + '/bavard/README.md', 'w').write(
    "# Bavard — Molière, two Stumps\n\nThe plays a Bavard reads,\nturn by turn.\n\n"
    "https://example\n\n## Installing\n\n- one\n")
secs = {s["dir"]: s for s in fserv.tool_sections()}
check("sections by folder, loose last", [s["dir"] for s in fserv.tool_sections()] ==
      ["bavard", "firefly", "provisioner", ""], list(secs))
r = secs["bavard"]
check("title and summary from README", r["title"] == "Bavard — Molière, two Stumps"
      and r["summary"] == "The plays a Bavard reads, turn by turn.", (r["title"], r["summary"]))
check("README not listed as a file", "README.md" not in [n for n, _ in r["files"]])
check("no README: folder name", secs["provisioner"]["title"] == "provisioner" and secs["provisioner"]["readme"] is None)
apps = fserv.find_apps()
check("apps found in their folder", apps["android"]["file"] == "firefly/FireFly-Android-0.2.11.apk"
      and apps["android"]["name"] == "FireFly-Android-0.2.11.apk", apps)

open(T + '/bavard/README.fr.md', 'w').write("# Bavard — Molière, deux Bûches\n\nLes pièces que lit un Bavard.\n")
fr = {x["dir"]: x for x in fserv.tool_sections('fr')}["bavard"]
check("French README for a French reader", fr["title"] == "Bavard — Molière, deux Bûches"
      and fr["summary"] == "Les pièces que lit un Bavard." and fr["readme_file"] == "README.fr.md", fr)
es = {x["dir"]: x for x in fserv.tool_sections('es')}["bavard"]
check("no Spanish one: the default README", es["readme_file"] == "README.md" and es["title"].startswith("Bavard — Molière, two"), es)
check("translated READMEs aren't listed as files", "README.fr.md" not in [n for n, _ in fr["files"]])
os.remove(T + '/bavard/README.fr.md')
st, ct, page = req('/tools?lang=en')
import re
h2 = re.compile("<h2>([^<]*)</h2>")
heads = []
i = 0
while True:
    m = h2.search(page[i:])
    if not m:
        break
    heads.append(m.group(1)); i += page[i:].find(m.group(0)) + len(m.group(0))
check("page: a section per folder", heads[1:] == ["Bavard — Molière, two Stumps", "provisioner",
      "Autres fichiers"] and heads[0] in ("Applications", "Apps"), heads)
check("page: summary and README", "<p class='sub'>The plays a Bavard reads, turn by turn.</p>" in page
      and "<details class='readme'>" in page and "## Installing" in page)
check("page: links one folder down", "/tool?f=bavard%2Favare.txt" in page or "/tool?f=bavard/avare.txt" in page, page[:200])
check("page: firefly section only under Apps", "<h2>firefly</h2>" not in page)

st, ct, b = req('/tools.json'); d = json.loads(b)
check("json: apps keep a bare file name", [a["file"] for a in d["apps"]] ==
      ["FireFly-Android-0.2.11.apk", "FireFly-RK3326-0.6.2.zip"], d["apps"])
names = [(f["section"], f["name"]) for f in d["files"]]
check("json: files flat, with their section", ("bavard", "avare.txt") in names
      and ("", "my-notes.txt") in names and ("bavard", "README.md") not in names, names)
check("json: sections", [s["dir"] for s in d["sections"]] == ["bavard", "provisioner", ""]
      and d["sections"][0]["readme"] and d["sections"][1]["readme"] is None, d["sections"])

def get(f):
    s, c, body = req('/tool?f=' + f)
    return s[:3], body
check("download from a folder", get('bavard%2Favare.txt') == ('200', 'newer'))
check("download from a folder, plain slash", get('bavard/avare.txt') == ('200', 'newer'))
check("download a loose file", get('my-notes.txt')[0] == '200')
put('old-tool.bin', b'loose')
check("folder path falls back to a loose file", get('firefly/old-tool.bin') == ('200', 'loose'))
open(fserv.SD_MOUNT + '/secret.txt', 'w').write('no')
for bad in ('..%2Fsecret.txt', 'bavard%2F..%2F..%2Fsecret.txt', 'a%2Fb%2Fc.txt', '%2Fsecret.txt', '..'):
    s, body = get(bad)
    check("refused: " + bad, s == '404' and body != 'no', (s, body))
print("FAILURES", FAIL)
