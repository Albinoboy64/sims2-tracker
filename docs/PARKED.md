# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

Last checked: 6 December 2026, at 7.80.

## What's new lines waiting for a release

Ready for `WHATS_NEW` in index.html when the owner decides on a release. Take each off here when it's used.

- **Part 6 of the 3D plan (the game's own rules):**
  - "Ages and birthdays now count down the way the game does. The tracker was reading each life stage's full length
    instead of the days left, so "grows up in" never went down. A Sim with 2 days left grows up after 3 more Sim
    days, and "now" means they're due. Rotation's Sim days and Live's days since the save count properly too."
  - "Live link 19 reads the age countdown while you play. Press “Update the Live link”, then restart the game."
  - "Job performance words follow the game's rules: promotion possible above 15 and certain from 45, demotion below
    −30, fired at −60. Teen and elder part-time jobs show their 3 levels, pet jobs their 4, and a pet's page shows
    the game's own text for the command it needs next."
  - "Friends, best friends and enemies follow the game's own marks, so a Sim's page matches their Relationships
    panel in the game."
  - "Live names each Sim's aspiration meter by the game's levels: Platinum, Gold, OK, Low and Near failure."
  - "The Timeline says “New baby” for a newborn, and a Sim who dies no longer also shows as leaving their partner
    and household."

## Small tidy-ups

- **For the Studio release (7.83):** add to What's new, from Studio 0.78: "Custom content: Look inside every
  file reads every texture, mesh and animation for damage the game doesn't check." Take this off when that
  release is made.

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

- **Built in Studio's Scene since:** the playful cuddle in bed ("Play in bed", 0.38, laid over relaxing in bed);
  children and toddlers together (0.36-0.37, each skeleton's own scale); babies, and carrying them (0.96); Sims with pets (0.37: praise, scold,
  play and more); pet faces in those interactions (0.82); knitting needles, a bowl and spoon in the hands of Sims
  using furniture (0.91); hands placed on furniture where the game holds them (0.93); a posed pet's own expressions (0.94); holding pets (0.97); picking pets up and putting them down (0.98). They come to the classic Photo studio with stage 2.
## Waiting on game research

- **Open for Business takings and pets' learned commands in Live** (7.56 audit): which person data or simulator
  globals hold them while playing isn't known yet; read the game's ObjectScripts.package first, then check in game.
- **Elder lifespans before the tracker** (Part 6): `db.grew_before` skips elders because the first reading's row
  keeps only the countdown, not each elder's own bar (10-19 days plus an aspiration bonus). Keeping `age_bar` in the
  stats rows would let it count an elder's grow-up back too. Predicting an adult's elder length needs the game's
  "OBJD field 14" (the research takes it as the Sim ID's low word; Husbandtest's 26 fits 19 + 7 for gold, but the
  premade townie elders don't follow it), so it waits for an adult-to-elder check in the Legacy game.
- **An elder's death of old age, read back from a Legacy save** (Part 6, item 3): the move, a birth (twins), a
  grow-up and three deaths were read back on 11 Dec, but the deaths were of hunger (the household was left at full
  speed); Dora Ottomas would have died of old age two Sim days later. An old-age death and an adult becoming an elder
  are best done with the owner at the PC, feeding the family.
- **A household moving house isn't in the Timeline** (Part 6, item 3): moving the Ottomas household out of the
  Family Bin onto lot 107 logged only its money (§35,642 → §5,353, the lot's §30,289 price, exactly right). The
  tracker reads the new lot, but logs a move only when a Sim changes household. A household "moved to <lot>" row
  (and "moved to the Family Bin") would need a new kind of change in `db.ingest` and `diff_snapshots`, and a check of
  Rotation's "played" rule, which counts a household that moved.
- **A single neighbourhood's first read has no percentage of its own** (Part 6, item 9): 0.1-2.8 s each on this
  PC's warm disk, longer on a slow disk (the 7.59 friend). A per-file share from `sims2data.load_neighborhood` would
  need the shared save reader changed, so it waits for a proof that Studio's output stays the same.

## For the owner to decide in Part 8 (the game keeps these; the tracker doesn't show them yet)

From the Part 6 research (notes G1-G6). Nothing here is built.
- **Lifetime happiness** (person data 216, with unlock points 217 and unlocks spent 218): the Mansion & Garden
  lifetime aspiration points each Sim has earned, and the thresholds for its rewards. Could show on a Sim's page.
- **Want points** (each want's `score` in the game's want files, or its `scoreOverride`): how many aspiration points
  each of a Sim's wants and fears is worth. The wants themselves are already read. The game picks wants by score, not
  at random, but nothing about which wants come next is promised.
- **The aspiration meter from the save** (person data 160, now named by the game's levels in Live): a Sim's page
  could show Platinum / Gold / OK / Low / Near failure as of the last save, for every Sim, not just on the lot.
- **Permanent platinum** (person data 84, value 0x4, set when the lifetime want is fulfilled): a mark on the Sim's
  page.
- **Age in days** (person data 92 holds the days lived in earlier stages; with the countdown and the bar that gives
  a Sim's whole age in Sim days).

## Parked by the owner

- **I-GF4: corruption fixes and the lot cleaner** (left out on 3 December 2026). If wanted later: install a file the
  owner downloaded, checked against its fingerprint, into Downloads, with Undo. Most of these fixes are on
  moreawesomethanyou.com, which was down when checked.
- **X4: checks on GitHub** (left for now on 3 December 2026). Run the source checks and tests on GitHub on every
  push, and GitHub's CodeQL security scan for the Python code and the page. Releases would still be made on the
  owner's PC.
- **Studio: the player's video on TVs in the game** (set aside on 10 December 2026, after the first in-game test). The
  plan was option A of `studio/research/TV.md`: a small AVI in one of the channel folders the game made in the user
  folder (`Movies\Broadcast\TvMusic` and so on), recorded and undone like songs. What the test found on the Legacy
  copy: two 10-second test clips at 128 x 128 and 15 frames a second, one uncompressed and one Microsoft Video 1
  (16-bit), both with 22,050 Hz PCM sound. Both played in Windows' own AVI reader. In game, a TV switched to
  SimStation Dance showed a plain grey screen. Only the first clip by name (the uncompressed one) can have been tried,
  so Microsoft Video 1 is still untested in game. The game imports AVIFIL32 and MSVFW32, so it reads AVIs through
  Windows' video codecs, and an uncompressed clip has none. Next steps if it's picked up: try the Video 1 clip alone,
  then a few seconds of the game's own video capture (VP6) in the same folder, to tell a format problem from a folder
  the game doesn't read. The in-game channel menu lists SimStation Sports, Sims Broadcasting Network (SBN),
  KidsTube, SimStation Dance and The Yummy Channel; the workout channel is only reached through Work Out. The
  prototype writer and checker are not in the repo.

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
