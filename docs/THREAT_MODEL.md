# Threat model

What a Stump protects, from whom, how, and what it doesn't. For the
pentesters, the client teams (FireFly for Android, the handhelds) and
whoever runs a Stump. Written for 1.0.0-beta.37, brought up to
1.0.0-beta.164; the tests named here are in `tests/`, and run on every
change (CI).

## What a Stump is

A small server in a place: its own Wi-Fi (a captive portal) with chat,
a billboard and shared files, and a LoRa radio (a Heltec running RNode)
on the Reticulum mesh. Stumps chain to each other over Wi-Fi. It runs on
an ESP32-S3 CAM (MicroPython) or on a computer (the same code on Python).

## What's worth protecting

| Asset | Where | Who should reach it |
|---|---|---|
| The admin password, the operator password | `config.py` on the Stump | the person running the Stump |
| The chain secret | `config.py` on each Stump of a chain | the Stumps of that chain |
| The Stump's Reticulum identity (private key) | `/rns/` on the Stump | the Stump only |
| Profiles: nick, a salted hash (2,000 rounds) of the login value the browser derives from the password (PBKDF2, 50,000 rounds; the password never reaches the Stump), the person's identity locked in their browser with a second value from the password, its public key, credits (1.0.0-beta.144) | `profiles.json`, shared along the chain | each person; the hashes and the locked identities, nobody |
| Who's who: verified identities, nick ↔ LXMF address | memory and `/sd/stumpid` | the Stump |
| DMs, room lines | memory (and the propagation node's store); since beta.134 a DM between two browsers that can seal is held sealed, the Stump can't read it (since beta.147 between two Stumps too: since beta.148 a copy of each DM sent is kept for its sender, sealed to their own key; across Stumps the person's key comes from their own Stump, so a dishonest Stump could give a false one -- comparing the code on both screens shows it); since beta.135 one waiting for its reader is kept sealed on the SD card when the propagation node is on (its address, time, size and the sender's nick readable) | the people in them |
| A browser's identity (private key, for sealed DMs) | that browser (IndexedDB) | the person |
| Files people shared | the SD card (`/sd/shared`) | everyone on the Wi-Fi (they're shared) |
| The Stump staying up | -- | everyone |

## Who might attack, and from where

1. **A visitor on the Stump's Wi-Fi** (the captive portal is open by design): the web routes, the chat, uploads, `/admin`'s login, the chain port (UDP 4242), the door (UDP 4243, since beta.90: Reticulum from the apps on the Wi-Fi, relayed onto the radio), discovery (UDP 4244).
2. **Someone with a radio** in LoRa range: any Reticulum packet, announce or LXMF message they like, as many as the air takes.
3. **A device on the chain's Wi-Fi without the chain secret**: hellos, spoofed UDP from another Stump's address.
4. **A Stump of the chain** (knows the secret): an insider.
5. **Someone holding the board** (USB): everything; out of scope beyond what's noted.

## What stops what

**The web side** (attacker 1)
- Connections can't hold the Stump: at most 10 at once on a CAM (6 from one address), deadlines on headers (10 s, 3 s when busy), on silence (15 s) and on slow bodies (512 B/s past 30 s); headers 16 KB, a line 4 KB. Test: `conn_limits`, `pc_conn`.
- Every route takes junk without falling over: paths climbing out (`..`, encoded, doubled), bodies that aren't UTF-8, deep JSON, huge or negative lengths, every method. Nothing outside the card's folders is ever served or written. Test: `web_fuzz` (a canary file beside the firmware must never come back).
- Uploads: one at a time per address, 30 files an hour, a quarter of the card a day, 300 KB/s on a CAM; names cleaned (no paths, no reserved characters); a taken name gets "(2)". Test: `upload_fair`.
- Passwords: guessed slowly. 5 wrong for an address or a profile lock it (30 s, doubling to 15 min); `/admin` locks for everyone after 20 wrong (never for the computer the Stump runs on); all checks together are budgeted (10 every 10 s); profile hashes give everyone else a turn while they're computed; passwords and tags are compared in constant time. New profiles: ten an hour from one address. Test: `password_cost`, `hardening`.
- Sessions: `/admin` and profile sessions are random 128-bit tokens in `HttpOnly; SameSite` cookies (a profile's also `Secure`: profiles are HTTPS only since 1.0.0-beta.144, the welcome portal); a visitor ID is 80 random bits and must look like one; made-up ones get nothing. `/admin`'s forms carry the session token, so another site can't post them. Test: `admin_session_layout`, `web_fuzz`.
- Apps prove who they are (`/hello`: the Stump signs, the app signs, a nonce once): no replay, no taking another's name. Test: `identity_matrix`.
- The door (UDP 4243): since beta.119 a Stump in no chain also says hello at the doors of the other Stumps that answer `STUMP?` on its Wi-Fi (same network, same port, never itself), so the Stumps on one Wi-Fi link up with no secret, as apps already could. What isn't its hello goes to the same Reticulum parsers as the radio's (see `urns_fuzz` below); a board keeps at most 16 apps there (a 17th pushes the quietest out), and what it relays onto LoRa is held to the announce cap and the cut-off for big transfers. Test: `door`, `tests/reference/test_door.py`.
- `/admin`, the voice recorder, the welcome page with its profiles, and the chat (1.0.0-beta.133) over HTTPS when a certificate is installed (`docs/HTTPS_SETUP.md`); without one, the chat works on HTTP and says it isn't secure.
- Sealed DMs (since 1.0.0-beta.134): encrypted and signed in the browser, opened in the reader's; between Stumps (beta.147) and with apps over LoRa (beta.156) too. The page itself comes from the Stump, so a dishonest Stump is out of scope. Someone can hold up or lose a sealed DM, not read or change it; one repeated under another name isn't shown as its writer's. Test: `sealed_dm`, `sealed_across`, `lora_sealed`, `arrives_once`, `tests/e2e/`.
- Who is on a Stump isn't announced: its beacon says what it is and can do. Someone's first DM to a FireFly on LoRa says which Stump they're at, inside the sealed part, signed for that reader alone (1.0.0-beta.164).

- A tribe's gate (1.0.0-beta.172, `frontier.py` and the TribeNet pack). Someone in the lobby gets the lobby: every page, list, command and LoRa answer is filtered where it's made, and a name inside answers as one that doesn't exist. A member is an identity (an app's, proven; a profile by its own id, so its name registered again isn't a member). A code is tied to the person it was sent to, good once, 40 random bits, ten tries in ten minutes. The gate's settings are in flash and its pack only says who is who: with the pack off, failed or unreadable, nobody is a member. Nothing is shared with Stumps outside the tribe. Leaving the tribe forgets members and codes and erases the rooms. Test: `tribe_gate` (says words inside, then asks for everything from the lobby), `pc_tribe_gate`.
- Several Stumps in one tribe (1.0.0-beta.174, `tribe.py` in the pack). They know each other by the tribe's own code, 32 random bytes made by the first one: proven both ways with an HMAC over two fresh numbers and both addresses, never said. After that every message carries the other's number and a count, so one kept and played again is refused. A Stump is linked with a code of 60 random bits, in memory only, for an hour at most. **Any Stump of a tribe is trusted by the others**: whoever holds one, its card or its admin password, can let people in everywhere. There's no way yet to put one Stump out from the others: make the tribe anew. Test: `tribe_stumps`, `pc_tribe`.

**The radio side** (attacker 2)
- Every LXMF message's signature is checked; a forged or unverifiable one is never "verified", and with an access mode other than open, refused. Closed (beta.94), any message whose sender isn't known from a stamped announce is refused in the LXMF router, before anything inside sees it, however it came (a packet, a link, a resource, the propagation node). Test: `hardening`, `gate`.
- The parsers take junk: mutated and random packets through Transport, mutated LXMF messages and msgpack (bombs included: 4-billion-element arrays, nesting refused past 32), without an exception escaping, a slow call, or memory growing past the tables' caps. Test: `urns_fuzz`.
- Reticulum 1.6 stamps (beta.92): the Stump stamps its own traffic; set to *closed*, it refuses announces and path requests without a stamp worth the cost, so a flood costs the sender work. Links ask no stamp since beta.98 (the cost is paid once, by the caller's stamped announce). What that gives up: a link request no longer costs its sender work. What still holds it back is what held it before beta.92: a budget of link setups per 5 s (`Link._creation_budget`) and a full table (16 links, 4 on a small board) refuses more; an unknown caller that says who it is is closed at once. *Hybrid*, the default, takes them as Reticulum 1.6.1 does. Test: `stamps`, `tests/reference/` against Reticulum 1.6.1.
- The gate (beta.94): closed asks the same at every way in (LoRa, the chain, the apps' door, AutoInterface, TCP); a link whose caller says who it is is closed unless that caller is known from a stamped announce (beta.98; it used to pay 12.5 in its key instead); packs have no way around it (their links and messages go through the same checks); what it refuses is named in `/admin`. Going closed (beta.95) closes the links hybrid let in and stops calls to nodes known only from hybrid: no rights carried over a change of security. Test: `gate`.
- A Stump's beacon must name its own LXMF address; one naming someone else's is ignored (it would have made a person look like a Stump). Test: `chain_proto`.
- Limits per sender on chat lines, voice notes and commands; at most 48 KB of relayed file data per link every 10 minutes onto LoRa.

**The chain** (attackers 3 and 4)
- A Stump joins with a hello carrying an HMAC of the chain secret; only good hellos keep it in (a packet never does); a hello with another secret puts that address out at once; refusals are shown in `/admin` and `/chain.json`. The Stump above answers with an HMAC too. Test: `chain_proto`, `pc_three_stumps`.
- Profiles (password hashes) cross the chain only with an HMAC of the chain secret: arriving on a chain link isn't enough, since UDP can be made to look like it comes from the Stump above. Test: `chain_proto`.
- No time crosses between Stumps, and a Stump takes its time from no one but its admin (1.0.0-beta.109): no sync from announces or messages, visitors' devices or chain siblings. Its clock only has to move forward for Reticulum, which it does on its own (saved time, announces held after a power cut). Test: `chain_time`, `clock_source`.
- Bots' lines cross the chain like a person's (1.0.0-beta.104; before, #wifi-mesh and #lora-mesh left them out), under BarKeep's posting budget for plugins (6 room lines in any minute) and the receiving Stump's flood limits.

**Code that runs** (plugins, packs, updates)
- The Provisioner checks every firmware file against its manifest before copying, and every pack's files against their hashes (a changed file is a warning that must be answered twice). A pack can't replace the core or a built-in plugin, nor list files outside its folder. Test: `provisioner`.

## What it doesn't do (known limits)

- **HTTP is readable on the Wi-Fi.** On a Stump without a certificate, or for someone who stays on HTTP, anyone on the Stump's Wi-Fi can read chat polls and cookies, and take over a visitor's session with a copied cookie. DMs are then unsealed, marked not secure; a profile can't be used. The billboard, files and home page are always on HTTP.
- **Sealing hides what is said, not that it is said.** The Stumps on the way see who writes to whom, when and how much. Over LoRa, anyone in range sees the addresses, and the name in someone's announce.
- **A key taken out has no lock.** The file, the QR code, the text or the printed sheet is the identity itself (Rodrigo, 22 Dec: other apps take it as it is). Whoever holds it can read that person's sealed DMs and write as them. It can't be cancelled: they need a new identity. A receipt or a label left at a shared printer counts.
- **Rooms aren't sealed.** What's said in a room can be read by the Stump and by whoever is in it; over LoRa, a `#lora-mesh` broadcast by anyone in range.
- **"Closed" isn't "members only".** `/auth` proves someone is who they were before, not that they were invited. A tribe's gate is.
- **A tribe's gate can't stop mail it can't read.** An app that already has a member's own address can write to it directly, sealed: the Stump carries it without knowing who wrote. And a name taken inside is refused to whoever asks for it, which says it's taken.
- **Clients known by their address.** With `APP_HELLO = False`, an app without cookies is known by its IP address, which another device on the Wi-Fi can take.
- **Chain packets aren't signed one by one.** Membership is (the hellos); each Reticulum packet carries its own end-to-end protection (signatures, encryption), but a device spoofing a chain Stump's address can still inject ordinary Reticulum traffic -- what any radio user can send anyway. Since beta.94 that traffic meets the same gate as the radio's when the Stump is closed: the chain is not trusted for stamps. Reticulum's per-packet access codes (IFAC) would close it at about a hundredfold slowdown on a CAM.
- **An insider is trusted.** A Stump with the chain secret can push profiles (a nick, a password hash) to the others.
- **Plugins are trusted code.** MicroPython has no sandbox; install only packs you trust.
- **Holding the board is game over, by design.** No flash encryption, secure boot or eFuses, and no passphrase at start: they're irreversible on an ESP32-S3, they'd lock out the Provisioner and Arborist (the way a broken Stump is repaired), and a Stump has to start by itself when it's plugged in. Hardening that needs any of these is out of scope.
- **What the Stump keeps, it keeps in the clear**, sealed DMs and locked identities apart. Room lines and unsealed DMs are in its memory, profiles and the identity table on its storage; the propagation node stores messages as they arrived (encrypted for their recipients). Holding the board is holding all of it, the admin password included (`config.py`).
- **The door has no secret and no rate limit per app.** Anyone on the Stump's Wi-Fi can send Reticulum traffic out through its radio, within the announce cap and the transfer cut-off; they could already reach its chat. Not yet measured on a real board.
- **Denial of service by radio.** Nobody can stop someone filling the air; the Stump keeps its tables capped and its own airtime limited.
- **Mixed releases.** A chain with Stumps before 1.0.0-beta.37 doesn't share profiles with newer ones when it has a secret, and their answers to hellos aren't signed (`/admin` says so).

## For the pentesters

Please try, and tell us what you find:
- the web routes (`docs/COMMANDS.md`, `CLIENT_QUICKSTART.md`) from a phone or laptop on the Stump's Wi-Fi, with and without HTTPS;
- taking another person's name or session; getting into `/admin`;
- getting a file outside the shared folders, or writing one;
- holding the Stump (connections, uploads, password checks) so others can't use it;
- joining a chain without its secret, or making a Stump believe something about the chain;
- from a radio: malformed packets, announce floods, forged beacons and LXMF messages; against a Stump set to *closed*, traffic with stamps that aren't worth their cost;
- the door (UDP 4243) from a laptop on the Wi-Fi: junk, many apps at once, filling the radio's airtime through it;
- Arborist (`Arborist-<release>.html`, `final_firmware/docs/ARBORIST.md`): what it writes, and whether a page or a board can make it write something else.

Reports: to the person running the project, with the release (`/node.json` → `release`), what you sent and what came back.
