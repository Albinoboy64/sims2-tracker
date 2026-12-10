# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

Last checked: 6 December 2026, at 7.80.

## Small tidy-ups

- **For the next tracker release (from Studio 0.72, already on main):** the save reader's decoder is 27 (Body
  Flags), so every neighbourhood is read once again after the update. Add to What's new: "3D faces can be shown as
  Create-a-Sim shows them: its own camera and lights." and "Fat, pregnant and fit Sims are drawn that way in the
  whole-body views, teens on a skeleton built the game's way, and elders stoop in borrowed poses." Take this off
  when that release is made.

- **Tidy the Live link's header comments** (TS2Tracker.lua lines 1-22 still describe 2 ms and 600-question frames
  and live.json relationships). Do it with the next real Live link change: the tracker compares the script byte for
  byte, so a comment-only change would ask every player to update it and restart the game.

## Waiting on downloads

Each of these needs every fix it covers downloaded once, to read its fingerprint. Downloads need the owner's OK,
file by file (say what the file is, where it comes from and roughly how big it is).

- **I-CC9: fixes made for the other edition.** Warn when a fix made for the other edition (Ultimate or Legacy) is
  in Downloads, using the masterlist's per-edition fixes and the known-mods list (`knownmods.py`).
- **I-GF2: spot the recommended fixes.** Recognise each fix in `gamemods.RECOMMENDED` by its contents, including
  the wrong version for the game. Sim Shadow Fix and Abduction Reaction Fix are Downloads packages, so they would go
  in `knownmods.py`. Object Limit Fix is an `.asi` file in TSBin whose name isn't published. Body Shop Installer
  probably leaves a Body Shop folder (CSBin) in the Legacy Collection; check on a copy that has it.

- **Gameplay mods by name:** recognise Story Progression (LazyDuchess; from her Discord), Visit Other Sims (Chris
  Hatch) and Visible Hood FX (Spockthewok) in `knownmods.py`, by their contents. (Apartments and Shopping on the Same
  Lot is known since 7.31; Fix Subhood Selection is UI files only, which the check doesn't read.) None of them changes what the tracker reads, so this only adds
  their names and notes to the custom content check.

- **Import more spreadsheet kinds** (from the 7.56 audit): SimPE's exported Sims file and Pleasant Sims' Extended
  sheet. Needs a sample of each to test with; worth it only if the owner uses either.

## Photo studio: in the Studio plan

These came from the 3D faces work after 7.79 and are in the Studio plan (kept outside the repo); each is taken off
here when it's built. Already built in Studio's Scene (hidden from releases until Studio is ready): seated knitting,
furniture styles, the dining set, rooms with soft shadows, using furniture, Sims lying on one side in bed, and posing
pets.

- **The playful cuddle in bed:** fails the "do the legs reach" check (its leg targets sit under the covers); offer it
  with that check relaxed for beds, after a look.
- **More furniture:** things held while a Sim uses a piece (a bowl, knitting needles): Studio's Holding has the
  game's hand props (0.46), not yet the ones its furniture animations hand over.
- **Children, toddlers and babies together:** the game's `a2c`, `c2c` and toddler animations, with each skeleton's
  own scale.
- **Pets with Sims:** the game's Sim-with-dog and Sim-with-cat animations (`a2d`, `a2f`); the classic Photo studio
  still can't pose pets (Studio's Scene can).
- **Pet faces:** a pet's head has 15 blend shapes, unused so far: pet expressions and face animations.
- **Toddler expressions:** their face rig differs from the adults'; the game's toddler face poses need their own
  reader.
## Waiting on game research

- **Open for Business takings and pets' learned commands in Live** (7.56 audit): which person data or simulator
  globals hold them while playing isn't known yet; read the game's ObjectScripts.package first, then check in game.
- **The aspiration meter's colour bands** (person data 160): label Live's aspiration bar with the game's own colours
  once its bands are checked against the meter in the game.
- **Photo Sims into the game** (Studio gate b, 9 Dec): Create-a-Sim's face template list can't be added to, only
  replaced (in game, the decompile and Mod The Sims agree; `studio/STAGE_LEDGER.md`). A saved Sim works instead
  (gates c and e passed in the Legacy copy, 10 Dec): a test package in SavedSims was listed in Create-a-Sim's Sim Bin,
  kept in a family, and its faces carried into the neighbourhood. A real feature needs new rules (writing into
  SavedSims, group 0xFFFFFFFF, checker kinds for AGED, faces and meshes). Planned as 0.73b in
  `studio/STAGE_LEDGER.md`; waits on the owner agreeing the rules.

## Parked by the owner

- **I-GF4: corruption fixes and the lot cleaner** (left out on 3 December 2026). If wanted later: install a file the
  owner downloaded, checked against its fingerprint, into Downloads, with Undo. Most of these fixes are on
  moreawesomethanyou.com, which was down when checked.
- **X4: checks on GitHub** (left for now on 3 December 2026). Run the source checks and tests on GitHub on every
  push, and GitHub's CodeQL security scan for the Python code and the page. Releases would still be made on the
  owner's PC.

## Not doing

Checked against 7.21 on 3 December 2026.

| Idea | Why not |
|---|---|
| I-DB3: index plays by time | Only used once per console note; a full scan takes a few milliseconds |
| I-SR3: drop unpacked resources after reading | The health check reuses that data straight after; at most two packages are held |
| I-SR1: one strict reader for record loops | Already covered: every record loop has its own bounds checks |
| I-SV1: keep the compressed page | 11 ms, and only when a window opens |
| I-SV2: swap the page cache in one step | Already done |
| I-SV3: cache the neighbourhood list's reads | The slow part is already cached; the rest is a few folder listings |
| I-SV6: tidy the old-copies work folder | Already done |
| I-SV7: one claim helper for background jobs | Every job is already claimed safely under a lock, and the rules differ |
| I-EX2: check the admin helper's checksum | A check by the same writable code protects nothing; Windows' permission prompt is the real gate |
| I-GH2: warn about an unpatched disc copy | Needs an unchecked table of patch versions, where a wrong entry would warn falsely |
| I-FE2: the 2,000-entry limit | Needs 2,000 separate clicks; not reachable in practice |
| I-PG2: neighbourhood name in Undo | Undo already names the neighbourhood when it matters (after a switch) |
