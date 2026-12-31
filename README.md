# Project Stump

[![Tests](https://github.com/ruderigo/SandBox_Stump_On/actions/workflows/tests.yml/badge.svg)](https://github.com/ruderigo/SandBox_Stump_On/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/ruderigo/SandBox_Stump_On?include_prereleases)](https://github.com/ruderigo/SandBox_Stump_On/releases)

An off-grid community node, in beta. What changed: [CHANGELOG.md](CHANGELOG.md).

**Two repositories, the same files:**

| | What's there | Use it for |
|---|---|---|
| [SandBox_Stump_On](https://github.com/ruderigo/SandBox_Stump_On) | Where Stump is developed. Every beta is released here, as soon as its tests pass | Trying the newest work, reporting what you find in Issues |
| [LaBuche-Stump](https://github.com/ruderigo/LaBuche-Stump) | The stable releases: a beta that has run on real Stumps, promoted with its files unchanged | Stumps that should just work |

Download from either repository's Releases and check what you downloaded
([docs/RELEASE.md](docs/RELEASE.md)). Which beta is stable right now:
LaBuche-Stump's newest release.

![A multi-Stump network, from the village to the cliff](docs/stump-network.png)

## What a Stump is

A Stump is an off-grid community node: a hearth that belongs to a place.
Walk up with a phone, join its Wi-Fi, and get chat rooms, a bulletin
board, a file library and an About page, in French, English or Spanish,
with no internet. Every Stump also holds an identity on the
[Reticulum](https://reticulum.network) mesh, so people reachable only over
LoRa radio share rooms with the people standing in front of it.

LoRa carries the scent: small packets that travel far. Wi-Fi carries the
substance: the full content, close to the Stump. The picture above lays a
network on a landscape, numbered from the village up to the cliff (the
places are examples, and the distances aren't to scale: LoRa held about
800 m line of sight in a park test).

**In the village**
- **A Stump's own Wi-Fi (1, 2).** Anyone nearby joins with a phone, a
  browser or a FireFly (5) and talks in `#main`, which stays on that Stump.
- **Stumps on the same Wi-Fi (1 to 4).** A Stump joins the home Wi-Fi when
  one is set, finds the other Stumps there by itself and opens
  `#wifi-mesh` with them, no setup between them (since 1.0.0-beta.123).
  The chain still links Stumps over each other's own Wi-Fi where there's
  no shared network, with a shared secret; `#wifi-mesh` is then one room
  across the whole chain. A Stump on a computer (3) joins the same way
  ([final_firmware/docs/CHAIN.md](final_firmware/docs/CHAIN.md)).
- **The gateway (4).** A Stump with a Heltec V3 radio takes `#lora-mesh` up
  the hill. Chained Stumps without a radio reach LoRa through it.

**Up the trail**
- **Stumps that hear each other over LoRa (4, 6, 8)** share `#lora-mesh`, the
  radio's room. A Stump along the way (6)
  passes LoRa traffic on.
- **Hikers (7)** carry FireFly with their own LoRa radio. They enter
  `#lora-mesh` with a single packet and get nothing from the past, only what
  is said from then on.

**At the cliff**
- **A lookout Stump (8)** can run on solar and be off for days after a storm.
  When the power comes back it carries on from its own saved clock: a Stump
  takes the time from no one, and its admin can set the real time from
  `/admin`. Tourists (9) join its Wi-Fi for what is here and now.

**Rooms.** `#main` is always there. `#wifi-mesh` shows when other Stumps
share this Stump's Wi-Fi (or its chain), and `#lora-mesh` when a radio is
reachable, on this Stump or one it reaches: a room for each road that
exists. They keep their reach. Any other room takes one of the same three reaches, set by the
Stump's admin (`/create` or `/setchan` with `-local`, `-wifi` or `-lora`),
and travels exactly the same road as the built-in room of that reach
([COMMANDS.md](final_firmware/docs/COMMANDS.md)). Rooms can have ops and mods
(`/op`, `/mod`).

**Private messages are sealed end to end.** In a browser over HTTPS, a direct
message is encrypted for its reader and signed before it leaves the page: the
Stumps carry it and can't open it. That holds between two browsers, between
Stumps, and with FireFly, Sideband or NomadNet over LoRa. A conversation shows
🔒 and a code; the same code on both screens means nobody is in between. ⏳:
waiting for its reader. ⚠: not secure (plain HTTP, an old browser, a bot).
Room lines aren't sealed: a room is public to whoever is in it
([how it works](docs/REFERENCE.md#chat-and-direct-messages),
[what it doesn't protect](docs/THREAT_MODEL.md)).

**Coming in.** The chat opens on a welcome page: a guest in one tap
(`firefly-xxxx`, a name they can change), or a profile of their own (nick and
password, HTTPS only). Or with your own key, from FireFly, Sideband or another
Stump: you're the same person, with the same address. A profile can leave with
its key, in a file, as a QR code, or printed on paper, a receipt or a label
(beta.165), beside an address to give to anyone (beta.167). A Stump never announces who is in it.

**Apps on the Stump's Wi-Fi reach the mesh too** (since beta.90). A computer
Stump finds Reticulum apps on its network by Reticulum's own local
discovery. A board can't, so it has **the door**: Reticulum over UDP on port
4243, nothing to set. Stumps on the same Wi-Fi meet by themselves: boards
at each other's door, and a computer knocks on the boards' doors from its
own road to them (since beta.124). Either way, a message sent over LoRa reaches a FireFly
at home at once, instead of waiting at a propagation node
([CLIENT_QUICKSTART.md, the door](final_firmware/docs/CLIENT_QUICKSTART.md#the-door-reticulum-over-the-stumps-wi-fi-since-100-beta90)).

**Reticulum stamps** (since beta.92). The Stump makes the proof of work
Reticulum 1.6 asks on announces and path requests (and on a link when the
other side asks for one), so nodes on Reticulum
1.6.2, which enforces it, hear it. By default (*hybrid*, not the access mode
of that name) it takes other nodes' traffic with or without a stamp;
*closed* refuses traffic without one (`/admin` → On the air → Stamps and
announcing). Inside a Stump, once a node is admitted, nothing more is asked.

The same firmware runs on a small board or on a computer, with or
without a radio:

| Stump | Radio | What it adds |
|---|---|---|
| **ESP32-WROVER** (Freenove v3.0) **+ Heltec V3** | Heltec V3 over Wi-Fi | A pocket-sized, low-power node with its own Wi-Fi for visitors and an SD card for files: the kit |
| **ESP32-S3-CAM + Heltec V3** | Heltec V3 over Wi-Fi | The same on the ESP32-S3: more flash and memory |
| **macOS / Windows / Linux + Heltec V3** | Heltec V3 on USB or Bluetooth | A computer as a full node: more storage and speed |
| **macOS / Windows / Linux** | none | A computer with no radio: it reaches LoRa through a Stump it's chained to |
| **Raspberry Pi** (5, 4, 3B+, Zero 2 W) with **Stump OS** (since beta.87) | Heltec V3 on USB, or none | A ready-made card: write it, plug the Pi in, no terminal ([final_firmware/docs/PI.md](final_firmware/docs/PI.md)) |

What a visitor sees in a browser:

![demo](demo.gif)

## Who connects to a Stump

| Client | How it connects |
|---|---|
| **Android**: [FireFly-Android](https://github.com/ruderigo/FireFly-Android) | Over LoRa, through its own Heltec V3, with its own identity; or over Wi-Fi, from FireFly's Stump panel |
| **Handheld** (R36S / R36MAX): [FireFly for RK3326](https://github.com/ruderigo/FireFly_RK3326_R36MAX_R36S) | Over LoRa, through its own Heltec V3; over Wi-Fi, by the door or local discovery, from FireFly 0.9.17 |
| **Sideband, MeshChat, MeshChatX** | Over LoRa or the network, as LXMF |
| **NomadNet** | Its Channels, through the NomadNet pack's RRC hub |
| **Any phone or computer** | A browser on the Stump's Wi-Fi (or the network it's on) |

## Quick start

**With Arborist (a page in the browser, nothing to install):**

1. From the latest [release](https://github.com/ruderigo/SandBox_Stump_On/releases),
   download `Arborist-<version>.html` (and `SHA256SUMS` to check it).
2. Open it in **Chrome or Edge** (Safari and Firefox can't reach USB), plug
   the board in, and choose **A new Stump**: its name, passwords, Wi-Fi and
   radio, then **Make my Stump**. It erases the board and writes the Stump
   image: about 5 minutes.
3. Then **Set up a Heltec V3**: it's filled in from the Stump just made.
   Plug the Heltec in (it must already run the RNode firmware) and press
   **Set up the Heltec**.
4. Copy the Arborist page into `tools/arborist/` on the Stump's SD card, so
   it's offered to whoever has the Stump.

**Update a Stump** puts a new release on a Stump and keeps its settings,
identity and chat; the files the new release no longer has are removed. The **Settings** tab reads and changes a Stump's settings
over USB. All of it: [final_firmware/docs/ARBORIST.md](final_firmware/docs/ARBORIST.md).

**On a Raspberry Pi:** write Stump OS (`stump-os-<version>.img.xz`, from
a release) with Raspberry Pi Imager, start the Pi, join its Wi-Fi
`Stump-XXXX` and open `/admin`: [final_firmware/docs/PI.md](final_firmware/docs/PI.md).

**With the Provisioner (the terminal):** `python3 provisioner.py`, from a
release's `Stump-<version>.zip`. It also flashes Heltecs (the RNode
firmware, or a standalone relay) and sets up a Stump on a computer
(`--pc`): [docs/REFERENCE.md](docs/REFERENCE.md#setting-up-with-the-provisioner).

## Tested so far

| | On hardware | In the lab only |
|---|---|---|
| ESP32-WROVER + Heltec V3, made and set up with Arborist (the kit) | ✓ (beta.64, 12 Nov 2026) | |
| `#lora-mesh` between three Stumps with radios, one chained without | ✓ (beta.63-64, Nov 2026) | ✓ (simulated air) |
| ESP32-S3-CAM + Heltec V3 | ✓ | |
| macOS, no radio, chained to a CAM over the home Wi-Fi | ✓ | |
| macOS + Heltec V3 on USB | ✓ | |
| macOS + Heltec V3 over Bluetooth | in progress | ✓ (simulated RNode) |
| Windows / Linux, with or without a Heltec | | ✓ |
| Android (FireFly + Heltec V3) over LoRa, and over Wi-Fi | ✓ | |
| Handheld (FireFly + Heltec V3) over LoRa | ✓ | |
| Shared rooms across a chain (Bavard's duet on every Stump) | ✓ (beta.63) | ✓ |
| Ops and mods, total bans | | ✓ (beta.64) |
| Browsers: phones, a Windows PC on the home Wi-Fi | ✓ | |
| The door: phone on LoRa → CAM → handheld on the home Wi-Fi, no propagation node | ✓ (beta.90, 29 Nov 2026) | ✓ (the real Reticulum and LXMF) |
| Entering `#lora-mesh` from a phone in one packet | ✓ (beta.91, 30 Nov 2026; not timed) | ✓ |
| A WROVER and an S3 Stump, both on beta.91, with Bavard running, read from FireFly on the handheld and on Android | ✓ (30 Nov 2026; not compared with beta.90) | |
| The welcome page, a guest or a profile, over HTTPS on a WROVER | ✓ (beta.146, 24 Dec 2026) | ✓ |
| Sealed messages: browser ↔ Android over LoRa through two Stumps, 400 characters in three packets | ✓ (beta.161, 28 Dec 2026) | ✓ |
| Messages when packets, receipts or answers get lost, a Stump restarts | | ✓ (beta.162, real pages and Stumps over an air that loses packets) |
| Sealed messages with Sideband and NomadNet | | ✓ (against Reticulum 1.6.2 and LXMF 1.3.2) |
| Voice notes over LoRa (off by default; better since beta.169, still long on the air) | in progress | ✓ |
| Reticulum 1.6 stamps, hybrid and closed | | ✓ (against Reticulum 1.6.1; beta.92) |
| Stump OS on a Raspberry Pi | | ✓ (the image built and started in CI; beta.87) |

What only hardware can check, and how: [docs/BENCH.md](docs/BENCH.md).
**Access modes** (`hybrid`, `mandatory`, room tiers) are implemented and
tested in the lab, not yet in the field: leave `AUTH_MODE` at `open` unless
you're testing them ([docs/REFERENCE.md](docs/REFERENCE.md#before-anything-else-access-modes-are-in-test)).

## Documentation

| | |
|---|---|
| [final_firmware/docs/COMMANDS.md](final_firmware/docs/COMMANDS.md) | Every command, with its replies |
| [final_firmware/docs/ARBORIST.md](final_firmware/docs/ARBORIST.md) | Making, updating and setting up Stumps and Heltecs in the browser |
| [final_firmware/docs/CHAIN.md](final_firmware/docs/CHAIN.md) | Chained Stumps |
| [final_firmware/docs/PACKS.md](final_firmware/docs/PACKS.md), [PLUGINS.md](final_firmware/docs/PLUGINS.md) | Packs and plugins: using them, writing them |
| [final_firmware/docs/HOME_BRANDING.md](final_firmware/docs/HOME_BRANDING.md) | Your own home page, by hand (the canopy pack does it from `/admin`) |
| [final_firmware/docs/PC.md](final_firmware/docs/PC.md) | A Stump on a computer |
| [final_firmware/docs/PI.md](final_firmware/docs/PI.md) | Stump OS: a Stump on a Raspberry Pi |
| [final_firmware/docs/HTTPS_SETUP.md](final_firmware/docs/HTTPS_SETUP.md) | HTTPS |
| [final_firmware/docs/CLIENT_QUICKSTART.md](final_firmware/docs/CLIENT_QUICKSTART.md) | Building a client that talks to a Stump |
| [docs/REFERENCE.md](docs/REFERENCE.md) | How it all works: architecture, every part, the configuration, the Provisioner |
| [final_firmware/docs/ENGINEERING_NOTES.md](final_firmware/docs/ENGINEERING_NOTES.md) | Why things work the way they do |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), [SECURITY.md](SECURITY.md) | Security |
| [docs/RELEASE.md](docs/RELEASE.md) | How releases are built, signed, checked and promoted to stable |
| [docs/BENCH.md](docs/BENCH.md), [final_firmware/docs/FIELD_TEST.md](final_firmware/docs/FIELD_TEST.md) | What only real hardware can check |
| [docs/ROADMAP.md](docs/ROADMAP.md), [docs/TODO.md](docs/TODO.md) | What's next |

## Repository layout

```
final_firmware/     the Stump's firmware: every board and the computer run it
                    (docs/ inside ships on every Stump)
scripts/arborist/   Arborist, the browser page; built by scripts/build_arborist.py
image/              the Stump image: MicroPython with the Stump frozen in, per board
provisioner.py      the terminal tool: boards, Heltecs, computer Stumps, packs
packs/              packs: bavard, canopy, tavern, nomadnet, simple, meter, marcopolo
pc/                 the Stump on a computer (stump_pc.py)
pi/                 Stump OS, the Raspberry Pi image (pi-gen) and its updater
tests/              the test suite (tests/README.md)
bench/              measurements on real boards
docs/               the reference, release, roadmap, threat model
.github/workflows/  tests on every push; images; signed releases (and Stump OS) on every tag
```

## Testing

```bash
sh scripts/build_micropython.sh ~/micropython-f32     # once
MICROPYTHON=~/micropython-f32/micropython python3 tests/run.py
python3 tests/arborist_test.py                        # Arborist (needs node; Playwright for its page)
```

The suite runs on every push and before every release. After changing a
firmware file, run `python3 scripts/update_manifest.py`. More:
[tests/README.md](tests/README.md), [docs/REFERENCE.md](docs/REFERENCE.md#testing).

## Credits

Built on [µReticulum](https://github.com/varna9000/micropython-reticulum)
(MIT, independently maintained and licensed on its own terms), a MicroPython
port of the Reticulum protocol originated by Mark Qvist. That protocol's own
[reference repository](https://github.com/markqvist/Reticulum) relicensed
away from MIT on 15 April 2025; nothing here depends on or incorporates code
under that later license, since µReticulum is the actual, separately-licensed
dependency.

The Heltec Bridge role runs
[RNode Firmware CE](https://github.com/liberatedsystems/RNode_Firmware_CE)
(GPL-3.0), and the standalone Heltec transport role runs
[microReticulum_Firmware](https://github.com/attermann/microReticulum_Firmware)
(GPL-3.0, and — despite the similar name — a different project from
µReticulum above, by a different author). Both are used as pre-built
binaries pulled directly from their own upstream releases and flashed
as-is; neither is included as source anywhere in this repository or in
`Stump-<release>.zip`, so this project's own code remains MIT throughout —
true today, and worth keeping true: see "What ends up in `/sd/tools/`" in
[docs/REFERENCE.md](docs/REFERENCE.md) for the one place that claim would need re-checking if it ever
changes (staging a real firmware binary for the browser flasher).

See `LICENSE` for this build's own terms and the full third-party list.
