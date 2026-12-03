# Challenges (release 1, v6.76) Implementation Plan

> **Status (checked against the code for 7.12, 3 Dec 2026):** a record of how this was planned and built. It isn't kept up to date; `challenges.py` and its tests are the authority. Changed since: a Sim's own goal (`sim_goal`, R4), finished challenges keep their score (7.00), the death rule and reloads (7.00, 7.09), Kaching and Motherlode are not read live (they stay in "You keep track"), and the page uses UK spelling ("neighbourhood").

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Challenges page where a household's challenge (Custom, Legacy Core or Advanced Legacy) is scored automatically from the saves, from the family's first day, with every award explained and switchable off, and a "You keep track" part for what the saves can't show.

**Architecture:** A new pure module `challenges.py` holds the challenge format, validation, the rule kinds (each a function from a read-only context to a list of awards), scoring and the two presets. `db.py` stores challenges (new table, versioned with the neighborhood) and starts writing each new memory to History at every save. `server.py` builds the context from the store, caches scores per save, and serves `GET/POST /api/challenges/<hood>`. `index.html` gets the Challenges panel, the creator, badges on the main screen and a legacy switcher in Family Tree.

**Tech Stack:** Python 3 standard library (sqlite3, json, unittest), the single-page `index.html` (plain JS), the page checks in `tests/page_checks.js`.

**Spec:** `docs/superpowers/specs/2026-12-02-challenges-design.md` (read it first; its appendix has the official rules as read).

## Global Constraints

- Never write game files; scoring only reads the tracker's own database.
- Tests are hermetic: no real saves, no network, no windows (`tests/helpers.py` `TempCase`).
- Run while working: `py -B -m unittest test_x` in `tests\`; `test_page` when `index.html` changes. The build runs the full suite.
- Commit as `git -c user.email=358524009+Albinoboy64@users.noreply.github.com -c user.name=Albinoboy64 commit`, message ending `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Release needs: `VERSION = "6.76"` in `server.py`, README, a `WHATS_NEW` entry and a tour step (page checks run every tour); `py tools\release.py --notes "..."` in the background.
- Plain English everywhere the player reads; never present a guess as known ("money only: lot value isn't in the save").
- Count from the start of the family; undated awards say "before the tracker".
- A Sim's achievement counts only while the Sim lives in the challenge's household (what they earned before moving out stays).
- Several Legacy challenges may run in one neighborhood; each keeps its own founder.
- `tools/build_portable.py` `APP_FILES` must list `challenges.py`.

## Review Focus

1. A household renamed between saves: its challenge (keyed by family id) and its members' "lived there" history must still match. Test in Task 3.
2. A challenge whose founder Sim has since left the save or died: scoring still works and shows the founder. Test in Task 3.
3. Malformed POST bodies (unknown kind, huge numbers, 10,000 items, wrong types): refused with 400, nothing stored. Test in Task 5.
4. The very first save after updating (thousands of existing memories): must not log them all as new History rows. Test in Task 1.
5. A neighborhood with no legacy founder and a Legacy preset: the creator asks for one; scoring without one returns zero generations, never an error. Test in Task 3.

---

### Task 1: New memories go into History at every save

**Files:**
- Modify: `db.py` (`ingest`, `LABELS`)
- Test: `tests/test_history.py`

**Interfaces:**
- Produces: History rows `field="memory"`, `old=<memory kind as in sims[g]["memories"][i][0]>`, `new=<other Sim guid or "">`, `stamp=<save stamp>`, `source="save"`, `subject=<sim guid>`. Later tasks read these.

