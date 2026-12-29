# Canopy Look Studio -- Stump Pack API 3+
import os
try:
    import ujson as json
except ImportError:
    import json
import billboard, fserv, store, theme

VERSION = "1.1"
STUMP_API = 3
ABOUT = {
    "title": "Canopy Look Studio",
    "what": {"en": "Site-wide theme, style & home.html builder in /admin.", "fr": "Atelier visuel global & home.html dans /admin.", "es": "Estudio visual global y home.html en /admin."},
    "license": {"en": "MIT by Stump Admin. Zero CDN.", "fr": "MIT par Stump Admin. Sans CDN.", "es": "MIT por Stump Admin. Sin CDN."},
    "use": {"en": "Open /admin -> Canopy Look Studio.", "fr": "Ouvrez /admin -> Atelier Canopy.", "es": "Abre /admin -> Estudio Canopy."},
}
S0, S1, HMK = "/* canopy:start */", "/* canopy:end */", "<!-- canopy:home -->"
FF, MF, TSLUG = "/canopy_look.json", "/canopy_orig_meta.json", "forest-canopy"
_stump = None
_applied = False
_state = None

_F = {"editorial-serif": ("Georgia,serif",) * 2, "field-mono": ("ui-monospace,Menlo,monospace",) * 2, "humanist-round": ('ui-rounded,"Trebuchet MS",sans-serif',) * 2, "poster-condensed": ("system-ui,sans-serif", '"Arial Narrow",Impact,sans-serif')}
_G = {"sharp": ("2px", "border:1px solid var(--border)", ""), "soft": ("16px", "border:1px solid var(--border);box-shadow:0 4px 14px rgba(0,0,0,.14)", "box-shadow:0 4px 14px rgba(0,0,0,.14)"), "offset-print": ("4px", "border:2px solid var(--border);box-shadow:4px 4px 0 var(--border)", "border:2px solid var(--border);box-shadow:4px 4px 0 var(--border)"), "hairline": ("0px", "border:0;border-top:1px solid var(--border);border-bottom:1px solid var(--border);background:transparent", "")}
_T = {"paper-grain": "radial-gradient(rgba(128,128,128,.09) 1px,transparent 0);background-size:16px 16px", "dot-matrix": "radial-gradient(var(--line) 1.2px,transparent 1.2px);background-size:18px 18px", "topo-contours": "repeating-radial-gradient(circle at 18% 12%,transparent 0,transparent 22px,var(--line) 23px,transparent 24px)", "scanlines": "repeating-linear-gradient(0deg,transparent 0,transparent 3px,rgba(0,0,0,.12) 3px,rgba(0,0,0,.12) 4px)", "radial-glow": "radial-gradient(ellipse 80% 45% at 50% 0%,color-mix(in srgb,var(--ember) 16%,transparent),transparent 70%)"}
_L = {"editorial-rows": ".tiles.home{display:flex;flex-direction:column;gap:8px;margin-top:0}", "compact-dock": ".tiles.home{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:0}", "featured-first": ".tiles.home{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:0}.tiles.home .tile:first-child{grid-column:1/-1;border-color:var(--ember)}"}
_MB = {"pinned-dispatch": ("dispatchShowQuickLinks",), "svg-emblem": ("svgDuotone", "svgAmbientRing"), "live-pulse": ("pulseShowClock", "pulseShowGreeting"), "venue-kiosk": ("kioskShowSchedule",), "generative-canvas": ("canvasGlow", "canvasInteractive")}
_PH = (
    ("nodeTitle", "ph_title"), ("tagline", "ph_tag"), ("dispatchBadge", "ph_badge"),
    ("dispatchHeadline", "ph_head"), ("dispatchBody", "ph_body"), ("dispatchFooter", "ph_foot"),
    ("photoCaption", "ph_cap"), ("pulsePinnedNotice", "ph_pboard"), ("pulseActiveRoom", "ph_proom"),
    ("pulsePrompt", "ph_prompt"), ("kioskHeading", "ph_khead"), ("kioskHours", "ph_khours"),
    ("kioskRows", "ph_krows"), ("kioskNote", "ph_knote"),
)


def _default_state():
    return {
        "theme_slug": TSLUG,
        "palette": json.loads('''{"--bg":"#101815","--panel":"#182420","--panel-2":"#141e1a","--line":"#21312b","--text":"#e6efe9","--muted":"#90aa9c","--dim":"#698476","--border":"#2c4239","--ember":"#6ee7a8","--ember-bright":"#9af5c4","--action":"#b7d7c5","--dm":"#9ec8e8","--dm-nick":"#bfe0f7","--err":"#f07b6e"}'''),
        "style": json.loads('''{"font":"system-sans","texture":"topo-contours","geometry":"balanced","tileLayout":"grid-2","accentStyle":"solid","showFirefly":true,"compactHeader":false}'''),
        "home": json.loads('''{"mode":"pinned-dispatch","place":"top","height":260,"hidden":false,"nodeTitle":"Your Stump's name","tagline":"Short description for visitors","dispatchBadge":"Pinned notice","dispatchHeadline":"Headline for visitors","dispatchBody":"Write a short welcome message or local note here.","dispatchFooter":"Location, hours, or room note","dispatchShowQuickLinks":true,"svgMark":"tree-rings","svgFrame":"circle-seal","svgStrokeWidth":2,"svgDuotone":true,"svgAmbientRing":true,"svgCustomCode":"<svg viewBox=\\"0 0 80 80\\" width=\\"76\\" height=\\"76\\" fill=\\"none\\" stroke=\\"var(--ember)\\" stroke-width=\\"2.5\\" stroke-linecap=\\"round\\"><circle cx=\\"40\\" cy=\\"40\\" r=\\"32\\"/><circle cx=\\"40\\" cy=\\"40\\" r=\\"21\\" stroke-opacity=\\"0.7\\"/><circle cx=\\"40\\" cy=\\"40\\" r=\\"10\\"/><path d=\\"M40 8v12M40 60v12M8 40h12M60 40h12\\"/></svg>","photoFilename":"banner.png","photoFilter":"duotone","photoAspect":"wide","photoCaption":"Photo caption","photoScrim":68,"pulsePrompt":"Add a daily question or prompt for visitors.","pulsePinnedNotice":"Latest billboard notice appears here.","pulseActiveRoom":"Main chat room","pulseShowClock":true,"pulseShowGreeting":true,"kioskHeading":"Station info","kioskHours":"Hours or access info","kioskShowSchedule":true,"kioskRows":"Item 1 | Description | Note\\nItem 2 | Description | Note","kioskNote":"Optional footer note","canvasArt":"stump-ascii","canvasWord":"STUMP","canvasSpeed":"medium","canvasDensity":"balanced","canvasCharset":"word-spark","canvasGlow":true,"canvasInteractive":true,"rawHtml":"<div style=\\"padding:18px;border:1px solid var(--border);border-radius:10px;background:var(--panel)\\"> <p style=\\"margin:0 0 6px;font-size:.82rem;color:var(--muted);letter-spacing:.04em\\">LOCAL NODE</p> <h1 style=\\"margin:0 0 8px;font-size:1.65rem;color:var(--text)\\">Your Stump's name</h1> <p style=\\"margin:0;color:var(--muted);line-height:1.5\\">Short description for visitors.</p>\\n</div>"}'''),
    }


def _ensure_state():
    global _state
    if _state is None:
        _state = _default_state()
    return _state


def _sf(name):
    return _stump.storage_file(name) if _stump else None


def _sp():
    return _sf("look.json") or FF


def _exists(path):
    if not path:
        return False
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def _read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _write_bytes_if_changed(path, raw):
    if _read_bytes(path) == raw:
        return False
    with open(path, "wb") as f:
        f.write(raw)
    return True


def _read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def _save_json_if_changed(path, obj, tag):
    if _read_json(path) == obj:
        return True
    return store.save_json(path, obj, tag)


def _rm(path):
    if not path:
        return
    try:
        os.remove(path)
    except OSError:
        pass


def _load():
    for path in (_sp(), FF):
        d = _read_json(path)
        if isinstance(d, dict):
            st = _ensure_state()
            for k in ("palette", "style", "home"):
                if isinstance(d.get(k), dict):
                    st[k].update(d[k])
            if isinstance(d.get("theme_slug"), str) and theme._ok_name(d["theme_slug"]):
                st["theme_slug"] = d["theme_slug"]
            return True
    return False


def _save():
    st = _ensure_state()
    p = _sp()
    ok = _save_json_if_changed(p, st, "canopy")
    if p != FF:
        _save_json_if_changed(FF, st, "canopy")
    return ok


def _strip(s):
    a = s.find(S0)
    if a < 0:
        return s
    b = s.find(S1, a)
    return s[:a] if b < 0 else s[:a] + s[b + len(S1):]


def _set_css(blk):
    theme.CSS = _strip(theme.CSS).rstrip() + ("\n" + blk if blk else "")
    try:
        import barkeep
        barkeep.STYLE = _strip(barkeep.STYLE).rstrip() + ("\n" + blk if blk else "")
    except Exception:
        pass


