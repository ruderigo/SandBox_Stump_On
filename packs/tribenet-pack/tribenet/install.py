# TribeNet: several Stumps, one tribe. Design: Rodrigo (16 Dec 2026, 1 Jan
# 2027).
#
#   /admin → TribeNet   make the tribe or link this Stump to one, name the
#                       gatekeepers, choose what is behind the gate, the lobby
#   /p/tribenet/        a gatekeeper's page: who is in the lobby, the codes
#                       out, the members
#   /letin bob 6h       the same, in the chat and over LoRa
#   /putout bob
#   /enter K7Q2-9F3M    what the code's owner types (or taps)
#   /gate               who the gatekeepers are
#
# Who sees what is the core's (frontier.py); who is who, gate.py's; what the
# Stumps of a tribe tell each other, tribe.py's.

import frontier
import i18n
import rrc

from . import gate, tribe

VERSION = "0.2"
STUMP_API = 7

ABOUT = {
    "title": "TribeNet",
    "what": {"fr": "Fait d'une Bûche celle d'une tribu : une entrée, des passeurs, des codes pour entrer.",
             "en": "Makes a Stump a tribe's: a lobby, gatekeepers, codes to come in.",
             "es": "Hace de un Tronco el de una tribu: un vestíbulo, guardianes, códigos para entrar."},
    "license": {"fr": "Code : MIT, par Claude.", "en": "Code: MIT, by Claude.", "es": "Código: MIT, de Claude."},
    "use": {"fr": "Dans /admin, section TribeNet.", "en": "In /admin, under TribeNet.", "es": "En /admin, sección TribeNet."},
}

TRIES = 10                   # wrong codes in TRIES_S, from one person
TRIES_S = 600
TIMES = ("30m", "6h", "1d", "3d", "7d")
NAME_MAX = 24

_api = []


def setup(stump):
    _api[:] = [stump]
    gate.load()
    stump.frontier(gate.Keeper())
    h = lambda k: (lambda lang: stump.t(k, lang))
    stump.command("enter", _enter, help=h("help_enter"), trigger=False, mesh_lines=3)
    stump.command("gate", _gate, help=h("help_gate"), trigger=False, mesh_lines=3)
    stump.command("letin", _letin, trigger=False, mesh_lines=3)
    stump.command("putout", _putout, trigger=False, mesh_lines=3)
    stump.page("", _page, nav=h("card"), sub=h("card_sub"))
    stump.admin_panel("TribeNet", _panel, _panel_post)
    stump.every(60, gate.tick)
    stump.every(2, tribe.tick)
    stump.auto_open(lambda room: room != rrc.CHAIN_ROOM or not frontier.on())


def _t(key, lang, **kw):
    return _api[0].t(key, lang, **kw)


def esc(s):
    return _api[0].esc(str(s))


