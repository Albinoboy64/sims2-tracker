# Parked ideas and work left for later

Ideas that aren't being built now, and why. Known problems a player might meet are in the README's
**Known issues** section instead. Last checked: 27 December 2026, after 8.85. When something here is built, take it off this list in the same commit; when an
idea is turned down, move it to "Not doing" with the reason, so it isn't suggested again.

## What's new, ready for the next release

Lines for `WHATS_NEW` in `page/whats_new.js` at the next release (the owner decides when). Take each off when it's used.
Everything up to 9.07 (30 Dec 2026) went out with it.

- New photo Sim: tick "Match the shape, whatever its colour" and the closest clothes are chosen by their shape (sleeves, length, dress or trousers). It uses the picture-matching model Find online has.
- New photo Sim: "In the photo's colours…" under Clothes shows them on your Sim with the top, bottom and shoes each in the photo's colour. Change any of them, then put them in the game; your Sim wears them.
- Photo Sims: once you've picked an eyeshadow, eyeliner or blush, its button under In the game makes it again in the photo's colour, as Lipstick in the photo's colour does.
- New photo Sim: when the photo shows glasses, ticking Glasses and jewellery now picks the game's pair nearest theirs (rimless, thick, thin or round, and sunglasses by shape), not the same plain pair for everyone.
- Photo Sims: "Glasses in the photo's colour…" makes their pair in the frame's own colour, which they then wear in Studio. New colours of glasses and jewellery you've made are in the menus too.
- New photo Sim: a man's facial hair is painted on your Sim as in the photo, in its own shape, thickness and colour, and can be changed under Colours. Fewer clean-shaven men are given stubble they don't have.
- New photo Sim: a beard well below the chin becomes a Solid beard, the game's own full one in the photo's outline. Choose it under Facial hair, and drag the outline on the photo or use the sliders. Where only the outline shows a beard, a button offers one.
- New photo Sim: earrings in the photo are picked with Glasses and jewellery: studs and hoops, in gold, silver or the nearest stone. Hanging ones are offered, not put on.
- Photo Sims: "Shape the glasses to the photo" gives their pair the photo's lenses. The outline is drawn on the photo, to drag into place or change with sliders.
- Photo Sims have a Necklace menu: the game's own chains, chokers, beads and pendants.
- Studio draws chandelier, fan and shell earrings with their holes, not as solid plates.
- Photo Sims: the window says so when a man's facial hair is left off because he goes into the game as a teen or a child.
- Studio: clothes you've made are listed by the name you gave them, and Make for the game no longer shows Front, Side and Back for glasses and jewellery, which it shows laid flat.

## Hair from a photo, tried on the Legacy copy (29 Dec 2026)

- On since 30 Dec 2026 (`PHOTO_HAIR_IN_GAME`, the owner's yes); its download is the GitHub pre-release models-3 (`studio/hair_kit.json`). What the sittings found, and what's left:
  Its third look on the Legacy copy (30 Dec) passed every mend so far, the way round included, but found the strands had been inside out all along, so the game never showed them from outside.
  They're turned the right way out, with an inside where you'd see through the hair. Its fourth look (30 Dec) showed them right, but close up in Create a Sim the strands of tight curls stood out as
  lighter patches, and a dark bob had slivers of face at its temple. Both were mended, and its fifth look (30 Dec, fourteen of the
  sixteen styles in Create a Sim, two of them only from behind, and a child and an elder) showed them gone.
- The alien face shape still comes through hair beside the face, and the game's shape `Caus` a little on some styles; the other twenty-five for women hardly at all (at four in five of them, at most 145 square mm
  over six views on the worst style, most under 40; up to 1,051 before). On men's short cuts a strong brow or temple does too, a little.