def _apply(act=False):
    st_all = _ensure_state()
    slug = st_all.get("theme_slug") or TSLUG
    if not theme._ok_name(slug) or slug in theme.BUILTIN_THEMES:
        slug = "canopy-custom"
    cl = {k: v for k, v in st_all["palette"].items() if k in theme.COLOR_VARS and theme._ok_colour(v)}
    if cl:
        entry = {"label": {"en": "Forest Canopy", "fr": "Canopée", "es": "Dosel"}, "colors": cl}
        theme.EXTRA[slug] = entry
        theme.THEMES = theme.BUILTIN_THEMES + tuple(sorted(theme.EXTRA))
        try:
            if hasattr(theme, "STARTUP_SCRIPT") and ("'" + slug + "'") not in theme.STARTUP_SCRIPT:
                theme.STARTUP_SCRIPT = theme.STARTUP_SCRIPT.replace("['amber',", "['%s','amber'," % slug, 1)
        except Exception:
            pass
        sv = _read_json(theme.THEMES_FILE)
        if not isinstance(sv, dict):
            sv = {}
        if sv.get(slug) != entry:
            sv[slug] = entry
            store.save_json(theme.THEMES_FILE, sv, "canopy")
    st = st_all.get("style", {})
    fb, fh = _F.get(st.get("font"), ("system-ui,-apple-system,sans-serif",) * 2)
    rd, tc, cc = _G.get(st.get("geometry"), ("8px", "border:1px solid var(--border)", ""))
    tx = _T.get(st.get("texture"), "none")
    gr = _L.get(st.get("tileLayout"), ".tiles.home{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:0}")
    ff = "" if st.get("showFirefly", True) else ".ask{display:none !important}"
    tr = "[data-theme='%s']{%s}\n" % (slug, " ".join("%s:%s;" % kv for kv in sorted(cl.items()))) if cl else ""
    hc = ".home-card{background:var(--panel);border:1px solid var(--border);padding:18px;text-align:left;" + cc + "}.home-card h1{animation:none}.home-layout.side .home-brand,.home-layout.side .tiles,.home-layout.bottom .home-brand,.home-layout.bottom .tiles{margin:0}.hc-f{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}.hc-b{background:var(--panel-2);border:1px solid var(--line);border-radius:6px;padding:10px}"
    _set_css(S0 + "\n" + tr + "body{font-family:" + fb + ";background-image:" + tx + "}h1,h2,h3{font-family:" + fh + "}.panel,.tiles.home .tile,.home-card,input,textarea,button{border-radius:" + rd + "}.tiles.home .tile{" + tc + "}" + gr + ff + hc + "\n" + S1)
    if act:
        theme.set_site_theme(slug)


def _backup_once():
    mp = _sf("orig_meta.json")
    if _exists(mp) or _exists(MF):
        return
    meta = {
        "had_home": False,
        "had_cfg": False,
        "prev_theme": theme.admin_choice() if hasattr(theme, "admin_choice") else None,
    }
    if fserv.sd_ok:
        hp = fserv.HOME_DIR + "/home.html"
        cp = fserv.HOME_DIR + "/home.json"
        raw = _read_bytes(hp)
        if raw is not None and HMK.encode("utf-8") not in raw:
            bp = _sf("orig_home.html")
            if bp:
                _write_bytes_if_changed(bp, raw)
                meta["had_home"] = True
        craw = _read_bytes(cp)
        if craw is not None:
            bcp = _sf("orig_home.json")
            if bcp:
                _write_bytes_if_changed(bcp, craw)
                meta["had_cfg"] = True
    if mp:
        _save_json_if_changed(mp, meta, "canopy")
    _save_json_if_changed(MF, meta, "canopy")


def _reset_all():
    global _applied, _state
    _set_css("")
    mp = _sf("orig_meta.json")
    meta = _read_json(mp) if mp else None
    if not isinstance(meta, dict):
        meta = _read_json(MF)
    pt = meta.get("prev_theme") if isinstance(meta, dict) else None
    theme.set_site_theme(pt if (pt and pt in theme.THEMES) else None)
    if fserv.sd_ok:
        hp = fserv.HOME_DIR + "/home.html"
        cp = fserv.HOME_DIR + "/home.json"
        bh = _sf("orig_home.html")
        bc = _sf("orig_home.json")
        if isinstance(meta, dict) and meta.get("had_home") and _exists(bh):
            raw = _read_bytes(bh)
            if raw is not None:
                _write_bytes_if_changed(hp, raw)
        else:
            cur = _read_bytes(hp)
            if cur is not None and (HMK.encode("utf-8") in cur or isinstance(meta, dict)):
                _rm(hp)
        if isinstance(meta, dict) and meta.get("had_cfg") and _exists(bc):
            craw = _read_bytes(bc)
            if craw is not None:
                _write_bytes_if_changed(cp, craw)
        elif isinstance(meta, dict):
            _rm(cp)
    for p in (_sf("look.json"), FF, mp, MF, _sf("orig_home.html"), _sf("orig_home.json")):
        _rm(p)
    _applied = False
    _state = None


def _rgb(h):
    try:
        s = h.lstrip("#")
        if len(s) == 3:
            s = s[0] * 2 + s[1] * 2 + s[2] * 2
        n = int(s, 16)
        return (n >> 16) & 255, (n >> 8) & 255, n & 255
    except ValueError:
        return 16, 24, 21


def _mix(a, b, t):
    r1, g1, b1 = _rgb(a)
    r2, g2, b2 = _rgb(b)
    return "#%02x%02x%02x" % (int(r1 + (r2 - r1) * t), int(g1 + (g2 - g1) * t), int(b1 + (b2 - b1) * t))


