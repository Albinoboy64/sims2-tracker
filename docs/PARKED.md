# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. What was tried in the game, and the finished plans, are in [HISTORY.md](HISTORY.md); what's switched off is in
[OUTSTANDING.md](OUTSTANDING.md). Last gone through from top to bottom: 1 January 2027, after 9.14. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

## What's new, ready for the next release

Lines for `WHATS_NEW` in `page/whats_new.js` at the next release (the owner decides when). Take each off when it's used.
Everything before these went out in 9.11 to 9.15 (2 Jan 2027).

- Photo Sims is now Sim maker, with two more ways to start: New Sim…, with no photo, and Copy a Sim….
- New Sim: choose their sex and age, start from the plain face, one of the game's faces or a random one, then change anything about them.
- Copy a Sim (also under ⋯ on a Sim's page): a new Sim with their face, skin, eyes, hair, make-up, glasses, jewellery and clothes, for you to change. The Sim you copy stays as they are.
- Clothes for: choose what a Sim you've made wears every day and for formal wear, pyjamas, underwear, swimwear, athletic wear and outerwear.
- Wider sliders: tick it to move each face slider as far as it still looks right, up to twice as far. It's off to start with, and in Scene's Face too.
- Mended: Sims made from a photo had far too strong a face in the game from a distance. Put them in the game again to mend ones already there.
- Mended: a face slider for the ears that did nothing in the game isn't shown any more.
- Mended: some Sims made from a photo wore a hat or earmuffs nobody had chosen. Put them in the game again to mend ones already there.
- Mended: 3D faces showed every teenage girl with dark brown eyes, plain brows and no make-up.
- Going back to 9.15 or older: Sims with a slider set wider aren't listed there, and scenes where one is used in Face can't be opened. Nothing is lost: both are back on 9.16. But saving a made Sim there drops their clothes for other occasions.

## Old glasses 3D faces doesn't draw (2 Jan 2027)

About a dozen of Maxis's own dead elders (Cornelia, Victor and Gunther Goth, Simon Crumplebottom, Mary Melons, Contessa Capp) have glasses from before the packs: the shape is named
`0x<id>_age4_10` and names one of the game's own materials, where newer ones are `!age4_10` with a material of the Sim's own. `face3d.stored_pieces` reads only the newer
kind, so 3D faces shows them without. Copy a Sim says they couldn't be copied (`copy_sim.unread_pieces`).

## A tracker refused inside the game's folder (1437, 28 Dec 2026)

A new copy put in the game's own folder is refused, and says so, but the launcher has already made an empty `data` folder beside it by then. Harmless
and not mended: the launcher only changes when it has to.

## Photo Sims in the game: what's left (24 and 25 Dec 2026)

A chosen bottom, a made hair colour and accents in made items' names are on since the release after 8.66 (owner, 25 Dec; tested on the Legacy
copy, below). Still to do:

- **Copying a Sim, left out:** an alien's, vampire's or witch's skin and eyes (a saved Sim has never been tried with one of those tones), two kinds of facial hair together, toddlers, and the hair colour
  an elder had before they went grey (a copy made younger with a cheat comes out blond; nobody gets younger in ordinary play).
- **Hairstyles the game lists only as its own Sims' copies** (24 of them, named `casie_...`, such as the long plain one): a copied Sim keeps theirs, but Studio's lists don't offer them to anyone else.
- **Pictures of hairstyles** in the same lists: tops, bottoms and full outfits have them (819), hair doesn't yet.
- **Their jewellery with other outfits** (656): it goes in with their everyday outfit and one chosen for another kind of wear only (1096). Glasses and jewellery are on since the release after 8.72.
- **Caesar bald and the others the game names oddly** (1006): Studio draws them on a photo Sim, but Put in the game doesn't write them, so they wear
  another and the window says so. Letting them in newly reaches the game: the owner's yes and a sitting first.
