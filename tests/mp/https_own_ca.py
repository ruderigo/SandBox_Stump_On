# HTTPS from your own CA (1.0.0-beta.130, the end-to-end DM plan): a
# certificate for the Stump's ADDRESSES (its own Wi-Fi's, the shared
# Wi-Fi's), made by the Provisioner or Arborist. /admin moves to
# https://<the address the visitor reached> when the certificate carries
# it; /admin says the Stump's addresses and which aren't on it; /ca offers
# the CA to phones.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:400]))
    if not c:
        FAIL.append(n)


import stump_tls as tls, i18n
i18n.set_lang('192.168.4.50', 'en')
NOW = {"wifi": "192.168.0.10", "own": "192.168.4.1"}
tls.addresses = lambda: dict(NOW)


def admin_plain():
    """/admin over plain HTTP, as after the HTTPS check fell back."""
    return req('/admin?plain=1', headers=('Cookie: stump_admin=' + (login() or ''),))

# No certificate: the addresses are still in /admin, no CA page
s, ct, b = admin_page()
check("/admin says its addresses, certificate or not", "Its addresses: shared Wi-Fi 192.168.0.10 · its own Wi-Fi 192.168.4.1" in b,
      [l for l in b.split("<p") if "ddress" in l][:3])
s, ct, b = req('/ca')
check("no CA on it: /ca says so", s.startswith('404') and "no certificate from your own CA" in b, (s, b[:120]))

tls._state.update(active=True, host=None, ips=["192.168.0.10", "192.168.4.1"], not_after=1868901485)
check("a visitor on its own Wi-Fi: HTTPS at its own address", tls.https_redirect("192.168.4.50", "/admin") == "https://192.168.4.1/admin")
check("a visitor on the shared Wi-Fi: HTTPS at the shared address", tls.https_redirect("192.168.0.31", "/admin") == "https://192.168.0.10/admin")
s, ct, b = req('/admin')
check("/admin tries https://<its address> first", "https://192.168.4.1/tls-ok" in b and "https://192.168.4.1/admin" in b, b[:300])
check("nothing missing from the certificate", tls.missing() == [])
s, ct, b = admin_plain()
check("/admin: on, for both addresses", "On for 192.168.0.10, 192.168.4.1" in b, [l for l in b.split("<p") if "On for" in l][:2])
check("... no mismatch said", "doesn't carry" not in b)

# The router gave another address: browsers there would refuse it
NOW["wifi"] = "192.168.0.23"
check("an address not on the certificate: no HTTPS there", tls.https_redirect("192.168.0.31", "/admin") is None)
check("... its own Wi-Fi still is", tls.https_redirect("192.168.4.50", "/admin") == "https://192.168.4.1/admin")
check("... said missing", tls.missing() == ["192.168.0.23"])
s, ct, b = admin_plain()
check("/admin says which address isn't on it, and what to do",
      "Its certificate doesn't carry 192.168.0.23" in b and "the Provisioner or Arborist" in b,
      [l for l in b.split("<p") if "carry" in l][:2])

# The CA, for phones
open("ca-test.pem", "w").write("-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n")
tls.CA_FILE = "ca-test.pem"
s, ct, b = req('/ca.pem')
check("/ca.pem: the CA, as a certificate to install", s.startswith('200') and ct.startswith('application/x-x509-ca-cert')
      and "BEGIN CERTIFICATE" in b, (s, ct))
s, ct, b = req('/ca')
check("/ca: how to install it, a download link", s.startswith('200') and "href='/ca.pem'" in b and "iPhone" in b
      and "Android" in b and "Certificate Trust Settings" in b, b[:300])
s, ct, b = admin_plain()
check("/admin points phones to /ca", "<a href='/ca'>/ca</a>" in b)
i18n.set_lang('192.168.4.50', 'fr')
s, ct, b = req('/ca')
check("/ca in the visitor's language", "Faire confiance à cette Bûche" in b)
import os
os.remove("ca-test.pem")

# A certificate for a name (Let's Encrypt): as before
tls._state.update(host="stump.test", ips=[])
check("a name: own Wi-Fi only, as before", tls.https_redirect("192.168.4.50", "/admin") == "https://stump.test/admin"
      and tls.https_redirect("192.168.0.31", "/admin") is None)
check("... nothing missing (no addresses on it)", tls.missing() == [])
print('FAILURES:', FAIL)