def _compose_home_html(h, pal, lang="en"):
    e = billboard._esc
    T = lambda k: _stump.t(k, lang) if _stump else k
    m, t, tg = h.get("mode", "pinned-dispatch"), e(h.get("nodeTitle", T("ph_title"))), e(h.get("tagline", ""))
    if m == "raw-html":
        return (h.get("rawHtml") or "").strip() or "<h1>" + t + "</h1>"
    if m == "svg-emblem":
        cu = (h.get("svgCustomCode") or "").strip()
        if h.get("svgMark") == "custom" and "<svg" in cu.lower():
            svg = cu
        else:
            mk_map = {
                "radio-beacon": "<circle cx='40' cy='34' r='5' fill='var(--ember)'/><path d='M29 23a15.5 15.5 0 0 0 0 22M51 23a15.5 15.5 0 0 1 0 22' opacity='.85'/><path d='M40 39L28 66h24Z' stroke='var(--text)'%s/>",
                "shelter-peak": "<path d='M12 60L33 24l11 18 9-13 15 31H12Z'%s/><circle cx='56' cy='21' r='4.5' fill='var(--ember)'/>",
                "lantern-crest": "<rect x='26' y='24' width='28' height='34' rx='8'%s/><path d='M40 33c3.5 4.5 5 7.2 5 10a5 5 0 0 1-10 0c0-2.8 1.5-5.5 5-10Z' fill='var(--ember)'/><path d='M24 58h32' stroke='var(--text)'/>",
                "compass-rose": "<circle cx='40' cy='40' r='26' opacity='.45'/><polygon points='40,14 46,34 66,40 46,46 40,66 34,46 14,40 34,34'%s/><polygon points='40,14 46,34 40,40 34,34' fill='var(--ember)'/>",
                "signal-wave": "<path d='M10 40h10l6-18 8 36 8-28 7 18 5-8h16'/><path d='M14 58h52' stroke='var(--text)' opacity='.45'/>",
                "botanical-leaf": "<path d='M58 18C34 18 20 34 20 58c24 0 38-16 38-40Z'%s/><path d='M20 58L52 26' stroke='var(--text)'/>",
                "tree-rings": "<circle cx='40' cy='40' r='27'%s/><circle cx='40' cy='40' r='18' opacity='.8'/><circle cx='40' cy='40' r='9' opacity='.65'/><circle cx='40' cy='40' r='3' fill='var(--ember)'/>",
            }
            fr_map = {
                "circle-seal": "<circle cx='40' cy='40' r='35' fill='var(--panel-2)' stroke='var(--border)' stroke-width='1.5'/>",
                "arch-stamp": "<path d='M10 70V34a30 30 0 0 1 60 0v36H10Z' fill='var(--panel-2)' stroke='var(--border)' stroke-width='1.5'/>",
                "shield": "<path d='M40 7L68 18v21c0 17-12 28-28 34C24 67 12 56 12 39V18L40 7Z' fill='var(--panel-2)' stroke='var(--border)' stroke-width='1.5'/>",
            }
            fl = " fill='color-mix(in srgb,var(--ember) 18%,transparent)'" if h.get("svgDuotone", True) else " fill='none'"
            mk = mk_map.get(h.get("svgMark"), mk_map["tree-rings"])
            rg = "<circle cx='40' cy='40' r='38' fill='none' stroke='var(--ember)' stroke-dasharray='3 5' opacity='.55'/>" if h.get("svgAmbientRing", True) else ""
            svg = "<svg viewBox='0 0 80 80' width='80' height='80' role='img' aria-label='" + t + "'>" + rg + fr_map.get(h.get("svgFrame"), "") + "<g transform='translate(8,8) scale(.8)' fill='none' stroke='var(--ember)' stroke-width='" + str(h.get("svgStrokeWidth", 2)) + "' stroke-linecap='round' stroke-linejoin='round'>" + ((mk % fl) if "%s" in mk else mk) + "</g></svg>"
        return "<div class='home-card' style='display:flex;align-items:center;gap:16px;flex-wrap:wrap'><div style='flex:none;line-height:0'>" + svg + "</div><div style='flex:1 1 180px'><h1 style='margin:0 0 6px;font-size:1.55rem'>" + t + "</h1><p style='margin:0;color:var(--muted)'>" + tg + "</p></div></div>"
    if m == "photo-banner":
        fn = (h.get("photoFilename") or "banner.png").replace("/", "_").replace("..", "_")
        sc = "%.2f" % (max(30, min(90, int(h.get("photoScrim", 68)))) / 100.0)
        mh = {"compact": "150px", "classic": "230px"}.get(h.get("photoAspect"), "190px")
        fc = {"monochrome": "grayscale(100%) contrast(1.08)", "duotone": "grayscale(85%) sepia(35%) contrast(1.06)", "warm-film": "sepia(22%) saturate(1.12)"}.get(h.get("photoFilter"), "none")
        return "<div class='home-card' style='position:relative;overflow:hidden;min-height:" + mh + ";display:flex;flex-direction:column;justify-content:flex-end'><img src='/home-file?f=" + e(fn) + "' alt='" + t + "' style='position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:" + fc + "' onerror=\"this.style.display='none'\"><div style='position:absolute;inset:0;background:linear-gradient(to top,rgba(0,0,0," + sc + "),rgba(0,0,0,.2) 60%,transparent)'></div><div style='position:relative;z-index:1'><div style='font-size:.78rem;color:#f3f4f6'>" + e(h.get("photoCaption", "")) + "</div><h1 style='margin:2px 0 4px;font-size:1.55rem;color:#fff'>" + t + "</h1><p style='margin:0;color:#e5e7eb'>" + tg + "</p></div></div>"
    if m == "live-pulse":
        ck = "<span id='cn-ck' style='font:82%/1 ui-monospace,Menlo,monospace;color:var(--ember-bright)'>" + e(T("hc_local")) + "</span>" if h.get("pulseShowClock", True) else ""
        gr = "<p id='cn-gr' style='margin:0 0 9px;font-size:.86rem;color:var(--muted)'>" + e(T("hc_welcome")) + "</p>" if h.get("pulseShowGreeting", True) else ""
        gm, ga, ge, lc = json.dumps(T("hc_gm")), json.dumps(T("hc_ga")), json.dumps(T("hc_ge")), json.dumps(T("hc_local"))
        return "<div class='home-card'><div class='hc-f' style='margin-bottom:8px'><h1 style='margin:0;font-size:1.4rem'>" + t + "</h1>" + ck + "</div>" + gr + "<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:9px'><div class='hc-b'><small style='color:var(--dim)'>" + e(T("hc_latest")) + "</small><div id='cn-bd'>" + e(h.get("pulsePinnedNotice", "")) + "</div></div><div class='hc-b'><small style='color:var(--dim)'>" + e(T("hc_room")) + "</small><div id='cn-rm' style='color:var(--ember-bright)'>" + e(h.get("pulseActiveRoom", "")) + "</div></div></div><div style='margin-top:10px;padding-top:9px;border-top:1px solid var(--line);font-size:.84rem;color:var(--muted)'><b style='color:var(--text)'>" + e(T("hc_prompt")) + "</b> " + e(h.get("pulsePrompt", "")) + "</div></div><script>(function(){var G=function(i){return document.getElementById(i);};function u(){var d=new Date(),hr=d.getHours();if(G('cn-ck'))G('cn-ck').textContent=('0'+hr).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)+' · '+" + lc + ";if(G('cn-gr'))G('cn-gr').textContent=hr<12?" + gm + ":hr<18?" + ga + ":" + ge + ";}u();setInterval(u,3e4);if(window.fetch)fetch('/p/canopy/pulse.json').then(function(r){return r.ok?r.json():null;}).then(function(d){if(!d)return;if(d.board&&G('cn-bd'))G('cn-bd').textContent=d.board;if(d.room&&G('cn-rm'))G('cn-rm').textContent=d.room;}).catch(function(){});})();</script>"
    if m == "venue-kiosk":
        rw = ["<div class='hc-f' style='padding:7px 0;border-bottom:1px solid var(--line)'><span><code style='color:var(--ember-bright);margin-right:9px'>" + e(p[0]) + "</code>" + e(p[1] if len(p) > 1 else "") + "</span><span style='color:var(--muted);font-size:.81rem'>" + e(p[2] if len(p) > 2 else "") + "</span></div>" for ln in ((h.get("kioskRows") or "").splitlines()[:12] if h.get("kioskShowSchedule", True) else ()) for p in ([x.strip() for x in ln.split("|")],) if any(p)]
        sb = ("<div style='border-top:1px solid var(--line)'>" + "".join(rw) + "</div>") if rw else ""
        return "<div class='home-card'><div style='font-size:.77rem;color:var(--muted)'>" + t + "</div><h1 style='margin:2px 0 4px;font-size:1.42rem'>" + e(h.get("kioskHeading", T("ph_khead"))) + "</h1><div style='font-size:.83rem;color:var(--ember-bright);margin-bottom:" + ("10px" if sb else "4px") + "'>" + e(h.get("kioskHours", "")) + "</div>" + sb + "<div style='margin-top:10px;font-size:.79rem;color:var(--dim)'>" + e(h.get("kioskNote", "")) + "</div></div>"
    if m == "generative-canvas":
        w, art, dn = (h.get("canvasWord") or "STUMP").upper()[:12], h.get("canvasArt", "stump-ascii"), h.get("canvasDensity", "balanced")
        sp, gl, it = {"calm": "0.5", "lively": "1.8"}.get(h.get("canvasSpeed"), "1.0"), h.get("canvasGlow", True), h.get("canvasInteractive", True)
        em, br, tx = pal.get("--ember", "#d97a3a"), pal.get("--ember-bright", "#f0a050"), pal.get("--text", "#ecdfc8")
        p0 = "<!DOCTYPE html><html><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1'><style>html,body,canvas{margin:0;width:100%;height:100%;overflow:hidden;display:block;background:transparent}"
        rs = "var c=document.getElementById('c'),x=c.getContext('2d');function rs(){var d=Math.min(devicePixelRatio||1,2);c.width=innerWidth*d;c.height=innerHeight*d;x.setTransform(d,0,0,d,0,0);}addEventListener('resize',rs);rs();"
        if art == "topo-drift":
            rg, sw = ("15", "1.2") if dn == "fine" else (("7", "2.4") if dn == "bold" else ("11", "1.6"))
            return p0 + ".lb{position:absolute;left:16px;bottom:14px;pointer-events:none;font-family:system-ui,sans-serif;color:" + tx + "}.lb h1{margin:0;font-size:clamp(1.2rem,3vw,1.8rem);" + (("text-shadow:0 0 16px " + em + "55;") if gl else "") + "}.lb p{margin:2px 0 0;font-size:.8rem;opacity:.78}</style></head><body><canvas id='c'></canvas><div class='lb'><h1>" + e(w) + "</h1><p>" + tg + "</p></div><script>" + rs + "var mx=.5;" + ("addEventListener('mousemove',function(v){mx=v.clientX/Math.max(1,innerWidth);});" if it else "") + "function lp(ts){requestAnimationFrame(lp);var t=ts*.0005*" + sp + ",W=innerWidth,H=innerHeight;x.clearRect(0,0,W,H);for(var i=0;i<" + rg + ";i++){x.beginPath();var yb=H/(" + rg + "+1)*(i+1);for(var px=0;px<=W;px+=12){var py=yb+Math.sin(px*.011+t+i*.55)*16+(mx-.5)*18*Math.sin(px*.008);px?x.lineTo(px,py):x.moveTo(px,py);}x.strokeStyle=i%3?'" + br + "':'" + em + "';x.globalAlpha=i%3?.2:.48;x.lineWidth=i%3?1:" + sw + ";x.stroke();}}requestAnimationFrame(lp);</script></body></html>"
        if art == "signal-scope":
            st, lw = ("28", "1.6") if dn == "fine" else (("56", "3.0") if dn == "bold" else ("40", "2.2"))
            return p0 + ".hd{position:absolute;top:12px;left:14px;right:14px;display:flex;justify-content:space-between;font:12px ui-monospace,Menlo,monospace;color:" + tx + ";opacity:.85}</style></head><body><div class='hd'><span>" + t + "</span><span>" + e(w) + "</span></div><canvas id='c'></canvas><script>" + rs + "var amp=1;" + ("addEventListener('pointerdown',function(){amp=1.9;});addEventListener('pointermove',function(){amp=Math.min(1.6,amp+.04);});" if it else "") + "function lp(ts){requestAnimationFrame(lp);amp+=(1-amp)*.04;var t=ts*.002*" + sp + ",W=innerWidth,H=innerHeight;x.clearRect(0,0,W,H);x.strokeStyle='" + tx + "';x.globalAlpha=.1;for(var g=0;g<W;g+=" + st + "){x.beginPath();x.moveTo(g,0);x.lineTo(g,H);x.stroke();}for(var g=0;g<H;g+=" + st + "){x.beginPath();x.moveTo(0,g);x.lineTo(W,g);x.stroke();}for(var ch=0;ch<2;ch++){x.beginPath();for(var px=0;px<=W;px+=4){var py=H*.54+Math.sin(px*.025+t*(ch?1.4:-1.1)+ch*2)*Math.sin(px/Math.max(1,W)*Math.PI)*(H*.22)*amp;px?x.lineTo(px,py):x.moveTo(px,py);}x.strokeStyle=ch?'" + br + "':'" + em + "';x.globalAlpha=ch?.45:.94;x.lineWidth=ch?1.4:" + lw + ";" + (("x.shadowColor=ch?'" + br + "':'" + em + "';x.shadowBlur=ch?4:10;") if gl else "") + "x.stroke();}x.shadowBlur=0;}requestAnimationFrame(lp);</script></body></html>"
        cs = h.get("canvasCharset", "word-spark")
        if cs == "matrix-blocks":
            cj = "['▓','▒','░','#','=','+',':']"
        elif cs == "minimal-dots":
            cj = "['●','◉','○','·','+','*']"
        else:
            uc = []
            for ch in w.replace(" ", "") + "#%X*+":
                if ch not in uc:
                    uc.append(ch)
            cj = json.dumps(uc)
        cw, chh, fpx = ("4", "6", "5.5") if dn == "fine" else (("7", "10", "9.2") if dn == "bold" else ("5", "7", "6.5"))
        return p0 + (("canvas{filter:drop-shadow(0 0 8px " + em + "55)}") if gl else "") + "</style></head><body><canvas id='c'></canvas><script>var cv=document.getElementById('c'),x=cv.getContext('2d'),W=" + json.dumps(w) + ",CH=" + cj + ",CW=" + cw + ",CHH=" + chh + ",SPD=" + sp + ",cols=0,rows=0,ox=0,oy=0,dpr=1,md=null,pt={x:-999,y:-999,a:0,e:0};function hr(s){var n=parseInt(s.slice(1),16);return[(n>>16)&255,(n>>8)&255,n&255];}var C1=hr('" + em + "'),C2=hr('" + br + "'),CT=hr('" + tx + "');function hs(a,b){var n=Math.sin(a*127.1+b*311.7)*43758.5453;return n-Math.floor(n);}function mk(){if(cols<1||rows<1)return;var tc=document.createElement('canvas'),tx=tc.getContext('2d');tc.width=cols;tc.height=rows;tx.fillStyle='#000';tx.fillRect(0,0,cols,rows);var ar=CW/CHH,fs=Math.max(12,Math.min((cols*.86)/Math.max(1,W.length*.62),(rows*.72)/ar)|0);tx.save();tx.translate(cols*.5,rows*.5);tx.scale(1,ar);tx.fillStyle='#fff';tx.font='900 '+fs+'px Impact,Arial Black,sans-serif';tx.textAlign='center';tx.textBaseline='middle';tx.fillText(W,0,0);tx.restore();md=tx.getImageData(0,0,cols,rows).data;}function rs(){dpr=Math.min(devicePixelRatio||1,2);var w=innerWidth,h=innerHeight;cv.width=w*dpr|0;cv.height=h*dpr|0;cols=w/CW|0;rows=h/CHH|0;ox=(w-cols*CW)*.5;oy=(h-rows*CHH)*.5;x.font='700 '+Math.round(" + fpx + "*dpr)+'px Courier New,monospace';x.textAlign='center';x.textBaseline='middle';mk();}function bp(cx,cy,b){var r=cv.getBoundingClientRect();pt.x=cx-r.left;pt.y=cy-r.top;pt.a=1;pt.e=Math.min(1.8,pt.e+b);}addEventListener('resize',rs);" + ("addEventListener('mousemove',function(v){bp(v.clientX,v.clientY,.25);});addEventListener('mousedown',function(v){bp(v.clientX,v.clientY,1.2);});" if it else "") + "rs();function lp(ts){requestAnimationFrame(lp);var t=ts*.001*SPD;pt.e*=.94;x.clearRect(0,0,cv.width,cv.height);if(!md)return;for(var r=0;r<rows;r++){var py=oy+(r+.5)*CHH;for(var c=0;c<cols;c++){if(md[(r*cols+c)*4]>=140){var px=ox+(c+.5)*CW,nx=c/cols,sh=.5+.5*Math.sin(nx*6+r*.25+t*2.1),ch=CH[((hs(c*1.7,r*2.3)+sh*.35+t*.12)*CH.length|0)%CH.length],rc=C1[0]+(C2[0]-C1[0])*nx+(CT[0]-C1[0])*sh*.25|0,gc=C1[1]+(C2[1]-C1[1])*nx+(CT[1]-C1[1])*sh*.25|0,bc=C1[2]+(C2[2]-C1[2])*nx+(CT[2]-C1[2])*sh*.25|0;if(pt.a&&pt.e>.05){var d=Math.hypot(px-pt.x,py-pt.y);if(d<85){var b=(1-d/85)*pt.e*80;rc=Math.min(255,rc+b);gc=Math.min(255,gc+b);bc=Math.min(255,bc+b);}}x.fillStyle='rgba('+rc+','+gc+','+bc+','+(.72+sh*.28)+')';x.fillText(ch,px*dpr,py*dpr);}}}}requestAnimationFrame(lp);</script></body></html>"
    lk = "padding:7px 12px;border-radius:6px;text-decoration:none;font-size:.88rem;"
    ql = "<div style='display:flex;flex-wrap:wrap;gap:8px;margin-top:12px'><a href='/rrc' style='" + lk + "background:var(--ember);color:var(--bg);font-weight:700'>" + e(T("hc_chat")) + "</a><a href='/billboard' style='" + lk + "border:1px solid var(--border);color:var(--text)'>" + e(T("hc_board")) + "</a><a href='/files' style='" + lk + "border:1px solid var(--border);color:var(--text)'>" + e(T("hc_files")) + "</a></div>" if h.get("dispatchShowQuickLinks", True) else ""
    return "<div class='home-card'><div class='hc-f' style='margin-bottom:8px'><b style='font-size:.77rem;color:var(--ember-bright)'>" + e(h.get("dispatchBadge", T("ph_badge"))) + "</b><span style='font-size:.77rem;color:var(--muted)'>" + t + "</span></div><h1 style='margin:0 0 7px;font-size:1.5rem'>" + e(h.get("dispatchHeadline", "")) + "</h1><p style='margin:0;color:var(--muted);line-height:1.5'>" + e(h.get("dispatchBody", "")) + "</p>" + ql + "<div style='margin-top:12px;padding-top:9px;border-top:1px solid var(--line);font-size:.79rem;color:var(--dim)'>" + e(h.get("dispatchFooter", "")) + "</div></div>"


