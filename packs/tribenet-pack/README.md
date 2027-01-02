# TribeNet pack

Makes a Stump a tribe's, and several Stumps one tribe. Needs firmware
1.0.0-beta.174. It does nothing until you make a tribe. On a WROVER it needs
an SD card in the board (and Arborist 1.0.0-beta.175 or the Provisioner).

**Making one.** `/admin` → TribeNet → *Make the tribe*. Everyone is in the
lobby from then on, except you. Nobody loses anything: profiles, keys,
private messages and credits stay. Then name your gatekeepers.

| Who | |
|---|---|
| **Admin** | Names the gatekeepers, chooses what's behind the gate, and the lobby |
| **Gatekeeper** | Lets people in and puts them out. Always shows in the lobby, here or away |
| **Member** | In |
| **In the lobby** | Talks there; sees who is there and the gatekeepers, and writes to them. Of the rest, nothing shows |

**Getting in.** A gatekeeper sends a code, from their page (your name in
the chat → *The gate*) or with `/letin bob 6h`. It comes by private
message, works once, for that person only, for the time chosen. They tap
it, or type `/enter` and the code. A browser guest makes a profile on the
way: a member is a profile, or an app's identity (FireFly, Sideband,
NomadNet).

**Putting out.** `/putout bob`, or the page: back to the lobby; a new code
brings them back. A gatekeeper can't put out the admin, an op or another
gatekeeper. Banned from the chat (`/ban`): out too, and no code until the
ban is lifted.

**Behind the gate.** For files, billboard, About, tools and each pack: off,
the tribe, or everyone. To start with, files, billboard and packs are the
tribe's; About and tools are everyone's, so a newcomer can download FireFly.
The home page is always open.

**The lobby.** Its name, and where it is: Wi-Fi, apps over the radio, both,
two separate ones, or none (nobody new; members stay).

**Linking another Stump.** On a Stump of the tribe: `/admin` → TribeNet →
make a code to link another Stump (10, 30 or 60 minutes). On the new one,
with this pack: `/admin` → TribeNet → *Link to a tribe*, and the code. It
takes the tribe's settings in place of its own. Its people keep their
profiles and wait in the lobby, except the admin who linked it.

Then they're one: the same rooms, people, gatekeepers, ops and bans, and
somebody let in at one is in at all. Any of them can be off. Files and
billboard stay each Stump's own. Any Stump of the tribe is trusted by the
others, so link only those you look after.

**Stumps outside the tribe** share nothing with it: while this one is the tribe's, its rooms and
people aren't shared with them, nor theirs with it. The radio and the roads
go on working for everyone.

**If the pack isn't running**, the gate is closed, not open: nobody is a
member until it's back. `/admin` says so, and can open the Stump to all.

**Leaving the tribe** (`/admin`): the Stump is wild again, as its access mode
says. Members and codes are forgotten, and what was said in the rooms is
erased. Files and billboard stay, and everyone can see them again.

**Known limits.** Someone whose app already has a member's own address can
still write to them directly: the Stump can't read who a sealed message is
from. A name already taken inside shows as taken to someone who tries it.