- Not built from the bottoms report: Faces and Babies (O4), other kinds of wear (O5).
- **Letters not tried in the game's text:** £ (goes in as GBP), ð and þ, capital Ï and Ŕ, Ÿ and ÿ, Romanian and Greek ones, and accents in a skin tone's
  name, which stays plain. Ukrainian і, ї, є and ґ go in as the nearest letters that show (950). `GAME_LETTERS` in `studio/plaintext.py` is what's let through, and `cc_check.shown_text` refuses the rest.

## Not seen in the game yet

Each of these is on, and what was seen is in [HISTORY.md](HISTORY.md). They need watching once, in any sitting.

- **Make-up from Open for Business on a photo Sim** (2428, 2 Jan 2027): five lipsticks and seven eyeshadows, and the base game's silver glitter eyeshadow, couldn't go in until then. They do now, as the checker wants them; none has been seen on a Sim in the game yet.
- **Hair from a photo:** tried on one graphics card (an RTX 4070) and on the processor; how little memory a card can have isn't known. Photos it has never seen are still to be tried. On some
  short cuts the hair crosses the very top edge of the ear, and a Sim whose ears are at the far end of the ears-out slider may still show them through close hair.
- **Hairstyles made to a photo:** a real birthday (Create-a-Sim's age change is right), and one made from a turned photo.
- **Made skin tones:** a baby born in the game who inherits one, and undoing a tone while a Sim in the family wears it.
- **Photo Sims:** clothes from Body Shop (1156), their own hairstyle at another age or their bottom when made again (1092, 1213 to 1219), glasses changed at a mirror in play, plastic surgery or dyeing
  at a mirror with their own facial hair, and Undo of that hair once they're in a family.
- **Made colours:** make-up squares other than eyeshadow's and lipstick's, an outfit from Downloads with a colour for each garment, and the two hats whose hat and hair share picture space
  (`tfhairhatcapup`, `afhairhattourguide` without a style of its own).
- **Beds:** one damaged by fire, and two Sims asleep in a double after a reload. Wardrobe: a child using one. Undo with a wardrobe or chest standing on a lot.
- **Made furniture:** the desk and the long table in use, and the refund for a made table sold on a family's own lot (on an empty one it says §0).
- **Lots:** the inside of a house with gables, the black glass stairs, porch steps taken away and built again on a finished lot, a made wall or floor on a lot after it's been undone, and
  installing a lot's Sims2Pack that holds one. The shutters of a copied window haven't been looked at from outside.
- **Houses refused until one has been tried** (1253, 1291, 1452): a big house on a foundation, and any house whose wall pictures don't fit at 8 pixels a tile except four storeys with no more wall
  than the one tried (`lotmodel.layout`): three storeys, two storeys of many small rooms, four larger ones, and four with upright roof ends. One of each on the Legacy copy would settle it.
- **Readings from the save:** a business's takings after real sales, a pet that ran away, a pet's habit on the bad side, and permanent platinum (no Sim in the copies has it).

## Lot maker: not built

- **Foundations** of other heights, steps one tile wide, and decks on posts.
- **Trace walls follows tile edges only:** a plan's wall between two edges goes to the nearer one, so a room can come out a tile smaller or bigger than drawn. Furniture drawn in the walls' own
  colour and thickness may still give stray walls, which Erase takes away.
- **Bin pictures of upper storeys** (r58): a lot with an upstairs could have two plans for each storey above; the card shows only the roofed one, so nothing is missed. The game draws its own once the
  lot is built on and saved.
- **Made beds, and things from a lot's own code:** a lot's things are copied from the game's shipped lots by their object, and a bed is several. One two-tile paw door (EP4 lot 6) is held back,
  as a leftover record there belongs to an object no package defines.
- **Pictures in the Things list:** stairs built step by step show one of their parts.
- **Things aren't held to every building rule** (levelling, some checker gaps).

## Phase 6: walls, floors and paintings (16 Dec 2026)

- **Photo matching:** walls, floors and paintings belong to a home, not a Sim, so photo Sims have nothing to match
  them to (as with furniture colours).
- **Paintings left out of photos:** of the game's 41 recolourable paintings, 13 don't take a photo well: the five
  masks, two fish reliefs, the growth chart and China mask (shaped, their pictures cut into pieces), the table photo
  collection, the hanging sign (a picture on each side), the shadow box and the neon flamingo (its glow changes
  with the light). A photo would need a new object of its own for these.

## Sharing from Studio: later (phase 4.3, 13 Dec 2026)

- **Made items from before 7.92** have no recipe kept, so they can't be shared: make them again to share them.
- **A music video on its own** isn't offered for sharing (its song and source video are often someone else's); it
  goes in Export all, and in a shared video project as its clip.