def _write_home(html_text, place, height, hidden):
    if not fserv.sd_ok:
        return "no_sd"
    tagged = html_text if HMK in html_text else (html_text + "\n" + HMK)
    raw = tagged.encode("utf-8")
    hd = tagged.lstrip()[:200].lower()
    if (not (hd.startswith("<!doctype") or hd.startswith("<html"))) and len(raw) > fserv.HOME_MAX_BYTES:
        return "too_big"
    try:
        os.mkdir(fserv.HOME_DIR)
    except OSError:
        pass
    _write_bytes_if_changed(fserv.HOME_DIR + "/home.html", raw)
    want = {"place": place, "height": int(height), "hidden": bool(hidden)}
    if (not _exists(fserv.HOME_DIR + "/home.json")) or fserv.home_config() != want:
        return fserv.save_home_config(place, int(height), bool(hidden))
    return None


def _admin_css():
    return (
        ".cn-admin{display:flex;flex-direction:column;gap:11px;margin-top:6px;text-align:left}.cn-admin *{box-sizing:border-box}"
        ".cc,.csub,.cb,.ccol,.cst,.csec,.pvc,.pvti,.cps{border:1px solid var(--border);border-radius:6px}"
        ".cc{background:var(--panel-2);border-radius:8px;padding:12px}"
        ".ch{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin:0 0 9px}"
        ".ct{font:700 .93rem/1.2 inherit;color:var(--text)}.cm{font:75%/1.2 ui-monospace,Menlo,monospace;color:var(--muted)}"
        ".cp{display:flex;flex-wrap:wrap;gap:5px;margin:0 0 9px}"
        ".cb{background:var(--panel);color:var(--text);padding:5px 8px;font:600 .78rem/1.2 inherit;cursor:pointer}.cb:hover,.cb.on{border-color:var(--ember);color:var(--ember-bright)}"
        ".cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(138px,1fr));gap:6px}"
        ".ccol{display:flex;align-items:center;gap:7px;background:var(--panel);padding:5px 7px;cursor:pointer}"
        ".ccol input[type=color]{padding:2px;width:28px;height:24px;min-width:28px;border:1px solid var(--border);border-radius:4px;background:transparent;cursor:pointer;flex:none}"
        ".ccol span{display:flex;flex-direction:column;line-height:1.15}.ccol b{font-size:.72rem}.ccol code{font-size:.7rem;color:var(--muted)}"
        ".cg2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:0 0 8px}.cg2:last-child,.cg2 .cf,.cf:last-child{margin-bottom:0}"
        "@media(max-width:520px){.cg2{grid-template-columns:1fr}.cn-krow{grid-template-columns:58px 1fr 66px 26px}}"
        ".cf{display:flex;flex-direction:column;gap:3px;margin:0 0 8px}.cf>span{font:600 .77rem/1.2 inherit;color:var(--muted)}"
        ".cn-admin input[type=text],.cn-admin input[type=number],.cn-admin textarea,.cn-admin select{width:100%;background:var(--panel);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:6px 8px;font:inherit;font-size:.86rem;margin:0}"
        ".cn-admin textarea{resize:vertical;min-height:58px}.cn-admin input[type=range]{width:100%;padding:0;margin:3px 0 0;border:0;background:transparent;accent-color:var(--ember)}"
        ".ck{display:flex;align-items:center;gap:6px;font-size:.83rem;margin:6px 0 0;cursor:pointer}.ck input{width:15px;height:15px;margin:0;flex:none;accent-color:var(--ember)}"
        ".cks{display:flex;flex-wrap:wrap;gap:12px;margin:5px 0 3px}.cks .ck{margin:0}"
        ".csg{display:inline-flex;gap:3px;background:var(--panel);border:1px solid var(--border);border-radius:6px;padding:2px}"
        ".csg button{background:transparent;color:var(--muted);border:0;border-radius:4px;padding:3px 8px;font:600 .74rem/1.2 inherit;cursor:pointer}.csg button.on{background:var(--ember);color:var(--bg)}"
        ".cps{overflow:hidden;border-radius:8px;margin:0 auto;transition:max-width .15s}"
        ".cpb{display:flex;justify-content:space-between;padding:5px 9px;background:var(--panel);border-bottom:1px solid var(--border);font:73%/1.2 ui-monospace,Menlo,monospace;color:var(--muted)}"
        ".cpv{padding:13px;min-height:190px;background:var(--bg);color:var(--text)}"
        ".pvc,.pvti{background:var(--panel);border-radius:var(--r,8px);text-align:left}.pvc{padding:12px}.pvti{padding:8px 10px}.pvti b{display:block;font-size:.83rem}.pvti small{font-size:.72rem;color:var(--muted)}"
        ".pvm{color:var(--muted)}.pve{color:var(--ember-bright)}.pvr{display:flex;justify-content:space-between;gap:8px}.pvt{display:grid;gap:7px;margin-top:9px}.pvs{display:grid;grid-template-columns:1fr 1fr;gap:9px;align-items:start}.pvs .pvt,.pvb .pvt{margin-top:0}"
        ".cst{padding:8px 10px;border-style:dashed;background:var(--panel);font-size:.8rem;color:var(--muted)}.cst.dirty{border-style:solid;border-color:var(--ember);color:var(--ember-bright)}"
        ".cact{display:flex;flex-wrap:wrap;gap:8px}.csec{background:var(--panel);color:var(--text);font-weight:600}.csub{background:var(--panel);padding:10px;margin:0 0 8px}"
        ".cn-krow{display:grid;grid-template-columns:68px 1fr 84px 26px;gap:5px;align-items:center;margin-top:5px}.cn-krow input{padding:5px 7px !important;font-size:.8rem !important}"
        ".cn-krow button{padding:4px 0;background:var(--panel-2);color:var(--muted);border:1px solid var(--border);border-radius:5px;font-weight:700;cursor:pointer}.cn-hidden{display:none !important}"
    )


