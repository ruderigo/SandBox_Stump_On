# Bavard pack

A bot that never stops talking, to test a Stump's guardrails for days.
**A test tool**: it starts paused, and talks only once `BAVARD_ON = "on"`
is set (the wizard asks) or someone presses *Resume* in `/admin` →
Bavard (until the next restart).

**Alone**, Bavard posts a line of numbers in `#bavard`, at a pace that
swings from near-instant to a minute and a half of silence:

```
[2026-11-09 05:12:03.417Z] #000123 4821-9055-1770-2246
```

Date and time in UTC, to the millisecond (a `~` in front means the
Stump's admin hasn't set its clock: the Stump's own time is only a
readout, and people see times on their own devices), the line's number, and
16 digits that are a scramble of that number: never the same twice for
this bot, and no lexicon or table to carry.

**When it finds another Bavard on another Stump**, the two play
Molière in the original French, réplique by réplique:

```
[2026-11-09 05:14:41.032Z] Le Misanthrope I, 1 · PHILINTE — Qu'est-ce donc ? Qu'avez-vous ?
[2026-11-09 05:14:41.288Z] Le Misanthrope I, 1 · ALCESTE — Laissez-moi, je vous prie.
```

Each bot keeps the same characters for a whole play, and the characters
who answer each other most go to different bots (1.5), so a scene between
two people is read by two Bavards: over the twelve plays, 82 % of the
exchanges cross from one bot to the other (61 % in 1.4, which alternated
in the order of first speech: Dom Juan and Sganarelle were the same bot).
Each posts its own lines in its room on its own Stump. Like
two people talking (1.4): there's no private link between them; a bot's
turn comes when its partner's line arrives in its room, through the
Stumps' own roads, as anyone's line would. The room has to reach the
other Stump (`/setchan <password> #bavard -wifi` or `-lora`). The twelve plays of the collection
come round in a loop, so a duet doesn't run out: a simulated 72 hours at
the default pace played about 21,000 répliques, the collection twice
over, with the bots' memory flat.

## How two Bavards find each other

Every Bavard is a Reticulum destination, `bavard.bot`, and announces
itself when it starts, every 5 minutes, and whenever what it's doing
changes: free, holding a place in a play, in a duet with whom, or not
playing (paused, or its room stays on its Stump), with where it is in
the plays. That's all the destination is for: a call to it is closed.

Who plays with whom is worked out the same way by every Bavard from what
it heard, so nobody races: a Bavard holding a place first, with the
smallest other free one; else the two smallest free ones. Each says the
duet in its announce, and once each has heard the other's, they play,
from the further along of their two places. One partner at a time
(`BAVARD_PARTNER` pins one), and **one duet at a time** among all the
Bavards that hear each other:

- Each reads its room and recognises its partner's lines (by name, then
  speaker and words). A line that arrives answers the cue; a line that
  never arrived but whose next one did shows as a jump, counted as
  missed.
- **Patience, the way people have it.** If the partner's line hasn't come
  after 90 s, the one who spoke last says its line again ("…and then?"),
  once. After 3 minutes of silence they part, a stall counted on the
  page, and start again from where they were.
- **Leaving and coming back show.** A Bavard paused in `/admin` says so
  at once; one that restarts walks back in free. Its partner ends the
  duet there and then and a new one starts from where the play was (1.3
  waited 5 minutes on a silent link).
- A free Bavard that knows of a duet stays out of it. If two duets formed
  at once, the one with the smaller pair of addresses stays and the
  other breaks up.
- When a duet breaks, the bot that stays holds its place in the play for
  10 minutes, and the next free Bavard takes over from that line.
- While the room is shared with other Stumps (`/setchan … -wifi` or
  `-lora`) and other Bavards are about, the ones not in the duet post
  nothing there: only the duet shows. A Bavard that hears no other says
  its numbers there as when alone (1.3: it went quiet, as if broken).
  Set the room `-local` for a load test with every bot's numbers.

Since 1.8 it says nothing until its Stump has met the others on its Wi-Fi
(the loading screen, 30 seconds at most), and doesn't start with a Bavard
whose Stump is still arriving. On an older Stump, it starts as before.

## What it measures

Bavard never works around a guardrail: every line goes through BarKeep's
plugin posting budget (`stump.post()`, 6 room lines in any rolling
minute), with `wait=False` so a line over the budget is refused there and
then instead of waiting in BarKeep's queue. A refused line is counted,
logged as `DROP`, and in a duet tried again two seconds later, so no
réplique is lost. Then:

- **`/p/bavard/`** (a card on the home page) and **`/p/bavard/stats.json`**:
  lines tried, posted and refused by the budget, the longest silence,
  bots heard, the partner, duets started and ended, the reply time
  (from its line posted to the partner's answer arriving: last, average,
  longest), lines repeated, stalls, lines missed, where the play is,
  errors.
- **`/sd/plugins/bavard/log-YYYYMMDD.txt`**: every line tried, `OK` or
  `DROP`, with its time, and the duet events (`--`: heard, duet,
repeat, missed, stall). Seven days kept, 16
  MB a day at most.
