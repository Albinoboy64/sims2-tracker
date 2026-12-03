# Challenges release 2: the bridge spots Shrink visits, reloads, Re-Nu-You and Kaching (design)

> **Status (checked against the code for 7.12, 3 Dec 2026):** a record of how this was planned and built. It isn't kept up to date; `challenges.py` and its tests are the authority. Changed since: a Sim's own goal (`sim_goal`, R4), finished challenges keep their score (7.00), the death rule and reloads (7.00, 7.09), Kaching and Motherlode are not read live (they stay in "You keep track"), and the page uses UK spelling ("neighbourhood").

Follows `2026-12-02-challenges-design.md` (release 1, shipped as v6.76). Owner's answers of 2026-12-02 are marked
**(owner)**; everything else is the builder's call, open to correction.

## Why

In v6.76 the player counts Sim Shrink visits, Kaching / Motherlode, reloads and Re-Nu-You with − / +. With TS2
Extender and the tracker bridge, the tracker can notice them while the owner plays and score them itself.

## Goals

- Mostly automatic **(owner)**: a detected event is a point (penalty) like any other award: it says what, who,
  where and when, and can be unticked.
- Reloads count automatically; a reload that was a quit for a glitch is unticked by the player **(owner, option 1)**.
  The award says so: "untick if you quit for a glitch".
- Re-Nu-You: a teen or older Sim of the household whose main aspiration changes from one real aspiration to another
  while on the lot. Not: growing up (Grow Up → an aspiration), a first secondary aspiration, changes made outside
  the game, and not the free change University gives at the start of sophomore year (the official rules' own
  exception: a Sim at college in their 3rd semester).
- Nothing is missed when the tracker isn't open: the bridge writes events to its own log file.
- Counts typed by hand in v6.76 are kept and still count, shown next to the detected ones.

## Non-goals / anti-goals

- The bridge still only reads. It never registers a cheat with a game cheat's name (taking over `kaching` would
  change the game), never calls `Set…`, `Create…`, `Remove…`, `DataWriter` or `ExecuteCommand`.
- No guessing shown as fact: a reload is "a lot left without saving", said in those words.
- Social worker and repo man stay counted from their memories (release 1): no second count from the bridge.

## Constraints

- Game tests on the owner's PC, the owner launching the game (never launched without asking). Tests otherwise
  never touch the game, real saves or the network.
- The bridge's per-frame budget (one job per frame, pcall around every call, capped lists) stays.
- Updating the bridge is the owner's click (Game mods → Update the bridge), as in v6.75.

## Approaches

1. **The bridge writes an event log (chosen).** The Lua compares what it reads between scans and appends one line
   per event to `TS2Tracker\events.jsonl`. The tracker reads it like `session.jsonl` and `notes.jsonl`. Works
   whether or not the tracker is open; one place decides what an event is.
2. The tracker compares `live.json` snapshots. Needs no Lua change, but only works while the tracker runs, and
   `live.json` is overwritten every few seconds, so short events are missed. Rejected.
3. Only save-to-save comparison (no bridge). Cannot see Shrink visits, Kaching or reloads at all. Rejected.

## How each is spotted

