# Challenges release 2 (the bridge spots Shrink, reloads, Re-Nu-You, Kaching) Implementation Plan

> **Status (checked against the code for 7.12, 3 Dec 2026):** a record of how this was planned and built. It isn't kept up to date; `challenges.py` and its tests are the authority. Changed since: a Sim's own goal (`sim_goal`, R4), finished challenges keep their score (7.00), the death rule and reloads (7.00, 7.09), Kaching and Motherlode are not read live (they stay in "You keep track"), and the page uses UK spelling ("neighbourhood").

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** With TS2 Extender and the tracker bridge, Sim Shrink visits, reloads, Re-Nu-You and (if the game lets us read money live) Kaching / Motherlode score themselves on a household's challenge.

**Architecture:** The bridge (TS2Tracker.lua, bridge 3) compares what it already reads between scans and appends events to `TS2Tracker\events.jsonl`, plus a `lot_ready` line in `session.jsonl`. The tracker reads them (bridge.py), turns them into History rows (source "game", field "event"), and challenges.py scores a new kind `game_event` from them; reloads are worked out from `lot_ready` lines and the household's lot saves.

**Tech Stack:** Lua 5.0-style (the game's), Python 3.14, sqlite, the single-page index.html. Tests: unittest, lupa for the Lua (as test_live.py), page_checks.js.

**Spec:** docs/superpowers/specs/2026-12-02-challenges-bridge-design.md (and release 1: docs/superpowers/specs/2026-12-02-challenges-design.md)

## Global Constraints

- The bridge only reads: no `Set…`, `Create…`, `Remove…`, `DataWriter`, `ExecuteCommand`, and never `RegisterCheat` with a game cheat's name; `test_live.test_bridge_only_reads` bans the words "Set", "Create", "Remove" anywhere in the Lua, comments included.
- One job per frame, pcall around every game call, every list capped; game asked nothing until 5 s after a lot loads.
- Never launch The Sims 2 without asking; game tests on a "New Version" copy, quitting without saving; tests never touch the game, real saves, the network or windows.
- Updating the bridge stays the owner's click (Game mods → Update the bridge).
- Release: VERSION, README, WHATS_NEW entry, TOURS step; commit as Albinoboy64 with the Co-Authored-By line; `py tools\release.py` in the background.

## Review Focus

1. The bridge loses a Sim for one scan and finds them again (the game stops answering for a moment): must not be a second Shrink arrival.
2. events.jsonl that is damaged, huge, from an older bridge or from another neighborhood: ignored line by line, never an error, never in the wrong neighborhood.
3. A lot left by saving and then reloaded straight away (save, then load again): no reload; quitting the game after a save: no reload; a game crash mid-lot: a reload the player can untick.
4. A v6.76 challenge with hand-kept Shrink / reload / Kaching counts: after updating, the counts are still there and the detected events add to them; an item the player renamed is left alone.
5. The same Re-Nu-You seen live and in the next save: counted once; the University sophomore change: not counted.

---

### Task 1: The probe, game test 1 (with the owner)

**Files:** Modify `tools/TS2TrackerProbe.lua`, `tools/probe.py`.

- [ ] Add to the probe: for every Sim on the lot (as the bridge's tile scan finds them), person data 155 (NPC type), 46, 58 and the object name; and a list of every function / table reachable from `_G` whose name contains Fund, Money, Budget, Family or Cash, with what `GetLastSavedFunds()`, and each of those called with the family id (global 9), return. All inside pcall.
- [ ] `py tools\probe.py report` prints the NPC types seen with names, and which money calls changed between two runs.
- [ ] Ask the owner; with the game closed, `probe.py add`; the owner plays a copy, brings a Shrink (testingcheats: aspiration meter to the bottom), types `kaching` once; quit without saving; `probe.py report`, `probe.py remove`.
- [ ] Record in the design: the Shrink's NPC type value; the live money call or "none". Commit "Challenges release 2: probe results".

### Task 2: Bridge 3 writes events

**Files:** Modify `TS2Tracker.lua`, `bridge.py` (`BRIDGE`/version checks if any), `tests/test_live.py`.

**Interfaces:** Produces `events.jsonl` lines (one JSON object each, `append` trimmed at 200 KB as `notes.jsonl`):
`{"t", "up", "event": "npc", "type", "nid", "name"}`, `{"t", "up", "event": "aspiration", "nid", "name", "old", "new", "age"}`, `{"t", "up", "event": "money", "delta", "name"}` (only if Task 1 found a live call); and in `session.jsonl` `{"t", "up", "event": "lot_ready", "family", "lot", "name"}` 5 s after a lot loads (`name` = any Sim object's name on the lot, carrying the folder code).

- [ ] Failing tests (lupa pretend game, as `test_bridge_in_a_pretend_game`): `test_bridge_writes_shrink_arrival_once` (a Sim with person data 155 = the Shrink value appears: one line; it vanishes for one scan and comes back within 10 minutes: no second line), `test_bridge_writes_aspiration_change` (46 changes for an age-Teen Sim: one line; Grow Up → Knowledge: none; a Sim seen for the first time: none), `test_bridge_writes_lot_ready`, `test_bridge_money_jump` (only if Task 1 found the call), and `test_bridge_only_reads` still passing.
- [ ] Implement: `BRIDGE = 3`; 155 in `PERSON` (NPERSON 55); remember per lot visit the last 46 per nid and the nids seen with their last-seen time; compare in `live_lot` (no new game calls for aspiration); NPC arrival in `scan`.
- [ ] `py -B -m unittest test_live test_modinstall` → PASS. Commit "Bridge 3: events for challenges".

### Task 3: The tracker reads events into History

**Files:** Modify `bridge.py` (`read_events(user_dir) -> list[dict]`), `live.py` (`hood_of_name(name, hoods) -> hood key | None` shared with `for_hood`), `server.py` (ingest, like `_bridge_notes`), `db.py` (`LABELS["event"]`, `challenge_rows` also `source = 'game'` / field `event`, `add_game_events(hood, rows) -> int` dedupe by (subject, stamp, new)), `index.html` (`describe()` for `event` rows), tests `test_live.py`, `test_server.py`, `test_history.py`.

**Interfaces:** History row: `{subject: guid | "family:<id>", stamp: t, field: "event", old: kind ("shrink" | "aspiration" | "money" | "reload"), new: detail ("Knowledge → Fortune", "+1,000", lot name), source: "game"}`. App setting `events_seen:<install id>` = last `t` read.

- [ ] Failing tests: `test_events_become_history` (a shrink line and an aspiration line from a pretend events.jsonl land as rows in the right hood with the right subjects), `test_events_bad_lines_ignored` (damaged JSON, unknown event, a name from another folder code, 10,000 lines), `test_events_read_once` (read twice: rows once), a page check that an `event` row reads "Sim Shrink visit" / "Re-Nu-You? Knowledge → Fortune".
- [ ] Implement; events are read when `/api/live` or the hood stamp is asked for (no new thread); the challenge cache (`App.challenge_hoods`) is keyed on (save stamp, last event row id).
- [ ] `py -B -m unittest test_live test_server test_history` → PASS. Commit "Challenges: game events into History".

### Task 4: Scoring game events and reloads

**Files:** Modify `challenges.py`, `server.py` (`_challenges` passes plays and lot_ready times), `tests/test_challenges.py`, `tests/test_server.py`.

**Interfaces:**
- `Ctx` gains `plays: list[(fam_id, lot_saved)]` and `loads: list[{"t", "family", "end"}]` (a lot visit: from `lot_ready` to the next lot / hood load or game start, or None if still on the lot).
- `reloads(ctx, fam_id) -> list[(t, end)]`: visits of that family ≥ 60 s with no play stamp in (t, end + 120].
- Kind `game_event {event: "shrink" | "reload" | "aspiration" | "money", "hand": bool}`: one award per event (dated, `check` False; reload text says "untick if you quit for a glitch"); `ch["manual"][item_id]` adds its units too (an award "you counted N").
- `aspiration_change`: Teen and older; a Sim at college in semester 3 not counted; a save-diff change with a live `aspiration` event of the same Sim between the previous save and it is dropped (the live one counts, no check).
- Presets: Core "Sim Shrink visits", Advanced "Sim Shrink visits", "Reloads (not for a glitch)", "Kaching or Motherlode" (only if Task 1 found the money call) become `game_event`; `upgrade(c) -> c` converts a v6.76 item still `manual_count` with exactly those preset labels, keeping its id (so its hand count).
- [ ] Failing tests: `test_shrink_events_score`, `test_hand_count_adds_to_events`, `test_reload_found_and_saved_visit_isnt`, `test_reload_after_save_then_load_isnt` (Review Focus 3), `test_still_on_the_lot_isnt_a_reload`, `test_renuyou_counted_once_live_and_saved` and `test_sophomore_change_not_counted` (Review Focus 5), `test_upgrade_keeps_counts_and_renamed_items` (Review Focus 4), `test_events_of_another_household_dont_count`.
- [ ] Implement; `_challenges` runs `upgrade` on read and saves the upgraded challenge once.
- [ ] `py -B -m unittest test_challenges test_server` → PASS. Commit "Challenges: score Shrink visits, reloads and Re-Nu-You from the game".

### Task 5: The page, game test 2 (with the owner), release v6.77

**Files:** Modify `index.html`, `README.md`, `server.py` (VERSION "6.77"), `tests/page_checks.js`.

- [ ] Failing page check "v6.77: game events on a challenge": a `game_event` item shows its awards and also − / + (the hand count); a reload award says "untick if you quit for a glitch"; with no bridge 3, the item says "needs the tracker bridge (Update the bridge in 🧵 Custom Content → Game mods)".
- [ ] Implement (`chalItemHtml`: − / + for `game_event` too; the bridge note uses `fbState`); WHATS_NEW 6.77; a step in the `playing` tour; README Challenges section.
- [ ] `py -B -m unittest test_page` → PASS. Commit "v6.77: challenges from the game".
- [ ] Ask the owner; Update the bridge (owner's click); the owner plays a copy: a Shrink visit, a Re-Nu-You potion, `kaching`, `motherlode`, a lot left without saving; check each lands on a Custom challenge with those items; owner quits without saving.
- [ ] Final whole-branch review (fresh reviewer, most capable model, this Review Focus), one fix pass, then `py tools\release.py` in the background; check "released v6.77".
