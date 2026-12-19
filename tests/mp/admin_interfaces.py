# /admin's Interfaces card: this Stump's Reticulum interfaces, each as two
# lines, as FireFly shows its own (CyberForest's proposal-interface-names
# v2). Line 1 a plain label with up or down; line 2 the interface exactly
# as this Stump's Reticulum prints it; under it Mode (only when not Full),
# Peers (the local network) and Traffic, sent first, sizes as rnstatus
# writes them.
import sys
exec(open(sys.argv[1] + '/harness.py').read())
FAIL = []


def check(n, c, i=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + repr(i)[:500]))
    if not c:
        FAIL.append(n)


from urns.transport import Transport
saved = list(Transport.interfaces)
del Transport.interfaces[:]


def card():
    b = admin_page()[2]
    a = b.find("id='c-ifaces'")
    return b[a:b.find("</details>", a)] if a >= 0 else ""


import i18n
i18n.set_lang('192.168.4.50', 'en')
check("no interfaces: no card", card() == "", card()[:200])


class WiFiSerialInterface:
    """Stands in for the Heltec over Wi-Fi, with what /admin's radio card asks of it."""
    name = "Heltec Bridge"; online = True; mode = 1; txb = 884; rxb = 10880
    frequency, bandwidth, txpower, sf, cr = 915000000, 125000, 7, 8, 5
    def __str__(self): return "WiFiSerialInterface[" + self.name + "]"
    def status(self):
        return {"name": self.name, "kind": "wifi", "where": "192.168.4.2", "device": "", "fw": "1.78",
                "error": None, "state": "online", "settings": {}, "radio": {}, "rssi": -92, "snr": -6.5}
    def retry_now(self): pass
    def bluetooth(self, action): return False

class ChainUplinkInterface:
    name = "Chain up"; online = False; mode = 3; txb = 0; rxb = 2500000
    def __str__(self): return self.name

class AutoInterface:
    name = "Local network"; online = True; mode = 1; txb = 1; rxb = 999
    peers = {"fe80::1": 1, "fe80::2": 2}
    def __str__(self): return self.name

class OddInterface:
    name = "<b>x</b>"; online = True; mode = 1; txb = 0; rxb = 0
    def __str__(self): return "OddInterface[" + self.name + "]"

Transport.interfaces.extend([WiFiSerialInterface(), ChainUplinkInterface(), AutoInterface(), OddInterface()])
c = card()
check("the card is there, with its count", "Interfaces" in c and "3 of 4 up" in c, c[:400])
check("the radio: a plain label, Up, then the Stump's own name for it",
      "● LoRa radio</b> Up" in c and "<small class='ifn'>WiFiSerialInterface[Heltec Bridge]</small>" in c, c)
check("traffic sent first, sizes as rnstatus writes them", "Traffic: ↑884 B ↓10.88 KB" in c, c)
check("the chain: Down, its Mode shown because it isn't Full",
      "○ Stump chain</b> Down" in c and "<small class='ifn'>Chain up</small>" in c
      and "Mode: Access Point · Traffic: ↑0 B ↓2.50 MB" in c, c)
check("the local network: Peers N reachable", "● Local network</b> Up" in c and "Peers: 2 reachable" in c, c)
check("no Mode when it is Full", c.count("Mode:") == 1, c.count("Mode:"))
check("an unknown type keeps its own word, and names are escaped",
      "OddInterface</b> Up" in c and "OddInterface[&lt;b&gt;x&lt;/b&gt;]" in c and "<b>x</b>" not in c, c[-400:])

import admin_web
for n, want in ((0, "0 B"), (999, "999 B"), (1000, "1.00 KB"), (10880, "10.88 KB"), (2500000, "2.50 MB"), (3 * 10**9, "3.00 GB")):
    check("size %d: %s" % (n, want), admin_web._size(n) == want, admin_web._size(n))

# A board's door and a computer's road say the same line (beta.127)
import discovery


def _iface(kind, ips):
    cls = type(kind, (), {"name": kind, "online": True, "mode": 1, "txb": 0, "rxb": 0,
                          "peers": dict((ip, 1) for ip in ips), "__str__": lambda self: kind})
    return cls()


discovery._stumps["192.168.0.11"] = 0
discovery._stumps["192.168.0.10"] = 0
del Transport.interfaces[:]
Transport.interfaces.extend([_iface("DoorInterface", ["192.168.0.11", "192.168.0.50"])])
check("a board's door: peers, then how many are Stumps", "Peers: 2 at the door, 1 of them Stumps" in card(), card())
del Transport.interfaces[:]
Transport.interfaces.extend([_iface("StumpRoadInterface", ["192.168.0.11", "192.168.0.10"])])
check("a computer's road: the same line, on the road", "Peers: 2 on the road, 2 of them Stumps" in card(), card())
del Transport.interfaces[:]
Transport.interfaces.extend([WiFiSerialInterface(), ChainUplinkInterface(), AutoInterface(), OddInterface()])

fr = admin_web._render_admin_interfaces_section("fr")
check("in French: the label and up/down translated, line 2 and the fields not",
      "Radio LoRa</b> en ligne" in fr and "Chaîne de Bûches</b> hors ligne" in fr
      and "WiFiSerialInterface[Heltec Bridge]" in fr and "Peers: 2 reachable" in fr, fr[:600])
es = admin_web._render_admin_interfaces_section("es")
check("in Spanish too", "Radio LoRa</b> en línea" in es and "Red local</b> en línea" in es, es[:600])

del Transport.interfaces[:]
Transport.interfaces.extend(saved)
print("FAILURES:", FAIL)