- **The made-items record from Export all** is kept on the other PC for reference (`studio\imported`), not merged:
  that PC's own game folders differ, so its items are made again there from the recipes instead.
- **A neighbourhood Sim in a shared scene** is kept by its ID and shown only in a neighbourhood that has it (the
  same premade one); otherwise it's left out. A stand-in look carried in the file was in the mock-up, and could be
  added if the owner wants it.

## Built 22 Dec 2026, waiting for something from the owner

- **Signed updates** (`signing.py`, `tools/signkey.py`): off until there's a key (`signing.PUBLIC_KEYS` is empty, so the updater works
  as before). The owner's answer on 23 Dec 2026: still later; ask again after the master plan's later stages. Their part when it's time: say yes to making the key and pick where the spare copy goes (a USB stick, not this PC). Then
  `py tools\signkey.py make <that folder>`, the public key into `PUBLIC_KEYS`, a What's new line, and README's words on updates.
  From then on release.py signs each release and stops before the push if it can't. The first signed version still reaches players
  through the unsigned updater; every one after it is checked. If both copies of the key are lost, players must fetch the next version by hand.

## Left from the audit of 8.47 (as checked after 8.50)

- **The second check on made packages (31):** it still shares the writer's code. `tests/test_gamebytes.py` holds what they share against the game's own files: lot and
  object records and the distance model's mesh node, and since 8.61 made tables' records and shapes, face models and hairstyles' models too.
- **What changed, in several places (36):** the Play log and History tabs are the Timeline now. Since you last played, the green dots, the
  after-save message, Tracker's changes and What's new are still separate, by the owner's choice of plan.
