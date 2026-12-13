# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

Last checked: 6 December 2026, at 7.80.

## What's new, ready for the next release

Lines for `WHATS_NEW` in `index.html` at the next release (the owner decides when). Take each off when it's used.
Everything waiting here went out in 7.84, 7.85 and 7.86 (12 Dec 2026).

From the end-of-work plan's phase 2 (13 Dec 2026):

- "Photo Sims can wear custom skins, eye and hair colours, make-up, brows and beards from your Downloads or made in Make for the game."
- "The hairstyles offered for a photo are chosen by what the game's files say, so your own hair colours and Downloads hair are in the list."
- "Check for closer matches looks at a saved photo Sim again with today's choices; nothing changes until you pick."
- "The closest clothes to a photo are picked better: the right outfit comes first more than twice as often."
- "Find skin marks draws moles, scars, freckles and birthmarks from the photo on the 3D face."

## The end-of-work plan (owner, 12-13 Dec 2026; started after 7.86)

Approved by the owner, in five phases with a release after each. Its steps and measures are in the plan chat's plan;
this is the record of what's in it. Rules for every phase: nothing that looks or feels "AI-made" (no stock phrases,
emoji, sparkle icons, decorative gradients or generic card grids); game research where it makes a step more accurate;
effort set per section (high for research, reviews, the photo picks and skin marks, Scene's game-hour light and
weather, sharing's privacy design and all of phase 5; medium for the rest).

- **Step 0:** this list; a game research session (hair and hat fields, face overlays, the game's light and weather
  tables, lot object slot fields, Live link place globals, the tired dance face, which damage crashes the game,
  shared saved Sims, what drives memory).
- **Phase 1, protect what's released:** damaged-file tests for every reader not covered (the video editor's media,
  pictures and project files, sounds, paintings, video links, Mod The Sims archives, the Extender zip, Downloads
  snapshots); fingerprints of every writer's output; Studio-made files named as such in the crash explanation and the
  Downloads check (read from the made-items record without needing Studio); fresh-eyes reviews of the video editor,
  Make for the game, the stability check and known mods; their words and layout checked; the owner's first sitting
  at the PC (a deliberate Legacy crash, a visiting and a Downtown Live link reading, the face-overlay test, a
  memory-peak session; and one Studio-made item tried in the Ultimate Collection); cross-fades checked in a real
  music video.
  Left from phase 1's fresh-eyes reviews (13 Dec), for later in the plan: the video editor reads a clip's whole file
  again for each clip when making a video (cache one reading per file: README Known issues); the stability check
  holds its lock during the Downloads walk and reads everything once if the tracker starts while the game runs; old
  crashes are judged against today's memory limit (README Known issues); Visible Hood FX sets split over two files
  aren't matched whole; the newest config log may be another PC's on a synced folder, and Legacy dumps are dropped
  when the tracker settles on the other copy of the Legacy Collection.
- **Phase 2, photo matching uses everything, retroactively:** photo Sims can be given custom skins, eye and hair
  colours, and Downloads or Studio-made make-up, brows, beards, glasses and jewellery; hairstyles chosen by their
  fields, so Studio's own recolours and differently named Downloads hair are offered; "Check for closer matches" for
  photo Sims already saved; hair and clothes exams on the game's own portraits, then a better pick; skin marks
  (moles, scars, freckles, birthmarks) from photos onto the 3D face and into the game; the asset editor's rule.
  Done 13 Dec 2026 except: the better hairstyle pick (tried, not adopted), skin marks' measure and their game step,
  custom picks in Put in the game, and custom glasses and jewellery (each under "Waiting on the owner or a later
  turn (3D plan B)" with the reason).
- **Phase 3, tying parts together:** one "Changes to your game" list with each Undo (the Live link install gets a
  record); a memory warning from the last session's peak; the Live link in Studio (the household being played, the
  game's hour lighting, rain, snow and snow on the ground, Energy for the tired dance face, each Sim's own dance
  skill); Add to my video in the tracker's Photo studio and Animation views; lot things standing in their slots.
- **Phase 4, useful additions:** Copy details for help (names and paths left out); a speed check against a 7.85/7.86
  baseline on a big neighbourhood; sharing photo Sims, scenes, made items and video projects as one file (a kept
  photo or clips of real people only with a tick); Studio's own work in backups and "Export all my Studio work"; a
  health check before each release.
- **Phase 5, last:** every part aware of the others (an awareness map of every part against every other, each
  useful link built); one change notice in the code that every cache and view listens to; shared readings; one
  layout for both apps shown to the owner first; the in-app Help rewritten as a plain player's guide; a full audit
  and regression run.

## Video editor: later

- **Own video files the window can't read** (often HEVC, VP9 or AV1, depending on the PC) are refused with a note to
  save them as H.264 (Studio 1.07). Taking them would need a decoder of the tracker's own.

