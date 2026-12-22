"""
stump_tls -- named so, not "tls": recent MicroPython has a built-in "tls"
module (the layer under "ssl"), and built-ins win over files.

HTTPS for the Stump's own Wi-Fi, so browsers treat the chat as a secure
page -- which is what lets them open the microphone for voice notes
(browsers only allow live microphone access on HTTPS or localhost).

How it fits together:
  - A real certificate for a hostname you own (e.g. stump.example.app),
    from Let's Encrypt, installed with:
        python3 provisioner.py --install-cert PORT fullchain.pem privkey.pem
    (see docs/HTTPS_SETUP.md). It lives on internal flash, so it works
    without an SD card.
  - On the Stump's own Wi-Fi the captive-portal DNS answers EVERY name
    with the Stump's address, so https://stump.example.app reaches the
    Stump, and the certificate is valid for that name -- no warning,
    even with no internet (phones already trust the issuing CA).
  - Only the voice recorder (/rrc/rec, a small window the chat opens)
    and /admin use HTTPS; the chat and the other pages stay on plain HTTP,
    where its 2-second polls cost no handshake. Before either, the
    visitor's browser fetches https://<hostname>/tls-ok; only if that
    succeeds (certificate valid by the PHONE's clock) is HTTPS used.
    Expired certificate, wrong clock, no answer: plain HTTP and the
    phone's recorder app, with no warning. Visitors on the router's LAN
    never try: there the hostname resolves to the public internet.

Or a certificate from your own CA (1.0.0-beta.130, the end-to-end DM
plan): made by the Provisioner (--make-ca, --issue-cert) or Arborist, for
this Stump's ADDRESSES -- its own Wi-Fi's and the shared Wi-Fi's -- not a
name. info.json then has "ips". It works on any Wi-Fi, for phones that
installed the CA once (/ca on the Stump offers it). /admin and the
recorder move to https://<the address the visitor reached>, the same
/tls-ok check first: a phone without the CA stays on HTTP, no warning.

With no certificate installed, or a MicroPython without TLS server
support, nothing changes: the node serves plain HTTP as before.
"""

import ujson as json

TLS_DIR = "/tls"
CERT_FILE = TLS_DIR + "/fullchain.pem"
KEY_FILE = TLS_DIR + "/privkey.pem"
INFO_FILE = TLS_DIR + "/info.json"      # {"host", "not_after"} written at install; "ips" for your own CA's
CA_FILE = TLS_DIR + "/ca.pem"           # your own CA's certificate, for phones (/ca)
AP_PREFIX = "192.168.4."                # the Stump's own Wi-Fi (chain.py may move it)


def _ap_prefix():
    try:
        import chain
        if chain.settings():
            return chain.ap_prefix()
    except Exception:
        pass
    return AP_PREFIX

# "code" names the reason for /admin, which says it in the reader's
# language (i18n admin_tls_why_<code>); "detail" is the technical part.
_state = {"active": False, "reason": "no certificate installed", "code": "no_cert", "detail": "",
          "host": None, "not_after": None, "ips": []}


def _host():
    """The computer this Stump runs on (pc_compat's stump_host), or None on a board."""
    try:
        import stump_host
        return stump_host if getattr(stump_host, "IS_PC", False) else None
    except ImportError:
        return None


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def context():
    """An SSLContext for port 443, or None (and the reason in status())."""
    try:
        info = json.loads(_read(INFO_FILE))
        cert, key = _read(CERT_FILE), _read(KEY_FILE)
    except (OSError, ValueError):
        _state.update(active=False, reason="no certificate installed", code="no_cert", detail="")
        return None
    _state.update(host=info.get("host"), not_after=info.get("not_after"),
                  ips=[str(a) for a in (info.get("ips") or [])])
    try:
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        host = _host()
        if host is not None:
            # On a computer, Python's ssl takes the files' paths, not their
            # bytes (it took the certificate's text for a file name, and
            # HTTPS stayed off: 1.0.0-beta.141, Rodrigo's Mac, 21 Dec).
            ctx.load_cert_chain(host._map(CERT_FILE), host._map(KEY_FILE))
        else:
            ctx.load_cert_chain(cert, key)
    except (ImportError, AttributeError) as e:
        _state.update(active=False, reason="this MicroPython can't serve TLS (%s)" % e, code="no_tls", detail=str(e))
        return None
    except Exception as e:
        _state.update(active=False, reason="certificate or key rejected: %s" % e, code="rejected", detail=str(e))
        return None
    _state.update(active=True, reason="", code="", detail="")
    return ctx


def mark_failed(reason, code="failed", detail=""):
    _state.update(active=False, reason=reason, code=code, detail=detail or reason)


def status():
    return dict(_state)


def addresses():
    """This Stump's addresses now: {"wifi": on the shared Wi-Fi or None,
    "own": its own Wi-Fi's or None}."""
    out = {"wifi": None, "own": None}
    try:
        import network
        sta = network.WLAN(network.STA_IF)
        if sta.active() and sta.isconnected():
            out["wifi"] = sta.ifconfig()[0]
        ap = network.WLAN(network.AP_IF)
        if ap.active():
            out["own"] = ap.ifconfig()[0]
    except Exception:
        pass
    for k in ("wifi", "own"):
        if out[k] in ("0.0.0.0", ""):
            out[k] = None
    return out


def missing(now=None):
    """This Stump's addresses that its certificate from your own CA doesn't
    carry (an address that changed, a new Wi-Fi): browsers there refuse
    it. [] with no such certificate."""
    if not _state["ips"]:
        return []
    now = now or addresses()
    return [a for a in (now["wifi"], now["own"]) if a and a not in _state["ips"]]


def https_redirect(peer_ip, path, now=None):
    """The https:// URL a plain-HTTP visitor's browser should TRY, or None.
    A certificate for a name: only visitors on the Stump's own Wi-Fi, where
    the name resolves here. One from your own CA: the address the visitor
    reached -- the own Wi-Fi's or the shared Wi-Fi's -- when the
    certificate carries it."""
    if not _state["active"]:
        return None
    on_own = (peer_ip or "").startswith(_ap_prefix())
    path = path if path.startswith("/") else "/"
    if _state["ips"]:
        now = now or addresses()
        a = now["own"] if on_own else now["wifi"]
        return "https://" + a + path if a and a in _state["ips"] else None
    if not _state["host"] or not on_own:
        return None
    return "https://" + _state["host"] + path


def ca_pem():
    """Your own CA's certificate, for phones (/ca.pem), or None."""
    try:
        return _read(CA_FILE)
    except OSError:
        return None


def days_left(now_unix):
    """Days until the certificate expires (negative once expired), or None."""
    na = _state.get("not_after")
    if not na:
        return None
    return (int(na) - int(now_unix)) // 86400