def _admin_js(js_tr, applied):
    tr_json = json.dumps(js_tr).replace("</", "<\\/")
    return (
        "(function(){var L=" + tr_json + ",AP=" + ("1" if applied else "0") + ";\n"
        r"""var R=document.getElementById('cn-studio');if(!R)return;
var G=function(i){return document.getElementById(i);},Q=function(s){return R.querySelectorAll(s);};
var F=G('cn-form'),B=G('cn-pv-body'),SH=G('cn-sh'),MT=G('cn-mt'),ST=G('cn-st'),MI=G('cn-mi'),PU=G('cn-pu'),PT=G('cn-pt'),KL=G('cn-kiosk-list'),KR=G('cn-kr'),AK=G('cn-add-krow');
var pg='home',sz='wide',im=MI.value,CK=['--bg','--panel','--panel-2','--border','--text','--muted','--ember','--ember-bright'];
var PR={canopy:['#101815','#182420','#141e1a','#2c4239','#e6efe9','#90aa9c','#6ee7a8','#9af5c4'],birch:['#f4f6f4','#e7ece8','#edf1ee','#c2cdc5','#18221d','#51635a','#0f766e','#0b5d56'],brass:['#141517','#1e2024','#191b1e','#363a42','#ecebe6','#989a9e','#eab347','#f7ca6e'],telegraph:['#0e1420','#162033','#121a2a','#2b3e5e','#e4ecf7','#8ba0bf','#4cc9f0','#82dcf8'],chalk:['#fafafa','#ededed','#f3f3f3','#c8c8c8','#121212','#555555','#c23b22','#9e2c17'],amber:['#1b1512','#2a2119','#221b15','#493c2e','#ecdfc8','#9c8d76','#d97a3a','#f0a050'],phosphor:['#0d140e','#142217','#101b12','#1f3b25','#d0f0d6','#5c8f68','#33ff66','#5cff85'],paper:['#f5f2eb','#e8e3d5','#eee9dd','#d0c8b6','#2c2825','#6b6355','#a84814','#c25b1f']};
var E=function(s){return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/'/g,'&#39;');};
var V=function(n){var e=F.elements[n];return e?(e.type==='checkbox'?e.checked:e.value):'';};
var lum=function(h){var n=parseInt(h.slice(1),16),c=[(n>>16)&255,(n>>8)&255,n&255].map(function(v){v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4);});return .2126*c[0]+.7152*c[1]+.0722*c[2];};
var pkr=function(){return String(KR?KR.value:'').split('\n').filter(function(l){return l.trim();}).map(function(l){var p=l.split('|');return[(p[0]||'').trim(),(p[1]||'').trim(),(p[2]||'').trim()];});};
var wkr=function(r){if(KR)KR.value=r.map(function(x){return x.join(' | ');}).join('\n');};
function dke(){
  if(!KL)return;var s=!!V('kioskShowSchedule');if(AK)AK.classList.toggle('cn-hidden',!s);
  if(!s){KL.innerHTML="<small class='pvm'>"+E(L.kh)+"</small>";return;}
  var r=pkr();if(!r.length){KL.innerHTML="<small class='pvm'>"+E(L.ke)+"</small>";return;}
  KL.innerHTML=r.map(function(x,i){return "<div class='cn-krow' data-kr='"+i+"'><input type='text' data-kc='0' value='"+E(x[0])+"'><input type='text' data-kc='1' value='"+E(x[1])+"'><input type='text' data-kc='2' value='"+E(x[2])+"'><button type='button' data-kd='"+i+"'>×</button></div>";}).join('');
  KL.querySelectorAll('input').forEach(function(ip){ip.addEventListener('input',function(){var c=pkr(),ri=+ip.parentNode.getAttribute('data-kr'),ci=+ip.getAttribute('data-kc');if(c[ri]){c[ri][ci]=ip.value;wkr(c);ren();}});});
  KL.querySelectorAll('[data-kd]').forEach(function(bt){bt.addEventListener('click',function(){var c=pkr();c.splice(+bt.getAttribute('data-kd'),1);wkr(c);dke();ren();});});
}
if(AK)AK.addEventListener('click',function(){var c=pkr();c.push([L.knl,L.knd,L.knm]);wkr(c);dke();ren();});
var snap=function(){var d={};Array.prototype.forEach.call(F.elements,function(e){if(e.name)d[e.name]=e.type==='checkbox'?e.checked:e.value;});return JSON.stringify(d);};
var is=snap();
function hero(){
  if(!V('homeShow'))return "<div style='text-align:center;padding:8px'><b>"+E(V('nodeTitle'))+"</b><br><small class='pvm'>"+E(L.dl)+"</small></div>";
  var m=MI.value,t=E(V('nodeTitle')),tg=E(V('tagline'));
  if(m==='raw-html')return V('rawHtml')||'<b>'+t+'</b>';
  if(m==='svg-emblem'){
    var sw=V('svgStrokeWidth')||'2',rg=V('svgAmbientRing')?"<circle cx='40' cy='40' r='38' fill='none' stroke='var(--ember)' stroke-dasharray='3 5' opacity='.6'/>":'',fr=V('svgFrame')==='none'?'':"<circle cx='40' cy='40' r='34' fill='var(--panel-2)' stroke='var(--border)' stroke-width='1.5'/>";
    return "<div class='pvc' style='display:flex;align-items:center;gap:11px'><svg viewBox='0 0 80 80' width='50' height='50'>"+rg+fr+"<circle cx='40' cy='40' r='22' fill='"+(V('svgDuotone')?'color-mix(in srgb,var(--ember) 18%,transparent)':'none')+"' stroke='var(--ember)' stroke-width='"+sw+"'/><circle cx='40' cy='40' r='11' fill='none' stroke='var(--ember)' stroke-width='"+sw+"' opacity='.7'/><circle cx='40' cy='40' r='3' fill='var(--ember)'/></svg><div><b>"+t+"</b><div class='pvm' style='font-size:.78rem'>"+tg+"</div></div></div>";
  }
  if(m==='venue-kiosk'){
    var rw=V('kioskShowSchedule')?pkr().slice(0,5).map(function(x){return "<div class='pvr' style='padding:4px 0;border-top:1px solid var(--border);font-size:.78rem'><span><code class='pve'>"+E(x[0])+"</code> "+E(x[1])+"</span><span class='pvm'>"+E(x[2])+"</span></div>";}).join(''):'';
    return "<div class='pvc'><small class='pvm'>"+t+"</small><div><b>"+E(V('kioskHeading'))+"</b></div><div class='pve' style='font-size:.76rem;margin:2px 0 6px'>"+E(V('kioskHours'))+"</div>"+rw+"<div class='pvm' style='margin-top:6px;font-size:.72rem'>"+E(V('kioskNote'))+"</div></div>";
  }
  if(m==='live-pulse')return "<div class='pvc'><div class='pvr'><b>"+t+"</b>"+(V('pulseShowClock')?"<code class='pve'>"+E(L.lc)+"</code>":'')+"</div>"+(V('pulseShowGreeting')?"<div class='pvm' style='font-size:.76rem'>"+E(L.hw)+"</div>":'')+"<div style='font-size:.8rem;margin:4px 0'>"+E(V('pulsePinnedNotice'))+"</div><div class='pve' style='font-size:.74rem'>"+E(V('pulseActiveRoom'))+"</div><div class='pvm' style='font-size:.75rem;margin-top:4px'><b>"+E(L.hp)+"</b> "+E(V('pulsePrompt'))+"</div></div>";
  if(m==='photo-banner'){
    var mh=V('photoAspect')==='compact'?'98px':V('photoAspect')==='classic'?'150px':'122px',sc=((+V('photoScrim')||68)/100).toFixed(2),pf=L.pf[V('photoFilter')]||'';
    return "<div class='pvc' style='min-height:"+mh+";display:flex;flex-direction:column;justify-content:flex-end;background:linear-gradient(to top,rgba(0,0,0,"+sc+"),var(--panel))'><small class='pve'>"+E(V('photoCaption'))+(pf?' · '+E(pf):'')+"</small><b style='color:#fff'>"+t+"</b><small style='color:#e5e7eb'>"+tg+"</small></div>";
  }
  if(m==='generative-canvas'){
    var wd=E((V('canvasWord')||'STUMP').toUpperCase()),art=V('canvasArt')||'stump-ascii',gs=V('canvasCharset')==='matrix-blocks'?'▓▒░#=':V('canvasCharset')==='minimal-dots'?'●◉○·+':'#%X*+';
    var sb=(art==='stump-ascii'?L.ca+' ('+gs+')':art==='topo-drift'?L.ct:L.cs)+' · '+(L.sp[V('canvasSpeed')]||'')+' · '+(L.dn[V('canvasDensity')]||'');
    return "<div class='pvc' style='background:var(--panel-2);padding:19px 10px;text-align:center;font-family:ui-monospace,Menlo,monospace'><div style='font-size:1.8rem;font-weight:900;letter-spacing:.2em;color:var(--ember);"+(V('canvasGlow')?'text-shadow:0 0 12px var(--ember)':'')+"'>"+wd+"</div><div class='pvm' style='font-size:.71rem;margin-top:5px'>"+E(sb)+"</div></div>";
  }
  var ql=V('dispatchShowQuickLinks')?"<div style='display:flex;gap:6px;margin-top:8px'><span style='padding:4px 8px;border-radius:5px;background:var(--ember);color:var(--bg);font-weight:700;font-size:.74rem'>"+E(L.hc)+"</span><span style='padding:4px 8px;border-radius:5px;border:1px solid var(--border);font-size:.74rem'>"+E(L.hb)+"</span></div>":'';
  return "<div class='pvc'><div class='pvr' style='font-size:.72rem;margin-bottom:4px'><b class='pve'>"+E(V('dispatchBadge'))+"</b><span class='pvm'>"+t+"</span></div><b>"+E(V('dispatchHeadline'))+"</b><div class='pvm' style='font-size:.79rem;margin-top:3px'>"+E(V('dispatchBody'))+"</div>"+ql+"<div class='pvm' style='margin-top:8px;padding-top:6px;border-top:1px solid var(--border);font-size:.72rem'>"+E(V('dispatchFooter'))+"</div></div>";
}
function ren(){
  var m=MI.value,cs=V('svgMark')==='custom',ia=V('canvasArt')==='stump-ascii';
  Q('[data-g]').forEach(function(g){g.classList.toggle('cn-hidden',g.getAttribute('data-g')!==m);});
  Q('[data-cn-mode]').forEach(function(b){b.classList.toggle('on',b.getAttribute('data-cn-mode')===m);});
  Q('[data-cs]').forEach(function(e){e.classList.toggle('cn-hidden',!cs);});
  Q('[data-sp]').forEach(function(e){e.classList.toggle('cn-hidden',cs);});
  Q('[data-ao]').forEach(function(e){e.classList.toggle('cn-hidden',!ia);});
  if(G('cn-sw'))G('cn-sw').textContent=V('svgStrokeWidth');
  if(G('cn-sc'))G('cn-sc').textContent=V('photoScrim');
  var p={};Q('[data-c]').forEach(function(i){var k=i.getAttribute('data-c');p[k]=i.value;B.style.setProperty(k,i.value);var h=R.querySelector('[data-x="'+k+'"]');if(h)h.textContent=i.value;});
  var f=V('font'),tx=V('texture'),g=V('geometry'),tl=V('tileLayout'),pl=V('place');
  var rd=g==='sharp'?'2px':g==='soft'?'14px':g==='hairline'?'0px':g==='offset-print'?'4px':'8px';
  B.style.setProperty('--r',rd);SH.style.maxWidth=sz==='phone'?'360px':'100%';
  B.style.fontFamily=f==='editorial-serif'?'Georgia,serif':f==='field-mono'?'ui-monospace,Menlo,monospace':f==='humanist-round'?'ui-rounded,Trebuchet MS,sans-serif':'system-ui,sans-serif';
  B.style.backgroundImage=tx==='dot-matrix'?'radial-gradient(var(--border) 1.1px,transparent 1.1px)':tx==='topo-contours'?'repeating-radial-gradient(circle at 15% 15%,transparent 0,transparent 18px,var(--border) 19px,transparent 20px)':tx==='scanlines'?'repeating-linear-gradient(0deg,transparent 0,transparent 3px,rgba(0,0,0,.14) 3px,rgba(0,0,0,.14) 4px)':tx==='paper-grain'?'radial-gradient(rgba(128,128,128,.12) 1px,transparent 0)':'none';
  B.style.backgroundSize=(tx==='dot-matrix'||tx==='paper-grain')?'16px 16px':'auto';
  var hr=hero(),gc=tl==='editorial-rows'?'1fr':tl==='compact-dock'?'repeat(3,minmax(0,1fr))':'repeat(2,minmax(0,1fr))',op=g==='offset-print';
  if(pg==='chat')B.innerHTML="<div class='pvc' style='font-size:.82rem'><div><b class='pve'>"+E(L.cu)+"</b> "+E(L.c1)+"</div><div class='pvm'><i>"+E(L.c2)+"</i></div></div>";
  else{
    var ti="<div class='pvt' style='grid-template-columns:"+gc+"'>"+L.tl.map(function(x,i){return "<div class='pvti' style='"+(tl==='featured-first'&&!i?'grid-column:1/-1;border-color:var(--ember);':'')+(op?'border-width:2px;box-shadow:3px 3px 0 var(--border)':'')+"'><b>"+E(x[0])+"</b><small>"+E(x[1])+"</small></div>";}).join('')+"</div>";
    B.innerHTML=pl==='bottom'&&V('homeShow')?"<div class='pvb'>"+ti+"<div style='margin-top:9px'>"+hr+"</div></div>":((pl==='left'||pl==='right')&&sz!=='phone'&&V('homeShow'))?"<div class='pvs'>"+(pl==='left'?hr+ti:ti+hr)+"</div>":hr+ti;
    if(op){var pc=B.querySelector('.pvc');if(pc){pc.style.borderWidth='2px';pc.style.boxShadow='3px 3px 0 var(--border)';}}
  }
  var l1=lum(p['--bg']),l2=lum(p['--text']),r=(Math.max(l1,l2)+.05)/(Math.min(l1,l2)+.05),dr=snap()!==is;
  MT.textContent=L.co+' '+r.toFixed(1)+':1 ('+(r>=7?'AAA':r>=4.5?'AA':L.lo)+') · '+(L.md[m]||m);
  if(PU)PU.textContent=pg==='chat'?'http://stump.local/rrc':'http://stump.local/';
  if(PT)PT.textContent=dr?L.pd:(AP?L.pl:L.ps);
  ST.classList.toggle('dirty',dr);ST.textContent=dr?L.sd:(AP?L.sl:L.ss);
}
Q('[data-p]').forEach(function(b){b.addEventListener('click',function(){var a=PR[b.getAttribute('data-p')];if(a){CK.forEach(function(k,i){var ip=R.querySelector('[data-c="'+k+'"]');if(ip)ip.value=a[i];});ren();}});});
Q('[data-cn-mode]').forEach(function(b){b.addEventListener('click',function(){MI.value=b.getAttribute('data-cn-mode');ren();});});
Q('[data-pg]').forEach(function(b){b.addEventListener('click',function(){pg=b.getAttribute('data-pg');Q('[data-pg]').forEach(function(x){x.classList.toggle('on',x===b);});ren();});});
Q('[data-sz]').forEach(function(b){b.addEventListener('click',function(){sz=b.getAttribute('data-sz');Q('[data-sz]').forEach(function(x){x.classList.toggle('on',x===b);});ren();});});
if(F.elements['kioskShowSchedule'])F.elements['kioskShowSchedule'].addEventListener('change',function(){dke();ren();});
F.addEventListener('input',ren);F.addEventListener('change',ren);
F.addEventListener('submit',function(){Q('[data-g].cn-hidden input,[data-g].cn-hidden textarea,[data-g].cn-hidden select').forEach(function(el){el.disabled=true;});});
if(G('cn-dc'))G('cn-dc').addEventListener('click',function(){F.reset();MI.value=im;setTimeout(function(){dke();ren();},0);});
dke();ren();
})();"""
    )