- A tuft of hair across the cheek (2333, 30 Dec): mended after 9.06 (`hair_mend.tongues`), tried on the very hair it was found on, looked at in the page's drawing and not yet in the game.
- Left as they are: on some short cuts the hair crosses the very top edge of the ear, one braided bob has a small notch in its hairline by one eye,
  and on one style of long curls the end of a lock lies over the hairline with a straight-cut edge (fifth look; it's joined on, and shows only close up).
- Not tried in the game: swimming, sleeping and hats. A Sim whose ears are at the far end of the ears-out slider may still show them through close hair.
- Tried on one graphics card only (an RTX 4070) and on the processor. How little memory a card can have isn't known.
- It can't be shared as a recipe: it's made from the player's photo, which never leaves their PC. A Sims2Pack works.
- Photo matching has it already: made hair is in photo Sims' Hairstyle list, and Look again compares it like any from Downloads.
- Looked at on nine faces it was tuned on and seven it had not been tuned on at first (29 Dec, in the page's plain drawing and then in the game): all sixteen look like their photos, and all
  sixteen packages pass the checker with all five ages. The seven have been looked at since too, so photos it has never seen are still to be tried.
  Smaller faults: partings and beads in braids aren't made, a big fringe comes out simpler, a bun sits further back than in the photo, and hair over one shoulder ends unevenly.

## A tracker refused inside the game's folder (1437, 28 Dec 2026)

A new copy put in the game's own folder is refused, and says so, but the launcher has already made an empty `data` folder beside it by then. Harmless
and not mended: the launcher only changes when it has to.

## Photo Sims in the game: what's left (24 and 25 Dec 2026)

A chosen bottom, a made hair colour and accents in made items' names are on since the release after 8.66 (owner, 25 Dec; tested on the Legacy
copy, below). Still to do:

- **One outfit a photo Sim** (1096): what's chosen goes in under its own kind of wear, and the game picks the rest. Choosing one for each kind isn't built. Only full outfits of the
  other kinds were tried on the Legacy copy (26 Dec 2026), as the game has no tops for them; a top and bottom from Downloads go in the same way, untried there.
- **Pictures of hairstyles** in the same lists: tops, bottoms and full outfits have them (819), hair doesn't yet.
- **Their jewellery with other outfits** (656): it goes in with their everyday outfit and one chosen for another kind of wear only (1096). Glasses and jewellery are on since the release after 8.72.
- **Caesar bald and the others the game names oddly** (1006): Studio draws them on a photo Sim, but Put in the game doesn't write them, so they wear
  another and the window says so. Letting them in newly reaches the game: the owner's yes and a sitting first.
- Not built from the bottoms report: matching the bottom to the photo by itself (O3), Faces and Babies (O4), other kinds of wear (O5).
- **Letters not tried in the game's text:** £ (goes in as GBP), ð and þ, capital Ï and Ŕ, Ÿ and ÿ, Romanian and Greek ones, and accents in a skin tone's
  name, which stays plain. Ukrainian і, ї, є and ґ go in as the nearest letters that show (950). `GAME_LETTERS` in `studio/plaintext.py` is what's let through, and `cc_check.shown_text` refuses the rest.

## Left from the plan's stage 8 (24 Dec 2026)

Both are done (26 Dec 2026): 49, MediaPipe's models run in workers, and 258 takes about 7 seconds instead of 19.

## Left from the plan's stage 9 (24 Dec 2026)

- **Pictures in the Things list:** stairs built step by step show one of their parts.

## A single and a double bed from sizes, on since the Legacy sitting of 29 Dec 2026

Seen there on four made beds (two single, two double): Sims sat up, slept, woke and got out, a child too; the bed made afterwards; two Sims in a double;
a second colour; near and far off; a tall headboard against a wall. In the first try the base flew about in use (mended, see `studio/README.md`).
A lot with four on it saved, the game quit and started again: the beds whole, and Sims asleep in them still in place.

- **Not seen:** a bed damaged by fire, or two Sims asleep in one double after a reload.
- **Not on Lot maker lots:** a lot's things are copied from the game's shipped lots by their object, and a bed is several objects there.
- **Not made:** other mattress sizes (Sims get in, lie and turn where the game's animations put them), bunk or four-poster beds, and cots.

## A wardrobe and a chest of drawers from sizes, on since the Legacy sitting of 28 Dec 2026

- **What the sitting saw** is in `studio/README.md` under "Furniture that opens". Not tried: a child using one, and Undo with one standing on a lot. Not made: clothes inside, or more than one drawer opening (always the second row, where the game puts a hand).

## Eyeshadow squares and one outfit in two colours on the Legacy copy, 28 Dec 2026 (after 8.94)

- **Eyeshadow squares** (1581): made from the base game's mint, purple, yellow and blue eyeshadows in green, purple, yellow and orange. Each has a square of its own colour in Create-a-Sim, though duller
  than the make-up, and the right colour on the face. A woman saved wearing the orange one came in wearing it.
- **An outfit in one piece** (1575, 1580): a top and jeans that share one picture, made red above and yellow below, right from the front and in the mirror. Its spots, belt and necklace went with the parts they're in.
- **Undo and Put it back:** done on a test copy, not in the game: the file went, and came back the same to the byte.
- **An elder's swimming top** (1582): looked at in the maker, not in the game. Its parts are the upper and lower part now, with no feet.

## Roofs, garment colours, lipstick and a beard on the Legacy copy, 28 Dec 2026 (with 8.91)

- **Roof over the whole house** (E36) on an L-shaped house, gabled and hipped: two roofs each, the wing's running into the main one, right on the map and (the hipped one) in the lot, after saving too.
- **A roof on a house of four full storeys** (1410): one hipped roof over the house of 27 Dec, right on the map and in the lot. From one side on the map its top looks flat, as the peak lines up with the far corner.
  Kinds of house still refused weren't tried (1253, 1291).
- **A colour for each garment** (E16): a men's outfit in orange, blue and green, and a women's in red and yellow with its dark ribbon left as the game's: each colour kept to its own part, in the Sim Bin and in Create-a-Sim.
  Her shorts are nearly the top's colour in the game's own, so the two count as one and both went red.
- **Lipstick and a goatee in the photo's colour** (664) on photo Sims, with an elder's lipstick. An elder has no goatee, as the window says.
- **Change it again** (E14) on a hairstyle, then Undo on the first: only the second is listed.
- **Found there, mended since** (not seen in the game again): 1284, a made make-up's little square in Create-a-Sim kept the colour it was made from; `makeup.square_for` now points at the game's square nearest the new
  colour, from the base game or the item's own pack, so a green lipstick made from a base game one still gets a brown square. An exact one would need the checker to take a picture of make-up's own, as it does a
  skin tone's: the owner's yes and a sitting first. 1285, the names beside an outfit's colours were wrong for shorts and shoes; `garments.where` goes by where the middle half of the colour is worn.
- Not tried: blush and other made make-up squares, an outfit from Downloads with a colour for each garment, the gabled house inside.

## Coloured hats, make-up squares and garments on the Legacy copy, 28 Dec 2026 (with 8.93)

- **Coloured hats** (1116): a chef's hat made green, a far-east visor made red and a man's cowboy hat made blue, with the hair kept. Listed first under blond, worn right in front and in the mirror, the hair
  under them unchanged and grey on an elder. Not tried: the two whose hat and hair share picture space (tfhairhatcapup, afhairhattourguide without a style of its own).
- **A colour for each garment** (1285): a woman's tank top, shorts and shoes took the colours given to the parts as they're named now.
- **A made make-up's little square** (1284): **not right for every colour.** Lips made green and eyelids made orange were right on the face, but both squares were the same gold brown. `makeup.SQUARES` has no
  green, yellow or purple from the base game: seven of its eyeshadows (mint, light mint, purple, yellow, burgundy, light grey, silver glitter) have an older form of catalogue entry, which `src.catalogue` did not read until 28 Dec (1581, mended), though the game
  shows their squares, so they were never measured. Green is a green square now. Orange stayed umber brown on a base-game item until the base game's one orange square, on a blush, was found (28 Dec, after 8.94): not seen in the game yet.

## Hats, Downloads colours and a big house on the Legacy copy, 27 Dec 2026 (for the release after 8.86)

- **A house of four full storeys** (128; 16 rooms each, 95 windows and doors): right in the lot bin, on the map, inside on every storey, after saving, with a family moved in and played for most of
  a day, and loaded again. Three storeys weren't tried on their own. Refused until they've been tried in the game (`lotmodel.layout`):
  a big house on a foundation (1253, from 8.88) and, from the release after it, every other house whose wall pictures don't fit at 8 pixels a tile but four storeys with no more wall than
  the one tried, 960 tiles or 8 pages at 4 pixels (1291): three storeys, two storeys of many small rooms, four larger storeys. To try: one of each on the Legacy copy. The one tried had no roof; a hipped one was tried on 28 Dec.
  A roofed one is let through when its wall pictures fit the same limit; one with upright ends (gables) is told to choose Hipped (1410, 1452; 1645: "upright sides or ends", as a hipped shed has an upright side), and four storeys must have near enough the same walls (1452). One hipped roof was seen in the game on 28 Dec; gables haven't been.
- **Hats** (1116): snow hat, snow hat with earmuffs, fire fighter helmets and pirate hats. Each kept its own colours, only the hair changed, and elders' hair went grey.
- **Hair and an outfit recoloured from Downloads** (1208) are listed first and worn right, the hair at elder too.
- **Mid brown hair** is listed under Brown (1158, 1181). It looks golden beside the game's own brown, which is less than half as light: the made picture's average is the colour that was picked.
- A recoloured outfit's stripes move by the same step as the rest, so blue stripes on a purple shirt came out lime on a yellow one. The maker's picture shows it.
- Not tried: a photo Sim in Body Shop clothes from Downloads (1156), and a photo Sim's own hairstyle at another age or their bottom when made again (1092, 1213 to 1219).

## Photo Sims' glasses and jewellery on the Legacy copy, 25 Dec 2026 (656, after 8.72, switched on in a test copy only)

Six Sims: two women, a man, an elder, a teen and a child, wearing glasses, sunglasses, pairs of earrings and nose rings, up to four pieces each.

- **Right in the Sim Bin and Create-a-Sim,** close up, on faces far from the usual. The game's own menus tick them, and an earring comes off and back by Undo.
- **Right on the lot, and after saving and opening again** (three of the six moved in). The game keeps the very list we wrote.
- **Growing up in play:** the man, made an elder, kept his glasses and both earrings; the teen, made an adult, both earrings (read from her file).
- **Which outfits:** each pair of glasses goes with the outfits the game made it for, as on its own ready-made Sims (checked side by side: ordinary frames with
  formal wear too, but not nightwear; some sunglasses only with everyday). Jewellery is on their everyday outfit only.
- Not tried: changing them at a mirror in play.
- The game stops with an error at its title screen if it's started while a screen saver is up.

## Tested on the Legacy copy, 25 Dec 2026 (with 8.66, the switches on in a test copy only)

- **A photo Sim's chosen bottom:** right in the Sim Bin, in Create-a-Sim, on the lot, and after saving and loading (a man's and a woman's).
- **Made hair colours on a photo Sim:** right in the same places, and as a teen. Hair is lost if the Sim's own hair colour isn't the one the made hair
  is listed under: the game dressed a brown-haired Sim in another style, so `_made_hair` gives them the made hair's colour (934). Hair made a
  moment before was missed until Downloads was read again (933). A child made from two such Sims had the game's ordinary brown hair. Aged to elder,
  the game picks another style (a grey one in play; in Create-a-Sim it picked a made hat), and it stays if they're made an adult again.
- **Text:** é, æ, ø, ñ, €, œ, Polish, Turkish and Cyrillic letters, curly quotes and long dashes all show, in names and descriptions of a table and a
  wall. Greek, Chinese, Japanese and Korean show as nothing. Curly marks typed today go in plain and read right.
- **A recoloured painting** is the right way round, in the right colours, its one-pixel lines sharp. **A dining chair without arms** is sat on properly.
- **Who may date** (423): Natasha Una's "Ask Out on Date" offered her first cousin once removed and two unrelated friends, not her first cousin, though
  she knew him better than one of those offered. `tooRelated` in `page/babies.js` says the same. No save has a living great-grandparent to try.

## Tested on the Legacy copy, 22 Dec 2026, fourth and fifth sittings (out in 8.47)

- **Made furniture on a lot and from sizes** (`MADE_THINGS_ON_LOTS`, `FURNITURE_SIZES_IN_GAME`): ten pieces on one lot. The first time they
  drew but couldn't be clicked, picked up or used: a mesh needs a bounding shape (`dbpf_write.click_shape`), which every made table and
  sculpture since 8.23 had been without. With it a Sim sat on the sofa and used the bookcase by himself, the low table was moved in Buy
  mode, and everything came back after a save. The desk and the long table weren't used.
- **Roofs, fences, ground paint** (`OUTDOORS_IN_GAME`): a green roof on a house, on the lot and from the neighbourhood. A fence was charged
  for and not drawn until its shape was named `<model>_fence_shpe`; ground paint wrote its missing `<name>_detail` picture's name on the
  ground until it had one. Both then right.
- **New shapes** (`SHAPES_IN_GAME`): a shorter dress, a loose top, longer hair in every colour and bigger glasses, in Create-a-Sim.
- **Pet coats** (`PETS_IN_GAME`): a blue dog and a plum cat in Create-a-Pet; the dog moved in with its family.
- **A moving painting** (`MOVING_IN_GAME`): listed, hung and playing.
- **Built stairs** (`BUILT_STAIRS_IN_GAME`): loft glass from a raised ground floor and balustrade above it; a Sim went up both and down, saved,
  reopened. §13,500 to move in, as the Lot maker worked out. The black glass ones weren't used.
- **A fit or fat photo Sim**: the game loads the AGED's fitness and ignores it, so it was taken out again.
- **Shop perks**: no save on this PC has any to compare.

**Not offered to photo matching** (the owner's rule): reshaped glasses and jewellery (matching goes by the game's own frames), pet coats, moving
paintings, furniture, roofs, fences, ground paints: nothing on a photo to match. Reshaped clothes and hair are, from Downloads.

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

## Tested on the Legacy copy, 22 Dec 2026, third sitting (out in 8.46)

- **Things from the game's newer lots** (`NEWEST_THINGS_IN_GAME`; `studio/lotversion.py`): a made lot that has one is brought up to lot
  version 216, so it can take 462 different things instead of 38 to 57. Checked first against the game's own work: 251 objects in
  lots shipped at 173 and saved by the Legacy copy at 216. In the game: a house with 28 of them loaded with every one in place; a Sim
  practised at the piano and another studied from the bookcase; saved. The rest of the 462 passed the lot checker facing every way
  but weren't each seen in the game. One size isn't raised (community, 2 x 5): its template has two records for each of two objects.
- **Spiral stairs** (`studio/lotstairs.py`): up three in a four-storey house, down, saved on the steps, reopened there.
- **Sweeping stairs**: the same on both kinds. With the floor kept over them, as in the two shipped lots, the steps came up through it;
  put down again with Build mode the game cut six tiles, which is what the Lot maker now leaves open (seen in a second lot). Build
  mode picked ours up as its own, at its price.
- **Mansards** (`MANSARDS_IN_GAME`): two, one a storey up, closed at the top on the lot and from the neighbourhood.
- **Move-in prices**: §16,741, §23,686, §38,645 and §11,927, each what the Lot maker worked out.
- **Roofless houses** didn't show from the neighbourhood: the game draws nothing of a model with no roof piece. The same house with a
  flat one showed, so `lotmodel._flat` adds one. The Lot maker's own (in strips, not one piece) hasn't been seen in the game yet.

## Tested on the Legacy copy, 22 Dec 2026, second sitting (on for 8.45)

- **Three storeys above the ground floor** (`TALL_IN_GAME`): a four-storey house on a foundation. A Sim climbed to the top and came back
  down, twice and again after a reload; saved with her on three of the stairs; a wall built on the top floor in Build mode (§210).
- **A lot's value** (`TOTALS_IN_GAME`): the three lots cost §15,941, §11,164 and §6,111 to move into, each what the Lot maker
  worked out; a stove sold for its §400. The saved records moved by exactly the wall's §210 and the stove's §400.
- **Shed roofs** (`SHEDS_IN_GAME`): all four closed on every side, on the lot and from the neighbourhood.
- **Made walls and floors on a lot** (`MADE_COVERINGS_ON_LOTS`): a green wall and a red floor, each as made. Not tried: what the lot
  shows once one is undone, and installing such a lot's Sims2Pack.

## Tested on the Legacy copy, 22 Dec 2026 (foundations, on for 8.45)

- **Foundations and porch steps** (`FOUNDATIONS_IN_GAME`, `studio/lotfoundation.py`, `studio/lotsteps.py`): four houses placed in
  Strangetown, steps down each of the four ways, two with an upstairs, two with brick and two with covered sides; each showed
  in the neighbourhood view. A Sim went up the steps and in at every one, and upstairs and out again at the first. That one was saved with
  her outside, indoors, in the doorway, on the steps and upstairs, reopened, and its steps used again; the others were saved once
  each. No hang, and only the game's own sound messages in its logs. The first try looked right but no Sim would climb the steps:
  the copies kept the shipped lot's own height and flight number in their records, and "never" for when their scripts run. Putting the
  times right alone wasn't enough; with all three right, Sims used them. The checker now insists on all three.
  Build mode's own steps could be removed and built on the porch (tried on the first version only; not tried again on the last).
  Not built: foundations of other heights, steps one tile wide, decks on posts.

## Tested on the Legacy copy, 22 Dec 2026 (stairs and custom looks, both on for 8.44)

- **Made houses seen from the neighbourhood** (`MODEL_IN_GAME`, `studio/lotmodel.py`): a two-storey house and a cottage placed
  in Strangetown each showed as itself; a family moved into the house, played and saved, and it still showed; a wall built in
  Build mode, and the game drew its own over it. The first try crashed the game (0xC0000005) as the lot was picked up in the bin.
  Swapping our records one at a time into a working lot found two mistakes: the model's root listed its child with its two
  flag bytes the wrong way round, and the mesh had one zero too many before its click copy (and none after). The colours were then
  matched to the game's own model of the same house. Not drawn: things on the lot; windows wider than a tile show as one tile.
- **Straight stairs in the Lot maker** (`STAIRS_IN_GAME`): two homes with stairs listed in the lot bin; "Stairs two" placed
  in Strangetown, whole, with the floor open above. A one-Sim family moved in; the Sim went up, down, and up again after a
  reload; saved with them upstairs, downstairs and outside with no hang and nothing new in the logs. Only one of the four
  directions was placed. The lot drew as bare ground in the neighbourhood view after play: the played, saved file
  still held the empty template's distance model, as every made lot does until something is built on it in the game (above).
  The Lot maker's 3D view draws no things, stairs included.
- **Custom colours and make-up on photo Sims** (`cc_check.CUSTOM_LOOKS`): a man, a woman and an elder in SleepyTabby's Imperfection
  Ebony with violet eyes, lipstick and eyeshadow loaded right in Create-a-Sim; the man moved in, saved and reloaded the same.
  Found: a beard made for brown hair and a blush made for tone 2 showed in the Sim Bin picture and were gone once the Sim (black
  hair, custom tone) loaded; on a Sim with brown hair and tone 2 both stayed. So `overlay_layer` now picks the one for the Sim's own
  hair and tone, and Put in the game leaves off (and names) any that isn't theirs. With every file taken out of Downloads, the
  saved Sim loaded with a dark skin, brown eyes and no make-up, and no message.
- **Custom hair colours** (`cc_check.CUSTOM_HAIR`): on since the Legacy sitting of 28 Dec 2026, with three hairstyles from Downloads in colours of
  their own (caramel, blue and silver): the Sim Bin, moved in, saved and loaded.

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
  Left from phase 1's fresh-eyes reviews (13 Dec): the video editor reading a clip's whole file again for each clip
  was fixed in Phase 5 step 7 (each file is read once per video). The stability check's
  leftovers were done in phase 4c: the Downloads walk runs outside its lock and a tracker started while the game runs
  shows the answer the last one kept (`stability_last:<id>`; only the very first answer is read while the game runs);
  each crash is judged against the 4 GB setting the program had then (`stability.limit_then`, history from the
  program file's date in `stability_laa:<program>`); Visible Hood FX sets split over two files are matched whole
  (`knownmods._split`); this PC's config log comes first; and dumps from either copy of the Legacy Collection are
  kept.
- **Phase 2, photo matching uses everything, retroactively:** photo Sims can be given custom skins, eye and hair
  colours, and Downloads or Studio-made make-up, brows, beards, glasses and jewellery; hairstyles chosen by their
  fields, so Studio's own recolours and differently named Downloads hair are offered; "Check for closer matches" for
  photo Sims already saved; hair and clothes exams on the game's own portraits, then a better pick; skin marks
  (moles, scars, freckles, birthmarks) from photos onto the 3D face and into the game; the asset editor's rule.
  Done 13 Dec 2026 except: the better hairstyle pick (tried, not adopted), skin marks (measured, not adopted, hidden),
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
  The Lot maker's tour of what's new (TOURS.lotmaker in index.html, Phase 7) had its wording finished with the
  player's guide (Phase 7 item 6: HELP in index.html, Studio.help in studio/web/shell.js). A later big update gets its own tour the same way: a TOURS entry with `version` (and
  `need` where it applies only sometimes).
  Steps 1-5 done 13 Dec 2026 (docs/AWARENESS.md): the inventory, journeys, the awareness map with every cell's
  outcome (the Lot maker's row and column kept as "planned, Phase 6", with what it could use in part 3d), the change
  notice (`notices.py`) and one shared Downloads reading (`ccfolder.py`). Waiting for the layout step: proposals P1-P21 (players would see them; agree with the owner first) and the duplicates D2-D17 (step 7, "the
  duplicates merged"; D11's week edge and D15's date format need the owner's pick).
  Fixed 15 Dec: sharing a made item and Export all read `<data>\made\manifest.json`, but `MadeFolder` keeps the record
  per game under `<data>\studio\games\<id>\made\`; both now read every game's record (`madefiles.every_record`).
  The lower-risk plain opens (R7: `hoodversions.copy_tree`, Downloads reads in `ccdeps`, `ccscan`, `modchanges.sha256`,
  `madefiles`) read shared since phase 4c (AWARENESS.md part 4).

- **Sitting A, 16 Dec 2026 (Legacy copy; results in the shared notes, sitting-16-dec-evening.md):**
  - Passed: Make smaller (two of the four test files seen on a bar stool at High and Medium, the odd-size and
    compressed ones loaded with no texture errors but their object wasn't found; Undo put every original back), made
    glasses (listed first with a star, worn, clear lenses), face details placed by hand (mole, freckles, soft shadow
    under the eyes, at adult and elder), the check before play, one round of Find the troublemaker.
  - Fixed after it, all still switched off: age lines went in with face details on although `AGE_LINES_IN_GAME` was
    off, at full strength (deep elder lines on an adult); the saved Sim didn't wear its face details because the 3D
    index didn't hold the file just made (Put in the game now reads Downloads again first); made glasses and jewellery
    ("accessories") were missing from `dbpf_write.KINDS` and `MADE_KINDS`, so their Undo couldn't find them; Bon
    Voyage's holiday-shop jewellery (Far East, Tropical, Mountain, Collectibles collections) isn't in Create-a-Sim, so
    no colours of it are offered (the test earring was a Far East fan). "Collectibles" is left out on the same
    reasoning, not seen.
  - Before switching on: face details worn by a saved Sim on load, and a non-holiday earring listed, worn and undone
    (a short sitting). Age lines are now held to half the game's picture (`AGE_LINES_HELD`) in Studio and in face
    details (8.05): Strong sits between the game's aging1 and aging2. The same sitting judges that on an adult.
  - Found about the game: it rewrote a cut-short package in Downloads as an empty one when it started; it writes
    userProps.xml as it starts and when it's quit from the neighbourhood screen, not when it's quit from a lot (r9b
    said only at a normal quit). Told to the research chat for E8 and r9b.
  - Not done: the deliberate crash (owner: another evening), r9's memory readings, the Live link items.
- **Short sitting, 16 Dec 2026 evening (Legacy copy; results in sitting-16-dec-evening.md):** passed, so face
  details, age lines and glasses and jewellery are switched on in 8.06. A saved adult loaded from the Sim Bin wearing
  her face details (mole, Medium age lines at half strength, clear but moderate); a made chandelier earring was
  listed first with a star, worn and undone; the photo tapestry ("The Fourth Element" Wall Hanging) is upright and
  the right way round. Fixed with it: `check_saved_sim` refused every face details layer (the game's own only), so
  no Sim wearing details could go in; it now allows the tracker's own layer from its made folder. Make for the game's
  card badges were written by hand and still said walls and floors needed a test; a test now ties them to the
  switches. Not seen in the game: age lines on an elder at half strength (glance in Sitting B); the closet-door
  Make smaller files.
  - Found: when Put in the game was refused at the saved Sim step, the face details file made just before stayed in
    Downloads. Fixed after 8.06: details made for that Sim a moment before come out again (Undo); ones made earlier stay.
- **Sitting B, 16 Dec 2026 evening (Legacy copy; results in sitting-16-dec-evening.md):** skin tones failed,
  hairstyles passed (with a second game start the same evening), so hairstyles are on for 8.07 and skin tones stay off.
  - Skin tones: two made tones (from Light, Not genetic; from Dark, On the scale) were in Downloads, but Create-a-Sim's
    Custom Skins button stayed greyed out, so the game didn't load either. The made skintone record is in the
    tracker's group (the game's are in 0x2C17B74A) and there are no young adult parts. Neither matters (research r22,
    `TS2Anthropometry\notes\r22_made_skin_tones_not_listed.md`): the record had no creator and no product number, so
    the game counted each tone as one of its own, and the custom skins list leaves those out. Fixed after Sitting B
    (still off): the record carries `product` 0, `version` 6 and the tracker's own creator ID
    (`cc_check.TRACKER_CREATOR`, made up once), as Body Shop's do. To check in one game start: SleepyTabby's
    Imperfection Ebony (`Desktop\Claude\downloads\imperfection-skin`) as the control, plus one made tone; all should
    show behind the custom skins button at every age; then a baby of a Sim wearing it. Found while making them: one tone named "Porcelain" was refused because a made material's ID
    matched a game material's. Made IDs are 24-bit name hashes and the check compares type and ID only, so a tone's
    ~90 named pieces can hit one by chance; another name worked. Done 17 Dec (still off with skin tones): a tone
    whose names clash steps to base_2, base_3... by itself (`skins.NAME_TRIES`), as walls and floors do, keeping
    the name the player gave it.
    In the second start, with no made tones in Downloads, Custom Skins looked and behaved the same (a tooltip, nothing
    opens), so the made tones weren't loaded at all.
  - Hairstyles: one for a woman (Messedup, blond) and a man (Choppypeak, brown), each made to a face-on photo (no
    turned photo of the same person was on the PC). Both listed first with a star in all four colours, worn in
    Create-a-Sim, right front and back; on a lot they stayed on the head running, scratching the head and lying on
    the grass, and the far version drew right zoomed out. Second start: made again (same sizes), both stayed on the
    head dancing to a stereo; a real birthday couldn't be set up (no cake option in the fridge menu, and shift-click
    cheats don't reach the game through computer use), so ageing was checked in Create-a-Sim instead: an adult man
    wearing his made style changed to elder wore a game grey style, and back to adult wore the made one again. Undo
    took both out each time. Switched on for 8.07: `hairstyles.ON`, `HAIRSTYLES_IN_GAME`, GMND and CRES out of
    `AWAITING_GAME_TEST` (face templates stay held by FACE, which every one has). Not seen: a real birthday, a long
    watch for flicker, a style made from a turned photo. Next for hairstyles: other ages, then the two hats (both built
    17 Dec, below).
  - Hairstyles at other ages (17 Dec, built; switched on for 8.14 after the 18 Dec sitting: listed as a teen style
    with no holes, grey at elder, kept on a made child; a real birthday still to see, by the owner): a made style now also copies the
    game style's teen, child and toddler versions (each its own model and mesh, found by the style's family, hidden
    copies of other styles skipped), reshaped by the same photo steps on that age's head, all in one family, so a
    teen or child photo Sim keeps it growing up; an age the checker refuses is left out (`hairstyles.make`'s accept).
    Over all 290 of the game's adult styles: every one that passed before still passes, and 127 gain at least one
    age (teen 125, child 42, toddler 21); median package 120 KB adult only, 171 KB with the other ages. While it's
    off, a teen, child or elder photo Sim's own style is refused (they were untested). Found on the way: a style's
    grey elder and young adult versions share the adult model, so made styles have carried them since 8.07
    (Choppypeak's grey too); what Sitting B took for "a game grey style" at elder may have been the made one in grey.
    Legacy test, with the owner at the PC: a teen photo Sim's made style listed and worn at teen, kept through a
    birthday or Create-a-Sim age change to adult and elder; an adult's made style seen at teen and child in
    Create-a-Sim; and a close look at the elder grey. Then switch it on and update README's adults-only line.
  - The top hat and crown (17 Dec, built, off with `hairstyles.GAME_SLIPS_IN_GAME`): both were refused because the
    game's own files have a slip each that the game works round: the grey top hat's list of parts names its material
    twice, once with the second instance number 0, which names nothing; the crown's far shape names a material for its
    "hat" group (afhaircrown_crown_crown) that isn't in the game. With the switch on, the copy points the stale entry at
    the full key and names the far group's material as the near shape does; nothing else changes. Over the game's 140
    adult styles, 136 come out byte for byte the same; the top hat and crown now pass the checker, and Meg (teen and
    toddler) and Bun (child) gain the ages they lost to the same slips. Legacy test, with the owner at the PC: a made
    top hat on a man and a crown on a woman, listed and worn in Create-a-Sim near and far, in every colour (grey
    included), and the hair under them right. Then switch it on. **Done 18 Dec 2026:** a made crown on a woman and top
    hat on a man worn right front and back, hair under them right; switched on in 8.11. Not seen: far away, every colour.
  - Elder age lines at half strength: seen 18 Dec 2026 on an elder photo Sim with strong lines (clear forehead and
    under-eye lines, not deep); left as they are.

- **Phase 4c, one gate into the game and the breaking-point gauge** (owner, 13 Dec; built from 15 Dec):
  - Core moves (done): `pkgwrite.package_bytes`, `texcore.mip_levels` and `texcore.dxt` moved out of Studio (Studio
    imports them; writer fingerprints unchanged), `dbpf.qfs_compress` beside the reader (from the tests' helper), and
    `texshrink.py` now core only. `texshrink.plan/shrink(odd=True)` also offers odd-sized textures made the nearest
    power of two (at most 1,024) and power-of-two ones without smaller sizes given them (r9), and a rewritten texture
    that was stored compressed is compressed again. Not yet offered to players: a shrunk texture loading in the game
    is Sitting A.
  - The gate (done, item 1): `gamegate.py`, used by `MadeFolder.save` (every made item, shared item and saved Sim),
    Mod The Sims installs and updates (`_gate_for`, the job's `gate`) and putting a file back from the mod archive
    (`/api/gate`). Each route keeps its own record and Undo, gathered in Changes to your game. Still to use it: the Mod
    The Sims dialog in Studio's scene page (`scene.js`, Phase 4b's file: it shows `peak.warn` and could show the job's
    `gate`), online finds (4b group 2c) and Lot maker lots (Phase 6). **Owner decision:** written textures must be
    DXT1 or DXT5 except where the player chose full colour (Make for the game's choice and the 0.77 single colour,
    32-bit, both tested in the game); switching those to DXT would change tested output, so they're allowed and
    counted at four times the memory.
  - The gauge (done, item 2): the last session's peak plus what's added (`gamegate.gauge`), in Make for the game's
    question, the install and update question, the mod archive's put-back, and Game stability's Last session row
    (with what arrived since). `memory_warning` corrected: only power-of-two textures with smaller sizes shrink.
    Material Detail is read from `Config\userProps.xml` (research r9b, `gamegate.material_detail`). The crash
    explanation lists every route's changes in the day before (`gamechanges.before`). Research r9 and texshrink disagree
    on format 7 (r9: 2 bytes a pixel; cc_deep's table, which texshrink checks sizes with: 1): the gauge uses r9's.
  - Texture shrinking (built, item 3, switched on in 8.04 after Sitting A: `gamegate.SHRINK_IN_GAME`). texshrink is core (Studio's
    `paint.dxt`, `recolour.mip_levels` and `dbpf_write.package_bytes` now import `texcore` and `pkgwrite`, writer
    fingerprints unchanged), with a QFS compressor beside `dbpf.qfs_decompress`. With odd=True it also makes
    odd-sized textures the nearest power of two (at most 1,024) and gives mip-less ones every smaller size. Make
    smaller sits on the Downloads check's very large texture finding: `/api/shrink` plans (read only) and, once
    switched on, puts a smaller copy in through `modchanges.install` (original kept, Undo). Switch on only after
    Sitting A has loaded a shrunk texture in the game. Odd-sized textures under 2,048 have no finding of their own
    yet: the gate's notes count them ("keep full size whatever Material Detail is set to"); a finding with Make smaller
    waits for the switch.
  - Find the troublemaker by halves (done, item 4): `halves.py`, `/api/halves`, the Downloads check's box. One
    problem file is assumed; two that each cause it would end on one of them. Files a neighbourhood uses are left
    out unless the player ticks Also search files your neighbourhoods use (include_used), and then each round
    says not to save until it ends.
  - Report a problem and Send this crash (done, item 7): `report.py` builds docs/report-format.md's format 1 from
    Copy details' gathering (helpdetails), the player's line and, for a crash, its explanation; the page shows it
    whole and sends only on Send (POST from Python, 20 s). `report.RELAY_URL` is empty until the owner sets up the
    relay (services/report-relay/README.md), so the page offers Copy and the issues link. Labels skipped (owner):
    the relay files no labels; its README and node tests changed with it. To switch on: put the relay's address in
    `RELAY_URL` and send one report from the app.
  - Check before you play (done, item 5): `playcheck.py`; the good-session record and the page's message.

## Release readiness (Phase 7 item 8, 18 Dec 2026)

Done without the game: Defender scans each release zip (release.py), the credits page in Help (each entry checked
against its licence), and a security review of the local server, shared files and archives, the updater and the
online search, with a test for every fix (redirects checked hop by hop, overall time limits, the launcher written
before the old one moves, update and share names, device names, UNC paths, keep-alive after a refusal, links from
other apps kept off /api/, share import space and counts, planted pictures, music video parts, unpacked junctions,
picture sizes, neighbourhood copies skipping junctions, the OSM memory cache capped at 20).

For the owner to decide (each is a change in how the tracker works, so not made here):
- **Signing releases.** Updates are checked against GitHub's own SHA-256 of the zip, which comes from the same
  place as the zip, so someone who took over the GitHub account could ship an update. A signing key kept off GitHub
  (the public half in the tracker) would close that. Recommended before many players use auto-update.
- **Phone view on other networks: done (8.44).** It listens only on the home network's own addresses (`homenet.py`,
  Windows' ID for the network), looked at every 5 seconds and at each request. Public networks aren't refused outright,
  as first recommended: Windows calls many homes' networks public, so the player is asked
  instead. Still plain HTTP.
- **A key for the page's own requests.** Any program on the PC (or another Windows account) can use the tracker's
  address. A random key in the page, required on /api/, would stop that; it touches every request the page makes.
- **TS2 Extender pinned.** The tracker installs the latest TS2 Extender release from its author's GitHub with
  GitHub's digest, but doesn't pin which build it accepts. Pinning means a tracker release for each Extender one.

Old files (18 Dec): read-only copies of the owner's own files opened cleanly with today's code: tracker.db daily
copies from 5 to 18 Dec, Studio daily copies made by 7.92 and 8.14, Beach day.s2tshare (7.91), photo Sims, the
autosave, saved and removed lots, the video project, and the oldest neighbourhood backup (Tutorial, 3 Dec) passed its
restore check. tests/test_old_files.py keeps it so, with shared files and Studio folders made by 7.92's and 8.05's
own code (tests/data/old_files; made-up content only).

Clean-up (18 Dec): a dead-code pass (vulture) found three unused helpers in studio/share.py and sharing.py, now gone;
everything else it listed is called by name (routes, challenge goals, handlers) or is the genetics oracle
(ts2gen/reference.py). Share file names now avoid device names too. The flags switched on after their sittings
(SKINS_IN_GAME, LOTS_IN_GAME and the rest) are kept on purpose as one-line kill switches for the final release, each
with a test of its off state; the ones still off wait for the owner's sitting (listed above). Logs are capped:
tracker.log at 1 MB with two old copies, launcher.log with one. No leftover test files are tracked.

Players' summary for the final release: docs/SINCE_7.86.md (everything new since 7.86, by area; keep it in step until
then, and use it for the final release's notes).

Parked (low): the updater holds a whole release zip in memory (twice at most, 300 MB cap); half-written share
imports (`*.part`) after a crash aren't in safefile.tidy_leftovers' sweep (they're hidden from the lists).

Dependencies (checked 18 Dec, one at a time, and again 21 Dec with the same answer; osv.dev lists nothing for any
of the three web libraries): ONNX Runtime Web 1.31.1 and Speex 1.2.1 are the latest. Python
3.15.3 is the latest; a new runtime reaches players only with a fresh download (updates carry app\ and the
launcher). MediaPipe Tasks Vision 1.5.0 and mp4box.js 2.6.0, held back until they'd been measured, are in since 28 Dec
2026 (the figures are in `studio/README.md`). No security advisories for any of them (the GitHub ones for "mp4box" are
GPAC's C tool, not mp4box.js).

## Audit, regression and stress (Phase 7 items 7, 9 and 10, 20 Dec 2026)

Released in 8.27 and the release after it. Every regression run matched 8.26 (reader_regress 45,175 hashes,
face_regress 12,781 Sims, app_regress 8,678 items, deep_survey 4,468 game packages, a11y_check, reader_fuzz 2,000
damaged files), the speed check matched it within 0.1 s, and the stress test (load, bad input, a Downloads folder
ten times the test set, a two-hour soak) found no crash, hang or lost data. The write routes are listed in
docs/WRITE_ROUTES.md. **The golden run (Hiplet, Lindy and F4) was skipped on the owner's word:** its clips aren't
outside the owner's own tracker folder, and the motion and face-fitting code it checks hasn't changed since 8.26.
Run it again when that code next changes.

## Sharing from Studio: later (phase 4.3, 13 Dec 2026)

- **Made items from before 7.92** have no recipe kept, so they can't be shared: make them again to share them.
- **A music video on its own** isn't offered for sharing (its song and source video are often someone else's); it
  goes in Export all, and in a shared video project as its clip.
- **The made-items record from Export all** is kept on the other PC for reference (`studio\imported`), not merged:
  that PC's own game folders differ, so its items are made again there from the recipes instead.
- **A neighbourhood Sim in a shared scene** is kept by its ID and shown only in a neighbourhood that has it (the
  same premade one); otherwise it's left out. A stand-in look carried in the file was in the mock-up, and could be
  added if the owner wants it.

## Video editor: later


## Phase 6: walls, floors and paintings (16 Dec 2026)

- **Photo matching:** walls, floors and paintings belong to a home, not a Sim, so photo Sims have nothing to match
  them to (as with furniture colours).
- **Paintings left out of photos:** of the game's 41 recolourable paintings, 13 don't take a photo well: the five
  masks, two fish reliefs, the growth chart and China mask (shaped, their pictures cut into pieces), the table photo
  collection, the hanging sign (a picture on each side), the shadow box and the neon flamingo (its glow changes
  with the light). A photo would need a new object of its own for these.

## Phase 6: the Lot maker, after stage 2 (16 Dec 2026)

- **Four community lot sizes:** the game's community templates for 4 × 5, 5 × 4, 5 × 5 and 6 × 3 were saved from a
  played lot (they already carry pictures and 0xCD8B6498, and EP1's differ from the base game's), so `lots.plain_def`
  leaves them out. Making a lot from them means taking those parts out again: after the first sitting shows plain
  lots work.
- **Ways to start:** from a floor plan, a real building, your photos, a lot you made and a friend's shared lot are
  cards marked Later; each comes with its stage (3 and 7, and sharing).
- **Which side the street takes:** every lot's front 10 tiles are street and pavement (c3DArray 3, as r14 said;
  checked on 14 shipped lots, none with a wall inside it). The game's templates have it along the 30-tile side of a
  2 × 3 lot, but the shipped 2 × 3 houses along the 20-tile side, so the game re-makes it when a lot is placed. The
  Lot maker draws it along the width; the first sitting shows which is right before stage 3 builds near it.

- **Rooms only on flat ground, 10 tiles in (stage 2b):** most home templates have small bumps (up to 0.4 m), so a
  room fits on few home lots (community lots are flat). Done 18 Dec for the builder: see "Rooms on uneven ground".
- **The wall and floor lists are long (stage 2b):** 1,501 walls and 657 floors in one list each, by name, repeats
  numbered. The builder (stage 3) still uses these lists; it needs pictures and the catalogue's own groups, and Make
  for the game's made walls and floors should join them.
- **Trace walls follows tile edges only (stage 3):** walls go on whole tile edges, so a plan's wall between two edges
  goes to the nearer one (18 Dec: before, it wasn't traced at all), and a room can come out a tile smaller or bigger
  than drawn. Furniture drawn in the walls' own colour and thickness may still give stray walls, which Erase takes
  away. Open doorways and doors are left as gaps where a wall meets another; doors are added with Things.
- **Builder, still to come (stage 3):** doors, windows and stairs are placed objects (r14 F), so they come with the
  game furniture (stage 4), stairs included, so an upstairs can't be reached until then except with the game's own
  stairs. Roofs (3b), one upper storey and foundations are done; shed roofs (style
  1, until the sitting shows which side the game raises) aren't offered yet. Building kept 10 tiles clear
  of every edge until r25 (17 Dec) measured the game's own lots: now 2 from the sides and back, 11 from the street
  edge (see "Edge margins and the four community sizes" below).

- **Switched on in 8.05, after Sitting 1 (16 Dec):** `LOTS_IN_GAME` (part C: six made lots listed in the bin with
  their pictures, placed and loaded in Strangetown, undone with the placed ones kept) and `ROOMS_IN_GAME` (parts D
  and E: rooms, walls, floors and paint, a door into a made wall, a wall taken down and put back, saved and loaded;
  the builder's lot the right way round from the street). `_lot_held` keeps roofs (`ROOFS_IN_GAME`, part F; 18 Dec sitting: a roof in covering 0, the old "The game's own",
  drew only its gable ends, so a roof with none picked is now Gray Slate, `ROOF_COVERING`) and an
  upstairs (`UPSTAIRS_IN_GAME`, part G) off, for the lot bin, a family's home and Save as a Sims2Pack, with the
  usual "waits for its test" words; `THINGS_IN_GAME` and `MEASURED_IN_GAME` stay off. Not seen in the sitting: which
  side of a 2 × 3 lot the street took, lights on the builder's lot, and carpet and paint up close (windowless rooms
  are dark, as the game's own are). The combined Sims2Pack of what the tracker made still leaves lots out (a lot
  packs on its own, as `LOT_PACK_FILE`); the Lot maker's own Save as a Sims2Pack covers them.

- **Edge margins and the four community sizes (17 Dec, from r25).** In the game's own 192 lots with walls, no wall
  corner comes nearer than 2 tiles to a side or the back, or than 11 to the street edge (the 10-tile street and one
  more); floors and objects reach the edges, so it's a wall limit. Measured, not found in the game's code. So
  `lotwalls.EDGE = 2` and `FRONT = 11` (`safe_area`), `building.EDGE`/`FRONT` and `room_on` (the stage 7 proposals
  and room scans), and the page's clear area and wording; no switch, as it only lets walls go where the game's own
  lots have them. The four community sizes (4 x 5, 5 x 4, 5 x 5, 6 x 3): University's and the later packs' copies
  hold a played lot's bin mark, three pictures and its imposter (a CRES, two TXMTs and two TXTRs named
  `N004_Lot4!...` and the like); `lots.without_leftovers` takes those out when the street strip (array 3) is the
  template's own size, leaving the same 66 parts a plain template has. The base game's copies, the strip the wrong
  size, stay refused. Behind `LEFTOVER_SIZES_IN_GAME`, applied in `_lot_parts`; on in 8.22 (19 Dec sitting: one of each
  placed from the bin in Strangetown and opened). Next sitting: draw a wall 2, 1
  and 0 tiles from a side edge of a placed made lot in Build mode (which the game allows); put a Lot maker room at
  the new edges of a 3 x 3 home lot and open it; place one lot of each of the four sizes and open it.
- **Rooms on uneven ground (later feature; plan chat, 17 Dec, from r33).** The game never has an ordinary wall with
  ends at different ground heights (20,148 of 20,148 in its own lots), and ground-floor tiles are flat, so rooms go
  only on flat ground for now. Two ways, from TS2Anthropometry\notes\r33_roofs_and_sloped_lots.md: level the
  ground under a room (level-0 corners under it and its walls to one height, the highest; levels above +3.0 each;
  the lot's edge corners left alone), for rises up to the limit the 17 Dec sitting's step 30c finds; or a
  foundation (type-23 walls on level 0, level 1 over the footprint at the highest ground + 0.75, its quarters
  marked in array 0x14, house on level 1, roof on level 2; Sims need steps, added in the game). A shed's or half
  hip's high side has no eave, for when those shapes come. r34's furniture footprints (a double bed 2 x 3, dressers
  2 x 2 with the front row clear) wait until those kinds are made by the Lot maker.
  r68 (17 Dec) gives the limits. Placing a lot: the game refuses one whose ground rises more than 20 degrees
  (MaxLotSlope in every pack's Neighborhood.ini, exact). Building: the world setting maxTerrainGrade is 5 height
  units of 0.1875, so 0.9375 between a tile's corners (exact), and 56,957 of 57,158 shipped ground-floor wall ends
  keep to it, the rest at foundations and pool edges; that this is the "Terrain too steep" check is inferred. So a
  room on a slope keeps the ground under its walls, fences and floors within 0.9375 corner to corner, and the whole
  lot within ±28.125. Optional sitting check before this is built: steps in r68 (maxTerrainGrade 10,
  unevenTilesFloorable false).
  **Built 18 Dec, levelling** (the owner's "the darker areas can't be built on"): every lot the Lot maker builds is
  levelled under its walls, floors and roofs (`lotwalls.level_ground`: each joined group of corners to its highest,
  levels above +3.0, refused past `lotwalls.STEEP`; `check_built` checks it), so the plan, 3D view, Check and Scene
  take gentle slopes, and only ground too steep to level is dark. Flat lots are byte for byte as before. Into the
  game (lot bin, family, Sims2Pack) a levelled lot waits for `LEVEL_GROUND_IN_GAME`. Sitting: put a Lot maker lot
  with a room over a bump of a 3 x 3 home template in the bin, place it, check its walls meet the ground with nothing
  floating or buried, add a wall beside it in Build mode, save, reopen; then switch it on. Foundations stay later.

## Phase 6: after the 17 Dec sitting (research r38 to r55)

- **Lot totals (r39, r47, r51, r55).** The game prices a lot as land + A + B + architecture × F (F a game-wide
  factor). A is the furnishings, B the build-mode things that stay with the house (stairs), and A + B the Objects
  Value. The tracker writes no SIMI, so a made lot carries its template's totals, and the bin and the move-in charge
  use them until the lot's first save. Placing doesn't recount; saving a played lot does. A leaves out trash cans,
  the inventory rack objects and controllers, and every empty community lot saves with A 550 (the phone booth).
  **Built 22 Dec 2026** (`studio/lottotals.py`, `TOTALS_IN_GAME` off): A, B, architecture and each lead's field 41 written from the
  lot's own contents, for lots of every version. The game's reader settles the older templates: before version 173 there's no B
  (doors and stairs count in A). The sitting: note a made house's price on its bin card and at moving in against the Lot maker's
  "To move in"; sell one thing and one door and see the funds rise by their prices; save and reopen. From then on a made house
  costs a family its real price, not the land alone. Shipped lots' A is often far
  from their contents (r51), so test against the game's own recount, not the shipped files.
  r56 (exact on every lot saved in the sitting) settles how: the game sums object data field 41 (the value each placed
  object stores on its lead tile; a new object stores its catalogue price), B over objects whose main OBJD has a
  build mode type (doors, windows, stairs), A over the rest, leaving out global objects, trash cans and portals
  (field 43 = 16 without the 0x08 bit) and objects with no room or function sort. So writing totals means setting
  field 41 on each copied thing's lead tile, then summing as the game does.
  r67 (17 Dec, corrects r55): A and B are a running balance the game adds to and takes from as things are bought
  and sold, never recounted on save, so whatever the Lot maker writes stays. Trees, shrubs, most flowers and
  columns count in B, fireplaces in A. One-minute sitting check: load E001 Lot 10, sell the Club Sofa, save; A should
  fall by the sale price only.
- **Missing objects on a lot (r45).** A lot's definition list (`objt`) names every definition its objects use, by
  GUID and name, so the tracker could warn before a lot goes in: check each GUID against the installed packs and
  Downloads and name the ones that aren't there. The game drops them on load and says nothing.
- **Lots shared with custom content (r46).** The game's own Sims2Pack lists every part the lot uses (wall and floor
  patterns, roof, terrain paints, fences, objects) and packs the ones with a package file as extra files. Save as a
  Sims2Pack could do the same for made walls, floors, tables and decor on a made lot.
- **Sims2Pack CRC (r50).** The game reads and writes back each file's `Crc` but never checks it, and it isn't an MD5
  of the file or its parts. Nothing to change while the tracker's own packs load; noted in case a later pack check
  needs it.
- **Shed roofs (r53, r57).** When the Lot maker offers a shed roof (style 1), it needs roof walls on both short sides
  and the long side through corner B (all 14 shipped sheds), on the roof's level, as `gable_ends` does for gables.
  A hipped shed (2) walls its high side only, shortened by a length r57 couldn't settle. Hipped, mansard and the
  pack styles have none. r57 confirms 94263b9's rule for gables and tall gables over 265 shipped roofs.
- **Bin pictures (r58).** The five pictures are right: instance 0x35CA0000 + 4 × level, + 1 with walls up, + 2 the
  roofed view, and 0x35CA0002 is the one the bin card shows, so a better picture there is what players see. A lot
  with an upstairs needs 4 × level and 4 × level + 1 for it as well. The game keeps them until the lot is built on
  or bought into and saved.
- **Wall graph version (r59).** The writer keeps the templates' version 2 graphs; the game ignores their stored size
  on load and saves version 3 with 2 × WRLD top + 1 levels (3 for a one-storey made lot). Harmless. To keep it
  tidy, write version 3 with WRLD top + 1. Open: S13 (version 3 at 1 and 2 levels) went to 2 and 3 on its second
  save.
- **Made decor (17 Dec sitting).** Each made decor wears its own ground shadow (one soft oval, 8-bit alpha, d33f3f3).
  Made decor on a table: check in the game that its base sits on the top (the sitting saw it "partly sunk", most
  likely the old shadow's blobs). Start 3 passed both: one soft shadow, base on the top.
- **Left over from the 17 Dec sitting.** (1) S10's shuttered window is in the saved lot as the game's own model on
  its wall, but nobody has seen its shutters from outside yet. (2) The S4 Live mode hang was most likely the door's
  stale second place (fixed in 3d6ef63; a plain Sim in a fresh S4 and the made Sims in a game house both passed):
  the full 4.2 redo, the made family moving into a fresh S4 and walking through its door, is still to do. (3)
  Selling back a made table shows §0 on an unoccupied lot, so its refund needs a family's lot. The quit crash at
  Sims2EP9.exe+0x56798e is the Legacy game's own (18 of 23 dumps on this PC since 10 Dec), not the tracker's.
- **19 Dec sittings: two-tile things and roofs.** A bath standing free hung the game after a family moved in (r97:
  every one of the 28 baths in the shipped lots has a wall across one short end). The same bath with its end on a
  wall showed, was used, and saved and reloaded with no hang. The Lot maker now refuses a bath without that wall and
  Lot check catches one in an older lot (`lotthings.END_WALL`). `MULTI_PART_THINGS_IN_GAME` and `THINGS_IN_GAME`
  on in 8.23 (night sitting: a copied Base door gave the game's door menu and a Sim walked in and out through it). Beds, armoires and barbecues also stand against a wall in every shipped copy, but nothing shows
  the game needs it, so they're left free. Roofs still don't draw (gable ends only), on levelled and on flat ground
  alike, so the levelling isn't the cause; next, compare a written roof with a game-built one placed the same way.
  **Night sitting:** the game's own gable beside ours shows and hides exactly alike (drawn with the Roof tool, or one
  floor up in Live with walls up; hidden on the ground floor and in Build one floor up with the hand tool), so there
  was no fault: `ROOFS_IN_GAME` on in 8.23 with a Lot maker tip. A made end table bought at its price took a lamp on
  its top slot like the game's own end table and came back after save and reopen: `MEASURED_IN_GAME` on and OBJD out
  of `cc_check.AWAITING_GAME_TEST` in 8.23 (a Sim eating at one not watched). Decor from a photo now has its own
  switch, `DECOR_IN_GAME`, still off. `LEVEL_GROUND_IN_GAME` stays off: a levelled lot stood right on 19 Dec, but no
  wall has yet been built on one in Build mode and saved and reopened (tonight's wall was on a flat lot).
  **Late sitting (19 Dec, 22:30-22:51):** lot A (room over the bump, levelled) placed from the bin; Build mode added a
  wall and a 2 x 5 floor beside it; saved, back to the neighbourhood, reopened: all there. `LEVEL_GROUND_IN_GAME` on in
  8.24. A made jug bought under Decorative > Sculptures at §60 ("Environment: 2"), put down in lot A, saved, and still
  there after a full restart of the game (lot value up by §60): `DECOR_IN_GAME` on in 8.24. Upstairs: stairs added in
  Build mode to B2 (bath at wall, two storeys), the game cut the hole; the Cookes (one Sim) moved in for §8,921; Julien
  walked in, up the stairs, stood on the upper floor and came back down, but **the game stopped responding on Save**
  (one core busy, 514 MB flat, nothing written for over a minute: the 19 Dec afternoon hang's signature, that time
  just after moving into lot B). Dumps `sit-19dec-late\B2-save-hang-1/2.dmp` with the lot as moved into. One-storey
  made lots with a family (Ac, 19 Dec night) saved fine, so the hang follows the two-storey lot: `UPSTAIRS_IN_GAME`
  stays off, for research (what the second storey's records lack when Sims are on the lot). A Sim eating at a made
  table wasn't tried: end tables have no eating place in the game (Sims put things down on them), so a made low table
  by a sofa would be the check.
  **r98 and r99 (19-20 Dec):** a fully game-built two-storey room with the same stairs took a family and saved; B2 with
  the game's stairs and a family hung on saving with nobody upstairs. The full dumps showed why (r99): the Lot maker
  listed each thing's lead before its parts in ObjM 1 (the game lists the parts first for 6,909 of the 7,065 door parts
  in the Legacy copy's lots), and "College - Dorm Room - Is Sim X's?" walks the doors in that order, jumping back to a
  part's lead, so it went round B2's door for ever. Not the second storey: one-storey lots with doors had the same
  order and were lucky. Fixed in 8.25 (place_things lists parts first, strip_things refuses the other order). Still
  open: 156 door parts in 53 of the game's own lots are listed after their lead, and why those don't hang (r99 asked).
  Next sitting: A-r99-1 (B2 made again, game stairs, a one-Sim family, save with the Sim outside, downstairs and
  upstairs) and A-r99-2 (lot A with a family); `UPSTAIRS_IN_GAME` goes on only after A-r99-1.
  **Sitting 20 Dec (01:20-01:35, 8.25):** A-r99-1 passed: B2 made again, the game's Simple Structure Staircase (the
  stove sold to make room), Julien Cooke moved in; saves written with him outside (twice), downstairs, upstairs and on
  leaving, the game answering throughout. A-r99-2 passed: lot A with the Goodies, two saves. All saved lots keep
  parts before leads, except 4 game-made parts in the upstairs save, which saved fine. `UPSTAIRS_IN_GAME` on in 8.26.
  **r101 (20 Dec):** those 4 were leftover XMTO records of a deleted jump rope whose ids the game reused; read by
  definition (XMTO only for a multi-tile OBJD), all 340 Legacy lot files store every part before its lead, so 8.25's
  order is the game's own and no Lot check warning is needed. Done 20 Dec: `lotthings.offers` now picks each id's live
  record by its definition (`studio_server._objd_tiles`: 11,649 OBJDs from every pack's objects.package and the stuff
  packs' SPObjects.package, about 2.5 s once), and place_things copies that record only. On the 60 shipped bin lots
  this offers 4,201 things instead of 3,868 (334 single things a leftover XMTO had hidden); one is held back, EP4
  lot 6's two-tile paw door, as a leftover XMTO there belongs to Santa Cookies, whose definition isn't in any
  objects package (not sure, so not offered). Two modular stairs in Base lot 12 lose a leftover part, but stairs aren't
  offered. place_things gives new ids above every record's id, so it never lands on a leftover.

## Interface changes (owner chose "all as recommended", 21 Dec 2026)

The 52 items from the four interface reviews of 20-21 Dec (every screen, every function, a first-time player's view
and the editing controls) are in `docs/interface-choices/interface-changes-21-dec.html`, each with its
recommendation. The owner chose all 52 as recommended. They're built in batches, a release after each, item 16 (a
bug) first. Choices that depend on each other are built together: 2 with 17, 30 with 36, 18 with 19, and 4 after
1 and 7.

Done: all 52.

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
- **Lots:** things aren't held to every building rule (levelling, some checker gaps).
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
- **Children's dances:** the game has its own child clips (`c-solodance-*`, `c2c-slowdance-*`), but Scene's moves
  list doesn't offer children at all yet; add them with the moves list for children, not before.
- **The rave's electric sphere and the fire dance's sticks:** the clips play, but Studio has no sphere object and
  draws no sticks or flames, so a fire dancer's hands hold nothing.
- **Tired dancing without the game running:** since phase 3.3 a Sim whose Energy is under 25 in the Live link looks
  tired in rave and couples dances. With the game closed there's no Energy reading, so nobody looks tired; Scene
  has no Energy setting of its own.
- **Dance skill:** done in phase 3.3. Each Sim dances at their own hidden dance skill from the save ("Each Sim's own,
  from the save", the default), and "N for everyone" keeps the old whole-dance setting as an override. The earlier
  note here was wrong: the tracker did read the token (`hidden.dance`), Scene just didn't use it. A Sim whose
  hidden skills weren't read dances at 5.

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
- **A photo Sim's own facial hair in the game** (P2, 30 Dec 2026, `FHAIR_IN_GAME`, off): written and checked, with tests, and waiting for a Legacy sitting.
  To look at: a full dark beard, a grey one and stubble on light and dark skin, in the Sim Bin, Create-a-Sim (listed under facial hair) and play, close up
  and from the side; an adult who becomes an elder; then Undo. Until then they go in with the nearest of the game's own, and the window says which.
  On an elder a dark one read from the photo is greyed, as the game greys their hair (2340); the player's own colour is kept. If the game's goatee can't be read they go in with the nearest, and are told.
  Not with hair in a colour of its own: the game takes off facial hair made for another hair colour.
- **Earrings in the photo** (P5, 30 Dec 2026): hanging ones have no close match in the game (none in plain gold or silver, none for men), so they're only offered. A black stone gets a clear one, as the
  game has no black. The window never says there are no earrings: hidden ears often read as bare. About one in five is missed, mostly in dark photos or among curls.
- **A solid beard on a photo Sim in the game** (P9, 30 Dec 2026, `SOLID_IN_GAME`, off): written as the game's own bearded Sims have theirs, checked for an adult and an elder, with
  tests, and waiting for a Legacy sitting. To look at: a long beard and a wide one, in the Sim Bin, Create-a-Sim and play; talking and eating; looking down (does it go into the chest?);
  in a high collar; whether it keeps its shape after a birthday (it turns grey) and after a change to the face. Until then they go in with it painted on the face, and the window says so.
  Not with hair in a colour of its own, as above. The game's longer beard (`amfacebeardlong`) isn't used: no catalogue entry in any pack lists it, and the full one stretches as far.
- **Facial hair that stands out from the face** (P2): short beards and moustaches are painted flat. Making them in 3D from the photo was tried (P6) and wasn't worth it.
- **Facial hair by its outline (Phase 4b item 10, 15 Dec 2026; done another way in P2):** measured on drawn men and not adopted. It found more
  light stubble, which the colour suggestion leaves out on purpose so clean-shaven men stay bare, and chose the
  style worse when there was facial hair (38 of 48 against 46). Labelled real photos of stubble would be needed to
  try it again (STAGE_LEDGER).
- **Age lines in the game (Phase 4b item 12, 15 Dec 2026):** Studio draws them, and since 8.06 Put in the game puts
  them in with face details (`AGE_LINES_IN_GAME` on after the short sitting: an adult wore them right; an elder not
  seen yet). Reading their strength from the photo was measured on FairFace and is too
  weak to set (STAGE_LEDGER); sharper labelled photos could be tried.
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
- **Find online: closer custom content from Mod The Sims (Phase 4b group 2c, 15 Dec 2026):** switched on 15 Dec
  2026 (`ONLINE_ON` in studio_server, `PHOTO_ONLINE` in scene.js) after release "models-1" was published and the
  model was got from its real address (107,147,842 bytes, SHA-256 matching) and Find online read the real sites in
  the page; What's new lines above. In the photo window, Find online… beside Hairstyle and
  Clothes (and for glasses when the photo shows some) reads Mod The Sims' Sims 2 listings at the pace its robots.txt
  asks, ranks the cover pictures against the photo with SigLIP 2's picture half (8-bit weights, run in the page; still
  the best of the models re-measured on 159 cover pictures, numbers in STAGE_LEDGER) and lists the ten closest; Add
  runs the usual Add from Mod The Sims steps, the Phase 4c gate and Undo. The model (107 MB, SHA-256 pinned in
  `MODEL`) is fetched on the first "Get the model" click from the tracker's own GitHub release "models-1" (owner, 15
  Dec 2026), with its Apache 2.0 credit in `studio/vendor/onnx/LICENSE-siglip2.txt`. "models-1" holds
  `siglip2_b16_224_img_w8.onnx` and `LICENSE-siglip2.txt`, published as a pre-release on the owner's yes (15 Dec
  2026). It must never be marked latest (the updater takes the latest release's zip). Try the closest 3 on them
  (block B): their downloads go into a holding folder (`<studio>/online/trial`, never the game's; at most 4 files and
  150 MB a try, files named for the Sim's age and sex and meshes first), are unpacked with the Add steps' guards and
  looked inside by the deep check, then drawn on the Sim from a trial index (`face3d.overlay_index`, a trial planner
  with its own model, textures and lists: the shared index, its caches and the main planner are never changed) and
  ranked with Find the closest's own hairstyle and outfit searches. Wear puts one on; Keep runs the usual Add
  (checks, Install, the record and Undo); closing puts back what they wore unless the worn one was kept, and empties
  the holding folder (it's emptied at start too). Saving is refused while they wear one not kept. An outfit whose mesh
  is another download says so. Checked on the scratch copy against the real Mod The Sims (hair: the three closest all
  ranked and drawn, one kept; clothes: a mesh-less item named). Look in other places too reads LeeFish (its Sims 2
  Bodyshop and CAS galleries), the Internet Archive (its search API; whole-site archives over 100 MB and adult titles
  left out) and, for clothes, Around the Sims 2 (moved to aroundthesims2.com; its lists for the Sim's sex and age),
  each after its robots.txt and at its own pace (5, 2 and 3 s), from those sites only (`online.other_get`). Their
  items join the ranked list with the site named, link-only (no Add, not tried on): checked against the real sites
  (clothes: 80, 30 and 28 items; hair: 5 and 8, an Internet Archive recolour ranked third). SimFileShare, Sims
  Graveyard, Garden of Shadows, Sims 2 Artists, Medieval Sims and Sims Workshop stay links. Glasses are rare on Mod The Sims (about one item a listing page), so their panel
  reads ten pages and keeps items by title.
- **3D faces' mesh cache followed Downloads (done 17 Dec 2026):** the face model (`face3d.FaceModel.meshes`, and
  the photo check's `_unfilled_model`) kept every mesh it had loaded, and "not found" too, until the tracker
  restarted. Now `Planner._index_changed` drops, on a new index, the meshes looked for and not found and those the
  new index finds somewhere else; the rest are kept, so the game's own heads aren't read again. Face regression
  (hashes) identical. Find online's try-on never added entries to it.
- **Find online: Installed instead of Keep (done 17 Dec 2026):** an item tried on again after it was kept (or added
  from Mod The Sims another way) offered Keep, and the list offered Add, which ran the Add steps over it again. Both
  now say Installed, matched by the Custom content page's record of where each Downloads file came from
  (`studio_server.installed_pages`; a file taken out since doesn't count). Something installed by hand without a
  link to its page isn't known.
- **Face details in the game (Phase 4b group 2b, 15 Dec 2026):** a photo Sim's skin marks and age lines are made
  into one make-up item of their own (`face_details`: a copy of the base game's plain blush, uuface_makeup, with their
  picture laid in place of its texture, so it shows on children to elders at the blush layer, adults included). Put in the game makes it
  (recorded in the made folder, so Undo and sharing work) and the saved Sim wears it in place of any blush, but only
  with `DETAILS_IN_GAME` on. Legacy copy test, with the owner at the PC: a photo Sim with a mole, freckles and age
  lines put in; check Create-a-Sim lists the item with the blushes, the saved Sim wears it at adult and elder, the
  marks sit where Studio drew them, and the file loads with the game's own blushes still there. Switched on in 8.06
  after Sitting A and the short sitting (`DETAILS_IN_GAME`, with `AGE_LINES_IN_GAME`). Also check (16 Dec) a mole placed by hand on the
  face and the shadow under the eyes (Medium) sit where Studio drew them, the shadow soft-edged and not a band.
- **Likeness round 7, brows only (27 Dec 2026):** 30 pairs: Combed won
  23 to 7 (second go; the first was about the browline). `PHOTO_BROW_PICK` is off for good, for the release after 8.87. Round 6 turned down sliders past the menu range, so the photo
  limit stays 1 (STAGE_LEDGER).
- **Glasses and jewellery colours (Phase 4b group 2, 15 Dec 2026):** switched on in 8.06 after Sitting A (glasses)
  and the short sitting (an earring): `accessories.ON`, `ACCESSORIES_IN_GAME`, XMOL out of
  `cc_check.AWAITING_GAME_TEST`. Built switched off first. On the scratch copy
  389 of the 394 game items offered make a file the checker passes (4 textures the reader can't decode, 1 texture name
  clash, both refused). Legacy copy test, with the owner at the PC: make a colour of a pair of glasses and of an
  earring, check each is listed in Create-a-Sim after the game's own, worn and drawn right (frame recoloured, lenses
  as the game's) at each age it's for, and saved with a Sim; then switch all three on. Not drawn on a Sim in the
  maker yet (shown flat).
- **Skin tones of the player's own (Phase 4b group 3, 15 Dec 2026; switched on in 8.11):** listed under Custom Skins
  with their icons and worn right on an adult on the Legacy copy (17-18 Dec), and the owner judged the look, so all
  three switches are on. Still not tried in the game: other ages and a baby inheriting one (next sitting).
  Built switched off (`skins.ON`,
  `SKINS_IN_GAME`, and `cc_check.AWAITING_GAME_TEST` holding SKIN back in MadeFolder.save). Legacy copy test, with
  the owner at the PC: make one Not genetic and one On the scale; check each is listed in Create-a-Sim after the
  game's own with its icon, at every age, a Sim wearing it saves and loads, and a baby of a Sim wearing the Not
  genetic one and a game-tone partner gets it; the owner confirms the look. Then switch all three on. Afterwards: a
  photo Sim wearing a made tone through Put in the game (`savedsim` writes only the game's tones 1-5, and the
  checker's saved-Sim tone rule allows only those), and making it quicker (17 Dec 2026: the shared DXT encoder and mip levels written out with byte-identical output,
  proved on all 33 textures of a real tone and by test_texcore's plain copies; a tone now takes about 30 s
  rather than 60 s on this PC).
- **Hairstyles made to a photo (Phase 4b group 4, 15 Dec 2026; switched on for 8.07 after Sitting B):** built switched off (`hairstyles.ON`,
  `HAIRSTYLES_IN_GAME`, and `cc_check.AWAITING_GAME_TEST` holding models and mesh nodes back in MadeFolder.save). A
  made hairstyle is the photo Sim's game style copied with its bones, three groups, layers and both shaders, its
  points moved to the face-on outline and then the turned one. Legacy copy test, with the owner at the PC: make one
  for an adult woman and an adult man from photo Sims with a turned photo; check each shows in Create-a-Sim's hair in
  every colour, follows the head through walking, dancing and lying down, doesn't flicker, keeps its look from far
  away (the far mesh is named as the game looks it up, unconfirmed until then), survives ageing up, and Undo takes it
  out. Then switch all three on. Afterwards: other ages; photo Sims saved before 15 Dec need their photo read again
  (Find the closest) to keep the outlines; of the game's 140 adult styles, 126 pass the checker as made, 10 fail as
  their plain recolours do, and the top hat and crown are refused until their Legacy test (`GAME_SLIPS_IN_GAME`).
- **Hairstyle from several photos (13 Dec 2026):** turned photos are now laid on hairstyles turned the same way
  (bench only). Searching a face-on and a turned picture together found the style no more often than face on alone
  (STAGE_LEDGER), so the photo window still searches one photo. Each photo Sim keeps the outline of the hair seen in
  each photo (`look` in the photo Sim); hairstyles made to a photo (Phase 4b group 4) use the face-on and turned ones.
- **Custom colours, make-up and marks in Put in the game:** a photo Sim's custom skin, eye and hair colours, custom
  make-up and skin marks are drawn in Studio but written into the game as the game's nearest own colours, without
  the custom make-up or marks. Each needs its in-game test on the Legacy copy first (README Known issues).
  - A skin tone made in Studio (17 Dec, built; switched on for 8.14 after the 18 Dec sitting: Sim Bin, a child made
    from two of them, teen and elder in Create-a-Sim, moved in, saved and loaded; a baby born in the game still to see): the saved Sim wears it.
    The premade's description, skin part and face material take the tone's family, the face layer is its face
    texture, and the bald head, face, bare top and bare bottom it wore become the tone's own parts (matched by age,
    sex, kind and fitness: Body Shop's copies have their own category and flags). `check_saved_sim` takes a tone
    that isn't one of the game's only with that face texture in `Downloads\Sims 2 Tracker made` (CLAUDE.md's safety
    section says so). Matched for every age, sex and game tone tried on the Legacy copy's premades. Downloads tones
    and undone ones still go in as the nearest game tone. Legacy test, with the owner at the PC: the saved Sim
    listed in the Sim Bin in the tone, placed in a family, played and saved, a birthday, a baby with a game-tone
    Sim; then Undo of the tone with the Sim in the family (the game should fall back with no error, as for Body
    Shop skins removed; if not, Undo must warn while a saved or placed Sim wears it). Then switch it on and change
    README's custom colours line.
    Sitting 18 Dec (after 8.12): a Sim in a made tone loads in Create-a-Sim wearing it (Custom Skins, selected);
    placed in a family, a birthday and a baby still to do. The sitting found the tone silently left out when the Sim
    was put in straight after the tone was made (the 3D index hadn't read Downloads since); fixed, Downloads is now
    read first (test_a_tone_made_a_moment_ago_is_found).
- **Custom glasses and jewellery from Downloads:** the glasses and jewellery menus come from a table made once from
  the game's own items (`tools/make_accessory_table.py`: each item's mesh, mask and materials). A Downloads item has
  no row there, and finding its parts means reading its own records, which can't be tried without real custom
  content on this PC. (P3, 30 Dec 2026: colours made in Make for the game are offered, as they keep the game's mesh.)
- **Made glasses and jewellery on a photo Sim in the game** (P3, 30 Dec 2026, `MADE_ACC_IN_GAME`, off): written and checked, with tests, and waiting for a
  Legacy sitting. To look at: a woman in made thin rims and one in made sunglasses, in the Sim Bin, Create-a-Sim and play, saved and loaded, and older; then
  the made file taken out of Downloads, to see what the game shows. Until then they go in with the game's own colour.
- **Glasses in the photo's shape in the game** (P8, 30 Dec 2026, `LENS_IN_GAME`, off): written and checked at four ages, with tests, and waiting for a Legacy sitting. To look at: a
  round pair and a large square pair on a woman and a man, from the front and the side, in the Sim Bin, Create-a-Sim and play; how round they look; whether they keep their shape after a
  birthday and after a change to the face in Create-a-Sim or plastic surgery. Until then they go in with the game's own shape, and the window says so.
- **A necklace on a photo Sim in the game** (P7, 30 Dec 2026, `NECKLACE_IN_GAME`, off): written as the game's one premade Sim with a necklace has it, checked, with
  tests, and waiting for a Legacy sitting. To look at: a woman and a girl in chains and a man in a pendant, in the Sim Bin, Create-a-Sim and play, saved and loaded, after a
  birthday, in a high collar and in clothes for something else. Until then it's left off, and the window says so. Only those Create-a-Sim lists are offered: the rest are sold
  in the holiday shops or found.
- **Frames that can't be made in the photo's colour** (P3): the game's thin frames have no catalogue entry of their own, and its thin rims for men and teens
  are a plain colour with no picture. Both would need new rules in the checker. Aviators are never suggested: too few openly licensed photos to set a rule by.
- **A better hairstyle pick (phase 2, 2.4):** tried and not adopted. Weighting the fringe, the sides or the crown,
  and forgiving a small shift at the outline's edges, moved the game-portrait hair exam by one to four right-first
  answers in 66 on the tuning half, against the 10 points asked for (numbers in STAGE_LEDGER). What's missed is mostly
  buns and braids at the back, which a front picture can't show, and short men's styles whose outlines are nearly the
  same; a better pick needs more than the outline (the hair's own texture, or a side picture).
  Measured again on 13 Dec 2026 on 274 FairFace portraits with Microsoft's Hairmony length labels (research use only,
  deleted afterwards): the picked style's length (how far its outline reaches below the chin) matched the labelled
  length (short, chin, shoulder, longer) in 71% on the held-back half and was within one in 97%. Nearly all the misses
  are shoulder-length hair taken as longer or the other way round: the outline's grid ends a little below the chin, so
  it can't see the difference. A taller grid would mean remaking every hairstyle's outline, so it's left as it is.
- **Earrings, eyeshadow and blush from the photo:** eyeshadow and blush readings didn't separate made-up faces from
  bare ones (0.70); earrings need 40 or more labelled photos to judge (0.70c has under 40).
- **Look-alike scores on GameFaces:** left on the old face model (reason in STAGE_LEDGER, "3D plan B"); moving it
  re-ranks every pair and nothing measures whether the new order is better.

## Phase 3.3's light: what wasn't measured (13 Dec 2026)

- **"As in the game" light for the seasons and Overcast:** day and night were matched to Legacy screenshots of the
  Contender lot in summer (8:00, 12:00, 17:00 and 22:00; `GAME_FIT` in `studio/web/scene.js`). Spring, Autumn,
  Winter and Overcast use the game's own tables with day's fit, not checked against the game. Snow and rain speed
  were checked on this PC only (heavy snow adds about half a millisecond a frame; at most 480 drops, half on Light
  quality), not on a slow PC.

## Waiting on a later turn (3D plan C: lots)

- **Doors with two leaves, and the grandfather clock:** the game's door clips key only the right-hand leaf, so
  French, sliding and closet doors keep still (their own clips, such as o-slidingdooropen, weren't tried). The
  clock's pendulum is weighted to a joint by number and nothing found names which node that is (1.05).
- **Things the game moves only while used, and textures that turn or grow:** sprinklers, stereos playing, TVs
  showing a channel and fireplaces burning need the game's state for each, which a lot's records don't say plainly;
  a material's TfAnimRot and TfAnimScale (the game's stdmatuvanimation set) aren't drawn.
- **Things in another thing's slot whose slot can't be named:** since phase 3.5 they stand on their container's slot
  node (research E5). The node is worked out from what saved lots show, not from the container's own SLOT resource;
  where no single node fits and the record has no fresh lot-space place, the thing is left out (on the Legacy lots:
  about one in four, nearly all inside game helpers or with no container record).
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

- **Readings from the game's scripts, built 18 Dec and held back** (research r81-r87; `sims2data.SAVE_READINGS`,
  tests/test_savereadings.py). On: pets' commands (the table Live link 21 reads, already matched in game), and after
  the 18 Dec sitting 3 (evidence in the plan chat's notes, sitting3-18dec): `pension` (Luis Aspir's career panel
  "$657", the save 657), `bff` (Luis Aspir's six pairs counted down one a Sim hour from 48, then "Best Friends Forever"
  in game and bit 0 of value 9 set on each), `days_off` (Victor Aspir's 15 hundredths showed "Vacation Days: 0", so
  whole days rounded down, labelled "Vacation days" as the game does). On after the 18 Dec evening sitting (plan chat's
  next-sitting.md): `benefits` (Elizabeth Aspir, F001, bought "Slower Need Decay - Social and Comfort"; the token in
  real saves is 0x33E355C0, not r86's 0x33E3E1C0, so the reader found nothing until that was fixed; values[1] was
  0x1000 as r88 said), `pet_habits` and `pet_traits` (Porthos Roseland's Simology panel matched: Genius, Hyper,
  Friendly, Finicky, and three learned behaviours on the good side; Danny Crittur wasn't checked, as pets can't move
  into a house on their own, so "a negative habit is the bad one" is still inferred). The same sitting fixed
  `_secondary_aspiration`: Elizabeth picked Knowledge and the token held the single value 32, so it's values[0].
  `witch_title` on after the 18 Dec late sitting: the Cordials' relationship cards (E001) read "Phoebe Adams the
  Infallibly Good Witch" and "Frances McCullough the Atrociously Evil Witch", as the tracker does.
  `life_states` on after Sitting C (20 Dec, plan chat's sitting-c-20dec.md): Make Vampire on Cara Cara read Vampire,
  the cheat's Bigfoot read Bigfoot, and Strangetown's Grand Vampires and the witches read as before; a pet that ran
  away wasn't seen in game (r91's bit, from the game's code). The game's own octagonal end table logs
  "TSAudio ... Modifier(destsurface) String does not exist" when something is put on it (it has no string table
  148, the surface sound type); made end tables copy it as it is, so they log the same. Left as the game's own.
  Off until a sitting compares each with the game's own panel, then switch it on and add a What's new line:
  - `shop`: a shop's first rank-up (table 1 "Reward Points" 1, r85);
  - (`life_states` done, see above) a vampire with the smoke off, Bigfoot, a pet that ran away, if one turns up. r91 settles all three
    from the game's code (0x4 alone is Vampire, 0x200 Bigfoot, 0x80 a runaway); optional quick check: testing cheats,
    Shift-click the mailbox, Force Make a Bigfoot, save. With the switch on, every shipped save reads the same as now
    (Strangetown's 4 vampires, Riverblossom Hills' 2 PlantSims; no Bigfoot or runaway). The 18 Dec late sitting got
    testing cheats on (Ctrl+Shift+C sent as scan codes) but Shift-click still didn't reach the game, so it's by hand;
  Not built: the business record BNFO (no save with a business), the
  witch's saved own name (table 7: always the Sim's own name in English).

- **Open for Business takings and pets' learned commands in Live** (7.56 audit; research r64): built in Live link 21
  and off (`live.EXTRA_READS_IN_GAME`, which writes "extra 1" into want.txt). Sitting check, Legacy copy: on an Open
  for Business lot, Live's Business line against the game's ledger; a pet taught a command, its Knows/Learning line
  against the pet's panel (r64 infers 1,000 = learned); and the save before and after a session with pets is the same
  apart from play (reading `NeighborDataTable.new` is inferred not to add a table). Then switch it on. **Switched on in
  8.11** after the 18 Dec sitting: a pet's learned commands matched (1,000 = learned, one lesson = 129) and a new home
  business's zeros matched. Still to see: a business's takings after real sales.
- **Sim Bin pictures of a photo Sim put in again (r49, 18 Dec sitting):** the 8.10 file-name tag didn't help: three
  saved Sims showed other Sims' pictures, and the game drew no new Sim Bin picture. Saved Sims written from one
  template share its resource keys, the likely match; asked of research (files in the plan chat's notes, r49-18dec).
  Research r74 (exact): the picture is keyed on the Sim's group, and the game gives a 0xFFFFFFFF saved Sim a group by
  load order (0x6F000000 + n), so each Sim showed the picture an earlier one left in its slot. Built off
  (`savedsim.OWN_GROUP_IN_GAME`): each Sim and each change written in a group of its own (0x7F000000 plus 24 bits of
  a hash of its name and contents) on every index entry and own link in its part lists; names and links inside the
  records keep 0xffffffff, as the premades'. The checker takes either. Legacy test: put a Sim in, its own picture in
  the Sim Bin, load them, change them, put them in again and see the picture change. Then switch it on, update
  CLAUDE.md's saved Sims line and README's Sim Bin known issue.
  **Legacy test, 18 Dec early morning (switch on in a scratch copy only):** passed for the pictures. Ana (pale,
  blonde) and Ben (dark, black hair) each showed their own clothes, hair and skin in the Sim Bin; Ana changed (red
  hair, darker skin, green eyes) and put in again showed her new look; an old-style 0xFFFFFFFF Sim beside them still
  showed someone else's. But the face in each own-group picture is drawn blank (dark, no features), where the game's
  own saved Sims show faces; loaded in Create-a-Sim their faces are right. Asked of research; left off until it's
  understood (a blank-faced picture may still be better than another Sim's: the owner's call).
  Research r76: the nine scene-graph names (CRES, SHPE and its two mesh node names, the two mesh nodes, the two
  meshes, the material) still began "#0xffffffff!", where the premades write their own group ("#0x7f336337!"), so the
  face shape couldn't find its meshes for the picture. Built (still off): `in_group` writes the Sim's group into those
  names (same length; links stay 0xffffffff); the checker takes the file's own group in names and refuses a mix.
  Next sitting: a changed Sim put in, their face in the Sim Bin picture, unchanged in Create-a-Sim, then moved in,
  played, saved and reloaded with the face still right (research reads the character file's names after).
  Sitting 18 Dec after 8.12: with the names fixed, the Sim Bin still drew the face blank; everything else passed
  (Create-a-Sim, moved in, saved, reloaded). Research r77 suggested the three links inside the face records (the
  model's to its shape, each mesh node's to its mesh) take the own group too; built off, but in the game the Sim Bin
  then crashed as it opened (r78: the model found, its shape not, read through null). Taken out again, with a test
  that the links stay 0xffffffff and the checker refuses own-group links. Research's next try (r78): own group only
  on the description, its part, catalogue entry and part lists, the face records exactly as the game writes them
  (index, names and links 0xffffffff), one Sim, CASThumbnails before and after. If that still draws no face, it's
  the owner's choice: the game's own layout with r49's wrong pictures, or own-group Sims with faceless pictures.
  That layout is now built (off): the Sim's own records (description, baked face, skin part, catalogue entry, part
  lists) in its own group, the face set (model, shape, mesh nodes, meshes, material) and the part list's link to the
  model at 0xffffffff, names and links included; the checker takes only that or the all-0xffffffff Body Shop layout.
  **Switched on for 8.13** (owner, 18 Dec) after the sitting passed (r80): pictures with faces at every age and with
  a made tone, head pictures, moved in, saved and reloaded, a changed Sim put in again, files added and taken out.
- **Live link 22 (r73, 18 Dec 2026):** built and on, but the quit from a lot without a crash dump still to be seen
  in the game (first the one-minute check with the Live link taken out). Live link 23 (r75) adds 2 s of quiet after a
  long frame, a 2 s check after a cancelled leave and the last_held trace. **Sitting, 18 Dec early morning:** with
  the Live link taken out, one quit from a lot left no dump; with Live link 23, five quits from a lot (two without
  saving, three saving, one after a cancelled leave, two at top speed) left none either. Every last_held line came
  through at the next start; one caught the save itself (a 1.09 s frame, nothing asked after it). The cancelled leave
  showed last.txt wasn't emptied once play went on (fixed, with a test). Live link 22 itself wasn't tried in the game,
  so 8.11 alone isn't proven.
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

## Chosen by the owner (12 Dec 2026, Part 9; released in 7.84)

From the Part 6 research (notes G1-G6) and Part 8. Proof: `tools/expected/part9-owner-choices.txt`.
- **The aspiration meter from the save** (person data 160): "Aspiration level: Gold (at the last save)" on the Sim's
  page and an "Aspiration: ..." line per Sim on the household page, in Live's own words and thresholds (`aspWord`).
- **Permanent platinum** (person data 84, value 0x2, not 0x4 as first written: the game's flag 2 counts from 1, and
  0x4 is part of a vampire's 0xC; see the README): "Permanent platinum" beside the Lifetime Want, and a Permanent
  platinum view and filter. No Sim in the Legacy copies has it yet: an in-game check (fulfil a lifetime want in the
  Legacy copy, save, and look for 0x2) would confirm it.
- **Age in Sim days** (person data 92 with the countdown and the bar): "52 Sim days old" on the Sim's page and an Age
  in days column, off at first. (Since 8.52 without a day added per stage: the game's own figure.) Left out where person data 92 isn't the game's own sum for the stage (many premade
  Sims) or the countdown is out of range.
- **Amounts and categories in want names** (moved from "Waiting on game research"): "Buy $category at least $$int"
  holds a value such as 10045 that isn't known to be money, so the owner chose to leave such numbers out ("Buy something pricey");
  real money wants keep "§N" ("Earn §5,000").

## Game stability check: later, each only with the owner's yes

The design is in `docs/STABILITY_PROPOSAL.md` (mock-ups in `docs/stability-proposal/`); the research with every
source is `stability-research.md` in the plan chat's shared notes folder.
Object error logs, the Legacy Collection's crash dumps and memory in use while playing were built on 12 Dec 2026
(not released yet; their What's new lines are above).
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