- **Shrink visit:** a Sim appears on the lot whose NPC type is the Sim Shrink. NPC type is person data 155 (the
  save's SDSC offset 0x142, `sims2data.O_NPC_TYPE`); the Shrink's value is likely 32 ("Therapist" in
  `NPC_ROLES`), confirmed by the probe. 155 is added to the bridge's `PERSON` list. One event per arrival per lot
  visit (a Sim the bridge loses and finds again within 10 minutes isn't a new arrival):
  `{"t", "event": "npc", "type", "nid", "name", "family", "lot"}`. Family = global 9, lot = global 10. Only
  visits to the challenge household's own lot count (builder's call).
- **Re-Nu-You:** person data 46 (aspiration) of a Sim on the lot changes between two scans while their age
  (person data 58) is teen or older and both values are real aspirations (not Grow Up / none):
  `{"t", "event": "aspiration", "nid", "name", "old", "new", "age", "family"}`. Only the household's own Sims count,
  not visitors (builder's call).
- **Kaching / Motherlode:** only if the game test finds a way to read the household's money live (the known
  `GetLastSavedFunds` is the money at the last save, which isn't enough). Money going up by exactly 1,000 or 50,000
  between two reads a few seconds apart: `{"t", "event": "money", "delta", "family"}`. If no live money read
  exists, Kaching stays "You keep track", and the page says why.
- **Reload:** a lot load with no save of that lot before the next lot load, neighborhood load or game start, after
  at least a minute on the lot. Worked out by the tracker from `session.jsonl` plus a new line the bridge writes
  5 s after a lot loads with the family and lot (`{"event": "lot_ready", "family", "lot"}`) and the tracker's
  own record of saves (the lot's saved time / the save stamp). A game that closed unexpectedly also looks like a
  reload: the player unticks it.

## Scoring

- Every event line carries the Sim's object name (with the neighborhood's folder code, e.g. "N001_User00000 -
  Mortimer") or, for household events, the name of a Sim on the lot, so the tracker finds the neighborhood the way
  `live.for_hood` does, and the Sim by neighbour id within it.
- Events become History rows (source "game", field "event", with a label and plain wording for What's New),
  deduplicated by time and neighbour id. Household events (reload, Shrink, money) have subject `family:<id>`;
  Re-Nu-You has the Sim's guid and goes through the "lived there" check. `db.challenge_rows` reads them too.
- The challenge score cache follows new events as well as new saves (events arrive between saves).
- Re-Nu-You seen both live and in the next save's comparison counts once: the live event wins over a save-diff
  aspiration row of the same Sim stamped after the event and up to the next save. `aspiration_change` counts teens
  and older (it counted Adults and Elders only).
- A new rule kind `game_event {event: shrink | reload | aspiration | money}`: one award per event of the
  challenge's household (dated, automatic, untickable). A hand-kept count on the same item still adds to it.
- Presets: Core and Advanced use `game_event` for Shrink, reloads, Kaching (when readable) and Re-Nu-You.
  Challenges made in v6.76: their "Sim Shrink visits", "Reloads (not for a glitch)" and "Kaching or Motherlode"
  items become `game_event` items keeping their hand-kept counts; Re-Nu-You (`aspiration_change`, save-based with
  "check") uses the live events where the bridge saw the change, and stays "check" for changes it didn't see.

- Events from before the owner updates the bridge can't be recovered: the hand-kept counts cover that time
  (builder's call). The bridge's per-frame rules stay; new code avoids the words the bridge test bans.

## Game tests (with the owner)

1. Probe: which call gives the household's money live, and which person data index is the NPC type (a Shrink
   brought on with the aspiration meter at the bottom, via testingcheats).
2. Shrink, Re-Nu-You (a potion bought with reward-point cheats), Kaching, Motherlode, and one reload: each shows
   on the challenge.

## Game test 1 results (2026-12-02, Sims 2 Legacy, a New Version copy, quit without saving)

- **Shrink:** confirmed. The Sim Shrink's person data 155 is **32**; its object name is "NPC - Unique - Therapist -
  AspirationFailure" (no folder code, so household events take the folder code from a household Sim's name). The
  household's own Sims and other visitors read 0.
- **Live money: none.** Calling `GetLastSavedFunds` with guessed arguments closed the game (pcall can't catch it):
  the bridge must never call money functions. Watching simulator globals 0-63 every 30 s, none jumped by 1,000
  after `kaching`. So Kaching / Motherlode stay "You keep track" in release 2, and the page says why; the
  `money` event and `test_bridge_money_jump` are dropped.
- `testingcheats` is an unknown command in this version: game tests use `testingcheatsenabled true`.

## Left to the builder

- File and function names, the exact events.jsonl caps (lines kept, size limit), page wording.
- Whether the probe is a separate Lua file (as `tools/TS2TrackerProbe.lua`) or a mode of the bridge.