- [ ] **Step 1: Write the failing tests** in `tests/test_history.py`:
  - `test_new_memories_are_logged`: ingest a hood whose Sim has `memories: [["Wealth - Career - Promotion", ""]]`, then a second stamp with `[["Wealth - Career - Promotion", ""], ["Family - Social Worker", "0000a009"], ["Wealth - Career - Promotion", ""]]`; assert exactly two `memory` rows at the second stamp, `old` values `{"Family - Social Worker", "Wealth - Career - Promotion"}`, the social worker one with `new == "0000a009"`.
  - `test_first_reading_logs_no_memories`: first ingest of a hood with 50 memories logs zero `memory` rows; also a Sim new in this save (a birth) logs none.
  - `test_memory_window_slide`: old list = 60 items, new list = the last 59 of them + 1 new; exactly one row.
- [ ] **Step 2:** `py -B -m unittest test_history` → the new tests FAIL.
- [ ] **Step 3: Implement** in `db.ingest`, next to the per-Sim field diff, only when the Sim existed in the previous reading of this hood: count `(kind, other)` pairs with `collections.Counter`; for the old list take only its overlap with the new window (the new list may have dropped the oldest entries): new rows = for each pair, `max(0, new_count - old_count_within_window)` where the window is found by the longest suffix of the old list that is a prefix of the new list (fall back to plain Counter difference if none). Add `"memory": "Memory"` to `LABELS`.
- [ ] **Step 4:** `py -B -m unittest test_history test_past` → PASS.
- [ ] **Step 5: Commit** "History: record each new memory at every save".

### Task 2: Challenge format, validation and the rule kinds' catalogue

**Files:**
- Create: `challenges.py`
- Test: `tests/test_challenges.py`

**Interfaces:**
- Produces:
  - `KINDS: dict[str, dict]`: kind → `{"label": str, "auto": bool, "opts": {name: type spec}}` for: `generations`, `funds_per`, `family_friends`, `memory`, `lifetime_want`, `inbred_birth`, `npc_partner_types`, `life_state`, `twins_final_gen`, `hobby_max`, `family_hobby_born`, `badges`, `career_top`, `death`, `aspiration_change`, `manual_count`, `manual_check`.
  - `new_challenge(fam_id: int, preset: str, founder: str|None, now: float) -> dict` (preset in `"custom" | "core" | "advanced"`; core/advanced copy `PRESETS[preset]` items).
  - `validate(data) -> dict` raises `ValueError` with a plain-English message. Challenge data: `{"v": 1, "preset", "fam": int, "founder": str(8 hex)|None, "started": float, "ended": float|None, "items": [item ≤ 120], "manual": {item_id: number}, "checks": {item_id: bool}, "off": [award_id ≤ 2000], "confirm": [award_id ≤ 2000], "friends_max": {"n": int, "since": float}|None, "mini": [{"name": str ≤ 80, "points": 0..10, "kept": bool} ≤ 20], "packs": int|None}`. Item: `{"id": 8 hex, "kind": in KINDS, "label": str ≤ 80, "mode": "points"|"goal", "points": -100..100, "cap": number|None, "round": "down"|"up"|None, "category": str ≤ 30|None, "on": bool, "opts": dict checked against the kind}`.
- [ ] **Step 1: Write the failing tests:** `test_new_custom_is_empty`, `test_new_core_copies_preset` (items equal `PRESETS["core"]` but are copies), `test_validate_refuses` (unknown kind; points 1e9; label 81 chars; 121 items; `fam` "1"; opts of the wrong type each raise `ValueError`), `test_validate_keeps_good` (round-trips a full example unchanged).
- [ ] **Step 2:** run → FAIL (no module).
- [ ] **Step 3: Implement** `KINDS`, `new_challenge`, `validate` (PRESETS stays `{}` until Task 4 except what Step 1's core test needs: write Task 4's preset data now if simpler).
- [ ] **Step 4:** `py -B -m unittest test_challenges` → PASS.
- [ ] **Step 5: Commit** "Challenges: format and validation".

### Task 3: Scoring

**Files:**
- Modify: `challenges.py`
- Test: `tests/test_challenges.py`