def _render_panel(lang, hidden):
    e = billboard._esc
    T = lambda k: _stump.t(k, lang) if _stump else k
    st_all = _ensure_state()
    pal, st, hm = st_all["palette"], st_all["style"], dict(st_all["home"])
    if not _applied and lang != "en":
        for fk, tk in _PH:
            if hm.get(fk) == (_stump.t(tk, "en") if _stump else tk):
                hm[fk] = T(tk)
        hm["rawHtml"] = hm.get("rawHtml", "").replace("LOCAL NODE", T("ph_node")).replace("Your Stump's name", T("ph_title")).replace("Short description for visitors", T("ph_tag"))
    cfg = fserv.home_config() if (_applied and fserv.sd_ok) else {"place": hm.get("place", "top"), "height": hm.get("height", 280), "hidden": hm.get("hidden", False)}
    mode = hm.get("mode", "pinned-dispatch")
    fi = lambda l, n, v, tp="text", ex="": "<label class='cf'><span>" + l + "</span><input type='" + tp + "' name='" + n + "' value='" + e(v) + "' " + ex + "></label>"
    ft = lambda l, n, v, r="3": "<label class='cf'><span>" + l + "</span><textarea name='" + n + "' rows='" + r + "'>" + e(v) + "</textarea></label>"
    fs = lambda l, n, cur, op: "<label class='cf'><span>" + l + "</span><select name='" + n + "'>" + "".join("<option value='" + v + "'" + (" selected" if cur == v else "") + ">" + e(lb) + "</option>" for v, lb in op) + "</select></label>"
    fc = lambda l, n, on, ex="": "<label class='ck'" + ex + "><input type='checkbox' name='" + n + "' value='1'" + (" checked" if on else "") + "> " + e(l) + "</label>"

    cols = "".join("<label class='ccol'><input type='color' name='c_" + k[2:] + "' data-c='" + k + "' value='" + e(pal.get(k, "#1b1512")) + "'><span><b>" + e(T(tk)) + "</b><code data-x='" + k + "'>" + e(pal.get(k, "#1b1512")) + "</code></span></label>" for k, tk in (("--bg", "c_bg"), ("--panel", "c_panel"), ("--panel-2", "c_panel2"), ("--border", "c_border"), ("--text", "c_text"), ("--muted", "c_muted"), ("--ember", "c_ember"), ("--ember-bright", "c_bright")))
    prs = "".join("<button type='button' class='cb' data-p='" + p + "'>" + l + "</button>" for p, l in (("canopy", "Forest"), ("birch", "Birch"), ("brass", "Brass"), ("telegraph", "Telegraph"), ("chalk", "Chalk"), ("amber", "Amber"), ("phosphor", "Phosphor"), ("paper", "Paper")))
    mode_list = (("pinned-dispatch", T("m_dispatch")), ("svg-emblem", T("m_svg")), ("photo-banner", T("m_photo")), ("live-pulse", T("m_pulse")), ("venue-kiosk", T("m_kiosk")), ("generative-canvas", T("m_canvas")), ("raw-html", T("m_raw")))
    mds = "".join("<button type='button' class='cb" + (" on" if mode == m else "") + "' data-cn-mode='" + m + "'>" + e(lb) + "</button>" for m, lb in mode_list)

    js_tr = {
        "co": T("pv_contrast"), "lo": T("pv_low"), "pl": T("pv_live"), "pd": T("pv_draft"), "ps": T("pv_standby"),
        "sl": T("st_live"), "sd": T("st_dirty"), "ss": T("st_standby"), "dl": T("pv_def_logo"),
        "cu": T("pv_chat_u"), "c1": T("pv_chat_1"), "c2": T("pv_chat_2"),
        "tl": [[T("pv_t_chat"), T("pv_s_chat")], [T("pv_t_board"), T("pv_s_board")], [T("pv_t_files"), T("pv_s_files")], [T("pv_t_tools"), T("pv_s_tools")]],
        "kh": T("k_hidden"), "ke": T("k_empty"), "knl": T("k_new_l"), "knd": T("k_new_d"), "knm": T("k_new_m"),
        "hc": T("hc_chat"), "hb": T("hc_board"), "hw": T("hc_welcome"), "hp": T("hc_prompt"), "lc": T("hc_local"),
        "ca": T("oc_ascii"), "ct": T("oc_topo"), "cs": T("oc_scope"),
        "sp": {"calm": T("os_calm"), "medium": T("os_med"), "lively": T("os_live")},
        "dn": {"fine": T("od_fine"), "balanced": T("od_bal"), "bold": T("od_bold")},
        "pf": {"natural": T("op_nat"), "duotone": T("op_duo"), "monochrome": T("op_mono"), "warm-film": T("op_film")},
        "md": dict(mode_list),
    }

    return (
        "<style>" + _admin_css() + "</style><div class='cn-admin' id='cn-studio'>"
        "<div class='cc'><div class='ch'><span class='ct'>" + e(T("pv_title")) + "</span>"
        "<div style='display:flex;align-items:center;gap:6px;flex-wrap:wrap'><span class='cm' id='cn-mt'>" + e(T("pv_contrast")) + " --</span>"
        "<div class='csg'><button type='button' class='on' data-pg='home'>" + e(T("pv_home")) + "</button><button type='button' data-pg='chat'>" + e(T("pv_chat")) + "</button></div>"
        "<div class='csg'><button type='button' class='on' data-sz='wide'>" + e(T("pv_desktop")) + "</button><button type='button' data-sz='phone'>" + e(T("pv_phone")) + "</button></div></div></div>"
        "<div class='cps' id='cn-sh'><div class='cpb'><span id='cn-pu'>http://stump.local/</span><span id='cn-pt'>" + e(T("pv_live" if _applied else "pv_standby")) + "</span></div><div class='cpv' id='cn-pv-body'></div></div></div>"

        "<form method='POST' action='/admin/panel' id='cn-form' autocomplete='off' style='display:flex;flex-direction:column;gap:11px;margin:0'>"
        + hidden + "<input type='hidden' name='canopy_action' value='apply_all'><input type='hidden' name='homeMode' id='cn-mi' value='" + e(mode) + "'>"
        "<div class='cc'><div class='ch'><span class='ct'>" + e(T("s1_title")) + "</span><span class='cm'>themes.json</span></div><div class='cp'>" + prs + "</div><div class='cgrid'>" + cols + "</div></div>"
        "<div class='cc'><div class='ch'><span class='ct'>" + e(T("s2_title")) + "</span><span class='cm'>theme.CSS</span></div><div class='cg2'>"
        + fs(e(T("l_font")), "font", st.get("font", "system-sans"), (("system-sans", T("o_f_sans")), ("editorial-serif", T("o_f_serif")), ("field-mono", T("o_f_mono")), ("humanist-round", T("o_f_round")), ("poster-condensed", T("o_f_poster"))))
        + fs(e(T("l_tex")), "texture", st.get("texture", "none"), (("none", T("o_t_none")), ("paper-grain", T("o_t_paper")), ("dot-matrix", T("o_t_dots")), ("topo-contours", T("o_t_topo")), ("scanlines", T("o_t_scan")), ("radial-glow", T("o_t_glow"))))
        + fs(e(T("l_geo")), "geometry", st.get("geometry", "balanced"), (("sharp", T("o_g_sharp")), ("balanced", T("o_g_bal")), ("soft", T("o_g_soft")), ("offset-print", T("o_g_print")), ("hairline", T("o_g_hair"))))
        + fs(e(T("l_tiles")), "tileLayout", st.get("tileLayout", "grid-2"), (("grid-2", T("o_l_grid2")), ("editorial-rows", T("o_l_rows")), ("compact-dock", T("o_l_dock")), ("featured-first", T("o_l_feat"))))
        + "</div>" + fc(T("l_firefly"), "showFirefly", st.get("showFirefly", True)) + "</div>"

        "<div class='cc'><div class='ch'><span class='ct'>" + e(T("s3_title")) + "</span><span class='cm'>/sd/home/home.html</span></div><div class='cp'>" + mds + "</div>"
        "<div class='cg2'>" + fi(e(T("l_title")), "nodeTitle", hm.get("nodeTitle", "")) + fi(e(T("l_tag")), "tagline", hm.get("tagline", "")) + "</div>"

        "<div data-g='pinned-dispatch'><div class='cg2'>" + fi(e(T("l_badge")), "dispatchBadge", hm.get("dispatchBadge", "")) + fi(e(T("l_footer")), "dispatchFooter", hm.get("dispatchFooter", "")) + "</div>"
        + fi(e(T("l_head")), "dispatchHeadline", hm.get("dispatchHeadline", "")) + ft(e(T("l_body")), "dispatchBody", hm.get("dispatchBody", "")) + fc(T("l_qlinks"), "dispatchShowQuickLinks", hm.get("dispatchShowQuickLinks", True)) + "</div>"

        "<div data-g='svg-emblem'><div class='cg2'>"
        + fs(e(T("l_mark")), "svgMark", hm.get("svgMark", "tree-rings"), (("tree-rings", T("om_rings")), ("radio-beacon", T("om_beacon")), ("shelter-peak", T("om_peak")), ("lantern-crest", T("om_lantern")), ("compass-rose", T("om_compass")), ("signal-wave", T("om_wave")), ("botanical-leaf", T("om_leaf")), ("custom", T("om_custom"))))
        + fs(e(T("l_frame")), "svgFrame", hm.get("svgFrame", "circle-seal"), (("circle-seal", T("of_seal")), ("arch-stamp", T("of_arch")), ("shield", T("of_shield")), ("none", T("of_none"))))
        + "</div><div data-sp='1'>" + fi(e(T("l_stroke")) + " (<b id='cn-sw'>" + str(hm.get("svgStrokeWidth", 2)) + "</b>px)", "svgStrokeWidth", str(hm.get("svgStrokeWidth", 2)), "range", "min='1.2' max='3.5' step='0.2'")
        + "<div class='cks'>" + fc(T("l_duo"), "svgDuotone", hm.get("svgDuotone", True)) + fc(T("l_ring"), "svgAmbientRing", hm.get("svgAmbientRing", True)) + "</div></div>"
        "<div data-cs='1'>" + ft(e(T("l_csvg")), "svgCustomCode", hm.get("svgCustomCode", ""), "4") + "</div></div>"

        "<div data-g='photo-banner'><div class='cg2'>" + fi(e(T("l_fname")), "photoFilename", hm.get("photoFilename", "banner.png")) + fi(e(T("l_cap")), "photoCaption", hm.get("photoCaption", ""))
        + fs(e(T("l_grade")), "photoFilter", hm.get("photoFilter", "duotone"), (("natural", T("op_nat")), ("duotone", T("op_duo")), ("monochrome", T("op_mono")), ("warm-film", T("op_film"))))
        + fs(e(T("l_bh")), "photoAspect", hm.get("photoAspect", "wide"), (("compact", T("oa_comp")), ("wide", T("oa_wide")), ("classic", T("oa_post"))))
        + "</div>" + fi(e(T("l_scrim")) + " (<b id='cn-sc'>" + str(hm.get("photoScrim", 68)) + "</b>%)", "photoScrim", str(hm.get("photoScrim", 68)), "range", "min='30' max='90' step='2'") + "</div>"

        "<div data-g='live-pulse'><div class='cg2'>" + fi(e(T("l_pboard")), "pulsePinnedNotice", hm.get("pulsePinnedNotice", "")) + fi(e(T("l_proom")), "pulseActiveRoom", hm.get("pulseActiveRoom", "")) + "</div>"
        + fi(e(T("l_prompt")), "pulsePrompt", hm.get("pulsePrompt", "")) + "<div class='cks'>" + fc(T("l_clock"), "pulseShowClock", hm.get("pulseShowClock", True)) + fc(T("l_greet"), "pulseShowGreeting", hm.get("pulseShowGreeting", True)) + "</div></div>"

        "<div data-g='venue-kiosk'><div class='cg2'>" + fi(e(T("l_khead")), "kioskHeading", hm.get("kioskHeading", "")) + fi(e(T("l_khours")), "kioskHours", hm.get("kioskHours", "")) + "</div>"
        "<div class='csub'><div class='ch' style='margin:0'>" + fc(T("l_ksched"), "kioskShowSchedule", hm.get("kioskShowSchedule", True), " style='margin:0;font-weight:600'")
        + "<button type='button' class='cb' id='cn-add-krow'>" + e(T("btn_add_row")) + "</button></div><div id='cn-kiosk-list'></div><textarea name='kioskRows' id='cn-kr' class='cn-hidden'>" + e(hm.get("kioskRows", "")) + "</textarea></div>"
        + fi(e(T("l_knote")), "kioskNote", hm.get("kioskNote", "")) + "</div>"

        "<div data-g='generative-canvas'><div class='cg2'>"
        + fs(e(T("l_cart")), "canvasArt", hm.get("canvasArt", "stump-ascii"), (("stump-ascii", T("oc_ascii")), ("topo-drift", T("oc_topo")), ("signal-scope", T("oc_scope"))))
        + fi(e(T("l_cword")), "canvasWord", hm.get("canvasWord", "STUMP"), "text", "maxlength='12'")
        + fs(e(T("l_cspeed")), "canvasSpeed", hm.get("canvasSpeed", "medium"), (("calm", T("os_calm")), ("medium", T("os_med")), ("lively", T("os_live"))))
        + fs(e(T("l_cdens")), "canvasDensity", hm.get("canvasDensity", "balanced"), (("fine", T("od_fine")), ("balanced", T("od_bal")), ("bold", T("od_bold"))))
        + "</div><div data-ao='1'>" + fs(e(T("l_cgly")), "canvasCharset", hm.get("canvasCharset", "word-spark"), (("word-spark", T("og_spark")), ("matrix-blocks", T("og_block")), ("minimal-dots", T("og_dots"))))
        + "</div><div class='cks'>" + fc(T("l_cglow"), "canvasGlow", hm.get("canvasGlow", True)) + fc(T("l_cint"), "canvasInteractive", hm.get("canvasInteractive", True)) + "</div></div>"

        "<div data-g='raw-html'>" + ft(e(T("l_raw")), "rawHtml", hm.get("rawHtml", ""), "5") + "</div>"

        "<div class='cg2' style='margin-top:9px;padding-top:9px;border-top:1px solid var(--line)'>"
        + fs(e(T("l_place")), "place", cfg.get("place", "top"), (("top", T("pl_top")), ("bottom", T("pl_bot")), ("left", T("pl_left")), ("right", T("pl_right"))))
        + fi(e(T("l_fh")), "height", str(cfg.get("height", 280)), "number", "min='80' max='1200'")
        + "</div>" + fc(T("l_hshow"), "homeShow", not cfg.get("hidden")) + "</div>"

        "<div class='cst' id='cn-st'>" + e(T("st_live" if _applied else "st_standby")) + "</div>"
        "<div class='cact'><button type='submit'>" + e(T("btn_apply")) + "</button><button type='button' class='csec' id='cn-dc'>" + e(T("btn_discard")) + "</button></div></form>"
        "<form method='POST' action='/admin/panel' autocomplete='off' style='margin:0'>" + hidden + "<input type='hidden' name='canopy_action' value='reset'><button type='submit' class='csec'>" + e(T("btn_reset")) + "</button></form>"
        "</div><script>" + _admin_js(js_tr, _applied) + "</script>"
    )