## Small tidy-ups

None waiting.

## Waiting on a later turn (3D plan A: dances)

- **Sims-style heads still slower than the game's** (1.06, STAGE_LEDGER): with the pace at 0.5 (on, the owner's
  choice) a copied head turns at 106 degrees a second against the game's 154. The rest comes from the matched game
  moves, which keep their own timing; speeding those up would play the game's moves faster than the game does, so
  it's left.
- **Quick sits under 1.2 s** (README Known issues): no clip to measure a change on. The CDC chair-stand clip's sits
  all last 27-32 frames (1.8-2.1 s, all copied seated); the only shorter seated run on the clips at hand is Hiplet's
  misread (8 frames at 32.2 s, a dancer on her toes seen from behind). The hips' drop doesn't tell them apart (hip
  height over leg length: Hiplet's misread 0.72, the real sits 0.80-0.89), so the 18-frame rule stays.
- **Part 3A items not reached in plan A's turn** (each needs a full Vroom Vroom remake, a new song or new clips):
  quick sits under 1.2 s (README Known issues), game moves stretched to land on the beat, dancers crossing in a
  shot, the people search's 1 in 6, the dark shot at 1:48, Sims drawn 3% short, the held-out song, and 1.02's
  facing carry on a full remake (quick sits and peak speeds: above). Copy from video's hard cases (a limb pointing at the camera, people half out of
  the picture, fast spins, walking away) need clips: a close-up dancer filmed from behind wasn't found on
  Wikimedia Commons in a first search.
- **Tried, not adopted: the closest match for questions left unanswered** (music videos). A button gave each
  performer still asked about to the closest person in that shot. On Vroom Vroom's 143 questions (labels from the
  hand-checked 0.84 make), the performer wasn't in the shot for 94; where they were (49) the closest was right 36
  times. So it would put the right person in 36 of 143 and a wrong one in 107: leaving them out stays the rule.
  Worth trying again only with a test for "not here" that beats the present cal.lo bar.
- **Children's dances:** the game has its own child clips (`c-solodance-*`, `c2c-slowdance-*`), but Scene's moves
  list doesn't offer children at all yet; add them with the moves list for children, not before.
- **The rave's electric sphere and the fire dance's sticks:** the clips play, but Studio has no sphere object and
  draws no sticks or flames, so a fire dancer's hands hold nothing.
- **Tired dancing:** the game lays a tired face over rave moves when Energy is under 25; Scene has no Energy setting
  to take it from.
- **Music video performers mouthing the song:** the plan asked for lip sync worked out from the song so a music
  video's Sims mouth the words. Not done: Part 5 leaves sound-driven lip sync for singers as it is (its correlation
  with a singer's mouth was about 0), and Copy face already moves each performer's mouth from the video. Lip sync
  from a Sim's own sound is now worked out before it plays (the same every time); the owner decides whether
  performers should also mouth the song, with Copy face off.
- **Each Sim's own dance skill from the save:** the setting is for the whole dance; the save's hidden dance skill
  token isn't read by the tracker yet.

## Waiting on the owner or a later turn (3D plan B)

- **Hair made to the photo (D3, `PHOTO_HAIR_SHAPE`, off): tried, not adopted.** The owner's blind round (12 Dec 2026,
  58 answers) came out 27 to 28 with 3 can't tell: no difference, and the owner said the pairs all looked the same.
  It stays off. The owner also found some of the closest hairstyles picked for a photo "not that accurate", so a
  better hairstyle pick (not bending the shape) is the thing to work on if hair is looked at again.