**Interfaces:**
- Consumes: `server.legacy_roles(sims, founder, notes)` (move it into `challenges.py` and have `server.py` import it, so the page check of Task 6 and these tests share one copy), History rows of Task 1.
- Produces:
  - `Ctx(sims: dict[guid, dict], changes: list[dict], families: list[dict], notes: dict, packs: int, now: float)` (a dataclass; `changes` includes `source == "past"` rows).
  - `score(ctx: Ctx, ch: dict) -> dict`: `{"total": float, "max": float|None, "percent": float|None, "items": [{"id", "label", "kind", "auto", "score": float, "done": bool|None, "awards": [award], "category"}], "categories": [{"name", "score", "overflow"}]|None, "overflow": float|None}`. Award: `{"id": f"{item_id}:{key}", "sim": guid|None, "text": str, "when": float|None (None = before the tracker), "units": float, "check": bool, "off": bool}`.
  - `members_over_time(ctx, fam_id) -> dict[guid, list[(start, end|None)]]` (who lived in the household when; from current members, family id, and History `household` changes; past/undated counts as "lived there" for blood descendants and current members).
- Rules every kind follows: awards for a Sim only inside their "lived there" intervals; `when` from the History row's stamp (0 → None); an award in `ch["off"]` scores 0; an award with `check: True` scores only if its id is in `ch["confirm"]`; item score = sum(units) × points, then `round` (floor/ceil to whole points), then `cap`; `mode == "goal"`: `done = any award counted`, score = points if done.
- Advanced: items carry `category`; each category capped at 10 with the excess added to Overflow (except `Ghosts`); Overflow = excess + penalties (items with negative points) + mini-challenges kept, capped at 10, may go negative; `max` = 10 × (categories with at least one item `on`) + 10 for Overflow; `percent = 100 × total / max`.
- [ ] **Step 1: Write the failing tests** on one hand-made neighborhood built in a helper `legacy_family()` (founder Ann; son Bob (heir) with townie wife Cat (group "Townie"); Bob and Cat's twins Dan and Eve (same parents, born the same stamp); Eve moved out at stamp 300; a cousin marriage birth Fay; Ann died at stamp 200; memories: Bob `Lifetime - Max X Skills` at stamp 150, Eve `Family - Social Worker` at stamp 350 (after moving out), Ann `Knowledge - Alien Abduction` as past):
  - `test_generations`: items gens 1..1 ×0.5, 2..9 ×0.5, 10 ×1 → 0.5 + 1.0 + 0.
  - `test_lifetime_want_once_per_sim_and_dated`: Bob's award `when == 150`; the same memory twice counts once.
  - `test_moved_out_doesnt_count`: Eve's social worker memory gives no award.
  - `test_undated_past_award_says_before_tracker`: Ann's abduction award has `when is None`.
  - `test_twins_final_gen` and `test_inbred_birth` (Fay → one award, −2).
  - `test_npc_partner_types` → 1 (Townie).
  - `test_off_and_confirm`: switching Bob's award off drops it; a `death` item with platinum check counts Ann only once confirmed.
  - `test_funds_per`: funds 250,000, step 100,000 → 3; Advanced with 4 packs → step 300,000 → 1.
  - `test_family_friends_core_thirds`: 8 friends × 1/3, round down → 2.
  - `test_advanced_overflow`: a category with 12 points shows 10 and +2 overflow; a −1 penalty takes overflow to 1; percent correct.
  - `test_renamed_household` (Review Focus 1), `test_founder_gone` (Review Focus 2), `test_no_founder_is_zero` (Review Focus 5).
  - `test_legacy_roles_unchanged`: the moved `legacy_roles` gives the same result as before on `legacy_family()`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `Ctx`, `members_over_time`, one `_kind_<name>(ctx, ch, item) -> list[award]` per kind, and `score`. Notes per kind (anything not listed is the builder's choice):
  - `lifetime_want`: the 13 `Lifetime - ...` memory kinds, plus `Career - Top - <career>` when the Sim's `ltw` names that career; `opts.match_aspiration` compares the want's aspiration with the Sim's `aspiration`/`asp2` now (a table in the module maps each lifetime memory to its aspiration); `opts.max_per_sim`.
  - `life_state`: `LIFE_FLAGS` states from the Sim's `life`; `opts.alien` adds Sims with the alien skin gene as `check: True` awards ("from skin genes, check").
  - `twins_final_gen` / twins: siblings with the same parents first seen at the same save stamp; for past births, same parents and same `age` → `check: True` ("possible twins: check").
  - `inbred_birth`: parents sharing a parent or grandparent, or parent/child.
  - `aspiration_change`: History `aspiration` changes of Adults/Elders, `check: True` (Re-Nu-You?).
  - `family_friends` with `opts.highest`: max(now, `ch["friends_max"]["n"]`); the server updates `friends_max` (Task 5).
- [ ] **Step 4:** `py -B -m unittest test_challenges test_server` → PASS.
- [ ] **Step 5: Commit** "Challenges: scoring".

### Task 4: The Legacy Core and Advanced presets

**Files:**
- Modify: `challenges.py` (`PRESETS`)
- Test: `tests/test_challenges.py`

**Interfaces:**
- Produces: `PRESETS = {"core": [item...], "advanced": [item...]}` and `PRESET_NAMES = {"core": "Legacy Challenge (Core)", "advanced": "Advanced Legacy Challenge"}`, `RULES_URL = {"core": "https://simslegacychallenge.com/legacy-challenge-rules/sims-2-legacy-challenge-rules-core/", "advanced": "https://simslegacychallenge.com/legacy-challenge-rules/sims-2-legacy-challenge-rules-advanced/"}`.
- [ ] **Step 1: Write the failing tests:** `test_core_preset_covers_the_rules` (labels include every Core scoring rule and bonus of the spec appendix; shrink visits is `manual_count` −1; inbred births `inbred_birth` −2; family friends 1/3 with `round: "down"`; generations max 10), `test_advanced_categories` (exactly the 15 categories + Overflow; every penalty of the appendix is an item with points −1, pet running away −1), `test_presets_validate` (`validate(new_challenge(1, p, "0000a001", 0))` for both), `test_presets_score_on_legacy_family` (both score without error on `legacy_family()` and give a stable total, written into the test).
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** the two lists from the spec appendix, one item per rule, automatic where Task 3 has a kind, `manual_count`/`manual_check` otherwise (portrait, ghost colours, career reward objects, graves' platinum part via `death` + confirm, souvenirs, Seasons tree, fish, juice, Family Breed parts, Master items not countable, Diva/Mr. Big, Kaching, reload, police/runaway pets). Labels in the tracker's own words (a few words, no copied sentences).
- [ ] **Step 4:** run → PASS.
- [ ] **Step 5: Commit** "Challenges: Legacy Core and Advanced presets".

### Task 5: Storage and the API

**Files:**
- Modify: `db.py` (table, CRUD, `VERSIONED_TABLES`), `server.py` (routes, cache, `friends_max`), `tools/build_portable.py`
- Test: `tests/test_server.py`, `tests/test_versions.py`

**Interfaces:**
- Consumes: `challenges.new_challenge`, `validate`, `score`, `Ctx`.
- Produces:
  - Table `challenges (hood TEXT, id TEXT, fam_id INTEGER, created REAL, ended REAL, data TEXT, PRIMARY KEY (hood, id))`; `"challenges"` added to `VERSIONED_TABLES`.
  - `Store.challenges(hood) -> list[dict]` (each `{"id", "fam_id", "created", "ended", "data"}`), `Store.save_challenge(hood, id, fam_id, data, ended=None)`, `Store.delete_challenge(hood, id)`.
  - `GET /api/challenges/<hood>` → `{"challenges": [{"id", "fam_id", "family": name, "ended", "data", "score": score(...)}], "kinds": KINDS-for-the-page, "presets": PRESET_NAMES, "rules_url": RULES_URL}`; cache key `(save stamp, challenges JSON, founder pref, heir notes)` in `App`.
  - `POST /api/challenges/<hood>` with `{"action": "create", "fam": int, "preset", "founder"}` | `{"action": "save", "id", "data"}` | `{"action": "end", "id"}` | `{"action": "delete", "id"}` → the GET body. Create refuses a second running challenge for the same family (409). Every body validated with `challenges.validate`; 400 `{"error": msg}` on failure.
  - On each GET, for running challenges with a `family_friends` `highest` item: raise `data.friends_max` when today's count is higher and save it.
- [ ] **Step 1: Write the failing tests:** `test_challenges_create_score_edit_end` (create core for the test family; GET shows a score; save a manual count; end; second create works after end), `test_challenges_refuse_bad_input` (Review Focus 3: unknown action, bad hood, 10,000 items, non-JSON → 400 / 403 cross-origin), `test_challenges_travel_with_versions` in `test_versions.py` (a stored version keeps its challenges under `shelf~`).
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** the table (CREATE in the schema block), the Store methods, the routes next to `/api/goal`, and the cache; add `"challenges.py"` to `APP_FILES`.
- [ ] **Step 4:** `py -B -m unittest test_server test_versions test_challenges` → PASS.
- [ ] **Step 5: Commit** "Challenges: storage and API".

### Task 6: The page, release v6.76

**Files:**
- Modify: `index.html`, `README.md`, `server.py` (`VERSION = "6.76"`)
- Test: `tests/page_checks.js`

**Interfaces:**
- Consumes: Task 5's API.
- Produces (page functions the checks call): `loadChallenges()`, `renderChallengePanel()` (panel kind `"challenge"`, `panel.id`), `challengeBadge(famId) -> html`, `challengeFor(famId)`.
- What it shows (spec "The page"):
  - Household panel: **🏆 Start a challenge** (Custom / Legacy Core / Advanced Legacy; for Legacy, a founder picker defaulting to the household's founder in the legacy tree or its oldest member) or **🏆 <score>** opening the running one.
  - Challenge panel: total (and percent for Advanced) on top with the link to the official rules; categories (Advanced) or one list; each item with points and a fold of its awards (Sim, text, "before the tracker" or the date, an on/off switch, a "confirm" tick for `check` awards); "You keep track" items with − / + or a tick; mini-challenges (Advanced) with name, points, kept; **Edit items** (add from the kinds, change points/goal, cap, switch off); End challenge.
  - Main screen: `challengeBadge` next to the household name and its members' names; a **🏆 Challenges** header button (`#chalBtn`) listing running challenges.
  - Family Tree → Legacy: a switcher between the founders of running Legacy challenges (sets `legacy_founder`).
  - Net worth items say "money only: lot value isn't in the save".
  - `WHATS_NEW` "6.76" entry and a step in the `playing` tour at `#chalBtn`; README section "Challenges".
- [ ] **Step 1: Write the failing page check** `"v6.76: challenges"`: with a stubbed `/api/challenges` response (one Core challenge, one award `when: null`, one manual item), the household shows a 🏆 badge; the panel shows the total, "before the tracker", a − / + that posts `{"action": "save"}` with the count changed; Advanced shows a percent; `#chalBtn` lists it.
- [ ] **Step 2:** `py -B -m unittest test_page` → FAIL.
- [ ] **Step 3: Implement** the page parts above, `WHATS_NEW`, tour step, README, `VERSION`.
- [ ] **Step 4:** `py -B -m unittest test_page` → PASS.
- [ ] **Step 5: Try it on save copies:** `py tools\scratch_server.py <scratch> --copy-saves`, start a Core challenge for the Goths, check the awards make sense; delete the scratch folder.
- [ ] **Step 6: Commit** "v6.76: Challenges", then release in the background: `py tools\release.py --notes "Challenges: ..."`; check the output ends with "released v6.76".
