# Challenges: design

> **Status (checked against the code for 7.12, 3 Dec 2026):** a record of how this was planned and built. It isn't kept up to date; `challenges.py` and its tests are the authority. Changed since: a Sim's own goal (`sim_goal`, R4), finished challenges keep their score (7.00), the death rule and reloads (7.00, 7.09), Kaching and Motherlode are not read live (they stay in "You keep track"), and the page uses UK spelling ("neighbourhood").

Date: 2026-12-02. Owner: the tracker's owner (plays The Sims 2, not a programmer). Replaces hand-off plan item
B5.4 (Legacy scoring). Research notes: the side-session notes folder, `CHALLENGES_WISHES.md` and
`CHALLENGES_RESEARCH.md`; official rules: simslegacychallenge.com, Sims 2 Legacy rules Core and Advanced (both read
in full on 2026-12-02).

## Why

Players run challenges (the Legacy Challenge above all) and keep the score by hand on paper or in a spreadsheet,
going back through memories to check what happened. The owner wants the tracker to keep that score for them from
the saves: they set up a challenge once, and the score is right from the family's first day and stays right as
they play.

## Goals

- A **Challenges** page with a **challenge creator**. Default is **Custom**: pick items from a list of everything
  the tracker can follow; each item is **points** (adds up) or a **goal** (ticked when done).
- **Presets:** **Legacy Core** and **Advanced Legacy**, filled in with the official rules. A preset is a starting
  point: every item can be changed (points, caps) or switched off.