def _for(seconds, lang):
    """"6 h", "3 days": a time left, rounded up."""
    m = int((seconds + 59) // 60)
    if m < 120:
        return _t("t_min", lang, n=m)
    if m < 2880:
        return _t("t_h", lang, n=(m + 59) // 60)
    return _t("t_d", lang, n=(m + 1439) // 1440)


# -- in the chat ---------------------------------------------------------------------

def _off(ctx):
    return None if frontier.on() else ["⊘ " + _t("no_tribe", ctx.lang)]


def _find(tok):
    """A person by name: (client id, None), here now; (None, key), a member who
    isn't; or (None, None)."""
    low = str(tok or "").lstrip("~@").strip().lower()
    cid = rrc.find_client_by_nick(low) if low else None
    if cid is not None and (not str(cid).startswith("@") or frontier.far_stump(cid)) and not rrc.is_stump(cid):
        return cid, None
    for k in list(gate.load()["m"]):
        if gate.entry(k) and gate.name(k).lower() == low:
            return None, k
    return None, None


def let_in(cid, by, seconds, lang):
    """A gatekeeper lets someone in: the line to answer with."""
    import mods
    nick = rrc.nick_of(cid) or "?"
    if frontier.inside(cid):
        return _t("is_in", lang, who=nick)
    if frontier.far_stump(cid):
        # At another Stump of the tribe: it's made there, where they are.
        return ("✓ " + _t("sent", lang, who=nick, time=_for(seconds, lang)) if frontier.event("let", cid, by, seconds)
                else "✗ " + _t("cant_code", lang, who=nick))
    if mods.total(cid):
        return "✗ " + _t("is_banned", lang, who=nick)
    code = gate.make(cid, by, seconds)
    if code is None:
        return "✗ " + _t("cant_code", lang, who=nick)
    send_code(cid, gate.load()["c"][gate.keys(cid)[0]])
    return "✓ " + _t("sent", lang, who=nick, time=_for(seconds, lang))


def send_code(cid, c):
    """Its code to the person it's for, by private message, from the gatekeeper.
    (Nobody else can use it, so it needs no seal.)"""
    lang = i18n.get_lang(cid)
    rrc.send_dm(c["by"], None, _t("code_dm", lang, code=c["code"], time=_for(gate.left(c), lang)), cid=cid)


def _letin(ctx, arg):
    no = _off(ctx)
    if no:
        return no
    if not frontier.gatekeeper(ctx.client_id):
        return ["⊘ " + _t("not_yours", ctx.lang)]
    bits = arg.split()
    secs = gate.parse_time(bits[1] if len(bits) > 1 else "")
    if not bits or len(bits) > 2 or secs is None:
        return [_t("use_letin", ctx.lang)]
    cid, key = _find(bits[0])
    if cid is None:
        return [_t("is_in", ctx.lang, who=gate.name(key)) if key else rrc.no_such(bits[0])]
    return [let_in(cid, ctx.nick, secs, ctx.lang)]


def put_out(key, who, lang):
    if not gate.may_put_out(key):
        return "✗ " + _t("cant_put_out", lang, who=who)
    had_code = gate.entry(key) is None
    if not gate.put_out(key):
        return _t("not_in", lang, who=who)
    return "✓ " + _t("cancelled" if had_code else "is_out", lang, who=who)


def _putout(ctx, arg):
    no = _off(ctx)
    if no:
        return no
    if not frontier.gatekeeper(ctx.client_id):
        return ["⊘ " + _t("not_yours", ctx.lang)]
    if not arg or " " in arg:
        return [_t("use_putout", ctx.lang)]
    cid, key = _find(arg)
    if cid is None and key is None:
        return [rrc.no_such(arg)]
    if key is None:
        ks = gate.keys(cid)
        key = next((k for k in ks if gate.entry(k)), ks[0] if ks else None)
    return [put_out(key, arg.lstrip("~@"), ctx.lang)] if key else [rrc.no_such(arg)]


def _enter(ctx, arg):
    import guard
    no = _off(ctx)
    if no:
        return no
    cid = ctx.client_id
    if frontier.inside(cid):
        return [_t("you_are_in", ctx.lang)]
    if frontier.shut(cid):
        return [frontier.shut_text(ctx.lang)]
    if not arg:
        return [_t("use_enter", ctx.lang)]
    if not guard.window("enter", cid, TRIES, TRIES_S):
        return [rrc.tok_rate(_t("too_many", ctx.lang))]
    what, c = gate.use(cid, arg)
    if what == "in":
        u = rrc._users.get(cid)
        return ["✓ " + _t("welcome", ctx.lang, name=_name())] + (
            [rrc.moved(u["room"])] if ctx.is_mesh and u else [])
    if what == "profile":
        return [_t("need_profile", ctx.lang)]
    return ["✗ " + _t("full" if what == "full" else "bad_code", ctx.lang)]


def _gate(ctx, arg):
    no = _off(ctx)
    if no:
        return no
    who = ", ".join(n + (" 🌙" if away else "") for n, _, away in frontier.gatekeepers())
    out = [_t("keepers_are", ctx.lang, who=who or "-")]
    if frontier.gatekeeper(ctx.client_id):
        out.append(_t("use_letin", ctx.lang))
        out.append(_t("use_putout", ctx.lang))
    return out


def _name():
    return frontier.settings().get("name") or (rrc.NODE or {}).get("name") or "Stump"


# -- a gatekeeper's page ----------------------------------------------------------------

_secret = []


def _ref(key):
    """How the page names someone in its forms: a guest's id is what their
    browser proves itself with, so it's never shown, not even to a gatekeeper."""
    import os
    try:
        import hashlib
    except ImportError:
        import uhashlib as hashlib
    if not _secret:
        _secret.append(os.urandom(16))
    return "".join("%02x" % b for b in hashlib.sha256(_secret[0] + str(key).encode()).digest()[:12])


def _by_ref(ref, among):
    for k in among:
        if _ref(k) == ref:
            return k
    return None


def _btn(do, key, label, more=""):
    return ("<form method='POST' action='/p/tribenet/' class='row'><input type='hidden' name='do' value='" + do
            + "'><input type='hidden' name='who' value='" + _ref(key) + "'>" + more
            + "<button type='submit'>" + label + "</button></form>")


def _times(lang):
    return ("<select name='time' aria-label='" + esc(_t("for_how_long", lang)) + "'>"
            + "".join("<option value='" + t + "'" + (" selected" if t == "1d" else "") + ">"
                      + esc(_for(gate.parse_time(t), lang)) + "</option>" for t in TIMES) + "</select> ")


def _page(req):
    lang = req.lang
    if not frontier.gatekeeper(req.client_id):
        return 404, i18n.t("feature_off", lang), "text/plain"
    note = ""
    if req.method == "POST":
        f = req.form
        do, who = f.get("do"), f.get("who") or ""
        if do == "let":
            who = _by_ref(who, [c for c, _ in _in_lobby()])
            secs = gate.parse_time(f.get("time"))
            if who and secs:
                note = let_in(who, rrc.get_user(req.client_id)["nick"], secs, lang)
        elif do == "out":
            who = _by_ref(who, list(gate.load()["m"]) + list(gate.codes()))
        if do == "out" and who:
            c = gate.load()["c"].get(who)
            note = put_out(who, c["n"] if c and not gate.entry(who) else gate.name(who), lang)
    out = ["<h1>" + esc(_t("page_title", lang, name=_name())) + "</h1>"]
    if note:
        out.append("<p role='status'><b>" + esc(note) + "</b></p>")
    codes = gate.codes()
    out.append("<h2>" + esc(_t("in_lobby", lang)) + "</h2><div class='panel'>")
    n = 0
    for cid, u in _in_lobby():
        n += 1
        ks = gate.keys(cid)
        kind = "k_app" if ks and ks[0][:2] == "h:" else "k_profile" if ks and ks[0][:2] == "p:" else "k_guest"
        out.append("<p><b>" + esc(u["nick"]) + "</b> <small>" + esc(_t(kind, lang))
                   + (" 🌙" if (u.get("away") if "away" in u else rrc.is_away(cid)) else "") + "</small></p>")
        out.append(_btn("let", cid, esc(_t("do_let", lang)), _times(lang)))
    out.append(("" if n else "<p class='sub'>" + esc(_t("nobody", lang)) + "</p>") + "</div>")
    if codes:
        out.append("<h2>" + esc(_t("codes_out", lang)) + "</h2><div class='panel'>")
        for k, c in sorted(codes.items(), key=lambda kv: kv[1]["n"].lower()):
            out.append("<p><b>" + esc(c["n"]) + "</b> <small>" + esc(
                _t("code_line", lang, time=_for(gate.left(c), lang), by=c["by"])
                + (" · " + _t("code_used", lang) if c.get("used") else "")) + "</small></p>"
                + _btn("out", k, esc(_t("do_cancel", lang))))
        out.append("</div>")
    out.append("<h2>" + esc(_t("members", lang)) + "</h2><div class='panel'>" + _members(
        lang, lambda k: _btn("out", k, esc(_t("do_out", lang))) if gate.may_put_out(k) else "") + "</div>")
    return "".join(out)


def _in_lobby():
    """[(client id, who they are)]: those waiting, here and at the tribe's
    other Stumps, by name."""
    lob = frontier.lobbies()
    out = [(c, u) for c, u in rrc._users.items() if not rrc.same_web(c) and c not in rrc._hidden]
    out += [(c, u) for c, u in rrc._reachable.items() if frontier.far_stump(c) and not u.get("gone")]
    return sorted(((c, u) for c, u in out if u.get("room") in lob and not frontier.inside(c)), key=lambda x: x[1]["nick"].lower())


def _members(lang, tail):
    rows = []
    for k in sorted((k for k in gate.load()["m"] if gate.entry(k)), key=lambda k: gate.name(k).lower()):
        e = gate.entry(k)
        what = " · ".join(_t(w, lang) for w, f in (("is_admin", "a"), ("is_keeper", "g")) if e.get(f))
        rows.append("<p><b>" + esc(gate.name(k)) + "</b> <small>" + esc(
            what or _t("let_by", lang, by=e.get("by") or "?")) + "</small></p>" + tail(k))
    return "".join(rows) or "<p class='sub'>" + esc(_t("no_members", lang)) + "</p>"


# -- /admin ------------------------------------------------------------------------------

def _modules():
    """[(module, its name)]: the core's, then the packs with pages or words."""
    import plugins
    me = _api[0].name
    return [(m, None) for m in frontier.MODULES] + [
        (p["name"], plugins._panel_title(p["name"])) for p in plugins.status()
        if p["state"] == "on" and (p["pages"] or p["commands"]) and p["name"] not in ("stumpid", "fservbot", me)]


def _open_to(m):
    import features
    return "off" if m in features.ALL and not features.enabled(m) else frontier.open_to(m)


def _f(hidden, do, body, button, confirm=""):
    return ("<form method='POST' action='/admin/panel' class='post-form setup' autocomplete='off'>" + hidden
            + "<input type='hidden' name='do' value='" + do + "'>" + body + confirm
            + "<button type='submit'>" + button + "</button></form>")


def _panel(lang, hidden):
    T = lambda k, **kw: esc(_t(k, lang, **kw))
    if not frontier.on():
        return ("<p class='sub'>" + T("intro") + "</p><p class='sub'>" + T("intro_stumps") + "</p>"
                + _f(hidden, "make", "<label>" + T("tribe_name") + "<br><input name='name' required maxlength='"
                     + str(NAME_MAX) + "' value='" + esc((rrc.NODE or {}).get("name") or "") + "'></label>", T("make"))
                + _link_part(T, hidden))
    s, b = frontier.settings(), frontier.lobby()
    me = frontier.who()
    out = ["<p><b>" + esc(s.get("name") or "") + "</b></p><p class='sub'>" + (
        T("me_in", who=rrc.nick_of(me) or "?") if me and frontier.inside(me) else T("me_out")) + "</p>"]
    # The Stumps
    rows = ["<p><b>" + esc((rrc.NODE or {}).get("name") or "?") + "</b> <small>" + T("this_one") + "</small></p>"]
    for x in tribe.stumps():
        rows.append("<p><b>" + esc(x["name"]) + "</b> <small>" + (T("linked") if x["here"] else T("not_heard")) + "</small></p>")
    out.append("<h3>" + T("stumps") + "</h3>" + "".join(rows))
    for code, left in tribe.codes():
        out.append("<p>" + T("code_shown") + "<br><b style='font-size:1.3em;letter-spacing:.05em'>" + esc(code) + "</b><br><small>"
                   + T("left", time=_for(left, lang)) + "</small></p>")
    out.append(_f(hidden, "newcode", "<label>" + T("link_for") + "<br><select name='min'>" + "".join(
        "<option value='%d'>%s</option>" % (m, esc(_for(m * 60, lang))) for m in tribe.MINUTES) + "</select></label>", T("newcode")))
    # Gatekeepers
    rows = []
    for k in sorted((k for k, e in gate.load()["m"].items() if e.get("g") and gate.entry(k)),
                    key=lambda k: gate.name(k).lower()):
        rows.append(_f(hidden, "unkeeper", "<input type='hidden' name='who' value='" + esc(k) + "'><b>"
                       + esc(gate.name(k)) + "</b> ", T("remove")))
    out.append("<h3>" + T("keepers") + "</h3><p class='sub'>" + T("keepers_note") + "</p>" + "".join(rows)
               + _f(hidden, "keeper", "<label>" + T("keeper_add") + "<br><input name='who' required maxlength='24' "
                    "autocapitalize='none' spellcheck='false'></label>", T("add")))
    # What's behind the gate
    sel = []
    for m, title in _modules():
        now = _open_to(m)
        sel.append("<label>" + (esc(title) if title else T("m_" + m)) + "<br><select name='m_" + esc(m) + "'>"
                   + "".join("<option value='" + o + "'" + (" selected" if o == now else "") + ">" + T("to_" + o) + "</option>"
                             for o in frontier.OPEN_TO) + "</select></label>")
    out.append("<h3>" + T("behind") + "</h3><p class='sub'>" + T("behind_note") + "</p>"
               + _f(hidden, "modules", "".join(sel), T("save")))
    if frontier.open_to("tools") != "all":
        out.append("<p class='sub'>⚠ " + T("tools_warning") + "</p>")
    # The lobby
    reach = "two" if b.get("two") else "both" if b.get("wifi") and b.get("lora") else "lora" if b.get("lora") else "wifi"
    if not b.get("on"):
        reach = "off"
    out.append("<h3>" + T("lobby") + "</h3>" + _f(
        hidden, "lobby", "<label>" + T("lobby_name") + "<br><input name='room' required maxlength='16' value='"
        + esc(b["room"]) + "'></label>" + "".join(
            "<label class='opt'><input type='radio' name='reach' value='" + r + "'" + (" checked" if r == reach else "")
            + "> " + T("reach_" + r) + "</label>" for r in ("both", "wifi", "lora", "two", "off")), T("save")))
    # The members
    out.append("<details class='inner'><summary>" + T("members") + "</summary>" + _members(
        lang, lambda k: _f(hidden, "out", "<input type='hidden' name='who' value='" + esc(k) + "'>", T("do_out"))) + "</details>")
    out.append("<details class='inner'><summary>" + T("leave") + "</summary><p class='sub'>" + T("leave_note") + "</p>"
               + _f(hidden, "leave", "", T("leave"), "<label class='opt'><input type='checkbox' name='sure' value='1' required> "
                    + T("leave_sure") + "</label>") + "</details>")
    return "".join(out)


def _link_part(T, hidden):
    now = tribe.linking()
    return ("<h3>" + T("link") + "</h3><p class='sub'>" + T("link_note") + "</p>"
            + ("<p role='status'><b>" + T("link_" + now) + "</b></p>" if now else "")
            + _f(hidden, "link", "<label>" + T("link_code") + "<br><input name='code' required maxlength='20' autocomplete='off' "
                 "autocapitalize='characters' spellcheck='false' placeholder='XXXX-XXXX-XXXX'></label>", T("link")))


def linked(secret, me, h):
    """Another Stump of the tribe said yes: this one is the tribe's from now on.
    Its own ops, bans and rooms' levels don't come with it; its profiles do."""
    import mods
    for k in ("roles", "bans", "mutes"):
        mods._load()[k] = {}
    mods._load()["t"] = []
    sid, tiers = tribe._tiers()
    for room in list(tiers):
        sid.set_room_tier(room, "open")
    gate.forget()
    tribe.reset()
    gate.load()["k"] = secret
    if me:
        gate.admit(me, gate.name(me), admin=True)
    if not frontier.put({"by": _api[0].name, "name": "", "mods": {},
                         "lobby": {"on": True, "room": _free_room(frontier.LOBBY), "wifi": True, "lora": True, "two": False}}):
        gate.forget()
        return False
    _no_wifi_room()
    mods._save()
    gate.load()["st"] = {h: ""}
    # The tribe's settings win over these, whatever they are.
    gate.load()["v"] = {"s": [0, "", tribe._sum(tribe._canon(tribe._facts()["s"]), 4)]}
    gate.save()
    print("[tribenet] linked to a tribe")
    tribe.hello(h)
    return True


def _no_wifi_room():
    """#wifi-mesh is for Stumps that aren't one: a tribe's rooms are all shared."""
    if not rrc.IN_CHAIN[0] and rrc.room_exists(rrc.CHAIN_ROOM):
        for c, u in rrc._users.items():
            if u["room"] == rrc.CHAIN_ROOM:
                u["room"] = rrc.DEFAULT_ROOM
        rrc._rooms.pop(rrc.CHAIN_ROOM, None)


def features_from(mods_):
    """What the tribe switched off, or on again, on this Stump as on all."""
    import features
    import settings
    feats = [x for x in features.ALL if features.enabled(x)]
    new = [x for x in features.ALL if (x in feats and mods_.get(x) != "off") or (x not in feats and mods_.get(x) in ("tribe", "all"))]
    if new != feats:
        settings.apply({"FEATURES": new})


def _me():
    """The admin, as a person: the profile of the browser they're in, or None."""
    me = frontier.who()
    ks = gate.keys(me) if me else []
    return ks[0] if ks and ks[0][:2] == "p:" else None


def _panel_post(f, lang):
    T = lambda k, **kw: _t(k, lang, **kw)
    do = f.get("do")
    if do == "make":
        name = " ".join((f.get("name") or "").split())[:NAME_MAX]
        if frontier.on() or not name:
            return T("not_done")
        gate.forget()
        tribe.reset()
        me = _me()
        if me:
            gate.admit(me, gate.name(me), admin=True)       # (first: never seen in the lobby)
        ok = frontier.put({"by": _api[0].name, "name": name, "mods": {},
                           "lobby": {"on": True, "room": _free_room(frontier.LOBBY), "wifi": True, "lora": True, "two": False}})
        if not ok:
            gate.forget()
            return T("not_saved")
        _no_wifi_room()
        return T("made", name=name) + " " + (T("made_in") if me else T("made_out"))
    if do == "link":
        if frontier.on():
            return T("not_done")
        return T("link_asking") if tribe.link(f.get("code"), _me()) else T("link_bad")
    if not frontier.on():
        return T("not_done")
    if do == "newcode":
        try:
            m = int(f.get("min"))
        except (TypeError, ValueError):
            m = 0
        if m not in tribe.MINUTES:
            return T("not_done")
        return T("newcode_made", code=tribe.new_code(m))
    if do == "keeper":
        cid, key = _find(f.get("who"))
        if cid is not None:
            ks = gate.keys(cid)
            key = ks[0] if ks else None
        if key is None:
            import profiles
            rec = profiles.get(f.get("who"))
            key = "p:" + profiles.key(rec["nick"]) if rec else None
        if key is None:
            return T("no_one", who=f.get("who") or "?")
        if key[:2] == "c:":
            return T("keeper_guest", who=f.get("who") or "?")
        return T("keeper_added", who=gate.name(key)) if gate.admit(key, T("the_admin"), gatekeeper=True) else T("not_saved")
    key = f.get("who") or ""
    if do == "unkeeper" and gate.entry(key):
        return T("keeper_removed", who=gate.name(key)) if gate.admit(key, "", gatekeeper=False) else T("not_saved")
    if do == "out" and gate.entry(key):
        who = gate.name(key)
        gate.put_out(key)
        return T("is_out", who=who)
    if do == "modules":
        return _save_modules(f, T)
    if do == "lobby":
        return _save_lobby(f, T)
    if do == "leave" and f.get("sure"):
        if not frontier.put(None):
            return T("not_saved")
        gate.forget()
        tribe.leave()
        return T("left_it")
    return T("not_done")


def _save_modules(f, T):
    import features
    import settings
    s, feats = frontier.settings(), [x for x in features.ALL if features.enabled(x)]
    was = list(feats)
    for m, _ in _modules():
        o = f.get("m_" + m)
        if o not in frontier.OPEN_TO:
            continue
        if m in features.ALL:
            # Off is off for everyone, as in this Stump's own settings: one place.
            if o == "off" and m in feats:
                feats.remove(m)
            elif o != "off" and m not in feats:
                feats.append(m)
        s["mods"][m] = o
    if not frontier.put(s):
        return T("not_saved")
    tribe.changed()
    if sorted(feats) != sorted(was):
        settings.apply({"FEATURES": [x for x in features.ALL if x in feats]})
    return T("saved")


def _free_room(room):
    """A room's name nobody uses yet, for the lobby."""
    n, want = 2, room
    while rrc.room_exists(room) and room not in frontier.lobbies():
        room, n = want + str(n), n + 1
    return room


def _save_lobby(f, T):
    s, r = frontier.settings(), f.get("reach")
    room = rrc.canon(rrc.clean_room(f.get("room") or "") or "")[:16]
    if not room or r not in ("both", "wifi", "lora", "two", "off"):
        return T("not_done")
    if room != s["lobby"].get("room") and rrc.room_exists(room):
        return T("room_taken", room=room)
    s["lobby"] = {"on": r != "off", "room": room, "two": r == "two",
                  "wifi": r in ("both", "wifi", "two", "off"), "lora": r in ("both", "lora", "two", "off")}
    if not frontier.put(s):
        return T("not_saved")
    tribe.changed()
    return T("saved")
