# Changelog

## 1.0.0-beta.175

**Room on a WROVER** (Rodrigo, 2 Jan 2027: TribeNet didn't fit, with no other pack on the board). Its flash leaves 1 MB for files, and Arborist put the two voice engines there, 530 KB. The Provisioner has put them on the SD card since beta.56, and the Stump reads them from there.
- **Arborist, on a WROVER with a card:** a new Stump, an update, or a pack installed puts the voice engines on the card, reads them back, and only then takes them off the board. Every pack then fits, all of them together. An S3-CAM has the room, and doesn't change.
- **Without a card** they stay on the board, as before. There's too little room for TribeNet then, and Arborist says so before it writes anything.
- **Take the card out of a WROVER** and voice notes stop until it's back; the chat goes on.
- **Wiping the whole card** puts the voice engines back on it.
- **The Provisioner** takes an old copy off the board too. Before, the old one was served in place of the card's.
- **Packs are smaller on the board,** by about 40%: a release's pack zips also carry their modules compiled, each checked, and Arborist uses them when they're for that board's MicroPython. Older zips still install, as source.
- **Room is counted as the board gives it out,** in blocks of 4 KB, and "what takes the room" adds up.
- **Removing the pack that keeps a tribe's gate:** Arborist and the Provisioner say first that everyone will stay in the lobby without it.

The Stump itself doesn't change. For apps: nothing to change.

Tests: `tests/room_test.py` fills a WROVER's storage with the release and every pack, each time; `tests/arborist/repl_test.js`. On a real WROVER with a real card: to try.

## 1.0.0-beta.174

**TribeNet, second step: several Stumps, one tribe** (Rodrigo, 1 Jan 2027). Link a Stump to a tribe with a code from `/admin`, good for 10, 30 or 60 minutes.
- **One place:** the same rooms, the same list of people by their names alone, private messages from one Stump to the other, the tribe's name on every home page.
- **One door:** let in at one Stump, a person is in at all of them. Gatekeepers, ops, bans, mutes, topics, what's behind the gate, and profiles: the same everywhere. A gatekeeper can send a code to someone in another Stump's lobby.
- **No Stump is in charge.** One can be off: the others go on, and it catches up when it's back.
- **Over Wi-Fi or LoRa,** whichever there is, encrypted from Stump to Stump, and sent again until received. By radio, the list of people follows within two minutes.
- **Each Stump's own:** files and billboard. `#wifi-mesh` goes while a Stump is a tribe's.
- **Linking keeps the tribe's settings,** not the new Stump's. Its people keep their profiles and wait in the lobby, except its admin.

Every Stump of a tribe needs this release. Stumps outside see nothing of it, as before.

**For apps:** nothing to change. The beacon has `"tr"`, to show a tribe's Stumps as one (`CLIENT_QUICKSTART.md`).

Tests: `tests/mp/tribe_stumps.py`; `tests/pc/pc_tribe_test.py`, three real Stumps, by Wi-Fi and by a slower road.

## 1.0.0-beta.173

**Security: Operation Woodpecker, third pass.** Please update every Stump, computers and boards.

**For apps:** `/hello` takes the app's own code, and both sides sign a little more (`sig2`). The older form still works. See `CLIENT_QUICKSTART.md`, "With the app's own code".

Tests: `tests/mp/urns_fuzz.py`, `tests/mp/identity_matrix.py`.

## 1.0.0-beta.172

**TribeNet, first step: the gate, on one Stump** (Rodrigo, 1 Jan 2027). A new pack, `tribenet`, makes a Stump a tribe's. It does nothing until you make a tribe in `/admin`, and a Stump without one doesn't change.
- **The lobby.** Everyone starts there, except the admin. People in it talk together, see the gatekeepers, always, and can write to them. Of the rest nothing shows: no room, no name, no tile, no link.
- **Gatekeepers** let people in and put them out. They send a code by private message: it works once, for that person only, for minutes, hours or days. A tap on it is enough; a browser guest then makes a profile, and is in.
- **Behind the gate:** for files, billboard, About, tools and each pack, the admin chooses off, the tribe, or everyone.
- **FireFly, Sideband and NomadNet** come to the lobby like anyone else, and have nothing to change (tried with FireFly's own code on a slow radio).
- **Other Stumps are outside.** While a Stump is a tribe's, it shares no room and no name with them. Several Stumps in one tribe is the next step.
- **Closed if in doubt.** If the pack isn't running, nobody is a member, rather than everybody; `/admin` says so and can open the Stump. The pack starts even after a start that was cut short, as `stumpid` does.

**Security:** one fix on the welcome page and `/profile`, for a fault older than the gate. Please update every Stump.

**For packs** (Plugin API 7): `stump.frontier()`. Nomadnet 1.5 shows its visitors what the gate lets them see.

Tests: `tests/mp/tribe_gate.py`, `tests/pc/pc_tribe_gate_test.py`, `tests/pc/pc_portal_test.py`.

## 1.0.0-beta.171

**Security: Operation Woodpecker, second pass.** Please update every Stump, computers and boards.

Apps have nothing to change.

## 1.0.0-beta.170

**Security: Operation Woodpecker.** Please update every Stump, computers and boards.

Apps have nothing to change.

## 1.0.0-beta.169

**Private messages to a phone on LoRa arrive in the order they were written** (Rodrigo, 31 Dec: the second one came minutes before the first). Each message had its own clock: one lost on the air waited 40 s, 80 s, then 160 s, while the next went by. Now the oldest without a receipt goes again just before a new one, and as soon as the phone is heard. On the bench, with the first message lost once: the second came first, by about 30 s, before; in order now.

**Voice notes to LoRa sound better** (Rodrigo's ears, blind, 31 Dec). Still off until an admin turns them on (`/admin`, On the air).
- **The page cleans up the recording first** (`web/voice.js`): background noise lower, quiet and loud words closer, no silence at the ends. It made the difference for both codecs.
- **Codec 2** is now 3200 instead of 1200: good enough for a passing note. About 35 s of radio for 15 s of voice (13 s before).
- **Opus** is now 6 kbit/s instead of 8, and as good to his ears: about 60 s of radio (80 s before, measured on speech without a pause).
- On Wi-Fi nothing changes. Apps have nothing to change: every LXMF app plays these.

Tests: `tests/mp/arrives_once.py`, `tests/mp/sealed_notes.py`, `tests/e2e/e2e_test.js`, `tests/pc/pc_lora_sealed_test.py`.

## 1.0.0-beta.168

**Long answers from Sideband and NomadNet arrive** (from the list of 28 Dec). An app sends someone in a browser a text of more than about 300 characters through a mailbox (a propagation node). With the Stump's own mailbox on (`/admin`, needs the SD card on a board), the page now gets it, whole and still sealed: at once when the person is here, else when they come back.
- **The mailbox refused everything today's LXMF apps left in it.** LXMF 1.3 makes the stamp on an upload another way. Both ways are taken now, and today's is much quicker to check.
- Up to 4 KB; the ten latest long ones in memory for each person. A bigger one (a file) stays for an app.

**Fewer packets lost while a phone syncs over LoRa** (Rodrigo's test of 29 Dec: a private message sent during a sync didn't come). A radio is deaf while it talks: the Stump sent the next packet while the phone was sending its receipt for the last one, and both were lost. A private message caught in that came 40 s later. The Stump now waits for the receipt, 2 s at most, before it sends that app anything else. On the bench, 50 messages sent during 50 syncs: 45 packets lost before, 10 now; the slowest message 43 s before, under 10 s now.

**Security:** the last three points of the review of 23 Dec. One can be seen: ten new profiles an hour from one device.

**Leaving is leaving:** a page's request still on its way when someone logged out could sign them back in as a guest.

**Fewer failed runs.** The tests that failed now and then, each found and fixed, none removed: port 443 already taken on GitHub's machine (reproduced; each such test now has a network of its own), stamps that were good by chance (1 in 362), two that didn't wait or look right, and the log-out above, which was a real fault. After a merge, what already passed on the pull request with the very same files isn't run again; a tag still runs everything.

Tests: `tests/pc/pc_long_answer_test.py` (new: the real Reticulum and LXMF), `tests/mp/lora_sealed.py`, `answers_again.py`, `presence.py`, `password_cost.py`, `stamps.py`.

## 1.0.0-beta.167

**What you print has two QR codes: ID and ADDRESS** (Rodrigo, 30 Dec: his app expected an address, the receipt only had the key).
- **ID** is your key, to keep: a Stump's welcome page takes it to bring you back.
- **ADDRESS** is for anyone: FireFly, as it is today, adds you from it (Chats, +). It's the link LXMF apps use, `lxma://`, with your address and your public key.
- **Paper and receipts:** both on one page, with a line to cut along: keep the top, give away the bottom.
- **Labels:** two in the same print, one of each. On the small one, ADDRESS holds the address alone (`lxmf://`): the whole link is too fine for a label printer at that size.

Tests: `tests/pc/pc_own_key_test.py`, `tests/e2e/key_test.js`.

## 1.0.0-beta.166

**The address on a printed key can be used** (found on Rodrigo's first receipt, 30 Dec).
- **Your address is written as every app writes it:** 32 characters, 0-9 and a-f. beta.165 printed it as a list of numbers, and showed it so on the welcome page when a key was read. The key itself, its QR code, its text and its file were right.
- **The browser's date and page address are no longer printed around the sheet.**

Test: `tests/pc/pc_own_key_test.py`.

## 1.0.0-beta.165

**Your own key, in and out** (Rodrigo, 22 and 30 Dec; Part B of the sealed messages). On the secure page (HTTPS) only.
- **"Use my own key", on the welcome page.** A key from FireFly, Sideband or another Stump: scan its QR code, give its file, or paste its text (typed from paper is fine). Come in as a guest with it, or create a profile that uses it: the same address, so the same 🔒 conversations. Leaving takes it out of the browser.
- **"Leave with your key", in your profile,** after your password; "Log out" offers it first. Print it, save it, copy it, or show its QR code. For profiles only: a guest's key stays in the browser, as before.
- **Printing** on paper (Letter, A4), receipts (80 and 58 mm) and labels (4 × 6 in, 2¼ × 1¼ in): the QR code, the name, the key as text, the address and how to come back; the small label has the code, the name and a short warning. Receipts and most labels fade: the page says so.
- **One format for all:** the QR code and the text are the key alone, as Sideband writes it; the file is Reticulum's and FireFly's. No passphrase: **whoever holds it is you**, and every screen and sheet says so.
- **The Stump never sees it.** The page makes the text, the QR code and the sheets itself (`web/key.js`, loaded by those two pages, not by the chat).
- Scanning works where the browser reads QR codes: Chrome on Android and on a Mac. Firefox, Safari, iPhones, and Chrome on Windows and Linux: the file or the text.

Tests: `tests/pc/pc_own_key_test.py` (the whole trip in real browsers, each printed size), `tests/e2e/key_test.js`, `tests/mp/portal.py`.

## 1.0.0-beta.164

**A first message says where it comes from** (Rodrigo, 29 Dec; `claude/design-frontier.md`).
- **"alice, at this Stump", inside the message.** Someone's first DM to a FireFly on LoRa came from an address that says nothing of their Stump: the app showed it among its other contacts until it had asked. It's now said in the sealed message, signed by the Stump for that reader: nobody else sees it, and it can't come late or get lost on its own. It takes about 100 bytes of the first packet, once a day at most for each app. Not in the person's announce, which everyone in range hears: a Stump never says who's in it.
- **Asking who someone is no longer puts you in a room.** An app asks `/key` by itself, of Stumps its owner may never have opened, and showed up in their room. Every other message still does.
- **A page's background texture covers the whole page again** (since 1.0.0-beta.163 it stopped where the text did; seen only with a pack that adds one).

**The Canopy pack** (`packs/canopy-pack` 1.1, a gift made with Gemini): a look studio in `/admin`, in the three languages, with a live preview. Colours, fonts, textures, tile layout, and seven kinds of home page. Nothing changes before Apply; Reset gives back the look and the home page you had.

**The documentation, brought up to date:** sealed messages, the welcome page and what's been tested in the README; the threat model said DMs are kept in the clear; the guide for app builders gains `/sync`, `/key` and sealed DMs over LoRa.

Tests: `tests/mp/arrives_once.py`, `tests/mp/who_is.py`, `tests/mp/canopy_pack.py`, `tests/e2e/e2e_test.js`, `tests/pc/pc_lossy_test.py`.

## 1.0.0-beta.163

**Opening a Stump over LoRa: one question instead of several** (Rodrigo, 29 Dec; `claude/design-sync-over-lora.md`).
- **`/sync`:** an app gets its room, who's here, the other rooms, the billboard's count and newest title, and whether voice notes go over LoRa, in that order, in two packets at most. It says what it already has, and gets only what changed: often one short line. A lost packet is asked for again alone. For the apps to use; nothing goes out unless asked.
- **Answers first:** someone waiting at their screen gets their answer before the rooms' lines and what goes between Stumps, which they waited behind. Not for ever: after four answers, one of the others goes.
- **The loading screen and the welcome page follow the theme.** They kept the browser's black text, unreadable on a dark theme, and white page. Every page now starts from the theme's colours, so a new one can't forget them.

Test: `tests/mp/sync_lora.py`.

## 1.0.0-beta.162

**Private messages arrive, once, when things get lost on the way** (Rodrigo, 28 Dec: one whole assessment; `claude/review-delivery-2026-12-28.md`). Tested with real pages and Stumps over an air that loses packets on purpose, now a test of its own (`pc_lossy`).
- **From a browser to an app on LoRa, sent again is another packet.** A sealed DM without a receipt was sent again as it was, and every Reticulum node drops a packet it has already seen: lost once behind another Stump, it never arrived, and with only its receipt lost, ⏳ stayed. The page now seals the same message a few times more: the app shows it once.
- **A Stump that restarted has forgotten the way to an app:** the way is asked for again with each resend. A DM kept for someone the Stump no longer knows also asks for them, once in 10 minutes, a few in all.
- **The answer to `/key` is alone in its message**, as the apps expect. The first one came with the landing line in front, and the app waited for nothing.
- **The same message sealed again by an app shows once**, not each time.
- **After a refresh, a conversation with someone on LoRa is in its order.** It showed all of yours, then all of theirs.
- **An answer from the Stump that doesn't come back:** a sealed DM is posted again by itself, and is still one DM. One that really can't leave puts its words back in the box.
- **⏳ until the app's receipt**, also for a DM that was kept first: it was said arrived as soon as it left. This browser remembers who is on LoRa, so a long text is cut to size even when the Stump doesn't know them yet.
- **A guest keeps their chosen name when the Stump restarts** (Rodrigo, 28 Dec): the page gives it again, for the same key. A name that's a profile's, or taken meanwhile, stays theirs.

Tests: `tests/mp/arrives_once.py`, `tests/pc/pc_lossy_test.py`.

## 1.0.0-beta.161
**Voice notes to LoRa are off until an admin turns them on** (Rodrigo's bench, 28 Dec: they sound bad). In `/admin`, On the air: none (now the default), Codec 2 or Opus. The sender is told why a note doesn't go. Texts to LoRa, and voice notes over Wi-Fi and between Stumps on Wi-Fi, are as before. Better sound over LoRa: later.
A Stump whose On the air settings were saved since beta.158 keeps what was ticked then.

## 1.0.0-beta.160
**An answer to an app on LoRa is sent again until its receipt comes** (Rodrigo's bench, 28 Dec: "who's here" on three Stumps, one answered at the second try). It went once: lost on the air, the app waited for nothing.
- The Stump's answers (`/people`, `/names`, `/key`...) and unsealed private messages, when they fit one packet: again after about 10, 20 and 40 seconds, then no more. The same message each time, so an app shows it once.
- A room's lines go once, as before.
- `/people` now always fits one packet. It could take 900 bytes, which needs a link over the radio. On a busy Stump: fewer names, then `[PEOPLE] +12`.

## 1.0.0-beta.159
**After a restart, a Stump answers and names the people it knew** (Rodrigo's bench, 27 Dec).
- A board keeps its routes across a restart, but not the keys. It had the way to a phone on LoRa and not its key: every answer to it was dropped, with nothing said, until the phone announced itself again. The key is now read from the signed announce kept with the route, and its signature is checked again.
- The same for names: a phone that wrote first showed as `mesh-98cd`, and another Stump as a person, `mesh-2f67`. They now come back under their names, and a Stump as a Stump.
- Someone who did come in as `mesh-xxxx` takes their name as soon as it's heard, and the two conversations become one. They kept it for good until now.

**Answers from Sideband and NomadNet reach a browser.** Both write in one packet only to an address whose announce has a ratchet key, else over a link (read in their code, reproduced with the official Reticulum 1.6.2 and LXMF 1.3.2), and nobody can answer a link for a browser: every answer was lost, even one word. The page's announce now has one (its own key again: nothing changes in the seal). Up to one packet, about 290 bytes; a longer one still needs a link, and doesn't arrive.

**Apps on Reticulum 1.6.2 take a browser's announce.** That version refuses an announce without a stamp (proof of work), and a browser's had none: sealed DMs with such an app failed. The page now makes one, once per identity, in the background, and keeps it: about 3 seconds on a computer. Until it's made, those apps can't answer.

**Asked by Team FireFly Android, for apps on LoRa:**
- `/key bob`: who bob is, on the Stump's word. His announce, then `[KEY] bob <address> page` (in a browser), `app` (on LoRa), `?` (being asked: again shortly) or `-` (no key, or no way to him). The app can seal from the first message, and to the right person.
- `/people`: everyone on the Stump, whatever their room, `*` for away, in one message of 900 bytes at most; `[PEOPLE] +12` last when there are more. Only when asked: nothing more on the air by itself.

## 1.0.0-beta.158
**Voice notes sealed end to end** (Rodrigo, 25 and 27 Dec). Until now a voice note went unsealed, even in a 🔒 conversation, and one to someone on another Stump arrived without its sound, though its sender was told it was sent.
- **Between browsers, on one Stump or across Stumps:** the note is sealed and signed like a text DM, and the Stumps can't open it. The browser that plays it checks who signed it and how long it really is.
- **To someone on LoRa** (FireFly, Sideband or any LXMF app): sealed, in Codec 2, in numbered pieces of one packet each. The next piece leaves when the last one's receipt is in. An app that puts the pieces together plays one note; another plays each piece (about 1.7 s).
- **From an app on LoRa:** pieces sent the same way become one note on the page.
- **Your own notes come back** after a refresh, as your texts do: a copy sealed to you, the same 60 messages and 72 hours.
- **/admin, On the air:** voice notes to LoRa in **Codec 2** (the default, about 13 s of radio for 15 s of voice at SF8 / 125 kHz), in **Opus** (about 70 s; only for apps that put the pieces together), or **none**: the sender is then told. The setting is that of the Stump whose radio is used. It can't see inside a sealed message, so it guides the chat's own page, not a modified app.
- To someone on a Stump older than this one: refused, and said, instead of arriving without its sound.

**From one LoRa app to another:** after a first `/msg bob` through the Stump, the app is told bob's own address, so what follows can go to him directly, sealed from the Stump. The first message still isn't.

Not yet: a browser on plain HTTP (not secure, as before). A voice note an app sends through the Stump with `/msg` isn't sealed from it.

## 1.0.0-beta.157
**Every Stump is listed again, whatever the room** (Rodrigo's bench, 27 Dec). Since beta.153 a Stump that says it's one in its announce was listed only from the room it sits in (`#wifi-mesh`). It was connected all along, only not shown. The chat's list of users now has every known Stump, for the page and the apps. `/names` and the rooms' counts are as before.

## 1.0.0-beta.156
**Sealed DMs between a browser and the apps on LoRa** (E5, `letters.py`; Rodrigo, 25 and 26 Dec). Until now a DM between a browser and an app on LoRa could be read by the Stump.
- **To the app:** the page seals with the key in the app's own announce. The Stump passes it on as one Reticulum packet it can't open, and the app gets an ordinary LXMF message from the writer's own address, with a signature it checks itself. FireFly, Sideband or any LXMF app.
- **From the app:** it answers to that address. The Stump hands the packet to the browser as it came; the browser opens it, checks who signed it, files it in their conversation, and signs the receipt: the app says "delivered" when it was opened.
- ⏳ on a message sent by radio until the app's receipt comes. Without one it's sent again three times, then when the app is heard again, for 72 hours.
- **Long messages** (over 287 bytes) go in pieces, one after the other (Rodrigo, 26 Dec).
- **LoRa preferred is LoRa, on Wi-Fi or not, and now with its 🔒.**
- **Across Stumps** too, when the app is on another Stump's radio.
- **Light on the radio:** a person's address is told only to the app that needs it, once in 6 hours. An app that writes `/msg nick ...` to the Stump is told nick's address, so what follows can be sealed.
- Not yet: voice notes, and a browser on plain HTTP (not secure, as before).

**The 2 % cap on relayed announces applies on the Heltec** (from PR #171). It's worked out from the radio's bitrate, which its interfaces never gave: the cap was off. It now comes from the radio's settings (SF, bandwidth, coding rate). Its wait was also wrong on a board, whose numbers are too coarse for today's date in fractions of a second. An announce over the cap now waits its turn for the radio, as in Reticulum, instead of being lost there when the Wi-Fi had already taken it. After a restart a Stump now knows the others by the names it had kept, instead of `mesh-xxxx` until their next announce. The flood protection of PR #171 isn't in this release.

**Key answers signed by the Stump**, when asked with a random number: `GET /rrc/key?nick=...&n=...` adds `"sig"` (`docs/REFERENCE.md`). For the apps, on plain HTTP.

## 1.0.0-beta.155
**An open chat page shows what's written after a Stump restarts** (Rodrigo's bench, 26 Dec, on qwerty: three DMs of five stayed hidden until a refresh; cause found by Team FireFly Android). A Stump numbers its messages from 1 again when it starts. A page left open kept its old count, asked only for what came after it, and hid the rest, in rooms too, without a word. `/rrc/poll` and `/rrc/send` now carry `"boot"`, another value at each start: when it changes, the page starts its count over. What it already shows stays, and is no longer mistaken for a new message with the same number (its ⏳, its time, its voice note).

Apps can use `"boot"` the same way (`CLIENT_QUICKSTART.md`).

## 1.0.0-beta.154
**An app's key is kept when it leaves, like a browser's** (`rrc._past`; Rodrigo's bench, 26 Dec: the padlock went when the phone moved to another Stump). It was forgotten after 5 quiet minutes, and the other Stumps, asking again, were told there was none. It's now kept up to 72 hours: the thread keeps its 🔒, and a DM sent meanwhile waits, sealed, until the app is back with its key. Kept under the key's own address, not the app's place on the Wi-Fi, which someone else may have the next day.

**LoRa preferred is LoRa** (said by Rodrigo, 26 Dec): someone whose app prefers LoRa isn't shown as sealed because of their Wi-Fi key, on Wi-Fi or not. As before; now tested. Sealed DMs to apps over LoRa are the next step.

## 1.0.0-beta.153
**A loading screen while a Stump meets the others** (`arrivals.py`; design approved by Rodrigo, 24 and 25 Dec). People could enter the chat before their Stump had found its neighbours, and run into errors. After a start, the welcome page and the chat now wait: "This Stump is synchronizing with its neighbours", with each Stump by name, ⏳ then 🪵. It opens by itself when every Stump that answered on its Wi-Fi is connected, when nobody is there (about 14 s), or after 30 seconds at most. A chat already open shows the same screen over it, then goes on, what was being typed included. In French, English and Spanish.

**Only the browser's chat waits.** Apps, LoRa and everything a Stump relays go on: two FireFlies too far apart write to each other through a Stump while its screen is up (tested). Home, files, billboard, tools and `/admin` stay open.

**Stumps find each other sooner** (`discovery.knock_loop`): the first look around is after 5 seconds instead of 15, then twice more in the next 20, and when someone new is at the door. Three computer Stumps started together were connected in 11 to 12 seconds. After a power cut, a board can still hold its introductions for about a minute: the chat opens at 30 seconds with that Stump ⏳.

**A Stump that comes later** is in the list with ⏳, then 🪵, with a line in `#main` for each: "LaBuche is joining, synchronizing…", "LaBuche is connected." One that comes and goes is said once an hour.

**A Stump says it's one along with its name** (`"s"` in its LXMF announce). It could be listed as a person until its beacon came.

**The waiting area** (`rrc_mesh._hold_newcomer`): a message from someone who was never heard announcing waits, out of the rooms, lists and DMs, until their introduction is in. It's asked for at once; after 30 seconds they come in as `mesh-xxxx`, as before. Nothing is lost, and someone already known never waits.

A signature that couldn't be checked when the message came is checked then: a forged one is dropped (it was taken, on an open Stump).

**A profile no longer gets lost between two Stumps of a chain that just met**, now and then: a Stump's first message was refused as "not signed" when its beacon had come before the introduction of its message address. The beacon's key, already checked, is now kept for both.

**`/nick` counts as a chat line** (Rodrigo, 25 Dec): 3 at once, then one every 2 seconds. Each change is said in the room and told to the Stumps where someone writes with that person, and nothing limited it.

**Packs** (Plugin API 6): `stump.ready()` and `stump.stumps()`. Bavard 1.8 stays quiet until the Stump is ready, and doesn't start a play with a Bavard whose Stump is still arriving.

**`/admin`, starts card:** how long each start took to synchronize, and which Stump was last.

Tests: `tests/mp/arrivals.py`, `tests/pc/pc_arrivals_test.py`.

## 1.0.0-beta.152
**Stumps that meet on a Wi-Fi introduce themselves at once** (`door._met`, `chain.road_event`; Rodrigo's bench, 25 Dec: qwerty and macOS each listed the other as a person, and macOS's lines were missing from qwerty's `#bavard`). A Stump says it's one 5 seconds after starting, but it knocks on the other Stumps' doors at 15: that first word left with nobody at the door, and the next came half an hour later. It's now said when a Stump answers the knock, one introduction for all who did, and again when one that left comes back. On that Wi-Fi only, nothing on the radio. The lines Stumps send each other (`[ROOM] ...`) no longer show as chat when the sender isn't known yet.

**The whole list between Stumps on Wi-Fi** (`rrc_mesh._tell_people`; approved by Rodrigo, 25 Dec). A Stump told the others only who was in the rooms they share: people in its `#main` were nowhere, and going there looked like leaving. It now sends one list, everyone with their room and 🌙, in place of a list per room: `LaBucheOnS3@LaBuche #lora-mesh`. The other Stumps see who is in your `#main`, never what is said there. Changes are grouped, one list every 30 seconds at most: with ten Stumps and someone moving every 5 seconds, about 15 small messages a minute from each. Never over LoRa, where the lists per room stay as they were. Both Stumps need beta.152.

**Away means not looking** (`rrc.looking`). A phone on its charger goes on asking for news with its screen locked, so it never showed 🌙. The page now says when it isn't on the screen (locked, another app, another tab): away after 2 minutes, and here again as soon as it's back. A DM that reaches a page nobody is looking at keeps its ⏳.

Tests: `tests/mp/whole_list.py` (ten Stumps), `tests/mp/presence.py`, `tests/pc/pc_sealed_dm_test.py`.

## 1.0.0-beta.151
**Here, away, gone** (design approved by Rodrigo, 25 Dec; `rrc.is_away`, `rrc.goodbye`, `rrc_ui.presence`). Being quiet isn't being gone: a locked phone was dropped after 5 minutes, while someone who had closed the page stayed listed as long. Someone in a browser is now 🌙 away after 2 quiet minutes, still listed and still written to; gone after 30, or half a minute after closing the page (a refresh doesn't count), or on logging out. A DM to someone away says ⏳ until they've read it. A guest who comes back has their nick and room again. Nothing is said in the rooms, and nothing more goes over LoRa. Apps and people on LoRa come and go as before.

**The list is the whole Stump's**: everyone here, your room first, the others with their room (`#salon`), then the people on other Stumps. Before, someone in another room of your own Stump wasn't listed.

**The padlock no longer goes with the person** (`rrc._past`). When someone left, their key was forgotten: the thread went ⚠, and a DM they had sent could no longer be checked, so it stayed closed on a new device (Rodrigo's bench, 25 Dec: a guest's DM, after logging into the profile on the laptop). Their public key is now kept up to 72 hours. Between Stumps too: a conversation with someone who left theirs stays, and a DM to them waits there.

Tests: `tests/mp/presence.py`, `tests/mp/sealed_across.py`, `tests/pc/pc_sealed_dm_test.py`, `tests/pc/pc_portal_test.py`.

## 1.0.0-beta.150
**Two browsers of one computer are two guests, always** (`barkeep._visitor`; Rodrigo's bench, 24 Dec: a normal window and a private one were the same guest, and a `/nick` in one renamed the other). A browser that had passed the portal but had lost its visitor cookie was known by its address, which both share; sealed DMs suffered too, one's key replacing the other's. The portal's cookie now carries the guest's own ID, so a browser says who it is even then, and is never known by its address. The Stump says so in its log when it happens. How the cookie got lost on that bench isn't known yet.

**A conversation between Stumps follows a new nick** (`rrc_mesh._tell_rename`; same bench: the padlock between two guests was gone). After a `/nick`, the other Stump still had the old name: the thread showed ⚠ and the next DM was refused. The Stumps where someone writes with that person are now told at once, and the contact, its key and the conversation go on under the new name. Only those Stumps: light on LoRa. Both Stumps need beta.150.

**A browser no longer takes over the nick of an app at the same address** (`barkeep._move_in`).

Tests: `tests/mp/portal.py`, `tests/mp/sealed_across.py`, `tests/pc/pc_sealed_across_test.py`.

## 1.0.0-beta.149
**Times in the chat don't move any more** (`rrc_ui.stamp`; Rodrigo's bench, 24 Dec: the same messages read 16:15, then 16:16 after leaving the conversation and coming back). The rule of 10 Dec: the Stump counts, the reader's clock says the time. The page now works a line's time out once, when the line reaches it, instead of at every drawing. The DMs and voice notes you send have a time too, from your own clock.

**A DM kept for someone who's away says so on the message itself** (`rrc.waiting`). The ⏳ was a line written once, gone when the conversation was opened again, delivered or not. It's now on the message, still there after leaving the conversation or a refresh, and goes by itself once it's delivered. Only for DMs kept by your own Stump, not by another one.

**A kept DM shows when it was written**, not when it was delivered: one that waited three hours looked new. Its 72 hours count from then too, on the Stump's own count, whatever the admin does to its date. Kept on the SD card across a restart, it shows when it was delivered, as before: the Stump can't tell how long it was off.

Tests: `tests/mp/sealed_dm.py`, `tests/pc/pc_sealed_dm_test.py`.

## 1.0.0-beta.148
**The DMs you sent are still there after a refresh or a login on another browser** (`rrc.keep_sent`, `rrc_ui.py`; Rodrigo's bench, 24 Dec: after a login from the phone to the Mac and back, only the DMs received were there). The Stump kept a DM for its reader only. Now the page also gives it a copy sealed to your own key, which it can't read, kept with the DMs you received and by the same rules: one queue of 60, the oldest out first, and 72 hours. Not on plain HTTP, where there's no key to seal with, nor for voice notes.

**A page left open across an update loads itself again** (`newRelease`; Rodrigo's bench, 24 Dec: the Mac's page from before beta.147 gave its key the old way, which is refused, and the phone showed the DM as not secure). Once per release, and not while something is being typed, recorded or sent. Pages already open when a Stump goes to beta.148 don't know this yet: refresh them once by hand.

**A sealed DM that came before its sender's key was known opens by itself** once the key is there; it stayed closed until a refresh.

**A missed beacon no longer keeps a DM between Stumps unsealed** (`rrc_mesh.remote_key`): a Stump asked for someone's key only after hearing the other Stump's beacon, up to half an hour later. It asks right away now.

**The longest DMs fit once sealed** (`rrc.SEALED_MAX_LEN`, 1,900 instead of 1,400): 400 characters of Chinese or Japanese, or of joined emoji, were cut on the way and couldn't be opened. Both Stumps need beta.148 for these.

Tests: `tests/mp/sealed_dm.py`, `tests/mp/sealed_across.py`, `tests/pc/pc_sealed_across_test.py`, `tests/pc/pc_portal_test.py`.

## 1.0.0-beta.147
**Sealed DMs between Stumps** (E4 part C; `rrc_mesh.remote_key`, `rrc.remote_key`, `rrc_ui.py`; order agreed with Rodrigo, 24 Dec). A DM to someone on another Stump (`rod@LaBuche`) is now sealed from browser to browser, with the same 🔒 code on both screens. Their key is asked of their Stump when the DM is opened (⏳ meanwhile), not sent with every names list: light on LoRa. A DM typed at once waits for the key. Both Stumps need beta.147; with an older one the DM goes unsealed, marked ⚠, as before. If the person isn't there any more, their Stump keeps the DM sealed until they're back.

**Stronger sealed DMs**: a browser proves the key it gives is its own (`rrc.prove_key`); a sealed DM signed by someone else than the name it came under isn't shown; the same sealed DM received twice shows once. Update every Stump.

**After a refresh, sealed DMs open** (`rrc_ui.py`): the page could read its DMs before its own key was ready, and left them closed ("open this chat over HTTPS"). They're opened as soon as the key is there.

**A page left on `/profile` goes back to the portal** once the profile logs in somewhere else (Rodrigo's bench, 24 Dec), as the chat already did.

Tests: `tests/mp/sealed_across.py`, `tests/mp/sealed_dm.py`, `tests/pc/pc_sealed_across_test.py` (two Stumps, two browsers), `tests/pc/pc_portal_test.py`.

## 1.0.0-beta.146
**Security: the language switch only goes back to a page of this Stump** (`barkeep._r_get_lang`, `webtext.local_path`). The address it returns to is checked; anything else goes to the home page. Found in our own review, 23 Dec. Update every Stump.

Test: `tests/mp/web_fuzz.py` (fails on beta.145).

## 1.0.0-beta.145
**One session per profile** (`barkeep._log_in`, `rrc_ui.py`; Rodrigo's bench, 23 Dec: logged in as qwertyOnWrover on the laptop and then on the phone, both stayed logged in, two screens writing as one person). Logging in now ends the profile's other sessions; on the other device the next poll says so, the page drops its copy of the identity and goes back to the portal. A new password in `/profile` reads the locked identity from the session it's in (`/portal/mine`) instead of logging in again, so it doesn't end its own session.

**The starts card: a start's date once the clock knows it** (`keepalive.clock`, `admin_web._started_ago`; Rodrigo's bench, 23 Dec: every line of qwerty's said "started at least 236432 h ago"). A board powers on with its clock at 2000 and its clock is set later in the run (the chain, `/admin`); beta.144 dated each start when it began, so in 2000, about 27 years before today's date. A run's start is now dated once the clock shows a real date, worked out from its uptime; a start with no real date (those of beta.144 included) shows no "ago".

Tests: `tests/mp/portal.py` (a new login ends the other session, its poll says so; `/portal/mine`), `tests/pc/pc_portal_test.py` (the first browser's page back at the portal when the second logs in), `tests/mp/keepalive_boot.py` (a run started before the clock was set: dated once it is; a start dated 2000: no "ago").

## 1.0.0-beta.144
**The welcome portal, and profiles that carry their identity** (the end-to-end plan, E4; `rrc_ui.render_portal`, `barkeep._r_portal`, `profiles.py`, `web/e2e.js`; Rodrigo, 22 Dec; design: the E4 design doc, final draft). `/rrc` opens on a portal before the chat:
- **Continue as a guest** (one tap, the default): named `firefly-xxxx` (was `guest-xxxx`; `/nick` still works), with an identity made in the browser for sealed DMs, reused as long as the browser keeps the Stump's cookie. Nothing is kept: a guest can't register that identity later (the chat's "Create a profile" goes back to the portal, anew).
- **Log in** or **Create a profile**: an identity and a profile are made together, at the start.
- **On plain HTTP: the guest only**, the chat as before (DMs unsealed, not secure), with a link to the secure page when there is one. Profiles are HTTPS only: their session cookie is `Secure`.

**The password never reaches the Stump.** The browser derives from it a login value (PBKDF2-SHA256, 50,000 rounds, salted with the nick), the only thing sent, and an unlock value, which locks the person's identity (AES-GCM). The Stump keeps the login value's hash (as it hashed passwords), the locked identity and its public key; the chain carries them with the profile. Logging in from any browser hands the locked identity back, unlocked there and held non-exportable: the same identity in every browser. A new password (`/profile`) locks the same identity again. The admin's reset (`/admin` → *Registered profiles*) turns the new password into a login value in the admin's browser (a small SHA-256 in `e2e.js`, so plain HTTP works too) and drops the identity: the next login makes a new one, and contacts see the key change. `/profile` has no form posting a password any more.

**A fresh start for profiles** (Rodrigo, 22 Dec: "we can afford it"): profiles from before (a hash of the typed password) are removed when the Stump starts and refused from older Stumps of the chain; their nicks are free again, first come first served, and their credits go with them.

**The starts card says when** (`/admin` → *Starts and restarts*; Rodrigo, 22 Dec): each run is listed with how long ago it started, by the Stump's own clock. On a board, "at least": its clock carries on from its last save after a power cut, so the time it was off isn't counted.

Tests:
- `tests/mp/portal.py` (new; fails on beta.143): the portal on HTTPS and plain HTTP; a guest past it; register and log in with a login value and the identity locked; a password as typed, no identity, plain HTTP: refused; a new password; the admin's reset and the next login's new identity, once; leaving; `/profile` without password forms.
- `tests/pc/pc_portal_test.py` (new; Chromium against a computer Stump on HTTPS): register, a wrong password, the same identity from another browser, the password in no request and not on the Stump, a guest's sealed DM opened, a new password and a third browser, a guest back to the portal, plain HTTP guest only.
- `tests/e2e/e2e_test.js`: the login value (WebCrypto and the built-in SHA-256 agree with Node's), lock, unlock, a wrong password, re-lock, keys held non-exportable.
- `tests/mp/profiles_store.py`: version 2 (the locked identity carried by the chain, older records refused, the fresh start); `password_cost.py` through the portal; `pc_two_stumps_test.py`: a version-2 profile crosses the chain whole and can't log in on plain HTTP; `pc_sealed_dm_test.py` and `sealed_dm.py` past the portal; `keepalive_boot.py`: when each start began.

## 1.0.0-beta.143
**A board no longer says "couldn't write addresses.json" at every start** (`discovery._write_addresses`). Since beta.140 a Stump writes its addresses to `addresses.json` for Arborist, on a computer only; on a board the check for a computer (`import stump_host`) failed, and the failure was printed: `[discovery] couldn't write addresses.json: no module named 'stump_host'`. A board now returns before it, saying nothing; a computer's real write failures are still printed.

Tests: `tests/mp/door.py`: on a board, nothing written and nothing said (fails on beta.142).

## 1.0.0-beta.142
**A board allows 20 connections at once** (`conn.py`; Rodrigo, 22 Dec, from the measurements). Since beta.138 a board has 32 sockets, but the web server still allowed 10 at once, 6 per address, 8 kept and 2 kept per address: two browsers of 6 each went past 10, and a chat tab and a second tab on one phone pushed each other's kept connections out. Measured with `bench/tls_hold_client.py` on the running Stump, HTTPS on 443, 4 minutes: a WROVER (qwerty) and an S3 (LaBuche) each held 20 of 20; at 30 the WROVER held 23 (trouble from about 24), the S3 25 (from about 28). A board's limits are now:

| | before | now |
|---|---|---|
| `CONN_MAX` | 10 | 20 |
| `CONN_PER_CLIENT` | 6 | 6 |
| `CONN_KEEP_MAX` | 8 | 16 |
| `CONN_KEEP_PER_CLIENT` | 2 | 4 |

"Busy" (the short deadlines) now starts at 15 open. A computer Stump's are unchanged (128, 16, 120, 2). Each can still be set in `config.py`.

Tests: `tests/mp/conn_limits.py` checks a board's and a computer's limits with nothing in `config.py`; `tests/mp/https_own_ca.py`: a third connection from one address is kept, a fifth isn't (both fail on beta.141).

After installing it, remove the bench lines (`# bench, 22 Dec`) from qwerty's and LaBuche's `config.py`.

## 1.0.0-beta.141
**A computer Stump serves HTTPS with its certificate** (`stump_tls.py`). Rodrigo's Mac, 21 Dec: Arborist put the certificate in `~/Stump/tls/`, but the chat stayed "not secure". The Stump read the certificate and key and handed Python's `ssl` their bytes, as MicroPython takes them; Python's takes file paths, read the certificate's text as a file name, and the Stump logged "HTTPS off: certificate or key rejected" and served plain HTTP only. On a computer it now gives the files' paths. Boards are unchanged.
- Correction to beta.140: the key Arborist writes is readable by its owner only, as the Provisioner's (Chrome writes the files so; seen on the Mac), not "the computer's usual permissions".
- The CI's Linux runners let the tests open port 443 (`ip_unprivileged_port_start`), so the new test runs there.

Tests:
- `tests/pc/pc_https_test.py`: a computer Stump with a certificate from a test CA (`--issue-cert --pc`): its log says "HTTPS on 443"; a client trusting only that CA gets the chat over HTTPS and a poll on the same kept connection; `/ca.pem` is the CA. Against beta.140 it fails as on the Mac ("certificate or key rejected", connection refused). Skipped where port 443 can't be opened.

## 1.0.0-beta.140
**HTTPS for the Stump on a computer, from your CA, in both tools; your CA's files said plainly** (`provisioner.py`, `scripts/arborist/page.html`, `scripts/arborist/repl.js`, `discovery.py`). Rodrigo, 21 Dec: the Mac's Stump had no way to get a certificate (both tools spoke only to a board over USB), and `--install-cert` given `ca.pem` and `ca-key.pem` answered "the certificate only has wildcard names ()".
- **`--issue-cert --pc [FOLDER]`** (the Provisioner; `~/Stump` by default): asks the running Stump its addresses (`STUMP?`; else this computer's address), makes its certificate from your CA, writes the certificate, its key (readable by its owner only), `info.json` and `ca.pem` in the folder's `tls/` (what a board keeps in `/tls`), and touches `.updated`, so a running Stump restarts with it: HTTPS on 443.
- **Arborist, the same** (both tools do the same, Rodrigo, 21 Dec): *Give the Stump on this computer one*, beside *Give it a certificate*. You choose the Stump's folder (Chrome or Edge); a page can't ask a Stump its addresses, so:
- **A computer Stump writes `addresses.json` in its folder** (name, addresses), at start and whenever they change (`discovery.py`). Boards don't.
- **Your CA's own files given as a Stump's certificate:** the Provisioner says it's your CA's certificate and points to `--issue-cert`; Arborist's message points to *Give it a certificate*.
- In Arborist, the key the browser writes keeps the computer's usual file permissions (a page can't change them); the Provisioner's is the owner's only.
- `final_firmware/docs/HTTPS_SETUP.md`, `docs/REFERENCE.md`.

Tests:
- `tests/arborist_test.py`: the CA's files refused with the pointer; `--issue-cert --pc` writes the four files for the address, key 600, `.updated`; a folder that isn't a Stump's is refused.
- `tests/arborist/page_test.js`: *Give the Stump on this computer one* with a stand-in folder: a non-Stump folder refused, nothing written; a Stump's folder gets its certificate for 192.168.0.196, key, info, CA, and `.updated`.
- `tests/arborist/repl_test.js`: the CA message's new wording.

## 1.0.0-beta.139
**An unplug isn't a failure; a record of every restart; no NTP** (`keepalive.py`, `plugins.py`, `admin_web.py`, `discovery.py`, `example_node.py`). Rodrigo's bench, 21 Dec: boards unplugged right after an update came back in safe mode, and restarts could only be told afterwards from ping gaps and Bavard's repeats.
- **A start cut by the power isn't a failed start.** The board knows why it last started (`machine.reset_cause()`). "Power on" (unplugged, a power cut, the reset button; on an ESP32 the reset button reports the same) no longer counts toward a rescue start, and no longer puts packs in safe mode or switches the one starting off. A crash or a hang still does, as before: the watchdog, a crash the Stump noted, or the chip restarting itself (a panic). A computer Stump is unchanged.
- **The restart record:** the last 10 starts, each with why the run before ended (power, watchdog, crash and its message, the chip, asked for, first start) and how long it had been up, at least (saved at 2 min, 10 min, 1 h, then hourly: a power cut can't say when). `/admin` → "Starts and restarts", with the uptime on its line. The log says "[watchdog] up 120 s: a stop from now on is a normal one".
- **Uptime and the last reset in the `STUMP?` reply** (`"up"`, `"reset"`): every Stump's from a laptop, no cable.
- **No NTP at boot.** The clock is the Stump's own cadence and the admin's Set or Override in /admin (decided 10 Dec); the boot's `ntptime` call was a leftover, and on a board on plain MicroPython it did set the clock. Comments and two Provisioner lines that still spoke of NTP corrected.

Tests:
- `tests/mp/keepalive_boot.py`: each reset cause (power on five times in a row: still normal; the watchdog, a panic, a crash noted: counted), the record (why, kept 10, uptime after a power cut), `/admin`'s card, the discovery reply. Its `FAILURES` line moved to the end (a check after it went unseen).
- `tests/mp/safe_mode.py` (`expected/safe_mode.txt`): a pack starting, and an early stop, each cut by the power: no safe mode, nothing switched off.

## 1.0.0-beta.138
**32 TCP connections at once in both images** (`CONFIG_LWIP_MAX_ACTIVE_TCP=32` in `sdkconfig.stump`). Rodrigo's bench, 21 Dec, on the WROVER with beta.137: the 32 sockets are in (32 UDP sockets, then "too many open"), but TCP stopped at 12 with `ENOBUFS` and memory to spare (heap 4 MB, internal regions 31, 14 and 110 KB free). lwIP keeps its TCP connections in a pool of their own, ESP-IDF's default 16; now matched to the sockets. The build guard (beta.137) checks it's in both images.

## 1.0.0-beta.137
**The images get their own settings again** (`image/build.sh`). Rodrigo's bench, 21 Dec: the WROVER on the beta.136 image (built 21 Dec) held 9 HTTPS connections and opened 10 sockets in all, not 32.
- **Why:** the image build caches MicroPython's folder, its build folders included, since 12 Dec. ESP-IDF keeps a build's saved settings (`build-<board>/sdkconfig`) and takes our `sdkconfig.stump` only for options it doesn't have yet, so a setting changed after 12 Dec never reached the images: `CONFIG_LWIP_MAX_SOCKETS=32` (beta.136), and most likely `CONFIG_LWIP_DHCP_RESTORE_LAST_IP=y` (beta.129; its bench test couldn't tell, the router kept the address by itself). `ssl` (beta.128) did reach them: it comes in through the manifest, not the settings.
- **Fix:** each board's saved settings are removed before it's built, so ours apply every time; after the build, every `CONFIG_…` line of `sdkconfig.stump` must be in the built settings, or the build stops and says which.
- To check after flashing: the socket count (`docs/BENCH.md`; 31 expected after a soft reset) and, for the address, a board off through a router restart on a router that doesn't remember by itself.

## 1.0.0-beta.136
**A busy Stump no longer loses scripts or voice notes; more sockets, to measure** (`rrc_ui.py`, `web/opus.js`, `web/codec2.js`, both images' `sdkconfig.stump`, new `bench/tls_hold_probe.py` and `bench/tls_hold_client.py`). Rodrigo's bench, 20 Dec (beta.134–135 on LaBuche, HTTPS): sealed DMs showed raw and ⚠ until two or three refreshes; voice notes said "not sent — connection problem".
- **Why, from the code:** on opening, the page fetched three scripts at once (`e2e.js`, `codec2.js`, `opus.js`) besides polling, so Chrome opened up to 6 connections; a CAM board takes 6 from one address and 10 in all, and answers the rest `503 busy`. A script lost that way stayed lost: no `e2e.js`, no sealing; no voice engine, no voice notes. On HTTPS each connection costs a handshake (~0.7 s, one at a time), so the limit is reached far more often. And a failed `opus.wasm` load was kept by the engine, so every voice note after it failed until a refresh.
- **The page asks for less, and asks again:** `e2e.js` loads alone; the voice engine (`opus.js`/`codec2.js` and their `.wasm`) only when a voice note is sent or played; a `503` is asked again after 2 s, as the board says (`Retry-After: 2`), up to 4 times. A POST cut off mid-way isn't sent twice.
- **The voice engines** can be loaded again after a failed load.
- **More sockets in both images:** `CONFIG_LWIP_MAX_SOCKETS=32` (ESP-IDF's default 10, which neither MicroPython nor the image set, was every board's real limit; ESP-IDF 5.4+ takes up to 64). `CONN_MAX` and `CONN_KEEP_MAX` stay as they are until measured (Rodrigo, 20 Dec).
- **The measurement:** `bench/tls_hold_probe.py` on the board holds every HTTPS connection open and prints, every 5 s, how many are open and the free memory (MicroPython's heap and ESP-IDF's regions); `bench/tls_hold_client.py` on a laptop opens and keeps N of them, asking on each every 2 s like a browser.

Tests:
- `tests/pc/pc_sealed_dm_test.py`: alice's browser gets `503` twice for `e2e.js` and once each for `opus.js` and `opus.wasm`: it seals all the same, and a voice note goes through to bob, no "connection problem".
- `tests/mp/sealed_dm.py`: the page loads `e2e.js` alone, no script tags.

## 1.0.0-beta.135
**Sealed DMs: a status per thread, and DMs that wait for their reader** (the end-to-end plan, E4; `rrc_ui.py`, `rrc.py` `sealed_to`, `holder_of`, `hold_sealed`, `_held`; `propagation.py` `hold_sealed`, `take_sealed`). Rodrigo, 20 Dec, on the bench with beta.134: after LaBuche restarted, DMs went ⚠ and the code showed only after refreshing a few times. The Stump keeps keys in memory; each browser gives its key back on its next poll, but the page drew the code once, when a thread opened, and sent unsealed while the other key was missing.
- **One status per thread, instead of a mark on each DM** (Rodrigo, 20 Dec), a line above the thread, asked again on each poll until it's 🔒:
  - 🔒 and the code: both keys known;
  - ⏳ waiting for their key: missing on the Stump for now, but this browser remembers it;
  - ⚠ not secure: they can't seal.
- **⏳ stays sealed:** the browser seals with the key it remembers. A sealed DM goes to whoever holds the key it's sealed to (its first 16 bytes, an LXMF address), whatever name it was sent to; nobody here holds it, the Stump keeps it until a browser gives that key, and says so to the sender.
- **The propagation toggle decides where it waits** (Rodrigo, 20 Dec): on, in the propagation store on the SD card (an LXMF message in its propagated form already; it survives a restart, 30 days, the store's limits); off, in memory, just in time (a restart drops it).
- **Opening after a restart:** the sender's key comes from the Stump, else from the keys the browser remembers.
- `docs/REFERENCE.md`, `docs/THREAT_MODEL.md`.

Tests:
- `tests/pc/pc_sealed_dm_test.py`: the status and code on both sides; the Stump restarted mid-conversation: alice's browser gives its key again by itself, her thread says ⏳, her DM is kept sealed; bob back in the same browser gets it, opened; her thread goes back to 🔒 by itself.
- `tests/mp/sealed_dm.py`: kept in memory with the node off, on the SD card with it on and read back after a restart; delivered by key, not by name; a malformed sealed DM refused.

## 1.0.0-beta.134
**Sealed DMs, browser to browser** (the end-to-end plan, E4; new `web/e2e.js`; `rrc.py` `set_key`, `key_of`, `has_key`; `barkeep.py` `/rrc/key`; `rrc_ui.py`). Rodrigo, 20 Dec: DMs sealed between people, as LXMF; visitors who can't seal keep working, their DMs marked not secure.
- **Each browser its own identity:** on a chat over HTTPS, a browser with X25519 and Ed25519 makes a Reticulum identity once and keeps it (IndexedDB), and gives its public key to the Stump (`POST /rrc/key`). The Stump keeps it with the person (in memory: after a restart the poll's `"e2e": false` makes the browser give it again) and works out their LXMF address.
- **Sealed:** a DM to someone here whose key the Stump knows (`GET /rrc/key?nick=`) is sealed in the sender's browser: an LXMF message signed by the sender, encrypted for the recipient as Reticulum does it, sent as `e2e1:` and base64. The Stump carries it unread; the recipient's browser checks the signature against the sender's key (`?addr=`) and opens it. Up to 1,400 characters sealed (a 400-character DM seals to about 1,050).
- **Said on every DM:** 🔒 sealed, ⚠ not secure. A sealed DM this browser can't open says why (another key; chat on plain HTTP; signature not checked: not shown).
- **The key check (Signal's way):** a thread shows a 16-digit code made from both keys, the same on both screens when no one is in between. The first key seen for a person is remembered in the browser; a different one later is said in the thread.
- **Not yet:** DMs to people on other Stumps stay unsealed (next step), and the key isn't yet locked with the profile's password nor saved to carry ("Save my identity").
- `docs/REFERENCE.md`, `docs/THREAT_MODEL.md`.

Tests:
- `tests/e2e/e2e_test.js` (node, with micro Reticulum on CPython): each side opens what the other sealed, signatures checked; refused: another key, tampered, wrong address, unknown sender, a forger; the code the same both ways.
- `tests/mp/sealed_dm.py`: the key route, the poll's flag, LXMF address, a sealed DM carried whole and its ceiling, plain ones cut as before, `/e2e.js` served.
- `tests/pc/pc_sealed_dm_test.py`: three Chromium visitors on a computer Stump: sealed between two, read only in their browsers, unsealed and marked to the third, the same code on both sides.

## 1.0.0-beta.133
**The chat on HTTPS** (the end-to-end plan, E3; `conn.py`, `barkeep.py` `_handle`, `_send`, `_serve`; `rrc_ui.py`). Rodrigo, 19–20 Dec: the whole chat on HTTPS, at most 2 kept connections per visitor; visitors without the CA keep working, shown as not secure.
- **Kept connections:** over HTTPS a connection stays open after its answer and serves the next request (`Connection: keep-alive`). The chat's 2-second polls then reuse it, instead of a full handshake each (~0.7 s on a WROVER, measured 19 Dec; MicroPython's TLS server resumes no session). Limits:
  - at most `CONN_KEEP_PER_CLIENT` (2) kept per address, and `CONN_KEEP_MAX` in all (8 on a board, 120 on a computer), so newcomers still get in;
  - a kept connection idle `CONN_KEEP_S` (20 s) closes, or after 3 s once the Stump is three quarters full;
  - a request whose body wasn't all read, an error, or a response written by hand closes as before.

  Plain HTTP is unchanged: one answer, then closed.
- **The chat over HTTPS:** `/rrc` on plain HTTP tries HTTPS first, as `/admin` does (the browser's `/tls-ok` check, at the address the visitor reached for your own CA). The chat opened over HTTPS stays there instead of going back to HTTP. On HTTPS the microphone opens in the page itself.
- **Not secure, said:** on plain HTTP, on a Stump serving HTTPS from your own CA, the chat works and says at the top that others on the Wi-Fi can read it, with a link to `/ca`, in the visitor's language.
- `docs/REFERENCE.md`: HTTPS now covers the chat.

Tests:
- `tests/mp/https_own_ca.py`: three polls on one HTTPS connection; a request with a body, then the next; HTTP closes after one; a third connection from one address isn't kept; released at the end; the notice on HTTP only.
- `tests/mp/https_voice.py`: the chat tries HTTPS first and is served over it.

## 1.0.0-beta.132
**Your CA in a folder you see: `~/Stump CA/`** (`provisioner.py` `CA_DIR`, `_ca_dir`; `docs/HTTPS_SETUP.md`). Rodrigo, 20 Dec: in the hidden `~/.provisioner/ca/`, `ca.pem` couldn't be installed from Finder on the Mac, nor chosen in Arborist's file picker; he had to move it. `--make-ca` now makes it in `~/Stump CA/`. A CA already in `~/.provisioner/ca/` (1.0.0-beta.130/.131) is still found and used, with a note to move the folder. `HTTPS_SETUP.md` now says it plainly: one CA for all your Stumps, its two files given for each board.

Tests: `tests/provisioner_test.py`: the folder by default, the old one found, the new one once moved, a folder given.

## 1.0.0-beta.131
**Your own CA: what 1.0.0-beta.130 missed** (Rodrigo, 19 Dec: fix it, and review for other misses before building).
- **The Provisioner without `cryptography`:** `--make-ca` stopped with `No module named 'cryptography'`; the Provisioner never needed that package before. Now, when it's missing, the Provisioner makes its own Python environment (`~/.provisioner/venv`) with it, this once (internet), and runs the command again in it. A Homebrew Python refuses a plain `pip install`.
- **The addresses, read reliably** (`provisioner.py` `CERT_ADDRESSES_PY`, Arborist's `boardAddresses`, the same lines):
  - Its own Wi-Fi's address is now worked out as the Stump does it (`chain.ap_ip`). Before, it was read from a hotspot that's off when the board was stopped early.
  - Its address on the shared Wi-Fi is now read after joining the Wi-Fi from `config.py` if it isn't joined yet. Arborist opening the port restarts the board, which is stopped before it joins, so a certificate made by Arborist would have missed that address.
  - A Stump whose Wi-Fi is set but won't join gets no certificate, with a message to check its Wi-Fi.
- **`--issue-cert` restarts the Stump** afterwards, as Arborist does. Before, the board was left stopped at its prompt.
- **The CA folder is hidden in Finder** (`~/.provisioner/ca`): `--make-ca` now says how to reach it from Arborist's file picker.
- `/ca`: the download link no longer uses a style that doesn't exist.
- Docs: the Provisioner's usage lines (`--make-ca`, `--issue-cert`, `--install-cert`); `docs/REFERENCE.md`'s HTTPS section (your own CA, `ssl` in the image, the WROVER's measured handshakes).
- Fixed separately, in the release workflow: `cryptography` installed before the test suite (#151).

## 1.0.0-beta.130
**HTTPS from your own CA, in the Provisioner and in Arborist** (the end-to-end DM plan, E2; `provisioner.py` `--make-ca`, `--issue-cert`, `--install-cert --ca-file`; `scripts/arborist/repl.js` `makeCA`, `loadCA`, `issueCert`, `installInfo`, `boardAddresses`, `putCert`; Arborist's Settings → *HTTPS from your own CA*; `stump_tls.py`; `/ca`, `/ca.pem`; `/admin`). Rodrigo, 18–19 Dec: a local CA; no passphrase on its key; Arborist does what the Provisioner does.
- **Your CA:** made once (EC P-256, 10 years), two files: `ca.pem` and `ca-key.pem` (PKCS#8). The Provisioner keeps them in `~/.provisioner/ca/` (the key readable by you only) and never makes one over another. Arborist hands them to you as downloads. Either tool reads the other's.
- **A Stump's certificate:** for its addresses, its own Wi-Fi's and the shared Wi-Fi's, read off the board. 824 days (Apple refuses more than 825), serverAuth, signed by your CA, and put on the board's `/tls/` with `ca.pem`. Arborist builds it in the browser (WebCrypto for the keys and signatures, the certificate written in `repl.js`).
- **Certificate files from elsewhere:** Arborist puts them on too, as `--install-cert` does.
- **On the Stump:** `/ca` shows how to install the CA on an iPhone, Android, a Mac or Windows, with `/ca.pem` to download (in the visitor's language). `/admin`'s HTTPS card now always shows its addresses (shared Wi-Fi, own Wi-Fi), and with your CA's certificate, any address it doesn't carry and what to do. `/admin` and the recorder move to `https://<the address the visitor reached>` when the certificate carries it, after the same `/tls-ok` check, so a phone without the CA stays on HTTP. A certificate for a name (Let's Encrypt) works as before.
- `docs/HTTPS_SETUP.md`: *Your own CA*.

Checked: MicroPython's TLS serves the two-certificate chain with its PKCS#8 key (TLS 1.2, ECDHE-ECDSA), verified against the CA by a client; OpenSSL verifies both tools' certificates for an SSL server.

Tests: `tests/mp/https_own_ca.py` (new); `tests/arborist/repl_test.js` (the CA, a Stump's certificate, refusals, onto a board's `/tls/`, the Provisioner's CA used by Arborist); `tests/arborist_test.py` (Arborist's CA used by the Provisioner); `tests/arborist/page_test.js` (Make a CA).

## 1.0.0-beta.129
**A board asks the router for its last address back** (`image/boards/*/sdkconfig.stump`, `image/README.md`). After a restart of the board or of the router (an outage, a switch to a generator), the board asks for the address it had before on the shared Wi-Fi, and the router grants it if no one else took it. This keeps its HTTPS certificate (end-to-end DM plan, E2) matching that address without a fixed IP: the router still decides, so two devices never share one. ESP-IDF's `CONFIG_LWIP_DHCP_RESTORE_LAST_IP`, kept in NVS; an erase clears it. Images only (`stump-<v>-s3cam.bin`, `stump-<v>-wrover.bin`); a board running stock MicroPython is unchanged.

## 1.0.0-beta.128
**HTTPS works again on a Stump image** (`image/manifest.py`). The image left out MicroPython's networking bundle, which is what brings the `ssl` module; the TLS engine itself was in the firmware. So a board flashed with a Stump image (`stump-<v>-s3cam.bin`, `stump-<v>-wrover.bin`) couldn't start HTTPS at all: `/admin` over HTTPS and the voice recorder stayed off, and `bench/tls_probe.py` said "no module named 'ssl'". Found on qwerty (WROVER) on 19 Dec. The image now freezes `ssl` (`require("ssl")`), and only it from the bundle.

Measured on qwerty with `ssl` added by hand (19 Dec, `bench/tls_probe.py`): a handshake 0.69–0.84 s, free memory steady; six at once, taken one after another, 1.5–2.3 s each.

## 1.0.0-beta.127
**The same line on a computer's road as on a board's door** (Rodrigo, 18 Dec; `admin_web.py`). `/admin` on a computer said `Stumps: N on the road`; it now says `Peers: N on the road, M of them Stumps`, as a board says `Peers: N at the door, M of them Stumps` (Stumps counted by `discovery.is_stump`, beta.126).

Tests: `tests/mp/admin_interfaces.py`: a board's door and a computer's road give the same line.

## 1.0.0-beta.126
**A Stump that meshes with another is a Stump, on both sides** (Rodrigo, 18 Dec; `discovery.is_stump`, `_stumps`; `admin_web.py`). A board's `/admin` counted as Stumps only those it knocked on itself, so a computer's road (beta.124, no door in its `STUMP?` card, so never knocked on) showed at the door as a peer, not a Stump. Now every address that answered `STUMP?` as a Stump counts, door or no door: with the Mac and the other board on the Wi-Fi, each board shows `2 at the door, 2 of them Stumps`. Nothing changes on the wire; the road still stays out of the card, and who is knocked on is unchanged.

Tests: `tests/mp/door_knock.py`: a computer Stump with no door is a Stump; a bad card or another network isn't.

## 1.0.0-beta.125
**Seams for packs between Stumps (M1.6), Plugin API 5** (`plugins.Api.hello`, `knock_filter`, `auto_open`; `urns/interfaces/door.py` `SEAMS`, `STUMP_MARK`, `refused`; `discovery.KNOCK_FILTER`; `rrc.AUTO_OPEN`). Where a pack like TribeNet steps in; nothing changes without one.
- **`stump.hello(prove, check)`**: with a pack's `prove`, a Stump's knock and its answer to a Stump's knock carry a Stump mark and the proof (up to 64 bytes); the other side's `check(ip, proof)` decides. A Stump that showed a proof and failed is refused at that door: not learned, its packets dropped, until it passes. Covers the boards' doors and a computer's road to the boards (beta.124). Apps say a plain hello and are taken as before. A Stump from before the seam says a plain hello too, so it's taken as an app (Rodrigo, 18 Dec: backward compatible; the new feature once it's updated).
- **`stump.knock_filter(fn)`**: `fn(card)` chooses which Stumps to knock on, from their `STUMP?` answer.
- **`stump.auto_open(fn)`**: `fn(room)` decides whether `#wifi-mesh` (a Stump in no chain with Stumps on its Wi-Fi) and `#lora-mesh` (a radio reachable) open by themselves.
- One pack per seam (a second one is refused at setup).
- `final_firmware/docs/PLUGINS.md` documents the three.

Tests: `tests/mp/seams.py` (new): no pack, nothing changes; a test pack's code on the hello: a Stump with it taken and answered with the code, one with a wrong code refused and its packets dropped until it shows the code, an app and a Stump from before the seam taken as apps, a computer's road the same; the knock filter; the pack stops `#wifi-mesh` from opening and keeps `#lora-mesh` unlisted. `tests/mp/plugin_api.py`: API 5.

## 1.0.0-beta.124
**A computer and a board on the same Wi-Fi meet (M1.5)** (`urns/interfaces/door.py` `StumpRoadInterface`, `discovery._door`, `knock_loop`, `example_node.main`, `rrc_mesh._WIFI_ROADS`; Rodrigo, 17 Dec: option B). A computer Stump with local discovery (AutoInterface) has no door, and a board can't do AutoInterface (no IPv6), so they never met: the boards' knock (beta.119) only knocks on Stumps whose `STUMP?` card shows a door. Now such a computer has a road to the boards on its network, *Stumps on this Wi-Fi*, on the door's port: it knocks on their doors once a minute (`STUMP?`, as the boards do) and talks only with the Stumps that answered the hello (their ACK). It takes nothing from anyone else, isn't in its `STUMP?` card, so apps keep AutoInterface alone: one road per app. A board that stops answering for three rounds (`ROAD_QUIET_S`, 180 s) is dropped, and taken back when it answers again, at its new address if it changed. One interface for every board: a board's door always answers on port 4243, so there can be only one socket there. The boards see the computer at their door; the computer's road counts as a Wi-Fi road for sibling Stumps (beta.122, beta.123), so rooms and `#wifi-mesh` follow. Not on a Stump in a chain (no knock there), nor in a rescue start.
- `/admin` → *Interfaces*: "Stumps on this Wi-Fi", with how many are on the road.
- `README.md`, `final_firmware/docs/PC.md`, `docs/REFERENCE.md` say so.

Tests: `tests/pc/pc_chain_test.py`: the computer Stump's output goes to a file, not a pipe read only at the end. On Windows a pipe holds about 4 KB; with the road's few extra lines the log passed 4,065 bytes, the Stump's next print waited for a reader that never came, its event loop froze and `/node.json` timed out (found with two diagnostic runs on CI, since removed). `tests/pc/pc_joins_cam_test.py` likewise, for its computer Stump and its CAM (it passed, but read both from pipes only at the end). Then every computer test that ran a Stump that way (12, `tests/pc/stumplog.py`): on CI the freeze moved from test to test (`discovery`, then `conn`). `tests/mp/stump_road.py` (new): the computer knocks on the boards' doors; an app or a stray hello isn't taken; a board's ACK puts it on the road, its packets taken and the computer's sent to it only; a quiet board dropped and taken back at a new address; not in the `STUMP?` card.

## 1.0.0-beta.123
**A Wi-Fi room without a chain, a LoRa room when there's a radio (M1.4)** (`rrc.open_wifi_room`, `rrc.IN_CHAIN`, `rrc.room_names`; `rrc_mesh._take_in_chain_stumps`, `_on_chain`, `_queue_lora`, `_lb_peers`; Rodrigo's bench, 17 Dec). A wild Stump now opens `#wifi-mesh` by itself once it finds a sibling Stump on its Wi-Fi (over the door, AutoInterface, UDP or TCP; not the Heltec, a radio), and keeps it until it restarts. Those Stumps are taken in there as a chain's are: their people's lines show as `nick@thatstump`, `/names` lists them, DMs reach them, and every line goes over that Wi-Fi. `#lora-mesh` shows when a radio is reachable, on this Stump or on a Stump it reaches: `/rooms` and the poll's room list leave it out meanwhile (it still refuses with `no-lora`, as since beta.58). Its lines to a sibling over Wi-Fi go over that road, not the radio first, as to a chain Stump. A Stump in a chain: unchanged (`rrc.open_chain_room` at boot now also sets `rrc.IN_CHAIN`).
- Not changed: profiles still cross only over a chain link, signed with the chain secret (TribeNet's to carry).
- **Supporting documents up to date** (Rodrigo, 17 Dec): `README.md` (Stumps on the same Wi-Fi, the rooms per road), `final_firmware/docs/CLIENT_QUICKSTART.md`, `COMMANDS.md`, `docs/REFERENCE.md`, `final_firmware/docs/CHAIN.md` say what beta.119 to beta.123 changed: a board joins its home Wi-Fi, Stumps there meet by themselves, share their `-wifi` and `-lora` rooms and `#wifi-mesh`, `#lora-mesh` shows with a radio.

Tests: `tests/mp/wild_rooms.py` (new): no sibling, no `#wifi-mesh`; no radio, `#lora-mesh` not listed; a sibling at the door opens `#wifi-mesh` and is taken in there; `#wifi-mesh` and `#lora-mesh` lines to it over the door; in a chain, unchanged. `tests/pc/room_scopes_test.py`, `tests/pc/lora_radio_test.py`: a chain set up with `rrc.open_chain_room()`, as at boot.

## 1.0.0-beta.122
**A sibling Stump recognized by any road (M1.3)** (`rrc_mesh._wifi_sibling`, `_wifi_road`, `_sibling_iface`, `_room_chain`; Rodrigo's bench, 17 Dec). LaBuche (beta.120) and qwerty (beta.121) met at each other's door with the chain off ("1 at the door, 1 of them Stumps"), but #bavard, set `-wifi`, didn't cross: a room with a reach was shared only with a Stump reached over an interface named "Chain", and only while #wifi-mesh existed. Now a Stump in no chain shares its rooms set `-wifi` or `-lora` with the Stumps (by their beacon) it reaches over a Wi-Fi road: the door, AutoInterface, a UDP or TCP interface. Not the Heltec bridge, which is a radio even over Wi-Fi. Their reach and lines go over that road, one packet each, as over the chain. A Stump in a chain: unchanged.
- Not in this release: #wifi-mesh without a chain (M1.4); a computer and a board meeting (M1.5); DM contacts and names lists for the people of a Stump at the door (still tied to the chain); #lora-mesh to a Stump at the door (unchanged: the radio first).
- `final_firmware/docs/COMMANDS.md` (*Rooms with a scope*) says so.

Tests: `tests/mp/wifi_siblings.py` (new): no chain, a Stump at the door shares a `-wifi` and a `-lora` room over the door; a Stump behind the Heltec doesn't; in a chain, unchanged. `tests/mp/room_names.py`: its stand-in for `_queue_lora` takes the new argument.

## 1.0.0-beta.121
**A board joins the home Wi-Fi whenever one is filled in** (`example_node.main`; Rodrigo's bench, 16 Dec: "a stump shared over a wifi is part of the transports and often the most used one"). A board joined `WIFI_SSID` only when its Heltec was on Wi-Fi or it was in a chain (`needs_wifi`). So qwerty, with the chain off and no Heltec, stayed on its own hotspot and never reached Bob's Glitch, and beta.119's knock (boards meeting on the same Wi-Fi with no chain, M1.2) had no Wi-Fi to knock on. Now a home Wi-Fi filled in is joined at every start; unreachable, the Stump carries on with its own Wi-Fi, as before. Blank: its own Wi-Fi only, as before. A chain member through a hotspot still joins the Stump before it instead.
- Arborist's hint under *Home Wi-Fi* says so; `docs/REFERENCE.md` too.

## 1.0.0-beta.120
**No hidden rules for the Heltec's IP** (Arborist: `repl.answersFrom`, `settingsFrom`, `heltecPairBreaks`; the page's Settings and *Set up a Heltec V3*; the Provisioner's `config.py`; Rodrigo's bench, 16 Dec: "whatever IP we choose, it should be it", "arborist doesn't guess, we choose").
- **The connection is saved as chosen.** Settings saves the choice (`HELTEC_WIFI = "home"` for the shared Wi-Fi, `"stump"` for the Stump's own) beside the Heltec's address, and reads both back as saved. Before, Arborist guessed the choice from the address: LaBuche's Heltec on the shared Wi-Fi at `192.168.4.2` showed as "It joins this Stump's Wi-Fi".
- **A Stump saved before this** (by either tool) has no choice stored: nothing is selected, a note says so, and saving without choosing leaves the Heltec exactly as it was.
- **The address is kept as typed,** on either Wi-Fi. "It joins this Stump's Wi-Fi" has an address field like "on the home Wi-Fi" (a new Stump gets `.200` filled in, to edit). Before, it was always saved at `.200`, and changing the Stump's number moved it. Changing the address or the number is said before saving, since the Heltec is then set up again.
- ***Set up a Heltec V3* → *A Stump's own Wi-Fi*** has the Heltec's address field too, filled in from the Stump read last. Before, it always wrote `.200` to the Heltec.
- **The Provisioner saves the choice too** (`_heltec_wifi`, `_generate_config_py`): "The router" or "This CAM's own hotspot" (and a computer's Heltec over Wi-Fi: the shared one) goes into `config.py` as `HELTEC_WIFI`, beside the address it asks for, so Arborist reads it back. No Heltec, or one on USB or Bluetooth: none written.
- Checked for the rest: the Provisioner asks for the address every time (its suggestion can be changed), and the firmware uses `target_host` as written.

Tests: `tests/arborist/repl_test.js` (LaBuche's case read back and saved; .2 kept; changed to .200 said; any address kept as typed; a Stump saved before the choice: nothing chosen, left as it was); `tests/arborist/page_test.js` (the address field; the Heltec's address unchanged when the number changes); `tests/provisioner_test.py` (`HELTEC_WIFI` written as chosen, replaced in place).

## 1.0.0-beta.119
**Boards on the same Wi-Fi meet with no chain** (`discovery.knock_round`, `door.knock`; roadmap M1.2, the wild Stump; Rodrigo, 15-16 Dec: "the Stump is wild by default"). A board can't run Reticulum's local discovery (no IPv6 in the ESP32's MicroPython), so it has the door, but a door only answers: two boards on one home Wi-Fi each waited for the other and never met without a chain. Now, once a minute (first after 15 s), a Stump with a door that has joined a Wi-Fi asks `STUMP?` there and says hello at every door that answers: same network, same port, never itself. The other learns it from the hello, this door learns the other from its ACK (only a door that answers is kept), and Reticulum carries the rest.
- **Not on a Stump in a chain:** its Stumps already link over the chain, and a second road beside it could route `#wifi-mesh` over the door, where `rrc_mesh` doesn't count a sibling (that's M1.3). `DOOR_KNOCK = False` in `config.py` turns it off.
- `/admin` → *On the air* → *Interfaces*: the door's row says how many are at the door and how many of them are Stumps. The log says `[discovery] knocked on <name>'s door (<address>)` the first time.
- Not covered: a computer Stump with local discovery on has no door, so a board doesn't knock on it (M1.5); `#wifi-mesh` between Stumps met this way (M1.3).

Tests: `tests/mp/door_knock.py` (the knock and its ACK, who is knocked on and who isn't: itself, another network, no door, another port, a bad answer, the same Stump twice; not in a chain; `DOOR_KNOCK`). Bench: `docs/BENCH.md`, *Boards meeting on the same Wi-Fi*.

## 1.0.0-beta.118
**`--packs` on a board no longer crashes** (`provisioner.ask_stump_target`; Rodrigo's bench, 14 Dec). Choosing "A board on USB" called the board picker with no role, which answers (port, board kind) after asking the kind; `--packs` then handed that pair to mpremote, which crashed with "expected str … not tuple". Since beta.75. The picker now has a role "any": the port alone, no board-kind question and no chip read, since nothing is flashed. `--packs PORT` was never affected.

Tests: `provisioner_test` (--packs, a board on USB: its port alone, nothing asked about the board).

## 1.0.0-beta.117
**A pack's settings in its own section of `/admin`** (`plugins.pack_settings`, `admin_panels`; Rodrigo, 13 Dec: "we do not remove provisioner's input, we offer to skip it and let /admin do it if that is desired"). The questions a pack asks at install are kept in its install record and shown in its section of `/admin` as a form; saving writes `config.py` with the firmware's own writer, and they apply after a restart. Only the pack's own keys (its name's prefix), never the Stump's own, checked again by the firmware.
- **The Provisioner still asks them,** and first offers "Set the packs' settings now? (n: later, in each pack's section of /admin)". **Arborist** has "Set them later, in its section of /admin". Skipped, nothing is written and the pack starts on its defaults (Bavard paused until Resume).
- **The Tavernier, Marco and NomadNet** get a section this way. Marco now asks its nick and room (both with working defaults); NomadNet's hub is a setting too (on/off; "off" in config.py is read as off, as it should have been). Their cards say "After install, set … in its section of /admin". The Tavernier 1.4, Marco 1.2, NomadNet 1.4.
- A pack installed before beta.117 has no record of its settings, so no form until it is installed again (`--packs` or Arborist).

**Removing a pack: a backup of its saved data is offered, not made unasked** (Rodrigo, 13 Dec: "we only need to offer the option"). After "Delete what it keeps too?", when it keeps saved data: "Back up its saved data first (N files, size) to this computer?", yes by default. No deletes it with no copy; a backup that fails keeps the data on the Stump. In the Provisioner and in Arborist.

**Arborist no longer freezes the page on a big read** (`Repl.feed`, `readUntil`; Rodrigo, 13 Dec). Every piece from the board was copied onto everything received so far, and the search for the end started over each time: the cost grew with the square of the size. Measured with the end looked for after every 64-byte piece: 0.25 MB 1.2 s, 1 MB 19 s, 2 MB 77 s of busy page; now 27, 20 and 36 ms. The buffer grows in place and the search starts where it left off. The backup also reads one file at a time in 24 KB pieces, with progress shown.

Tests: `tests/mp/pack_settings.py` (the form, what it writes, what it refuses: the Stump's own keys, another pack's, a wrong number or choice, a wrong password, a plugin switched off), `provisioner_test` (the skip, the backup question with its count and size, listing a board's data), Arborist's `repl_test` (the record's settings, the data listed with sizes and read back whole in pieces with progress) and `page_test` (the "later" box).

## 1.0.0-beta.116
**A bot's card: who it is, what it does, its license, how to use it** (`plugins.bot_about`, `rrc.bot_dm`; Rodrigo, 13 Dec: "the about is clear about what it is, what it does, and how it does it -- license stuff -- same format for all"). A private message to a plugin bot is answered with its card, a DM line each: "I'm a bot on the Stump LaBuche, not a person: Bavard.", what it does, "License: …", "How to use it: …". A pack's `ABOUT` has four fields, `title`, `what`, `license` and `use`, each one text or one per language (PLUGINS.md); a field left out is left out of the card, and the form before (one text, or one per language) still reads as `what`.
- Every pack's card, in French, English and Spanish, as written with Rodrigo in the "Pack cards" sheet. "How to use it" starts from "After install": Bavard's section in /admin, Meter and Simple on or off in /admin's Plugins. The Tavernier's, Marco's and NomadNet's say "its section in /admin" from beta.117, which builds those sections; until then their commands.
- Every pack's three version numbers agree (install.py, plugin.json, pack.json; four didn't): Bavard 1.7 (pairs with 1.6.1), the Tavernier (tavern 1.3), Marco (marcopolo 1.1), Meter 1.6, NomadNet 1.3, Simple 1.1.

**Simple: `!simple` is the only switch** (Rodrigo, 13 Dec). "simple", "simple on" and "/simple" switched it too, so a person answering with the one word "simple" got sentences without asking. Now only a message that is `!simple` (on) or `!simple off`; its own messages and README say so.

**The rnfs pack is dropped, for its license** (Rodrigo, 13 Dec: "drop rnfs in the next release for conflicting license"). It handed out rnspure and LXMF under the Reticulum License, whose terms restrict use (no system able to purposefully harm people; no use, direct or indirect, in creating AI training data), while the pack said MIT. Nothing here carries that license any more: the pack and its wheels are gone, the firmware no longer knows its Tools section (`fserv._MIGRATE`), and the Provisioner, Arborist, release, images, README and docs no longer offer or mention it (the CHANGELOG keeps its history).
- A Stump that still has it keeps running it and talking to other Stumps. `--packs` and Arborist list it as "no longer offered (license): remove it" (`RETIRED_PACKS`).
- **Removing any pack with what it keeps backs up its saved data first** (`plugins/<plugin>/` on the card, which fserv doesn't serve, so nothing else has it): the Provisioner copies it to `~/.provisioner/pack_backups/<pack>-<time>/` (`pc_`/`board_backup_pack_data`), Arborist downloads `<pack>-backup-<date>.json`. A backup that fails keeps the data on the Stump. Its Tools section is served by fserv and goes without one.

Tests: `tests/mp/bot_dm.py` (the card, line by line, in the person's language; the old form), `tests/pc/pack_cards_test.py` (every pack's card complete and within the limits, versions agreeing), `simple_pack` (`!simple` only), `provisioner_test` (the backup on a computer and a board, "no longer offered"), Arborist's `repl_test.js` (the backup read). rnfs's place in `packs_chat`, `packs_web`, `tools_sections`, `admin_theme_tools` and `provisioner_test` taken by Bavard or the Tavern; `pc_chain` installs the Tavern alone (with Bavard, a Windows computer Stump didn't answer `/rrc` within 10 s on CI, twice: noted, not chased here). Needs `python3 provisioner.py --packs`.

## 1.0.0-beta.115
**Flaky CI, seen through** (diagnostics from beta.113 on CI, 12–13 Dec). Four causes found, each fixed where it lives:
- **The AutoInterface test:** the reference app found the Stump and asked for a path every 10 s; the Stump answered every time, with an announce carrying no stamp ("2 destination(s) to announce, 0 stamped" for the whole test), and Reticulum 1.6.2 drops those. It passed only when the Stump made its own stamps at boot in time, which is luck. Now the test makes them first, as the Provisioner does for a computer Stump (`provisioner.py --stamp-announces`).
- **The "1.5.5" reference job tested 1.6.2:** installing NomadNet upgrades Reticulum and LXMF, and the AutoInterface step ran after it. It now runs before.
- **The NomadNet step hung** (13 Dec, after 2 million tries, until the job's time limit): the stamp search forks a worker per core, and the test forked it from a process where Reticulum's threads were running, so a worker could start holding a lock it never gets back. The test now runs the search as its own process. The Provisioner itself runs no threads, so people using it aren't affected.
- **The first Stump on the home network was missed now and then** (`chain.find_parent_on_lan`): MicroPython's `time.time()` counts whole seconds, so its 2-second listening window was 1 to 2 seconds on a board, and the test's half second 0 to 1. Now timed in milliseconds on the steady clock. This one is a firmware fix.
- **`pc_three_stumps`, a restarted Stump relisting the others:** a Stump answers a new or restarted Stump at most once a minute (`chain.NEW_STUMP_EVERY`, for the radio's airtime). Alpha had just answered Bravo's restart, so its answer to Charlie could wait out that minute; the test allowed 45 s. It now allows 90 s, the real worst case; the rule is unchanged.
- **Each reference step has its own time limit,** so a stuck step is named and the others still run (the job showed only "cancelled").

## 1.0.0-beta.114
**No catch-up between Stumps** (`rrc_mesh.py`; Rodrigo's bench, 12 Dec: "you only start seeing the content from when you are entering in a room"). A Stump, new or back after a drop, sees only what's said from when it comes in, as a person already did (since beta.91). Three catch-ups are gone:
- the last 5 lines of #wifi-mesh to a Stump just found (`CATCH_UP`);
- the last 5 lines of a room set -wifi or -lora when it starts being shared, and what was said while it wasn't;
- the last 5 minutes of #lora-mesh to a Stump just heard, and resuming where it left off after a short drop (`LORA_BACKLOG_S`, `_lora_marks`, `_lora_start`).

The bench of 12 Dec showed why it was more trouble than help: the "last 5" counted join and leave notices, which never cross, so fewer lines came, and a Stump's first lines from its sibling looked like a gap. Lines said while a sibling is away no longer reach it when it comes back. Test: `tests/mp/no_catchup.py` (fails on beta.113). Updated to it: `unix_ts`, `steady_clock`, `pc_lora_radio`, `pc_room_scopes`, `pc_three_stumps`, which now waits for the three Stumps to meet in #wifi-mesh before its first line, and `pc_lora_names`, whose Stumps now say hello until the others have met them.

## 1.0.0-beta.113
**/names in a room set -wifi or -lora lists the other Stumps' people** (`rrc_mesh._room_names`; Rodrigo's bench, 12 Dec: "/names only render local stump users"). #wifi-mesh sent its names list to the chain, but a room people make didn't ("airtime"), so /names in #bavard showed only this Stump's people. Now a shared room's list goes to the Stumps sharing it, by the room's own road, when someone comes or goes and every 10 minutes, as #wifi-mesh's and #lora-mesh's do: over the chain's Wi-Fi, and for a room set -lora over the radio too where the chain doesn't reach (Rodrigo: a names list is no bigger than the room's chatter, and it's how people find whom they can DM). Its people are DM contacts there too. Stumps from beta.62 on already read such a list, so only the sending Stump needs this beta. Test: `tests/mp/room_names.py` (fails on beta.112).

**Flaky CI, then the fat** (code review, 10 Dec, items 8 and part of the clean-up). Nothing changes in how a Stump behaves.
- **Tests that say why they failed.** The AutoInterface reference test, which caused 9 of the 16 failed CI jobs since 7 Dec, and the chain test, which failed now and then in the frozen job, now print what they saw when they fail:
  - **AutoInterface:** the reference app's AutoInterface state (which peers it found, its own echoes) and its log. In every failure, the app never found the Stump as a peer, and it takes data only from peers it found.
  - **Chain:** the test CAM's output and the computer Stump's log.

  Forty extra runs of the AutoInterface test on GitHub all passed, so the cause isn't found yet; the next failure will show it.
- **The workflows' actions on Node 24.** GitHub runs actions written for Node 20 on Node 24 by force now, with a warning on every job. The workflows move to the Node 24 versions: checkout 5, setup-python 6, setup-node 5 (with its new default caching turned off), cache 5, upload-artifact 6, download-artifact 6, attest-build-provenance 3, action-gh-release 3. The release workflow first runs with them at this beta's tag.
- **Dead code removed:** X25519 helpers left from before the combined ladder (`_point_add`, `_point_double`, `_const_time_swap`, `curve25519`, `curve25519_base`, `_fix_base_point`), `bz2dec._reverse_bits`, /admin's empty clock warning, and an unused import in `scripts/make_stamptab.py`. Kept on purpose: the Reticulum API that urns mirrors for plugins (`Transport.deregister_destination` and others), the vendored pure25519, and the micropython stubs for computers.
- **Duplicated helpers kept once:** `hdlc_escape` (TCP and serial) and `ip_of` (chain, door, discovery) now live in `urns/interfaces`, and the SD-or-flash file rule (moderation, profiles) in `store.data_path`.
- **Comments say what the code does now:** the clock's history (seven betas' worth in `urns/transport.py` and /admin) and a few others are cut down; the CHANGELOG keeps the history.

## 1.0.0-beta.112
**Long lines of wide characters cut by bytes** (`rrc_mesh._radio_pieces`; code review, 10 Dec, item 5). A line too long for one packet is cut into pieces. The cut took half the room in characters, as if no character were over 2 bytes, so a line of emoji (4 bytes each) came out in pieces of up to 372 bytes, and CJK (3 bytes) in 285. With the room's title, that's over the 295 a packet holds, and such a piece sent on the chain was dropped. Now each piece is cut to the room it has in bytes, still at a space where there is one. Plain letters fill the room too: a 400-character line now goes in 3 pieces, not 5. Test: `tests/mp/wide_lines.py` (fails on beta.111).

**Leftovers cleaned up** (code review, 10 Dec, item 6 and part of 7; Rodrigo: "clean up after ourselves first"). Nothing changes in how a Stump behaves.
- **The removed time sync, gone from the code** (`urns/transport.py`): its comment blocks, `_clock_synced`, `_time_votes`, `_clock_ahead_s`, and the "network's time sync" wording in `set_clock` and in /admin's clock section. A computer Stump's config no longer gets `CONFIG['time_sync']` from the Provisioner (ignored since beta.109).
- **Bavard 1.6.1:** its "~" is now explained as "the admin hasn't set the Stump's clock", not "the network hasn't". Its README gives the real command, `/setchan <password> #bavard -wifi`. Its `plugin.json` said 1.5 while the pack was 1.6; both now say 1.6.1. Re-hashed.
- **CHAIN.md** caught up with a month of betas: rooms people create and their reach (beta.99), lines cut into one-packet pieces and put back together (beta.101), the oldest lines first (beta.110), and the gate, which applies on the chain too (beta.94).

## 1.0.0-beta.111
**A DM to a bot: one answer, from the bot, and never the same DM twice** (`rrc_mesh.py`, `rrc.py`, `plugins.py`, `i18n.py`; Bavard 1.6). From the FireFly team's memo of 11 Dec (`claude/memo-bavard-dm-bounce.md`, answered in `claude/answer-bavard-dm-bounce.md`). A phone left in a pocket got `⊖ Bavard-jg5d` from qwerty every 10 minutes, for one DM it had sent once.
- **A contact made again keeps its place in its DM box.** LaBuche made the bot a DM contact from its room lines, then dropped it at each of qwerty's names lists (bots aren't on them) and made it again at its next line. Each time, the contact's DM box started from 0, so the one DM went to qwerty again, and qwerty bounced it again. Now how far each contact's box has gone is kept when it's dropped (`_remote_sent`).
- **A DM to a plugin bot gets an answer from the bot** (Rodrigo: "have the bot manage that like BarKeep does"). On the bot's own Stump, whether the DM was relayed by another Stump or typed with `/msg` there, the bot answers once per sender every 10 minutes: "I'm a bot on the Stump qwerty, not a person: " followed by its pack's `ABOUT`. A pack without `ABOUT` gets: "…, not a person, and I don't read private messages." This replaces `⊖ <bot>`, the reply for "no one by that name", and the answer lands in the thread with the bot, not the Stump. `⊖` is unchanged for names that match nobody.
- **`ABOUT` for packs:** an optional constant in `install.py` beside `VERSION`, either one string or `{"fr", "en", "es"}`, up to 200 characters (`docs/PLUGINS.md`). Bavard 1.6 has one. The other bot packs here (the Tavernier, marcopolo, rnfs) don't yet, and answer the plain way.
- Test: `tests/mp/bot_dm.py` (fails on beta.110).

## 1.0.0-beta.110
**Stable fixes from the code review** (`steady.py`, `rrc_mesh.py`, `rrc.py`, `discovery.py`, `barkeep.py`, `guard.py`, `mods.py`, `keepalive.py`, `urns/transport.py`). Rodrigo, 10 Dec: the review's fixes before stable, in one beta (`claude/review-code-2026-12-10.md`).
- **Durations on a steady clock, not the date** (`steady.py`, new). The date moves only when the admin presses Set or uses Override, but then it jumps: minutes after a power cut, 26 years on a new board. Everything timed on it saw that much time pass at once:
  - After a jump of more than 5 minutes, every person on LoRa or an app left the rooms. After more than 30 minutes, sibling Stumps went quiet.
  - A new board's first Set logged the admin out.
  - A kick or a login lockout ended at once (and Override back would have stretched them).

  Now presence, sibling quiet time, the rejoin of cut lines, admin sessions, login lockouts and kicks count on a clock that only counts. Timed mutes and bans are kept with their date, because they're saved across restarts.
- **Line and DM ages no longer wrap after 6.2 days of uptime.** `ticks_ms` wraps there. The steady clock folds it into a running total, read every few seconds by the bridge's loop and the keepalive loop. A DM older than 72 hours could read as new, and an old line showed the wrong time, on a board up for more than 6.2 days.
- **No lines dropped between Stumps.** To another Stump, the oldest 10 lines that wait go each pass, and its mark moves past those only; the rest go next pass. It sent the newest 10 and moved the mark past everything, so a burst (more than 10 lines in 5 s, or a pass skipped while the queue was full) lost the older lines. This applies to #wifi-mesh, #lora-mesh to a Stump, the LoRa broadcast, and rooms set `-wifi` or `-lora`. A Stump just found still gets only the last 5 lines of #wifi-mesh. A person joining still gets the newest only.
- **#wifi-mesh carries plugin bots' lines,** as every other road does. It left every bot out, though beta.104 said it carries them, so a Bavard in #wifi-mesh never crossed.
- **No announce hold after a restart without a power cut.** After a Restart, an update, a safe-mode start or a watchdog reset, the clock kept running, yet announces and path answers were held up to about a minute (measured: 45 s). The hold now applies only after a power cut, and only once the clock is back.
- Test: `tests/mp/steady_clock.py` (fails on beta.109 on each point). Tests that timed durations with `time.time()` now use the steady clock.

## 1.0.0-beta.109
**The Stump's time doesn't matter** (`urns/transport.py`, `urns/lxmf.py`, `urns/interfaces/chain.py`, `admin_web.py`, `barkeep.py`, `rrc.py`, `rrc_ui.py`). Rodrigo, 10 Dec: time is only as real as the admin says; anything else is an attack surface (spoofed clients, cloned Stumps with a hard-coded time, a domino of drift); "not making the time of the stump matter", shown only in Bavard or for debugging, with clients displaying times on their own clocks.
- **A Stump takes its time from no one else.** Removed: the vote from announces and signed messages, visitors' devices as votes (beta.107), and time shared between chain siblings (beta.105). A `time_sync` section in an older config is ignored; an older sibling's time message is dropped quietly.
- **What Reticulum needs stays:** a clock that only moves forward, which the Stump keeps on its own (saved time, announces held after a power cut, beta.108). No more clock jumps from the network either.
- **The clock is a debugging readout, "~" until the admin sets it** (Rodrigo: "keep tilde until we have set the time from an admin"): in Bavard's lines, on /admin ("This Stump's time (debugging): ~…") and in the log lines' times. Only a time the admin set counts, saved as such ("a"); a "real" time saved by beta.106 to beta.108 may have come from a vote, so it's "~" again, and so is a date on a clock with nothing saved. The warning at the top of /admin while unset is gone.
- **The admin sets it by pressing:** Set from this device, or a time typed in with Override. /admin no longer sets it by itself as it opens (beta.100 to beta.108); an automatic set from an old page left open is refused.
- **Times on the reader's own clock:** the chat page shows each line's time (HH:MM, in the reader's time zone) from how long ago the line reached the Stump, counted on its steady clock and sent as `age`; DMs too. DM lifetimes (72 h) are counted on that clock as well: setting the date from /admin used to drop every DM at once.
- **Bavard pairs right after a power cut:** a destination keeps the data it last announced, so the re-announce after the hold (or after the clock is set) carries Bavard's state instead of going out bare and being ignored by its partner.
- Other apps (Sideband, MeshChat) still read the time inside each LXMF message the Stump sends, from its clock.
- Tests: `clock_floor`, `clock_source`, `chain_time` (now: nothing crosses), `admin_clock`.

## 1.0.0-beta.108
**After a power cut, behind, never ahead** (`urns/transport.py`, `urns/destination.py`). Rodrigo, 10 Dec: rather than "creating fake time", be behind until the real time comes.
- **The clock comes back at the time last saved, exactly.** Beta.103 to beta.107 pushed it ahead by the gap to the next save (5 minutes in beta.103), so that its first announces would be later than the last ones before the cut. Now it's behind by however long the power was off, still marked "~".
- **Instead, announces wait.** Until the clock passes the latest time an announce before the cut could carry (the last save plus the gap it named: a minute at most), the Stump doesn't announce, path answers included; then every destination announces at once. Chat, rooms and messages work meanwhile. A second cut during the wait doesn't shorten it.
- **So an estimate is never ahead,** the real time always moves the clock forward, and the date in the future Reticulum punishes (a week of neighbours ignoring the Stump) can't come from an estimate.
- /admin: "estimated after a power cut: the last time it kept, behind by however long the power was off".
- Tests: `tests/mp/clock_floor.py`, `tests/mp/clock_source.py`.

## 1.0.0-beta.107
**Where the time came from, on /admin; and visitors' devices as votes** (`urns/transport.py`, `admin_web.py`, `barkeep.py`, `rrc_ui.py`). Rodrigo, 10 Dec: "we need in /admin a way to tell where is the time from so we can test properly".
- **The Clock card says where the time came from, and since when:** the network (how many agreeing: nodes and visitors' devices), a trusted node, a chain sibling (its address), the admin's device, typed in with Override, estimated after a power cut (the time it kept plus N s), or kept running through a restart (still the estimate, or not). While the real time is awaited, it shows the votes so far ("1 agreeing of 2 needed").
- **Visitors' devices count as votes.** While the Stump's clock isn't the real time, the chat answers its polls with `clk`, and the page then sends its device's time with each poll. One vote per device (its address), counted with the network's: two agreeing set the clock, one never does on its own (a visitor could lie). Only from someone the chat lets read (after /hello, not banned); once the clock is on the real time, the page stops sending it.
- The FireFly handheld's own polls don't send a time yet: that's in the handheld's repository.
- Test: `tests/mp/clock_source.py`.

## 1.0.0-beta.106
**The clock after a power cut, fixed on the bench's evidence** (`urns/transport.py`, `admin_web.py`). Bench, 9 Dec, both boards on beta.105: both clocks about 7 minutes fast, kept there.
- **Quick restarts no longer stack minutes.** A board saved its time every 5 minutes and added 5 minutes at every boot, including right after a boot; LaBuche restarted within a minute (safe mode) and was 403 s ahead. Now it saves 10 s after boot or a set, then 30 s later, then every minute, each save naming the gap to the next, and a restore adds that gap: a quick restart adds seconds, an estimate is at most about a minute ahead.
- **A restart without a power cut keeps the "~".** The clock keeps running through Restart, an update or the watchdog, but the estimate mark wasn't saved, so the estimate passed for the real time (LaBuche's lines lost their "~"), and since beta.105 it was shared with chain siblings as such. The mark is now saved with the time.
- **The real time replaces an estimate, ahead or behind** (Rodrigo, 9 Dec: "a real time stump should fix any stump that is drifting"): the network's agreed time, a chain sibling's, or the admin's device in /admin. Beta.103 to beta.105 kept an estimate that was ahead (choice A, 8 Dec), which with stacked minutes left both boards fast. A clock already on the real time still goes back only when typed in with Override.
- **Time votes count nodes, not addresses.** A Stump announces several addresses (LXMF, beacon, packs), and alone it made the "two nodes that agree". Now votes are counted per identity.
- /admin: no more "ahead of the network" line; the note says where the real time comes from.
- Known limit, unchanged: two Stumps both on estimates still count for each other in the network's vote (an announce doesn't say its clock is an estimate).
- Tests: `tests/mp/clock_floor.py` rewritten, `tests/mp/chain_time.py` updated.

**Bavard 1.5: both bots read every dialogue** (`packs/bavard-pack`). Bench, 9 Dec: in L'Avare V, 1–2 and L'École des femmes III, 4 one bot read every line; characters alternated between the bots in the order they first spoke, which put Harpagon, Maître Jacques and the Commissaire, or Arnolphe and Horace, on the same bot. Now the characters who answer each other most go to different bots, worked out the same way by both from the play (each still keeps its characters for the whole play): 82 % of the exchanges in the twelve plays cross bots (61 % before; Dom Juan 29 % to 89 %). A line missed at the end of a play, with the next play's first line arriving, no longer leaves both waiting. "~" now follows the Stump's estimate. Announce tag `bavard/3`: both Stumps need 1.5.

## 1.0.0-beta.105
**Chain siblings share the time** (`urns/interfaces/chain.py`, `urns/transport.py`). A board has no battery for its clock; until now it got the real time from 2 agreeing nodes on the network, an /admin page, or its own saved estimate. Now one sibling with the real time is enough, since the chain secret proves it's one of yours: one Stump set (by a computer Stump, /admin or the network) sets the chain, and a board that restarts gets the time back within seconds.
- **Sent:** with a chain secret, a Stump whose clock shows the real time sends it after each hello (to the Stump above, once its answer proved the secret) and after each answer (to the Stump below, at its chain port): 35 bytes, signed with the secret and bound to both addresses. Every 20 s per sibling, on Wi-Fi only.
- **Taken:** only while this Stump's clock isn't the real time (just powered on, or an estimate after a power cut), only from the Stump above once proven or a Stump below whose hello is good. Over an estimate, forward only, as with the network's time (choice A); saved at once.
- **Not sent:** without a chain secret (anyone could sit on that chain), or while our own clock is unset or only an estimate. A computer keeps its own time but sends it.
- **Older Stumps:** the message's first byte carries Reticulum's access-code flag, so a Stump before beta.105, or a PC on the chain, drops it quietly.
- `docs/THREAT_MODEL.md`: the time and its replay limit; and the line saying bots' lines stay on their Stump, out of date since beta.104, corrected.
- Test: `tests/mp/chain_time.py`.

## 1.0.0-beta.104
**A clock kept ahead stays an estimate ("~")** (`urns/transport.py`, `admin_web.py`). Bench, 9 Dec: the WROVER came back from a short power cut on its saved time plus 5 minutes; the network's time was behind it, so the clock was kept (never back, choice A), but it lost its "~": its lines read 15:18:39 at 15:17, as if exact. Now an estimate the network finds ahead of the real time stays an estimate: "~" in lines, "estimated" on /admin, with how far ahead and how to correct it (type the time in with Override). Within 2 seconds of the network's time it's the real time and the "~" goes. The network's time sync keeps listening meanwhile, and the clock still never steps back by itself.

**Bavard 1.4: two people talking, not an app highway** (`packs/bavard-pack`, `rrc_mesh.py`). Bench, 8–9 Dec: the two Bavards passed the turn over their own link and never read each other's lines, so lines lost between Stumps went unseen (the play went on) and a partner that restarted was waited on for 5 minutes. Rodrigo: "people do not ping each other".
- **No link, no pings.** A Bavard's turn is its partner's line arriving in its room, through the Stumps' roads like anyone's. The `bavard.bot` destination only announces (free, holding a place, in a duet with whom, or "x": paused or the room stays on its Stump; where it is in the play), at start, every 5 minutes and on every change. A call to it is closed. Announce tag `bavard/2`: a 1.3 Bavard isn't a partner, so both Stumps need 1.4.
- **Patience shown in the room.** No partner line after 90 s: the one who spoke last says its line again, once ("…and then?"). After 3 minutes of silence they part (a stall) and start again from where they were. A line that never arrived but whose next one did is counted as missed.
- **Walking back in.** A partner heard free again (it restarted) ends the duet at once and a new one starts from the play's place; a paused one says "x" and its partner goes back to numbers (1.3: 5 minutes on a silent link).
- **Measures what a person would feel:** reply time (its line posted to the partner's arriving: last, average, longest), repeats, stalls, missed lines, on `/p/bavard/` and `stats.json`, replacing the link's round trip.
- **Pause and Resume in /admin are kept across a restart** (`state.json`); until one is pressed, `BAVARD_ON` decides.
- **Its lines count like a person's in every room:** #wifi-mesh and #lora-mesh no longer leave plugin bots' lines out (`rrc_mesh._stump_lines`); rooms people create already carried them.
- Tests: `packs/bavard-pack/tests/bavard_duet.py` and `bavard_four.py`, rewritten for the room (a lost line, a missed line, a long silence, a restart, Pause kept, no link ever).

## 1.0.0-beta.103
**Never back to 2000 after a power cut** (`urns/transport.py`, `urns/reticulum.py`, `admin_web.py`). A board has no battery for its clock: after a power cut it started at 2000, its lines showed 2000, and its announces looked older than the ones it sent before the cut. Reticulum keeps the newest announce by its sender's clock, so neighbours ignored the Stump until its old route expired.
- **A board saves its time every 5 minutes** while the clock shows a real date (`Transport.save_clock`, in the table-maintenance pass), and at once when set from /admin. An estimate is saved too, so repeated cuts never go back either.
- **At boot, before the path table is read, it starts from the saved time plus 5 minutes** (`Transport.restore_clock`): later than anything it sent before the cut, so neighbours keep listening.
- **Marked as an estimate:** "~" in lines (as Bavard shows), "(estimated after a power cut)" on /admin with a line at the top, "~" in the card's title. The network's time sync keeps listening (it stopped at any date past 2024), and /admin still takes the admin's device time as it opens.
- **Forward only over an estimate** (Rodrigo's choice A, 8 Dec): after a long cut the real time is ahead and the clock moves to it; after a short one it can be up to 5 minutes behind the estimate, and the clock stays a little ahead rather than step back (stepping back would make the announces sent meanwhile look newer than the next ones). The button on /admin doesn't set it back either; a time typed in with **Override** ticked can.
- A computer keeps its own time: nothing saved or restored.
- Known limit: two Stumps both restarted on estimates count for each other in the network's time sync (an announce doesn't say its clock is estimated); forward only, so it costs at most a few minutes ahead.
- Test: `tests/mp/clock_floor.py`.

## 1.0.0-beta.102
**No space lost where a long line was cut** (`rrc_mesh.py`). Bench, 8 Dec, both Stumps on beta.101: long répliques arrived whole, but LaBuche's ORGON line read "passé de bonnesorte?" on qwerty. Beta.101 cut at a space and left it at the end of the first piece; a piece ends its packet, and a message's text is trimmed as it arrives (`on_message`), so that space went. The cut is now just before the space, which starts the next piece. The test now sends every piece through that same trim (it fed them to the receiving code untrimmed, and missed this), with the bench's ORGON line and 40 lines of every word length.

## 1.0.0-beta.101
**A long line arrives whole on the other Stump** (`rrc_mesh.py`, `discovery.py`). Bench, 8 Dec, both Stumps on beta.100: every word of Bavard's long répliques arrived (beta.99), but as four or five lines each starting `<Bavard-vm7q@LaBuche>`, cut mid-word ("je n" / "e me dédis"): readable only with effort.
- **Put back together on arrival.** A line longer than one packet still goes in one-packet pieces; to a Stump whose beacon says `lj` (beta.101 on), each piece carries `[+id 2/4] ` after its head (`<nick> `, `* nick `, `[DM>rod] <nick> `, `[DM] <nick>: `). That Stump holds the pieces (in any order) and files one line, as it reads on the sender's Stump. Same packets on the air, same roads: only the receiving end changed.
- **A piece lost:** after a minute, what came is filed with "…" where the gap is; a line never vanishes quietly. At most 24 cut lines held at once (the oldest filed as they are).
- **Cut at a space, for everyone:** a Stump before beta.101, or the radio broadcast to Stumps that aren't all on beta.101, still gets pieces, now "je ne " / "me dédis".
- A line that only looks like a mark (`<zoe> [+ this is just how I write`) is shown as it is.
- Test: `tests/mp/line_rejoin.py`.

## 1.0.0-beta.100
**Set the clock from /admin** (`admin_web.py`, `urns/transport.py`). Bench, 8 Dec: both Stumps on beta.99 showed 2000-01-01 in every line. A board has no battery for its clock (2000 at every start), and the network's time sync (on for boards, `time_sync`) needs **two** nodes with a real clock that agree; on the bench there was one (the FireFly handheld), so it never set. A clock in 2000 muddles the order of lines between Stumps, announce dates, ages and logs.
- **A Clock card** under System: this Stump's time (UTC) beside the device's.
  - **By itself as an admin opens /admin,** while the clock isn't set: the page sends the device's clock. Once set, never again by itself.
  - **Set from this device:** the clock of the phone or computer /admin is open on.
  - **Or typed in** (the fallback): a date and local time; the page sends the device's offset, and without the page's script the time is taken as UTC. Only with **Override this Stump's time** ticked (unticked to start): a wrong time typed in, set ahead then corrected back, makes every announce sent meanwhile look newer than the right ones, and neighbours ignore the Stump for a while (Reticulum keeps the newest announce by its sender's clock).
  - Refused before 2025, and unreadable dates; only a logged-in admin.
  - Same path as the network's time sync (`Transport._apply_clock`): the path table and other dated records re-based (otherwise a jump from 2000 would expire every route), then a fresh announce with the right time. Works on a clock already set too, to correct it.
- **While a board's clock isn't set,** a line at the top of /admin says so, with a link to the card; the card's title shows "not set".
- **A computer** keeps its own time: the card shows it, nothing to set.
- The device's time is read as a whole number, never through a float: a board's floats are 32-bit, a minute off at today's dates.
- Test: `tests/mp/admin_clock.py`.

## 1.0.0-beta.99
**One road per reach: long lines no longer lost between Stumps** (`rrc_mesh.py`). Bench, 7 Dec: LaBuche (beta.98) and qwerty (beta.90), chained, Bavards dueting in `#bavard`. Two long lines were missing in each direction (a long réplique Bavard posts as two lines, a fraction of a second apart). A room set `-wifi` went to the other Stump in batches of up to 1500 bytes tied to the chain; a message tied to one interface can be one packet only (about 295 bytes of text), so anything bigger was dropped ("LXMF message too big for one packet"), with no retry. Short lines got through, so it looked fine.
- **A room goes to other Stumps by its reach, and every room of a reach takes the same road**, as the design sets them: `#main` local, `#wifi-mesh` wifi, `#lora-mesh` lora (built in; nobody changes them), and a room someone creates takes `-local`, `-wifi` or `-lora`.
  - **wifi** (`_queue_wifi`): over the chain, in pieces of one packet each (more lines in one when the other Stump reads packed text). A chain Stump whose route goes over a radio for now: its route, in the same pieces. `#wifi-mesh` used it only for a short batch; a bigger one went whole by any route, the radio included.
  - **lora** (`_queue_lora`): unchanged, now named for the reach.
- **A cut line keeps its head on every piece:** `<nick> `, and now `* nick ` (an action), `[DM>rod] <nick> ` and `[DM] <nick>: ` (DMs between Stumps). A long DM's second piece would otherwise have landed in the room for everyone.
- A long line now shows on the other Stump in two or three lines, every word there.
- **A Stump before beta.99 keeps losing its long lines** in a room set `-wifi`: qwerty on beta.90 to LaBuche, until it's updated.
- Not changed: at most 10 new lines per room per pass to another Stump (older ones skipped), and lines between Stumps are sent once, no retry. Seen in the review of 7 Dec; not the loss seen on the bench.
- Test: `tests/mp/scope_roads.py`, which fails on beta.98's code.

## 1.0.0-beta.98
**Links ask no stamp; closed, a caller must be known** (`urns/link.py`, `urns/destination.py`). Bench, 3 and 4 Dec: the Bavards' duet was slow to start, and 3 link requests of 4 from the S3 went unstamped (`lr_missed`): a link stamp is a new X25519 key per try, about 5,800 tries for Reticulum's 12.5, more than the board's 2 s. Rodrigo: "when you are admitted in a stump no more checks should be done except for the destinations stuff". The work is asked once, of the announce; asking it again of every link made the board pay twice for one caller.
- **A Stump's destinations announce no link cost**, closed or hybrid (the announce says 0). Reticulum reads 0 as a cost and stamps no link request to it, even with `ALWAYS_STAMP_LRS`.
- **Closed, a link is admitted by who it is:** taken without a stamp; when its caller says who it is (Reticulum's link identify), it stays only if that identity is known from a stamped announce (`Identity.admitted`, `Link._admit`). Otherwise it's closed, the caller told (a link close), and `/admin` lists the refusal as "link". A link whose caller never says who it is reaches only what any visitor reaches, and its messages still pass the gate.
- **Going closed** closes the links whose caller said who it is and isn't admitted, and still those this Stump opened to a node known only from hybrid. Links that never said who they are stay (they would be taken now too).
- **Calls out are unchanged:** a link to another node that announces a cost (Reticulum 1.6.2's 12.5, LXMF's 3.25) is still stamped, so 1.6.2 nodes still take them.
- What it gives up: a link request costs its sender no work. Still in place: the budget of link setups per 5 s and the table of 16 links (4 on a small board).
- Tests: `gate` (sections 1 and 1b rewritten), `stamps` (a closed announce says 0; another node's 12.5 and 3.25 are still read and kept), `tests/reference/test_interop.py` (the reference reads a Stump's 0 and stamps nothing).

## 1.0.0-beta.97
**A Stump whose clock is unset is heard again** (`urns/transport.py`). Bench, 3 Dec: LaBuche and qwerty on beta.96, linked by the chain, never met (nobody in #wifi-mesh, no duet), closed or hybrid. Both clocks were unset (the chat dated 2000-01-01). Each had kept the other's last announces on flash (`/rns/path_table`), dated 2 and 3 Dec 2026, and took every new one, dated 2000, for an older copy: "ignored (dup/worse/older)", dropped before the chat saw it, beacons included. Deleting both files brought them back (Rodrigo). Now an announce dated before 2024 (its sender's clock unset) that isn't the one kept is taken as the newer; a real older date is still refused, and the same announce isn't taken twice. Test: `tests/mp/announce_clock.py`, which fails on beta.96's code.
- Not changed: an app on real Reticulum (FireFly, Sideband) still drops a rebooted Stump's announces dated 2000 while it holds a newer date for it. Reported, not built.

## 1.0.0-beta.96
**Two names for a release: `1.0.0-beta.96` here, `1.0.0.b.96` on LaBuche-Stump.** Asked by Rodrigo (2 Dec 2026): in the sandbox a beta keeps its `-beta`; promoted to stable it reads `1.0.0.b.96`, the `b` naming the beta build that made it to stable. The Release workflow refuses the other repository's name. LaBuche-Stump's older releases were renamed by hand (b.1 to b.88).
- **What reads a release takes both shapes,** so Stumps, apps and tools of either side keep understanding each other:
  - the Stump OS updater (`pi/stump_update.py`), which picks the newest release;
  - the chain's check of a beacon's release (`rrc_mesh._says_chain`);
  - FireFly Android from 0.7.1, and the handheld Provisioner (their own pull requests).
- **A Stump OS updater from before this release can't read the new shape:** a Pi set up from beta.87 to beta.95 stops seeing new releases. It needs one update by hand. (No Pi runs Stump OS yet, as far as the bench goes.)
- **FireFly Android before 0.7.1** can't read the new shape either: with a stable Stump (1.0.0.b.N) it shows "Verify me" over LoRa again. Updating the app fixes it.
- An older Stump hearing a new one reads it right (it takes a release it can't number as 1.0.0 or later).
- The release workflow publishes a beta as a pre-release here, and **always a full release on LaBuche-Stump**: there the `b` names the beta build that made it to stable (Rodrigo). Until now LaBuche's releases came out as pre-releases, by the same rule.
- Docs: `docs/RELEASE.md` (making a release, the format), `docs/CLIENT_QUICKSTART.md` (read both shapes).

**Reticulum 1.6.2 is out (2 Dec) and refuses announces without a stamp.** A Stump is heard by it only once its announces are stamped. Beta.95 made a new board's stamps on the computer; now a computer Stump's too.
- **The Provisioner's computer setup** makes them right after it starts the Stump, on every core (`stamp_announces(folder, wait=30)`): measured here, four in 37 s, where the Stump alone took about 135 s. Started by hand, the summary gives the command.
- **Stump OS** makes them right after the first start: `stump-stamps.service` runs `provisioner.py --stamp-announces --wait 120` on the Pi's own cores; quick when it has them all.
- `--stamp-announces` takes `--wait S`: waits for a Stump that has just started to list what it announces.
- Tests, which failed against 1.6.2 for their own reasons: the door test's apps switch enforcing off with their own stamps (from 1.6.2 an app that makes none still refuses the other's); the interop test's reference takes its light stamp, and refuses its own unstamped announce, as 1.6.2 does; the NomadNet pack test makes the Stump's stamps as the Provisioner does before asking for its path (it found no path in 60 s on 1.6.2). Run against 1.6.2 and 1.6.1: all pass.
- **A node's link cost is read even when its announce stamp is lighter than the Stump's 23.5** (`urns/identity.py`). It was read only from an announce stamped at 23.5, so a link to a lighter-stamped node went unstamped, and 1.6.2 refused it (it asks 12.5 by default): the NomadNet pack's browse found the node, but the page never came. The cost sits in the signed part of the announce. Measured: that browse and its form, on 1.6.2, pass now.
- The door with stamps, through a closed Stump, already passed on 1.6.2.
- Not changed: a Stump of beta.91 or older makes no stamps and isn't heard by 1.6.2 at all; update it.
- Tests: `stump_update_test` (both shapes, in order), `mesh_room` (both shapes in a beacon), `provisioner` (the zip's name).

## 1.0.0-beta.95
**No rights left behind after a change of security.** From Rodrigo's bench on 2 Dec: the S3 set back to closed (no restart) after the hybrid test, and the Wrover's Bavard and its own went on dueting for hours through it. Messages from qwerty were refused (95 of them), but the link the duet opened while the S3 was hybrid stayed open: the gate looked only at new links. "No inherit rights after a change of a Stump's security."
- **Going closed closes every link that wouldn't pass the gate now.** Each link that comes in remembers whether its key was stamped for its destination's closed cost (`Link.stamp_ok`, one SHA-256, whatever the mode), and on the switch the ones that weren't are closed, the other side told (a link close). So are the links this Stump opened to a node not known from a stamped announce. While hybrid, nothing announces a link cost, so nobody stamps their link: going closed closes them all, and those that stamp link again once they hear the closed announce (sent at once).
- **Closed, this Stump calls no node it knows only from hybrid** (`stamps.call_ok`): a pack's call (`Api.connect`) fails and the pack is told; an LXMF delivery over a link isn't made.
- `/admin`: "link closed on going closed: to bavard.bot <…> · by Chain LAN", "call not made to …", and their counts.
- Test: `gate` (the duet's link closed on the switch and the other side told, a stamped one kept; a call to a node known only from hybrid closed, one to a stamped node kept; `call_ok`; a pack's call refused and the pack told).

**Announce stamps made when the Stump is made.** The second step of the After design (*Stump Ways In* board): a closed Stump hears a new Stump only once its announces are stamped, and a board takes hours to make its stamps. Arborist and the Provisioner now make them on the computer, in seconds.
- **A new Stump lists every destination it announces within seconds of starting** (`dstamp.want_all`), its packs' too, not each on its first announce. Measured on a computer Stump with every pack: 5 destinations listed at 5, 10, 65, 65 and 305 s; now all 5 at 5 s. It says so in its log: `[stamps] 5 destination(s) to announce, 0 stamped`.
- **Arborist**, after *Make my Stump*: lets it start once (its identity is made then), waits for that line, stops it, makes the missing stamps on every core of the computer (Web Workers; plain JavaScript, about 2.6 million tries a second per core: a 25-bit stamp in a few seconds), writes `rns/stamps.json`, and restarts it to listen as before. The result says "Its N announce stamps are made". On *update*, the ones still missing from the list the board already has are made too (LaBuche, say). Any trouble or no list within a minute: the log says so and the Stump makes them itself, as before.
- **The Provisioner**, making a board Stump: the same step after it first starts (`stamp_new_board`: reading the list stops the Stump, so a try that finds none restarts it and waits), with the `--stamp-announces` code it already had. The summary notes "Announce stamps: N, made here".
- `/admin`'s stamps note says Arborist and the Provisioner make them.
- Tests: `stamps` (want_all: a door listed before it announces, other nodes' and plain destinations not, the list written once the folder is known), Arborist `repl_test` (the JavaScript search against SHA-256 across block boundaries; `makeStamps` on a pretend board: the missing made, the rest kept), `page_test` (a new Stump made from file:// in Chromium: its 3 stamps made in 2 Web Workers, on the board, each checks), `provisioner` (`stamp_new_board`'s tries and restarts).

## 1.0.0-beta.94
**The gate: closed means closed, at every way in.** From Rodrigo's bench on 30 Nov and 1 Dec, a beta.90 Wrover (no stamps) next to a closed beta.92 S3: the Wrover's lines showed on the S3, and the two Bavard packs found each other. "I don't want apps to have bypasses: it is the Stump that guards its process." Three leaks, all closed here; the first step of the After design on the *Stump Ways In* board.
- **A link always pays the destination's cost when the Stump is closed.** It used to be asked only once the destination's own announce had carried the cost — so until that destination's stamp was made (hours on a board), a closed Stump took any link to it. That's how the Wrover's Bavard pack linked straight into the S3's. Now the cost is asked from the start. A node that only heard the destination's announce before it was stamped doesn't know to stamp its key, and is refused until it hears the stamped one.
- **Messages and `#lora-mesh` broadcasts only from a sender known from a stamped announce.** The S3 refused the Wrover's announce (no stamp), so it had no key to check the Wrover's messages with; rrc_mesh took them anyway, as chat, because the Wi-Fi access mode was *open*. Now, closed, a message stops in the LXMF router itself, before the delivery proof and before rrc, the packs or the BarKeep bot: when its sender is unknown, when its signature doesn't check out, or when that sender's key came from an announce without a stamp. That last case covers keys heard while the Stump was hybrid, and keys from a file written before this release. The Stump then asks for that sender's announce, at most once a minute each. The same check applies to a `#lora-mesh` broadcast from another Stump, and to a message left at this Stump's own propagation node, which went straight to the chat around the router.
- **The chain is a door like the others.** The chain secret is checked on the hellos only; after that, a packet is taken by its sender's address, which anyone on the Stump's Wi-Fi can copy. A chain without a secret takes anyone. So closed asks the same on the chain as on LoRa, the apps' door, AutoInterface and TCP. Since beta.92, Stumps stamp everything, so only an older Stump on the chain is refused, and only when closed. Decided with Rodrigo.
- **Whether an announce was stamped is remembered** with the key, on flash (`known_destinations.json`, a fifth field). A file from an older release reads as unstamped: on a closed Stump, everyone is heard again from their next stamped announce.
- **/admin names what the gate refused** (*On the air → Stamps and announcing*, closed): the counts now include messages and broadcasts, plus the last few refusals, each with what it was, from or to whom, by which way in, and how long ago ("message from Wrover <3f2a91bc> · by Chain hub · 2 min ago").
- **Hybrid is unchanged.** A message the Stump can't check is still taken as chat only (no role, no tier) when the Wi-Fi access mode is open, and the Stump asks for that sender's announce.
- Tests: `gate` (each leak reproduced on the old code's terms and closed; the chain refused like LoRa; the propagation node's deliveries; broadcasts; the stamped mark kept on flash and an older file read as unstamped; /admin's list), `stamps` updated (a destination without its own stamp yet now asks its cost).

## 1.0.0-beta.93
**/admin: stamps where you see them, the radio's times right; and the documentation brought up to date.** From Rodrigo's look at /admin on 30 Nov: the stamps' numbers said little, the radio showed ages of hundreds of millions of seconds, and hybrid or closed hid three folds deep.
- **Stamps and announcing, a card of its own** under *On the air*, right after the radio, with a tile at the top (*Hybrid · stamps 2/2*). Hybrid or closed comes first, as a plain choice with what each does, then the announce timer, *Announce now* and LXMF stamps; it saves on its own (`/admin/air`). It was inside *Stump settings → Announcing*, which no longer exists.
- **What the stamps did, in words, since the Stump started:** the announce stamps (all kept, or "1 of 2 stamped; the next: 25% of the usual work, 1 min spent (about 3 min more at this pace)", where it showed a raw count of tries), the path requests stamped and how long each took on average, the link requests stamped and those sent without, what a closed Stump refused, and LXMF stamps only when they're on ("nobody has asked this Stump for one yet" instead of two zeros).
- **The radio's "last packet" and "connected for" were wrong on a board** (`/admin` → Radio, live): the page took the phone's clock minus the board's, which counts from 2000, and showed about 946,684,800 s. `/hw.json` now gives the ages, worked out on the Stump (`last_rx_s`, `since_s`), the page shows them as "4 s", "2 min", "3 h 5 min", and they stay right when the board learns the time (its clock jumps 30 years; the radio's times are shifted with Reticulum's).
- Tests: `admin_stamps` (the card and its tile, saved alone, closed and its refusals, the telemetry in words, the radio's ages across the clock jump; checked to fail without the clock fix), `address_announce` updated.
- **The door's reference test failed now and then** (on `main` too: 1 run in 4 here), from the test, not the Stump: with stamps on, Reticulum 1.6.1 makes every stamp in one worker, one at a time, so the phone app's path-request stamp could wait behind its own first announce stamp (minutes on a busy machine) past the 40 s it was given; it now has 300 s. And a stamp worker Reticulum forks could outlive its app and keep the app's port, so the next app there couldn't open its interface: each program is now stopped with everything it started. Worth knowing for apps on 1.6.1: their very first message can wait behind their own announce stamp.

**The documentation** (no change to what a Stump does):
- **README: two repositories, the same files.** SandBox_Stump_On is where Stump is developed and every beta released; LaBuche-Stump holds the stable releases, betas promoted after running on real Stumps, files unchanged. It said LaBuche-Stump "no longer changes". The README is the same file in both, so it names both and never says "this repository". It also gains Stump OS, the door and stamps, and what was tested on hardware since beta.87.
- **docs/RELEASE.md: promoting a beta to stable**, and why a tag is pushed alone (GitHub starts no workflow for any tag when more than three go in one push).
- **docs/REFERENCE.md**: Stump OS, the apps on the Stump's Wi-Fi (the door and local discovery), Reticulum 1.6 stamps; `STAMPS` and `LXMF_STAMPS` in the configuration.
- **CLIENT_QUICKSTART.md**: matches beta.92, with the changes a client most needs, newest first; `ts` is Unix time on every Stump (beta.88), and before 2020 means "time unknown".
- **COMMANDS.md, FIELD_TEST.md**: entering over LoRa says nothing for `#lora-mesh` (beta.91).
- **ENGINEERING_NOTES.md**: why the door is UDP, why entering over LoRa is one packet, why stamps have no off switch, message times on a board.
- **THREAT_MODEL.md**: the door (UDP 4243, no secret, no per-app limit) and closed stamps. **BENCH.md**: section 3e, what beta.87 to beta.92 need on real hardware. **ROADMAP.md**: section 7. **PC.md, PI.md**: the door on a computer without local discovery; the stable and beta Stump OS lists.
- `config.py`: the greeting's comment said it was sent to each mesh peer; nothing has sent it over the mesh since beta.91 (the NomadNet pack shows it).

## 1.0.0-beta.92
**Stamps, all of them.** Reticulum 1.6 puts a proof of work (a stamp) on what uses the network: announces, path requests and link requests. 1.6.1 makes them and takes traffic without; 1.6.2 is planned to refuse traffic without. A Stump made only the first, and only when asked (beta.86): from the day nodes refuse, it would not have been heard, nor found a route.
- **The Stump makes every stamp, always.** No switch.
  - **Announces**, as since beta.86, now on for everyone: worked out once per destination and kept. A board works on its own between everything else (how long on an S3 is still to be measured); `python3 provisioner.py --stamp-announces` does it on a computer in seconds. Until a destination has its stamp, its announce goes without.
  - **Path requests**: each one is stamped (cost 15.8, Reticulum's) before it goes. At once on a computer; some seconds on a board, during which the request waits. A request passed on for another node goes with that node's own tag and stamp, as Reticulum does (before, the Stump asked again in its own name): no work, and the asker's stamp is good for every hop.
  - **Link requests**: when the destination announces a cost (LXMF asks 3.25 of links to a mailbox; a NomadNet node or any other destination 12.5), the link's key is made until it is worth it. Each try is a key, so on a board without its native crypto this is slow: past 2 seconds (6 on a computer) the request goes unstamped, and the log says so.
- **Hybrid or closed** (/admin → Stump settings → Announcing; `STAMPS` in config.py). What the Stump does with other nodes' traffic:
  - **Hybrid** (the default): taken with or without a stamp. Reticulum 1.6.1's own behaviour; it talks to everyone.
  - **Closed**: an announce or a path request without a stamp worth the cost is refused, and so is a link request to one of the Stump's destinations (which then announce the cost they ask: 3.25 for the mailbox and the propagation node, 12.5 for the others). What 1.6.2 is planned to do. A closed Stump no longer hears a node that doesn't stamp: Reticulum before 1.6, or a Stump before this release. /admin counts what it refused.
- **A stamp's worth is read as Reticulum reads it.** Costs have fractions (15.8, 23.5); Reticulum compares against a table a board's 32-bit floats can't work out. `scripts/make_stamptab.py` writes it (`urns/stamptab.py`, 1.3 KB), and the reference tests check it is Reticulum's.
- A path request now always carries the Stump's id (as every Reticulum 1.6 request does), and is 64 bytes.
- **The "Announce stamps" box is gone** (`ANNOUNCE_STAMP` in a config.py is no longer read).
- Not measured: any of this on a real ESP32. On this machine's MicroPython a path-request stamp takes 0.06 s; a board is perhaps 50 to 100 times slower.
- Tests: `stamps` (firmware: each stamp made and checked, both modes, Reticulum 1.6.1's own verdicts on stamps near each cost); against Reticulum 1.6.1 (reference): the table, a stamp's worth at 3,000 random stamps, the Stump's path request under 1.6.1's own check at the real cost, 1.6.1's stamp under the Stump's, link keys both ways, the link cost on an announce both ways, a closed Stump with 1.6.1's own stamped and unstamped announces.

## 1.0.0-beta.91
**Entering over LoRa: one packet.** From a field test (29 Nov): close to a minute to enter LaBuche from a phone 800 m away, while a direct message at the same distance was quick. The radio was fine; entering was doing too much. Decided with Rodrigo: straight into `#lora-mesh`, no greeting, the people list only when asked, nothing from before, everything fetched just in time.
- **A person over LoRa lands in `#lora-mesh` and it isn't said.** The landing line (`→ #lora-mesh`) went out at every entry, a message and its proof on the radio. It is sent only when the room is another one: a tiered `#lora-mesh` sent them to `#main`, or they're put back in the room they were in.
- **No greeting over LoRa.** People ask `/help`. The greeting text stays in /admin (the NomadNet pack shows it on its page).
- **Nothing from before they came.** Landing, and every `/join`, replayed up to 10 lines of the room: a batch of several packets, so a link over the radio. A room's lines now start when the person arrives. DMs waiting for them still come.
- **So an app's "I'm here" gets no answer.** A message with no text puts the person in the room: one packet and its proof. `/names` is answered when asked (an app's refresh), with the names alone.
- For apps: nothing to change to keep working. An app that sends `/names` on entering gets the names without the landing line; one that reads `→ #room` still gets it whenever the room isn't `#lora-mesh`. To enter in one packet, send a message with no text and show `#lora-mesh` at once (docs/CLIENT_QUICKSTART.md).
- Not measured: the time this saves on a real radio.
- Tests: `mesh_landing` rewritten (no answer to "I'm here", nothing from before on landing or /join, the landing line only for another room, an older app's /names).

## 1.0.0-beta.90
- **The door: a message from the radio reaches an app on the Stump's Wi-Fi at once.** A Stump with a radio hears the mesh, but an app on the same Wi-Fi (the Stump's own, or a home network both are on) could only reach its pages: the Stump had no Reticulum link to it. So a message sent from the park over LoRa to a FireFly at home stopped at the Stump; the sender fell back to the propagation node, and the FireFly got it at its next sync, up to half an hour later (LaBuche and an R36MAX on one home Wi-Fi, Nov 28).
  - The Stump now takes Reticulum over UDP from the apps on its Wi-Fi, on port **4243**, and relays between them and its radio. Nothing to set, on the Stump or on the router.
  - **An app is at the door from the first thing it sends, and stays.** A standard Reticulum app works with a plain `UDPInterface` listening and forwarding on 4243, with nothing of ours: it is kept however long it only listens (Reticulum sends nothing by itself while idle). Only a 17th app pushes the quietest out. FireFly also says a small hello every 20 seconds or so (`STUMPDOOR1`, answered `STUMPDOOR1ACK`) to know the Stump is still there; nobody has to.
  - **No secret**: the people on this Wi-Fi already reach the Stump's chat. The chain between Stumps is another thing and keeps its own.
  - **Not on a computer Stump with local discovery on**: Reticulum's AutoInterface already does this there.
  - The Stump says it has a door in its answer to `STUMP?`: `"door": 4243`.
  - It shows in `/admin` → *On the air* → *Interfaces* as *Wi-Fi door*. Up to 16 apps on a board.
- Tests: `door`; with the real Reticulum and LXMF, `tests/reference/test_door.py` (a message from the radio side reaches an app at the door in seconds, and again after 90 quiet seconds).

## 1.0.0-beta.89
- **/admin shows the Stump's interfaces** (*On the air* → *Interfaces*), the way FireFly shows its own (the CyberForest project's `proposal-interface-names` v2). Each interface is two lines: a plain label with up or down (LoRa radio, Stump chain, Local network, TCP; translated), then, small and grey, the interface exactly as this Stump's Reticulum prints it, e.g. `WiFiSerialInterface[Heltec Bridge]`: the line to quote when asking for help. Under it, in `rnstatus`'s words: Mode (only when it isn't Full), Peers (the local network), Traffic sent then received. A Stump runs its own Reticulum code, so the names are its own; nothing is renamed and no setting changes. The card's summary says how many are up.
- **Entering over LoRa is quicker** (from a field test: FireFly Android to LaBuche at 800 m, where checking the room "took forever"):
  - **an answer goes out at once.** What a person's message gets back waited for the send loop's next pass, up to 5 s each time; the loop is now woken for it (at most 8 such early sends between two passes, like a pass itself);
  - **one message instead of three on landing.** The landing line (`→ #room`), the greeting and a one-line answer (`/names`, what FireFly sends on entering) go as one message when they fit a single packet: one packet and one proof on the radio, not three. An answer of several lines (`/rooms`, `/help`, the board) stays a message of its own, as clients read it;
  - **the greeting once per person** since the Stump started, not at every return after 5 quiet minutes.
  Nothing changes in what a client reads: the same lines, in the same order.
- Tests: `admin_interfaces`, `mesh_landing`.

## 1.0.0-beta.88
- **Meter 1.5: three readings made plain, and the airtime to apps apart** (from LaBuche's /meter after 14 hours):
  - to apps, **how many went by radio and their bytes** ("36 packed, of them by radio 22 (1010 B)"): an app reached over the Wi-Fi or TCP (FireFly on Android has both) costs no airtime, and now isn't mixed in. By radio = the app's path comes in on the radio, or no path yet with a radio on;
  - nothing counted reads a dash, not "100 %" ("by radio 0 messages, 0 B of text → 0 B sent (—)");
  - the chain's line gets its share like the others ("425603 B → 249853 B (59%)");
  - the line from apps says its bytes are **estimated**: each line is packed again on the Stump to count it, not read off the radio, so a long repeated line (a stress test) shows a few percent where chat shows about half.
- **A board's message times are Unix time** (from the Android team). On an ESP32 Stump, the "ts" of room lines and DMs in /poll was MicroPython's clock, which counts from 2000, without the 946684800 s the rest of the firmware adds: a client dated a DM relayed by LaBuche 1996-11-21 and sorted it before older ones. `rrc.unix_now()` now stamps them, and the two things that compare with them use it too (a DM's lifetime, how far back #lora-mesh catches another Stump up). Computer and Pi Stumps were already right. Until a board learns the time from the network its messages read early 2000: a client can take anything before 2020 as "time unknown".
- Tests: apps by radio or not (no path, a path on another interface, a path on the radio), the dash, the chain's share, the estimate (`meter_pack`); `unix_ts` (a board's ts in Unix time, the DM lifetime and the #lora-mesh catch-up on the same clock).

## 1.0.0-beta.87
- **Stump OS: a Stump on a Raspberry Pi, no terminal** (`final_firmware/docs/PI.md`; maintainers: `pi/README.md`). A card image for Pi 5, 4, 3B+ and Zero 2 W: Raspberry Pi OS Lite 64-bit with the Stump set up by its own Provisioner. Write it with Raspberry Pi Imager (or pick it from Imager's list, with Stump OS's catalogue added once), plug the Pi in:
  - the Pi's Wi-Fi is the Stump's **open hotspot**, Stump-XXXX (particular to each Pi), at every boot, taking the chip from any other Wi-Fi set on the Pi; every name a phone asks is answered with 10.42.0.1, so the **sign-in page pops up by itself**;
  - **each Pi makes its own identity** at its first start (none in the image) and names itself Stump-XXXX;
  - the Stump runs from boot on port 80, restarted if it stops; a Heltec on USB later is found by itself;
  - **the admin password is chosen at the first visit to /admin** (`ADMIN_CLAIM`), only until one is set; `stump-reset-admin.txt` on the card's boot partition clears it again;
  - **update in place from /admin** (Ethernet for the internet): the newest release downloaded, its signature checked with the key already on the Pi, its Provisioner run on the Stump as an update -- settings, identity, rooms and files kept; anything that doesn't check changes nothing;
  - **shut the Pi down from /admin** before unplugging it.
  - Built by CI with pi-gen on an ARM runner after every release (and on any push touching `pi/`), checked without a Pi (its files, the Stump running inside it), put on the release with Imager's catalogue. The first real boot is a bench test.
- **CI tests the computer Stump on ARM Linux** too (the processor a Pi has).
- **settings.write_config:** a later line for the same key in config.py, which would have won at the next start, is removed when the key is written.
- The release zip carries `pi/` (a Pi updates itself from it).
- Tests: `stump_os_test` (the claim, the Pi's card, update and shutdown requests), `stump_update_test` (an update from a fake GitHub signed with a test key; a wrong signature, a wrong download, GitHub unreachable: nothing changes).

## 1.0.0-beta.86
- **Announce stamps, your choice** (/admin -> Stump settings -> Announcing, off by default). Reticulum 1.6.1 puts a proof-of-work stamp on announces, and a node can be set to ignore announces without one. Ticked, the Stump adds its own to every destination it announces: the same format, strength 25 (1.6.1's default target; a node enforcing stamps asks 23.5 by default), 18 bytes more per announce. A stamp depends only on the destination, so it's worked out once and kept (`rns/stamps.json`):
  - a computer Stump works it out in the background (about a minute each);
  - a board works on it a slice at a time between everything else (much longer; the time on an S3 still to be measured);
  - or faster: `python3 provisioner.py --stamp-announces [PORT|FOLDER]` works out what the Stump lists in `rns/stamps_wanted.json` with every core of the computer (8–16 s each on a 2-core machine) and copies them over; the Stump takes them within a minute and announces again.
  - Until a destination has its stamp, its announce goes as before. /admin shows how many are ready. The stamp asks no stamp of links to the Stump (link cost 0).
- **Meter 1.4: `/meter ann`.** The announces sent, their bytes, and how many of those bytes are stamps, to see what stamping costs in airtime. On the Wi-Fi page, `/meter` shows it too.
- Tests: Reticulum 1.6.1 takes a stamped Stump announce under stamp enforcement, and refuses an unstamped one (reference); the stamp maker, the files, a stamp that doesn't check (`announce_stamp`); `--stamp-announces` (Provisioner); `/meter ann`.

## 1.0.0-beta.85
- **A Reticulum 1.6.1 node's announce reads right.** Reticulum 1.6.1 (out 18 Nov) stamps every announce: it appends a marker, flags, a 14-byte proof-of-work stamp and the link cost to the announce's app data. Reference Reticulum hands applications the app data without it; urns didn't, so a 1.6.1 node's name read with 18 bytes of stamp after it (CI's NomadNet test: the Stump listed the node under its hash). urns now leaves the stamp out of what it keeps (the stamp isn't checked: 1.6.1 doesn't enforce stamps by default, and still takes a Stump's unstamped announces). 1.6.1's stamped path requests already read right.
- **A reply waits for a 1.6.1 app's path.** A 1.6.1 app answers a path request only once its announce stamp is made: 16 s on CI the first time, minutes on a phone. The Stump gave up on a reply after 15 s, and the reply was lost (CI's AutoInterface test: the app's message arrived, the Stump's answer never did). An LXMF message now waits up to 3 minutes for its recipient's path, asking again every 30 s after the first 15 s (the radio's airtime); other path waits are as they were.
- Tests: `announce_stamp` (new); the NomadNet and AutoInterface tests pass against Reticulum 1.6.1, their reference app using a cheap stamp so they never hang on making one.

## 1.0.0-beta.84
Two findings from the r36max team's review, and a third found while fixing them.
- **Removing a pack deletes only the pack's own places.** With "delete what it keeps too", the Provisioner and Arborist took the folders to delete from the pack's record (`.from_pack`), read from the board or the Stump's folder, and trusted it. A tampered record could empty a board's SD card, and on a computer Stump an entry such as `/` or `..` reached outside its folder: anything the user running the Provisioner owns. Now only `plugins/<its plugin>`, its own Tools section (never one the Stump ships) and `home/<one file>` are taken from it, home files are deleted one by one, and a folder such as `lib/` given an `install.py` is never taken for a plugin.
- **A pack's name must be a plain name** (as Arborist already asked). A downloaded pack named `../..` wrote its tools outside a computer Stump's folder, and removing it deleted there. A pack zip is also unpacked under a plain name.
- **An identity that won't read whole is never taken as "no identity".** On a CAM, a garbled read let a restore write the new identity over the old one without saving it. The board now sends each identity file's size and SHA-256 and the copy is checked against them (tried twice); a computer Stump's damaged file counts too. A restore then stops and changes nothing, and nothing is made over it. When only the mailbox key differs, the one there is saved first too. Same in Arborist.
- Tests: the crafted record (kept relative, so it can never reach outside the test's own folder), garbled reads, a mailbox-only difference, a damaged file, unsafe pack names.

## 1.0.0-beta.83
- **Meter 1.3 and Marco Polo 1.0 pass their own hash check again.** beta.82 renumbered a line in each after they were hashed, so Arborist and the Provisioner's shelf refused them. Both are rehashed; nothing in them changed.
- **A test checks every pack the release ships** against its hashes (`tests/provisioner_test.py`), so a stale pack fails the tests instead of reaching a release.

## 1.0.0-beta.82
The test repo (potential-broccoli) merged in: packed text, the November code review's fixes, and two tester packs. It had numbered this work "beta.74", then "beta.78"; it ships here as beta.82, with everything of beta.74 to beta.81.
- **Packed text: more of a chat line in each LoRa packet.** A packet holds 295 bytes of LXMF content whatever is in it; what a Stump sends is text, in three languages, much of it its own replies. Between two ends that both say they read it (a fifth item in their LXMF announce, `{"z": 1}`), a message's content now goes packed (`urns/ztext.py`): about 60% of its bytes for ordinary chat, a sixth for `/help` (800 bytes, a link and a transfer, now 134 bytes, one packet). To anyone else (Sideband, MeshChat, an older FireFly or Stump) text goes as it always did.
  - The format is a standard one cut to size: a DEFLATE block whose Huffman tables and dictionary are fixed and never sent. Reading it is the platform's own inflate (MicroPython's `deflate`, zlib on a computer), at most 2048 bytes out: no parser of ours meets what the radio brings. Writing is 80 lines of Python, the same file on a board, a computer and in FireFly.
  - `#lora-mesh` between Stumps over the radio: a piece is sized as sent, so more lines go in the same bytes on the air (a long names list often whole); the broadcast for several Stumps goes as `lb2`, packed, when all of them read it.
  - `LXMF_PACKED_TEXT = False` in config.py turns it off. Docs: CLIENT_QUICKSTART, *Packed text*.
- Tests: `ztext` (the format's tables and fixed messages; never longer; random and cut-short contents; the announce flag; who gets packed text; switched off; radio pieces; `lb2`); `tests/reference` (the announce still reads in upstream LXMF; packed messages both ways with reference LXMF and plain zlib; a batch too long for one packet fits packed).
- **Meter pack** (`packs/meter-pack`): a tester's counter of what the Stump sends people's apps. `/meter` gives the bytes of text, the bytes as sent and how many messages fit one LoRa packet; `/meter 3` sends a fixed 403-byte test text (over a link as it is, one packet packed). `/meter room` estimates from the room's own latest lines, from the Wi-Fi page too (which is told that only LXMF messages are counted). It runs on any firmware since beta.53, so a kit is measured on beta.77, updated, and measured again. Since 1.2 it also counts what goes to other Stumps (a room's lines over the chain or the radio, the radio broadcast), which is all there is to count when everyone is on a Wi-Fi page. Since 1.3 the radio is counted apart from the chain, and so are the lines people's apps send in. It only counts: nothing sent is changed, nothing stored. Test: `meter_pack` (passes on beta.73, beta.77, beta.81 and this release).
- **Marco Polo pack** (`packs/marcopolo-pack`): a tester's call and answer between Stumps. `/marco start 10 3 30` on one Stump writes ten calls in `#lora-mesh`, 30 s apart; every other Stump with the pack answers polo; `/marco` gives, for each, the polos back, the calls lost and the round trip (min / average / max). The lines travel as a person's do, which is the path being timed; a long call answered only once its last piece is in. Nothing on the air until a run is started. Test: `marcopolo_pack` (passes on beta.73, beta.77, beta.81 and this release).
- **Code review, Nov 2026**, the fixes that came with it:
  - **A message carrying an LXMF stamp was dropped by a board as forged.** A stamp is a fifth item after the four that are hashed and signed; to get the message's id the router packed those four again. A board's floats are 32 bits: the timestamp read and written back wasn't the sender's eight bytes, the id came out different, the signature failed ("its signature doesn't match its sender"). Never on a computer Stump, nor in the tests against upstream LXMF (both have 64-bit floats). The id is now made from the bytes received.
  - **The LXMF router remembered without limit**: the id of every message taken in (30 days each, and a pass over all of them at each message), and a name for every address that ever announced, of any kind. Messages from addresses not heard yet cost their sender nothing to make, so a radio (or a device on the Wi-Fi) could fill a board's memory. Both are bounded now (256 ids and 160 names on a board, 4096 and 768 on a computer), the oldest going first; expired ids are cleared once a minute.
  - A packet, a link packet and a resource are taken in by one function (three copies had drifted: only one marked how the message was encrypted, only one proved a repeated packet). The announce's data is made in one place: a stamp cost asked for at registration was in the first announce only.
  - The Provisioner's manifest leaves out hidden files and folders (a linter's cache left in `final_firmware/` was taken for firmware).
  - urns: imports nothing used (49, mostly `gc` beside `_gc_collect()`), in 19 files. No change in behaviour.
  - Tests: `lxmf_router` (a stamped message with a real 64-bit timestamp; the three ways in; repeated packets; the caps); `provisioner` (hidden files). `lxmf_router` fails on beta.73: the stamped message refused, 204 ids held where 50 are allowed.
  - Noted for later, not changed: docs/TODO.md (*From the review of November 2026*).

## 1.0.0-beta.81
After beta.80 the Mac set aside the dead home Wi-Fi route to a FireFly, then waited: its path request went unanswered (FireFly confirms its own Wi-Fi link can't send on Android), and the S3 didn't answer it either.
- **A Stump answers path requests from what it heard, on a board too.** Its store of recent announces threw out any one when full (a MicroPython dict keeps no order: `next(iter())`), often the one a live path answers with; now the oldest one no path uses goes. And a destination that keeps announcing the same way has its stored announce renewed when it's gone. The S3 answers the Mac at once.
- **`/node.json` never says `"name": null`**: its name from its settings until the node has set it (FireFly showed a "null" Stump).
- **A client put back in its room (beta.79) before its name is heard again keeps the name it had**, so the "✓ ~nick" in that room is its own: FireFly switches rooms on its own join line.
- Tests: `announce_cache` (new), `mesh_still_here`.

## 1.0.0-beta.80
- **A route that doesn't deliver is set aside.** On the kit, the Mac never answered a FireFly on LoRa (`/auth`: no answer; nothing it wrote reached the phone). The Mac, like every computer Stump, finds Reticulum apps on its home Wi-Fi (its Local network): it had heard the phone there once and kept a 1-hop path to it over the Wi-Fi, which the phone didn't take messages on; the FireFly's own announces, over the chain through the S3 (2 hops), were turned down as worse, for a day at a time. The boards, with no Local network, were fine. Now when two messages running to a room's client get no delivery proof over its route, while its announces come in over another, that route is set aside for an hour and another asked for; the client's next announce or the chain's answer is taken, and its answers reach it. A client heard no other way is only away: its route is kept.
- Tests: `path_fallback` (new: the Mac's case, a proof in between, a client heard one way only, an hour later), `pc_lora_client_chain` (new: a LoRa client, on a simulated Heltec, adding a chained Stump with no radio from its QR code, writing to it, `/auth` answered and checked).

## 1.0.0-beta.79
Asked by the FireFly team:
- **The release in the QR code.** `/address`'s link (its QR code, and *Open in FireFly*) ends with `&r=<release>`, the string the beacon carries in `r`. An app adding a Stump from its code knows at once whether it can skip `/auth` over LoRa (beta.71+), before any beacon. A hint only; the signed beacon has the last word. Apps that don't know `r` ignore it.
- **A LoRa client stays in its room without a keepalive.** A quiet one was dropped after 5 minutes (`MESH_PEER_TIMEOUT`) unless it sent something. Now, at no airtime of its own:
  - the delivery proof its LXMF sends back for each line the Stump pushes it counts as "still here": while the room talks, a client that's listening stays; one that's gone stops proving and leaves after 5 minutes, as before;
  - so does an announce of its own (signed), for a room gone quiet;
  - one that left anyway and comes back within an hour returns to the room it was in (if it may still be there: tiers, bans), not to `#lora-mesh`.
- docs/CLIENT_QUICKSTART.md says so (the link's `r=`; presence: no keepalive needed).
- Tests: `mesh_still_here` (new), `address_announce`, `pc_power`.

## 1.0.0-beta.78
- **Bavard 1.3: a lone Bavard talks in a shared room too.** With `#bavard` shared beyond its Stump (`/setchan … -wifi`), a Bavard posted nothing there unless it was in a duet: alone in the mesh it went quiet, as if broken. Now one that hears no other Bavard says its numbers there, as when the room is local; once others are about, only the duet shows, as before.
- Tests: the pack's own (`bavard_four`: alone in a shared room, numbers; the others heard, quiet; the others gone, numbers again).

## 1.0.0-beta.77
- **Choices in the Provisioner's questions are bold**: the key and what it does, "Press **e** to **change a section**", "**s**: **the storage** · **a**: **all the questions again** · **Enter**: **nothing**", **[Y/n]**, a numbered option's number and name. They read as part of the sentence before, easy to miss. Bold only on a terminal that shows it; piped or in a log, plain. An answers file keys each question by its words, as before.
- Tests: `provisioner` (marked, the same words, the same answers-file key; bold on a terminal, plain elsewhere; no prompt left offering Enter unmarked).

## 1.0.0-beta.76
- **A Stump's identity, kept in a file.** A fresh install made a new Stump on the mesh: a new address, a stranger to the Stumps it was chained with. Now its identity (its Reticulum keys, and its propagation mailbox's) can be saved in one file, `<its name>.stump-identity`, and brought back:
  - `--save-identity [PORT|FOLDER] [FILE]` and `--restore-identity PORT|FOLDER FILE`; the restore also takes an old Stump's folder (`~/Stump.old`) in place of the file. The identity it had is saved first.
  - A first setup asks whether there's one to bring back, and offers to save it: a computer Stump's identity is made before it first starts, so it's saved at once; a CAM's once it has started.
  - Arborist's **Settings** tab: *Save its identity* and *Bring a saved identity back*, in the same format.
  - Only the identity: settings are typed again. No passphrase; the file says what it is: whoever has it can be that Stump. Keep it safe, and never run two Stumps with one identity.
- Tests: `provisioner` (saved, read back, a folder, damaged files; brought back onto a computer Stump and a board, the one it had saved first; the setup's questions), `arborist` (on the pretend board; the Provisioner's and Arborist's files read by each other; the Settings tab).

## 1.0.0-beta.75
- **Packs, on their own.** Changing a Stump's packs meant going through its whole setup again. Now:
  - **`python3 provisioner.py --packs`** (or `--packs PORT` / `--packs FOLDER`): one Stump's packs, a board's or a computer Stump's, each pack here and each pack it has, with the version on it and the one here; **install**, **update** or **remove**. Removing asks whether what the pack keeps goes too: its saved data, Tools section, home files and theme. Nothing else is asked or changed. The Provisioner's menu for a CAM opens the same screen.
  - **The setup asks packs in a step of their own**, **Packs**, with their own settings, before "Everything else" (which no longer has them); the review's `e` asks it again alone. A pack's bot and look are offered there.
  - **A `--pc` update** brings the packs it has up to date, then offers `p` for its packs screen, instead of a question per missing pack (an answers file still answers those, as the RK3326 Provisioner does).
  - **Arborist** gets a **Packs** tab: what the Stump has (with *Remove*, asking the same), and *Install or update a pack* (moved from the SD card tab).
  - Each install records the pack in its plugin folders (`.from_pack`: name, version, Tools section, home files, theme), so it's updated and removed whole later. A pack from before beta.75 shows its version as not recorded until its next update.
- Tests: `provisioner` (the screen on a computer Stump: install, update, remove with and without its data; a board's packs read; the setup's Packs step from an answers file; the `--pc` update), `arborist` (records, listing and removal on the pretend board; the Packs tab).

## 1.0.0-beta.74
- **Updates clean up after themselves.** An update copied the new files and never removed the ones a release had dropped: a computer Stump updated through beta.73 still had `flasher_ui.py`, retired in beta.41. Now every update (`--pc`, `--upload-app` and the wizard's on a board, Arborist's **Update a Stump**) removes the files an earlier release put there and this one no longer has, and names them. Only those: a Stump's settings, identity, data and packs are never touched, nor a file inside a pack's folder.
- The list is `RETIRED_FILES` in `provisioner.py` (for now `flasher_ui.py` and the native `lib/ed25519_fast_xtensawin.mpy`, 49 KB on a WROVER). `scripts/update_manifest.py` adds a file there when it leaves the firmware, and takes it off if it comes back; Arborist carries the list.
- Tests: `provisioner` (a computer Stump and a board: the retired files go, settings, data, identity and a pack's file stay; the list never names a file this release ships; `update_manifest` adds and drops); `arborist` (on the pretend board, and an update from the page).

## 1.0.0-beta.73
- **stumpid could be left switched off, and /admin with it** (the kit's WROVERs). If the board was reset while stumpid was starting, safe mode switched it off until someone turned it back on in /admin; but stumpid checks /admin's password, so every password was refused there, and `/auth`, `/whoami` answered "unknown command". Arborist and the Provisioner reset the board, or stop it for a prompt, each time they connect, so it happened in normal use. Now:
  - safe mode never switches stumpid off (it's the access control); one an older firmware switched off is back on at the next start;
  - stopping the board on purpose (Ctrl+C) while a plugin starts no longer puts the next start in safe mode;
  - a built-in plugin (stumpid, fservbot) that fails to start is tried again a minute after the boot;
  - while stumpid isn't running, /admin's login checks the password in config.py itself (fail-closed, as a rescue start already did), so it can be turned back on there;
  - `/auth`, `/whoami`, `/admin`, `/invite` with stumpid down say identity checks are unavailable and why, not "unknown command".
- Tests: `stumpid_safe` (the kit's board as it was: stumpid back on; /admin's password without stumpid; the answers; the retry; Ctrl+C while starting). It fails on beta.72 as on the kit: only fservbot running, `/auth` unknown, /admin refusing.

## 1.0.0-beta.72
- **A LoRa Stump's first line after it starts was lost on the other radio Stumps** (kit finding 19). Its #lora-mesh broadcast reaches them before its beacon does, and they dropped it ("not a Stump yet"); it was never sent again. The Stumps without a radio got it (a message of its own). Now a broadcast from a Stump not known yet is kept a while (2 minutes, a few per Stump, from a few Stumps) and taken once its beacon is in, checked as any (its signature, played once). The kit bench on a PC failed on this every run (CI too: #88 timed out on it).
- Tests: `lb_hold` (kept, then shown in order once the beacon is in; a forged one never; played again later shown once; bounded).

## 1.0.0-beta.71
- **A message over LoRa the Stump can't check no longer carries its sender's rights.** An open Stump takes a message it can't check yet (no announce heard from that address, so no key), as LXMF clients do. It was treated as that address in every way: anyone could send as an op's address to a Stump that hadn't heard the op's announce, and kick, mute, ban. Now such a message is chat only: no role (op, mod), not verified for a room's tier, `/invite`, or the access modes; and the Stump asks for the sender's announce (a path request, once a minute at most), so their next message checks out. The admin's password still works (the password is the proof). Hybrid and mandatory Stumps drop these messages, as before.
- **No /auth needed over LoRa** (FireFly's request): a LoRa sender whose messages check out is verified as its identity for a room's tier (minted-only, invite-only), `/invite` and `/whoami`, as /auth made it. `/auth` over LoRa still works (typed by hand; older Stumps).
- Tests: `lora_proof` (an op's address sent from without a key: refused, then the real op's message works; the path request; the password; FireFly verified without /auth; a message that can't be checked in between; hybrid as before). It fails on beta.70: the forged kick, mute and ban went through.

## 1.0.0-beta.70
- **/names on a Stump that hears the others over its radio lost people** (the S3 on the kit, once eKoms or BGARE had about 10 people in #lora-mesh). A Stump's names list goes as one line, `[NAMES] ...`; over the radio it was cut into 170-byte pieces (200 for a send to one Stump) like any long line: mid-name, and every piece after the first without its `[NAMES]`. The other Stump kept the first piece and showed the rest in #lora-mesh as a line from that Stump. The Stumps without a radio got the list in one message, whole. Now a long list goes in parts between whole names, `[NAMES 1/3] ...`, read back whole: shown as the parts come, and whoever isn't listed dropped only once the last part is in (a part lost: the next list is whole). To a Stump too old to read parts (its beacon has no `np`), as many whole names as one line holds. A line beginning `[NAMES` is never shown as chat.
- A Stump not known yet sending a room's scope over the radio (`[ROOM] #bavard wifi 1`, titled `#bavard`) is taken as a Stump, not shown in #lora-mesh as a line from "mesh-…".
- Tests: `names_parts` (the split, the reading back, a part lost, someone leaving, older Stumps, the radio broadcast, a Stump not known yet); `pc_lora_names` (the kit bench) with a crowd of 20 on one LoRa Stump: listed on every Stump, no piece as a line -- it fails on beta.69 on the Stump with the radio, as on the kit.

## 1.0.0-beta.69
- **Two moderation fixes**, found by the new tests:
  - `/deop`, `/demod`, `/unban`, `/unmute` (and the others) naming someone who can't be found, or a name two people share, crashed the command instead of saying so. Now: "no such person", or the list of who matches (with their short hash, to pick one).
  - An op of every room (`-stump`) couldn't make a mod of someone who's op in a single room: the "not on someone of your rank" rule applied to every command. It now applies to what acts against someone (kick, mute, ban); naming a mod, or lifting a mute or a ban, harms no one.
- Tests, a review of moderation on top of `/admin`:
  - `mods_more`: `/deop` and `/demod` (absent, by name, by hash); `/mode` shown, `-t`, `-stump`; `help mods`; acting on oneself; a mod's `/bans`; an op in one room who's mod everywhere; a nick change; two people with one name; `/unban`, `/unmute` of someone absent; a kick from another room; bad mute minutes; the list full; a damaged mods.json; the admin password locked out after 5 tries; a room forgotten not counted as a wrong password; plugins see the commands; the password never shown (rooms, DMs, topics, mods.json).
  - `mods_paths`: over the mesh (an op on Sideband mutes, kicks, bans; a banned mesh user's `/join` refused; `/names` with @ and %); the web page's refresh (kicked or banned: back in #main; a total ban: nothing to read, nothing posted); someone on another Stump muted then unmuted; no voice note under a total ban; with the access modes (stumpid hybrid, mandatory).
  - `nomadnet_pack`: a room ban refuses JOIN; a total ban and the hub sends nothing, takes nothing; unbanned, lines again.

## 1.0.0-beta.68
- **LoRa Stumps stay in #lora-mesh on a chain's Stump without a radio** (the kit bench: a chain of an S3-CAM with a radio and a WROVER without, and two WROVERs on LoRa in no chain). The WROVER put the LoRa Stumps in #wifi-mesh, their lines and their people too, and #lora-mesh missed them: it reaches them only through the S3, so their path and messages come over the chain link, and that's what made a Stump "of the chain". Now a Stump whose beacon says it's in no chain, or in another, is a LoRa Stump however it's reached. That's every beacon since 1.0.0-beta.63: `ch` only when in a chain. Its beacon reaches the chain's Stump without a radio too (it's an announce, passed on through the chain); one placed in #wifi-mesh before it came moves to #lora-mesh as soon as it does. Shared rooms (`-wifi`) aren't offered to them either. A Stump too old to say still goes by its link, as before.
- Tests: `mesh_room` (the bench: a LoRa Stump reached through the chain's first Stump in #lora-mesh, with its line and its people; a Stump of this chain over the same link still in #wifi-mesh; an older one as before; one placed before its beacon moved when it comes). `pc_lora_names` (the kit bench on a PC: #wifi-mesh on the chain's two Stumps lists neither the LoRa Stumps nor their people, before and after one restarts; it fails on beta.67, as on the kit). The bench's Stumps now write their output to a file: a pipe read only at the end filled up (64 KB) and froze a Stump mid-run, which looked like a bug of its own.

## 1.0.0-beta.67
- **This Stump's language** (`DEFAULT_LANG` in config.py: fr, en or es; French as before): the language for visitors who haven't picked one, and for what's posted for everyone (the fserv bot's answers, room notices). Set in Arborist (*Its language*) and in `/admin` (Stump settings → This Stump's language), where it applies at once, no restart. Anyone can still pick their own (FR · EN · ES). For the kits: English for English-speaking recipients.
- Tests: `default_lang` (French by default; /admin's form; refused if unknown; saved and applied at once; visitors with and without their own; the fserv bot; /admin shows it; read at start-up), `arborist` (the form, saved and read back).

## 1.0.0-beta.66
Housekeeping: no change in behaviour.
- **README** shortened to what a newcomer needs: what a Stump is, who connects, a quick start with Arborist first (the Provisioner second), what's tested (with the kit), where to read more, the layout, testing and credits. Its long reference sections moved, unchanged, to `docs/REFERENCE.md`.
- **The Arborist guide** brought up to date: Set up a Heltec V3, the Wi-Fi name and number, chains never chosen on their own, the form reset after each Stump, updates on a full board.
- **ROADMAP and TODO** brought up to date: the NomadNet pack done, the kit's bench checks, a section for the kit and its pentest (what's pinned: `-chain`, the versioning, demo.gif).
- **The changelog** keeps the last ten releases; 1.0.0-beta.55 back to beta.1 are in `docs/CHANGELOG-ARCHIVE.md`, unchanged.
- **Removed:** the three redirect files at the top (`CLIENT_QUICKSTART.md`, `HIDDEN_FEATURES.md`, `REF.md`; the real ones are in `final_firmware/docs/`), and `lib/ed25519_fast_xtensawin.mpy`, byte for byte `lib/ed25519_iram.mpy`: it failed exactly when that did, so it only took 49 KB of a WROVER's storage. Boards that have it keep it, unused.
- **Code:** a function defined twice in `rrc.py` and in `admin_web.py` (the copy in use kept, so `/admin` shows times as before), a text defined twice and two never used in `i18n.py`, a few unused imports.

## 1.0.0-beta.65
- **Updating a Stump on a full board** (kit finding 15): "Update a Stump" sometimes stopped with `OSError: 28`, a board's storage full. On a WROVER, the Stump image leaves about 1 MB of storage, and the voice notes' codecs alone take 540 KB of it (opus.wasm 333 KB). An update rewrote every file, each beside the old one before the swap, so writing opus.wasm needed 333 KB free; with packs installed, there wasn't. Now:
  - a file already on the board and the same isn't written again, so updates are faster too;
  - the room an update needs is worked out first; short, the safe leftovers go (a write cut short, an old .py beside its .mpy); still short, it stops before writing anything and says what takes the room;
  - full while writing: plain words, which file, the old one kept.
- Tests: `arborist` (the same files again: none written; one changed: only it; leftovers cleared, config.py and main.py kept; an update's room worked out; a full board stopped before writing, with what takes the room; OSError 28 while writing, in plain words).

## 1.0.0-beta.64
- **A Stump's bot answers in the thread with that Stump** (kit finding 12): a Stump answers DMs under its name as typed, but other Stumps know it by its nick (cleaned, 16 characters at most, maybe tagged). So "LaBuche-Stump-eK0ms" (19 characters, known as "LaBuche-Stump-eK") came back as a new person, "LaBuche-Stump-eK0ms@LaBuche-Stump-eK". Now an answer under any form of a Stump's name stays in its thread. Only the receiving side changes, so it also works with older Stumps. A person whose nick starts the same is still themselves.
- **Ops and mods** (`mods.py`), modelled on rrcd, the RRC hub NomadNet's Channels and MeshChatX speak (same names, same meanings):
  - The admin names ops (`/op <password> #room|-stump <who>`). An op names mods (`/mod`). In one room, or in every room of the Stump.
  - Ops and mods `/kick` (out for a minute) and `/mute` (optionally for some minutes). Ops `/ban`, and set `/mode #room +t` (the topic by ops and mods only).
  - `/bans` and `/roles` list them; `/names` marks `@op` and `%mod`; `/help mods` shows the commands.
  - Held by an identity (an app's, the same on LoRa and the web) or a registered profile, never a nick. A guest can be kicked, muted or banned, never named.
  - Someone on another Stump can be muted or banned here: their lines are hidden here.
  - An op can't act on another op, and a mod only on people without a role. No one is kicked out of #main.
  - A ban in #main or with `-stump` is a total ban: no room, nothing to read, no line or private message, not listed. It covers the web, the mesh (told once every 10 minutes at most, nothing sent to them) and NomadNet through the hub (the NomadNet pack 1.2).
  - The admin password stays private and counts toward the lockout. A ban never locks the admin out. Kept across a restart.
  - Not across a chain (pinned).
- Tests: `mods_room` (who may do what to whom, scopes, the same person on LoRa and the web, guests, people on other Stumps, +t, kept across a restart, the password never posted, a forgotten room not taken as a wrong password).
- **/names in #lora-mesh right after a Stump restarts**: a restarted Stump listed only its own people (and the other Stumps' names) for up to 10 minutes, until each other Stump's next names list. Now, hearing that a Stump restarted or is new, each Stump sends it who's here at once and again 30 seconds later (the first can go before it knows that Stump again, or be lost on the air), the radio broadcast too. Seen on the kit bench: three Stumps with radios, one chained Stump without.
- Tests: `pc_lora_names_test` (the kit bench: a chain of a Stump with a radio and one without, two Stumps on their own with radios, three radios on one simulated air; /names the same on all four, and after one restarts).
- **A new Stump's form no longer sets up the Heltec in the middle** (kit finding 11): with a Heltec chosen, it says to set it up afterwards with "Set up a Heltec V3" (filled in from the Stump), instead of showing the Heltec's Wi-Fi and its button. In Settings, the button shows only once something the Heltec joins by has changed (beside the warning), and the end of a Save points to "Set up a Heltec V3". "Radio settings" says the Stump sets them on the Heltec (it said "the CAM", wrong on a WROVER).
- **"Set up a Heltec V3", a choice of its own** (kit finding 9): under Make or update, beside "A new Stump" and "Update a Stump", with only what the Heltec needs: a Stump's Wi-Fi (its name, whether its address is shown in it, its number) or the home Wi-Fi (its name, its password typed twice, the Heltec's address), what it will join said as you type, and one button. The last Stump made, read or saved on the page fills it in. The Heltec must already run the RNode firmware. The button in a Stump's radio settings stays.
- **The home page shows the Stump's name**: its title is the name given to the Stump ("Café du Coin") instead of "Stump" (still "Stump" until it has one), and so does the browser tab. A card's own branding, when set, still replaces it.
- **Arborist warns before cutting a Heltec off**: a Heltec on the Stump's own Wi-Fi joins it by its name, at 192.168.<number>.200. In Settings, changing the Wi-Fi's name, the address shown in it, or the number now says at once, and again before saving, that the radio will stop until the Heltec is set up again (on USB, with the Provisioner). A Heltec on the router, or none, isn't affected.
- **A Stump's number, in a chain or not**: every Stump has a number from 2 to 254 (`CHAIN_SUBNET`, 4 by default) and its own Wi-Fi is at 192.168.<number>.1 whether it's in a chain or not; on its own it used to be 192.168.4.1 whatever the number said. Arborist asks it with the Wi-Fi's name and the address checkbox (its address shown as you type, in the name's count too), and the chain options point to it instead of asking it again (members were 5 to 254, the first Stump always 4). Handy when the home network already uses 192.168.4.x. The images change too (chain.py, example_node.py).
- **Arborist asks a pack's setup questions**: once a pack's zip is checked, its questions from `plugin.json` are shown as the Provisioner asks them (Bavard's "Talk from the start?"; the optional ones under *More settings*, with their defaults), checked by type, and written into `config.py` after the copy. A setting already on the board stays unless changed (a reinstall keeps Bavard on). A pack can only set its own settings (`BAVARD_...`): one asking for `CHAIN_SECRET`, `WIFI_PASS` or another pack's is refused and said.
- **Passwords typed twice are checked as you type**: under the admin password and its "Once more", the page says whether the two match while you type (✓ the same / so far so good / ✗ not the same, in red), not only when Make or Save is pressed. The fserv bot's own password gets a "Once more" field too (it had none) and the same check.
- **The Stump's own Wi-Fi, from the kit test**: a checkbox to show its address in the Wi-Fi's name ("Café du Coin 192.168.4.1", `SSID_INCLUDE_IP`, as the Provisioner asks); the name as phones will see it, counted as you type, in red when it's over 32 characters with the address (it used to be cut without a word), and refused at Make/Save. The end of a setup (and of a Save) gives the address to open on its Wi-Fi, `http://192.168.4.1` (or `192.168.<number>.1` in a chain), not only "a page opens".
- **Chains explained for a Stump on its own**: the chain section says what a chain is for, that a single Stump leaves it on "Not in a chain" and works fully on its own, and that it can be joined later from the Settings tab without losing anything.
- **Make says to copy Arborist itself onto the card** by card reader, into `tools/arborist/` (about 11 MB with the images, too big for USB), so the Stump's Tools page can offer it.
- **Arborist sets up the Heltec's Wi-Fi over USB**: with the radio settings, "Set up the Heltec over USB" writes which Wi-Fi the Heltec joins and at which address: the Stump's own Wi-Fi by its name as phones see it (with the address if shown), open, at 192.168.<number>.200, or the home Wi-Fi at the address typed. It reads the settings back to check them, then restarts the Heltec. After a Save that changed the Wi-Fi's name or number, Arborist says to do it. No Provisioner needed after the Heltec's first flash. The page talks to the RNode firmware with its documented serial commands (KISS frames); it contains none of the RNode firmware (GPLv3) or of rnodeconf (Reticulum License).
- **A chain lists only its own Stumps** (kit finding 8): /admin's chain section and `/chain.json` listed every Stump heard as "the other Stumps", so a new Stump set up as "Not in a chain" looked like part of a nearby chain. Now only Stumps whose beacon carries this chain's id are listed as in it; the others are named under "Stumps heard nearby, not in this chain" (`nearby` in `/chain.json`). A Stump from before 1.0.0-beta.63 doesn't say its chain, so it shows as nearby.
- **Arborist never puts a board in a chain on its own**: "Find networks and Stumps" used to join the first Stump's chain by itself when it found exactly one; now it offers "Join its chain" and the board stays on its own until it's pressed (re-looking for a board already set to join over the router still fills it in). Make asks once before writing a Stump that's in a chain, and says which. After each new Stump, the form goes back to the defaults (only the home Wi-Fi's name is kept), so the next board doesn't take the last one's chain, name, radio or passwords.
- Tests: `arborist` (the Heltec's Wi-Fi: the KISS frames, escaping included; set up, checked and restarted; the home Wi-Fi with its password; settings that didn't stick; an old firmware; no RNode on the port; the page's button end to end), `arborist` (a pack's questions: own settings only, the Stump's refused, defaults, kept on a reinstall, checked by type, written on the board; Bavard's question shown; the live password checks and the fserv bot's second field).

## 1.0.0-beta.63
- **Shared rooms hold on when a route goes over LoRa.** A Stump took another for "on its chain" only while its route went over the chain's Wi-Fi; with Heltecs on several Stumps, a route to a chain Stump can go over LoRa for a while, and then a Wi-Fi room (#bavard) wasn't shared with it either way: an observer saw one Bavard and not the other, and some lines were never passed on. Now a chain Stump stays one for the shared rooms (as #wifi-mesh always did), its lines are taken, and ours go to it by its route of the moment until the chain's Wi-Fi is back.
- **On the chain from the first beacon**: each Stump's beacon now carries its chain's id (the one in `/chain.json`, no secret in it), so a Stump of the same chain shares the rooms at once, even when the first route to it is a Heltec's LoRa. A Stump newly sharing a room (just joined, just updated) gets its last 5 lines, not the middle of a dialogue.
- **Nothing skipped**: a room's lines written while a Stump couldn't be reached go to it when it's back (they used to restart from the latest).
- **Online faster**: a Stump behind on a room's scope (it was off, or just updated) gets it on the next pass (5 s), a restarted one too; the scopes go round the chain every 2 minutes (was 10).
- **The same words twice are two lines** in a Wi-Fi room ("ok", "ok"): only #lora-mesh and the LoRa rooms drop a copy, where a line can arrive both over the radio and over Wi-Fi.
- Tests: `pc_room_scopes` (a route to a chain Stump over LoRa and back: lines both ways, nothing skipped; a Stump behind gets the scope at once; the same words twice; a chain Stump first heard over the radio, by its chain id; another chain's isn't; the last lines for a Stump newly sharing).

## 1.0.0-beta.62
- **Rooms with a scope**: any room can now go as far as `#wifi-mesh` or `#lora-mesh` go. `/create <password> #room -local|-wifi|-lora` makes one, `/setchan <password> #room -scope` changes it (with this Stump's /admin password). The chain follows: a scope set on one Stump is set on all of them, and the room's lines (people's and plugin bots', not BarKeep's) go to every Stump of the chain. `-lora` shows a red airtime warning and needs `confirm`; a bot posting in a LoRa room gets a warning from BarKeep. A Stump outside the chain only *offers* its LoRa rooms: they wait as requests (BarKeep says so in `#main`), and `/chanreq <password>` lists them, `-a 1 2` accepts, `-r 3` refuses. Saved across restarts. Stumps say `rs` in their beacon; older ones aren't sent any of it. Before, every room but the three built-in ones stayed on its own Stump: two Bavards on a chain each showed only their own half of the dialogue, and the chained Stumps saw neither.
- Tests: `pc_room_scopes` (the commands and password, the warning and confirm, the chain both ways, the newest change winning, LoRa offers, requests accepted and refused, bots' lines, a restart).
- **Bots tell apart**: a plugin bot's name carries its Stump's tag, `Bavard-k7q2`, the same on every Stump (from the Stump's LXMF address), so two Stumps' Bavards (or Taverniers) no longer look like one. BarKeep, the Stump's own voice, isn't tagged.

## 1.0.0-beta.61
- **BarKeep posts for the plugins** (plugin API 4): `stump.post(text, room)` lets a plugin post from a timer, a poll closing or a bot, through the same budget as `ctx.post()`; before, a plugin had only `rrc.post()` (no budget) or the private `plugins._post()`. BarKeep keeps the count for every plugin: 6 lines in any rolling minute (it was a fixed minute), a line over that waits in a short queue (3) and goes out as soon as the minute allows, instead of being dropped; with the queue full it's refused and logged once. The Tavern pack's poll results go through it now (1.2). (#54)
- **The pack check doesn't flag `await asyncio.sleep_ms()`**: only `time.sleep_ms()` and a bare `sleep_ms()` stop the node. (#53)
- Tests: `plugin_api` (the rolling minute, the queue in order, refused when full, `stump.post()` as the plugin's nick and on the same budget), `provisioner_test` (the lint).

## 1.0.0-beta.60
- **Arborist looks around with the board, and says how the setup went** (the browser can't see Wi-Fi networks or the local network; the board can, over USB):
  - **Look around with the board**: it lists the Wi-Fi networks it sees, for the home Wi-Fi (2.4 GHz only: a network it can't see is said). With one chosen it joins it, so a wrong password is said there and then, and asks "who's a Stump here?" (discovery's broadcast): the Stumps found are listed, the first Stump of a chain offered ("Join LaBuche's chain": its address filled in), with a free chain number and a free Heltec address (from the numbers and Heltec addresses the Stumps report). A blank board gets the Stump image first, to look with (Make then doesn't write it again).
  - **Laid out to read at a glance**: "Find networks and Stumps" does it all in one click (the networks, and with one filled in, the password and the Stumps). The networks are a short list to pick from (signal bars, a lock, 8 shown, the rest behind "more"); the Stumps' own Wi-Fi is listed apart; the Stumps found are a table (name, address, first Stump or in a chain, number, Heltec) with "Join its chain", and one line says what's free for this one. "Find it on the network" sits by the first Stump's address too. A locked network picked with no password asks for it (the password field isn't autofilled by the browser: a saved password it only previewed wasn't readable, and the page asked again).
  - **The chain secret checked, and remembered**: a typed secret is checked against the first Stump's chain id before anything is written ("That isn't LaBuche's chain secret"); this browser remembers the secrets of the chains it made or read, and fills them in when the board finds that chain again.
  - **After Make and Settings it listens to the board start** (up to 90 s) and says: its address on the home Wi-Fi (with its admin page), or why it didn't join (wrong password, network not found); linked to the Stump above, or no answer (its address, or the chain secret?); who linked below a first Stump, and who was refused; its Heltec answered at its address, or not. A first Stump ends with what the next ones need: its address, the chain secret, and to reserve that address on the router. Check shows the same.
  - **Board checks**: a board without PSRAM (an ESP32-WROOM) is told it can't run a Stump; a port held by another program (a screen session, the Provisioner) is said, with how to close it. The SD card section works on the Freenove ESP32-WROVER too (its slot, as the firmware mounts it); with no card found it says to check the slot (some boards have none).
  - **A name already on the Wi-Fi**: when Look finds a Stump with the name typed, it says so -- keep it if this is that board set up again -- and offers the name with a tag ("LaBuche-k7q2").
- **A Stump set up again takes its name back** (found with LaBuche showing as "LaBuche1" on the others): a new identity with the same name, at the same home address, as a Stump whose announces have stopped retires that old identity (out of the rooms, contacts, names lists and route table), and the new one gets the plain name. Whether a Stump is alive is whether the time inside its announces still rises: a copy passed on late doesn't count. A Stump whose announces stopped for 30 minutes isn't kept a peer by its route any more (a route lasts a day: a dead identity stayed a peer, and kept being sent to, that long). A renamed Stump goes by its new name; a quiet peer's nick counts as taken too.
- **A taken nick or Stump name gets a tag, not a number**: "LaBuche-k7q2", not "LaBuche1" (which read like a second LaBuche). The four characters come from who it is, so the same Stump or person has the same tag on every Stump and after a restart; no 0/o or 1/l/i, a letter and a digit at least. `/nick` with a nick someone here goes by gives yours with a tag, and says so (it was refused); a registered profile's nick stays its owner's.
- The chain's member says on its USB when it's linked to the Stump above, or that the Stump above doesn't answer (its address? the chain secret?); a Stump that can't join the home Wi-Fi says why (the chip's reason: wrong password, network not found).
- Tests: `arborist` (Look: the networks, a wrong password, the first Stump found and offered with a free number and Heltec address, a wrong secret refused, a remembered one filled in; the boot report; the offers; the chain id), `stump_names_test` (retired once quiet, never one just heard, a late copy doesn't count, a namesake elsewhere keeps its number, renames).

## 1.0.0-beta.59
- **Arborist, caught up with the Provisioner** (`Arborist-<release>.html`, the browser page):
  - **The Stump images, and the WROVER.** It reads the board's chip and writes the release's Stump image for it (MicroPython with the Stump built in, the image that made the WROVER fast): the S3-CAM's at 0x0, the WROVER's at 0x1000, then only the files the image hasn't built in. A WROVER can be made a Stump from the browser now. The page carries both images (about 11 MB); built without them it makes a CAM the earlier way.
  - **Updates in place.** A Stump that runs a Stump image with this release's partition layout gets the new image written without an erase (its settings, identity and chat stay), then the rest of the files; old copies of built-in modules are removed. An older layout is refused, with why (an erase would give it a new identity). A Stump on plain MicroPython is updated file by file as before, and told that a new setup would give it the image.
  - **A chain over the router.** "It joins the first Stump over the home Wi-Fi": the first Stump's address there, this Stump's number and the chain secret (needed), written as the Provisioner writes them (`CHAIN_PARENT_IP`, the home Wi-Fi as its uplink; its password copied on the board when it isn't typed again). Only the hotspot way was there.
  - **The Heltec's addresses.** On the Stump's own hotspot: .200, past the addresses the hotspot hands out (it was .2, which a phone could take first). On the router: .222 on the home network suggested and filled in, and the page says each Heltec needs its own (.223 for the next); the result says which address to give the Heltec.
  - **The admin password is needed** for a new Stump, and the fserv bot takes the same one unless it's unticked (the Provisioner's essentials). The bot's password alone used to do.
- Tests: `arborist` (a new CAM and a new WROVER from their images, the built-in modules not copied; an image Stump updated in place, settings and identity kept, a stale copy removed; an older layout refused; a WROVER without images refused; a router member written and its Wi-Fi password copied on the board; the Heltec at .200 and .222; the admin password needed; the images' block and the bundle unchanged).

## 1.0.0-beta.58
- **The setup questions, shorter** (the Provisioner's *A Stump board* and *--pc*). A board with a Heltec on the router took 29 questions; now it's 14 and a review:
  - **Six sections, counted**: "Questions 2/6 · Wi-Fi" -- name, Wi-Fi (boards), chain, the Heltec, passwords, everything else. One header style; each explanation is one dim line, and `?` at any question shows the longer help.
  - **Passwords are part of the essentials.** The admin password (/admin) is asked and required (no blank); then "Use the same password for the fserv bot?", or its own (blank: the bot's editing off). The template's built-in passwords are gone (`config.py` came with LaBuche's).
  - **Everything else behind one question.** Packs, the bot, the plugins' settings, file sharing, features, the propagation node and the look are shown with their defaults (none, BarKeep, free, all four, off, Amber): Enter keeps them, *n* goes through them.
  - **One answer for the packs and one for the features**: a numbered list, the numbers to install or keep (full descriptions on `?`), not a paragraph and a question each.
  - **A review card before anything is written**: every answer (passwords included, to note down), Enter to go on or *e* to answer one section again.
  - Gone: the Heltec's port question (7633 is Reticulum's own), the paragraph saying the hotspot "isn't configured here" (it is), rnodeconf details in the Heltec's address question.
  - An answers file (`--answers`) still runs: no review, the per-pack and per-feature questions, and the bot's password read under its old name ("fserv bot operator password"). It needs "Admin password (/admin)" now.
  - **Each Heltec on the router its own address.** The suggested address was always .222, so with three Heltecs on one router the second and third took the first one's. Now it's the first free one from .222: the Provisioner checks which answer from this computer, and skips those the Stumps on the network say their Heltec uses (a Heltec switched off still counts). The same in the Heltec's own setup, and the setup says to give the Heltec that same address.
- **#lora-mesh both ways, on every Stump of a chain** (found with five Stumps: two WROVERs and a CAM with a Heltec each, a WROVER and a Mac without; FireFly on a Stump without a Heltec could write to #lora-mesh and never read the answers). A Stump with a Heltec sent its #lora-mesh lines to every other Stump over the radio, Wi-Fi or not, so a Stump with no radio never heard them. Now:
  - **Over the chain's Wi-Fi to the Stumps of the chain**, the radio only for Stumps the chain doesn't reach, or never to one whose beacon says its radio is off. Every line used to go on the air once per Stump of the chain.
  - **A route over the chain's Wi-Fi stays while it's alive** (urns transport): two chain members are 2 hops apart over Wi-Fi (through the first Stump) and 1 over their Heltecs, so "fewer hops wins" put all their traffic -- big chat batches, profiles, DMs -- on the radio, at LoRa speed: the slowness while the Stumps synchronised. A Wi-Fi route (gravity 10) is kept against a shorter LoRa one while its link is up and an announce confirmed it in the last 10 minutes.
  - **Once on the radio for several Stumps.** To two or more Stumps reached over LoRa only, a line goes once: a broadcast signed by the Stump's LXMF identity, checked against the keys the others know (a copy played again or changed after signing shows nothing). Older Stumps (no `lb` in their beacon) still get their own copy. A line heard both ways (Wi-Fi and radio) shows once.
  - **Pages stay responsive while the chat bridge sends**: at most 8 sends per pass with a short pause between them (each send signs and encrypts with nothing else running); the rest goes 5 s later, from where it left off.
  - **"No LoRa on mesh."** With no radio on the Stump nor along its chain, #lora-mesh lets no one in from the chat (web, FireFly on Wi-Fi): a `/join` or a line there gets `⊘ #lora-mesh no-lora — No LoRa on mesh: ...`, the room's topic says so, and someone already in it is moved to #main. An app reaching the Stump over the local network (Sideband, MeshChat) lands in #main too. It opens again when a Stump of the chain has a radio.
- Tests: provisioner_test (the answers file with the admin password; the Heltec's free address), `lora_mesh_test` (Wi-Fi to the chain, the radio for the rest; the route kept; one signed broadcast, replayed, forged, heard twice, through the radio layer; No LoRa on mesh; sends paced), `lora_radio_test` (a chain Stump over Wi-Fi, a LoRa-only one over the radio).

## 1.0.0-beta.57
- **The WROVER made a working Stump, and the Stump image** (everything found on the bench with three Freenove ESP32-WROVERs, a CAM and two Heltecs: a Stump that's slow, a chain joined the wrong way, a Provisioner that certified what didn't work). In order of what the bench turned up:
- **The board step knows a WROVER.** Its one USB port goes through a CH340 bridge, like a Heltec's, so the USB ids can't tell them apart: it was shown as "likely the Heltec V3" with a "doesn't look like a CAM" warning. For a Stump board on a bridge port the Provisioner now asks the chip (esptool, read-only): an original ESP32 is a WROVER and goes straight on; an ESP32-S3 behind a bridge is a Heltec and it warns before going on. The labels say "Stump board" (was "CAM").
- **The MicroPython image is picked with the other questions** (section 3), so the unattended part has nothing left to ask; the first WROVER run stopped in section 4 for it. When one image is found nearby, Enter takes it (it used to skip it: "blank to skip"); `s` skips. Without an image, nothing is put on the board: sections 4-7 used to push the settings and packs onto a board with no Stump on it, and fail. The "no image" help names the right download for each board.
- **No saved settings: fresh answers, or the board's own.** A flashed board is always asked the setup questions (flashing erases its settings: the second WROVER run kept "nothing"); an update chooses between answering them and keeping the board's own settings. Settings saved by earlier runs are never reused: they carried old choices into a new board without saying so (a WROVER kept joining a hotspot after the router way was chosen).
- **The release check reads a compiled Stump** (`example_node.mpy`): it only read `example_node.py`, so a board set up with mpy-cross always said "couldn't read the board's release".
- **Each Stump its own hotspot name, for its Heltec.** Every Stump on the default name broadcasts "LaBuche-Stump.web.app", so a Heltec told to join "this Stump's hotspot" could join another Stump's (found with three WROVERs and a CAM near each other). With a Heltec on its own hotspot, a Stump on the default name is now asked for a name of its own; the hotspot question says *n* names it; the Heltec's suggested address is in this Stump's range (192.168.<chain number>.2, it was always .4.2); and the name shown is the one broadcast (it showed "<node name>-192.168.4.1" while the board broadcast the default).
- **Connecting to the Heltec never holds the Stump.** With its Heltec off or not set up yet, every reconnect froze the Stump 4 to 20 s (TCP's own give-up: the ESP32's MicroPython ignores `settimeout()` on `connect()`), and nothing else ran meanwhile: no page, no captive portal; a page could stop after its headers. Found on a WROVER by the watchdog's new line ("busy for 20516 ms: connecting to the Heltec at 192.168.5.3"). The connect now starts without blocking, the poll loop finishes it, and it gives up after 3 s.
- **A port held by another program is said as such.** A `screen` left running on the board's port made the flash fail with "try a different USB cable... hold BOOT". The Provisioner now names who holds the port (`lsof`: "screen (pid 812)"), says how to close it, and before section 4 touches the board, waits for it to be free. The upload stops at the first file that finds the port busy (it went on through 100 files, the settings and the packs, each failing the same way).
- **A chain number is never that of the Stump it joins.** Joining "LaBuche1 192.168.5.1" (number 5) with number 5 too gave both the same hotspot address. The number is read from the uplink's hotspot name: refused if the same, and the suggested one is the next.
- **The Heltec's address on its Stump's hotspot is .200**, past what the hotspot hands out to phones (ESP-IDF's DHCP server: .2 to .101). It was .2, the first visitor's address too: a Mac on a WROVER's hotspot got 192.168.6.2, its Heltec's address. The Heltec's own setup suggests 192.168.<the number in the hotspot's name>.200.
- **"Find a CAM's addresses" and the setup's summary name the Wi-Fi it joined** (the summary: "Via the chain http://192.168.4.3/ on LaBuche-Stump.web.app"), and for a Stump in a chain says that's the hotspot of the Stump above, not the home Wi-Fi (a laptop at home couldn't open its "LAN IP" 192.168.4.3).
- **The board is running when the Provisioner is done.** Its last checks (`--diag`, finding the address, also `--get-ip`) ask over USB with mpremote, which stops the Stump, and it stayed stopped: a "certified" board served no page and no captive portal until someone pressed EN. It's restarted after them.
- **The chat bridge says which of its steps held the Stump** (a message out, to whom; the chain's Stumps; the radio's turn; a memory clean-up), and the time a memory clean-up and a chain-secret signature take are said when slow (`[mem] ...`, `[chain secret] ...`, at most once a minute). A WROVER was "busy for 3203 ms: the chat bridge (mesh sends)", by which part not said.
- **A board Stump joins its chain over the home Wi-Fi**, like a computer Stump. A CAM or a WROVER that's a chain member used its one Wi-Fi connection for the hotspot of the Stump before it, so it had no home address and couldn't be opened from the home network. With `CHAIN_PARENT_IP` (the first Stump's address on the home Wi-Fi) it stays on `WIFI_SSID` (home address, clock, internet) and links to the first Stump there; its own hotspot still serves visitors, its Heltec and Stumps below it. When the router moves the first Stump, it finds it again on that network (discovery broadcast, then `/chain.json`: root, same chain, taking links there), never leaving it to scan hotspots. The Provisioner offers it in the chain question ("Over the Wi-Fi it joins"), finds the first Stump from the computer, and asks for the chain secret (needed). `/chain.json` `uplink.over_lan`. docs/CHAIN.md.
- **A board set up for the router stays on the router.** Off it (not there at boot, or dropped), it joins it again every 30 s and nothing else: it used to give up on the router after a minute and hunt for Stump hotspots, and joined the first Stump's (a WROVER with the router settings came up on "LaBuche-Stump.web.app" with no home address). The chip's own reconnects are on before the first join.
- **A board in a chain, and its Heltec, on the router by default** (the Provisioner): "Over the router (recommended): like your other Stumps" is the chain question's first choice (the router's Wi-Fi asked there if it wasn't), and the Heltec's first choice is the router too, at a fixed address past the router's DHCP range (.222 on this computer's network). The hotspot ways stay, as second choices.
- **The setup's last check reaches the board the way people will.** After the USB checks ("USB CHECKS PASSED", no longer "certified" on their own), the Provisioner opens the board's page from this computer at its router address and checks its Heltec is connected (`/hw.json`), waiting for it to come up. Certified only if both: a board on another Stump's hotspot, a computer on another network, no answer, another Stump at that address or a Heltec not connected each fail, saying which. The summary's "Open it at" is that address. (A WROVER was "certified" with an address that worked from nowhere the computer was.)
- **Room to work in** (`urns/mem.headroom`). MicroPython's ESP32 port grows its heap only when an allocation fails *after* a full collection, so the heap stays just big enough for what's live and every few hundred KB of churn (a page or two) costs a full collection, ~2 s on a WROVER, however few the code asks for. At boot the Stump allocates and frees 2 MB once, so the port adds that much heap and the churn has room before the next collection. The boot log says the heap's size (`[mem] at boot: ...`, `[mem] with room to work in: ...`).
- **Memory clean-ups only when memory is low** (`urns/mem.py`). The code forced a full garbage collection at 65 places, several per packet (a chain secret's signature and check, proofs, announces) and after every DNS answer of the captive portal: from boards without PSRAM. On a WROVER one takes ~2 s ("a memory clean-up took 2040 ms (839 KB in use)"), so each packet and each phone's portal check froze the Stump for seconds. Now a collection runs only under 25% (or 96 KB) free; MicroPython still collects by itself when the heap is full. The /admin plugin RAM figure no longer forces one.
- **The watchdog names what held the Stump.** "the Stump was busy for N ms" now ends with what it had started last (a web page and its address, a packet and the interface it came on, a plugin's callback or timer, connecting to the Heltec, an LXMF send, the chat bridge, the chain watch, a propagation stamp check), and says each long one (at most one line per 10 s), not only a new record. Found on a WROVER busy 15 s, by what not said.
- `--diag`: a chained Stump's hotspot address is 192.168.<its number>.1 (it always said 192.168.4.1).
- Tests: provisioner_test (no saved settings; the last check: hotspot, other network, page and Heltec, Heltec down, another Stump, no answer), `mem_low` (no clean-up with plenty free, one when low), `chain_lan` (a board member over the home Wi-Fi: settings, interfaces, found again when moved), `heltec_connect` (there, refused, nobody answering: no step holds the Stump), `keepalive_boot` (the busy line names what), `wrover_board` (SD pins per chip, the voice engines from the card, the board's name), `provisioner_test` (chip detection, the board step on a bridge port per chip, the image and offset per chip, the voice engines to the card on a WROVER, in flash on a CAM).

## 1.0.0-beta.56
- **A Stump on an ESP32-WROVER board** (the Freenove ESP32-WROVER v3.0, WROVER-E module). Checked on a real board first: MicroPython 1.28 sees its PSRAM (4.18 MB free, as on the CAM), its 4 MB flash leaves 2 MB for files, and its microSD slot mounts on the original ESP32's fixed pins (CLK 14, CMD 15, D0 2) with no wiring.
  - The Provisioner's *A Stump board* (was *A Stump CAM*) reads the chip with esptool and flashes the right MicroPython: the S3-CAM's octal-PSRAM build at 0x0 as before, or the generic SPIRAM build at 0x1000 on an original ESP32. If it can't read the chip, it asks.
  - The Stump is ~2.2 MB and a WROVER has 2 MB for files: on a WROVER the voice engines (opus.wasm, codec2.wasm, 540 KB) go on its SD card, and the Stump serves them from there when they aren't in flash. Modules go compiled (.mpy), which a WROVER needs for room.
  - **mpy-cross installs itself.** When it isn't there, the Provisioner installs it (`mpy-cross==1.28.0.post2`, matching the boards' MicroPython) once, into its own small environment under `~/.provisioner/tools`, leaving the system's Python alone (Homebrew's refuses `pip install`). Nothing to remember; without internet that once, modules go as source as before. For the CAM too.
  - The firmware mounts the SD slot on the pins of the chip it runs on (`fserv.sd_pins`); the About page lists both boards.
  - Not yet: Arborist (the browser tool) flashes the CAM's image only, so a WROVER is set up with the Provisioner. On the bench next: speed, memory under load, HTTPS on the original ESP32.

## Earlier

1.0.0-beta.55 back to 1.0.0-beta.1: [docs/CHANGELOG-ARCHIVE.md](docs/CHANGELOG-ARCHIVE.md).