- **Counted from the start of the family** (owner's choice A): history, memories and the family tree already in
  the saves count, not only what happens after the challenge is set up. Anything the tracker can't date or isn't
  sure of is shown for the player to check.
- Every point **shows where it came from** ("+1 Lifetime want: Mortimer, Max all skills", with the Sim and, when
  known, the date), and the player can **switch off** any single award they disagree with (kept as their
  override).
- Rules the tracker can't see go **automatically** into a **"You keep track"** part: a −/+ counter or a tick box
  per rule, typed in by the player.
- **Main screen:** a 🏆 badge with the score next to a household with a challenge and next to its Sims; a
  **Challenges** button listing every running challenge in the neighborhood.
- Advanced Legacy shows its 15 categories (each out of 10), the Overflow category (penalties come off it, it can go
  negative) and the final percentage.

## Non-goals

- No changes to the game or its files. Scoring only reads what the tracker already stores.
- No posting scores anywhere online, no sharing format beyond what the page shows (a plain-text / spreadsheet copy
  may come later).
- No new save decoding for release 1 unless an item below says "needs decoding" and it is cheap; otherwise those
  rules go into "You keep track".
- Release 1 adds **no bridge (TS2 Extender) detection**. That is release 2 (below).

## Anti-goals (a failure even if it works)

- A score that silently counts something wrong. Every automatic award must be explainable and switchable off.
- Guessing. If a value isn't in the save (e.g. lot value), say so; never estimate it as if it were known.
- Making the player re-enter things the save already shows.
- Slowing down the main screen: scoring runs on the server, cached per save stamp, and the main screen only gets
  the totals.

## Constraints

- The project's rules in `CLAUDE.md`: never write game files; tests hermetic; one release per request; README,
  `WHATS_NEW`, tours (page checks fail if a tour step points at nothing), `VERSION`; release via `tools\release.py`.
- Existing data the rules can use (no new decoding):
  - **Sims** (`sims` table, latest save state per Sim, also for Sims who died or left): aspiration and secondary
    aspiration, life stage, life states (alien, zombie, vampire, werewolf, PlantSim, witch), hobby enthusiasm and
    born-to-love hobby, talent badges, career and level, `memories` (latest 60 per Sim: kind + other Sim),
    NPC group / role (`group`), family id, dead / gone flags, `tree` (parents, spouses, siblings, children).
  - **History** (`changes` table): every change between saves (new Sim = birth or move-in, deaths, career,
    aspiration changes, relationships...), plus the undated "past" told once from memories (source `past`, stamp 0).
  - **Families**: funds, family friends (`family_friends` on member Sims), members, lot.
  - **Legacy**: founder in hood prefs `legacy_founder`; heirs are notes with field `heir`; the page works out
    generation and role (Founder / Heir / Spare / Spouse) in `legacyAuto()`. Scoring must use the same logic on the
    server (move or mirror it, with one test that both agree).
  - **Memories that matter** (the game's own names, `TOKEN_NAMES` "Memory - ..."): Family - Social Worker,
    Wealth - Repoman, College - Got Expelled / Sim Dropped Out / Graduated (+ honors), every
    `Lifetime - ...` (fulfilled lifetime wants), Knowledge - Alien Abduction, EP6 vacations and Bought a Vacation
    Home, EP7 Hobby Enthusiasm - Maximum - <hobby>, EP3 Opened First Business / Built A Top Ranked Business,
    gold badges, deaths, Saw Ghost.
- Not in any save: Sim Shrink visits, Kaching / Motherlode, reloads, Re-Nu-You use, lot value, objects on the lot
  (graves, career rewards, souvenirs, portraits), ghost colours, business level per generation (OFB finances
  unknown).

## Approaches considered

- **A. Rule engine on the server (picked).** Each rule *kind* is a small Python counter over the stored data,
  written and tested once; a challenge is a list of rule items (kind + options + points). Works for Sims who died
  or left (the server has full history, not only what the page loaded); the phone view can show it.
- **B. Scoring in the page.** Quicker to start, but the page has only each Sim's latest 60 memories and current
  state, so old achievements would go missing. Rejected.
- **C. A spreadsheet export filled in by hand.** Doesn't follow anything for the player. Rejected.

The owner handed the how to the builder; A was stated as the pick and not objected to.

## Decided

- **One challenge per household** (a legacy family's score follows its heir as the household continues). A
  household has at most one running challenge; it can be ended (kept, read-only) and a new one started.
- **Presets are editable copies**: choosing Legacy Core copies its items into the household's challenge.
- **Heirs and generations come from Family Tree → Legacy** (founder + marked heirs). Starting a Legacy preset on a
  household with no founder set asks for the founder (default: the household's oldest blood member in history).
- **Net worth = household funds only**, labelled "money only: lot value isn't in the save".
- **Who counts** (from the rules' clarifications): Sims living in the legacy household at the time (founder, heirs,
  spares, spouses). For past events this means: Sims who were members of that family (current members, plus Sims
  whose history shows them in it, plus blood descendants of the founder).
- **Two releases:**
  1. The Challenges page, the creator, both presets, automatic rules from the saves, "You keep track" for the rest
     (Shrink visits, Kaching, reloads and Re-Nu-You start there as −/+ counters), badges on the main screen.
  2. The bridge (TS2 Extender) learns to spot Shrink / social worker / repo man arriving on the lot (NPC Sims
     appearing in the live Sim list, NPC type = person data 155, the game's `NPCTypeToGUID` table), Kaching /
     Motherlode (household money jumping by exactly 1,000 / 50,000 live), reloads (a lot loaded again without a
     save in between, from `session.jsonl` and save stamps) and Re-Nu-You (aspiration, person data 46, changing
     live). Each is a game test like the B6.6 one. When the bridge is in, those rules move from "You keep track" to
     automatic (counts typed by hand are kept and shown alongside).

## Rule kinds (release 1)

Each item in a challenge: `{id, kind, options, mode: "points"|"goal", points (per unit, may be fractional or
negative), cap (optional), category (Advanced only), label}`. Kinds:

| Kind | Counts | Source |
|---|---|---|
| `generations` | generations reached (founder = 1), or births of a new generation | legacy tree |
| `funds_per` | ceil(funds / step) (step e.g. 100,000; Advanced: +50,000 per installed pack, max 300,000) | families, installed packs (`_packs()`) |
| `family_friends` | family friends now, or the highest ever seen (Advanced high-water mark) | family friends history |
| `memory` | each memory of a chosen kind among counted Sims, once per Sim or every time; optional "must match aspiration" | sims memories + past history |
| `lifetime_want` | fulfilled lifetime wants, once per Sim per want: the 13 `Memory - Lifetime - ...` kinds, plus `Career - Top - <career>` when the Sim's lifetime want (`ltw`) is that career; wants with no memory (max all hobbies, golden anniversary, 6 pets...) are a tick box per Sim. Advanced: must match the Sim's aspiration or secondary (as they are now), max 2 per Sim | as above |
| `inbred_birth` | births whose parents share an ancestor within N generations (default: siblings, half siblings, parent/child, first cousins) | family tree |
| `npc_partner_types` | different NPC types the family had children with | tree + `group` |
| `life_state_birth` | blood Sims with a life state (Black Sheep: zombie, vampire, werewolf, PlantSim, witch from `LIFE_FLAGS`); alien = the alien skin gene, shown as "from skin genes, check" and switchable off | sims, genes |
| `twins_final_gen` | last generation brought in by twins | births with the same parents in the same save step |
| `hobby_max` | blood Sims who maxed the family hobby (Advanced Free Time), founder's first maxed hobby, +1 if it's the born-to-love one | memories / hobby levels |
| `badges` | Sims who died with N gold badges (with aspiration/platinum parts left to "You keep track") | badges |
| `career_top` | Sims at the top of a career, or N different careers topped | career history |
| `death` / `platinum_grave` | deaths of counted Sims; platinum part is not in the save, so a death is shown with a tick box "died platinum?" | history |
| `manual_count` | a −/+ counter the player keeps | stored overrides |
| `manual_check` | a tick box the player keeps | stored overrides |

The builder may merge or split kinds; the table is what must be countable. Which official rules map to which kind,
and which are `manual_*`, is listed in the presets (below).

## Presets

- **Legacy Core:** generations (+1 each, max 10); money (+1 per $100,000, rounded up; funds only); platinum graves
  (death list + tick box); family friends (+1/3 each, leftover thirds rounded down, at the end = now);
  impossible wants (+1 each, once per Sim per want; any `Lifetime - ...` want); shrink visits (−1, manual in
  release 1); inbred births (−2). Bonuses: all 10 career rewards (+2, manual); NPC types had children with (+1
  each); ghost colours (+1 each, manual); visitor deaths (−2, manual unless the save shows it); alien births (+1);
  final-generation twins (+2); social bunnies (+2, manual); ghosts can reach your Sims (+2, manual); all ghost types
  (+2, manual).
- **Advanced Legacy:** the 15 categories, each capped at 10 with points above going to Overflow (Ghosts: no
  overflow), Overflow capped at 10 and taking every penalty, final score = total / maximum as a percent. Mini-
  challenges: the player names them at the start (free text + points) and ticks "kept" at the end. Every rule from
  the official page goes in, automatic where the table above can count it, `manual_*` otherwise. Penalties (−1
  each): Kaching, Shrink, social worker (memory), repo man (memory), college expelled / dropped out (memory),
  visitor death, Diva or Mr. Big joining (manual: neither role is in the save's NPC roles), reload, Re-Nu-You aspiration
  change (an aspiration change in history that isn't a teen's first aspiration or a college sophomore's), pet taken
  by police / ran away (manual).
- The preset texts quote no more than a few words of the site; the page links to the official rules.

## Storage and API

- New table `challenges`: `hood, fam_id, id, created, ended, data` (JSON: preset name, items, the player's manual
  counts, ticks and switched-off awards). One running challenge per (hood, fam_id).
- `GET /api/challenges/<hood>`: every challenge in the neighborhood with its score and per-item awards (each award:
  `{item, sim, text, when (stamp or null = undated), points, off}`), cached per hood save stamp + challenge edit.
- `POST /api/challenges/<hood>`: create (from a preset or blank), edit items, set a manual count or tick, switch an
  award off/on, end. Same-origin guard; strict validation (kinds from a fixed list, numbers bounded, text length
  limits).
- Scores are worked out, never stored in the history; the challenge's own data is the player's.

## The page

- **Household panel → "🏆 Start a challenge"** (or the running one): a small form: Custom / Legacy Core / Advanced
  Legacy; for Legacy, the founder.
- **Challenge view** (a panel like Rotation): the total (and percent for Advanced) at the top; sections per category
  (Advanced) or one list (Core / Custom); each item with its points and a fold listing its awards (Sim, what, when,
  a switch to turn that award off); "You keep track" items with −/+ or a tick box; an **Edit items** mode with
  **Add an item** (a dropdown of the kinds above with their options) and per item points / goal, cap, switch off.
  Undated awards (from the past, before the tracker) say "before the tracker" so the player can check them.
- **Main screen:** 🏆 + score next to the household's name and its members; a **🏆 Challenges** header button
  listing running challenges (opens the view).
- A tour step and `WHATS_NEW` entry; README section.

## Left to the builder

- How rule kinds are coded and tested (each kind gets unit tests on hand-made neighborhood data; the presets get one
  test each with a small made-up legacy family).
- Exact wording, layout and icons, following the page's existing style.
- How "family members over time" is worked out from history (document the choice in a comment).
- Whether to reuse the existing Custom Goal rule code for `goal` items.

## Builder check (2026-12-02): answers and builder's calls

A reviewer read this design against the code. Corrections folded in above (lifetime wants, alien, Diva / Mr. Big).
Calls made by the builder (the owner can overrule):
- **Rule set:** "Core" and "Advanced" are simslegacychallenge.com's Sims 2 pages, the ones the owner named. The
  full rule list as read is in the appendix below.
- **Legacy logic:** the server already has `legacy_roles()` (server.py); scoring uses it, and a new test checks it
  agrees with the page's `legacyAuto()`.
- **Family friends, highest ever:** not in the history, so the challenge records the highest it has seen since it
  was started, labelled "since <date>"; the player can type an earlier figure.
- **Who counts over time:** blood descendants of the founder (tree), spouses (`legacy_roles`), and Sims whose
  history shows them in the household (by family id where known, by household name otherwise; a renamed household
  is matched by its family id now). Comment documents the gap.
- **Pack-scaled money step:** the install with the most packs; the page lists the packs counted and the step is
  editable.
- **Versions & Backups:** `challenges` joins `VERSIONED_TABLES`, like goals and notes.
- **Cache key:** save stamp + challenge data + founder + heir notes.
- **Phone view:** not in release 1.
- **Twins before the tracker:** siblings with the same parents and the same age shown as "possible twins: check".
- **Family hobby:** an item option the player picks (default: the founder's first maxed hobby, if the memories show
  one).
- **Goal items** reuse the Custom Goal rule matcher where it fits; storage is the challenge's own.

Owner's answers (2026-12-02):
- **Record new memories in history: yes.** At each save, every memory a Sim didn't have at the last save is written
  to History (and so What's New) with that save's time, so counts are dated and "every time" counts work. Memories
  from before the tracker stay the undated "past". (Check the memory token's own date values while doing this; if
  they hold the game date, show it.)
- **Two Legacy challenges in one neighborhood: yes.** Each challenge keeps its own founder and heirs; Family Tree →
  Legacy can switch between the running legacies (the single `legacy_founder` setting becomes the default / the
  one shown).
- **Moved-out Sims: only while living there.** Achievements count only while the Sim lives in the challenge's
  household; what they earned before moving out stays.

## Appendix: the official rules as read (paraphrased)

**Core** (no cap on the total): generation +1 (max 10); +1 per $100,000 net worth, rounded up; +1 per platinum grave
on the lot; +1/3 per family friend at the end (leftover thirds dropped); +1 per impossible want (30,000+ points),
once per Sim per want; −1 per shrink visit; −2 per inbred birth. Bonuses: all 10 career rewards on the lot +2 (once);
+1 per NPC type the family had children with; +1 per ghost colour on the lot; −2 per visitor death on the lot; +1 per
alien born on the lot (first generation aliens only); +2 if the last generation comes as twins; +2 social bunnies
romancing on the lot (once); +2 if the lot's ghosts can reach your Sims; +2 for every ghost type.
Setup notes: one adult founder on an empty 5x5 lot (6x5 "eXtreme" start +1); marry townies/NPCs only; no cheats,
no aging off, no reloading after bad events; the 10th generation must descend from the founder.

**Advanced** (each category max 10; above 10 goes to Overflow; score = total / maximum as a percent):
- Legacy: +0.5 founder; +0.5 per generation born (not the 10th); +1 for the 10th; +0.5 painted portrait of a living
  founder/heir on the lot.
- Money: +1 per ($100,000 + $50,000 per installed expansion, at most $300,000), rounded up (min 1); community lots
  owned count.
- Family Friends: +1/4 per friend, highest number held at once (40 = full).
- Impossible Wants: +1 per fulfilled lifetime want matching the Sim's aspiration, once per Sim; with Free Time the
  secondary's want counts too (max 2 per Sim).
- Platinum Graves: +0.5 per grave of a Sim who died of old age while platinum.
- Ghosts: +0.5 per ghost colour on the lot (no overflow).
- Business (OFB): +1 per generation whose family business reaches level 10 (counts for the youngest generation
  alive); +1 per Sim dying platinum with all 7 gold badges.
- Family Breed (one cat or dog line): starts 0.5 with a CAS pet; +0.5 per generation whose mate was an adopted stray,
  +0.25 other mates; +0.25 per heir learning all pet skills and topping a pet career.
- Seasons: legacy fruit tree planted day 1, never moved, founder's grave next to it: +1 per generation after the
  first while alive; all fish mounted + wishing well +1; every juice +1.
- Bon Voyage: +1 per 9 unique vacation memories of the founder or an heir (max 5); +2 vacation home bought and
  visited by every later generation; +1 founder first to visit it; +2 every souvenir displayed; −1 per bad vacation.
- Free Time: family hobby = the founder's first maxed hobby; +0.5 per blood Sim maxing it; +1 if it is the founder's
  born-to-love hobby; nothing if the founder dies without maxing one.
- Collections: +1 per alien pregnancy; +1 per full set of platinum graves (one per aspiration); +1 all 25 career
  rewards; +1 per 25 unused elixirs; +2 every impossible want fulfilled at least once by a matching Sim; +1 full bug
  collection; +1 full set of hobby plaques.
- Master (+1 each, once): Black Sheep; Social bunnies; Spotless Record (no penalty ever); Finish what you started (no
  mini-challenge broken); Child Prodigy; Happy Birthday; No Regrets; Capitalist Master; Ivy League; Hobby Horse (one
  Sim maxes every hobby); Finish Line (10th generation).
- Mini-challenges: chosen at the start, up to 10 points, earned at the end only if kept.
- Overflow: max 10, takes all penalties, can go negative.
- Penalties (−1 each): Kaching; shrink visit; child taken by the social worker; repo man; college expulsion or
  dropout; visitor death on the lot; Diva or Mr. Big joining the family; reload (not for a glitch); Re-Nu-You
  aspiration change; pet taken by the police; pet running away (−0.5 if it comes back).