- **Fit or fat body kept in the game:** a saved Sim's AGED fitness and the fat body are new fields written into the
  game, so each needs its in-game test on the Legacy copy first (the game's turn was taken by other chats on 11 Dec),
  and a fit-and-fat Sim can't be made in normal play.
- **Skin tone from the game's colours for darker skin, body shape from full-length photos, a real custom skin
  tried:** photo Sims can be given custom skins since the end-of-work plan's phase 2 (13 Dec 2026), and a custom skin
  close to the photo is suggested, but no custom skin is on this PC, so it was tried only with made-up test packages.
  Each still needs its download, with the owner's yes: darker-skinned portraits with known tones, full-length photos
  labelled thin, average, heavy and fit, and one or two test skins from Mod The Sims, saved in its own folder with
  hashes and licence.
- **Skin marks (phase 2):** found when the player clicks Find skin marks, drawn on the 3D face, each with its own tick
  box. Not yet measured, so not looked for on every new photo (`PHOTO_MARKS` off): the measure needs a labelled photo
  set (the owner's yes for the download) and asks for at least 80% of real marks found, no more than one false mark
  in five photos, and the face match and identity margin no worse. Into the game waits for the owner's face overlay
  test on the Legacy copy (phase 1); until then a saved Sim goes into the game without them.
- **Custom colours, make-up and marks in Put in the game:** a photo Sim's custom skin, eye and hair colours, custom
  make-up and skin marks are drawn in Studio but written into the game as the game's nearest own colours, without
  the custom make-up or marks. Each needs its in-game test on the Legacy copy first (README Known issues).
- **Custom glasses and jewellery from Downloads:** the glasses and jewellery menus come from a table made once from
  the game's own items (`tools/make_accessory_table.py`: each item's mesh, mask and materials). A Downloads item has
  no row there, and finding its parts means reading its own records, which can't be tried without real custom
  content on this PC.
- **A better hairstyle pick (phase 2, 2.4):** tried and not adopted. Weighting the fringe, the sides or the crown,
  and forgiving a small shift at the outline's edges, moved the game-portrait hair exam by one to four right-first
  answers in 66 on the tuning half, against the 10 points asked for (numbers in STAGE_LEDGER). What's missed is mostly
  buns and braids at the back, which a front picture can't show, and short men's styles whose outlines are nearly the
  same; a better pick needs more than the outline (the hair's own texture, or a side picture).
- **Earrings, eyeshadow and blush from the photo:** eyeshadow and blush readings didn't separate made-up faces from
  bare ones (0.70); earrings need 40 or more labelled photos to judge (0.70c has under 40).
- **Look-alike scores on GameFaces:** left on the old face model (reason in STAGE_LEDGER, "3D plan B"); moving it
  re-ranks every pair and nothing measures whether the new order is better.

## Waiting on a later turn (3D plan C: lots)

- **Doors with two leaves, and the grandfather clock:** the game's door clips key only the right-hand leaf, so
  French, sliding and closet doors keep still (their own clips, such as o-slidingdooropen, weren't tried). The
  clock's pendulum is weighted to a joint by number and nothing found names which node that is (1.05).
- **Things the game moves only while used, and textures that turn or grow:** sprinklers, stereos playing, TVs
  showing a channel and fireplaces burning need the game's state for each, which a lot's records don't say plainly;
  a material's TfAnimRot and TfAnimScale (the game's stdmatuvanimation set) aren't drawn.
- **Things standing in another thing's slot (candles on a table, a vase on a shelf):** their records say where they
  stand on the thing they're in, not on the lot, so they're drawn at the lot's corner (found 11 Dec; drawn so before plan C).
  Each needs its container's slot (its record's slot and parent fields, not read yet).
- **Lamps lighting the room:** at Sunset and Night a lot's lamps take the game's lit pictures (1.05), but the page's
  lights are the scene's own three or four, so a lamp doesn't brighten what's round it.
- **Recolouring a lot's things, and the lot's own catalogue in Add furniture:** a thing's recolours are its MMATs
  (per mesh part); a menu for a thing taken into the scene is the natural place. Not started.
- **Two Sims in one hot tub, and the sunken tub:** the second Sim's place in the game's hot tub pair clips isn't
  decoded; the sunken tub's seats are at floor level, under a lot floor that isn't cut for it.
- **Lots' hidden things:** a busy lot draws its things up to a triangle budget (LOT_TRIS) and leaves the rest out
  (360 of 750 on 113 Wright Way); which to leave out is first come, not nearest the scene.

## Waiting on downloads

None waiting. The last of this list was built on 12 Dec 2026 (fixes known by their files, fixes for the other
edition, Visible Hood FX); what was left is under "Parked by the owner".

## Photo studio: in the Studio plan

These came from the 3D faces work after 7.79 and are in the Studio plan (kept outside the repo); each is taken off
here when it's built. Already built in Studio's Scene (hidden from releases until Studio is ready): seated knitting,
furniture styles, the dining set, rooms with soft shadows, using furniture, Sims lying on one side in bed, and posing
pets.

- **Built in Studio's Scene since:** the playful cuddle in bed ("Play in bed", 0.38, laid over relaxing in bed);
  children and toddlers together (0.36-0.37, each skeleton's own scale); babies, and carrying them (0.96); Sims with pets (0.37: praise, scold,
  play and more); pet faces in those interactions (0.82); knitting needles, a bowl and spoon in the hands of Sims
  using furniture (0.91); hands placed on furniture where the game holds them (0.93); a posed pet's own expressions (0.94); holding pets (0.97); picking pets up and putting them down (0.98). They come to the classic Photo studio with stage 2.- **Part 5 review, left for the Part 7 decision:** the Studio-off Photo studio snaps both Sims to their stance when
  another interaction is chosen while one plays, and a fade cancelled within 233 ms (Stop then Swap roles) leaves
  them half-blended. No player sees it since 7.83; fixed if the owner keeps it in Part 7, gone if it's retired.
- **Part 5 review, small:** Play again in the bigger view restarts a running face animation from its start. Studio's
  "Stand them up to dance" message stays up after the Sim is stood up (errors stay until closed). Standing a seated
  Sim up inside the chair is in Studio's Known issues.

## Waiting on game research

- **Open for Business takings and pets' learned commands in Live** (7.56 audit): which person data or simulator
  globals hold them while playing isn't known yet; read the game's ObjectScripts.package first, then check in game.
- **An index type other than 1 or 2** (G8 follow-up, side finding): the decompile suggests the game reads such
  entries from no memory at all and crashes, but Ghidra's view of that spot is unreliable. The check says "may
  crash"; a debugger check in the game would settle it.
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

## Chosen by the owner (12 Dec 2026, Part 9; released in 7.84)

From the Part 6 research (notes G1-G6) and Part 8. Proof: `tools/expected/part9-owner-choices.txt`.
- **The aspiration meter from the save** (person data 160): "Aspiration level: Gold (at the last save)" on the Sim's
  page and an "Aspiration: ..." line per Sim on the household page, in Live's own words and thresholds (`aspWord`).
- **Permanent platinum** (person data 84, value 0x2, not 0x4 as first written: the game's flag 2 counts from 1, and
  0x4 is part of a vampire's 0xC; see the README): "Permanent platinum" beside the Lifetime Want, and a Permanent
  platinum view and filter. No Sim in the Legacy copies has it yet: an in-game check (fulfil a lifetime want in the
  Legacy copy, save, and look for 0x2) would confirm it.
- **Age in Sim days** (person data 92 with the countdown and the bar): "52 Sim days old" on the Sim's page and an Age
  in days column, off at first. Left out where person data 92 isn't the game's own sum for the stage (many premade
  Sims) or the countdown is out of range.
- **Amounts and categories in want names** (moved from "Waiting on game research"): "Buy $category at least $$int"
  holds a value such as 10045 that isn't known to be money, so the owner chose to leave such numbers out ("Buy something pricey");
  real money wants keep "§N" ("Earn §5,000").

## Game stability check: later, each only with the owner's yes

The design is in `docs/STABILITY_PROPOSAL.md` (mock-ups in `docs/stability-proposal/`); the research with every
source is `stability-research.md` in the plan chat's shared notes folder.
Object error logs, the Legacy Collection's crash dumps and memory in use while playing were built on 12 Dec 2026
(not released yet; their What's new lines are above).
- Object error logs: explain them once a real one has been seen (only their first lines are shown now).

## Parked by the owner

- **Story Progression (LazyDuchess) and Visit Other Sims (Chris Hatch) by their contents** (parked 12 Dec 2026: the
  owner has neither). Story Progression is only shared on LazyDuchess' Discord, and Visit Other Sims' home
  (BackAlleySims) has gone, leaving only other people's uploads, which the download rule doesn't allow. With either
  one's files, reading them once adds them to `knownmods.py` like Sim Shadow Fix.
- **Import more spreadsheet kinds** (from the 7.56 audit; parked 12 Dec 2026: the owner uses neither): SimPE's
  exported Sims file and Pleasant Sims' Extended sheet. Each would need a sample file to test with.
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
| Game stability fixing graphics memory or the 4 GB flag itself | The owner chose plain instructions (12 Dec 2026). It would write game files, can't be tested here (no Ultimate Collection copy; Legacy already has the flag) and the graphics part means changing Graphics Rules Maker's settings. See `docs/STABILITY_FIX_PROPOSAL.md` |
| I-SV1: keep the compressed page | 11 ms, and only when a window opens |
| I-SV2: swap the page cache in one step | Already done |
| I-SV3: cache the neighbourhood list's reads | The slow part is already cached; the rest is a few folder listings |
| I-SV6: tidy the old-copies work folder | Already done |
| I-SV7: one claim helper for background jobs | Every job is already claimed safely under a lock, and the rules differ |
| I-EX2: check the admin helper's checksum | A check by the same writable code protects nothing; Windows' permission prompt is the real gate |
| I-GH2: warn about an unpatched disc copy | Needs an unchecked table of patch versions, where a wrong entry would warn falsely |
| I-FE2: the 2,000-entry limit | Needs 2,000 separate clicks; not reachable in practice |
| I-PG2: neighbourhood name in Undo | Undo already names the neighbourhood when it matters (after a switch) |
| Studio: rave moves fixed by the seed with several dancers (1.06 review) | Who's near is read where the others are at that moment, as the game reads it, so it depends on when each clip arrives. Nothing replays a dance from its seed (each dance gets a new one), and fixing it would mean holding the quicker dancers back or reading where the others were a move ago |
