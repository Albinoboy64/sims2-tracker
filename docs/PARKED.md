# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

Last checked: 6 December 2026, at 7.80.

## What's new, ready for the next release

Lines for `WHATS_NEW` in `index.html` at the next release (the owner decides when). Take each off when it's used.
Everything waiting here and in the other ready lists went out in 7.84 and 7.85 (12 Dec 2026).

- "The Downloads check knows Sim Shadow Fix, Abduction Reaction Fix and Visible Hood FX's shaders by what's inside
  them, even renamed, and says which version you have. It tells you when two versions of one fix are in, since only
  one can work." (known fixes)
- "A fix made for the other edition is pointed out: Sim Shadow Fix or Visible Hood FX on the Legacy Collection in
  Downloads, and Object Limit Fix and other Ultimate Collection add-ons next to a Legacy Collection game." (known fixes)
- "Game mods names the add-ons it knows next to the game, such as Object Limit Fix and Visible Hood FX, and says when
  TS2 Extender already does one's job. Recommended fixes shows the ones you have as found, including Body Shop
  Installer and the fixes in Downloads after a Downloads check." (known fixes)
- "Make for the game makes new colours of the game's make-up, eyebrows, beards and stubble for Create-a-Sim, shown on
  a face as you change them." (Studio, stage 2)
- "Make for the game makes new eye colours, which children can inherit. Undo names the Sims who carry one before
  it's taken out." (Studio, stage 2)
- "Game stability now reads the Legacy Collection's crash dumps, which it writes instead of crash reports." (game stability)
- "While the game is open, Game stability shows how much memory it's using and warns when it's close to the limit." (game stability)
- "Object error logs (written when cheats are on) are listed in Game stability." (game stability)

## At the end, once everything else is done (owner, 12 Dec 2026)

The owner asked for all of these to be done last, in this order, after the work in hand (the asset editor's stage 2 and the custom
skins and darker skin tones asked for after 7.84). The video editor, Make for the game, the stability check and the
known mods list were built after the 3D plan's Part 9 audit, so they haven't had its checks.

1. **The plan's checks on the newer parts.** Damaged-file tests for everything that reads the player's own files (the
   video editor's videos, pictures and music; Make for the game's pictures, paintings and packages from Mod The
   Sims); fingerprints of what Make for the game and the video editor write, so a change to an output shows; and
   the word and layout check (sentence case, tooltips of 12 words or fewer, tours, progress on anything slow).
2. **Studio-made files known everywhere.** The crash explanation lists a Studio-made file as a new file in Downloads
   (`stability.py` doesn't read Studio's made-items record): it should say it was made in Studio and offer its
   Undo. The Downloads check's clash and load-order lines should name them the same way.
3. **One list of everything the app changed in the game:** Studio's made-items list with the tracker's own changes
   (mod installs, Set aside, Load last renames, the Live link and Extender), each with its Undo. Owner's yes on the
   look first.
4. **A warning before adding more when the game is near its memory limit,** from the stability check's estimate, in
   Make for the game and the mod installer. Owner's yes on the look first.
5. **The Live link in Studio:** Scene opening on the household being played, the lot lit for the game's hour and
   Seasons weather, and each Sim's Energy for the game's tired dance face (under "3D plan A" above). Owner's yes on
   the look first.
6. **Photo matching uses everything the app knows about:** make-up, brows, beards, glasses and jewellery from
   Downloads and Make for the game as well as the game's own (today `photo_makeup` and `photo_accessories` read
   fixed tables of the game's items); then custom skins and eye colours as they're made.
7. **A better hairstyle pick for photo Sims** (not reshaping, which lost the blind round): first a known-answer
   test from game portraits whose hairstyle the save records (right one first, and in the top five), then the pick
   improved against it. The same test for the closest clothes.
8. **A standing rule for the asset editor:** every new kind it makes is offered to photo matching in the same
   change, or listed here with the reason.
9. **Add to my video in the tracker:** the Photo studio and Animation views, as Scene has it.
10. **Skin marks from the photo** (owner, 12 Dec 2026): moles, scars, freckles and birthmarks found on a photo Sim's
    face and copied onto their 3D face in Studio, each in its place on the face (a mark at the photo's spot, carried
    to the face texture), with its own size and colour. For the game they'd go in through Make for the game as a
    face overlay (custom make-up or a custom skin; which one the game draws reliably at every age is tested in the
    Legacy game first). Each mark can be turned off. Measured on labelled photos so a shadow, spot of light or
    blemish isn't taken for a mark; the face's likeness score must stay as good. Needs a labelled photo set (a
    download, with the owner's yes).
11. **Last of all, the whole app tied together and the interface overhauled round it** (owner, 12 Dec 2026). Once 1-10
    are done: every part's benefits usable everywhere they make sense, in the code (one shared way to do each
    thing, not two) and in the interface (one layout across the tracker and Studio, built round everything they now
    do, each feature reachable from wherever it's useful). Done the way Parts 7 and 8 were: what's there now and
    what players do, a proposed layout shown to the owner before anything is built, then built with every function
    still reachable, tours, page checks and README updated, and a full audit and regression run to close it.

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
- **Skin tone from the game's colours for darker skin, body shape from full-length photos, custom skins from test
  skins:** approved downloads, not reached in plan B's first pass. The owner asked (12 Dec 2026) for custom skins and darker
  skin tones to come next, after 7.84. Each needs its labelled set (darker-skinned
  portraits with known tones, full-length photos labelled thin, average, heavy and fit, one or two test skins from
  Mod The Sims), saved in its own folder with hashes and licence.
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