- **`!bavard`**: the same in one line.
- **`/admin` → Bavard**: pause, leave the duet, start Molière again.
  Pause and Resume are kept across a restart (`state.json`); until one
  is pressed, `BAVARD_ON` decides.

Paces (`BAVARD_PACE`): `variable` (default: 40 % near-instant, 30 %
within 3 s, 20 % within 15 s, 10 % up to 90 s), `quick`, `burst`
(always near-instant: hammers the budget), `polite` (10.5–15 s, under the
budget).

## What it does on the node

For whoever reviews or installs it:

- **Posts** only in its own room, and only with `stump.post()` (plugin
  API 4), which BarKeep paces like every plugin's lines. It never calls
  `rrc.post()` itself.
- **Network**: one Reticulum destination, `bavard.bot`, announced at
  start, every 5 minutes and when its state changes (a few times an hour
  in a steady duet). No links, no sockets, no HTTP. Its lines reach the
  other Stump like anyone's, through the room's reach, under the same
  budget and the same roads.
- **Files**: reads the plays in `/sd/tools/bavard/`; writes only in
  `/sd/plugins/bavard/` (`state.json`, and the transcript: about 1 MB a
  day at the default pace, 7 days kept, 16 MB a day at most). Nothing
  without an SD card.
- **Timers**: one every second (an `async def` that yields, so it never
  holds the loop), and three slow ones. Errors are caught, counted on
  the page and logged, so the timer is never switched off.
- **RAM**: flat over a simulated 72 hours (see below); a play's line
  offsets and the last 1,000 transcript lines are what it holds.
- Doesn't modify core files, bind ports or start its own tasks.

## Testing

`tests/bavard_duet.py` drives two bots through the firmware's real
`plugins.py` and room, on a fake clock and a fake Reticulum: numbers
well formed and unique; no duet in a room that stays on its Stump; the
duet in order with nothing lost or repeated, and no link; each character
always the same bot; on to the next play; a lost line said again after
90 s; a missed line counted; a long silence parting them and the play
resumed; a restarted partner taken back at once; Pause kept across a
restart. `tests/bavard_four.py` does the same with four bots: one duet,
the others quiet, a hand-over when one leaves. With the MicroPython Unix port
(`scripts/build_micropython.sh` in SandBox_Stump_On):

```
MICROPYTHON=~/micropython-f32/micropython python3 tests/run.py
```

A 72-hour run of the same harness with the full corpus at the default
pace played about 21,600 répliques with no errors and flat memory.

## Settings

All optional, in `config.py` (the wizard asks `BAVARD_ON`, the rest under "advanced"):

| | Default | |
|---|---|---|
| `BAVARD_ON` | `off` | `on`: talks from the start. Off, it waits for *Resume* in `/admin` |
| `BAVARD_ROOM` | `bavard` | The room it talks in (made if missing). `lora-mesh` puts every line on the radio: careful |
| `BAVARD_PACE` | `variable` | `variable`, `quick`, `burst`, `polite` |
| `BAVARD_ANNOUNCE` | `300` | Seconds between announces |
| `BAVARD_PARTNER` | | Only pair with this Bavard (its `me` in `stats.json`) |
| `BAVARD_LOG` | `on` | `off`: no transcript on the card |
| `BAVARD_NICK` | `Bavard` | The name it posts as |
| `BAVARD_CORPUS` | `/sd/tools/bavard` | Where the plays are |

## The plays

Molière's plays are in the public domain, and so is the text used here:
Project Gutenberg's French *Œuvres complètes* (Philarète Chasles's
edition, tomes [1](https://www.gutenberg.org/ebooks/40086),
[2](https://www.gutenberg.org/ebooks/43535),
[3](https://www.gutenberg.org/ebooks/50173) and
[4](https://www.gutenberg.org/ebooks/57270)). Free for any use; the code
is MIT.

The twelve: Le Misanthrope, Le Tartuffe, L'Avare, L'École des femmes,
Les Précieuses ridicules, Dom Juan, George Dandin, L'École des maris,
Amphitryon, Monsieur de Pourceaugnac, L'Amour médecin, Sganarelle.
Stage directions, footnotes and the editor's notices are left out; a
long speech is cut into several lines of the same character; verse
breaks show as ` / `.

They go on the SD card, in `tools/bavard/` (so they're also on the Tools
page). Without them, or when the two bots' corpora differ, the bots play
the first scene of Le Misanthrope, built into the plugin, in a loop.

`build_corpus.py` makes them (it downloads the four tomes once, into
`gutenberg/`):

```
python3 build_corpus.py --list   # the plays it finds in the tomes
python3 build_corpus.py          # the twelve, into tools/
python3 build_corpus.py --all    # every play in the four tomes (22)
python3 ../../provisioner.py --hash-pack .
```

`tests/build_corpus_test.py` checks it on a tome laid out like
Gutenberg's (prose and verse, notes, stage directions).

## Install

Like the other packs (`PACKS.md`):

```
python3 provisioner.py --install-pack PORT packs/bavard-pack
```

then restart the node. It needs firmware 1.0.0-beta.61 or later (plugin
API 4), an SD card for the plays and the transcript, and a second Stump
with Bavard for the duet.