def _handle_panel(fields, lang):
    global _applied
    act = fields.get("canopy_action", "")
    if act == "reset":
        _reset_all()
        return _stump.t("reset_done", lang)
    if act != "apply_all":
        return ""
    st_all = _ensure_state()
    _backup_once()
    bad, seen = False, set()
    pal = st_all["palette"]
    for k in theme.COLOR_VARS:
        raw = fields.get("c_" + k[2:])
        if raw:
            if theme._ok_colour(raw):
                pal[k] = raw
                seen.add(k)
            else:
                bad = True
    if seen:
        bg, tx, bd, em = pal.get("--bg", "#101815"), pal.get("--text", "#e6efe9"), pal.get("--border", "#2c4239"), pal.get("--ember", "#6ee7a8")
        br, bg_, bb = _rgb(bg)
        lt = (br * 299 + bg_ * 587 + bb * 114) > 140000
        for sk, sv in (("--line", _mix(bg, bd, 0.55)), ("--dim", _mix(bg, tx, 0.52 if lt else 0.48)), ("--action", _mix(tx, em, 0.3)), ("--dm", "#6b3a7c" if lt else "#9ec8e8"), ("--dm-nick", "#4f275d" if lt else "#bfe0f7"), ("--err", "#b42318" if lt else "#f07b6e")):
            if sk not in seen:
                pal[sk] = sv
    for sk in ("font", "texture", "geometry", "tileLayout"):
        if fields.get(sk):
            st_all["style"][sk] = fields[sk]
    st_all["style"]["showFirefly"] = fields.get("showFirefly") == "1"
    hm = st_all["home"]
    if fields.get("homeMode"):
        hm["mode"] = fields["homeMode"]
    for fk, lim in (("nodeTitle", 80), ("tagline", 160), ("dispatchBadge", 80), ("dispatchHeadline", 140), ("dispatchBody", 600), ("dispatchFooter", 160), ("svgMark", 30), ("svgFrame", 30), ("svgCustomCode", 1800), ("photoFilename", 64), ("photoCaption", 120), ("photoFilter", 20), ("photoAspect", 20), ("pulsePinnedNotice", 220), ("pulseActiveRoom", 120), ("pulsePrompt", 220), ("kioskHeading", 120), ("kioskHours", 120), ("kioskRows", 900), ("kioskNote", 160), ("canvasArt", 24), ("canvasWord", 16), ("canvasSpeed", 16), ("canvasDensity", 16), ("canvasCharset", 24), ("rawHtml", 6000)):
        if fk in fields:
            hm[fk] = fields[fk][:lim]
    if "svgStrokeWidth" in fields:
        try:
            hm["svgStrokeWidth"] = max(1.0, min(4.0, float(fields["svgStrokeWidth"])))
        except ValueError:
            hm["svgStrokeWidth"] = 2.0
    if "photoScrim" in fields:
        try:
            hm["photoScrim"] = max(30, min(90, int(fields["photoScrim"])))
        except ValueError:
            hm["photoScrim"] = 68
    for bk in _MB.get(hm.get("mode"), ()):
        hm[bk] = fields.get(bk) == "1"
    pl = fields.get("place", hm.get("place", "top"))
    hm["place"] = pl if pl in fserv.HOME_PLACES else "top"
    try:
        hm["height"] = max(80, min(1200, int(fields.get("height", str(hm.get("height", 280))))))
    except ValueError:
        hm["height"] = 280
    hm["hidden"] = fields.get("homeShow") != "1"
    _applied = True
    _save()
    _apply(True)
    err = _write_home(_compose_home_html(hm, pal, lang), hm["place"], hm["height"], hm["hidden"])
    if err in ("no_sd", "too_big"):
        return _stump.t(err, lang)
    return _stump.t("invalid_color" if bad else "saved_theme", lang)


def _pulse_json(req):
    lang = getattr(req, "lang", "en") if req else "en"
    T = lambda k: _stump.t(k, lang) if _stump else k
    st_all = _ensure_state()
    bd = T("pulse_empty")
    try:
        if hasattr(billboard, "search_entries"):
            e = billboard.search_entries(limit=1)
            if e and isinstance(e[0], dict):
                bd = e[0].get("title") or bd
        elif hasattr(billboard, "_read_entries"):
            e = billboard._read_entries()
            if e:
                bd = e[0][1]
    except Exception:
        pass
    return 200, json.dumps({"node": st_all["home"].get("nodeTitle", T("ph_title")), "board": bd, "room": T("pulse_room"), "theme": theme.site_theme()}), "application/json"


def setup(stump):
    global _stump, _applied
    _stump = stump
    _applied = _load()
    if _applied:
        _apply(False)
    stump.admin_panel({"en": "Canopy Look Studio", "fr": "Atelier Canopy", "es": "Estudio Canopy"}, _render_panel, _handle_panel)
    stump.page("pulse.json", _pulse_json, raw=True)
    stump.log("loaded canopy (%s)" % ("active" if _applied else "standby"))