- **Undo (52):** 200 steps in every Studio tool, but what each keeps when it closes still differs.
- **Players' own Python (58):** an update never renews it. A copy with too old a Python refuses the update and says so in Settings.
  Worked out on 25 Dec 2026, not built: the tracker runs from `runtime\`, so it can't replace that folder itself, but the launcher can.
  The release's file list would name the runtime's files too; when any differ, the updater puts a whole checked copy in `runtime.new\` and
  starts it once to see that it works. The launcher swaps the two folders before it starts the tracker, keeps the old one as
  `runtime.previous\`, and puts it back together with the old `app\` if the new version doesn't start. It takes two releases: the first
  brings a launcher that knows how, the next can bring a Python. A launcher from before ignores the new folder and carries on as now.
- **GitHub's private security reports** stay switched off (owner, 23 Dec 2026): `SECURITY.md` points to the issues page.
- **Trial versions (56):** built for the release after 8.50. Each goes out as a GitHub pre-release and to everyone only when the owner says so
  (`tools\release.py --everyone vX`).
- **The look** (plan 279 to 287): built from the seven pictures the owner chose on 28 Dec 2026 (`page/look.css`, and the short-window rules in
  `studio/web/studio.css`). Left as they were, since no picture showed them: the ⠿, ▲▼ and ⤢ marks, the Live banner above the table, and side panels
  at 500 px.

## Safety: for the owner to decide (18 Dec 2026)

Each is a change in how the tracker works, so none is made. Signed updates are above.

- **A key for the page's own requests** (52). Any program on the PC, or another Windows account, can use the tracker's address. A random key in the page, wanted on `/api/`, would stop that; it touches
  every request the page makes.
- **TS2 Extender pinned** (53). The tracker takes the author's latest release, checked with GitHub's digest. Accepting only versions that have been tried means a tracker release for each Extender one.
- **Low:** the updater holds a whole release zip in memory (twice at most, 300 MB cap).

## Interface changes (owner chose "all as recommended", 21 Dec 2026)

The 52 items of the four interface reviews (`docs/interface-choices/interface-changes-21-dec.html`) are all built. What was left out:

Left from batch G (items 33-35, 37, 47-49): pictures on Start from's cards are only for hair and clothes (the
game's own textures; make-up, glasses, furniture and the rest would each need a small picture made from their
parts), and Hold to compare is only for hair, clothes and furniture (the kinds whose parts can all be kept as the
game's). Opening on an item's own colour uses its picture's average colour, also hair and clothes only; other kinds
open on the last colour used, as before.

Left from batch I (items 30, 36, 50): Scene still opens behind the video editor, as Scene draws the editor's Scene
clips and music videos are made from its Sims; it opens after the editor and says nothing over it. Several selected
clips can be removed together, but moved only one at a time. A music video still copies the whole song (trim it in
Videos), and one started before this keeps no scene.

Left from batch J (items 51, 52): the small faces on a Sim's page and in Babies still only turn (they're a
preview: a double-click opens the full view with every key), and Scene's arrow keys nudge what's selected, as
item 45 chose, so they turn the view only with nothing selected. The map is flat, so its arrows move it.

Left from batch H (items 39-43): things in the Lot maker are still listed by the names its own lots give them, not
by the game's Buy mode names and groups. That needs a new reader of the game's catalogue text for each object, and a
new reader of game files needs the reader checks on the owner's PC (`tools/reader_regress.py`, `reader_fuzz.py`)
first. The wall and floor picker uses the groups the game files each covering under (paint, wallpaper, brick,
carpet, tile and so on).

Not in the list and still waiting for a choice: in the music video maker the same dancer can be cast twice (telling
performers apart needs look-matching and tuning).

## Small tidy-ups

The list from the Phase 7 audit (20 Dec 2026) was mended on 26 Dec 2026 (`tests/test_small_faults.py`). What's left of it is left as it is:

- **Kept with the window, not the tracker's data** (audit of 8.47, item 39): the Lot maker's floor plan pictures (IndexedDB), so on
  another port they're missing until the tracker is back on the first one.
- **The download's size** (item 64): left as it is (owner, 23 Dec 2026).
- **The table** (item 43), measured on the megahood (993 Sims): a search redraws it in about 45 ms, and 200 ms with everyone listed
  (260 ms with every column on). Fine as it is; since then it can also be sorted as one list.
- **Studio makers:** the checker's world is built before the save locks; far offsets in a saved Sim are flattened when it has no LOD15 head
  (changing that would change what reaches the game).
- **Copied dances:** someone who holds one squat or lean from start to end may still be sat (1031; Sits or stands in the preview puts it right since the release after 8.91), and someone on a high stool or a deep seat all through may stand:
  seen from another height they're the same shape (the names are in `studio/tests/sitting_known.json`).
  In the Lindy hop clip the dancer crouches at 2 s (1032): she's hidden behind someone in the crowd from 0.9 to 3 s, so there's nothing to copy.
  A video read twice doesn't come out quite the same (4 frames under the floor, then 7), which is what 669 was: the feet are the same
  with faces on or off, on one reading. Never through the floor clears them.
- **How long a dancer is followed for** (from 1115): a pair who are both there all through a video can be listed as followed for less than half of it, as they're lost and picked up
  as someone new when they cross or turn away. The list says "followed for" since the release after 8.80; following them better is work on the copying itself, with a sitting.

## Waiting on a later turn (3D plan A: dances)

- **Sims-style heads still slower than the game's** (1.06, STAGE_LEDGER): with the pace at 0.5 (on, the owner's
  choice) a copied head turns at 106 degrees a second against the game's 154. The rest comes from the matched game
  moves, which keep their own timing; speeding those up would play the game's moves faster than the game does, so
  it's left.
- **Quick sits** (650): from 0.8 s since 28 Dec 2026, on made-up bodies. A real clip of one would settle it; shorter still reads dancers as sitting.
- **Part 3A items not reached in plan A's turn** (each needs a full Vroom Vroom remake, a new song or new clips):
  game moves stretched to land on the beat, dancers crossing in a
  shot, the people search's 1 in 6, the dark shot at 1:48, Sims drawn 3% short, the held-out song, and 1.02's
  facing carry on a full remake (peak speeds: above). Copy from video's hard cases (a limb pointing at the camera, people half out of
  the picture, fast spins, walking away) need clips: a close-up dancer filmed from behind wasn't found on
  Wikimedia Commons in a first search.
- **Tried, not adopted: the closest match for questions left unanswered** (music videos). A button gave each
  performer still asked about to the closest person in that shot. On Vroom Vroom's 143 questions (labels from the
  hand-checked 0.84 make), the performer wasn't in the shot for 94; where they were (49) the closest was right 36
  times. So it would put the right person in 36 of 143 and a wrong one in 107: leaving them out stays the rule.
  Worth trying again only with a test for "not here" that beats the present cal.lo bar.
- **The rave's electric sphere and the fire dance's sticks:** the clips play, but Studio has no sphere object and
  draws no sticks or flames, so a fire dancer's hands hold nothing.
- **Tired dancing without the game running:** since phase 3.3 a Sim whose Energy is under 25 in the Live link looks
  tired in rave and couples dances. With the game closed there's no Energy reading, so nobody looks tired; Scene
  has no Energy setting of its own.

## Waiting on the owner or a later turn (3D plan B)

- **Hair made to the photo in Scene (D3): tried, not adopted.** The owner's blind round (12 Dec 2026,
  58 answers) came out 27 to 28 with 3 can't tell: no difference, and the owner said the pairs all looked the same.
  Taken out in 8.89 (E40; last in commit dc1a509). The owner also found some of the closest hairstyles picked for a photo "not that accurate", so a
  better hairstyle pick (not bending the shape) is the thing to work on if hair is looked at again.
- **Skin tone for darker skin: measured on real photos, reader kept.** On 13 Dec 2026, 130 photos of the 19 people in
  Google's Monk Skin Tone Examples (research use only, deleted afterwards) were read as the photo dialog reads a photo.
  The game tone picked matched the person's tone band (Monk 1-3, 4-5, 6-7, 8-10 as tones 1-4) in 41% of well-lit
  photos facing the camera, and was within one tone in 72%; tone cut-offs fitted on half the people did no better on
  the other half (STAGE_LEDGER). The photos' light moves the skin's colour further than one tone's step, and 19 people
  are too few to learn a better rule from. One fix came of it: a custom skin darker than the game's darkest (the
  Ebony test skin) was suggested 20 times, 19 of them in dim photos, 12 for lighter skin, so a custom skin is now
  suggested only when the face reads at L* 30 or lighter (`CUSTOM_SKIN_MIN_L`; no well-lit face read darker): once in
  the 130, for very dark skin in good light. A real custom skin was tried the same day (Mod The Sims "Imperfection Part
  Two" by SleepyTabby, Ebony, on a scratch copy): found at once, drawn with its own face and body textures, and listed
  by its file name, as its own name was only "Light".
- **Body shape from full-length photos: measured on outlines, not built.** Amazon's BodyM (CC BY-NC 4.0; 487 people's
  front and side outlines with height and weight, deleted afterwards) showed a front outline's area for its height
  follows the body mass index closely (correlation 0.85). Set on half the people to say "heavy" at an index of 30 or
  more, it found 18 of the 28 heavy people in the other half and wrongly said it of 8, all of them overweight, none of
  normal weight (STAGE_LEDGER). Not built: the outlines are of people standing in tight clothes, arms out, and nothing
  labelled is at hand to show how everyday full-length photos in ordinary clothes do. Body stays a menu the player
  sets; a suggestion of Fat would need such photos first. Fit can't be told from an outline at all.
- **Skin marks (phase 2): measured, not adopted, button hidden.** On a labelled set of 43 close-up face photos
  (Roboflow "acne-test-data-v2", CC BY 4.0, deleted afterwards) the finder found 16% of real marks with about 71 false
  ones in five photos, against 80% and one asked for; stricter settings brought the false ones to about one in five
  photos only by finding 3% (STAGE_LEDGER). Most false ones are the nose's and cheeks' shading taken for scars and
  birthmarks. The owner chose (13 Dec 2026) to hide Find skin marks (`PHOTO_MARKS_FIND` off) until a better finder is
  measured; marks already saved with a photo Sim are still drawn and listed. A better finder would need a learned
  model rather than thresholds, and a labelled set of whole-face portraits: a small learned finder (Hugging Face
  "skin-problem-detection-demo", CC BY 4.0, 9.8 MB) was tried on 13 Dec 2026 and runs in the page, but on the Roboflow
  "Facial condition detection" set (186 photos, 115 moles) it found at best 27% of moles at one false mark in five
  photos, and none of the small ones by its mole class (STAGE_LEDGER), so it isn't used. A finder trained on whole
  faces with small moles labelled would be needed; none was found to download. Into the game also waits for the owner's
  face overlay test on the Legacy copy (phase 1).
- **Photos from other angles, still to try:** an extra face-on photo that is smiling or dim didn't help on real
  photos (FEI, STAGE_LEDGER), while turned ones did. Since 28 Dec 2026 such a photo is left out of the face (`leftOut`), and
  its card says so. Making them count for less was taken out in 8.89 (E40; last in commit dc1a509).
- **Light colour from the photo (13 Dec 2026):** taking the light's colour from the skin's shine was measured on 367
  Monk photos and left off: it made well-lit photos less steady (STAGE_LEDGER; taken out in 8.89, E40). A warm-lit light face can still read
  a tone too dark. Since Phase 4b (15 Dec 2026) the best-lit of several photos leads the colours, and a clicked white
  or grey evens the hair and eyes. Still open: the skin under a clicked white (evening it too made tones worse on the
  drawn exam) and the game's tones drawn lit like the photo (built, left off and taken out in 8.89, E40: it moved 9 of 367 Monk
  photos and nothing on the held-back half, as it needs the whites of the eyes to know the light). Real photos with a
  grey card in them, labelled for skin tone, would settle both (STAGE_LEDGER, Phase 4b group 1).
- **Earrings in the photo** (P5, 30 Dec 2026): hanging ones have no close match in the game (none in plain gold or silver, none for men), so they're only offered. A black stone gets a clear one, as the
  game has no black. The window never says there are no earrings: hidden ears often read as bare. About one in five is missed, mostly in dark photos or among curls.
- **A solid beard in the photo's outline in the game** (P9, 30 Dec 2026, `SOLID_IN_GAME`, off): doesn't work as built (Legacy sitting, 31 Dec 2026). The game keeps the saved Sim's shape only in the Sim Bin's
  stored picture: the Sim Bin's own preview, Create-a-Sim and play all draw the game's standard full beard, as it finds the mesh again from the item worn. Nothing breaks, and it turned grey at a birthday. The
  shape would need an item of its own in Downloads with its own mesh, as made hairstyles have: a new kind for the checker, with its own sitting. The owner chose to leave it off for good (31 Dec 2026), so they go in with it painted on the face.
  Not with hair in a colour of its own, as above. The game's longer beard (`amfacebeardlong`) isn't used: no catalogue entry in any pack lists it, and the full one stretches as far.
- **Facial hair that stands out from the face** (P2): short beards and moustaches are painted flat. Making them in 3D from the photo was tried (P6) and wasn't worth it.
- **Facial hair by its outline (Phase 4b item 10, 15 Dec 2026; done another way in P2):** measured on drawn men and not adopted. It found more
  light stubble, which the colour suggestion leaves out on purpose so clean-shaven men stay bare, and chose the
  style worse when there was facial hair (38 of 48 against 46). Labelled real photos of stubble would be needed to
  try it again (STAGE_LEDGER).
- **Face shape beyond the sliders (Phase 4b group 2b, 15 Dec 2026):** built and measured, not adopted. After the
  slider rounds, what the drawn face still misses at each face point is made into a small shape on top (smoothed over
  the face's texture, at most 4 mm a point, laid on every life stage by texture place, babies plain, younger stages
  scaled as the game scales sliders) and adjusted a few rounds, keeping the round whose drawn face came closest. On
  the nine tuning portraits it helped a little (SFace 0.169 to 0.176, FaceNet 0.139 to 0.148, short of F4's 0.01); on
  the ten held-back ones it didn't (SFace 0.142 to 0.145, FaceNet 0.155 to 0.151, FaceNet's identity margin 0.112 to
  0.103). So it was left off, and taken out in 8.89 (E40; last in commit dc1a509). The face points can't show the shape the sliders miss;
  nor, measured since, did a 3D face model read from the photo (below). A photo Sim still holding an `xs` or `hshape`
  from then opens as before, without it.
- **3D face model from one photo (Phase 4b group 2b, 15 Dec 2026):** FaceVerse_v4 measured privately (in its own
  downloads folder, deleted after), not adopted: in place of the photo's face points it was clearly worse (held-back
  SFace 0.142 to 0.125, FaceNet 0.155 to 0.110); its depth alone was no worse on average but the halves disagreed and
  fewer than 7 of 10 portraits were no worse. HRN not run (Linux and CUDA only; Basel Face Model). Numbers in
  STAGE_LEDGER. Bench hook `pointsFor` kept for any later face model.
- **Likeness round 7, brows only (27 Dec 2026):** 30 pairs: Combed won
  23 to 7 (second go; the first was about the browline). `PHOTO_BROW_PICK` is off for good, for the release after 8.87. Round 6 turned down sliders past the menu range, so the photo
  limit stays 1 (STAGE_LEDGER).
- **Hairstyle from several photos (13 Dec 2026):** turned photos are now laid on hairstyles turned the same way
  (bench only). Searching a face-on and a turned picture together found the style no more often than face on alone
  (STAGE_LEDGER), so the photo window still searches one photo. Each photo Sim keeps the outline of the hair seen in
  each photo (`look` in the photo Sim); hairstyles made to a photo (Phase 4b group 4) use the face-on and turned ones.
- **Custom glasses and jewellery from Downloads:** the glasses and jewellery menus come from a table made once from
  the game's own items (`tools/make_accessory_table.py`: each item's mesh, mask and materials). A Downloads item has
  no row there, and finding its parts means reading its own records, which can't be tried without real custom
  content on this PC. (P3, 30 Dec 2026: colours made in Make for the game are offered, as they keep the game's mesh.)
- **Glasses in the photo's shape in the game** (P8, 30 Dec 2026, `LENS_IN_GAME`, off): doesn't work as built, for the same reason as the solid beard above (Legacy sitting, 31 Dec 2026): the game draws its own
  frame. It would need a made item with its own mesh too, and the owner chose to leave it off for good (31 Dec 2026), so they go in with the game's own shape, and the window says so.
- **Frames that can't be made in the photo's colour** (P3): the game's thin frames have no catalogue entry of their own, and its thin rims for men and teens
  are a plain colour with no picture. Both would need new rules in the checker. Aviators are never suggested: too few openly licensed photos to set a rule by.
- **Look-alike scores on GameFaces:** left on the old face model (reason in STAGE_LEDGER, "3D plan B"); moving it
  re-ranks every pair and nothing measures whether the new order is better.

## Phase 3.3's light: what wasn't measured (13 Dec 2026)

- **"As in the game" light for the seasons and Overcast:** day and night were matched to Legacy screenshots of the
  Contender lot in summer (8:00, 12:00, 17:00 and 22:00; `GAME_FIT` in `studio/web/scene.js`). Spring, Autumn,
  Winter and Overcast use the game's own tables with day's fit, not checked against the game. Snow and rain speed
  were checked on this PC only (heavy snow adds about half a millisecond a frame; at most 480 drops, half on Light
  quality), not on a slow PC.

## Waiting on a later turn (3D plan C: lots)

- **The grandfather clock** is drawn still: its pendulum is weighted to a joint by number, and nothing found names which node that is (1.05). Doors with two leaves and sliding doors open since 8.47.
- **Things the game moves only while used, and textures that turn or grow:** sprinklers (they're particle effects) and stereos playing need the game's state for each, which a lot's records don't say
  plainly; a material's TfAnimRot and TfAnimScale (the game's stdmatuvanimation set) aren't drawn. Lamps, TVs, computers and fires are done.
- **Things in another thing's slot whose slot can't be named:** since phase 3.5 they stand on their container's slot
  node (research E5). The node is worked out from what saved lots show, not from the container's own SLOT resource;
  where no single node fits and the record has no fresh lot-space place, the thing is left out (on the Legacy lots:
  about one in four, nearly all inside game helpers or with no container record).
- **Lots' hidden things:** a busy lot draws its things up to a triangle budget (LOT_TRIS) and leaves the rest out
  (360 of 750 on 113 Wright Way); which to leave out is first come, not nearest the scene.

## Waiting on downloads

None waiting. The last of this list was built on 12 Dec 2026 (fixes known by their files, fixes for the other
edition, Visible Hood FX); what was left is under "Parked by the owner".

## Photo studio

- **Play again** in the bigger view restarts a running face animation from its start. Studio's "Stand them up to dance" message stays up after the Sim is stood up (errors stay until closed). Standing a
  seated Sim up inside the chair is in Studio's Known issues.

## Waiting on game research

- **A shop's first rank-up and perks** (`shop` in `sims2data.SAVE_READINGS`, r85; off): no save on this PC has a business that has earned any, so there's nothing to compare with the game's panel.
  The business record BNFO isn't read for the same reason. The other readings are on.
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
- **A single neighbourhood's first read has no percentage of its own** (Part 6, item 9): 0.1-2.8 s each on this
  PC's warm disk, longer on a slow disk (the 7.59 friend). A per-file share from `sims2data.load_neighborhood` would
  need the shared save reader changed, so it waits for a proof that Studio's output stays the same.

## Game stability check: later, each only with the owner's yes

The design is in `docs/STABILITY_PROPOSAL.md` (mock-ups in `docs/stability-proposal/`); the research with every
source is `stability-research.md` in the plan chat's shared notes folder.
- Object error logs are explained since 28 Dec 2026 (`objecterrors.py`, from 11 real logs players had posted). Not done: naming the file a Lua
  script came from, as the Downloads check doesn't read scripts (every player's Downloads would be read again once), and a custom object's own
  steps, which are only matched by the object's name. No log from this PC has been seen: all 11 are from other players' 2008 discs.

## Parked by the owner

- **Import more spreadsheet kinds** (from the 7.56 audit; parked 12 Dec 2026: the owner uses neither): SimPE's
  exported Sims file and Pleasant Sims' Extended sheet. Each would need a sample file to test with.
- **I-GF4: corruption fixes and the lot cleaner** (left out on 3 December 2026). If wanted later: install a file the
  owner downloaded, checked against its fingerprint, into Downloads, with Undo. Most of these fixes are on
  moreawesomethanyou.com, which was down when checked.
- **X4: checks on GitHub** (left for now on 3 December 2026). Run the source checks and tests on GitHub on every
  push, and GitHub's CodeQL security scan for the Python code and the page. Releases would still be made on the
  owner's PC.

- **The game's own misspelt Lifetime Wants** (21 Dec 2026): "Become a Supervillian", "Reach Golden Annversary", "Have 50
  of Dream Dates" and "Earn 100 Simolens" are the names in the game's files (`wants.json`), and the tracker keeps them as
  they are. Correcting them where they're read would put a false "Lifetime Want changed" in every such Sim's History,
  and `challenges.py` matches on them. Correct them only where they're shown (table, Sim's page, History, phone view,
  exports). What the 100 in "Earn 100 Simolens" stands for needs checking first.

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

