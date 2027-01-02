# Sims 2 Tracker Studio

Studio is part of releases, switched on, since tracker 7.83 (before that it was hidden: stage 1). It has five parts:
Faces, Babies, Scene, Create a Sim and Create. Faces and Babies open in the side drawer; Scene (and later the two
Create parts) fill the window.

## Trying it

- **Scratch tracker:** `py tools\scratch_server.py <scratch folder> --copy-saves --studio --port 8811`.
- Studio is on when this folder is present and either the copy is a release (the build writes
  `studio\switched-on.txt`; `tools\build_portable.py`, `studio_files()`) or the tracker is started with `--studio`
  (or `S2T_STUDIO=1`). Copies run from these source files stay classic unless asked.

## What's new

- **New Sim, Copy a Sim, outfits for each occasion, wider sliders** (N1 to N4, 2 Jan 2027; `server_parts/new_sim.py`, `server_parts/copy_sim.py`,
  `web/scene/new_sim.js`, `web/scene/copy_sim.js`). All four are the photo Sim's own record and window, so everything that works on one works on the others.
  - **Wider sliders** (N4): each of the 57 sliders was drawn at both ends at 1.5 and 2 on every age and both sexes, alone and with others, and looked at for eyes, lids, teeth, lashes
    and hair coming through. `SLIDER_REACH` has each end's reach: about 75 of the 114 hold at 2, most others at 1.5, a few stop at 1. Scene's own are `EXPRESSION_REACH`. A record takes
    -2 to 2 (`SLIDER_LIMIT`), Create-a-Sim itself 1.5 (`GAME_LIMIT`), and what's drawn is what goes in. The photo fit stays within 1.
  - **New Sim** (N1): the photo window with no photo (`photoDialog(from, true)`). `randomFit` takes one of the game's face templates part of the way and each slider by the spread real Sims have
    (`face_prior.json`), never past 1.
  - **Copy a Sim** (N2), `POST /api/studio/copysim`: reads the Sim's character file and gives a record, which isn't kept until Save. `copied_face` fits the stored face by the sliders; where every point is
    within 0.15 mm that's all there is (about four Sims in five). Otherwise the record has the nearest ordinary fit and the ID of the rest (`shape`), a file of its own in `<data>/studio/shapes`: how far each point
    of each of the game's 24 stored faces is from what those sliders make, packed (58 to 80 KB). It's drawn and written on top of the sliders at every age (`GameFaces._shape`'s `rest`,
    `savedsim.face_shapes`). Glasses and jewellery are known by their meshes, as the game keeps them without their names. 15 random Sims copied, written and read back: near faces
    within 0.19 mm, no checker problems.
    (2433) A teen girl wears the women's face texture, so `face3d.character_info` files her own layers under teen by the material's age; a file with no face for the Sim's own age (BJ Ryan, Creon Nigmos) gives the
    nearest it has. Full beards and handlebar moustaches, and glasses from before the packs, are shapes a copy can't wear, and are said (`unread_pieces`). (2434) The dead ancestors in the game's own family trees
    (51 in Pleasantview) have no body: `GET /api/studio/copysim/none.json` names them (about half a second) for the list to leave out, and ⋯ > Copy this Sim says so, with no Try again.
  - **Outfits** (N3): `wears` in the record, `{kind: [top or full outfit, bottom]}`; `savedsim.make` writes each kind beside the everyday one, as the game lists its own Sims', and the checker wants a whole set for each.
  - A record with a shape, an outfit for an occasion or a slider past 1.5 makes a shared file version 3, which 9.14 and older say is from a newer tracker.
  - On in the game since their Legacy sitting of 2 Jan 2027 (`OUTFITS_IN_GAME`, `OWN_FACE_IN_GAME`; docs/HISTORY.md).
  - **2432:** the game lists a hairstyle again, by the same name, in the family of each hat or pair of earmuffs it goes under, and a Sim given a part of such a family is given the hat too. `savedsim.hat_families` finds
    them (a part with flag 2), and `pick_hair` takes everyday parts first, then the style's own family, then those without a hat. On 1,864 copied saves' Sims with the game's hair: 174 got a hat's hair before, none since.
  - **2430:** `savedsim._far_offsets` added each slider once for every triangle corner in its far-detail mesh, five to ten times too much, so every photo Sim's face was exaggerated from a distance in the game.
- **Hair from a photo** (29 Dec 2026; `hair_helper/`, `hairkit.py`, `madehair.py`, `server_parts/photo_hair.py`, `web/makerhair.js`): into the game
  while `PHOTO_HAIR_IN_GAME` is on (since 30 Dec 2026, after five Legacy sittings). Its files are the GitHub pre-release models-3. Four steps:
  1. The page finds the face (MediaPipe) and the hair (the selfie model, on a square 10.4 eye-widths across), guesses the kind of hair by SigLIP 2 against phrases
     (`hair_words.json`, `tools/hair_words.py`; only where that model is on the PC), and sends three 1,024 PNGs: the photo, how surely each point is hair, and what each
     point is (1 face, 2 hair, 3 the rest, 0 behind, 9 outside the photo).
  2. `hairkit.Kit` runs `hair_helper/hair_make.py` in the hair maker's own Python (3.12; numpy, OpenCV, SciPy, scikit-image, ONNX Runtime with DirectML), below normal
     priority, one at a time: TripoSG makes the whole head's shape from the cut-out photo (`hair_shape.py`), which is lined up with the game's head by its eyes, nose and
     mouth as YuNet finds them on drawings of it (`hair_fit.py`); the hair becomes a volume in a 3 mm grid, then a solid cap, a skin and three layers of see-through
     strands with the photo's colours (`hair_finish.py`, `hair_strands.py`), carried to every age's head by the faces' shared triangles (`hair_head.Carried`).
  3. The shape is often a hollow shell thinner than the grid, open at the neck. So the surface is followed by how small the model's answers get, not only where they
     change sign; its outside is found from the box's edge, with a place that has skin above it and on all four sides taken as inside; and a smooth surface round that is moved
     onto the model's own. Before this, one head's face couldn't be found at all.
  4. `madehair.build` makes the package: at each age a copy of one of the game's own styles (CRES, GMND, SHPE and the Create-a-Sim entry renamed as `hairstyles.copies`
     does), with the made meshes, groups and pictures; one family for all ages, elders in grey, and the far mesh without its loose strands. A name with the number of
     something of the game's steps to the next (`free_name`: one hair in sixteen was refused for it, and another lost an age). It's checked by the made
     hairstyles' own rules, unchanged, and `tests/test_gamebytes.py` builds one from the real game's files. An age the game has nothing to copy for is left out.
  - **The game's style** (measured on more than 80 of the game's hairstyles; none of its pictures are copied): broad painted locks 2 to 3 mm across, light down the middle, warm in the
    shade, a lit band over the crown and a pointed, ragged hem (`hair_strands.locks`, `Finish.painted`). About 4,100 to 5,300 triangles, the insides counted; the game's have 140 to 2,500.
  - **No loose hair:** strips are tucked into the hair, `hair_mend.joined` clears what isn't joined to the rest in each picture, and `hair_mend.swept` looks at the finished hair from
    round about, level and from above, and clears what stands apart. On sixteen heads the worst view of any showed under 0.2 square cm loose; the game's own styles show 0 to 0.9.
    A sharp corner of the hair on the cheek is cleared too, and so is a tuft up to 16 mm high that reaches more than 5 mm forward with bare face above and below it
    (`corners`, `tongues`; 2333).
  - **What the photo doesn't show:** hair cut off by the photo's edge is carried on below it (`reach`); a lost side or back is filled in from the rest, to one even hem, with no hole
    or ledge (`curtain`); an afro is made round, both sides nearly alike (`ball`). The photo's own hairline, fringe and locks are kept where it shows them (`hair_fit`).
  - **From its Legacy sitting** (29 Dec 2026): all sixteen styles were listed with their pictures, worn at every age looked at, bent with the head and rested on the shoulders in a dance, and were
    kept after saving and coming back; the game's logs named none of them. Four faults were seen and mended after it:
    - an elder's grey was hard black and white, and blue from red hair: `madehair.gone_grey` makes the game's own soft silver (measured on 32 of its styles), and leaves white hair alone;
    - ears came through close hair on Sims whose ears stand out further than the plain head's. `over_ears` holds hair 7.5 mm off an ear it covers, which hides nearly all the game's 30 or so face
      shapes' (the ears-out slider at its end still shows), and clears an ear the photo shows; with short or tied-up hair, if one shows both do (`hair_fit.show_ears`);
    - rough patches on the back of long hair were the cap coming through the skin, the two being simplified apart (`sunk`, `lifted`);
    - the inside of the head showed at the nape, where the scalp cut the corners of the head's own open edge (`tucked` starts at that very edge).
  - **From its second Legacy sitting** (29 Dec 2026, late): all four mends held, at every age looked at, the boy's teen included. Mended after it, and seen right in the third:
    - on hair that shows an ear the room showed through a slit beside it. The game draws a surface from its outside only, and the scalp leaves out triangles by an ear's root, so `tucked` is now
      38 mm wide; and behind the ears, which a Sim's features carry outwards, it goes on 9 mm deep under the face. Drawing both sides never shows such a hole;
    - triangles of the skin that no painted lock reached were plain patches, or notches in a hairline: `Finish.patched` paints them as the hair above or below them.
  - **The photo's way round** (30 Dec 2026, after both sittings, which missed it): made hair came out as a mirror image, a side parting on the wrong side. The game's x runs to the left seen
    from in front (`r_hand` is at +x), and the maker, its drawings included, had it running to the right as a photo's does. `hair_head.head` now hands the head on the way round a
    photo shows it (`hair_head.seen`), everything is made on that, and `hair_make` turns the finished hair back. Seen right in the third sitting.
  - **From its third Legacy sitting** (30 Dec 2026): the way round, the slits by the ears and the plain patches were right at every age looked at. It found the strands had been inside out from the
    start: their triangles faced inwards, so the game showed only the smooth skin from outside, and strands only where you look in behind the hair. Every drawing and measure here showed both
    sides, so none of them could tell. Mended after it, and seen right in the fourth:
    - the strips face outwards, and `hair_math.draw` leaves out what faces away, as the game does (`facing`);
    - a look in behind the hair, by a temple or under its ends, went through to the room (400 to 2,200 square mm in a view of long hair). `hair_mend.lined` gives every strip an inside, and
      the skin one wherever it's needed; at most 31 after it on the heads and ages measured (77 on grown-ups since the fourth sitting's mends, in one view of one style: a sliver by the ends);
    - strands that can be seen have to lie right: they're kept off an ear that shows (`off_ears`), and a thin one that reaches out of a short cut is cleared (`spikes`), though not a flat
      lock of the hair's own skin.
  - **From its fourth Legacy sitting** (30 Dec 2026): the strands showed the right way out at every age looked at, and moved with a Sim on a lot. Mended after it, and seen right at the fifth (30 Dec):
    - on tight curls the strips stood out as lighter patches on a softer, darker skin. An afro's strips now wear the very pattern of the skin under them (`spread` says what lies under each dot
      of a strip's picture, `fuzz` is both's), as dark as it; other strips come in over the first third of their length (`BEGIN`), and loose plaits only below the crown;
    - slivers of face came through at the temple of a dark bob. Sims' faces differ most beside the brow, the cheekbone and the cheek: four in five of the game's shapes for women stand out there
      by up to about 4 mm, and the hair lay 1 to 2 mm off the plain head. `clear` holds hair that falls beside the face 3.2 mm further off there (`ROOM`, `beside`); hair cut above the ears or tied up
      lies flat, as the game's does;
    - a sharp corner of the hair's own skin on the cheek is cleared below the brow (`corners`), but only where it's seen square on with the face beside it: edge on, a broad lock looks as thin.
  - **From the main chat's check of it** (30 Dec 2026): the page loads Scene's scripts itself before it looks for a face (`Studio.sceneScripts`; 2323: opened without Scene, no photo could
    be read). Left while a hair is being made, it asks nothing and shows that hair again on coming back, or once the page is opened afresh, done or not (`unseen` in `hairkit.status`, until
    `view.json` has given its picture; 2324), or says why it couldn't be made (2328). The photo and its two cut-outs go once a hair is done, and what the tracker closed on half way goes when it next looks (2325). The page's
    picture is drawn from what's written for the game, as the game will show it, with all of a wide style in it (2326, 2327).
  - `tests/hair_checks.py` holds these and the last two to made-up shapes, run in the hair maker's own Python (`S2T_HAIR_MAKER`; skipped without it).
  A shape is kept with its hair, so Make it again with another kind takes about a minute without the card. Put it back goes by `made/photohair/<sha>.json` (the styles copied
  from). The download's files are listed in `hair_kit.json` (`tools/hair_kit.py`; made with `tools/hair_model_export.py`), each kept only if its size and SHA-256 match.
- **Do this with that** (E8; 28 Dec 2026, for the release after 8.91). The right-click menu's **Do**: 16 things to do with furniture or a thing in both hands and 8 to do standing with something held.
  - **Where it comes from:** the game's animations carry events that say which thing is put on which point of the Sim, when, and posed by which other animation (`clip_events` reads them; `tools/studio_doings.py` lists them
    for any part of a name). `server_parts/doing_with.py` holds the tables made from those: what goes in the hands (`USE_HELD`), the pieces that aren't seats (`STATIONS`: easel, piano, drums, exercise bike, treadmill,
    punch bag, telescope, DJ booth, pottery wheel, hammock), and what the page lists (`DOES`, `HOLD_PLAYS`). A row shows only where the game has the animation for that age: children have no drums, decks, bike, treadmill,
    telescope, pottery or magazine; toddlers and babies have none of it.
  - **Where the Sim goes:** the clips play from a point in the piece's own file (`route_easel_0_n` and the like, or the seat it holds them at), the drums from the piece's middle. Nothing is placed by eye. Standing up from a chair at a table now goes beside the chair (it was into the table).
  - **What the game adds while it's used:** the easel's canvas, and the pottery wheel's clay, which is a part of the wheel in a plain colour. A hammock's ropes are cut out by their picture.
  - **The page** (`scene/do_with.js`): uses what's there, then the lot's, then adds a piece; a table is put under a meal where the chair has none. All in one step of Undo. On furniture's list has the same pieces to add,
    and Hold has **See them move**. A piece like that is for using, so it isn't offered under Sit down on and a Sim dropped on it doesn't sit.
  - Things stay as they are while the Sim moves: the drum kit's cymbals, the treadmill's belt and the bike's pedals don't. In the page only; nothing goes into the game.
- **Quick sits and weak extra photos** (28 Dec 2026; 650, 640, 658). A sit is copied as one from 0.8 s (`S3.SIT_RUN`, 12 frames), not 1.2: no new mistakes on the sitting set, where 9 frames
  read 279 more dancers as sitting. No real clip of a quick sit was found, so that's made-up bodies. Another face-on photo that is dim or smiling (`leftOut`) is left out of a photo Sim's face and says so on its
  card; it still counts for hair, clothes and colours.
- **The closest hairstyle by its look** (637, 28 Dec 2026; `scene/hair_match.js`, `HAIR_BY_LOOK`). The outline can't tell a bun from a crop or braids from
  long hair. Where Find online's picture model (SigLIP 2's picture half) is on the PC, the hair in the photo is compared with a drawing of every hairstyle on the plain head, in
  brown, face on and part turned; without it the outline decides as before, and the Hairstyle box offers the model. What the drawings share is taken off them, and Find online's
  usual photo off the photo. On 78 photos the right style (labelled by hand; adults only) came first for 33 and in the first five for 74, where the outline had 14 and 55; for buns,
  braids and men's short hair 18 and 44 of 46, where it had 4 and 26. On portraits of 123 of the game's own elders, teens and children it's better or level for elders (26 and 45 of 69; 18 and 39) and
  teens (16 and 27 of 36; 13 and 28) and a little worse for children (4 and 15 of 18; 6 and 18). No photos of real children, teens or elders, hats or downloaded hair have been tried. The
  game's own 256 come worked out (`web/hair_looks.json`, made by `tools/hair_looks.py`; again if the model or the drawing changes: `test_studio` wants its model to be the one fetched).
  A Downloads style takes about 3 s the first time, the twelve likeliest by outline a search, and is kept in `<data>/studio/hairlooks.json` under its file's size and time.
  A photo Sim already made keeps the hairstyle it has.
- **Bald on top, by the outline** (2399, 1 Jan 2027; `bareTop` in `scene/photo_sim.js`). Without the picture model a man nearly bald on top was given an Afro: the game's bald styles have no hair to lay
  over the photo's, so they score nothing, and a big style touching a few stray hairs came first. Where the photo clearly shows a bare top and no style's outline fits (under 0.36), the game's semi-bald
  style comes first if hair is seen at the sides, else its bare one, with the other next. Women and teens have no semi-bald style, so with hair at the sides their list stays as it was. Clearly means at least 80% of the top is skin, no more than 3% is hair, and it's at least 0.6 as colourful as the forehead: the
  segmenter takes white hair for skin, and that's how the two are told apart. A black and white photo can't be, so it's left alone. Set on 368 openly licensed photos, mostly men: 20 get a bald style now, 16 of them
  bald or balding (the first man's photo only checked it). Then on 483 FairFace men it wasn't set on: 10 do, seven bald or balding, one with a receding hairline, and two wrong (a grey-haired man side on and a torn poster; the outline had them wrong before too). None of 456 FairFace women does (one did until the line about women and teens: dark hair, side on).
  Every other photo's list is as it was. With the picture model on the PC nothing changes: it had found that man the semi-bald style already. A brown-toned old photo isn't told apart, so a white-haired man in one can be given a bald style
  (one in 375; by outline alone he had dreadlocks). Children have no bald style in the game.
- **The photo's glasses** (P3, 30 Dec 2026; `scene/glasses_match.js`, `web/glasses_looks.json`, `tools/glasses_looks.py`, `server_parts/made_glasses.py`).
  - **The nearest pair:** a strip round the eyes, levelled and in grey, goes through the picture-matching model (when it's on the PC; the plain pair otherwise, as before).
    A rule set on photos under open licences tells rimless, thick, thin and round frames apart; sunglasses are set against drawings of the game's own. Of one shape's
    colours, the nearest to the frame's. Never aviators.
  - **The frame's colour:** the thinnest thing crossed by short lines over the bridge, below each eye and out from the corners, with over half of the skin's hue taken off,
    since a thin rim picks it up. Reflections still fool it now and then; the maker opens on the colour, to change.
  - **Glasses in the photo's colour…** starts Make for the game from the very pair they wear. The Sim keeps the game's look (`acc`) and beside it the made one's
    family (`macc`), known by the game's model it kept. With the file gone, or at an age it isn't for, they wear the game's colour.
  - **In the game:** `worn.item`'s `made` puts the made material and family on a saved Sim; `cc_check` wants that material in a file in Sims 2 Tracker made.
    `MADE_ACC_IN_GAME` is on since its Legacy sitting (31 Dec 2026).
- **Eyeshadow, eyeliner and blush in the photo's colour** (P4, 30 Dec 2026; `scene/makeup_colour.js`). A button each under In the game, only for a kind the player has already picked: a
  bare face reads as a colour too, so nothing is suggested. The lids, less the lashes, give the quarter furthest from the forehead's colour; the lash line its darkest quarter; the cheeks their reddest part,
  and nothing where they're no redder than the forehead (`MK_REDDER`: the window says it couldn't be read). The change from bare skin is made stronger by how see-through the kind is (`MK_SHOWS`). It starts
  Make for the game from the very item they wear, whose name in the game's list is its picture's less "onlynewmakeup" (lipstick's too: those started from Classic red before). Looked at on the 23 make-up
  portraits with a face found: blue, green, teal, red, orange and black lids came out as they look; one purple shadow on a turned face came out near black.
- **The photo's earrings** (P5, 30 Dec 2026; `scene/earring_match.js`, `web/earring_looks.json`, `tools/earring_looks.py`). Each ear in view is cut out upright, the whole of it and the lobe
  close up, and goes through the picture-matching model (when it's on the PC; nothing is said otherwise). A small reader on its numbers says if there's an earring, which kind and which metal. The surer
  ear decides. Studs and hoops go on with Glasses and jewellery; hanging ones are offered with a button. A stone's colour is the patch by the lobe that isn't skin and stands by itself (hair runs off the
  cut); a clear one where none is made out. The reader is the research chat's; make a new one if the model or the cuts change.
- **Necklaces** (P7, 30 Dec 2026; `tools/make_necklace_table.py`). A fourth menu in `accessories.json`: the eight looks Create-a-Sim lists, by age and sex. They have no mask, so
  they're drawn as the game made them and move by their own bones (neck and chest). In the game a saved Sim carries no piece of one, only its key at the end of the jewellery's own place and its
  family in the face material's list (read from EP6's premade V001_User00000, the only one who wears one); `worn.necklaces` writes that and `worn.necklace_worn` allows only a necklace just read
  from the game, for the Sim's age and sex. `NECKLACE_IN_GAME` is on since its Legacy sitting (31 Dec 2026). The table's materials also have the game's alpha test now (a fifth number): chandelier, fan
  and shell earrings were drawn as solid plates.
- **Glasses in the photo's shape** (P8, 30 Dec 2026; `studio/lensshape.py`, `scene/lens_match.js`). The game's own pair with only its points moved: the lenses
  take an outline of 16 distances, how far apart they are, how low and how thick the rim is, all in parts of the distance between the eyes' outer corners, so it fits every age. Those
  corners are at one place in the texture on every one of the game's heads. The rim keeps its place round the lens, the bridge and arms follow it, the ears' ends stay, the lenses' own curve is
  kept, and the pair comes up to 1 cm forward where it would cut into the face. The first outline is the closed line round both eyes that best keeps to thin lines and edges the two lenses share;
  the player sees it on the photo and moves it. Where the photo's reading found no glasses it starts from a plain outline (2346), with a button to look anyway. Kept with the photo Sim as `lens`, with how far
  to one side they sit in the photo (`side`); a saved Sim opened again has its photo looked at for glasses when the box is ticked, not before (2350). `LENS_IN_GAME` stays off: in play the game draws its own frame (Legacy sitting, 31 Dec 2026).
- **The photo's facial hair** (P2, 30 Dec 2026; `scene/beard_match.js`, `web/beard_looks.json`, `tools/beard_looks.py`, `server_parts/photo_beard.py`).
  - **Read** at fixed places of the head's own face texture, found on the photo from its face points: seven parts a side, each one's lightness, colour and grain against the bare cheek. Rules set on
    labelled photos say if there's any, then some or full at the moustache, chin and jaw; the sides of the mouth, under the lip and the cheeks follow by colour. The hair's colour is the darker half
    of what's found (the paler where it's paler than the skin), moved to the light the Sim's skin is in. A face turned right away isn't read.
  - **Missed:** none seen is said under Facial hair, with what to choose (2351). A full beard in warm or dim light can score as none, its jaw being no darker than the shadow there. "Every part of the lower face
    far darker than the cheek" finds it, but over 1,009 faces it found shadowed clean ones more often than beards, so it isn't worn unasked: it only makes As in the photo a full one (`FH_WHOLE`).
  - **Made ones' colour:** Facial hair and Brows in the photo's colour use this reading (`beardMadeRgb`), a brow the middle of its darkest sixth (2349). The older ones took in skin, so black hair on dark skin came out pale.
  - **Kept** with the Sim as `fhair` (each part's thickness, and the colour), beside the nearest of the game's (`beard`), which is worn where theirs can't be.
  - **Painted** hair by hair by the server on men and elders, in the place of the game's, always the same for the same facial hair; nothing of the game's artwork in it. Its stubble is as strong as the
    game's (mean cover 0.10 to 0.39 for its four; ours 0.10 at 0.22, 0.23 at 0.45, 0.44 at 0.6). Grey on an elder unless they were one in the photo, and then too when what's read
    is dark (2340, `beardGreyed`). The cheeks' hair stops at the jaw line where the jaw is bare (2338).
  - **In the game:** copies of the game's goatee in all five hair colours with this picture in each, under one family ID (`_fhair_into_game`, 2353: the game finds the one for new hair by it, grey at the birthday that makes an elder; with none it takes the beard off), one file for every age, the family's mark in each name so a set made again after a change of colour doesn't clash (2354); if it can't be made they wear the game's nearest, and the player is told. `FHAIR_IN_GAME` is on since its Legacy sitting (31 Dec 2026).
- **A solid beard in the photo's outline** (P9, 30 Dec 2026; `studio/beardshape.py`, `server_parts/photo_solid.py`, `scene/solid_match.js`). For one too thick or long to paint: the game's own
  full beard (`amfacebeardfull`, men, adults and elders) with only its points moved, so it goes on moving with the mouth. Kept with the photo Sim as `solid`: how far below the eyes it ends, and how wide it is at
  the mouth, a third and two thirds of the way down and near the end, in parts of the distance between the eyes' outer corners. It stays by the lip and cheeks, never goes inside the jaw, and no point goes past
  what the saved Sim's checker takes (`MOST`). The outline is where the people finder's "face" ends below the mouth: it counts a beard as face. One that ends `SOLID_LONG` below the chin is worn unasked;
  one with no hair read by its colour at the chin or jaw is offered with a button instead (2344, `solidOffer`), and any other is the player's choice. The painted one is kept beside it (`fhair`, `beard`) for where the solid one can't be. In the game it's a piece like a pair of glasses (`worn.py`), as the game's own bearded Sims have
  theirs. `SOLID_IN_GAME` stays off: in play the game draws its own beard's shape (Legacy sitting, 31 Dec 2026).
- **Clothes by shape, then in the photo's colours** (P1, 30 Dec 2026; `scene/clothes_match.js`, `scene/clothes_colour.js`, `server_parts/clothes_looks.py`).
  - **By shape** (Match the shape, whatever its colour; off unless ticked, remembered): the picture model compares the photo's body, legs and whole figure, in grey on a plain square, with a drawing of each
    outfit worn (a top with a plain bottom, a bottom with a plain top). How much of each arm and leg is covered counts too (`SHAPE_COVER`). The colours of one shape are one choice, the nearest to the
    photo's shown. The game's own 552 adult shapes come worked out (`web/clothes_looks.json`, made by `tools/clothes_looks.py`; again if the model or the drawing changes); others are worked out as they're met, 40 a
    search, and kept in `<data>/studio/clotheslooks.json`. Without the model, or the hips in the photo, it goes by colour as before and says so. Measured in the ledger.
  - **In the photo's colours:** `whatWorn` samples the clothes along the body, arms, legs and feet, however the person stands; `clothColours` groups them; each garment (E16's parts) takes the main colour of its
    part of the body, the next garment there the next colour. A full outfit is divided at its own waist (`garments.waist_of`, sent with the plan) where the photo's top and bottom differ. It's shown on their Sim
    with Make for the game's own preview, made by its own route, then worn. One colour a garment: no patterns or prints.
    Tights and the shadows painted on the skin, the wide see-through parts with little colour, stay as the game has them in every clothes recolour (2335, `garments.on_skin`), and a bottom
    all of one colour is divided from its boots where their colours differ at the join (2339, `garments._at_boots`).
  - The clothes exam takes `shape: true` (`StudioBench.outfitsExam`); read `styleFirst`, as a shape is one choice.
  Styles that come in the Sim's hair colour are put first, each style has one place, and the game's own goes before a Downloads one that scores the same (2203); the other
  colours a style has in Downloads are in the menu under it. A Downloads colour that's only nearest to theirs doesn't count as theirs (2249), and choosing a hair colour puts every style in the list in it.
- **A photo Sim's hair goes into the game in the colour shown** (2201, 2202, 2214, 2218; after 9.01). The very part chosen goes in, with its own custom hair colour on the Sim, where the game's brown went
  in before for a style shown in caramel. A custom colour chosen for them comes first where the style is made in it; where it isn't, the page says the hair colour was left out, and
  their brows and beard are picked without it, since the game takes off ones made for another hair colour. A style Put in the game can't write yet (a kimono wig) comes after every one it can, but for
  a bald one, and says so under the list once chosen (`hairsInOrder`, 2272). Read back from the files written with a real set of custom colours in Downloads.
- **The writing in a picture into Simlish** (28 Dec 2026; `web/simlish.js`, opened by maker.js under Your own picture). PaddleOCR's PP-OCRv4 text finder
  (4.7 MB, Apache 2.0, `vendor/onnx/ppocr_v4_det.onnx`, pinned by hash, run in `ortworker.js`) says where writing is; it can't read it. The letters' strokes are painted out from what's round
  them (coarse to fine, with the grain put back) and letters of our own alphabet go in, the same height, weight, colour and slope. Neither the game's lettering nor any font is used. It
  isn't a translation, and nothing leaves the page. A picture takes under a second. On ten pictures (`Simlish photo samples (28 Dec)`): screens, angled signs, notice boards and plain shop letters
  good; curved writing comes out as straight runs; outlined letters on a busy background, carved letters and a crowded street of shop signs rough. The window says so, and each piece can
  be put back. Lines close together are held apart (`apart`). Since 9.01 each box is grown while the letters' strokes go on past it (`whole`: tall letters left bits outside the box; 36 made-up titles now leave under
  0.3%, 2 to 12% before), a see-through picture is read on white or black, whichever its letters show on (`flat`), and one solid shape such as the sun isn't taken for writing, nor soft shading for faint writing (`lettersIn`, 2247).
  Heads are found first with the photo Sims' face and pose models (`heads`, a worker each), and what's on one is left out if it's soft, and starts as it is, to be clicked, unless it's a crisp row much longer than it's high, a title over someone (2246, 2256). Large soft pieces, and large ones touching a head that aren't crisp, start as they are too. The first try, soft edges alone, also dropped small real print (2245): 13 of 39 lines on a trail board. Checked on 165 portraits, not picked on them: 14 still have something changed, most of it real writing on clothes, 46 before. After 9.02: a soft row on someone, or a short word the finder is surest of, waits for a click where it was dropped (2277), and a crisp row of thin strokes is told as too faint to change, however faint (2278); 12 of the 165 changed, 54 with something held back. The real picture
  is kept with a draft and with a painting put in the game, so its own writing can still be put back (2208 to 2210, 2222). Only a picture put on something in Make for the game has it: not Scene's backdrops, a table's finishes or decor from a photo.
- **The capture helper: twice as quick, several people, dark videos and a camera that turns** (28 Dec 2026; `capture_helper/studio_body.py`, run by
  `studio_export.py`). GVHMR's own models put together another way: people found in batches, each person's pictures cut out once for both big models, those two in bf16 with
  PyTorch's own attention (never fp16: a graphics card error in 6 of 9 runs), and no preview films. 8 s of video: 37 s, where GVHMR's demo took 104 to 120 s. Someone in clear view is within
  2 to 14 mm of the demo's body; in a crowd the boxes round them differ a little and so does the body, neither one better. If it stops, it's run again in ordinary precision and says so,
  then by GVHMR's demo (`--old-way` goes straight to it, one person only).
  - **Several people:** those clicked, or as many of the clearest as there are Sims. Five took 97 s with hands, 8 s of video. Each model is loaded once and works through them one at a time, so
    it needs no more of the card's memory. Two who pass in front of each other can swap; the copy box's Swap puts it right, with their places and hands. Someone out of the picture for half a
    second or more has nothing in those frames, as in the window. Over a cut each is followed into the next shot, and no two Sims are given the same person: whoever is missing from a shot has nothing in it (`choose_people`, 2204, 2205).
    A person's numbers count together, as the finder often gives someone a new one: only what's there for under half a second is passed over (2241: the first mend passed over anyone whose first number in a shot
    was short, and their Sim copied someone else). One Sim with nobody clicked goes through the cuts too (2242), and any number of shots will do (2243). On 6,000 made-up clips with somebody clicked, nobody was on the wrong person for a second. With nobody clicked, anyone at least 60% as large as the smallest of those followed can be who it was before the cut (2254); on made-up
    clips with more people than Sims, 6 of 150 still changed over with sizes 40% apart, and a third or more when they'd moved a place along. Clicking them is surest. A chair taken for a person for a moment isn't given to a Sim (2261), and a passer-by isn't taken for someone who's back within a second (2262). The answer's version 2 is {"people"}; one person is still version 1, and Studio reads both.
  - **Who is who** (29 Dec 2026, `capture_helper/studio_who.py`): until now people were followed by place alone, so a number that changed hands, or two people changing places at a cut, put a
    Sim on the wrong person. Now everyone is looked at every 9 frames by the two small models the music video maker uses (OSNet-AIN and OSNet, on the processor, only where more than one number was
    found). A number whose looks before and after are unlike (under 0.82) is split. After a cut someone is taken for the same person at 0.77 and up, and only if they're no less like them than like anyone
    seen beside them, the likest first. Otherwise they aren't in this shot, or, where there's no choice to make, they're whoever is nearest, as before. Both are told to the player ("doubts" in the answer),
    and so is a match with less than 0.06 to spare: Check them for people picked, See the next one otherwise.
    - Counted on eight stretches of six Commons videos with everyone marked by hand, frames on the right person, on someone else, and missed: one person picked, 22,061, 15,178 and 3,879 before, now
      27,620, 1,700 and 3,265; up to four picked, 21,722, 9,836 and 4,172, now 28,118, 794 and 3,126; nobody picked, 15,773, 5,529 and 1,855, now 17,427, 651 and 2,249. On two stretches
      nothing was set from: 6,734, 6,966 and 1,840, now 8,883, 1,995 and 1,971; four picked 6,771, 3,988 and 2,113, now 8,883, 1,107 and 1,971; nobody 3,329, 1,394 and 168, now 3,865, 112 and 126
      (though how the people to follow are chosen when nobody is picked was compared on these two as well).
    - **Whom to follow when nobody is picked:** after a cut, the largest by all the shots they're plainly in, not by their one longest number. Two dancers in a room, a cut to a man on a court and back: he had the second Sim,
      and one dancer none; now both dancers are followed. Someone not found going on but found coming back from the next shot is there, with no doubt left.
    - The counts hardly move with the bars anywhere from 0.72 to 0.80 (the same person) and 0.78 to 0.86 (a split). Most of what's still wrong is a shot with one other person in it, which is told.
    - **In the window** (`web/scene/looks.js`, 29 Dec 2026): the same two models, run in workers, the same rule and bars. `bodyPoints` still matches people by their clothes as it goes, and `whoIsWho` puts the numbers right
      at the end, a shot at a time: a number that changed hands is split, pieces of one shot that are never there together and look alike (0.87) are made one, then who's who after the cut. Someone clicked keeps their number
      where they were clicked. Only where there's a cut or a second person, so one dancer alone costs nothing. The music video maker keeps its own way.
      A cut's time falls between two of the frames read, and the browser may show either there, so each cut is first put on the frame the picture changes most, one either side
      (`cutsToTheFrame`, as the helper's `sharpest`), and no one is looked at in a shot's first or last frame: a stranger before a cut had the look of the person after it (2306), and someone was split at one (2307). Two cuts put in close together are never moved side by side (2318). A click in a shot names whoever was being followed there from the start of it, not only from the click on (`sameBefore`, 2317), unless either number was clicked earlier in the shot (2320). Next or Done at a click that found no one takes that click away (2321).
    - The same marks, 15 frames a second. Five stretches with cuts: up to four picked, 1,114 right, 683 wrong and 3,340 missed before, now 2,205, 174 and 2,716; nobody picked, 3,523, 775 and 2,624, now
      3,943, 246 and 2,430. The two unseen stretches: 279, 174 and 1,521, now 467, 3 and 1,485; 1,462, 427 and 905, now 1,845, 60 and 801. Three stretches without a cut: picked 969, 411 and 2,132, now 1,023, 229 and 2,207;
      nobody picked 2,114, 324 and 1,636, now 2,314, 360 and 1,554, so there it's level (more found, the same share wrong). The window still misses far more people in a crowd than the helper.
    - What it costs: in the helper 0.3 s for each second of video with two people there, up to 1.6 s in a crowd; in the window about 9% more on two dancers.
    - **The Smooth and fix recheck** (29 Dec 2026), the owner's six copies (three lindy, three club), the sitting clips, jumpstyle, You da One and Hiplet. The helper follows the same person in every one, the same boxes, so the same
      body. In the window six of the eleven come out the same frame for frame. The way they face, club: 0.35 before and 0.27 now, 0.19 both, 0.33 and 0.36; lindy: 0.31 and 0.30, 0.46 both, and in the third the person seen
      longest is now someone else in the crowd (0.42 and 0.48). Nobody the wrong way round for longer than before by more than 2% of a clip, sitting read the same but for 16% of one lindy, and that lindy's planted feet slid 27 cm a second before, 1.2 now.
    - The Market model has the usual picture scaling inside it: given pictures already scaled, it says everyone is alike. People in matching clothes and crowds stay hard.
  - **A dark video** (its light parts under 60 of 255) is brightened up to 6 times, only for finding people. A clip darkened to 6% came within 34 mm of the bright one's body, 53 before.
  - **A camera that turns:** the body comes as the camera sees it, so the Sim turned with the camera. The background round the people is matched with the shot's first picture, and a turn over 4
    degrees is taken back out, shot by shot. A 30 degree turn put into a clip was found within 1 to 2 degrees, and the dancer's place within 4 cm; five clips with a still camera
    weren't touched. GVHMR's own follower, tried first, adds up its slips: it had two of those turning. A camera that travels is left alone.
    If the background can't be followed at all, the body is fitted as with a still camera (1594).
    A cut is put on the nearest frame of the 30 a second the helper works at, then on the sharpest change beside it (2206): one frame late, and the turn after it was lost. The turn found is sent with
    the answer, so "Turn them round" reflects them as the camera saw them (2207).
  - **Its own folder** (2239): each run works in a folder of its own in the PC's temporary files, taken away however the run ends; one a crash leaves goes at the next run.
  - **The Smooth and fix recheck** (28 Dec 2026), ten clips the new way and GVHMR's demo's: the way they face 0.2 to 2 degrees apart on average (jumpstyle 7), no one the wrong way round
    before or after Smooth and fix, the lindy's real turns kept, sitting read the same in 99% of frames, planted feet after it 1.2 to 8.0 cm a second (demo 1.2 to 8.4). 40 to 74 s where the demo took 89 to 179.
  - **The extra fitting step** (`nudge` in `studio_body.py`; on, the owner's yes: "Yes, put it in"; `--no-fit` leaves it out, for comparing). Each joint is turned a little onto the points found in the
    picture. Judged by YOLOv8x-pose, which neither GVHMR nor the step has seen, the body is 6% closer on jumpstyle, 15 to 24% on the sitting clips and You da One, 19% on Hiplet, 42% on the lindy (the club
    clip was too dark to judge). That's in the picture: nothing measured says whether depth is better. Only the joints are worked out, not the skin: 1.4 s for 8 s of one person, 2 s and 0.12 GB for a minute of six (the
    skin would have needed about 20 GB). If it stops, GVHMR's own body is used, with a note in the log. GVHMR's demo (`--old-way`) doesn't have it.
    - The Smooth and fix recheck with it and without, eleven clips from the same runs: they face the same way (0.5 to 2.4 degrees apart), no one the wrong way round, the real turns kept, sitting the same in 97 to 100% of
      frames, none under the floor. As first built, planted feet slid more (5.4 cm a second after Smooth and fix, 4.2 without), so a still foot is now held still (`still`): 5.0. Seven clips are level;
      Hiplet 16 against 12, jumpstyle 9 against 6.5 and You da One 9.5 against 8 are a little worse, and a small change in the step's strength moves a clip by up to 2.4 either way.
    - **What its numbers were picked on** (1595): Wikimedia Commons clips only, never Pexels. `still` = 2,000 on eight parts of five videos (lindy hop, chair stand, jumpstyle, You da One, Hiplet), each video counting once:
      the body stays 1.73% of its box off the points (2.72 without the step), planted feet 16.2 cm a second before Smooth and fix (15.9 without, 60 with no hold). From 2,000 to 8,000 it hardly matters, so the gentlest.
      Keeping near GVHMR's own answer (4) was the gentlest of three tried on Hiplet and jumpstyle, all but level. The rest (6, 4 and 40, 2, 80 steps of 0.02, half a metre a second) were set by hand and not tuned.
      The Pexels club clip is only a check.
    - **A camera that turns** (1596): the feet are measured with its turn taken out, by the same rule as above (`camera_back`), as a planted foot crosses the picture then. Clips with a known turn put in, planted feet without the
      step, held as the camera sees them, and now: sitting 30 degrees 13.3, 20.5, 13.3 cm a second; sitting 60 degrees 10.0, 12.7, 9.2; lindy 60 degrees 19.9, 55.9, 19.6; You da One 40 degrees 17.6, 33.7, 20.0; a real long jump
      followed over 134 degrees 14.6, 16.9, 14.8. A still camera's clips come out the same to the last digit.
      Not a full cure: through the whole helper, with a cut in it too, that You da One clip's planted feet still slid 24 against 16 across the floor, mostly in a few single frames. Smooth and fix wasn't run on these. Where the camera moves but its turn isn't found, feet can still slide a little more than without the step: on a dance 41.1 cm a second against 38.0, a long jump 5.9 against 4.9, a man walking away 56.0 against 49.1 (measured before this change).
    - **Feet held to the ground beside them** (`ground_by`, 29 Dec 2026), for shots whose turn wasn't found, the camera still or not. The ground within a height and a half of someone's feet is followed from each
      frame to the next, everyone left out, and a foot is held to it (`hold`) while GVHMR says it's down and its ankle is seen in the picture. With the feet out of the picture (a lindy hop filmed to the thighs), what's
      beside them is other people, and holding to that was worse. The step's own hold on a still foot stays: without it, feet slid two to three times as far in depth.
      - By the ground matched afresh between pictures a third of a second apart, which neither hold is steered by, planted feet slid over the ground in the picture 8.7, now 4.7 cm a second (a dance in Paris, the camera in
        someone's hand), 14.2 and 10.3 and 40.5 and 24.6 (three street dancers), 6.8 and 4.1 (You da One), 2.8 and 2.1 and 1.8 and 1.2 (sitting). `hold` = 6,000 was picked on Commons clips; three Pexels clips are only a check.
      - On the scene's floor the gain is much smaller: over the same moments both ways, after Smooth and fix, 12.9, now 11.3 cm a second on average on the eight clips it touches with enough to go by, none of them worse. Smooth and
        fix does most of it already. Where the camera travels with someone, their Sim still travels too.
      - With the turn found it was no better (three made-up turns: one better, two worse), so those shots are left to the hold above.
      - The Smooth and fix recheck on 23 clips: facing within 0.7 degrees on average, the real turns kept, the lindy's misread the same, sitting the same in 98 to 100% of frames, none under the floor. 1 to 2 s more.
- **Children's and teens' photos** (646, 28 Dec 2026). Adults' photos are read against the average grown-up (0.67 B14), young ones weren't: 2 to 15 of a face's 52 sliders sat at their ends, with
  small eyes and heavy noses. Now `youngAverage` (online.js) puts the average grown-up on the teen's or child's own head, made a child for a child (`photo_young.json`, `tools/young_faces.py`, from the 3D Facial
  Norms), and the face is carried across to the Sims as an adult's is. On four children's and five teens' photos none now sits at its end. How like the person they are wasn't measured, only looked at. Young photo
  Sims already made keep their faces.
- **Smooth and fix turned a dancer the wrong way** (1588, 28 Dec 2026). `undoFlips` (smooth.js) took a half-turn off everyone after any jump, even one that never came back. All three bad runs measured (a lindy hop, a club clip twice) had exactly one jump; the lindy hop's joints were 0.229 torso lengths
  from a second body finder's before Smooth and fix and 0.337 after. A jump is now undone only with its return within a second, the nearest two first: on another run two jumps
  3.2 s apart were two real turns, and pairing them turned the stretch between, where the video shows his back, to face the front.
- **The skin tone question** (1 Jan 2027, for 9.13; `scene/tone_ask.js`, 2357, 1298, 1578). The whole face gives the tone (`wholeGuess`, 1221); the colour of the skin's pixels is a second opinion. On the
  1,983 labelled FairFace photos, each with a rule fitted without it, the pixels are two or more tones out on 17.2% and the whole face on 2.5%, so the pixels never overrule it. Asking whenever they're two or more apart
  would be 16.7% of photos, with the pixels the closer in 10% of those. Only where the pixels are two or more tones LIGHTER it's 3.6%, and they're the closer in 20%; where darker (13.1%, dim photos) they are in 7%, so that isn't
  asked. A man one tone out (1312) isn't caught. Never asked about a tone chosen by hand (`ph.chose`), which a clicked white or grey point no longer undoes either.
- **Leaves and flowers from the front only** (1 Jan 2027, for 9.13). The game's material says which way a cut-out picture is drawn (`stdMatCullMode`), and nearly every leaf's asks for the front; leaves are held twice, back to back, so drawing
  both sides showed a dark line round each. `cut_at` sends `front`, and the view leaves the back out where the mesh faces every way about equally (`bothWays` in s3view.js): a sheet held once keeps both sides.
  Of the game's 1,836 such parts, 1,186 balance within a tenth. Half the faces are drawn, so it costs nothing.
- **A sunken tub with no floor round it** (1946, 1 Jan 2027). `drawGround` (s3view.js) draws 12 m of ground round each tub into the depth only, open at the tub, where a scene has no room or lot; not when it's seen from below.
- **Poses saved standing, and let-go photos again** (28 Dec 2026, for the release after 8.96; 1589, 1761 to 1765). A photo Sim saved before 8.96 on furniture or in a couple pose kept the standing pose: `loadPhoto` drops a saved pose whose body is still the standing one (`sameBody`; the head
  and fingers can differ), and keeps any other. A change of a photo Sim's age draws the other half of their couple pose again. `letgo.json` is now kept by Sim ({Sim: [when, picture, ...]}; 8.96's is still read), so Undo makes the pictures theirs again, and it's trimmed whenever pictures are tidied.
- **Asleep in bed: their feet, and where they lie** (1 Jan 2027, for the release after 9.13; 2398, 2403). The game's sleeping clips are made for under the covers, and Scene's beds stay made, so feet were 9 to
  13 cm inside the mattress for grown-ups and up to 22 for children, on their side and on their back. `scene/bed_feet.js` raises each leg from the hip until its foot rests on the bed (`feetUp`; the foot keeps its
  turn), as the stance is put on and for each frame of Cuddle asleep, so held Sims are right too. All 37 of the game's beds have their top at 0.718 m (`BED_TOP`), and made ones keep the game's mattress. Nothing
  above the hips moves, and the poses that were right (relaxing, TV, music) aren't touched. A scene saved before has its legs come up too, if they were left as they were (`lainBefore`). Cribs have their own clips.
  Sims also lay out behind the headboard of the racing car and underwater beds (2424): their files hold a second, older bed that nothing links to, and it was drawn too, sticking out at the back. A piece is now drawn
  with only the shapes its scene graphs link to (`face3d.shapes_drawn`, for Scene, lots and Make for the game). 67 of the game's pieces hold such leftovers; most lay exactly on the real one. Where a custom piece's
  links can't be told by name, everything is drawn as before.
- **Doorways, meals, let-go photos and Find** (28 Dec 2026, in 8.96; 1701 to 1704, 1741, 1743). `doorways` (do_with.js) makes a wall across each of the lot's openings from its door's triangles; `roomBy` keeps to it first, and goes through only where nowhere else is clear. Counted at
  every ground floor doorway of one lot (288 tries): left standing in one 47 to 4, out through one 23 to 13. A table (and a dining chair) minds the lot's own things too, all but what goes under it. A removed photo Sim's pictures are noted in `<data>/studio/letgo.json` for a day, so Undo has them after
  a restart; Clear pictures keeps only the last hour's. Photos that stay with a Sim whose first one is gone aren't sent again at each Save. Find looks at make-up's kind.
- **A photo Sim's furniture and couple poses** (28 Dec 2026, in 8.96; 1586, 1587). `loadPhoto` left the "o-" (on furniture) and "c-" (couple) poses out of what it asked for, so they stood. It sends them now,
  and `mate`, the other one's age, so a teen, an adult and an elder line up (`mateOf`, `ageOf`); `/api/face3d` takes `mate` too, as a photo Sim isn't in the save. Checked against a town Sim's: the same to the degree on every seat.
- **The twenty-third check's small faults** (28 Dec 2026, in 8.94).
  - **Do** (`doing.js`, `do_with.js`, `STATION_ADDS`): 1513, 1532 to 1534, 1538, 1573: one piece per use, the first the game has; only the copied movement comes off; the view turns when the piece hides them.
    Found while trying these: a lot's own seat on a raised floor sank whoever sat on it, as `lotPiece` keeps the height in the drawing (`pieceUp`, 1584); a second table was laid through the lot's
    (`lotTable`); a new piece went through the one they got up from (1583).
    **Hugs** end 0.6 m apart in their own step of Undo (1579). **Keyboard**: ContextMenu and Shift+F10 on the picture (1574).
  - **Turned over** (1531): a jump needs one step of over 75 degrees in a fifteenth of a second as well, so a kicked handstand or flip that is passed through stays.
  - **The copy box** keeps who copies whom and who sits (`MV.chosen`), matched by where people are in the picture (`sameOnes`), so numbering may change (1535, 1576).
  - **Turn them round** in the preview, person by person (`turnRound` in `game_style.js`): No, All the way through, For part of it (from and to, in seconds). For someone read back to front, which can't be told from
    the points themselves (1812). Depth is reversed and left and right swapped, hands too, before the movement is made, so knees and elbows bend the right way and Smooth and fix has nothing to turn back. The reading often
    turns about by itself for some frames, so each shot is split into its two ways first and only the way most of it is read is turned. Kept with who copies whom, for the same clip.
    A photo has no preview, so it's a tick in its second step (2131).
  - **Photo Sims**: a photo let go of leaves the disk unless anything else names it (`_drop_pictures`, 1580); photos still loading count towards the five (1514); elders' grey hair (1578, `greyer`).
  - **Make for the game**: a one-colour outfit is split at the waist (1575); a piece alone says Upper, Lower part or All over (1582); eyeshadows in the game's older catalogue form are read (1581);
    a lipstick or eyeshadow is named by its colour until the player names it (`madeName`, 1580).
- **Copying a video: dancers who cross, and sitting or standing by the player's word** (28 Dec 2026, for the release after 8.91).
  - **Turned over** (`turnedOver` in `suspectFrames`, extending 931): head down from one frame to the next, or out of nowhere after an absence, for under a second, is the other dancer or a guess, so it's looked at
    again and dropped if nothing better is found. Turned into (a cartwheel, a deep bow, a handstand) or a second or more of it with the feet up is real, and so is someone head down again and again (airflares).
    Tried on ten clips: nothing marked in JumpStyle, a tango, a folk dance and the like; a handstand kept; airflares kept.
  - **Long gaps** (`longGaps` in `cleanTrack`): out of sight for over 12 frames with frames of theirs either side, someone straightens up and turns the short way round, and arms or legs that come back somewhere else ease to
    a relaxed stance and back. Before, the pose slid in a straight line from the one they left in to the one they came back in. Limbs that come back as they were stay, so someone sitting behind a dancer stays sat.
  - **Sits or stands** in the preview, person by person (`pts.sits`, `M.seatFix`'s `all`): Work it out, Sitting all through, Standing all through. Sitting places legs that are out of the picture on the seat too.
    The preview says how much was read as sitting, or that the knees stay bent (`sitWords`), and which choice puts it right.
    A held squat and someone on a high stool look alike, so the player's word is the way out; the rule's own numbers and its fixed set are as they were.
- **Acting on things directly, and one way to do each thing** (27 Dec 2026, for the release after 8.88; the ease-of-use review's E1 to E40, and 637, 652, 664).
  - **Scene: on a Sim** (`scene/doing.js`; E1, E3 to E7, E9): the right-click menu's second lists (Sit down on, Hold, Look at, Change outfit, With another Sim); a Sim dropped on a
    seat sits there, in the drag's own step of Undo (Alt stands them there); the lot's own seats count; Hold this moment keeps an interaction as each Sim's own pose; See them move plays the
    game's loop of the way they're sitting. The Looks tab is **Clothes** and the Look tool **Camera** (E10); Try on docks at the side (E12).
  - **Holding** (`server_parts/holding.py`; E2, first step): each thing held as a moment of the game's own clip has it, arms and thing, by age and sex. The wands have no carrying pose in the game, so
    they're held as a flower is. The game's own animations with things in hand come later (E8 waits for them).
  - **Choosing by picture** (`scene/pictures.js`; E11): poses, floors, walls and lots drawn as they're scrolled to; the lists' doubles are gone.
  - **Make for the game** (`maker/choosing.js`, `maker/drafts.js`, `server_parts/made_again.py`, `garments.py`; E13 to E16): furniture by Buy and Build mode's names, prices and groups, in Scene's Add too;
    You've made keeps a small picture and what was on screen (`drafts/made/<sha256>.json`), for Change it again, and which file it was changed from, so undoing either offers both back (1453, 1493); the Downloads folder is made on a yes, and undone while empty (1365); an outfit's garments are found by their colour
    and how high up the Sim they're worn. Furniture colours can be shared (1281) and young adults' clothes are drawn (1282).
  - **Videos and the Lot maker** (E32, E36): one start for a music video, Add it to a video; Plan, 3D and Both; Roof over the whole house (`lotmaker/roofs.js`: every closed room with no storey over it, in as
    few roofs as it can).
  - **Tried in the game** (Legacy copy, 28 Dec 2026): a colour for each garment (E16), a hairstyle made again after Change it again (E14), a photo Sim's lipstick and goatee in the photo's colour (664), Roof over the
    whole house on an L-shaped house, hipped and gabled (E36), and a hipped roof on four full storeys (1410) were all right. A made lipstick's square in Create-a-Sim kept the old colour:
    since then it's the game's nearest one (1284, `makeup.square_for`), and an area is named by where most of it is worn (1285).
  - **Taken out** (E39, E40): Faces' own bigger view (Babies keeps it), and four photo Sim methods that were built, measured and left off: the extra face shape, hair bent in Scene, tones by the light, weak photos
    counting for less. A photo Sim that still holds one opens as before, without it.
  - **The closest bottom** (637): `outfit_looks(bottoms=True)`, and a top is compared as worn with the closest bottom. On the same 24 Sims their own clothes came in the first five 13 times, not 11, and typically
    4th, not 6th. A photo's hair no longer matches a made recolour filed under its colour before the game's own (1283).
  - **Lipstick and facial hair in the photo's colour** (664), as brows had.
  - **Make it loop** (652; `copy_preview.js`, `loopFind`): the part of a copied movement whose end is most like its start, with what's left spread over the join. A join that jumped 0.7 to 1.4 m is
    closed; feet slide 4 to 8 cm a second doing it. People copied together are cut together.
  - `py tools\undeclared.py` lists names the page's scripts use that nothing declares: a leftover only stops the page when its line runs. Run it after taking anything out.
- **Houses of three or four full storeys** (27 Dec 2026, for the release after 8.86; 128). Their walls filled more than the 29 pages of pictures the game's own houses have at most in the
  neighbourhood view's model, so they were refused. `lotmodel.layout` now draws the wall pictures at 4 pixels a tile when 8 don't fit: the records keep the same form and only the pictures
  are smaller, and every house that fitted before gives the same bytes. Four storeys of 20 rooms pass Check. Tried in the game (Legacy copy, 27 Dec):
  four storeys of 16 rooms with 95 windows and doors were placed in Strangetown, drawn whole from the road, opened, saved, moved into, played and loaded again.
  8.87 also took houses that needed 2 pixels a tile, and big ones on a foundation, which nobody had tried in the game: refused again from 8.88 (1253).
  8.88 still took three storeys, two storeys of many small rooms, and four storeys of up to three times the wall. From the release after it only what was tried goes in at 4 pixels: four storeys, no
  foundation, 8 pages (`PAGES_TRIED`; 1291), and from the release after 8.92 no upright roof ends and every storey's walls within a tenth of the others' (1452). `lotmodel.Untried` is the refusal, so the checker doesn't call a lot made before it damaged.
- **Hats, Downloads and a photo Sim's own things in Make for the game** (27 Dec 2026, for the release after 8.86; 1092, 1116, 1208, 1213 to 1219).
  - **Hats** (1116): all 1,385 of the game's hats and hair with something on it were made in a new colour and passed the checker, in memory; 234 parts of the list were refused before. The snow hats
    list a material of another colour that isn't in the game and is never drawn: one of the part's own holds its place. A material with no picture (the fire fighter helmets) stays the game's. An
    age with no catalogue entry goes in the family unlisted, as the game's own does. The pirate hats' entry has no words, so another's is borrowed. A hat's or earmuffs' picture keeps the game's
    colours to start with, at every age. Tried in the game (Legacy copy, 27 Dec): a snow hat, the snow hat with earmuffs, and men's and women's fire fighter helmets
    and pirate hats kept their own colours, only the hair changed, and an elder's went grey. The earmuffs hat is offered with outerwear only, as the game's is.
  - **Things from Downloads, Studio's own among them** (1208): `InstallSource` asks for their pictures by the index's name for them (`named`), and borrows the catalogue entry of the game's nearest
    part of the same place, age and sex. Before, the colour box opened on the last colour used and Put in the game always refused.
  - **One list for a part and its catalogue entry** (2401, 1 Jan 2027; NyshaMTS's hair, made outside the game): the part's list then holds the entry's things too, an empty slot for its missing picture
    and a built-in collection no file holds (0x0FFEFEFE, 0x0FFE0080), and the checker refused both. The checker is as it was. In a list with an empty slot, `recolour.make` puts the part's own model in
    each place the part names nothing in, so the number and order stay. Lists without one are carried over as before, and a file the part does name must be there. Made from the real files in a test copy,
    every age and both sexes; not yet looked at in the game.
  - **Check says the hair colour the file gets** (1213; `tone`), where a colour made before stays under the one it had.
  - **The bottom that goes with a Downloads top** (1214 to 1216, 1218; `clothessets`): the maker counts first, then how alike the file names and their folders are, so "Pyjama_Top" doesn't take a
    stranger's "Pyjama_Bottom". A file that couldn't be opened is tried again. Sets whose names say nothing alike still get the old pick.
  - **The bottom stays** (1217; `_bottom_they_have`): a photo Sim made again with the same Downloads top keeps the bottom their last file had, where theirs is a pick.
  - **Another age** (1092; `own_style_at`): a photo Sim drawn younger or older has their own hairstyle where the game makes it for that age, an elder's in its grey. Of 400 styles, 395 are for
    elders, 348 for teens and 285 for children.
  - `CASIE_` clothes are listed from Downloads only (1219). The entries below that say "three of 2,735" and "24,992 picks" were each measured once; no test holds them.
- **Views on a lot, copying a video and sitting** (27 Dec 2026, for the release after 8.86; 1103 to 1107, 1131, 1204 to 1207, 1211, 1212).
  - **Views** (`clearWay`, `lotSolid`): what stands in the scene counts as in the way as the lot's own things do (not against hips: chairs are pushed in), every Sim is judged however many
    there are, and a door is tested where it swings to when a Sim stands at it. Fans and windmills don't count. Each point is tested with one either side of it (7 cm at the head, 12 at the
    body), as a chair could hide half a face with the middle just clear. The room left round things is 20 cm, not a share of the distance. Top looks at five places round the head. Fit
    prefers a turn that shows faces, and lies the camera down again after Top. Between 10 and 380 ms a press, on 1 Tesla Court.
  - **Set start here and Set end here** (1207) within a quarter of a second of the part's other end move the whole part there, its length kept, instead of leaving a fifth of a second.
  - **Sitting** (`SEAT`): a dancer whose knees and thighs both move is left standing when their knees bend well three times or more in six seconds, however little they move (1103), and someone
    swinging their legs on a seat, thighs still, is sat (1105, 1131). Moving the 36 degrees down to 34 made a real drummer 13% wrong, so it stays.
  - **What is still read wrongly** (1104), of the made-up set, 1,018 of 8,466 clips, each named in `sitting_known.json`: a dancer holding one bent shape from start to end (142 of 576, leaning
    a little 329 of 864, in between 143 of 384), the same moving little or slowly (158 of 2,592), someone on another kind of seat all through (63 of 252) or on a usual one (64 of 288, in between
    27 of 128), swinging their legs (54 of 324), and someone slouching down and up who never stands (34 of 36). All 14 real clips come out right.
  - The page check for sitting on the floor (1106) passes on 8.77's rule as well, so it doesn't show that a later change is needed there. It stays, as it would catch a rule that broke it.
- **Names split better, and four small faults from the eighteenth check** (27 Dec 2026, for the release after 8.85; 1201 to 1203, 1209, 1210).
  - **Names** (`server_parts/names.py`, 1201): 8.84 and 8.85 broke or joined many names they'd had right. The word lists and the splitter have a file of their own now, and one way of
    splitting for everything in place of `_rejoined`, `things=` and the separate costs (the entries below tell of those as they were). `_pieces` takes the cheapest split: a known word costs
    little, a short one more, letters that aren't a word most, by how many there are. Only make-up and accessory names still allow loose short pieces (`loose=True`). On dictionary words the
    lists hadn't seen, clothes names cut up went from 3.9 to 3.2% and names left joined from 17.9 to 3.2%; objects 13.6 to 7.4% and 5.8 to 6.0%; hair 2.4 to 1.5% and 37.6 to 10.8%.
    `test_names_that_are_right_stay_right` pins about 90 names: add to it when a name is mended, and run it after any change to a list. Some makers' own words still come out joined.
  - **"The part is shorter now"** (1202) goes at the next change to the part.
  - **"In the way" on a lot** (1203) goes once the view, the walls, the floor or the spot changes (`wayOver`).
  - **Front and Side** (1209) don't turn for somebody beside the Sim chosen when that Sim is in plain view; the message says the other is hidden.
  - **A foundation with no floor laid** (1210) is stood on at its own height, and isn't offered again as an empty floor above.
- **Seven small faults from the seventeenth check** (27 Dec 2026, for the release after 8.84; 1171, 1174 to 1176, 1179 to 1181).
  - **Names** (1171, 1176, 1180): hair, hats and the things on a lot are split into words the way clothes are (`_split_words`), with lists of their own (`HAIR_WORDS`, and more in
    `WORDS`). `things=True` is for the 7,340 names of objects, most of whose words no list has: letters left over cost less there, and one to three letter words more. Scene's lists of
    clothes and hair get the server's words with them (`wear_labels`, sent as `labels`; the page's `wearName` looks there first). A creator's own name is left as it is.
  - **Views on a lot** (`clearWay`, 1174, 1180): shut doors count as in the way (the camera could end up inside one), Top checks too (a ceiling or roof was all it showed) and offers to
    cut the walls away, and each Sim is judged alone, so one hidden beside one in plain view is noticed. Front and Side look at whoever stands within 2 m of the Sim chosen as well.
  - **A floor with nothing laid on it** (1179): walls can go up past the last floor, as at 13 Dead End Lane. `lot_stage` lists those floors as `bare`, and Stand on leaves them out. A lot
    that can't be drawn after a move goes back to how it was. A file that can't be read says so, and the log says why.
  - **Messages that stayed** (1181): "Couldn't put ... back" goes once it is back; "Saved. Next, start the game" goes once the photo Sim is changed.
  - **Mid brown hair** (1181): `nearest_hair` goes by the colour's hue and lightness, as the mean of the game's brown is so dark that a mid brown was nearer its blond or its red. The game's
    own five come out as before, and a colour made before 8.85 and made again keeps the one it was under.
  - **Set start here near the video's end** (1175): the part starts where it was put, as the button says, and a message says it's shorter for it.
- **Three small faults** (27 Dec 2026, for the release after 8.84; 1158).
  - **Set start here at the video's very end** (and Set end here at its start) puts the part against that end, its length kept, where under a second would have been left. Tried in the browser.
  - **A recolour made again after Undo** goes under the hair colour it had (`_tone_before` reads the copy Undo kept), since the rule for the nearest colour can change: 8.83 files a dark
    near-grey as black where 8.82 said brown. The preview goes by the colour alone, so it can name the other one until it's made.
  - **One grey, not two** (`greys_for`): where a hairstyle has an elder's own part in the picked colour, that is the grey and the game's isn't taken too. None of the game's 1,313 shown hair colours has both.
- **Clothes from Downloads: names and lists** (27 Dec 2026, for the release after 8.83; 1156, 1157).
  - **Body Shop's names** (1156): a name starting `CASIE_` is one of the game's Create-a-Sim copies, and Body Shop leaves it on what it makes from one. `studio_outfits`, `other_everyday`,
    `studio_bottoms` and "what a Sim wears" now pass over the game's only. Clothes picked for a Sim by number still come from `Planner.outfit_choices`, which is as it was.
  - **Names** (`_rejoined`, 1157): 8.83's longer list broke names it didn't know ("gra night"). What's left over now goes back on the short word beside it; everyday words (`PLAIN_WORDS`)
    only take an ending. Clothes only: make-up and accessory names use short pieces that mean something. On two lists of clothing words it hadn't seen, wrong splits went from 121 to 46 of 970
    and from 145 to 60 of 660, and those words were then added too. Three of the game's 2,735 clothes names changed. A word nobody listed can still come out in two ("double t").
- **A Downloads top gets the bottom from its own set** (27 Dec 2026, for the release after 8.83; 1144). For tops that aren't for every day, with no bottom chosen, `Planner.bottom_for`
  asks `clothessets.same_set` first: a bottom in the same file, else one whose file is called the same but for the part ("Bea pyjamas top", "Bea pyjamas bottom"), else one by the same
  maker, from the file named most like the top's. A creator of all noughts, as Studio's own clothes have, is nobody's. Body Shop's `CASIE_` names count here, though they're passed over
  otherwise. With no set found the pick is as it was: none of 24,992 picks changed, over the game's tops and 1,859 files made in Studio. There was no real creator's set to try it on.
- **Small faults from the sixteenth check** (27 Dec 2026, for the release after 8.82; 1141, 1143, 1145 to 1153, 1155).
  - **Fit, Front and Side among a lot's buildings** (`clearWay`): Walls: Cut away only cuts the walls nearer the camera than the middle of the picture, so the view now goes by the
    drawing's own rule (`S3View.WALL_LOW`), and prefers a turn where nobody stands in front of anyone else. Side looks for a clear way too. With the walls cut already, the message offers
    to take them down.
  - **An elder's own part of a made hair colour is filed as grey** (1149). The game files its pink, purple and mixed colours apart from its five, the elder's part with them, and a made
    colour left it there, where the game doesn't look as a Sim ages. Tried in Make for the game, by the checker and in the game (27 Dec: a purple mohawk made
    orange is offered to elders, in its own colour as the game's are). A dark colour with no hue to it is black
    (`nearest_hair`), not brown.
  - **Names** (`_split_words`, 1146): letters that aren't a known word cost more, so a word the list hasn't got stays whole, and about 400 words were added from the game's own 2,735 names.
  - **WEAR_IN_GAME off** (1143): Put it back and Pack leave out Sims made by 8.80 and 8.81 too, which kept no note of it (`savedsim.wears` reads the Sim).
  - **Clothes copied into Downloads** (1150) are listed when Studio's window is next clicked, and **Set start here** past a part's end (1152) moves the part, its length kept.
- **Small faults from the fifteenth check** (27 Dec 2026, for the release after 8.81; 1123 to 1130, 1132 to 1134).
  - **Clothes that can't go in the game are said beforehand.** The game's bottoms are all for every day, so a Downloads top for pyjamas or anything else has nothing to go with it unless
    Downloads has one too (`Planner.bottom_for` now takes one whatever its name, where there's none named as the game's are). `savedsim.clothes_kept_off` says why clothes stay off ("age", "bottom"),
    `clothes_in_game` gives it for each age with the Sim's picture (`body.kept_off`), and the page words it (`keptOffSay`), before and after.
  - **One rule picks a bottom** (1129), so Scene and the game show the same. On the game's own 435 tops every pick is what 8.78 made, drawn and written: no saved Sim changes.
  - **Everyday** is any of the game's three marks (1, 2, 4) in the lists too, as on the server (`other_everyday`; a photo Sim's unchosen clothes are picked from the old list, so none change).
  - **A switch, `WEAR_IN_GAME`,** for clothes that aren't for every day, kept in the record's `uses`, so Put it back asks it as well.
  - **Greys for hidden styles** (1127): the bad salon hair and work hats are hidden from Create-a-Sim and so are their greys. Tried on every colour of them in the game: 255 carry a grey,
    63 before, none refused that went in before. **Hats made in Studio** are listed under From Downloads; the 20 fire fighter helmets aren't listed.
  - **Names** (`_split_words`): split so that fewest letters are left over, not by the longest word at each point.
- **Small faults from the fourteenth check** (26 Dec 2026, for the release after 8.80; 1108 to 1115).
  - **Front and Fit on a lot** (`clearWay`, together_and_lots.js): the lines from the camera to each Sim's head, chest and hips are tried against the lot's own shapes (`lotSolid`: walls,
    fences, solid things and plants, not glass or what moves), and the view takes the first turn that shows them all, else the one that shows most: within 60° for Front, all the way
    round for Fit. With under two thirds in sight it says so, and offers Walls: Cut away where that would show them. It takes 0.1 to 0.6 s on the game's lots.
  - **Things taken off a lot** (`lot_gone_heights`, `lotLift`): the server sends the height each stands at (`lot.off`), and a scene's piece over 5 mm out is moved there, once a scene.
  - **A selected Sim's frame** leaves out the skeleton's own aids (`_ik`, `target`, `_grip`, `_surface`), some of them a metre to the side.
  - **Studio's window** (`askLeft`, shell.js) opens with everything asked for in the 3 s before it, a photo Sim's or song's box last, so it's on top.
  - **Make for the game's lists:** From Downloads is asked for again when the window comes back to the front, and every 4 s while a long 3D job holds the folder's reading
    (`waiting` in the answer). `who_ages` words who a style is for. Find goes by an item's name in the game's files only from three letters, where a word starts or ends.
  - **A colour's name steps past the game's numbers** (1107, `FREE_NAMES` in make.py): 8.79 wrote this in `recolour.make`, but Check and Put in the game never handed it the game's
    numbers for hair and clothes, so nothing changed for a player. They do now, and the test goes through both requests.
  - **Copying a video:** a search that found no one isn't kept, and a photo model that didn't start is tried again.
- **Clothes that aren't for every day, on photo Sims** (26 Dec 2026, for the release after 8.79; 1096). The clothes panel has **Worn for** (`byWear` in `wardrobePanel`): one kind of
  wear at a time, only those there's something for (the game's sportswear is all for every day too, and its formal wear, pyjamas, swimwear and outerwear are full outfits).
  `savedsim.wear_kind` and the page's `wearKind` decide the kind alike: everyday if any of categories 1, 2, 4, else the first it's made for. In the game such clothes go under that
  kind's key (`category << 16 | part`), with the everyday hair, face and jewellery listed again there, as on the game's own Sims (672 read), and the premade's own clothes
  stay on every day. `cc_check.check_saved_sim` lets in exactly that: one such kind, one whole set of clothes; it also refuses a key written with a nought in front now.
  Passed on the Legacy copy on 26 Dec 2026: a formal dress (with glasses and earrings), a swimsuit, a dressing gown and a parka, in the Sim Bin, Create-a-Sim and play (a
  chest of drawers), and in what the game saved, which filled in the other kinds itself. With the parka it swapped a hairstyle that isn't for outerwear for one with earmuffs.
- **More outfits, and grey hair for elders** (26 Dec 2026, for the release after 8.78). The 3D index reads the older way a part says what it is ("parts", with no "outfit"), for
  people only: 74 more of the game's outfits that Create-a-Sim offers are in the lists, Make for the game and Babies (962). A hair colour takes the game's own grey
  elder part of the style into its family, as it is but for a picture it shares, such as a hat (`recolour.greys_for`), so an elder keeps the style; tried on every one of the
  game's coloured styles: 804 now carry a grey, and none that could be made before is refused now (935). An elder photo Sim wears that grey (`into_the_game._made_hair`).
  Passed on the Legacy copy on 26 Dec 2026: adult to elder and back in Create-a-Sim (a woman and a man), an elder photo Sim made younger, ageing in play, and after a save and
  reload; the elder's hair list shows each made colour's grey once, with a star. The game's own ageing cheat gives any elder made adult a sun hat, the game's own Sims too.
- **Two of the fourteenth check's faults** (26 Dec 2026, for the release after 8.78). Hair in Make for the game: the game has up to three more copies of some styles with no
  catalogue entry (afhairacorntuck_brown has two), and the list took whichever came first, so a colour was refused. `make_items` now leaves out the game's parts with no entry
  (1101). The hidden flag won't do for this: work hats have it too, and they can be coloured. A material's number is a 24-bit hash of its name, so with a dozen of them about
  one colour in twenty landed on one of the game's and was refused: the name in the files now steps past the game's numbers (`_free_base`, 1107), as walls and floors do. Every
  part the list starts from, made and checked: 254 of 2,336 refused, nearly all hats (docs/PARKED.md, 1116); 631 of 2,500 by 8.78. Sitting: 8.78 took only frames with open hips as standing (1074), so a dancer whose stance is bent over had none and their squat was sat
  (1102, worse than 8.77). A frame with bent hips now counts too if its knees are 8 degrees straighter than they get in the clip (`SEAT.more`). The set has two groups more:
  dancers from a bent-over stance 0 wrong of 864 (313 by 8.78's rule) and going slowly down and up 0 of 576 (100); the other groups read as in 8.78, 773 of 5,514 wrong, nearly all
  someone holding one shape all through. Still wrong off the set (1103): smaller slow movement with no standing moment, 333 of 960, and a deeper bent stance (thighs 35, shins 25
  and a lean of 25), 214 of 576, both as in 8.77.
- **The thirteenth check's faults** (26 Dec 2026, for the release after 8.77). Sitting: someone is only sat on standing frames that show open hips (1073), and where nothing in the
  clip says which way is up, their knees have to stay about as bent (`SEAT.moves`, 36 degrees' spread over 45 frames either side: real sitters 5 to 31, dancers 36 to 106; 1074).
  Of the made set, dancers who move are 0 wrong of 960 (368 in 8.76, 35 in 8.77), and other seats for a while 1 of 252 (42, 37). What's still wrong is someone holding one shape
  all through, which looks the same as another shape seen from another height: `tests/sitting_known.json` names each case, and a name can come off that list but not go on (1088).
  No real sitter filmed from behind or from above was to be had. One leg out of sight fills in only itself (1079). A crowd keeps its numbers when hands or face are ticked or
  the same video is chosen again (`MV.found`, `asNumbered`, 1072). A foot planted for three frames counts, by its stillest moment (`whileDown`), and a head wobbling 10 degrees
  is smoothed (1080). A model's worker that dies or says nothing for 12 seconds hands over to the page's own (`mpAside`, 1081): on two real portraits both gave the same cut-out
  and face points, every one. Make for the game: The game and Downloads are asked for apart (`from`), as the list stops at 400 and the game's came first, Downloads is read
  again first, and hair made in Studio is in it (1071, 1089). On a lot, a floor is stood on at its own height: the ground drawn under 1 Tesla Court is 1.6 m too low, and
  heads went through the floor (1089). The hair list's Age goes by every age a style is made for (`by_age`), and starts from that age's own part (1090): only hats carried
  an age. The capture helper finding nobody says "no one was found" (`no_one_found`, 1091), which the box puts in the window's own words.
- **The twelfth check's faults** (26 Dec 2026, for the release after 8.76). **Every change to the sitting rule has to pass the fixed set first**:
  `tests/sitting_set.js` (made poses: dancers and sitters, at several leans, turns and camera heights) and `tests/sitting_real.json` (14 real stretches from the Hiplet,
  Lindy hop, chair, jump, club and You Da One clips, points only), each marked sat or standing, run by the page checks with a limit for each group. `folded` has gone:
  `seatedFrames` takes the thighs from the clip's own upright (`tilt`: its frames standing, where there are any, else the back's usual lean), then asks for level thighs,
  the ankles ahead of the hips and the picture's figure. Wrong now, of the made ones: dancers all through 142 of 576 (297 in 8.75, 229 in 8.76), dancers folded for a
  while 0 (220 and 217), legs hard to see 0; sitters all through 65 of 288 (20 and 52), for a while 2 (12 and 50), feet out of the picture 1 of 96 (0 and 36). (1075: each
  version with all its own code; the figures first given here ran 8.76's rule with 8.77's legs.) The real ones: chair
  from the front 9% of frames, at the changes only, from the side 2%, dancers and drummers 0%. The sitters lost are on high stools or deep seats for the whole clip, mostly from
  behind; the dancers left squat from start to end, so nothing in the clip says which way is up.
  Filmed from the thighs up (1051): a leg that jumps about while it scores under 0.5 is a guess (`guessedLegs`), it's taken as out of view, for the whole clip when it's guessed for most of
  it, and the back is kept within 20 degrees of upright there (`steadyBack`). The Lindy hop clip's Person 2 now stands at 1, 3, 4, 5, 6.5 and 8 s.
- **The eleventh check's faults** (26 Dec 2026, for the release after 8.75). Sitting (1031, 1032): `folded` is now the knees' own bend, thigh against shin, over
  75 degrees, which a lean or a high camera can't change; a held half squat is told from sitting by the picture's figure (`SEAT_SQUAT`) and the back's usual lean;
  `legsSeen` says nothing from behind; and `cleanTrack`'s `sure` (how sure the model is of the knees) stops anyone being sat on legs it was guessing at. Measured on
  12 stretches of the Hiplet, Lindy hop, chair, jump and You Da One clips, as they are, leaned 18 to 30 degrees and tipped 20 and 35: dancers in view 0%, a chair from the
  front 43% of the clip (31% before; it caught 4 sits, not 3), from the side 78% (56%), and an interview's sitters as before. Still sat: a squat leaning forward the whole
  clip, which reads as sitting seen from above does. The report's `dimLegs` is the share of frames with legs guessed at,
  and a leg whose foot is past the picture's edge and whose knee scores under 0.5 counts as out of view (`cutOff` in `anchored`): the Lindy hop clip's Person 2 no longer lies
  back at 3 s, though in that crowd she still crouches for a moment at 2 s, where the reader mixes people up. `s3view.js`'s `freeParts` switches the vertex
  slots off with the buffers (1044): one left on made the card refuse the next drawings. The plan's steep tiles come with corners (`steep_corners`), for walls with no floor (1034).
- **The tenth check's faults** (26 Dec 2026, for the release after 8.74). Glasses and jewellery: Put it back reads what a saved Sim wears again from the game's
  files (`worn.notes_for`, 1001; it knew only what had gone in since the tracker started), each menu is fitted and left off by itself (1004, 1021), three
  designer sunglasses the game files as everyday only are marked `day` in `accessories.json` (1003), and the window says what won't go in at the age chosen
  (`accGameSay`, 1005). Sitting (1002): `folded` measures the thighs and shins from the back as it usually is in the clip, not in the frame, so leaning
  forward no longer reads as sitting. On the real clips, someone leaning 18 or 25 degrees for a while read as folded in 30 to 75% of frames, now none;
  the chair from the side was found in 33%, now all; from the front 36%, now 55% (the picture's own figure finds those). Leaning 25 degrees from the first
  frame to the last still can. The steep ground under a building is found tile by tile (`LotError.steep`, 1007) and the plan shows it in red over the floor.
- **A photo Sim's glasses and jewellery can go into the game with them** (656; 25 Dec 2026, for the release after 8.72; `ACC_IN_GAME`). `worn.py` adds six records
  a piece to the saved Sim, as the game's own premade Sims have them: rebuilt from the game's item, 32 premades' pieces match (the order of a mesh node's
  notes aside). The points are moved by the rule Studio draws them with, which is exact against Sims the current game fitted (0.000 mm) and about 2 mm off the
  2004 ones. `cc_check` lets through only an item just read from the game, unchanged but for its name and its points. All 522 of the menus' items, at every
  age they come in, pass. A Sim with none is the same byte for byte as 8.72's. Seen on the Legacy copy (docs/HISTORY.md). Jewellery is listed for the everyday
  outfit only, so it isn't worn with the others.
- **Pictures of tops, bottoms and full outfits** (819; 25 Dec 2026, for the release after 8.71), in Try on… and the photo window's clothes list
  (`wardrobePanel`). The game keeps none, so `server_parts/clothes_pics.py` draws each from its own mesh and texture on a plain grey figure
  (`/api/studio/wardrobe/pic.json`, about 0.1 s each, kept in memory), as rows scroll into view, four at a time. Bare arms below a top are left out so it
  fills the picture; legs under a skirt stay, so its length shows. Hair has none yet. The list also starts at the top when another kind is chosen.
- **The Lot maker's furniture pictures aren't mirror images any more** (965). `thing_picture` had the game's x running to the right; seen from in front it
  runs to the left, as the 3D views draw it (checked with a bear T-shirt worn in Scene).
- **Scene's top bar in four groups, and the copy box says which way is best at what** (the owner's choices, 28 Dec 2026).
  - `top()` in `scene/smooth.js`: the scene (its name, with File's old menu), who's in it, the tools with View, Undo and Redo, and
    Movement (Dance from a video…, Timeline); then Save picture or video, ⋯ (the guide, keys, the game, quality) and Close. The ids are the
    old ones, so `scFileMenu` is the button with the scene's name. One row down to 700 px; where it doesn't fit (`fitTop`: by the window and the text's size) ⋯ also has the scene's menu,
    Movement and View (`sc-narrow`). Larger text may take a second row, never off the edge.
  - A copied movement says how it was made in its own `src` ("helper" or "window"), a text scenes have always had, so an older tracker opens
    them too; one copied before says nothing. The Moves tab shows it.
  - Where the capture helper isn't set up, More about this in the copy box says what it takes, and the guide's page `capture-helper` how.
- **The capture helper reads the hands too** (670; 25 Dec 2026, for the release after 8.70). Where WiLoR is set up beside GVHMR in the helper's folder,
  `studio/capture_helper/studio_hands.py` runs it on the part cut out, after the body: 15 looks a second, each round the body, the find nearest the end of
  each forearm and of its side. `detailPass` takes a hand found there (`track.hands`, from `helperTracks`) and looks for the rest itself, as it always did for
  helper copies; so without WiLoR, or if it stops, nothing changes. On 8 s of Hiplet: hands found 83 and 90% of frames to 90 and 98%, the fingers' frame-to-frame
  wobble 21 and 30 degrees to 17 and 19, her fists fists; about 10 s more. You da One gains less: 87 and 87% to 93 and 94%, wobble 22 and 30 to 24 and 24. The models can't be passed on: only a copy set up by hand is used.
  With Their hands unticked when the helper starts, it's told not to read them (985, `--no-hands`); ticked afterwards, the window's own reader looks for them.
- **The squat stays mended with hands or face read** (964). 8.70's 963 worked only with both unticked: `palmFromHand` and `headFromFace` make the points anew and
  handed on the notes they knew by name, so `legs` was lost. `withNotes` hands on every one. Hiplet's knees bend 57 degrees with neither, either and both.
  `helperBench` now reads hands and face when asked, as the window does: it never had, so films made with it had stiff hands, and missed this fault.
- **A dancer with bent knees isn't sat down** (963, seen by the owner; 25 Dec 2026, for the release after 8.69). `seatFix` took the Hiplet dancer, on her toes with bent knees, for
  someone on a chair for the whole clip, and raised her thighs level: the Sim's knees bent 96 degrees, hers 60. It now also asks the picture (`legsSeen`: hips to ankles, in
  torso lengths). Hiplet's knees now bend 57 degrees. **That measure is gone (973, 984; for the release after 8.73)**: from the front it took the chair-stand clip's
  sitter for a dancer too (1.15 to 1.52), and a child's legs or a camera above moved it. `legsSeen` is now how far the knees are below the hips against the ankles below
  the knees. By the helper: the sitter 0.37 to 0.52, front and side on, 0.9 to 0.95 standing; the Hiplet dancer 104 to 111 s in, 0.67 to 0.79. In the window: the sitter 0.29 to
  0.66 from the front, a woman on a chair about 0. Over 0.6 isn't a sit (the middle one of 15 frames), unless the reading itself is folded (`folded`: thighs over 55 degrees out from
  the back, shins within 20 of it), which is what someone filmed from well above still is. Ankles out of the picture: as before.
- **Copied legs no longer shake** (671; 25 Dec 2026, for the release after 8.69). The capture helper's own reading is steady; the shake was put in by planting the feet.
  - `easePins` (smooth.js) eases a planted foot onto its spot over the four frames before it lands and off it over the four after, in both places feet are
    planted (`motionFrom` pass 2 and `smoothFix`). It used to jump up to 18 cm in one frame. While planted it's held exactly, as before.
  - A foot going over the floor faster than 0.5 m a second isn't planted (0.9 to let go of one that is), where the picture gives a path. A dragged foot stuck, let go after
    18 cm and stuck again, a few times a second.
  - `smoothFix` eases how far it carries the body over about half a second: it jumped up to 5 cm as the other foot landed.
  - Measured on 8 s each of Hiplet, You da One and JumpStyle through the helper, as the share of knee and foot points that jolt more than the video's own (over one and a half
    times its change of speed and 20 mm): the plain copy 17, 20 and 20% to 2, 4 and 2%; with the usual fixes 9, 4 and 2% to 3, 3 and 3%. Average joint error 3.98,
    5.20 and 7.15 cm to 3.79, 4.98 and 7.00. Hiplet read by the window itself, without the helper: 7% to none, and 2% to none with the fixes. `CAPTURE.easePins` off gives the old way, for measuring.
- **Faults from the check of 8.67** (plan 941 to 961; 25 Dec 2026, for the release after 8.68):
  - `recolour.with_outfit` (941): 13 parts of three later-pack styles (Caesar bald, sweep, updo) say they're hair by "parts" alone, not "outfit". About
    120 of the game's outfits are marked the same way and are still missing from Studio's lists (962, not built).
  - `wear_on` keeps only the beard, glasses and jewellery from what they wore (941). It kept the old hairstyle's scalp piece too, which showed under
    a thin new one, in Try on and in Make for the game's preview.
  - `photo_sims_in_game` answers `hair_ages`, and `savedsim.make` says "bottom" when it had to pick another (942, 943).
  - `measured.text_now` lets furniture and decor made before 8.61 be put back: their old description goes through today's letters, and the kept
    recipe follows the new file (945). `recolour.slug` is never over 24 letters, as `measured.check` asks (944).
  - `_plain_words` answers "cut" when a name was only too long (955). `plaintext.name_words` keeps everyday marks (952).
  - Copying a dance: the time guess counts the second look by how many frames it will look at (`again`; 948). Timed on two clips: about one
    found frame's worth each, and a third of that past where they were last seen, as most of those are given up on.
- **A photo Sim's chosen bottom and made hair colour in the game, and accents in made names** (O2, 657, 661 and the text part of 724; 25 Dec 2026,
  for the release after 8.66). All three were seen on the Legacy copy first (docs/HISTORY.md).
  - `BOTTOM_IN_GAME` and `MADE_HAIR_IN_GAME` are on. `_new_colour` lets only a new colour of a game style through, by the records kept with made items
    (`_made_chain`); a new shape of hair wasn't looked at there, so those Sims still wore the style it was made from.
  - **Since 28 Dec 2026** (that day's Legacy sitting) new shapes and hair from Downloads go in too: `_hair_switch` names the switch a style goes in by
    (`MADE_SHAPES_IN_GAME`, `DOWNLOADS_HAIR_IN_GAME`, kept in the file's `uses`), and `cc_check.CUSTOM_HAIR` lets hair in a colour of its own through, the
    Sim's hair colour then being that one. `_made_hair` only takes a part made for their age: the game took a made style with no teen version off a
    teen as it loaded her. A made hat on a photo Sim works in the game as well, but the photo window doesn't list hats, so nothing asks for one.
  - `plaintext.game_text` keeps what the game's text can show (`GAME_LETTERS`: the letters its own text has in the languages drawn with the same two
    fonts as English, counted in its files, and Turkish) for the names and descriptions of furniture, decor, walls, floors, roofs, fences and
    ground paints. Text lists are written as UTF-8. File names, OBJD names, GUID seeds and resource names stay in plain letters; a file whose name has none is
    called by what it is, and `recolour.slug` adds 4 hex digits so two of them don't share IDs.
  - `cc_check.shown_text` takes those letters in names and descriptions only, as proper UTF-8. Everything else is still held to plain ones.
- **People who aren't there, and doubtful frames with nothing to go by** (plan 804 and 902; 25 Dec 2026, for the release after 8.65):
  - `sureOf(p)`: the pose model's average score for the shoulders, hips, arms and legs inside the picture (a point outside it is a guess, so
    someone waist-up isn't marked down). Two out-of-focus stage lights taken for a body on its side scored under 0.4 in 87% of their frames;
    the least sure real dancer in ten clips, in 30%. `clearOnes` leaves out anyone it's sure of in under a fifth of the frames it found them in,
    unless they were clicked: the copy box and captureBench use it, music videos (who always have clicks) don't.
  - `clearly(tr)`: how much of the part they're there for in runs of four sure frames or more. Under a third of the time they're there at all
    (`hardToSee`, 946: it was a third of the whole part, so someone who came on late was called hard to make out), step 2 adds "and hard to make
    out", and the preview says the copy may be wrong.
  - `secondLook`'s `holdsUp`: a doubtful frame with no good one in its shot was dropped unseen (634), and so was anyone under two fifths of their
    size (now only where that lasts under four frames). Both are looked at again where they were found, at the size they were found, and kept if the heavy model sees the same body there
    (within 0.35 of a torso) and is sure of it. A frame or two alone and small, or crushed flat (JumpStyle's), still goes.
  - Not caught: a head or a hood the model is sure is a body. It's said to be hard to make out, as it comes and goes.
- **Studio's small faults from the outfits and matching report** (plan 634 to 636, 657, 660 to 662, 666, 668; 24 Dec 2026, for the release after 8.64):
  - **Hair in the photo's colour** is worn (657): the photo Sim's `style` becomes the made part itself (`make_into_game` answers `worn`), where
    only its family was kept (`hairg`), which nothing drew. For the game, `into_the_game._made_hair` picks it from `photo_hair_db`, behind
    `MADE_HAIR_IN_GAME` (passed on the Legacy copy, 25 Dec; on after 8.66), and gives the Sim the made hair's own colour, or the game takes it off.
  - Put in the game answers `off`: `style`, `blush` (face details take blush's place) and `acc`, each said in the window, and for a family too.
  - **A lone wrong find** (634): on JumpStyle one frame in a long absence, lying flat, laid the Sim on the floor for the rest of the clip.
    `suspectFrames` now calls a body under two fifths of its usual size collapsed, and a frame or two found with nobody for five frames either
    side "alone"; neither guides the frames round it. Joints 15.3 cm off before, 10.9 after; the hips' drop there 0.74 m before, 0.2 after.
  - The first photo's note (dim, blurred, small, smiling) shows, with head tilt (20 degrees) and side light added; the limits were set by eye on
    the 34 sample portraits. An extra photo's angle, changed in its menu, is the one it's read at.
  - The capture helper is the first choice where it's set up (`scMvHelper` remembers another), and can be gone back to like the page's own finds.
- **The copy box in three steps, with a preview** (plan 630 and 631, 24 Dec 2026, for the release after 8.63):
  - `web/scene/copy_box.js` (`motionDialog`, moved out of smooth.js): The video, Who's dancing, Preview, each with one main button
    (Find the people, Make the copy, Add to the scene). The page is built once a video and the steps are shown and hidden (`go`), so
    the one `<video>` stays. Closed at step 2 or 3, the people stay (`MV.end`, called by `mvStop`, keeps them as `MV.bgDone`);
    Discard lets them go. The closer looks (second look, facing, hands, face) are kept a person (`looked`), so Back, the preview's
    ticks and Make the copy again don't look at the video twice; hands and faces read apart are put together by `detailWith`.
  - In a video over 40 seconds (`TRIM_WHOLE`) the strip shows the stretch round the part, at least 20 seconds of it, and a bar under it
    moves the part along the whole video.
  - `web/scene/copy_preview.js`: `copyPlayer` plays the movements on the chosen Sims in a 3D view of its own (`PH.dlgView`), kept in
    step with the video, which leads while it plays. Nothing in the scene, Undo or `MOTION_REPORTS` changes before Add (`motionFrom`
    is asked not to keep its report). "As copied" is with feet off and no fixes. When the camera went round them, that now holds with
    or without Copy the camera's moves.
  - Smooth and fix (`fixDialog`) uses the same player, choices and words (`fixWords`), on one joined movement or all. Keep feet on
    the floor (`scMvFeet`) is how it's copied, and only in the copy box; Never through the floor and Keep planted feet where they are are
    fixes (one tick in 8.64, apart again since). A new copy starts on Normal smoothing (`fixStart`), its ticks as last left; Move like a Sims 2 animation
    starts unsmoothed, as its poses are meant to stop and start.
  - `smoothFix` smooths the body's height, travel and every bone shot by shot, not only the turn: a cut used to blur over the frames
    either side. `fixMetrics` also counts planted feet and the share of frames clear of the floor.
  - Tried on the You da One practice clip (40 to 48 s, two of six people): people found in about 50 s, the closer look in about 60 s,
    which the box said as "About a minute"; a tick in the preview answers in under 0.1 s, Move like a Sims 2 animation in 15 s the first time.

- **A top and a bottom chosen apart, and clothes found by themselves** (24 Dec 2026, for the release after 8.63):
  - **Try on** (`wardrobePanel`, `wornWith` in `web/scene/moves.js`) lists Tops, Bottoms, Full outfits and Hair.
    `studio_bottoms` lists part 16 by the rules `bottom_for` has, custom content by its fields; `wardrobe.json` takes
    `kind=bottom`, and its clothes carry their part and categories. `wear_on` takes the bottom (`wbottom`). `face3d.body` sends
    `keys` and `part` to Studio only, so the page knows what's on. A new top keeps the chosen bottom, or their own when it's for
    the same kind of wear; a new bottom keeps their top, even one Create-a-Sim doesn't list (Bella Goth's), and from a full
    outfit a top is picked and named. A scene stores `wear.bottom` and `bname` only when one is chosen, so other scenes open
    in older versions as before; **one with a chosen bottom doesn't open in 8.63 or earlier**.
  - **Photo Sims** keep `bottom` and `bname` beside `outfit`, chosen in the same panel (one kind of wear at a time: 1096). 8.63 and earlier
    don't list a photo Sim saved with one, though it stays in the file. From this version `photo_sims` leaves out what it
    doesn't know (`PHOTO_KEYS`) instead. Into the game: `BOTTOM_IN_GAME` (passed on the Legacy copy, 25 Dec; on after 8.66).
  - **Found by themselves** (`lookForWear` in `web/scene/online.js`): after the fit, the closest hairstyle, then the closest
    clothes when the pose model sees both shoulders and both hips. Put on only while nothing has been chosen, saved or tried
    on meanwhile, else only listed; it stops when the window closes or another photo is read. Not in the measuring runs
    (`photoFlat`), which press the buttons. On a drawn Sim: hair after about 7 seconds, clothes at 17, the first time.
  - **Remembered:** Their face starts ticked in Scene and in music videos, under one new setting (`scCopyFace`: the old one
    held whichever was opened first); Keep feet on the floor and the camera are remembered, in each apart.

- **From a photo, stage 6 (part 1, no model)** (Phase 6, 16 Dec; `web/maker.js`'s tables form, "From a photo"):
  the photo is read in the page only (`photoOpen`, at most 1,600 across). Two clicks on a known length set the scale
  (`photoScale`), two on each edge give the width and depth (`photoSizes`, clamped to `measured.SIZE`), and a dragged box
  is squared into a 256 by 256 PNG (`photoCrop`) sent as `top_picture`/`frame_picture` with a finish of "photo".
  `_table_picture` reads it (`paint.png_read`, exactly 256); `measured.picture_texture` makes it a solid DXT1 texture
  named after its material (`<model>_top_txtr`), and `measured.check` takes a material's texture as either one of the
  game's or that picture of its own (256, DXT1, nothing else).
- **From a real building, stage 7 (part 1)** (Phase 6, 16 Dec; `building.py`, `studio_server.lots_area` and
  `lots_building`, `web/lotmaker.js` B): `lots_area` lists the buildings 80 m round the typed position
  (`building.place_of` takes "lat, lon" or any map link holding them; `osm_outline.fetch_area`, cached) or in the
  player's map file (base64, at most 5 MB), nearest first, 200 at most, with ODbL's credit. `building.proposal`: the
  outline turned by `lined_up` (the length-weighted mean of 4 x each edge's angle, over 4), then the quarter turns asked
  (None: 0 or 1, whichever takes the smaller lot), on the plan's axes (north up), sampled at quarter metres by
  scanline (even-odd, so courtyards stay open) and laid on tiles at the best of 16 quarter-metre offsets (a tile when
  most of it is inside); the smallest template with 10 clear all round where it sits on flat ground (`_spot`: centred
  along the street, 2 tiles back, else the nearest flat place; the template's sloping tiles from `_lot_ground`), else
  where it would go, with the count; storeys from levels (or a height of 5 m or more), at most 2; roofs from roof:shape
  (none given: a gable on houses and their like, none on others), greedy largest rectangles of 2 by 2 or more, 8 at
  most. The page makes walls round the tiles on each storey, floors on them, roofs on the top, and the description
  carries the credit (plain ASCII, as lot descriptions are). Tried live 16 Dec: Cambridge's Pightle (2 levels, 21 by
  17 m) proposed in 40 s from Overpass, 0.3 s from the cache; Check passed (71 parts).
- **The front from a photo, stage 7 (part 2)** (`web/lotmaker.js` F): the four corners clicked (bottom left first,
  anticlockwise as seen) map the unit square onto the photo (`squareToQuad`, Heckbert's projective mapping), which
  `facadeFlat` samples at the front's size on the plan (its columns' extent by 3 m a storey, 40 pixels a metre, at
  most 1200 by 600). A box's storey is from its middle's height; windows are one a metre of its width (at least one),
  centred on it; doors one a box, ground floor only. Each goes on the tile nearest the street in its column, facing
  it (direction 4), if that wall is there and free and a door's outside tile is off the street; the rest are counted
  as left off. One Undo step for them all.
- **The inside, stage 7 (parts 3 and 4)**: `lotmaker.js` `stillFrom` gives a canvas from a photo, or from a video at
  the moment the player picks (a small dialog over the Lot maker; Escape cancels). R, From a photo of a room: a click
  takes a 9 by 9 patch's mean colour; `studio_server.lots_colours` answers each colour with the five nearest walls or
  floors (`coverings.colour_of`: the mean L*a*b* of the texture's 16-pixel picture, all of them worked out once per
  3D index, 3.4 s on the owner's PC; `coverings.nearest`: plain L*a*b* distance), and the page shows those in the
  lot's own lists. `roomscan.py`: RoomPlan's CapturedRoom JSON (or a CapturedStructure's rooms), each surface's
  middle (transform column 3), its own x axis (column 0) and length (dimensions[0]) on the floor (x, z); turned by
  `building.lined_up`, ends rounded to whole metres, straightened, cut into tile edges; openings take out the edges
  they span (not under `OPENING_LEAST`: a real one was 3 cm); doors and windows the edge nearest their middles, one an
  edge (rooms of a house list their shared door each), windows one a metre; objects their middle's tile, kept inside,
  and a word (`CATEGORIES`). Transforms are read as 4 columns of 4 or 16 numbers, as Swift may encode either. Tried on
  13 real scans (16 Dec 2026, research r20); three are kept in tests/data/roomplan with their MIT licences, Apple's 11
  rooms of one house among them, put together as one scan's rooms (they share one frame), as the page does when
  several scans are picked at once. `lots_scan` places it like a building (or on the size chosen); the page keeps walls already there,
  floors the rooms its walls close (`regions`), puts doors and windows on the room's side and things the game has by
  name (`THING_WORDS`), and on a lot from a real building moves it to the outline's corner.
- **Decor from a photo, stage 6 (part 2)** (Phase 6, 16 Dec; `photoshape.py`, `measured.py` kind "decor", `web/maker.js`
  "Decor from a photo"): the player draws round the thing (`decorMask` fills the outline, crops the picture to 256 with
  the outside in the thing's average colour, and reads a profile: half its width at 24 heights). Shapes:
  `photoshape.turned` spins the profile (24 steps round, closed top and bottom), or `photoshape.from_grid` takes the
  surface (naive surface nets) from the model's 64-point grid. Then `biggest_pieces` (strays under 5% go),
  `simplified` (vertex clustering to the detail asked, 200 to 2,000), `smoothed`, `placed` (stood on the floor at the
  tile's middle, the height asked, turned; refused past the tile) and `wrapped` (u round the upright from the game's
  front, +y, which sofas' backs and toilets' tanks show; v down from the top; faces across the join get points of
  their own). `photoshape.picture` puts the crop in the left half and its mirror in the right. The game object is
  "Sculpture - Vase Collection" (one model, no far view, a ground shadow, a TTAB), its material the matte
  `sculpturevasecollection_flowers_lilly` (cull none). The model: TripoSR's picture half 8-bit
  (cgb/triposr-onnx-webgpu, MIT) with ONNX Runtime Web's WebGPU build (its asyncify .wasm), all six files in
  `<data>/studio/models/triposr`, hashed once (`SHAPE_MODEL`); the page frames the cut-out photo to 0.85 on mid grey at
  512, runs it on WebGPU, samples its planes itself (bilinear, align_corners false, radius 0.87) and the decoder on
  WASM, turning the model's front (+x) to the game's (+y). Trial on the RTX 4070: 4.4 s from click to shape.
  `SHAPE_MODEL_URL` is the tracker's GitHub pre-release models-2 (the owner's choice, 16 Dec; its notes credit TripoSR,
  MIT, DINO, Apache-2.0, and ONNX Runtime Web, MIT, with the three licence files beside them). `decor_model_get`
  (POST `/api/studio/decor/model/get`, on the player's click after the panel names the model, 514 MB, its source and
  licences) fetches only the files not here and matching, each through `online.fetch_model` (GitHub only, size and
  SHA-256 checked, a .part file renamed only when right); the panel follows `model.job` from `decor.json`.
- **Tables from sizes, stage 5** (Phase 6, 16 Dec; `studio/measured.py`, `web/maker.js`'s "Tables from sizes"):
  `measured.make` copies a game table's whole object group (`KINDS`: "Table - End - Octagonal" and "Table - Coffee
  End - Value 1" from Base's objects.package) into a group of its own (0x7F + CRC-24, `free_group`), the OBJD with a
  new name, GUID (`free_guid`, past every object and covering GUID; the proxy GUID word 0x1D follows it, as the
  game's own do in 3,309 of 3,314) and price, the CTSS with the player's text,
  STR# 0x85 naming the made model and NREF its own name (r19); everything else byte for byte, and only from a game
  table whose code doesn't hold its own GUID or group (`object_files`). Its CRES and GMND are the game's renamed (`renamed`:
  names and links), so its slots and routes are the game's; the SHPE is the game's with its parts rebuilt
  (`shape_with_parts`: the game's ground shadow, then "top" and "frame"); the GMDC is built (`shape_groups`: boxes
  wound as the game's meshes are, top at the slot's height, inside the tile); two TXMTs are the game table's material
  with one of the game's floor textures each. `measured.check` is the checker's side, reached from `cc_check._check`
  only when the server called `World.allow_objects`. Routes: `/api/studio/tables.json`, `/api/studio/tables/check`,
  `/api/studio/tables/put` (refused while `MEASURED_IN_GAME` is off; OBJD is also held in `AWAITING_GAME_TEST`, and a
  made table waits only on that). Record kind "table" (Undo from the made list). Tests: `tests/test_measured.py`
  (made-up game table), `test_studio.test_made_table_routes`, the page check, writer prints `made_table_*`. Checked
  against the real base game too: all three bases of both kinds pass, 14 kinds of tampering are refused.
- **The Lot maker, 8.61** (plan 240, 266 to 274, 278): `web/lotmaker/things.js` (the Things tool's bar, its colours on the plan), `sizes.js`
  (a size's change keeps the plan if it fits: `shiftFor`, `shiftPlan`, then `thingsFit` against the new size's things) and `answers.js` (Check's answer,
  the names the game can't show). `picker.js` lies over the plan and takes things too; their pictures come from `/api/studio/lots/thingpic.json`
  (`server_parts/thing_pics.py`: the game's mesh with its small texture level, drawn on the server in about 0.05 s and kept in memory).
- **Beds** (29 Dec 2026, `madebeds.py`, `BEDS_IN_GAME`, on since that day's Legacy sitting): the game's cheap single and moderate double with a frame of the player's
  sizes. A bed's mesh is mostly bedding that moves on some fifty bones, so it isn't built from nothing like the other pieces: `_spans` takes the game's mesh
  apart, `put_together` puts it back to the byte (every base game bed, `test_gamebytes`), and `reframed` swaps only its still "frame" group for two of ours,
  boards and base, with that bone's clickable shape. The bedding, its bones, slots and the see-through piece Sims fade under stay byte for byte. The wall shadow
  is stretched to the headboard's height. The checker makes the whole mesh again from the frame it reads and wants the same bytes, then judges the frame by itself:
  inside its tiles, nothing beside the bedding above the base where Sims get in, something under the mattress, and a headboard. Its game files hold two bedding
  pictures more, "stripes" and "template", their makers' layout pictures, never offered (2299). A photo as a finish, on any furniture from sizes, goes in bottom row
  first, as a made side has its finish's first row at the foot (2303), and `measured._box` lays it on left to right as each side is seen, the top as
  seen from the front (2305: the front and one side had it back to front). A finish of the game's is laid from the tile's middle, a metre to a picture, as the
  game's own; a photo has one whole picture's middle on the piece's (2322, `measured.photos_centred`: its edges met down the middle of a piece on one tile), so a
  piece up to a metre each way shows one unbroken picture, cut evenly at its edges, and a bigger one has a whole one in the middle and repeats it either way. All
  its parts go by the whole piece's middle, so the photo runs on from one to the next. Pieces already made keep theirs. The bedding is one of the
  game's own, 16 of them. If a made name has the number of something of the game's (about one in 300), the next is tried.
  The base's points go in right after the boards', never at the end of the mesh: every game bed keeps the pillows' points, the only ones with blend shapes,
  last. In the first sitting they came after those, and as soon as a Sim got in the base and legs were drawn from the wrong memory and flew across
  the lot, while an empty bed looked right. `check_model` and `test_gamebytes` hold both to that order.
  One made double at the lot's edge offered a second Sim nothing; the same bed on open grass took two, so that is the game's own say about the place.
- **Furniture that opens** (28 Dec 2026, `madeshapes.MOVING`, `MOVING_FURNITURE_IN_GAME`, on since its Legacy sitting that day): a wardrobe (the
  game's Armoire - Art Nouveau) and a chest of drawers (Dresser - Colonial). The game's animations turn the wardrobe's bones `l_door_rot` and `r_door_rot`
  90 degrees and slide the dresser's `drawerup_trans` 56 cm, always from the same place, so the hinges (x -0.147 and 1.148), the drawer's height and the
  handles stay the game's and the size changes round them. Every corner moves with one bone. The mesh carries the game mesh's own bones, and the shape it's
  clicked by goes on each bone in that bone's space, with none for the whole, as all the game's have it (`dbpf_write.bone_shapes`, held to the game's own two
  in `tests/test_gamebytes.py`). `madeshapes.check_moving` reads one by its own numbers: each part shut within its room, something to hold where the hand
  goes, nothing still in the way. Seen in the sitting: Sims changed clothes at each, the doors and drawer opened and shut with the hand on the handle, and
  both were there after saving and reopening the lot. Not tried: a child using one, and Undo with one standing on a lot.
- **Furniture from sizes in 3D** (8.61, plan 277): `web/makersizes.js` draws the server's own boxes (`tables/shape`) with the chosen finishes on a 2D canvas.
- **The Lot maker: foundations and porch steps** (8.45; `studio/lotfoundation.py`, `studio/lotsteps.py`,
  `web/lotmaker/foundation.js`): the plan's `foundation` is "brick" or a wall covering's GUID for its sides, and `steps` rows are
  `[x, y, way down 0/2/4/6]`, the step tile of the left-railed flight (`lotsteps.beside` gives the other). `L.base` and
  `L.things` with the key `steps` on the page; `raised()` works out the raised tiles as `lotfoundation.raised_tiles` does.
  `built_lot(foundation=, flat=)` builds it (`flat`: the tiles steps stand and land on, levelled too), things go in after with
  their level one up on the house, then `lotsteps.place_steps`. `_lot_steps` finds a whole flight of each rail in the shipped
  bin lots. On since 22 Dec 2026 (`FOUNDATIONS_IN_GAME`). Tests: `tests/test_lotfoundation.py`.
- **The Lot maker: the newest lot version, spiral and sweeping stairs** (8.46; `studio/lotversion.py`, `studio/lotstairs.py`,
  `web/lotmaker/stairs.js`): `_lot_top_version` lists things up to version 216; `_lot_build` raises the template (`raised_parts`)
  only when a thing on the lot doesn't fit it, and hands the checker the game's template as it is. The checker raises it again
  (`source_for`), takes that down to the template's bytes with numbers of its own, and compares with it. On since
  22 Dec 2026 (`NEWEST_THINGS_IN_GAME`). Tests: `tests/test_lotversion.py`.
- **The Lot maker, stage 4: doors, windows and things** (Phase 6, 16 Dec; `studio/lotthings.py`, `web/lotmaker.js`):
  `lots_things` (`/api/studio/lots/things.json`) lists one of each kind of thing the game's shipped bin lots offer
  that fits the size's template (`_lot_offers`, read once per install, 2.6 s over all 69; `LOT_THING_SKIP` leaves out
  stairs, chimneys, mailboxes and the like), keyed `<pack>/<lot number>/<lead id>`. The plan's `things` rows are
  `[key, x, y, direction 0/2/4/6, storey]` (`_lot_ask`), placed after `built_lot` by `lotthings.place_things`;
  `cc_check._check_lot` reads them with `strip_things` (kind THING). Put and Save as a Sims2Pack refuse them while
  `THINGS_IN_GAME` is off. (28 Dec, Legacy sitting) A door's parts keep their own entries in ObjM's table (`wakes`: when each one's script next
  runs); with "never", as the other things have, a door opened once and never shut. The Lot maker tells which of the lots in the bin have such doors from their own files (`doors_open`, 2274, 2284; tried on the shipped lots' 470 doors with their times taken off: all but the bookcase door told, and nothing else). (r36, 17 Dec) A set is its lead and every object naming it (an XMTO's last i16, else field
  19), each id's XMTO read before a leftover XOBJ; only the lead needs and gets an OBJT record; a door is a lead with
  field 13 low byte 4 and parts 1 or 4, a window 164 with parts 161 or 164, both with parts each side of the wall
  (one part with 4 is a sink or lamp hung on a wall, not offered); a thing all 0. Each part goes to the lead's tile
  plus its offset turned with the lead, with that offset in its XMTO's first i32s; a thing may not straddle a wall.
  Sets of more than one part are offered only with `MULTI_PART_THINGS_IN_GAME` (off); the things list sends each
  set's `parts` and `dir` so `thingTiles` draws and checks every tile. On the shipped lots that fit a template
  (version 190 at most): 18 doors, 11 windows and 10 multi-tile things, each copied four ways and passed by the lot
  checker. The page's Things tool (`L.things`: plan tile, the game's direction, storey) puts a door or
  window on the nearest wall of the tile clicked, facing away from it (`wallKey`; a door's second part takes the tile
  across, `thingTiles`), and a thing on the tile, turned with Turn or R (`L.thingDir`). The game's direction 2 faces
  the plan's left (measured from the shipped lots' dining chairs at their tables). The walk check counts doors; Erase, Undo, Clear,
  `planOut` and `fromLot` carry them; Furnish in the floor plan steps picks the tool.
- **The Lot maker, stage 3: the builder** (Phase 6, 16 Dec; `lotwalls.built_lot`, `web/lotmaker.js`): Room, Wall,
  Floor, Paint and Erase on the plan, with Undo and Redo. The page keeps whole-tile walls with the covering on each
  side and floor tiles, works out rooms as the writer does (Paint fills a closed room), shades what it can't build on
  (2 tiles from the sides and back and 11 from the street edge, ground that isn't flat, from the preview's `ground`), and sends the plan on Check.
  A floor plan picture can go under the plan (`G` in lotmaker.js): scaled from two clicks and a length, or by Find
  the scale, which sends it once to `/api/studio/lots/planread` (studio/planread.py: Windows' own text reading through
  Windows PowerShell, a temporary copy deleted straight after; nothing leaves the PC). The page then measures the room
  round each size label on a wall mask (r28: dark < 110, strokes under half a wall dropped, door gaps bridged, 21 rays
  each way, 75th percentile), keeps estimates within 15% of the median, and falls back to the total area, then to two
  clicks. The Scale (`L.roomScale`, r26, called Room size before 8.35: 1.2, 1.5 default, 2.0 tiles a metre, or life
  size) also scales room scans and real buildings (`scale` in building.proposal and roomscan.plan).
  Room checks (`roomChecks`, r29) warn about a door
  with no free tile on a side, a fitting with no free side, and labelled or fitted rooms under the game's own smallest
  sizes; they never refuse. Moved with Move picture, and Trace walls proposes walls along its dark lines at tile edges. Lots
  started From a floor plan show the steps strip (owner, 16 Dec: floor plans only). Show in 3D (`V3`,
  `/api/studio/lots/view`) draws the made lot with Scene's own lot readers on a flat lawn, from the street; it
  follows the plan as it changes. The plan is the lot mirrored from its arrays (the street is their x 0 to 9), so
  walls' coverings swap sides on the way out (`toLot`; CLAUDE.md, "Which way round a lot is"). Roof (stage 3b)
  drags a rectangle of tiles for a roof in the chosen shape (gable along the long or the short side, hipped); the lot
  keeps one roof covering (`#lmRoof`, the catalogue's XROF entries, or the game's own). Erase takes a roof only when it
  covers it whole. The view draws them (`lot_view_roofs`). Ground floor and Upstairs (`L.level`, `L.up`; `L.segs` and
  `L.tiles` are the storey being built on) switch storeys: upstairs shows the ground floor faded under it and builds
  only over its floors and room insides (`supported`), and its walls, floors and roofs go out with a last 1. Room
  size (`ROOM_SIZES`, or typed metres in `L.rw`/`L.rd`) makes the Room tool place a room of that size with one click,
  its corner under the pointer (`rect`). The right panel's walk check (`walkCheck`) counts closed rooms with no door
  on each storey and an upstairs with no stairs; `L.doors`/`L.stairs` stay empty until stage 4 places them. Game
  memory shows Phase 4c's gauge line from `/api/memorypeak` (a lot of the game's own things adds nothing new).
  Use in a scene closes the Lot maker and opens Scene with `{madeLot}`: the lot's request as it is then, with a key.
  Scene keeps it in `S.scene.lot.made` and draws it from `/api/studio/lots/view` with a `where` (front: 2.5 m before
  the ground floor's walls on the street side, never on the street; inside: the middle of the walls; middle: the
  view's own), turned a quarter more (`lotTurn`) so its street side faces the camera as "As built" does for placed
  lots. Nothing is on it yet, so Scene offers only Where, Turn and Walls.
  The lot being built is kept a moment and a half after each change (`keepSoon`, `keep`: one request at a time, the
  last change always kept, and any change waiting kept as the Lot maker closes) as `LotPlans` in
  `<data>/studio/lotplans/<id>.json`, the same request Check sends, checked by `_lot_ask` both ways. Lots you're
  making lists them (`plansList`); Carry on reads one back onto the plan (`fromLot`, planOut the other way) and Delete
  moves it to `studio/removed/lot_<id>.json`, with Undo. Over Scene, the Lot maker keeps its own keys (Scene's
  `outside` leaves `#studioLots` alone, as it does Make for the game).
  Build cost (`price`, research r17): §70 a wall piece on either storey, each side's covering at its catalogue
  `cost` (now in `_lot_coverings`' rows), each floor tile at its floor's cost, summed in quarters and rounded down
  once; roofs cost nothing. It matched the game's stored total on 20 of the 64 bin lots, so it says "about".
  Save as a Sims2Pack (`lots_sims2pack`, research r10): the package Put in the lot bin writes, as the pack's only
  file `lotSegmentForUpload.sims`, type Lot, through `sims2pack.write`; made in the outgoing folder and saved by the
  browser through `/api/studio/share/file`, like a shared file. Off with Put in the lot bin.
  Made items and saved Sims (`made_sims2pack`): only files the made record has as saved, not undone, and still the
  same SHA-256 as made; a tracker-made file one of them needs (`needs_downloads` under "Sims 2 Tracker made") is added,
  other Downloads files are only named back. Type text per file from the packager's table (r10 §3, r13 §1):
  `sim` (root `Sim`), `Object`, `WallPattern`/`FloorPattern` (from the covering's catalogue entry), `Hairtone`, `Top`,
  `Bottom`, `Fullbody`, `Eyecolor`, `Skintone`, `FullFaceMakeup`; the Clean Installer sorts by content (r12), so the
  text is a label. On already: it writes nothing to the game.
  Shared lots (`share.py` kind `lot`, `lotplans/<id>.json`; `sharing._read_lot` checks each with `LotPlans.check`):
  a friend's file adds each lot not kept already (compared by content, under any ID), under a new ID where theirs is
  taken; Export all picks them up as it walks Studio's folder.
- **Lot check** (Phase 6 extra, `lot_health`, `/api/studio/lots/health.json`): each lot file's placed things
  (`lot_object_record`, the game's helpers left out), those whose model is in neither the game nor Downloads
  (`lot_planner`'s view, as Scene draws lots), busy where the count is three times the neighbourhood's middle and at least
  `LOT_BUSY`, and the game's crash reports whose prefix and lot name match, near the limit as `stability.crash_words`
  judges. Rooms out of reach (`lot_reach`, research r21): areas are (level, room) from array 9 (4 u16 a tile, one a
  quarter), joined by doors, archways, gates and secret bookcases (their tile and the ones before and behind it along
  their yaw: 0: -y, 90: +x, 180: +y, 270: -x; 1,915 doors on the Legacy copy's lots agree), "Connected Arch" markers
  (their tile and the four round it; step-over helpers join nothing, r21), modular stairs (from each Portal A down its steps, a
  quarter tile and 0.1875 m apart, to the floors past each end) and one-piece stairs (their base's rooms to every
  room a storey up within 5 tiles). The walk starts at the Portal - Pedestrian and the ground's room 0. Rooms count
  only with a floor in most of their tiles, 2 tiles or more, and things Sims use (`LOT_REACH_NO_USE`; held things
  at 0,0 left out). A lot with a pool, a lift or stairs not followed, and a room shut, isn't judged. On all 278 lots
  of the Legacy copy's 8 neighbourhoods: 2 said (Belladonna Cove's Lot 22 upstairs kitchen, Lot 42's fenced
  playground), 7 not judged, 6.6 s in all.
  Pieces the game makes as they're placed (modular stairs), Sims' held accessories and variants wearing the game's
  own materials (the tech windows) aren't called missing: on the Legacy copy's three shipped neighbourhoods nothing
  is. Busy was twice the middle and 400 at first, which named 6 to 11 shipped lots in each; now three times and 800.
- **Lot history** (Phase 6 extra, `lot_history`, `lot_from_backup`, `/api/studio/lots/history.json`, `lot.json?from=`):
  the lot file now and in the newest `LOT_HISTORY_MOST` backups that hold it, each against the one before by placed
  things. For the 3D view a backup's lot file and neighbourhood file are copied out (with their own times, which name
  Studio's cached pictures) into `<studio>/lothistory/<hash>/<prefix>`, the last `LOT_HISTORY_KEEP` kept, and drawn
  with the neighbourhood's own Downloads. Pictures of each draws them in turn and keeps a JPEG of each in the page.
  Each draw gets a new canvas: S3View's close lets the old canvas's 3D context go for good (the Lot maker's own Show
  in 3D reused its canvas, so it went blank after the first change; fixed with it).
- **A family and their home** (Phase 6 extra, `lots_family`, `lots_family_undo`, `/api/studio/lots/family`): the lot
  built and checked first, then each photo Sim through `photo_sim_into_game` and the lot through `made.save`, as Put
  in the game and Put in the lot bin do; if one fails, the Sims already in are undone (newest first) and the reply
  says "Nothing was put in". Undo all undoes the lot and each Sim, and names any that couldn't be. At most
  `FAMILY_MOST` (8). The player places the lot, builds the family from the Sim Bin and moves them in with the game's
  own tools: the tracker never writes a household or a neighbourhood.
- **The Lot maker, stage 2b** (Phase 6, 16 Dec; `studio/lotwalls.py`): a lot with one room. The writer grows the
  template's nine tile arrays to the ceiling level (level 0's heights + 3 m, as every shipped lot has), writes the
  room's walls into wall graphs 5, 6 and 7 with their rooms, 0x18 and 0x16 without, and layer 4, fills in the three
  room maps itself (the game doesn't on load) and names the wall and floor by their catalogue GUID in string maps 0xD
  and 0xE. The world record's top level and each graph's level count go up with the arrays: the game loads the
  levels the world record names and never adds one (research r15). Read from Tiny House: a wall's first room is on its right, and the layer's first pattern goes on that
  side. Only on flat ground clear of the edges (`lotwalls.safe_area`: 2 tiles from the sides and back, 11 from the street edge, r25).
- **The Lot maker, stage 2** (Phase 6, 16 Dec; `studio/lots.py`, `studio/web/lotmaker.js`): a screen of its own in
  the side bar, opening on the ways to start a lot (the owner's mock-up; only an empty lot works yet). An empty lot is
  the game's own lot template of that size, every part copied byte for byte, plus what every one of the 64 bin lots
  on the Legacy copy has and no template does: the name and description, the name list STR# 0xA46 (the name twice
  in each of 22 languages), the empty token list 0x8DC0278D, 0xCD8B6498 and five 300 × 300 JPEG pictures (a plan of
  the lot, from `studio/jpegflat.py`, a small writer for pictures of one-colour 8 × 8 blocks). The flags stay the
  template's: 0x02 means "has a house" (r14), so it waits for a lot with walls. The game's templates hold only the
  mailbox, the trash can and six street portals, so the game itself starts lots without the global controllers. Checked against the template
  (`cc_check.check_lot`) and saved by `MadeFolder.save` into `LotCatalog` as the lowest free `cx_` number, with the
  record, Undo and Tracker's changes; Put in the lot bin waits for the sitting (`LOTS_IN_GAME`).

- **Walls, floors and paintings** (Phase 6 extra, 16 Dec; `studio/coverings.py`, `studio/furniture.py`):
  - **Walls and floors:** a new wallpaper or floor covering from any of the game's, in new colours, a pattern or a
    picture of the player's own, shown tiled as Build mode lays it. Each is a catalogue entry (0xCCA8E925) in the
    game's own XML layout with its text list, a material copied from the game's and a DXT1 texture at one of the
    game's sizes, with a price and description the player sets. Its GUID is new (owner's yes, 13 Dec), never one any
    covering or object in the game or Downloads has. A name whose texture or material number the game already uses
    (it numbers its own by the same 24-bit hash, about one name in 300) steps to the next. `cc_check.check_covering`
    checks it all. Put in the game is on since 8.04, after its test in the game (`COVERINGS_IN_GAME`).
  - **Paintings:** a photo in one of 28 of the game's flat paintings, posters and tapestries
    (`furniture.PAINTINGS`), made as a furniture colour, so it's on like furniture colours. The photo goes in the
    picture's own area of its texture, turned upright and the right way round, as read from the picture's front
    triangles (`furniture.picture_box`: Atomic Age kids is laid on sideways, Sunset back to front, Gearhead's back
    upside down, Sophisticated Metro sheared), and is laid on as drawn rather than shaded by the old picture
    (`paint.py`'s `flat`; a tick box puts the shading back). The other 13 recolourable paintings are shaped or
    several pictures in one, so they're left to Furniture colours.
  - **Fixed:** a piece whose shape names its mesh in mixed case ("paintingLargeComic_tslocator") had its mesh
    missed, so streaks, ombré and tips ran down its texture's rows instead of its shape.

- **Make for the game, stage 2: eye colours** (12 Dec; `studio/makeup.py`): new colours of the game's five eye
  colours, from Make for the game's Eye colours card. Put in the game is on (`EYES_IN_GAME`) since their game test
  and the owner's yes to rule C (12 Dec 2026): children inherit them, and Undo first names the Sims who carry one.
  - **Tried in the game** (Legacy copy, 12 Dec 2026): a violet and an amber eye colour were listed in Create-a-Sim
    (with the custom content mark and a plain face for a picture) and drawn right. Two Sims with violet eyes had
    violet-eyed children in Create-a-Family's Make a child, three times in three. After Undo, a saved Sim who had
    violet eyes shows brown ones; the game doesn't complain.
  - Only the iris changes: where the game's own eye colours differ in colour. The white, the pupil and the
    highlights keep the game's bytes, and the iris keeps its light and dark, so the pupil stays dark.
  - Each keeps the strength of the colour it was made from (dark brown and dark blue 1, green, grey and light blue
    2: the lower shows), and the card says which.
  - Undo first lists every Sim, in that game's neighbourhoods, who carries the colour (shown or hidden), from the
    tracker's last read of each save, and takes it out only after a yes.

- **Make for the game, stage 2: make-up, brows and beards** (12 Dec; `studio/makeup.py`): new colours of the game's
  own lipsticks, blushes, eyeshadows, eyeliners, eyebrows, beards and stubble, from Make for the game's Make-up card.
  - **Start from** the game's own (106 items, named as in Create-a-Sim: "Bright pink", "Bushy, black", "Van Dyke,
    red") or a photo's colour; the same Change it tools as hair. Shown on the stand-in's face as you change it.
  - **Tried in the game** (Legacy copy, 12 Dec 2026): a blue lipstick, red brows, a blue beard, a green eyeshadow and
    a blue eyeliner were listed in Create-a-Sim with the custom content mark and drawn right on the Sim.
  - A made brow or beard comes in all five of the game's hair colours under one family (2352, `makeup.make_all`; 31 Dec 2026, seen in Legacy's Create a Sim that day): the game finds the one for new hair by it, grey at the birthday
    that makes an elder, and with none it takes them off. The look is the player's in each, greyed for the grey one unless they started from the game's grey. One made before has its one hair colour until it's made again.
  - Every one of the game's shown items makes a colour that passes the checker, as 32-bit and as the smaller format,
    but two whose new names land on one of the game's IDs (the checker refuses those: pick another name).

- **Make for the game, stage 1** (12 Dec; `docs/CONTENT_MAKER_PROPOSAL.md`, `studio/web/maker.js`): one screen for
  everything Studio makes for the game, from the Studio side bar or Scene's File menu (it replaces Recolour hair or
  clothes for the game; a photo Sim's two colour buttons open it too).
  - **Kinds** as cards, each saying how far it has got: hair, clothes and furniture colours, Sims from photos and
    songs (these two open their Scene boxes), make-up, brows and beards (stage 2), and the later kinds (skins, eye
    colours, walls and floors, new shapes).
    **You've made** lists everything Studio put in this neighbourhood's game (colours, Sims in the Sim Bin, songs)
    with Undo for each.
  - **Start from** the game's own, Downloads', a photo Sim's hairstyle or clothes, or a photo whose colour you click.
  - **Change it:** Even, Streaks, Ombré or Tips in two colours (`studio/paint.py`: streaks and ombré follow the
    part's own shape, read from its meshes, not the picture's layout); a pattern (stripes, checks, dots); your own
    picture (size, place, see-through); paint by hand on the picture; colours from a photo. Each picture of a part
    has its own (a hat hairstyle's hat keeps the game's colours unless you change it). Undo and Redo.
  - **Shown in 3D as you change it**: hair and clothes on a stand-in Sim of the part's age and sex (hair framed on
    the head), furniture on its own; Front, Side, Back, Turn round and each age the part is made for.
  - **In the game and Checks:** where it will show, its name, **Smaller file** (on by default: the game's own
    compressed picture format, DXT1, or DXT5 where it's see-through, about a quarter of the size), Check (made and
    checked as Put in the game would, not saved) and Put in the game.
  - **Furniture colours** (MMAT, `studio/furniture.py`): a new colour for any of the game's pieces with colour
    choices, from any of its own colours. Made, checked and put in the game; their in-game test passed on 12 Dec
    2026 (`FURNITURE_IN_GAME`).
  - Tried on a scratch tracker with the Legacy game: an ombré hairstyle, a painted coat and a checked sofa drawn in
    3D, checked, put in the scratch game's Downloads, listed and undone.

- **Part 7: Scene's new layout** (3D plan, 12 Dec; the owner's decisions of 11 Dec, `docs/PART7_PROPOSAL.md`):
  - **One top bar:** In the scene (the list of Sims and furniture, with hide, lock and Shift+click), the tools, Undo
    and Redo, View, Dance from a video (was Copy from a video), Timeline (was Animate), **Save picture** (pictures and videos, one box), File
    (Save, Save as a new scene, Open) and More (the game's own things: songs, recolours, Mod The Sims, what the
    tracker put in the game; Quality; Keys and help). Where they don't fit the wide items move into More (`fitTop`), and under 900 px the panel sits
    under the picture.
  - **The panel is always there**, with Scene's tab first (Setting, light, frame, the lot, music, captions, camera
    effects), then tabs for what's selected: Pose, Face, Looks and Moves for one Sim; Together, Pose, Face and Moves
    for several; Furniture; On the lot. The first steps strip, the side list and the part tabs are gone.
  - **Add…** is one box for everything: Sims by household, townies, ghosts, photo Sims, pets and furniture, with Find.
    A household and A Sim from a photo open from it.
  - **Setting** is one list: a plain colour, a picture, your own, a room, or a lot of this neighbourhood, used at
    once (front, turn 0, things on). Where, Turn and Things on the lot are under the lot's controls.
  - **Moves** play on every Sim selected, in step; the game's dances start together, each Sim with their own seed.
    Body pose also lists the camera poses, and On furniture can add a sofa, bed, armchair or crib and seat them.
  - **Dance from a video** has two cards (a dance or a move; a whole song as a music video) and Carry on. **A Sim from
    a photo** shows its steps across the top, with empty boxes saying what goes there, and stays open after Save
    for Put in the game. Saved poses have Use, and every box gives the focus back to the button that opened it.
    Scenes saved before open and look the same (no change to the scene file).
  - **Round 2** (the owner's changes, 12 Dec):
    - **Camera poses set the seat or stance too.** The game's poses don't say how they were taken, so Scene reads it
      from the pose's first moment (`poseRest`): the hips' height over the leg's length, and for a seat the feet out
      in front, not under the hips as in a squat. On their feet (crouching too), the Sim stands, off any furniture
      (a step in front of the seat they were on); sitting or lying on the floor, the same, on the floor; at a chair's
      height, they sit on the seat they're on, else the nearest free sofa, loveseat or armchair seat (a dining chair
      last), with the hips where that seat's own way of sitting has them. With no free seat they're posed where they
      stand, and a message says to add one. One step of Undo. Of the game's own 48 poses (measured on the scratch
      copy, 12 Dec), Sitting cross-legged and Lying on the floor are on the floor and the rest stand; none sits on a
      chair, which pose packs can. Body pose shows the camera pose chosen until the pose is changed.
    - **Every crib style in On furniture.** A baby's "Add a crib and lay them in it" lists each of the game's crib
      styles (three with every pack: Cheap, Canopy classic, Sleigh classic), as the crib's Style list has them. The
      sofa (48 styles), double bed (22) and armchair (32) stay one plain choice each, to keep the list short; their
      Style list changes them afterwards.
    - **Tidying.** Body pose and Hands are one above the other, so neither list is clipped in the panel; the balance
      hint isn't shown for a baby or a pose on the floor; Sims just added are selected at once (Together open for
      two or more), listed as getting ready until they're in, and Undo, Remove and other changes wait meanwhile.
- **Review fixes** (3D plan A, Studio 1.06; 11 Dec), from the Part 5 closing review of Studio since 7.83:
  - **Partner dances** check that the same two Sims are still chosen once the first move has loaded, as two-Sim
    moves do. An Undo meanwhile used to move whoever was then in the second place, and keep that as a step.
  - **Old one-spot couples** (scenes made before 1.04) move each half when it opens, so a scene saved in between
    (the autosave every 5 seconds, or closing) had one half moved and the other not, drawn twice its sideways offset
    out. While a couple is half moved, both are saved on the spot they shared, to be moved as a whole when it opens
    (`oneSpotOf`; checked in Scene: saved half moved and opened again, both land where a whole move puts them).
  - **Fades and moves.** A Sim a change moves (the baby put in the crib or taken to the carrier, the carrier turned
    as a hand-over ends, the partner brought to face the lead) isn't faded from what they showed before: that was
    drawn in their new place, so the baby flashed about 1 m away. A move chosen while another plays lets it go on
    until the new one has loaded, and fades from the moment it reached then (before, the Sim showed its own pose
    while it loaded and then snapped back). Lifting out of the crib goes on into carrying; if that can't start,
    Studio stops rather than stay playing with nothing moving.
  - **Create-a-Sim's camera** in camera points and music videos: a point keeps the zoom that draws the face the same
    size with the usual lens (it kept the zoom from before Create-a-Sim's view, so the face came out about ten times
    smaller), and a music video frames and draws with the same (`camUsual`).
  - **Wedding guests** are lined up on the middle of the couple's two heads, each by their own head: with each half
    standing as made (1.04) the heads are 0.28 m apart and both to one side of the couple's middle, and a lone guest
    stood behind the first one's head. Each guest is now 0.17 m clear of the nearer head (measured with the arm on
    the shoulder, one and two guests).
  - **Dance seeds:** a second copy of one Sim gets a seed of its own, so two copies don't dance in step; everyone
    else's seed is as it was. Flames and other moving textures in a music video follow the video's own time
    (`view.clock`), not how long each frame took to make.
- **Sims style moves more briskly** (3D plan A, Studio 1.06; 11 Dec): with Move like a Sims 2 animation, each move
  is made in half the time to the next pose, the pose before held first, so it still lands on its beat. Before,
  every move filled the whole time, so a copy was almost never still: the head moved 83% of the time against the
  game's 74%. Now 73%, and the head turns at 106 degrees a second where it turned at 85 (the game's own dances
  154: the matched game moves keep their own timing). Copies already made keep their movement; copy again to get
  the new pace. The copy sits about 6% further from the dancer (`CAPTURE.pace`; measured in STAGE_LEDGER 1.06).
- **Lots, furniture and objects, part 1** (3D plan C, Studio 1.05; 11 Dec):
  - **Furniture on its joints.** A piece's mesh with no joint list hangs on the scene-graph node it's named after
    (`<model>_<node>_gmdc`), as the game draws it. Dining chairs (0.30 m up), bar stools (0.554 m) and the Murphy bed
    were drawn sunk into the floor; their seat tops now match the research on 46 of 46 dining chairs and 17 of 17
    stools within 1 cm. Sofas, loveseats and living chairs were already right.
  - **Every piece's own places** (`face3d.object_nodes`, `object_places`): each slot, route, grip and surface point in
    its scene graph, placed through its parents, and for beds the places Sims lie (pillow end only, each side's route
    and whether it's mirrored). Part D uses them.
  - **Base-game lots** store their things in an older record layout (versions 15 and 16), which was skipped: 3,330
    more things are now drawn. The first lot opened after a start takes 2.9 s, down from 7.0 s, as the lot tables are
    kept in the data folder.
  - **The bowl** a Sim eats from sits on the table's own eating slot when they're at one of its places.
  - **Double-click** on a lot lands on the ground or floor under the pointer, on any storey.
  - **Hot tubs.** Add furniture has a hot tub (the raised one; the sunken one is its other style, see Hot tubs below). Its four corner seats come from its own file
    (`slot0-3_grip`, each facing the middle), and On furniture offers soaking, chatting, leaning back and floating,
    each played from the seat slot as the game plays them: the Sim's hips 0.123 m above the seat, which is 0.457 m
    below the slot (research list D 1b). Teens, adults and elders; the game has no child hot tub clips.
  - **Custom content on lots.** Things, floors, wallpapers, fences and roofs from the game's Downloads folder are drawn
    on a lot as the game's own are: Downloads' parts are looked up before the game's, as the game loads them, and
    only packages holding an object, a recolour or a lot covering are read (clothes and hair cost nothing). Tried
    on a scratch copy of 113 Wright Way with a lamp and two floors and a wallpaper from Mod The Sims: the floor
    under the house, which showed the grass before, is the custom mosaic, and three of the seven lamps are drawn
    (the rest are among the things left out to keep the lot quick).
  - **Lamps on at sunset and night.** With the scene's light at Sunset or Night, a lot's lamps take their lit
    materials, as the game swaps them when a light goes on (977 of the game's 982 unlit lamp parts have a lit twin,
    698 with a brighter picture of their own). Changing the light redraws the lot.
  - **Doors open, and things move.** A door on a lot opens as a Sim stands in its doorway, swinging away from them
    with the game's own door clips, and shuts again when they move off. Ceiling fans and windmills turn, and the
    game's moving textures play: candle and lamp flames, stereo lights, pinball scores, a spellbook's flame. On Light
    quality the flames keep still.
  - **Diagonal floors.** A floor tile beside a diagonal wall is drawn in both its coverings, each half its own, so
    a floor meets the next along the wall instead of in steps. A tile's four numbers are its quarters, the triangles
    to its x-1, y+1, x+1 and y-1 edges, found from 2,154 half-floored tiles on the installed lots.
  - **Sitting on the floor.** Body pose has Sitting on the floor, legs crossed: the game's cross-legged idle, as at a
    campfire or hanging out, with the hips 0.083 m up (research list D 1a). Children too.
- **Faces and photo Sims, part 1** (3D plan B; 11 Dec):
  - **Create-a-Sim's view as the game's camera** (from the game's camera settings, research R10): it opens where the
    game's face step opens for the Sim's age (0.67 m from an adult or elder, 0.68 a teen, 0.56 a child, and now 0.46
    a toddler, who had no Create-a-Sim view before), and the wheel moves it in and out between the game's own limits
    (0.53 to 0.80 m for an adult) along the game's slightly downward line. The lens is 54 degrees wide whatever the
    window's shape (it was 32 degrees tall, so a tall window showed less across). The view is kept with a saved
    scene and comes back when it's opened. The teen camera sat 5.7 cm too high (aimed above the forehead); it's now
    at the game's height. Camera points on the timeline still use the usual lens.
  - **Changing a photo Sim's hair colour** now changes their chosen hairstyle to the same style in the new colour.
    It used to keep the old colour until the hairstyle was chosen again.
  - **A photo Sim put in the game with no hairstyle chosen** goes in with the hairstyle Studio shows them in. It used
    to keep the hairstyle of the game's own Sim they're built from, or where that was a hat, the first hairstyle in
    the game's list (Bigfoot's, for men).
  - **Babies lists photo Sims as parents.** Both parent menus have a My photo Sims group (teens and older). With a
    photo Sim chosen, Open in Scene brings both parents and a possible child of theirs, made the way Scene's Their
    child makes it. The colour chances and face parts still need two Sims from the neighbourhood. Scene also finds a
    photo Sim made since it last listed them (it used to say they weren't there any more).
  - **Game portrait view.** View has Game portrait: the game's own portrait camera (3.39 m away, 8.5 degrees across the
    picture's shorter side, level with the middle of the face). A test on 40 saved Sims (below, R9) found the game
    poses most portraits in Photo pose 6, so a Sim in that pose looks as their saved portrait does.
  - **Short grey hair is found in a photo.** The photo's hair finder took short grey or white hair for something else,
    so an elder's crop matched nothing and the closest hairstyle was a guess (a ponytail for a close crop). Grey above
    the forehead now counts as hair: on the hairstyle test the two short grey crops went from almost no match to 0.71
    and 0.63, no other Sim's pick got worse, and no pick changed on 34 photos of people without grey hair (a bald man
    stays bald).
- **1.03** (fixes from a review of 0.89-1.02; 10 Dec): a separate reading of the dance code found these, each checked
  and fixed. Couples (1.00): two people's key poses were thinned against each other, so interleaved ones fell to a
  few long moves; now each is kept 3 frames from the last kept (Hiplet's pair: 7 of 27 moves shared, against 5 of
  21, and both a little closer to their dancers, 0.0547 to 0.0534 and 0.0979 to 0.0972). Each person's own best match
  is worked out once, not once per close pair, and the page is let go between people and pairs, so Stop works while
  they're made. Facing (1.02): the ease stops at a cut inside the part. Travel (0.81): a part copied without travel
  (its path rejected) kept the Sim at their place, so they jumped back mid-shot; now it carries on from where the
  part before left them. A library with no clips to match no longer stops the copy; partner clip names match
  whatever their case. The beat note now says what it does: every pose between the song's first and last beat
  lands on a beat or half beat.
- **1.02** (facing carried across a split shot; 10 Dec): a shot longer than a part (24 s) is copied in parts, and
  each part sets a Sim's facing from its own clearest frame, so they could snap round where one part ran on into the
  next. Now the turn starts where the part before left it and eases into the part's own over 1.5 s (`turnCarry`, the
  short way round; not across a cut), as their travel already carried on (0.81).
- **1.01** (every clip at the size it was made for; 10 Dec): a clip's header stores the stretch it was made at
  (header float 8: 0.94 on the game's teen-made clips, 1 on the rest), and the game plays it at the Sim's stretch
  divided by that (`f = stretch / ref`). 0.72 planned this (C4) but the reader never kept the value, so teens' own
  clips, made at teen size but named for the adults' skeleton, were shrunk a second time: a teen in their own
  standing idle stood with knees bent to about 133 degrees, against 158 now (28 idles measured). About 700 adult
  clips are teen-made too (112 `a-`, 501 `a2o-`, 84 `a2a-`, a few more), and adults now play those at 1/0.94: their
  knees went from 133 to 159 degrees (17 measured), like every other adult clip's 158. In Studio that's warming
  hands at the fireplace, the shy dance, two reactions, dance practice and the pets' praise. Pets, babies,
  toddlers, children and objects are all made at 1, so unchanged. This is shared code, so the tracker's own teen
  views change too (for the next tracker release); every exact face, baby, pet, adult and elder is identical.
- **1.00** (two people dancing as a couple; 10 Dec): with Move like a Sims 2 animation, a music video's performers and
  the people Scene copies together are now made together (`copyTogether`). Two who dance close together (hips within
  2.5 torso lengths, median) are matched as a couple (`pairMoves`): each move, from both people's key poses, is
  compared with the two halves of every game partner dance at the same moment (either person as either half, the
  couple mirrored too), and where one fits them both nearly as well as their own best matches it's danced by both,
  in step; the other moves are matched one by one as before. The library now finds couples rave's 28 moves (missed
  before, as their names carry a level: `a2a-couplesdance-rave-beg-sima-posaheadbob`), 40 partner moves in all. Shared
  moves found: Hiplet's two front dancers 5 of 21 (couples rave head bob), you da one 1 of 24, a Lindy hop couple 0
  to 1 of about 23 (the game has nothing like its one-hand swing). Closeness to the dancers about the same (Hiplet
  0.0525 to 0.0542, 0.0978 to 0.0981). The Dances menu's Shoulder shake was labelled "Shoulders hake".
- **0.99** (hands on a fat or pregnant body; 10 Dec): the skeleton has a twin of the belly and hip points for fat
  and pregnant Sims (`bellytarget_surface_fat`, `_pregnant`, `l_hiptarget_surface_fat` and the right), on the same
  bones, and the game sets two body weights by those endings from Body Flags: `_fat` 0 or 1 and `_pregnant` 0, 0.5
  or 1 (`FUN_007ad9e0`, beside the fat and pregnancy shapes). Furniture poses now move each point towards its twin
  by those weights (`_shaped_points`; both added on the belly, ours, as only it has two), for a saved Sim at their
  own age and a fat photo Sim, as their bodies are drawn. Six poses use them: four in bed with both hands on the
  belly (2.9 cm further out fat, 4 and 8 cm by pregnancy stage) and lounging on a sofa with a hand on the hip
  (4.9 cm). Other Sims' poses are unchanged (cached apart).
- **0.98** (more with puppies and kittens; 10 Dec): Pick up and Put down (the game's `soc-givelove-start` and
  `-stop`, the pet's halves `-start-onfloor` and `-stop-onfloor`), Stroke them (`looppet`) and Shake playfully
  (`playwith-loopshake`). Stroking and shaking ride in the palm as 0.97's holds do. Picking up is made with the
  pet facing the Sim, as the cat's holds are: at 0.7 m the hands meet the pet where they take hold within 5-6 cm,
  against 11 cm or more at any other distance; putting down starts and ends in the same poses, so it stands there
  too. Every hand lands on its point except, for a moment in putting down, the right at full stretch (7-9 cm
  short). Tried and left out (see Known issues): the babies' seated holds, the tummy bite and lift up high.
- **1.05** (pets, 11 Dec): the tosses play start, both loops and the end once (`PET_SEQUENCES`), as the game does;
  a cat's Play dead uses the game's short pair; and Carry them, the animal officer's carry (`npccop-carry`, a still
  pose with the pet's breathing loop): the pet held against the chest, hung from the left hand's target, which the
  clip keys on the Sim's own `spine2` (`_held_pet`). Both hands meet the pet within 4-5 cm.
- **0.97** (holding pets; 10 Dec): a teen or older can hug a cat or toss them in the air, and hold, snuggle,
  tickle or toss a puppy or kitten (`PET_HOLDS`), with the game's own clips. Pets do have target points
  (`shouldertarget_surface`, `rumptarget_surface`): each hand goes to the one the clip names in its IK chains
  (`_hand_binds`, as for furniture in 0.93). Where the pet goes was measured from the clips, since neither half says:
  - a cat stands facing the Sim 0.7 m away, as for the other socials: there the hands meet the cat where they take
    hold within 3 cm (hug) and 2 cm (toss), against 25 cm or more same-way round or at any other distance;
  - a puppy's or kitten's own half stays on the floor even while the Sim lifts it overhead, so the game hangs it
    from the Sim. Of the left hand, its grip and the left hand's first target with and without its turn, only the
    target with its turn keeps the right hand on the pet's rump within reach in every clip (0.13-0.49 m from the
    shoulder; by its place alone 0.61-0.64 m in the toss, past an arm's 0.54 m), so the pet rides in that frame
    (`_held_pet`), keyed every frame.
  
  The arm solver bent an arm only while its first target was on, and these clips hold by the second with the
  first off, so for these pairs either one bends it (`_arms_by_second`). Every held hand lands on its point, for an
  adult woman and a teen boy.
- **0.96** (babies in Scene, and carrying them; 10 Dec): a baby can be added to a scene (Add a Sim lists them as
  before). Its body is the game's one baby body (`bubodynaked`, hidden from Create-a-Sim, drawn in the baby's own
  skin tone) on the baby skeleton (`buskel`), added only for Studio (face3d `BABY_BODY`, `_studio`). Its body poses
  are the game's own floor loops, lying on the back (`BABY_STANCES`: Lying awake, Asleep, Crying); the game's
  "stand" for a baby is the in-arms pose a metre up, so it isn't offered. A teen, adult or elder with a baby gets
  seven interactions (`KID_KINDS` "a2b"): Carry them (the game's carrying idle,
  `a-idle-carrybaby-breathe` with the baby's own), Hold and bounce, Nuzzle, Pat their back, Bounce in the air, and
  the two portrait holds (left and right arm). The portrait poses are made in one space; for the others the game
  hangs the baby from a slot on the carrier (since 1.04, part D: `BABY_HUNG`, the standing holds from `root_grip`,
  the baby's keyed root taken in that bone's frame every frame; Carry them and Bounce in the air keep 0.95's
  `BABY_PLACE`, moved forward and up by an amount found by trying, which matches the game's two-arm cradle). The carrier's hands hold the
  baby's bottom and back (`bottomtarget_surface`, `spine_grip`). The pat's unused first target for the left hand (weight 0 all through)
  is dropped so that hand holds the baby. "Fit everyone in" allows for a frame shorter than a grown Sim, so a lone
  baby lying down (or a lone pet) is no longer zoomed three times too close. 63 of 63 regression hashes and all
  23,513 per-Sim outputs unchanged.
- **0.95** (more game moves to dance in; 10 Dec): dancing in the game's moves (0.92) now also tries every game
  dance mirrored left to right (each bone's change from rest reflected, as the pose tools mirror), one half of each
  of the game's partner dances (couples rave, slow dance, close dance, for teens to elders; 12 loops), and each move
  played 0.8, 1 or 1.25 times as fast, so a game move keeps the dancer's timing. 77 clips, 154 with mirrors; the
  library takes about 9 s the first time. Measured (Sims style, err2 with 0.92's matching / now; median distance to
  the nearest game move): Hiplet 0.0542 / 0.0547, 0.067 / 0.063; JumpStyle 0.0645 / 0.0644, 0.081 / 0.075; Lindy
  0.0823 / 0.0694, 0.103 / 0.086. Closer game moves, so a little more of each pose comes from the game (Hiplet 35%
  to 38%), with the Sim as close to the dancer as before; Lindy back near its unmatched 0.067.
- **0.94** (pet expressions; 10 Dec): a posed pet's Head section has an Expression menu, each kind's own. The faces
  come from the game's own pet idles (`PET_EXPRESSIONS`, `pet_expressions`, route `/api/studio/petfaces.json`): for
  each expression the first of its clips the kind has (`{l}-idle-stand-growl-loop` and so on, `l` the pet's
  skeleton letter), its face keys sampled 40 times over the clip, the brows and mouth taken at the moment they move
  most and the lids at their middle value (a blink mid-loop isn't the look). An expression is offered only where its
  clip moves more than the smile or lids by at least 0.25 (calm, happy and asleep always). Large and small dogs get
  calm, happy, sad, whining, growling, howling, yawning and asleep; cats calm, happy, whining, hissing, yawning and
  asleep; puppies and kittens calm, happy, sad, whining, yawning and asleep (their three face shapes: sad, smile,
  closelids). Worked out once per game (about 2 s), the clips' places kept in `<data>/studio/petfaces.json`. The
  face close-up aims a pet halfway between its jaw and the top of its head (a cat's head joint is near its ears, a
  kitten's head is a fifth of a large dog's height).
- **0.93** (hands on furniture as the game holds them; 10 Dec): most uses of furniture hold a hand by its second
  target (`l/r_handcontrol1`) bound to a point the clip names in its IK chains: each chain stores the CRC-32/MPEG-2
  hashes of the point and its mirror image just before the target's own channels (`_hand_binds`). For every use in
  Studio the point is on the Sim's own skeleton: the front of each thigh sitting (`l/r_thighfronttarget_surface`),
  the belly in bed (`bellytarget_surface`), the head and the left hip lounging on a sofa (`head_grip`,
  `l_hiptarget_surface`). The target's place in the point's space is keyed on its `_noxyzoffset` channel (a few
  centimetres sitting, 32 cm along the hip lounging) and its turn on the target's own channel; `_bound_hands` poses
  the arms there. Studio's own resting places (0.8) are now used only where a hand's point isn't one of the Sim's;
  no use needs them today. The fireplace hands stay in the room (the clip holds both by the first target). The
  bowl is drawn only while a dining table is within reach of the Sim (1.05: on that table's own eating slot when the Sim
  sits at one of its places), and a scene saved before 0.91 with someone
  eating or dozing standing (hips more than 20 cm above the seated pose) takes the seated pose when it's opened.
- **0.92** (dancing in the game's own moves; 10 Dec): Move like a Sims 2 animation now matches each move of a copied
  dance (key pose to key pose, so beat to beat where the song has one) to the nearest stretch of the same length in
  any of the game's 65 dances in the Dances menu (`studio_server.dance_library`: upper-body turns at 15 a second,
  worked out once per age and sex, about 5 s), and blends the Sim towards it (`gameMoves`). As motion matching does:
  four moments of each move compared bone by bone, arms weighted most; carrying on in the same dance is free and
  changing dance costs a little, so moves flow as the game plays a dance through; a change of dance is faded
  linearly over the game's own 233 ms. Blend 60% (hands 30%), less the further the nearest game move is, none past a
  limit, so the dancer's own moves stay theirs. Legs and hips stay as copied. Measured (Sims style, matching off and
  on, closeness to the dancer err2): Hiplet 0.0555 to 0.0542, JumpStyle 0.0621 to 0.0645, Lindy 0.0674 to 0.0850
  (within its wide run-to-run spread for err2, err3 worse); on average a third of each pose comes from the game.
- **0.91** (knitting needles, bowl and spoon; 10 Dec): the pieces the game hands a Sim on furniture are drawn.
  Knitting (living chair, sofa and dining chair) is the game's `accessoryknitting` piece, read with its own
  skeleton (`object_skeleton`, from its scene graph) and posed by its own clip at the Sim clip's moment; the Sim's
  hands go to its two hand points (`slot_left_ik`, `slot_right_ik`) as the game attaches its second hand targets
  there. Eating from a bowl: the spoon on the right hand's grip, turned by its own pose clip (the clip's events name
  both), and the bowl with its cereal at 0.8 m, every dining table's eating slot, under where the spoon dips lowest.
  The eating and dozing clips move only the upper body (the game plays them over the seat's idle), so they now take
  the hips and legs from that idle: before 0.91 those Sims stood in front of the chair. A scene saved with one of
  them kept its saved pose until the pose was picked again (sat down on opening since 0.93). Each piece is drawn on its Sim's bone (knitting and
  spoon on a hand, the bowl on the hips) and moves with it. Shared code unchanged.
- **0.90** (game timing for hands, seated thighs; 10 Dec): from the anthropometry session's reading of the game's
  dance and sitting clips. Move like a Sims 2 animation holds each hand shape for at least a second (`HAND_HOLD`;
  the game's energetic dances change a hand's shape 0.24 times a second) and ramps each change over 167 ms on a
  Hermite with end slopes 0.4, the game's finger ramp. Measured on Hiplet, Lindy and Bharatanatyam: shape changes
  1.0-1.7 a second down to 0.5-0.6. A copied sit now rests the thighs 7 degrees below level (the game's chairs use
  5-9) instead of level. The game itself doesn't put dances on the beat: its solo moves chain on each clip's end and
  drift, so 0.89's beat landing is Studio's own.- **0.89** (natural hands, chair sitting, poses on the beat; 10 Dec): copied hands are a blend of the game's own hand
  shapes (`naturalHands`: each frame's mix of the six shapes nearest the person's, eased over three frames), kept
  through gaps of up to six frames where the hand reader lost the hand, and easing to the game's relaxed hand over
  a second when it's gone for longer. The wrist turns halfway between the body reader's rough hand points and the
  hand reader's palm (`palmFromHand`), and a bend past 40 degrees is softened towards 70 (`S3.easeWrist`; the game's
  dances bend a wrist 22-25 degrees in the middle, 71-76 at most). A person seated on a chair, seen from the front,
  was read with their thighs sloping down and copied as a stand with bent knees; a sit held for 1.2 s or more (both
  knees well in front of the hips, shins hanging, feet not behind) now raises the thighs to level (`S3.seatFix`).
  Music videos with Move like a Sims 2 animation find the song's beat once (`beatsFrom`: spectral flux, the tempo
  from its autocorrelation, a dynamic-programming beat chain; nothing when no beat stands out) and each key pose
  comes to rest on the nearest beat or half beat (`onBeat`). Measured: Hiplet's body copy unchanged to the last
  digit; its wrists' middle bend 29 to 35 degrees (left), 35 to 38 (right).
- **0.88** (roof caps, valleys and the right storey heights; 10 Dec): the gaps 0.87 left on lots.
  - **Storeys.** A lot's level tables start from its lowest level: -1 on lots with a pool, 0 on the rest (the wall
    graph's header says which). They were read as if every lot started from -1, so on lots without a pool every wall
    and fence stood a storey too high, through the roof. They're now made to start from -1 on every lot.
  - **Roofs.** Ridges and hips get the ridge-cap cell of the roof's atlas down each side, and valleys (where two roofs
    cut into each other) the valley cell. Each is drawn only where it shows, not where another roof piece lies over it.
  - **Walls under roofs.** A wall stops just under the roof over it; an attic wall (the game's gables) goes up to it.
  - **Depth.** The page's depth is now a camera lens's, so walls just under a big roof no longer show through as
    pale stripes across its middle.
  - **Foundations.** The brick sides come from the game's catalogue scripts ("foundationbrick" is wall_brick_base).
- **0.87** (lot textures at full size; 10 Dec): the lot file's own model is the game's stand-in for the neighbourhood
  view (one 128-pixel picture for its ground, one for every few walls), so close up it was a blur. Scene now draws a
  lot from its own records with the game's textures at their full size: the ground's base and paint layers blended in
  the page as `terrain.matShad` does (base and paints every 20 tiles, their detail textures every 4, each paint by its
  blend map), the walls from the wall graph and layer with their wallpapers on each side (openings cut for doors,
  windows and arches), fences and railings as the game's own post and rail models (catalogue 0x2CB230B8), and roofs
  with the plain-tile cell of their 5 x 5 atlas laid a cell to a floor tile. The stand-in's remaining walls are
  see-through where its picture is. The Objects index (`face3d.Planner._objects`) now keeps each texture's LIFOs,
  which hold its bigger sizes: every piece of furniture, wallpaper and floor had been drawn at the small size its
  TXTR holds itself (64-128 pixels); now 256-512. Their ids start `ob-` so a browser doesn't reuse the small copies.
- **0.86** (music video framing and line-up; 10 Dec): three things the full Vroom Vroom make showed.
  - **Groups.** In each shot the Sims stand round the one the camera follows as their performers stand round that
    performer in the video: across the picture, and nearer or further by how tall each looks (`lineUp`, when the
    video is drawn, so it needs no new copy). On Vroom Vroom's 18 group shots the group's middle was a quarter of the
    picture's width off and 10 ran off its edge; now 2% and 1.
  - **Height.** How tall a performer stands is told from the parts of the body that keep their length (torso,
    shoulders, thighs, shins, upper arms, head), the second largest of their estimates, rather than their box, which
    shrank as they crouched and pulled the camera back. Half as unsteady within a shot; a one-frame slip is smoothed
    out of the camera.
  - **Legs out of view.** A song shown wide has black bars; they're found once (`barsOf`) and count as outside the
    picture. Knees and feet the pose model is unsure of (under 0.7 in the picture, under 0.9 past its edge) count as
    unseen, so legs it only guessed aren't copied: in a waist-up close-up it laid a small whole body over the
    singer's top half and sat her down. Each new shot's unseen limbs start from standing, and a foot out of view
    isn't planted, so the hips' path doesn't bend the leg out to keep it there.
- **0.85** (lots 13d-13g; 10 Dec): a lot in Scene can be walked round. **The lot** in the scene panel has **Walls**
  (Up, Cut away, Down), **Stand on** (each storey, named from a house's foundation where the lot has one) and **Show
  up to**; cut away or down, everything above the floor stood on is hidden, as the game's cutaway. Double-click the
  ground to move the scene there (a storey with no floor at that spot drops to the ground; choosing a storey from
  where it has none goes to its nearest floor). Zoomed out over a lot, the camera steps back rather than widening
  its lens. The lot's own floor coverings are laid from its tiles (c3DArray 0x2A51171B instance 0, four u16 a tile,
  named by cStringMap 0xCAC4FC40 instance 14: catalogue GUIDs in hex, looked up in the Catalog packages' 0xCCA8E925
  property sets), so the house no longer shows its lawn inside and upper floors have floors. Click a thing on the
  lot to **Make it a scene piece** (kept in its recolour, with the game's seats, so Sims can sit or lie on it; it
  and anyone on it move with the lot when you walk round or change floor) or **Take it away**; **Put back (n)**
  returns what was taken away. **Add who lives here** adds the household on the lot and anyone the Live link sees
  there. **Follow the selected Sim** (View) keeps the camera on them. The lot file is never changed.
- **0.84** (voices; 10 Dec): a Sim's sound has a third tab, **Their voice**, opened first. The game's voice lines
  are named by speaker and mood (`studio/voices.py`, from `studio/research/VOICES.md`): the event names are read
  from the animations (`vox_…`), each speaker code is added and hashed (CRC-24 and CRC-32/MPEG-2, as `ccscan`), and
  each name's hit list (0x7B1ACFCD) in the Sound packages gives its clips. The index (29,085 lines and 90,202 clips
  on the Legacy copy, 22 s the first time) is kept as `<data>\studio\voices.json` and made again only when a pack
  changes. The Sim's own voice is worked out as the game does it (read from the game's own code; VOICES.md, "How
  the game picks"): age and sex, University students with the teen voice, ghosts with the ghost voice, and for
  adults voice A or B from Voice Type (even A, odd B; person data 0xBC, read by the save reader from decoder 28);
  any other can be picked. A mood menu (14 moods from
  the event names), a line list with Play and Use, and "Talk for (seconds)": a run of one mood's clips picked at
  random from a seed, never the same clip twice running, with short pauses (`voice:<speaker>:<mood>:<secs>:<seed>`
  in the scene, made on the server as one WAV). Lip sync follows the sound as before. Read only; nothing is copied
  out of the game.
- **0.83** (lots 13c, the things on a lot; 10 Dec): each placed object's record in the lot file (0xFA1C39F7,
  `cObject`, in two layouts: with a cAnimatable block before it or not) gives its model's name, its recolour (the
  material for each mesh group) and where it stands (x, y, z in metres from the lot's corner, the lot model's own
  space, then a quaternion). Each is drawn as the game's own piece by that name, dressed in its recolour, turned and
  placed, then laid out with the lot (`lot_objects`); pieces sharing a picture are merged, so a lot of 300 things is
  about 100 drawing parts. The game's invisible helpers (markers, controllers, car portals, the null model) are left
  out; at most 250,000 triangles of things on one lot. A tick box in the lot box, "Things on the lot", on for a new
  lot (scenes saved before keep their bare lot). Checked on the scratch copy: the coffee shop (208 things, 2 s) and
  a 4×3 house (301 things, 3 s) drawn in place and in their colours; the biggest lot (421 things) in 7 s. Read only.
- **Phase 3.4** (Add to my video outside Scene; 13 Dec): with Studio on, the tracker's bigger 3D view (Faces and
  Babies) has **Add to my video**: the view as it moves (its animation, face animation or turn) for 5 to 30 seconds,
  or a still picture held 4 seconds, put at the end of a video or a new one. `videomake.addFromCanvas` plays the
  view on the same step clock as Scene's clips, fits it into a 1920×1080 frame on black and writes it through the
  `/api/studio/edit/*` routes. A moving view comes in as a video clip, so it has no Change it in Scene. The Photo
  studio named in the plan was retired in Part 7, so the bigger view is the only place.
- **Phase 3.5** (things in another thing's slot; 13 Dec): the game saves a lamp on an end table, a microwave on a
  counter or a computer on a desk at (0, 0, 0) with no turn (research E5). Its state record (XOBJ 0x584F424A or XMTO
  0x584D544F, same instance) holds the container's id at field 2 and the slot at field 3 (`lot_state_slot`), and
  `lot_slotted` places it on the container's slot node, turned with it: slot 5 of a counter (4 of one without
  drawers) is its root, else the one `slot_..._<n>` node, `_prp_` first, then `_std_`. Without a node it takes the
  record's own lot-space copy if that's within 1.5 m of the container (the game can leave that copy stale: 444 of
  1,663 were), else it's left out. On the 276 Legacy lots: 3,558 slotted things, 2,659 placed; where a fresh
  lot-space copy exists, 1,075 of 1,371 agree to 5 cm, and the rest differ by whole tiles, which are the stale copies.
- **Phase 3.3** (the Live link in Scene; 13 Dec): a new blank scene opens on the household the game is playing, on
  their lot, with the selected Sim picked ("Bring in the X household" does the same later). Light "As in the game"
  takes the game's own light states (research E3: day 7:00 to 18:00, night outside it, Spring, Autumn, Winter and
  Overcast by season and sky) and fades between them over 100 s, as the game does; the sky follows. Lamps on a lot
  go on at the game's night. Weather "As in the game" lets rain, snow or hail fall (at most 480 drops, fewer on
  Light quality) and lays snow on the ground and on upward faces at the game's snow level (Live link 20 adds
  `getAccumulationLevel` and the sky). In rave and couples dances a Sim whose Energy is under 25 has the tired face
  (E7), and each Sim dances at their own hidden dance skill unless "N for everyone" is picked. With the game closed
  Scene keeps its last reading, then its presets. Checked against Legacy screenshots of the Contender lot in
  summer at 8:00, 12:00, 17:00 and 22:00 (13 Dec): the game showed one day light for the first three, and with
  `GAME_FIT` Scene's lawn matches the game's to one step in 255 by day and at night. Spring, Autumn, Winter and
  Overcast take day's fit, unmeasured.
- **0.82** (pet faces; 10 Dec): a pet's head has 15 blend shapes (eyelids, brows, sniff, smile, snarl, growl, howl;
  cats, puppies and kittens fewer, under their own names), which the game's pet animations move. Studio's Scene now
  reads them: the pet's half of each interaction with a Sim (praise, scold, play and so on) carries its face frames,
  and the pet's head is drawn with its blend shapes. A pet's head comes in pieces and only the face carries them, so
  `face3d.pet_morphs` reads them piece by piece. Shared code, Studio only: the animation reader keeps a pet's face
  apart (`petmorphs`), and `pet_face` adds the shapes only for Studio, so the tracker's own views are unchanged
  (`tools/face_regress.py hashes`: 63 of 63 identical). Not yet: an expression menu for a posed pet (each kind of
  pet has its own channels, so it needs its own list from the game's poses).
- **0.81** (music video loose ends; 10 Dec): where a shot is longer than a part (24 seconds) and is split inside the
  shot, each Sim now carries on across the floor from where the part before left them instead of jumping back
  (`travelCarry`; never across a cut, nor for someone absent from the part before). The camera in each shot follows
  the cast member who stands tallest in the video there (`leadOf`: the singer in a close-up, the soloist), where it
  followed whoever was cast first. Both checked by the page checks with made-up parts and shots; a full make wasn't
  run again overnight.
- **0.80** (mod tools 12f; 10 Dec): **What the tracker put in the game** (Scene's File menu) lists everything Studio
  added to this neighbourhood's game in one place: photo Sims in the Sim Bin, songs on the radio and recolours in
  Create-a-Sim, each with its date and its own Undo (the same as in their own dialogs; nothing is deleted). Items
  added from Mod The Sims stay on the Custom content page, whose Undo covers them. Mod tools 12c-12e (edited and new
  clothes and hair, objects) still wait on their in-game gates.
- **0.79** (mod tools 12a; 10 Dec): **Add from Mod The Sims** (Scene's File menu). Paste the address of a Mod The
  Sims download page, tick the downloads you want and press Get it ready: the tracker downloads them from Mod The
  Sims only, unpacks them, checks your Downloads folder with them in and looks inside every file. Install (game
  closed) puts them in `Downloads\Sims 2 Tracker downloads\<page title>`, linked to the page so Updates can find
  newer versions, and the Custom content page's Undo takes them out again. A file damaged inside isn't installed.
  Tried with a real page (Michelle's base game frame recolours): read, downloaded, checked and installed in 18
  seconds on a scratch tracker, then undone.
- **0.78** (the deep check; 10 Dec): the tracker's custom content check gains **Look inside every file** (beside
  Check again, only where Studio is part of the tracker). It reads every texture, mesh and animation in Downloads to
  its last byte, the parts the game reads without checking, and lists a damaged one under "Damaged inside" with what
  to do. Slower the first time (about 20 seconds for a 150 MB package on one core, several files at once); each
  file's answer is kept, so later checks read only new or changed files. Nothing it reads is ever changed.
- **0.77** (recolours into the game; 10 Dec): **Recolour hair or clothes for the game** (Scene's File menu, and two
  buttons in a photo Sim's dialog that start from the photo's own hair or clothes colour). The game's own hairstyle
  or outfit gets a new texture in the chosen colour, as Body Shop makes a recolour, and goes into the Sims 2 Tracker
  made folder in Downloads with Undo. Never a replacement: the game's own stays as it is. A hairstyle is recoloured
  across every age the game has it for, listed under the nearest of Create-a-Sim's colours (black, brown, blond or
  red; grey only for elders). Seen in the Legacy game: a green outfit came first among everyday full outfits, a blue
  hairstyle first under black, and a Sim kept the blue hair when made a teen.
- **0.76** (songs into the game; 10 Dec): **Put a song in the game** (Scene's File menu). Your own MP3 or WAV goes
  into one of the game's radio stations, or Create-a-Sim, Buy or Build mode's music, with Undo. Only songs like the
  game's own pass (MP3 or 16-bit WAV at 44.1 kHz, no free-format MP3s, nothing damaged inside), and the game must be
  closed. Seen in the Legacy game: the song was listed with the Pop station's own in Options, Audio.
- **0.75** (music videos; 10 Dec): **Make a music video, in Scene's File menu.**
  - Choose a song's video (MP4 or WebM, up to 5 minutes), pause on each performer and click them once, and choose
    the Sim who plays them (up to 6). Studio finds the shots, then finds each performer in every shot by their look:
    their build and clothes (two person re-identification models), the colours of their clothes and hair, and their
    face where it's big enough.
  - Where it isn't sure, it asks: a frame from the shot with each person numbered. On the two songs measured, between
    a quarter and a half of the choices were asked, and one or two in a hundred were wrong or missed after that.
  - Each performer's movement is copied onto their Sim with the usual choices (hands, face, Sims 2 animation, feet,
    camera), in parts of up to 24 seconds that are kept as they're made. Stop at any time and carry on later from
    the File menu.
  - The video is drawn in the page as an MP4 (720 or 1080 lines, 30 frames a second), in the scene's own setting.
    The song's sound is copied byte for byte from an MP4 (a WebM's is turned into AAC). The last 3 music videos are
    kept.
- **0.73b** (photo Sims into the game; 10 Dec): **Put in the game, with Undo.** A saved photo Sim's dialog has an
  "In the game" part: pick an age, close the game, press Put in the game, and they wait in Create-a-Sim's Sim Bin
  (first in its first tab, with a star). The dialog lists the steps, warns when no hairstyle is chosen (they'd
  borrow a game Sim's, which can be a hat) and when the Sim was changed since the last Save. Tested in the Legacy
  game: three photo Sims made a family, and their baby's face follows the tracker's birth maths.
- **0.74** (full check, first in-game gates; 9 Dec): **fixes from four fresh-eyes reviews, and the Legacy game
  checks.**
  - Saving never writes over a list of photo Sims, kept pictures or sounds that couldn't be read (it used to lose
    every entry but the new one).
  - Undo stays with its own scene; Esc in a text box leaves the box instead of closing Scene; "Getting the animation
    ready" no longer sticks.
  - The photo dialog: settings wait while a new photo is fitted, Sims-style face keeps moved sliders, a teen or
    child photo Sim keeps their own age, and the closest clothes are found for their age.
  - Copying movement: a search stays with its own video, Use waits for Find the people, and picking works again
    after Use.
  - Video links: the 5-minute limit holds even for very slow sites, and a system proxy no longer gets in the way.
  - In the game: Create-a-Sim doesn't list the tracker's test face template yet, so templates still aren't saved;
    a Sim made in game saves and loads; the elder stoop and Create-a-Sim's camera match Studio's (see
    `studio/STAGE_LEDGER.md`).
- **0.72c** (close of stage: before and after, every function checked, full review; 9 Dec): **fixes found by
  measuring the whole stage against 0.63.**
  - Teen boys can play "Stretch and sigh" again (0.72 dropped it), and fat and pregnant bodies are lit as their
    shape.
  - The photo dialog: the Sims-style face is off unless ticked (since 0.71 it came on by itself once My photo Sims
    had loaded), a second photo in the same dialog no longer takes the first one's expression, and a child's, teen's
    or elder's hairstyle is matched against hairstyles for that age.
  - The dialog's Sim picture and the hairstyle match see the Sim the right way round; the hairstyle exam's own
    style comes first for 10 of 24 Sims (8 before).
  - Photo Sims are kept safe: one whose make-up or other extra the game no longer has is listed without it, and old
    photo Sims are moved to the game's face model only once the game's files are read.
  - Create-a-Sim view shows only where its button is.
  - Measured against 0.63 aspect by aspect (`studio/STAGE_LEDGER.md`, 0.72c). On the ten held-out portraits, with
    Find a closer likeness, both face judges are up (0.219 / 0.191 to 0.253 / 0.236); on the tuning portraits
    FaceNet is down 0.028, explained there. Saved Sims, babies and pets are identical except the listed body and
    expression changes, and clip copying is unchanged. Round 5 of people's choices
    (`Desktop\Claude\likeness-test-round5`) checks the whole stage on the held-out portraits.
- **0.72** (bodies, movement and Create-a-Sim's view; 9 Dec): **Sims drawn fat, pregnant or fit as the game
  draws them, and faces as Create-a-Sim shows them.**
  - Fat Sims wear their clothes' fuller shape and the game's softer bare skin, fit Sims its toned one, and pregnant
    Sims their own maternity outfit, showing as far along as they are. The tracker's whole-body views do the same.
  - Teens stand on a skeleton built the game's way, and adult moves played on a teen keep their feet where the game
    puts them. Elders stoop in the poses they borrow from adults (waving, thumbs up, the photo poses).
  - With "Move like a Sims 2 animation" ticked, moves speed up and slow down as the game's own do, the bigger ones
    carry a little past and settle, and a talking Sim's jaw flaps the way it does in the game.
  - View, then Create-a-Sim: the face from Create-a-Sim's own camera; Lighting has "As Create-a-Sim lights a Sim".
    The tracker's 3D faces get the same view (a button beside Real sizes).
  - A Sim from a photo: Body (normal, fit or fat) under Clothes.
- **0.71** (Sims style for faces and movement; 9 Dec): **a Sims-style face, and copied faces and hands in the
  game's own style.**
  - A Sims-style face tick box in the photo dialog, for adults and elders: what makes the person stand out is made
    stronger, the way the game's artists made real people into Sims. Ticking and unticking it is instant, and saved
    photo Sims remember it. Its strength is provisional until the fourth set of the likeness test is answered.
  - With "Move like a Sims 2 animation" ticked, a copied face takes the nearest of the game's own 18 expressions,
    held and eased in as the game does, keeping the person's talking and where they look. On game Sims wearing each
    expression it finds the right one 85 times in 304 (smiles, laughs and surprise nearly always), against 47 for
    the first try.
  - The hands in that style now take the game's own hand poses (relaxed, slightly open, flat, grip, fist, point).
- **0.70c** (photo Sims' glasses and jewellery; 9 Dec): **the game's glasses, sunglasses, earrings and nose
  jewellery.**
  - Tick Glasses and jewellery in the photo dialog to pick them; it's off unless the Sim already has some.
  - Each is the game's own piece, fitted to the Sim's face as the game fits it, in the scene and the dialog only
    (Faces and Babies show photo Sims without them).
  - When the photo shows glasses, the dialog says so and ticking the box adds a plain pair (P3: the nearest): 55 of 56 test photos
    with glasses were found, and none of 112 without.
  - Make-up chosen in the dialog is now kept when the Sim is saved.
- **0.70** (photo Sims' make-up and facial hair; 9 Dec): **the game's make-up, and lipstick and facial hair picked
  from the photo.**
  - Lipstick, Eyeshadow, Eyeliner and Blush menus list the game's own Create-a-Sim make-up, painted in the game's
    order (facial hair goes over eyeshadow and under lipstick).
  - Lipstick is suggested when the photo's lips are clearly coloured: 12 of 17 test photos with red, pink, orange or
    dark lipstick got a close match, and none of 37 bare faces or 6 with nude lips got one.
  - Facial hair is suggested from the colour round the mouth and jaw: none of 13 clean-shaven men got any, and 32 of
    50 with facial hair got some (full beards often as full stubble). Both face judges rate the Sims more alike.
  - Eyeshadow and blush stay as menus only: the photo's light hides them too often to suggest them safely. (P4: once picked, they can be made in the photo's colour.)
- **0.69b** (photo Sims' colours; 9 Dec): **skin and eye colours read area by area.**
  - Skin is read from nine areas of the face the segmenter marks as skin, each without its shadows and shine; eyes
    from the coloured ring of each iris inside the eyelids, without the pupil or reflections; the light is evened by
    the whites of the eyes when they're clearly seen. Each is matched to the game's own colours.
  - Skin tone is now right 86% of the time on the colour exam (43% before) and on 22 of 37 labelled portraits (17);
    eye colour 96% (38%) and 18 of 23 (15), with grey, green and light blue eyes found where nearly every eye was dark
    brown before. Both face judges are no worse.
  - The photo dialog shows the colours it read, as codes with swatches, under the colour menus.
  - Exposure is still the weak point: a dark face against black can read lighter, and a light face in dim warm light
    darker. Any pick can be changed.
- **0.69** (photo Sims' colours; 9 Dec): **hair colour picked against the game's own colours.**
  - The photo dialog now matches the hair's darker half (past the shine) to the game's five hair colours as Studio
    draws them. On a colour exam of photo Sims under changed light it's right 93% of the time (30% before), and on
    32 hand-labelled portraits 23 times (18); grey hair is found 6 times in 8 (2). Both face judges are no worse.
  - Skin tone matched the same way was better on the exam (77% against 43%) but drew the Sim's skin further from
    the photo's and read some deep skin as Light, so it stays off. Eye colour is unchanged.
  - Several photos of one person were measured first on the lifelike test heads: combining views brought the face
    under 1% closer, so the multi-photo dialog isn't built. The Body menu (normal, fit, fat) moves to 0.72 with the
    fat and fitness drawing it needs. Custom skins wait for a test skin (none are installed).
- **0.68** (photo Sims across Studio; 9 Dec): **a photo Sim can be a parent.**
  - In Scene, select a photo Sim with another adult or teen (a game Sim or another photo Sim) and Their child adds
    one of their possible children, made the game's way: the photo Sim's faces at every age come from the game's
    own formula, and their genes are their hair, skin and eye colours, with dominant face parts drawn once by the
    game's dice for a new Sim. Game Sims' babies are unchanged (all 63 checks identical).
  - Babies says where to go for a photo Sim's children (Scene), as it already did for parents from two
    neighbourhoods. A saved scene keeps such a child.
- **0.67** (photo Sims, a truer fit; 9 Dec): **faces carried across, an Age menu and smiles taken off.**
  - A photo Sim's face is now what makes the person different from an average person, carried onto the average
    real Sim at the game's own spread. In the owner's blind test (round 2) it came first of six ways, and picked the
    right person out of a line-up 6 times in 10 (2 would be chance). The likeness search no longer runs by itself
    (it pulls the face back towards the literal one); Find a closer likeness still runs it.
  - An Age menu beside Sex (Child, Teen, Adult, Elder). Children and teens are fitted on their own head; elders are
    fitted as adults and drawn and saved as elders. A grey-hair photo gets a hint to choose Elder.
  - The photo's expression is read and taken off before the fit, so a smile no longer becomes mouth and jaw shape
    (on game Sims drawn laughing, all 16 came closer to their neutral face).
  - The fit's rounds keep whichever round's drawn face came closest, instead of the last.
  - The closest hairstyle compares only the hair that shows in front of the head, so buns, ponytails and long hair
    no longer look bigger than they are (a Sim's own style in the top five 16 times in 17, up from 11).
  - Figures for each are in `STAGE_LEDGER.md` under 0.67.

- **0.64b** (owner's choice, 8 Dec): **photo Sims are fitted on the game's face model**, so the face Studio draws is
  one the game can make. On the ten portraits, averaged over three seeds of the likeness search, SFace goes from
  0.267 to 0.262 and FaceNet from 0.268 to 0.256, nearly all on one full-body photo with a small face; a dip to be
  won back from 0.67 on. (On one seed it first read 0.284 to 0.250: one seed moves a mean by up to 0.03.) `S2T_STUDIO_GAME_FACES=0` brings back the 0.63 fit for measuring. Each version's ups and
  downs are kept in `STAGE_LEDGER.md`.
- **0.64** (the game's own face model, measured): **faces built as the game builds them.**
  - `face3d.GameFaces` copies the game's face formula (TS2Anthropometry `STUDIO_DATA.md` section 7): template
    weights times each stage's own template head minus its plain head (Base and Alien included, the 42 hairneck
    points left alone), plus each slider's value times that age's scale on its side times the slider's one delta
    (adult female head minus its mesh, laid on every head by texture place, no size scaling). Babies take no
    sliders; young adults use the adult stage. The scales come from Skins.package (`ts2gen.rig.read_sliders`).
  - Checked on the Legacy saves (`tools\face_other_age.py`): fitting a Sim's stored adult face and building their
    other nine ages and sexes matches what the game stored within 0.1 mm for 1,544 of 1,714 Sims made in
    Create-a-Sim (median 0.03 mm). The tracker's own model, used until now for Sims without stored shapes, was
    0.2-3.4 mm off, and couldn't make an elder woman's face at all. Premade and born Sims also came closer at every
    age. So a Sim without stored shapes now gets their other ages the game's way.
  - Which way a slider's plus goes is settled from the saves: the game's per-age scales are lopsided, and with the
    opposite sign the worst tenth of child faces miss by 0.36 mm instead of 0.045 mm.
  - Expressions take the held middle frame of the game's clips, so laugh, surprise, horror and the embarrassed
    smile match the game (each within 0.0002; laugh was up to 0.054 off). A young adult on a custom skin is no
    longer drawn with their elder skin.
  - `tools\face_regress.py`: every Sim in every neighbourhood hashed part by part, plus 62 Sims, babies and pets,
    against a stored "before". Against 0.63, only the expression list changed (all 23,513 face and body hashes
    identical; babies and pets identical). From 0.72c it draws each Sim at the age the tracker does (before, children,
    toddlers and teens were drawn on the adult head), `--fresh` makes every 3D cache again with the code measured,
    and `compare` lists outputs that failed in either run.
  - Photo Sims can be fitted on the game's model (`photo_fit`, Create-a-Sim's units and sign, each slider's own
    adult scale per side, spec version 2, older ones moved within 0.5 mm with the file kept first), but this is
    off (`PHOTO_GAME_MODEL`, or `S2T_STUDIO_GAME_FACES=1` for measuring) until the owner decides: on the ten
    portraits (one seed) SFace stays at 0.267 but FaceNet falls from 0.284 to 0.250 (0.236 with sliders to 1.5), because the
    tracker's model draws faces the game can't make (ears up to twice Ear Size's reach, bigger moves on men).
    With it off, the ten photo Sims come out identical to 0.63.
- **0.63** (photo Sims step 1, second part): **a much closer face, and facial hair.**
  - A face recogniser now runs in the page: OpenCV zoo's SFace (8-bit, Apache 2.0) on ONNX Runtime Web 1.31.1 (MIT),
    both in `vendor/onnx`, pinned by SHA-256 like MediaPipe's files. Each face is laid on SFace's 112-pixel template by
    MediaPipe's eye, nose and mouth points.
  - After the first fit and its three rounds, a new photo gets a likeness search: 120 slider changes, each drawn and
    kept only if the recogniser finds it more like the photo and the face points stay within 15% of the fit's, so it
    can't wander off the photo's shape. It's CMA-ES (separable), which learns which sliders pay; the head's angle in
    the photo is matched first. About half a minute; Find a closer likeness tries 120 more, and moving How closely to
    follow the photo fits again without it. Since 0.67 the search runs only when asked, and since round 3 of people's
    choices (9 Dec) each slider stays within one of real Sims' spreads of where it started: people liked the free
    search's faces least (beaten 24 to 3 by no search), and the held one over the free one 22 to 5.
  - Measured on the ten portraits with two recognisers that don't steer the search, OpenCV's full SFace and FaceNet
    (VGGFace2, `downloads\face-judge2`), averages, higher is more alike. The same code repeats exactly, but any change to the search's path moves the
    averages by up to about 0.02 either way, so only the big steps below are firm:

    | | SFace | FaceNet |
    |---|---|---|
    | 0.61 fit | 0.178 | 0.165 |
    | 0.62 rounds | 0.193 | 0.195 |
    | random changes, 40 tries | 0.204 | 0.203 |
    | CMA-ES, 40 tries | 0.226 | 0.230 |
    | CMA-ES, 120 tries (kept) | 0.267 | 0.284 |
    | CMA-ES, 240 tries (Find a closer likeness once more; about 70 s more) | 0.288 | 0.291 |

  - The head's angle matched first gave +0.003 / +0.006 (kept, as it costs only a few seconds, but that's within
    the spread). Tried and not kept, each against the same run without it: sliders to the game's own ±1.5 (+0.003 /
    +0.002, within the spread; it would also want an in-game check first), Create-a-Sim's face templates mixed in (the judges disagreed:
    -0.034 / +0.009), scoring in grey, inside the face outline only, or mirrored and rescaled (each within noise),
    face-part outlines from a parsing model (BiSeNet, yakhyo/face-parsing v2: worse on both, 0.221 / 0.212 against
    0.226 / 0.230, and a second a try), and picking facial hair by the recogniser (SFace liked it, FaceNet didn't). A
    3D shape step (3DDFA_V2, or FLAME 2023 Open with a photo regressor) isn't built: the models that fit FLAME or the
    Basel face from a photo need a licence application or are for non-commercial research only.
  - Facial hair: men made from a photo can have the game's painted stubbles (four), beard, goatee or moustache, in
    their hair colour (grey on elders), on adults and elders. The "um" soul patch, wispy beard and thin moustache are
    left out: they belong to the game's beard meshes and show as a dark patch painted on the face.
  - The server takes sliders to ±1.5 and templates 0..1 in a photo Sim (the search keeps to ±1 unless told).
- **0.62** (the merged plan's photo Sims step 1, first part): **a closer face and the right hair colour.**
  - Draw, compare and adjust: the fitted face is drawn, the face model finds its points as it found the photo's, and
    what's still off is asked of the sliders again, three rounds (`PH.rounds`). Before, one fit was made 1.5 times as
    strong throughout, because the face model sees only about half a slider's change; now each slider gets what it
    needs. How closely to follow the photo keeps its meaning (150%, the default, is the photo as it is). Measured on
    ten portraits with the face recogniser (SFace, higher is more alike; `StudioBench.photos`): 0.178 to 0.193 on
    average, seven better (a dark-skinned woman 0.236 to 0.292, an older man 0.155 to 0.189) and three a little worse
    (the worst, a fair man, 0.109 to 0.080). One, two, five and eight rounds gave 0.180-0.193, so three it is. It adds
    under a second; a round that fails keeps the fit before it. Sliders now go further, often to their ends, so a photo Sim fitted again (changing a kept photo)
    looks a little different.
  - The "many slider changes, keep what looks more like the person" search wasn't built: the face recogniser runs
    only in the capture helper's Python, and the page's own score (face points) is what the rounds already bring down.
    It needs a face recogniser in the page (onnxruntime-web, about 10 MB), which is a new download to ask about.
  - Hair colour is read from the segmenter's own hair round the face, from its lit pixels (the 55th to 90th brightest,
    past shadow and short of shine), not one spot above the forehead: right on 8 of the ten portraits against 4
    (short and tied-back hair put the spot on skin or the background, read as red), and grey hair is now spotted.
    Very dark irises read as dark brown, not dark blue.
  - Skin tone stays as it was. The segmenter's face skin, its typology angle (ITA) and its brightness against the
    whites of the eyes all did no better than the cheeks' and forehead's brightness; exposure changes too much from
    photo to photo, and the eyes' whites are too often squinted or shaded. Fair, light and dark skin are still
    sometimes a tone out; the player can change it.
  - Still to do in this step: body shape from the outline, a side photo, custom skins, and hair and clothes picks
    scored on the harness. (0.69: hair colour done; the side photo measured and not built; body shape moved to 0.72;
    custom skins wait for a test skin.)
- **0.61** (the merged plan's tracking step 4): **hands, face, lip sync and Sims-style movement.**
  - Hands: two more looks along the forearm, past the wrist, when the body's hand points miss a fast hand. Measured
    on five clips (`StudioBench.details`, `tools\studio_details.py`), they found 5-10 points more hands for about a
    fifth more time, and what they found in short gaps sat as close to the fill between its neighbours as the first
    looks' own finds do (ATE 8.1 against 8.8 degrees, Vroom Vroom 14.2 against 13.5). A review then pointed out that
    the wider square could take the other hand in a clap, so a find must now have its wrist within half a forearm
    (or two hand spans) of the body's wrist. Measured again on ATE: left hand 64% to 69% (the new finds as steady as
    the old, 7.3 against 7.9 degrees), right 81% to 85%. The other clips weren't measured again. Brightened looks
    found a few more but jumpier hands, and a wider face square found one face in 1,000 frames, so neither was kept.
  - Lip sync from the sound: tried and dropped. Loudness in the voice band against the face model's jaw, where the
    face is seen: ATE r=0.31, You da One 0.0-0.1, Vroom Vroom about 0, even with the voice separated from the music
    first (Demucs 4.1, MIT licence, tried in its own folder and removed). Singers hold notes with the mouth still and
    open it without a sound, so the sound doesn't say where the mouth is.
  - Smooth and fix is suggested in the movement panel when a copy shakes more than 45 mm a frame, turns around, or
    sinks into the floor in more than a tenth of its frames. On the test clips, copies that look right shook 6-34 mm
    with at most one frame under the floor; the poor ones shook 54-186 mm or sank in 26-168 frames.
  - Move like a Sims 2 animation, measured against 58 of the game's own dances (spins left out): they settle into a
    pose about once every 3 seconds, hold still in 8% of frames, and their fast moves are 1.9 times their usual
    speed. Copies hold still far more (17-72%) and are burstier (2.6-6.0). Today's setting already brings ATE and
    You da One closer (ATE held 22% to 17%, burstiness 2.6 to 2.2). Key poses further apart, or straight-line
    easing, didn't do better on every clip, so the setting stays as it was. Known limit: the game's figures are
    read from bones' turns in the room, the copies' from each bone's own turn, so only the shapes are compared, not
    the sizes.
- **0.60** (the merged plan's tracking step 3): **the capture helper measured against the page, and dark videos.**
  The golden run can now go through the capture helper (`captureBench` with `helperId`), and the scorer keeps every
  frame's result so two routes can be compared frame by frame. Against the page's own tracking (torso lengths from a
  second body finder, lower is better): ATE 0.088 against 0.094, Hiplet 0.121 against 0.203 on the frames both
  found (the page also lost her in 33 frames the helper kept), Vroom Vroom 0.151 against 0.158, You da One 0.115
  against 0.109. Choosing the better route stretch by stretch would gain about 0.02 at most, but nothing the page can
  see says which route is right (how far the helper's points sit from the page's has almost no link to it; choosing
  by it gains under 0.003), and averaging the two Sims, even turned to face the same way, is worse than either. So
  there's no mixing: the helper, where it's installed, is the better choice on its own. Lindy hop wasn't comparable:
  the click lands between two dancers and each route took a different one, so any later mixing must first check
  both are on the same person. Vroom Vroom stopped the helper: GVHMR follows the camera by matching picture features,
  a near-black stretch has none, and OpenCV stops. Studio only uses the body in the camera's own view, so the helper
  now runs it again as a still camera when that step fails (GVHMR itself unchanged; its earlier steps are kept on
  disk, so the second run is quick).
  **A newer body fitter tried and not adopted (8 Dec):** PromptHMR-Vid (2025; better than GVHMR on the published
  EMDB and RICH tests) was run in WSL2 on the same clips, photos and clicks, as the helper's body fit, with its body
  rebuilt exactly as GVHMR's is (SMPL-X, in the camera's view). ATE 0.100 against GVHMR's 0.088 (the same both
  times it ran), Vroom Vroom 0.186 against 0.151; on Hiplet its tracker split her into five overlapping tracks and kept
  her in only 64 of 359 frames; You da One stopped twice with a graphics-card fault in its image model (random on
  this RTX 4070 under WSL; switching off flash attention didn't cure it, and the plain attention needs 8 GB at once).
  It was also slower (ATE 4 min 40 s against 2 min 50 s end to end), used 11.7 of the card's 12 GB, and is
  Linux-only. GVHMR stays. The test kit, its downloads and the Ubuntu install were removed afterwards at the owner's
  request (WSL2 itself stays switched on in Windows).
- **1812 (28 Dec 2026), a dancer facing the camera turned back to front:** `facingCheck` (0.59, below) took "no face
  found" for a back turned. In six parts of two freely licensed dances every stretch it turned for that was facing the
  camera: blurred, bowed, dark or under a cap. It now only does the reverse: a back turned round where a face is found.
  Tried first: asking the part finder for hair where the face would be. It left those six alone too, but on Pexels
  clips kept only for checking it still turned the worst two (a face against the light, or bowed, reads as hair).
  What's lost: a back the pose model takes for a front is no longer put right (0.59's own example, the Pexels man
  walking away; a bald head from behind reads as face skin, so hair couldn't save him either). The player puts those
  right with Turn them round. Two clips from behind, frames the right way round before and with it: the man walking away
  0 and all 39, one sitting against the light 22 and all 181. (The clips' own list calls Pexels 10639216 and 8097514 "from
  behind" too: looked at, both face the camera, from 4.5 s and up to 9.5 s, and both are read so now. The old rule had
  turned them wrongly.) Three odd frames, by way of a side view, once swapped which half was turned: odd ones don't count.
- **1812 again (1 Jan 2027), a turn undone where the limbs' left and right swap in one frame: tried, not adopted.** Read with 9.12's code on 28 parts of clips (the hard clips of 28 Dec, and six copies of the lindy
  hop and the club). The newer MediaPipe (8.99) has mended most of these by itself: of the eight parts read again that were back to front for over a second, seven now face the right way but for a few frames at a
  time, and those really seen from behind still do. One is left: Pexels 8462509, frames 131 to 148, a second and a fifth.
  - By the depth points: where they fit the frame before much better mirrored. It finds only slips of a few frames, which Smooth and fix undoes already, misses 8462509, and turns a man who is read rightly in the
    lindy hop (frames 31 to 47).
  - By the points in the picture, at each one-frame turn `undoFlips` has left over, turning what's between two that both fit better swapped. With the limit at 2 rad, as in `undoFlips`, it mends 8462509 and helps a
    man seen from behind (11272939: 44 frames read as a back, from 27). At 1.6, 1.8 or 2.2 rad that same man is turned to face the camera (5 from 27) and up to ten seconds of the lindy hop are turned; at 2.4 it does
    nothing. Which clips it helps hangs on a number, and a closer fit to the one clip it's sure to help would be a rule fitted on a Pexels clip. The code is as it was, so the Smooth and fix recheck wasn't run. Turn them round is there for it.
- **0.59** (the merged plan's tracking step 2): **which way they face, and how far they lean.** The pose model sometimes
  believes someone faces the camera while their back is to it: its depth and its left and right are then both the
  wrong way round, and the Sim faced the camera with its knees bending backwards. Its own points can't tell, so
  `facingCheck` asks the face model on a square round the head every third frame (heads under 22 pixels, cut off at the
  picture's edge or that the model isn't sure of aren't asked): a clear head with no face, twice (the second
  brightened, so a dark or hair-covered face isn't taken for a back), is a back turned; a face found is someone facing.
  A stretch inside a shot (through side-on moments of up to 3 frames and absences of up to a second) where the body says
  plainly one thing (within 60 degrees of facing the camera, or of facing away), with at least 0.6 s of them actually
  seen, and three looks or more of which three in four say the other, is turned round properly: depth reversed and left and right swapped (`MIRROR_PT`), which
  keeps every point where it is in the picture. Runs after the second look, on the same copy of the track (Use and
  captureBench, each on its own switch). Measured: the Pexels man walking away was copied facing away in 2% of frames,
  now 50% (a looser first version reached 77% but could have turned dancers looking down; the rest are frames where
  he's too small or not found at all); the woman walking towards the camera stays 0%, and the dance
  clips aren't touched (Vroom Vroom and ATE: nothing turned, the same figures). Also `fixDepth` now takes off depth the
  model added to a limb or the torso seen at nearly its full length in the picture (it could only ever add depth
  before), so a dancer standing straight can't be laid back (the torso only where the shoulders show broad: at three-quarter view
  its length in the picture is the ruler's, not a sign it's upright). The Golden run's second body finder compares from in
  front, so it can't see a lean: a new count, frames where the picture shows the torso at full length but the Sim
  leans over 35 degrees towards or away from the camera, is 0 on every clip before and after (the worst 15 degrees,
  Lindy hop). Known limit, for 0.60: where a partner hides most of a dancer's torso (Lindy hop at 4 s), the pose model
  sees it a third of its length and the Sim drops into a deep crouch.

- **0.58** (the merged plan's tracking step 1): **a second look at moments that can't be right.** Before a chosen
  person's movement is made (Use, and captureBench), `secondLook` finds their frames that can't be right, with sizes
  taken shot by shot (`suspectFrames`): the body collapsed in the picture (torso under 45% and the whole body under 60%
  of their usual size: a bow only shrinks the torso), a limb longer than it can be (1.35 times its usual longest), a
  joint that leaps out and straight back (over 0.9 of a torso from both frames either side while those agree), short
  gaps inside a shot (up to 1.5 s) and the first and last 2 s where they were lost at a shot's start or end. Each is
  looked at again with the heavy pose model, on a square round where the frames either side put them: as it is,
  wider, brightened, and mirrored (`lookClose`'s new flip, left and right swapped back: the model's second opinion).
  The answer closest to what the frames either side say is kept if close enough (and their own size there); a suspect
  frame nothing explains is dropped and filled from either side. It works on a copy of the track, so using it again
  starts from what was found. When someone is lost for good in a shot, after half a second their arms and legs count
  as out of view, so the Sim eases to a relaxed stance instead of holding the last guess (`cleanTrack`). Pick who to
  follow's clicks now count from the frame they were made on: 0.52 moved a click in a shot's first 0.4 s onto its
  first frame, often a dark or blurred one with no one on it (and a click on a shot's last frame no longer rounds into
  the next). Golden run, against 0.57 (torso lengths from the second body finder): Vroom Vroom 0.160 to 0.158 (and
  copies made through the dialog, which had the 0.52 rule, 0.179 to 0.158), ATE 0.094 to 0.094, You da One 0.109 to
  0.109, Lindy hop 0.267 to 0.266 (facing steadier in the first run with it, 0.26 to 0.21), Hiplet 0.199 to 0.203 (the
  dancer stays in view where the pose model loses her, so a relaxed stance is a little further off than the held pose:
  a known trade-off, for 0.60's stronger body fitter to remove). The club clip, where people leave the frame, eases to
  a relaxed stance instead of guessing legs (seen in its filmstrip). Also fixed in the bench: the filmstrip showed the
  4 s pose after 4 s (the scene's timeline was 4 s long), and the scorer reads the nearest source frame.

- **0.57** (the merged plan's first step): **the golden run.** `StudioBench.golden` (studio/web/bench.js) takes one
  photo and one clip through the whole chain as a player does: the real photo dialog (face fitted, closest hairstyle
  and clothes found, saved, added to an empty scene), then the clip copied onto that photo Sim (`captureBench`, which
  now also takes Pick who to follow's clicks, `pins`, or a person by place, `lead`). It records the page's own figures
  (face-shape gap between the Sim and the photo, the copy's report, Smooth and fix's figures, wobble, facing against
  the person, travel) and a filmstrip, and hands every frame's joints to `tools/studio_golden.py`. That script, run with
  the capture helper's Python, checks the movement against a second body finder that Studio doesn't use (YOLOv8x-pose:
  the Sim's twelve limb joints drawn from in front, laid on its joints, in torso lengths, frames where the pose model
  had lost the person scored too) and the face against a face recogniser (SFace). The results route
  `/api/studio/bench` exists only on a scratch tracker started with `S2T_STUDIO_BENCH=1`. Test set (free licences,
  kept in `Desktop\Claude\downloads\golden-*` with sources and hashes): nine portraits, club lighting, a seven-dancer
  practice, partner dancing, plus the owner's videos and photo. Baseline (body: torso lengths, PCK = joints within a
  fifth of a torso):

  | Clip | Body | PCK | Filled-in frames | Facing (rad) |
  |---|---|---|---|---|
  | ATE (close-ups) | 0.094 | 95% | 0.143 | 0.05 |
  | You da One (7 dancers) | 0.109 | 91% | 0.175 | 0.07 |
  | Vroom Vroom 116-130 s, Charli clicked | 0.160 | 77% | 0.273 | 0.08 |
  | Hiplet (ballet and hip-hop) | 0.199 | 57% | 0.252 | 0.33 |
  | Lindy hop (spins) | 0.267 | 56% | 0.346 | 0.26 |
  | Club lights | person seen in 15% of frames | | | 0.45 |

  Photo Sims: face recogniser 0.09-0.27 (0.36 is usually the same person), face-shape gap 0.014-0.095 eye spans (0.014-0.016 on close-ups; small faces in full-length photos 0.035-0.095; measured with each picture's own shape, after the review). Found:
  black hair read as red and dark skin as Tan or Medium on two portraits, eye colours often wrong; filled-in frames are
  the worst everywhere. Those drive 0.58 onwards. Also merged: 0.65-0.66's safe package writer and checker
  (`studio/dbpf_write.py`, `studio/cc_check.py`, built in a side session; see Mods the tracker makes).

- **0.56** (the owner's list, item 4): **their own colouring at every age.** The game keeps a Sim's face textures for
  their current age and the ones still to come, never the ones they've passed (a teen has teen, adult and elder; an
  elder only elder). A life stage with none saved used to fall back to a plain medium skin (tone 3), dark brown eyes
  and brown brows, so an alien drawn as a child was pink with brown eyes, and their bald scalp and body skin followed
  that tone. Now (face3d.py `other_age_face`, used only when the Studio draws a Sim at an age that isn't theirs) it's
  that stage's skin in their own tone (an alien's green, tone 5, included, so scalp and body are green too), their own
  eye colour, and their own brows in their own colour (grey only as an elder; an elder drawn younger takes the brow
  colour of their hair genes). Make-up, stubble and face paint are left off. Skin names checked against every saved
  face in six neighbourhoods: pu toddler, cu child, tm teen boy, af teen girl (the game gives teen girls the women's
  face), a/e with f or m. A Sim who only has an elder face saved (Pollination Technician #9) can now be shown younger
  at all; before, asking for him as an adult failed. Checked on Strangetown's Smiths and Curious brothers; the
  shared-code rule's regression hashes (62 outputs: Sims, babies and pets) are identical before and after.

- **0.55** (the owner's list, item 3, second part): **facing and staying in view.** A copied movement's turn used to
  count from the person's first clear frame and carry on across each cut, so someone a little turned at the start, or
  a cut to a new angle, left the Sim facing away while the person faced the camera (Vroom Vroom 116-130 s: 35 to 70
  degrees off, 0.6 to 1.4 rad). Now the Sim faces the scene's camera as the person faces the video's, in every shot
  (their place's own turn is where the camera is): within a shot every turn is kept, and each shot is moved as a whole
  by how far its turns are from the camera-facing ones (the middle value). Measured against the person's facing in
  each frame: Vroom Vroom 0.08 rad on average (was 0.6 to 1.4), the woman walking towards the camera 0.04 rad. With a
  camera that moved (followed or panned), the Sim's travel across the floor follows where the person is across the
  picture, as a still camera's did since 0.31; how far away is still left to the planted feet, since a zoom looks the
  same as coming nearer. Vroom Vroom: across the floor within 23 cm either way (was 0 to 53 cm wandering one way), and
  planted feet slide less. The path from the picture is now in the scene's camera's terms (across is the Sim's side to
  side), the same for every shot. A movement now keeps its cuts (`cuts`, checked by the tracker), so playing it
  changes at the cut itself instead of curving across it, Smooth and fix leaves a cut's change of angle alone, a cut
  turns the short way round, a movement put after another carries on from where that one left them, and a copied
  camera going round them starts from the scene's camera. Known limit: someone walking away, seen from behind, can be read as facing the camera
  for a while (the man in the Pexels walking-away clip), which the Sim then copies.

- **After 8.76** (632, 633), measured on 10 s each of four of the test clips: a head or neck turning fast (from 30, wholly from 90 degrees a
  second) is taken from the movement with only its spikes out, so a fast turn keeps about 87% of its speed on Normal instead of
  72%, and the head shakes no more. Planted feet slid no more with smoothing than without: the figure counted the frames a foot lands
  and lifts off in, so those are left out (0.4 to 2.8 cm a second on Normal; 2.5 to 37 with Keep planted feet where they are off).
- **0.54** (the owner's list, item 3, first part): **Smooth and fix.** A Sim with a copied movement has Smooth and
  fix… in Animate, which works on the movement already copied, without tracking the video again, each step a tick
  box: sudden turns-around undone (a jump of more than 2 rad in a frame that jumps back within a second in the same shot, where the hips seemed to swap sides; one that doesn't come back is a real turn, eased over 6 frames: 1588), spikes
  taken out and the movement smoothed (Hampel, then Savitzky-Golay; Light, Normal or Strong), stillness held (0.4 s
  or more of barely moving, held at its average and eased in and out), the floor (the lowest part of the body never
  under it, and put on it when low, as in sitting, kneeling or lying), planted feet kept where they were put down
  (judged against the body with its turn taken off, so the foot a spin turns on stays planted; the body is carried
  and then each leg bent onto its spot), joints within a body's range, and Stay on the spot. It says the figures
  before and after (jitter, planted feet sliding, frames under the floor, turns-around), and Undo puts it back. On
  Vroom Vroom 116-130 s (Charli, picked by hand): frames under the floor 88 to 0, jitter 72 to 59 mm (44 on Strong),
  planted feet sliding 3.8 to 3.5 cm/s, turns-around 1 to 0, in about 50 ms. Known limit: where the in-page body
  finder misreads someone (Charli in black on black at 128.9 s comes out lying back), the fix puts that pose on the
  floor but can't make it right; the capture helper reads her correctly. Keeping the Sim in frame and the copied camera are the
  next part.

- **0.53** (the owner's list, item 2, second part): **the capture helper follows the person picked.** Use the
  capture helper now sends the clicks for the first person picked in the part, and the part's cuts
  (`helper.start`: `picks` [{t, x, y}] and `cuts`, checked; written to a file beside its answer and deleted with
  it). Before GVHMR runs, the helper's script finds everyone with the same person-finder GVHMR uses (YOLOv8x, at a
  confidence of 0.25 rather than GVHMR's 0.5, with its own tracker), and shot by shot keeps the one under each click
  (to the next click or the shot's end, and back to its start), in a shot without a click the one nearest where they
  were; gaps inside a shot are filled straight between, never across a cut (`choose_boxes`). Their boxes are written
  as GVHMR's `preprocess/bbx.pt`, which its own demo uses instead of its choice, so GVHMR itself is unchanged. Before,
  GVHMR kept whoever filled the most of the picture over the whole part, and filled frames it lost them in with a
  straight line, so another shot's dancer was fitted in that box. A click on no one stops it with a message to click
  nearer their middle. The movement it gives knows the part's cuts too (0.51).

- **0.52** (the owner's list, item 2, first part: keeping the person wanted, and choosing them by hand): **Pick who
  to follow.**
  - In Copy movement, Pick who to follow… stops the video at each shot of the part being used, one after another
    (just after each cut), and a click on a person pins them as Person 1 (or 2 to 6, chosen above the buttons) from
    that moment; the next shot comes up by itself. The video can also be stopped anywhere and clicked. Pins show as a
    ring with the number. Previous, Next, Clear here and Done; kept until another video is chosen (and with a search
    left running in the background).
  - In the search (`bodyPoints`), at a pinned frame the person under the click (inside their outline, not beside it)
    takes that number, and whoever had it gives it up; a click just after a cut counts from the shot's first frame,
    so the clothes match after a cut never gives the number to someone else there. If no one is found under the
    click, the spot is looked at close: narrow (the person's own width, so a clearer neighbour isn't taken instead),
    then brightened (dark clothes on a dark background). A clicked person's close look is always just their own
    width, at their usual height (a squashed half of them, the whole body crammed into the top, isn't taken), is
    brightened when it misses, keeps going across a background flipping white to black (their colours aren't used
    to rule them out), allows a little more distance, and waits three times as long before giving up on them.
  - Joining the pieces (`follow`): a clicked person's pieces are never joined to anyone else's; in a shot with a
    click only what runs on smoothly from each click (both ways: no jump of more than most of a torso, more over a
    gap, and no gap of more than half a second) is theirs, the rest someone else; they're listed first, "(picked)".
  - Not sure of N moments, Check them: where a picked person goes missing for more than 0.4 s of the movement in a shot (in
    between, late in it, before its end, or the whole shot), or jumps further than a person moves; black frames
    and moments already clicked are left out, and any outside the part once it's changed (2311). Check them steps through those moments to click, then Find the people
    again.
  - Measured on the owner's Vroom Vroom, 1:55-2:10 (seven shots, five dancers in black, black and white
    backgrounds), the centre dancer clicked once per shot: without clicks, no number stayed on her (her frames split
    over three numbers, each also jumping onto the dancers beside her); with them, Person 1 is on her in 123 frames,
    every one checked on contact sheets, none on anyone else. Where she's still missed it's black on black; those
    are the moments Check them offers. One click there raised her share of the part from 53% to 59%.
  - Both since built: the capture helper keeps to the people picked, and people are told apart by look across cuts ("Who is who" above, 29 Dec 2026).

- **Newer libraries, measured** (28 Dec 2026): MediaPipe Tasks Vision 1.2.3 against 1.5.0 and mp4box.js 0.5.2 against 2.6.0, the same
  clips and photos through both.
  - Movements (the mean gap from the video in torso lengths, scored by the second body finder; old then new; lower is better): Lindy 0.229,
    0.203; JumpStyle 0.570, 0.501; Hiplet 0.109, 0.107; You da One 0.130 and 0.132 (again 0.132, 0.128); the club clip 0.130, 0.129 (again
    0.149, 0.158, so the same clip moves by 0.02 to 0.03 from one run to the next with either). Which way the dancer faces came out a
    little worse on Lindy (0.186, 0.239) and JumpStyle (0.153, 0.183). Smooth and fix turned a dancer right round in some runs with either.
  - Photo Sims: 31 photos, mean gap 0.0806, 0.0799; seven better, seven worse, the rest the same. The same time to read.
  - Video files: 14 files gave the same pictures. Of 240 damaged copies neither hung; 2.6.0 gives a plain answer to ten that threw in 0.5.2,
    and refuses five that 0.5.2 still opened.
  - Again, with Smooth and fix as it is since 8.97 (six dances, twice with each): the gap from the body's own facing 0.204 and 0.206 as copied,
    0.231 and 0.240 after the fix; the wrong way round in 34% and 32% of the frames where it can be told; feet slide 4.9 and 4.3 cm a second.
    A real turn is kept with both, and sitting is told as well.
- **0.51** (the owner's list, item 1: cuts quicker, and lighting changes aren't cuts): **a new cut search.**
  - Every frame of an MP4 is read by the browser's own decoder (WebCodecs), the file read by mp4box.js (GPAC,
    BSD-3-Clause, 2.6.0 since 28 Dec 2026, vendored in `studio\vendor\mp4box` with its licence and pinned by SHA-256 as the pose
    model's files are; downloaded with the owner's approval). The owner's Vroom Vroom video (3 min 22 s): 3.3 s at
    480p and 6.8 s at 1080p, every frame, against about 40 s before at ten frames a second. WebM, or a file the browser
    can't decode, is looked through as before (a video moved along a tenth of a second at a time).
  - Each small grey frame has its light evened out (its average and spread made the same), so a flash, strobe or
    change of light doesn't look like a new picture, and black frames between shots are left out. A cut is a change
    far bigger than round it and the largest near it, where the few frames before and after also differ on average
    (lightning inside one shot averages out) and the picture doesn't come back a moment later (a flash) (`cutsFrom`).
  - Measured on Vroom Vroom against hand-checked frames at every spot where the old and new ways disagreed (scratch
    notes, contact sheets): 21 of 23 real cuts there found (the old way 3: it missed cuts into and out of dark shots,
    the "light rod" shots and blurry close-ups), 12 of 30 lighting changes still taken for cuts (the old way 19: the
    rest are lightning inside one shot, a white background turning black with the dancers in place, a light pulsing,
    a slow change of light), and all 81 cuts both ways agreed on kept. 116 cuts in the whole video (100 before).
    A white or black background flipping with the dancers where they were isn't a cut: tracking carries on across it.
    A single-shot clip (ATE) still has none.
  - Why a lighting change shouldn't count: at a cut, people are looked for again and matched by clothes, smoothing
    and the copied camera start again and planted feet let go; for a flash that's a hitch for nothing.
  - The background's own cut test (for the copied camera) now goes by the cut search where it has run, so a flash
    doesn't restart the camera there; the capture helper's movement now knows the cuts in its part too.

- **0.50** (from the plan: photo Sims, closest looks): **the closest clothes to the photo.** A Sim from a photo has
  Clothes (The game's choice, or one chosen) and Find the closest to the photo. On the photo: the pose model finds the
  person whose face it is, and the segmenter (0.48) says which pixels are clothes and which are skin; their top's
  colour is read between the shoulders and hips (or just below the shoulders in a head-and-shoulders photo), the
  bottom's along the thighs, and how much of each upper arm, forearm, thigh and shin is covered along the limb. On
  the game's side (`outfit_look`, `/api/studio/photo/outfits.json`, 25 at a time, each read once per reading of the
  install: under half a minute for an adult woman's 497 everyday outfits here, then at once): the outfit's own mesh with the arms
  down, each point with its strongest bone (the skeleton's numbers, `LOOK_PARTS`, as face3d's arm bones), and its
  texture at that point (cloth where it isn't see-through over the skin). Scored on what the photo shows (colours
  weighted 2 for the top and 1.5 for the bottom, each limb's cover 1; what the photo shows but the outfit hasn't, such
  as a top's legs, counts half against it); everyday outfits only, as they become the photo Sim's everyday clothes;
  the five nearest offered, the closest chosen.
  Kept with the photo Sim (`outfit`, `oname`) and worn as their everyday clothes in Scene at any age it's made for;
  the dialog's face preview doesn't show clothes. Ours, a guide: colour and cover only, not pattern or cut. Tried on
  the owner's test photo (black lace, long sleeves: a black gothic dress, a black suit, a brown frilled jacket).

- **0.49** (from the plan: photo Sims, "Keep the photo", off by default until 8.41, now on, with the last choice remembered): once a photo is chosen, A Sim from a photo
  shows Keep the photo with them. Ticked, Save sends the photo (as the dialog holds it, 1280 pixels at most, as a
  JPEG) to Studio's pictures (`<data>\studio\pictures`, never the game) and the photo Sim names it (`photo`); tidying
  and Clear leave it while they do. Changing them later shows the photo again and finds its face, so How closely to
  follow the photo and Find the closest to the photo work as when they were made, on the same face of the photo and at the
  same closeness (`pick`, `strength`); their saved settings stay until changed. Unticked, the photo Sim no longer names it and it's tidied away with other loose pictures. Shared code
  unchanged.

- **0.48** (from the plan: photo Sims, closest looks): **the closest hairstyle to the photo.** A Sim from a photo has
  Hairstyle (The game's choice, or one chosen) and Find the closest to the photo. MediaPipe's multiclass selfie
  segmenter (16 MB, Apache 2.0, vendored and pinned as the other models: `selfie_multiclass_256x256.tflite`) finds
  the photo's hair; the photo is laid on the game's plain head by the face points (a turn, size and shift, least
  squares) and its hair read into a 64 x 64 grid over the head's picture. The tracker draws each hairstyle's outline
  on the same head, front on, from its mesh alone (`hair_outlines`, `/api/studio/photo/hairs.json`, 40 at a time,
  each worked out once per reading of the install: about 5 seconds for an adult woman's 267 here). They're scored by
  overlap, counting only cells inside the photo (hair cut off by its edge doesn't count against a long style); a
  style's colours are one choice, in the photo Sim's Hair colour (changing Hair colour moves it to that colour if the
  style comes in it). The five nearest are offered, the closest put on; the face preview now draws the hair. Kept with
  the photo Sim (`style`, `sname`) and worn in Scene at any age the style is made for (else the game's). Ours, a guide:
  the outline only, not the hair's texture or curl. Tried on the owner's own test photo (long dark hair: Long,
  Fuzzy long, Rockabilly, Dreads, Long parted). Shared code unchanged.

- **0.47** (from the plan: sound and look-at leftovers): **music for the whole scene**, and **the video kept with the
  scene**.
  - Music: with nothing selected, the Scene settings have Music (Choose music…: the sound picker, opening on the
    game's music; or your own). It plays under the Sims' own sounds from the timeline's start (or Starts at), at its
    own Volume, and goes into a recorded video. Kept with the scene (`music`: src, at, vol, name), one step of Undo.
  - The video: when a movement is copied from a video, the tracker keeps the video with the scene (`refvideo`: its
    id in `<data>\studio\videos`, where it starts, its speed and who it was copied to). A video from a link, or one
    already given to the capture helper, is kept as it is; one chosen from this PC is sent in the background, up to
    60 MB. Opening the scene again fetches it, so it plays beside the Sim as before. The tracker keeps the last five
    videos, so an older scene's video may be gone: it's then left out, quietly. Not kept either: a file over 60 MB, a
    movement found by a search left running in the background (its file isn't known to the new box), and an upload
    the tracker dropped because two others were half-sent at once; each still plays for the rest of the visit.
  - Look-at, the game's way: the decompile shows the game spreads a look-at turn over the spine, neck and head by a
    fixed table of shares (`FUN_00de74a0`, Code.c:1922802, table `DAT_01250528`), eased in as elapsed / (elapsed +
    duration), with no joint limits. The table's values aren't in the Steam copy's file in readable form (its code
    is encrypted, and its data is laid out differently from the copy the decompile came from), so they need reading
    from the game while it runs: left for the in-game checks on the Legacy copy. Scene's look-at stays ours.
  - Voices by voice, age and sex: not yet (the game's track lists still name its clips only by hashes).

- **0.46** (from the plan: held objects at the game's hand bone): **a Sim can hold something.** The Pose tab has
  Holding (Nothing, or 15 of the game's own hand props: mobile phone, rose, bouquet, microphone, guitar, violin,
  magic wand, bubble wand, handheld game, shopping bag, book, juice, tiki mug, TV remote, baby bottle) and In their
  (right or left hand). The prop is the game's own piece from its Objects packages (`studio_server.HELD`, drawn by
  face3d's object_stage as a piece with no seats; one the game hasn't got isn't listed), with every point tied to
  the hand bone, so it moves with the hand in every pose, move, dance and copied movement, in the picture and in
  Photo. Choosing it closes that hand into a fist (a later Hands choice or pose can open it again; the hand let go of goes back to the Hands choice); it's one step of Undo and is kept with the scene
  (`"hold": "<item>|<l or r>"`). The game moves these props with their own animations rather than a fixed grip, so
  each grip is ours, set by eye on a closed fist (the hand bone runs from the wrist down the fingers, +x out of the
  back of the hand, +z past the thumb) and mirrored for the left hand. Shared code unchanged.

- **0.45** (the owner's choice: Studio in a window of its own, the HTML kept): Scene opens in a window named
  "Studio · Sims 2 Tracker", beside the tracker's own (an app-style window of the same Edge, as the launcher opens the
  tracker's). It's the tracker's page again as `/?studio=1`, which opens Scene by itself once the neighbourhood is
  read, keeps its title, remembers its size and closes when Scene is closed (once the scene's copy is kept). Anything
  that opens Scene from the tracker's window (the Studio button, a Sim's page, Babies' Open in Scene, a kept picture)
  opens it there, or brings that window to the front and tells it what to open; Faces and Babies stay in the
  tracker's window, and Scene's Faces and Babies buttons go back to it. Where a window can't be opened (a browser
  that refuses one), Scene opens in the tracker's page as before. Checked in a real Edge: the window opened on the
  Studio page with Scene in it and nothing opened in the main window, a second request used the same window, and
  Close shut it. After the review: the window follows the neighbourhood it was asked for (and the tracker's
  window follows Scene's when its Faces or Babies buttons are used), "Back to the last one" still finds the scene
  saved last, the scene is saved when the window is closed with its own X, and quitting the tracker closes it too.

- **0.44** (furniture extras, from the plan): **furniture from your Downloads.** Add furniture lists, under "From
  your Downloads", custom sofas, chairs and beds, labelled by their package's file name: a piece whose scene graph
  has the game's own seat spots ("slot_0"...), or one named as a bed or a dining chair (the game's own have no spots;
  face3d gives them theirs). It's drawn by face3d's own furniture reader looking in Downloads first and the game's
  files second (a custom piece often borrows the game's meshes or textures), names looked up without SimPE's
  "##0x1c050000!" group prefix, its pictures kept apart from the game's, and a set's other pieces named after it left
  out. Only packages holding such a piece are read whole. Read only; at most 300 pieces. A custom piece has no Style
  menu (it has no game styles to change to). Checked with a test sofa and a test bed made in the scratch copy's own
  Downloads (the game's club sofa and country double bed with every part renamed): both listed and drawn with their
  textures, a Sim seated on the sofa and asleep on the bed. A real custom piece hasn't been tried yet: the PC has no
  custom furniture.

- **0.43** (furniture extras, from the plan): **a sectional sofa** in Add furniture, in the game's diner or sporty
  style: an end, two middle pieces and the other end (the sofa's own sectional styles), a tile apart by their
  middles as the game's grid puts them, so they join into one long sofa. Each stays its own piece, to move, turn or
  restyle, and Sims sit on them as on any sofa. It waits for the game's 3D files to be read, rather than failing.

- **0.42** (owner's report): the "…" menu by Studio in the side bar (Faces, Babies, Scene) was cut off at the side
  bar's edge, so only a sliver showed. It now floats over the page beside its button, as the tracker's own menus do,
  kept on the screen, and closes if the window is resized or the side bar scrolled.

- **0.41** (the whole fight, from the plan):
  - **Grapple, Tackle and Headlock** for two teens or older. The game makes its fight loops on the floor and partly
    under it (its dust cloud hides that), so both Sims are raised together until their legs are no lower than a
    standing toe and their hips, back and head 10 cm above the floor (those joints sit inside the body), the lift held
    over a few frames so no one bobs (`KID_FLOORED`, `_floor_both`); the whole loop plays, not only its middle.
  - **The headlock reaches:** Studio's replaces face3d's. Trying places for the other Sim found that 25 cm nearer the
    first's hands reach a bone of theirs in every frame (`KID_SHIFT`), so the arms go round them instead of keeping
    their own keys in the air.
  - The make-out's hands were checked the same way: face3d's own choice (7.80) already lands each hand within reach,
    so it's unchanged.

- **0.40** (more poses and moves, from the plan):
  - **Our own dances:** Floss, Macarena steps, YMCA and the Robot, in the dances list under "Our own (made in Studio)".
    Each is a run of beats (`OUR_DANCES`, `ourBeats`): where the hands go, from the shoulders, chest, hips or head in
    an adult's measurements scaled to the Sim as quick poses are; a sway of the hips with the feet kept where they
    stand; a turn of the head. Choosing one puts its beats on the timeline from the playhead (what was in that span
    makes way) and plays it; every beat is a timeline pose to change by hand. They're ours, made in Studio, so the
    game doesn't have them and they only exist as Studio timelines for now.

- **0.39** (more poses and moves, from the plan):
  - **Your pose packs:** every animation in the game's Downloads folder (read only, as Try on reads custom
    content) is in the poses list under "Your pose packs", labelled with its package's name. A name with an age
    letter ("a-pose-...") is offered at each age as the game's are; one without is tried on any Sim. Only animations
    made for a Sim's skeleton are listed (not an object's or a pet's), and one with a game name (a replacement) is left
    to the game's list. Each package is read once and kept in the data folder by its size and time, so only new or
    changed ones are read again (at most 3,000 animations). Checked with a test package in the scratch copy's own
    Downloads.
  - **Put it on the timeline:** while a pose, dance or move plays, this turns up to eight of its moments (spread
    over it, at least a quarter of a second apart; a still pose as one) into the Sim's timeline poses from the
    playhead, so a game animation can be changed by hand and played smoothly.

- **0.38** (more poses and moves, from the plan):
  - **For two teens or older,** beside face3d's own list: the photo booth's twelve poses (normal, goofy and romantic,
    four each; standing, as the booth's bench isn't drawn) and Play in bed (the playful cuddle, laid over relaxing in
    bed as face3d lays its bed pairs: `KID_BASES`).
  - **Held hands:** halves that hold the other Sim only by the game's second hand targets now reach them in every
    Studio pair, not only the carries (`_with_first_targets`): a romantic booth pose's arm goes round the other Sim
    instead of out to the side. That also reaches the children's slow dance, pillow fight (since 1.04 the left hand
    on the pillow's far corner, the pillow hung from their right hand grip in its own clip, as face3d does for
    adults; the pillow itself drawn in their hands, `pair_prop`, stiff as at its clip's start) and dance on their
    feet.
  - **On furniture:** Bouncing on it and Lounging with the remote on a sofa, Laughing at TV in bed.
  - **The crib** (1.04, part D, R5): a piece of its own in Add furniture (face3d.OBJECTS "crib", the game's
    cribCheap and its other styles, `OBJ_FAMILY`), with its one place at the game's `slot_crib_0`. A baby on it
    lies awake, asleep or crying in the game's own crib loops (`USES` "u-crib...", the "b2o-crib-..." clips, offered
    to babies only), raised by the slot's 0.5 m (`CRIB_SLOT_Z`), as the scene puts a Sim at a slot's place on the
    floor. Not in the tracker's own photo studio.
  - **At the crib** (1.05, R5): with a teen or older and a baby selected, Put in the crib, Lift out of the crib
    and Tuck in (`KID_PAIRS` "cribput", "cribget", "cribtuck"). The carrier stands at the crib's
    `route_crib_0_n`, facing it, as the game routes them. The baby's half is the game's own parts one after the
    other (`CRIB_PARTS`): "in hand" hung from the carrier's belly point (`bellytarget_surface`), as the game's
    containment slot hangs it, and "in crib" keyed from `slot_crib_0`. At the join the baby moves 2.5 cm in one
    frame (the research's check found 2.4 cm). The put's parts run 342 ms past the carrier's half, so the baby's
    last moment lying down is left off rather than stretching either half; the tuck-in's baby sleeps through it.
    After a put the baby lies in the crib; a lift-out played to its end goes on into Carry them, and both leave
    the carrier turned half round, as their clips end, ready to walk away. The crib's own moving parts aren't
    played (it's drawn still).

- **0.37** (the rest of children and pets):
  - **Carrying a toddler:** Carry them, Snuggle and Toss in the air are back, now held properly. Both halves of the
    game's carries key their hands only as second targets on the other Sim, and the toddler's half stands on the
    floor (the game lifts a carried toddler onto the carrier). Studio lifts the toddler to the carrier's hips first,
    adds the first hand targets face3d's arm solver needs before it uses the second ones (Studio's own copy of the
    halves; face3d.py is unchanged), and hangs each hand on the game's own "...target_surface" bones. Those were
    found by trying every bone of the other Sim for the keyed target: the carrier's left hand on the toddler's left
    hip and the right on their back, the toddler's hands on the carrier's right shoulder and back, and both hips for
    the toss.
  - **Interactions with pets:** a teen or older with a pet (`PET_PAIRS`, by the pet's skeleton: large dog, small
    dog, cat, puppy, kitten): Praise, Scold, Yell at, Rub their belly, Play rough and Play dead, as the game has them
    for each kind. Where a hand touches the pet (praise, play rough) the distance is fine-tuned until it does, as a
    kiss's is.
  - **Possible children on furniture:** their seat and bed poses are asked for by their age and sex, as a photo
    Sim's are, so a possible child from Babies lounges on a sofa as a neighbourhood child does.
  - **Looked into, not added:** the game has no toddler expressions to read, only six idle loops from the toddler's
    pie menu. Held pet interactions (a cat's hug, the toss, a puppy's or kitten's tickle) are left out: pets have
    none of the target bones the toddler carry hangs its hands on, and the arms missed the pet. (In since 0.97.)

- **0.36** (children and pets together, from the plan):
  - **Interactions with children and toddlers:** two Sims where one or both are a child or toddler get the game's
    own halves for their ages (`KID_PAIRS`, 26 in all): with a teen or older and a child, Tell a joke, Cheer up, High
    five, Hug, Kiss goodnight, Tickle, Dance on their feet, Rock, paper, scissors, Yell at; two children, Chat,
    Apologise, the clapping game, Pillow fight, Slow dance and the rest; a teen or older and a toddler, Tickle and
    Peekaboo; a child and a toddler, Peekaboo, Tickle, Talk; two toddlers, a hug. The older one leads. They're found
    in the game's files once (`kidpairs.json`, as the moves are), and worked out as the adults' are, with face3d's
    own pair code (unchanged). Possible children from Babies play them too, as only ages and sexes count. Distances
    are the adults' measures for the same social; the toddler ones, which adults don't have, were set by eye.
  - **Children on furniture:** a child's poses on a seat or bed are lined up against a child's own sitting idle
    (`c-idle-outdoor-chairliving-deepbreath` and the rest), as an adult's are against an adult's, so a child lounging
    on a sofa lies along the seat rather than beside it (only across the floor: the height is the pose's own).
  - **Pets' back legs:** each back paw has a handle; the knee and calf bend to reach (a two-bone reach from the
    thigh missed by 15 cm). Since 1.04 the hip swings first, so the hip-to-paw line points at the drag, and the
    whole leg moves from the hip.
  - **Story pages (G6):** Photo's "Add to a story page" collects up to six shots; "Story page" lays them out two
    across with a caption under each and a title, saved as one picture.
  - **Tried and left out:** carrying a toddler (and the snuggle and toss, which start from a carry). The game aims
    the carrier's arms at the toddler as it plays, which Studio doesn't do yet, so the arms stood straight out.

- **0.35** (the leftovers from the overnight run):
  - **People at the edges:** someone half out of the picture at the side was rarely found, because a square that
    held them also held a whole person and the model took the whole one. Each sweep now also looks at the two edges
    as full-height strips, and each person's own look is an upright box round them rather than a square as wide as
    they are tall (which, in a tall video, took in their neighbours). On the three-dancer clip (15 s): the two main
    dancers are followed in 95% and 90% of frames (84% and 69% before), the one at the left edge in 45% (almost never
    before); the accuracy across the picture is unchanged at 3.4 cm.
  - **Quicker, in the background:** the pose model runs in workers (`web/mpworker.js`): the page stays responsive
    while people are found, and each frame's looks (the whole frame, the sweep, everyone's close look) run at once,
    up to three workers on a PC with 12 or more threads. The same clip took 78 s instead of 157 s, with the same
    results. Where a worker can't start, the page's own model does it as before.
    After 8.76 (49) MediaPipe's face, hand, people and cut-out models have workers of their own too (`mpAside`), so `detect` and
    `segment` are waited for. Same answers to the last digit; a photo held the window up for 1.2 s in all, now under 0.1 s, and the
    hands and face of a 1.6 s part of a video for 3.8 s, now not at all.
  - **Add a family:** Add a household lists each couple with their children (from the family tree, those living and
    able to be drawn) and sets them out in the family layout.
  - **Keep, and add another:** a possible child stays in view while another roll of the same parents joins beside
    them (Babies' "keep a roll in view").
  - **Who's on it:** a piece of furniture lists the Sims on it, each a button that selects them.
  - **Checks:** Scene's view now has a page check in the test's software drawing (the graphics card turned off);
    four reference scenes (`StudioBench.shots` and `StudioBench.same`) are drawn and compared each version (0.00%
    apart run to run; the pictures are kept in the session notes, as they hold the game's textures).
  - **Eye stretch, looked into:** the game's `l_eyestretch`/`r_eyestretch` are set with the eye direction
    (Code.c:518056: the stretch is 1 over a fixed scale for the eye texture and the slide is divided by the same
    scale, so it doesn't squash the eye as it turns), and otherwise only by effect curves. Studio's sliding eyes
    already behave that way, so nothing was added.

- **0.34** (the owner's "one dance move after the other with seamless transitions", from the plan's poses, dances
  and moves):
  - **One after another:** copying another video for a Sim who already has a movement offers "With movement they
    already have: Put this after it, joined smoothly / Replace it". Put after, it starts where their last movement
    ends, facing and standing where that left them (its turn and travel carried on), up to 8 in all (`more` in the
    scene, each checked as a copied movement is). For its first 0.4 s it eases from the last one's final pose into its
    own along a cosine S-curve, as the game's own animations crossfade (`moved`, `JOIN`). Moving the first on the
    timeline moves the rest with it; Remove takes them all.
  - **Review fixes:** a ninth movement is refused instead of wiping the eight; a chain that would end after 60 s is
    refused, and moving the first keeps the whole chain within 60 s; several people copied together start after
    their movements at one shared moment, so they stay in step; the copied camera, lighting and the reference video
    start with the new movement, not the playhead; a face eases out at a join when the next movement has none.
  - **Checked:** ATE 2-4 s then JumpStyle 10-12 s: the biggest change in any joint between two screen frames across
    the join was 7.5 degrees, against up to 22 in the dances themselves: no jump where one clip meets the next.
  - **0.33's review fixes:** a new Quality now really changes the picture's sharpness (the view is made again), and
    Auto's step down waits until playing stops instead of stopping it; opening a kept picture's scene offers Back to
    the last one, shows one message if it can't, and never leaves an empty window; Undo of Remove keeps the picture's
    scene; Their babies in 3D opens the 3D faces of their possible children; a recording that came out empty says so;
    MP4 uses H.264 High profile, which takes pictures as big as Studio's.

- **0.33** (the plan's quality bar, and the first of its entry points and export leftovers):
  - **Quality** (View menu): Auto, High (as before), Balanced (a little softer picture) and Light (the screen's own
    pixels, no floor shadows). Auto starts at High and steps down when playing can't keep up (most frames over about
    33 ms for a second), saying so once; the menu shows what Auto is using now. Remembered on this PC.
  - **Pausing while the game is in front:** covered by 0.25's pause while the page is hidden: Windows reports the
    tracker's tab hidden when the game covers it.
  - **Reader fuzzing** (tests): the game-sound readers (XA, SPX), the animation reader and the mesh reader given 400
    damaged or random inputs each (seeded): each reads it or says plainly it can't, within 2 s, never a crash of
    another kind or a huge sound.
  - **A whole session leaves the game alone** (test): every Studio route that writes, used in turn, and every file in
    a made-up game folder (a neighbourhood save, a Sim, a Downloads package) is byte for byte as it was.
  - **Soak** (`StudioBench.soak(minutes)`): the timeline played over and over, memory sampled every 10 s.
    10 minutes of a copied movement with copied lighting: 9,664 frames drawn (the pane was hidden, so Chrome slowed
    it), memory between 20 and 27 MB throughout, the last minute 2.6 MB under the second: nothing leaking.
  - **MP4 videos:** Record a video and the timeline's recording are made as MP4 (H.264, with AAC for sound) where the
    browser can (Chrome can), else WebM as before.
  - **Entry points:** "Their babies in 3D" beside the Baby planner on each couple in Relationships; a picture kept on
    a Sim's page from a saved scene has "Open the scene", which opens that scene (the kept list now notes it). The
    household page's "Pose in Studio" was already there.
  - **Not done yet** from the quality bar: reference screenshots compared each version, a `--disable-gpu` check,
    and progress while a big group loads. (MediaPipe's photo, hand and face models went into workers after 8.76.)

- **0.32** (the capture helper in Copy movement, from the plan): where the helper is set up on this PC (GVHMR, in the folder
  the `STUDIO_CAPTURE_HELPER` setting names, and nowhere else since the audit of 8.47; see the For the owner notes and the helper's own SETUP.md), Copy movement
  shows **Use the capture helper**, with "The camera stays still". The video goes to the tracker (a file chosen is
  sent in pieces of about 3 MB; one fetched from a link is already there), the helper runs Studio's export script
  (`studio/capture_helper/studio_export.py`, copied into the helper's folder when it differs) on the part being used,
  and its answer becomes the person: MediaPipe's 33 points from the fitted SMPL-X body (joints 0-21, the nose, eyes,
  ears, heels, toes and finger knuckles), in metres in the camera's frame, with each point's place in the picture and
  the hips' place from the camera. Everything after (hands and face, the steadying, Sims 2 style, Use) is as before;
  the points aren't anchored again, being a body fit already.
  - **On the walking clip** (8 s): about a minute; error across the picture 2.4 cm (4.0 with the page's own look),
    the shoulders' tip 3 degrees, and the Sim walks 2.3 m towards the camera with a natural stride.
  - **Limits:** one person, the one the helper finds most (several since 28 Dec 2026); no camera copy (that needs the page's own frames); the
    helper is never bundled (its models can't be passed on) and only runs on the player's button.
  - **Safe to leave running:** one run at a time; a watchdog stops a run after 20 minutes even if it goes quiet; a
    stopped run takes GVHMR and ffmpeg with it (`taskkill /T`), as does the tracker closing; closing the dialog stops
    the run (`/api/studio/helper/cancel`); the helper's working files (hundreds of MB a run) are deleted afterwards;
    the part is cut at an even 30 frames a second, so a phone's varying frame rate can't drift; at most two
    half-sent videos are kept, for 10 minutes. (From the review of this version.)
  - **Copy the lighting too (an option, from the plan):** while the people are found, each frame's light is read
    from the biggest person: the main light's side from their torso's left half against its right (top against
    bottom was fooled by clothes, so the light's height is a ceiling's), its colour from the brighter side, and the
    light all round from the whole picture's colour and brightness (`lightOf`, smoothed over about a second). Ticked,
    the scene is lit that way ("Copied from the video or photo" in Lighting), changing as the video does
    (`lighttrack` in the scene, checked by the tracker); a photo gives one setting.
  - **Quicker start:** Find the people no longer waits for the whole video's cut search: it stops it and looks
    through just the part being used (a few seconds on a 3-minute music video).
  - **Noticed while testing:** MediaPipe's own code (tasks-vision, 1.5.0 since 28 Dec 2026) tries to send usage logs to
    odml.pa.googleapis.com; the page's security policy (connect-src 'self') blocks every attempt, so nothing leaves
    the PC. The console shows the blocked attempts.

- **0.31** (the owner asked: filter jumps between people, depth when walking towards or away, no tipping, jitter or
  erratic moves, and a full sweep watching whole routines; checked with two free Pexels clips of people walking,
  in `Desktop\Claude\downloads\testvideo-pexels` with their sources, and a new steadiness measure,
  `StudioBench.wobble`: the shoulders' tip from over the hips against the Sim's own rest, and twitches a second):
  - **Depth and travel from the picture:** where the hips are across the picture and how big the person looks give
    their path on the floor (cleanTrack's `root`, smoothed over about a second within each shot); the Sim's body
    follows it and planted feet stay locked on the floor meanwhile, holding up to 18 cm. Before, travel came only
    from planted feet, whose depth the model barely sees: a woman walking towards the camera (her torso growing from
    a fifth to a third of the picture) walked on the spot; now the Sim comes about a metre forward over 8 s. It's
    used only when the camera stood still (the background moved less than a twentieth of the picture, `stillCamera`)
    and the path is one a person walks (no faster than 2 m a second, under 6 m deep); otherwise the feet carry it
    as before. On the ATE video the dancer walking to the back of the room now goes back.
  - **Placed as they stand:** several people copied together (from a video or a photo) are placed round where the
    Sims are, across and in depth as the people stand, from where the scene's camera looks (`layoutFrom`).
  - **Steadier:** the wrists' turn, from three noisy points of the hand, is smoothed over about five frames, and a
    one-frame twitch in any bone, the hips' height or the turn is put back on the in-between of its neighbours
    (`S3.steadyTurns`, `S3.steadyNumbers`); a point that jumps for a frame or two and comes back is put back before
    anything else (`despike`, a Hampel filter, 8 cm or more); a body that collapses in the picture for a frame is
    dropped and filled. Twitches a second went from 4.9 to 0.5 on the ATE dance, 5.9 to 3.2 on the fast Vroom Vroom
    footage and 2.4 to 1.4 walking, with the same closeness to the picture.
  - **No leaning:** the model's guess of how far the chest is in front of the hips leaned an upright dancer; the
    clip's usual forward lean is taken off (`S3.leanFix`; leans that change, and sideways leans, which come from the
    picture, stay). The tip from upright on the ATE dance went from 8 to 5 degrees (95th percentile).
  - **Jumps between people:** a track that moves more than a torso and a half in one frame (beyond a cut) is cut
    there and joined up again by clothes. On the full 15 s of the ATE video the two main dancers keep their numbers
    throughout (followed in 84% and 69% of frames), error across the picture 3.0 cm.
  - **Review fixes:** the face's head turn no longer switched the path off; the body's turn and the hips' height are
    steadied before the feet use them; after a cut each shot's path turns with its own camera; a still camera is
    judged by how far its background drifted in all (a tripod's shake no longer counts), worked out once per person;
    a piece of a track cut at a jump no longer stops it joining back up; the lean fix is left out for clips mostly
    bowing or lying, and capped; locked or seated Sims aren't moved by the group layout; the spike filter stays
    within each shot; legs bent onto planted feet aren't steadied away from them.
  - **The capture helper, groundwork:** the tracker can find the helper on this PC (`studio/helper.py`), take a chosen
    video in pieces (`/api/studio/video/part`), run the helper's `checks/studio_export.py` on a part of it and hand back
    its answer (`/api/studio/helper/start`, `/status`). Run by hand on the walking clip it took about a minute for
    8 s and had her come from 5.1 m to 3.2 m away (1.9 m; the picture alone gives about 1 m, as it has to guess the
    lens). Studio's button for it comes in 0.32.
  - **Not done:** a close-up from behind with the legs out of the picture (one of the test clips) still copies
    poorly: the model can't see a body there. Someone half out of the picture at the edge, the eyes' stretch.

- **0.30** (the owner asked: is an eye fix worth it and how does the game do it; the rest of 0.29's list; another
  matching pass; would moving it "the Sims 2 way" help):
  - **Eyes, the game's way:** the Sims have no eye bones. The game's face material has an "eyedirection" setting, a
    two-number texture shift of the same kind as its "alphaTrans" (Code.c:1390049 and 518090), plus "l_eyestretch"
    and "r_eyestretch": it moves the eyes by sliding the eye texture inside the eye openings. Studio now does the
    same: the face is drawn from the skin, the eye layer on its own (which the page already got as a separate layer)
    and everything painted over it, and the eye layer slides inside the openings it's painted in (s3view `gaze`).
    Which way it slides is worked out from the face's own triangles under the eyes (they're painted at a slant, so a
    slide straight across the picture moved them diagonally). Copied faces carry the person's gaze (`look_x`,
    `look_y` from the face model's eye scores), and a Sim looking at the camera or another Sim turns their eyes the
    rest of the way after the head (`eyesAt`).
  - **The head:** its turn now comes from the ears and the nose (nods weren't copied before: "up" came from the
    shoulders to the ears, which barely moves in a nod). With the face copied, it comes from the face model's own
    head turn (its matrix), checked against the body model's nose and ears on the hands lesson: the same direction
    to within a few degrees, through a 35-degree turn.
  - **Facing on the moving-camera clip:** the copy's starting direction came from its first frame, a blur at the
    start of a shot whose guessed facing turned the whole copy about 130 degrees. It now starts from the first frame
    the person is clearly seen. Error across the picture there went from 4.8 to 3.9 cm.
  - **A pose from a photo:** Copy movement takes JPEG, PNG and WebP photos. The people in it are found as in a
    two-frame video, with the same anchoring, hands and face, and each chosen Sim takes their pose in one step of Undo.
    The photo is drawn straight from the file into the page; nothing is sent anywhere.
  - **Move like a Sims 2 animation (an option):** the game's animations go pose to pose; a person's movement is full
    of small shakes. With this ticked the upper body keeps the poses where the person pauses and eases between them
    (`S3.keyPoses`, `S3.easeBetween`), each move 12% bigger (`S3.exaggerate`), and the hands take the nearest of the
    game's own hand shapes, holding each for three frames before changing. The legs and hips stay as copied, so
    planted feet don't slide. On the ATE clip it measured 4.0 cm from the picture (3.3 without) with less shake (2.7
    cm against 3.0): it's a look, not more accuracy.
  - **Smoother playback:** copied movement is stored 15 times a second; playback now follows a smooth curve through
    the frames instead of straight lines between them, which changed speed at every frame.
  - **Review fixes:** a video opened after a photo in the same dialog is a video again; a search still running stops
    when another video or photo is opened; the face model's head turn is used only where the face was seen (in a
    spin the body model has the head); the eye textures are made again after the graphics card resets; the first
    clear frame is looked for in the first shot only; a photo's pose skips locked or loading Sims, waits for the
    timeline to stop and adds to the face sliders rather than replacing them; pose to pose doesn't ease across a cut.
  - **Not done:** people half out of the picture at the edge. Squares centred on each side edge were tried in the
    search and taken out again: on the ATE clip the person cut off at the left still wasn't found until they came
    further in, and they cost two more looks a sweep. The eyes' stretch ("l_eyestretch") isn't copied.

- **0.29** (the owner checked their own videos: numbers jumping between dancers, Sims not matching the dance, cuts,
  limbs out of view; each found by watching the footage frame by frame with `StudioBench.sheet` and
  `StudioBench.compare`, grids of the video with each person's lines and number, and of the video beside the Sim):
  - **Closer to the dance:**
    - The points are anchored to the picture (`anchored` in scene.js): MediaPipe's 3D points shrink limbs across the
      picture as well as in depth (an elbow 10 cm below the shoulder in the video came back 5 cm below), and the
      depth correction then made it up in depth, throwing elbows forward and crouching the legs. Across and up-down
      now come from the picture, in metres by the torso; only depth is the model's.
    - Each bone points the way the person's does at the Sim's own length (`S3.fromPoints`): before, the whole
      shoulder-to-wrist line was stretched by one factor, so a hand on the chest ended up past the other shoulder.
    - The body's cross-section is an oval, wider than deep (`torsoOval`), so hands resting on the chest or belly
      aren't pushed off it; a foot inside the other leg is moved out sideways, just far enough to touch.
  - **Who is who:**
    - Each person is known by four colours, not one: top, hair, trousers and shoes (`colourOf`), so two people in the
      same red top are told apart. A track whose colours change for good is cut and the pieces joined up again by
      whose colours they carry on.
    - Someone missed for a frame no longer gets lost for good: their guessed place used to run on at their last speed,
      carrying each next look further away.
    - Poses that can't be a body (a stray line to the floor) are dropped; up to six people are followed, not four.
    - Swap from here: if a number still jumps, stop the video there and swap the two people, to the next cut.
  - **Cuts:** looked for as soon as a video opens (`findCuts`: a small copy of the frame ten times a second; a cut
    where the picture changes far more than round it, in shapes and in light and dark together). 20 s of the Vroom
    Vroom video took 4 s and found all 11 cuts, each checked by eye, to the frame. The whole 3 min 22 s video has
    100; the bar marks them all and the part being used lists its own. Cuts can be added (C, or Add a cut here) and taken
    away. At a cut, no one is looked for where they were; they're matched across it by their clothes, then by how they look, nothing is
    smoothed across it, and the Sim's turn and travel carry on instead of jumping with the camera.
  - **In the background:** Keep going in the background closes the dialog while the people are found; the status
    line shows how far it's got, and a message that stays until closed (and the status line) says when they're found.
    Copy movement from a video then opens on them.
  - **Out of view:** a limb whose end is outside the picture or hidden keeps its last seen pose, easing to the Sim's
    relaxed one, and eases back when it's seen again; with both legs out of view the hips' height isn't taken from
    guessed ankles. The accuracy note says how much was out of view.
  - **Results** (4 s each, error across the picture measured against the picture-anchored points, so 0.28's figures,
    measured against the model's own points, aren't directly comparable): ATE dance 3.4 cm, no limbs through the
    body; Vroom Vroom with the moving camera 4.8 cm; JumpStyle 5.5 cm, the dancer followed in 74% of
    frames (46% before), 2% with a limb touching the body; Ghana 6.9 cm; the seated hands lesson 4.3 cm with no limbs
    through the body (35% in 0.28). On the full 15 s of the ATE video, the dancer in black and the dancer in red each
    keep their number throughout, including when they swap places; before, one number moved between the two red tops
    and the dancer in black was split across two numbers.
  - **Found and fixed while testing:** the first try at telling poses that can't be a body measured in the picture's
    own units, which are stretched in a tall video, so arms held across the body were thrown away; the four-colour
    comparison at first let one part decide, and hair sampled against the wall lost people; out of view at first went
    by the model's own low "seen" score, so legs plainly in the picture under a sari were held still.
  - **Review fixes:** a second video in the same dialog no longer keeps the first one's cuts; Find the people waits
    for the cut search to finish, so it uses every cut; found cuts are refined to the frame (a closer look at a
    fortieth of a second) and cuts added by hand keep the exact moment; Ctrl+C copies rather than adding a cut; the
    swap's Undo only undoes its own swap; one search in the background at a time, and one finishing after Scene has
    closed is let go; someone bowing or lying down is measured by their shoulders or thighs when their torso
    shrinks in the picture; an unknown colour no longer counts as a match.

- **0.28** (hands, fingers and face; measured with the harness):
  - **Hands:** after the body is found, a closer pass crops a square round each wrist (3.4 times the wrist-to-knuckle
    distance, then a wider 5.8 times if that misses) for MediaPipe's hand model. Its 21 points give each finger's bend
    (`S3.fingerAngles`, shaped as the game's hand poses: thumb turn, base and tip; the other fingers knuckle and
    finger, the middle finger standing for middle and ring). Each wrist turns so the palm lies as the person's does
    (`S3.palmTurn`, from the body model's wrist, index and little-finger points). On the dance-lesson hands clip the
    hands were clear in 97% and 92% of frames (56% and 85% before the wider second look); the rest are filled from the
    frames either side and smoothed. "Hands and fingers too" is on by default; the wrist turn needs only the body
    model, so it's applied to every copy, with or without the box.
  - **Face (an option, off by default):** a square round the head goes to MediaPipe's face model with its 52
    expression scores on; they're mapped onto 12 of the Sim's face shapes (brows, eyelids, mouth corners, jaw and lips,
    cheeks, nose scrunch) and laid over the Sim's expression (`face` in the copied movement: up to 16 named shapes,
    each frame's value x 1000, checked by `_motion`). Clear in 87-100% of frames on the test clips.
  - **Depth from bone length** (`S3.fixDepth`): one camera can't see how far a limb points at it, and the pose model
    guesses too little, so arms held straight out at the camera came back folded at the chest. A person's bones keep
    their length, so a limb seen shorter than its length over the clip has the rest pointing towards or away from the
    camera, on the side the model put it. A bone seen at 92% of its length or more is left alone (that much is the
    model's noise), with the full change from 80%, and the change is eased over neighbouring frames. Across the
    picture nothing moves.
  - **Results** (0.27, then 0.28; error across the picture is the honest measure here, as the 3D score is taken
    against the corrected points): ATE dance 4.6 to 3.4 cm, jitter 3.8 to 3.5 cm, slide 0.2-1.1 to 1.3 cm, no
    limbs through the body; JumpStyle 6.4 to 5.8 cm, slide 8.6 to 8.5, jitter 8.5 to 8.2, 3% of frames with a limb
    touching the body. On the hands clip's seated stretch, limbs through the body went from 49% to 35% of frames
    (the rest is mostly the dancer's own crossed shins, which the check counts).
    The closer pass adds about 2.5 s a second of video for hands and face together.
  - **Fixed in the first measured run:** the smoothing of the closer pass's numbers read rows instead of frame numbers
    and stopped with an error.
  - **Found by eye:** the face's brows went the wrong way (the game's surprise has brows at -1, its frown +0.7) and a
    pucker pulled the lips the wrong way; a page check now holds both to the game's own expressions.
  - **Review fixes:** an error in the closer pass now leaves the dialog open instead of copying without hands; the
    preview video is held still during the pass; the accuracy note only mentions what was looked for; the scene's
    copied-movement limit (fingers and face make copies bigger) is checked before the movement is used, and the
    face's numbers count towards it when saving.

- **0.27** (analysis quality first, then the body without distortion; measured with 0.26's harness on four clips):
  - **Analysis:** each person's close look uses MediaPipe's heavy pose model (the full model has a second look when
    the heavy one misses someone in a blur). Each track is smoothed over the whole clip both ways at once, every point
    weighted by the model's confidence, with gaps filled between the frames where the person was seen
    (`cleanTrack`). Following the dancer on the two-dancer clip went from 62% to 95% of frames.
  - **Body:** joints ease into their limits (`S3.softClampPose`, tanh over the last fifth of each range) instead of
    stopping dead. Planted feet (within 3.5 cm of the clip's floor for two frames) stay on their spot, the travel
    that keeps them there carrying the Sim across the floor (`x`, `y` in the copied movement, checked by
    `_motion`). A hand gone into the chest is brought back to its surface (`S3.pushOut`).
  - **A long-standing bug fixed:** the hips' rise and fall, the body's turn and the travel were applied to the pelvis,
    but the Sims' spine hangs beside it from `root_rot`, so only the legs moved: crouches and spins kinked the waist.
    They now move the whole body (`S3.bodyRoot`).
  - **Results** (baseline, then 0.27): planted-foot slide 3.0 to 0.2, 10.1 to 2.5, 6.8 to 2.4 and 9.1 to 6.8 cm a
    frame; jitter 3.8 to 3.5, 9.4 to 5.6, 11.0 to 5.4 and 12.0 to 8.5 cm; limbs through the body from up to 30% of
    frames to none; joint error 5.6 to 5.4, 7.5 to 6.9 and 9.5 to 7.7 cm (the moving-camera clip 10.0 to 10.5, for
    0.29).
  - **Still to come:** facing on fast spins and the head from the face model (0.28, with hands and face); the
    capture helper (GVHMR and WiLoR, set up in its own folder; GVHMR's checkpoints still to download).

- **0.26** (motion capture: research and a measuring harness, the owner's top request): research notes in the session
  notes folder (studio-capture-research-0.26.md: MediaPipe hands and face, body-model fitting with camera motion,
  retargeting, lighting, test clips, the Sims 2 animation format; studio-decomp-ik-anim-0.26.md: the game's IK, blending
  and animation file from the decompile). Every copied movement is now scored frame by frame (`S3.poseScore`: the 12 main
  joints after the best fit of size, turn and place, Umeyama, in 3D and across the picture; `S3.bodyHits`: limbs through
  the body; plus joints held at limits, planted feet sliding and jitter), shown under the Sim's copied movement, and
  `StudioScene.captureBench` runs a clip exactly as the dialog does for measuring. Baseline on the owner's three videos
  and three free Wikimedia Commons clips: joint error 5-10 cm, feet sliding 3-10 cm a frame, jitter 4-12 cm, 2.6-4.1
  joints a frame pinned at limits, up to 30% of frames with a limb through the body (studio-capture-baseline-0.26.md).
  MediaPipe's hand model (7.8 MB) and heavy pose model (30.7 MB; both Apache 2.0, owner approved) added to `studio/vendor/mediapipe` and pinned, for the 0.27 accuracy pass and 0.28's hands. Honest
  limit, kept in mind from here on: one ordinary video can't give 100%; each version reports these numbers before and
  after.

- **0.25** (audit fixes and tidy, from the plan review on 6-7 Dec): the docs brought up to date (For the owner, Known
  issues, docs/PARKED.md, the notes and the master plan), and CLAUDE.md given the owner's new rules (in-game tests on the
  Legacy test copy; music, dances and poses into the game on the player's click). Every Studio route is now listed and
  a test fails if one isn't, so the cross-site and hostile checks reach them all. MediaPipe's files are pinned by
  SHA-256 and a changed one is never served (`MP_SHA256`, as sound.py's Speex pin). Help's About Studio lists Studio's
  files by part (`Scenes.usage()`) with Clear for deleted scenes, unused pictures and videos from links. Before a video
  or a 4K picture the tracker's own free-space check runs (`/api/studio/space`, `savebackup.check_space`). A playing
  animation stops and video tracking rests while the page is hidden. High contrast gets edges on Studio's tabs, menus,
  handles and rings (less motion was already handled by the tracker for the whole page). Hints over one sentence fold
  the rest under "More about this". New checks: the phone view has no Studio; Faces and Babies don't load Scene's code
  (a real page check now, run before anything opens Scene).

- **0.24** (every feature checked): four read-only checks by area (Scene core, posing and animation, media, shell and
  server) and a hands-on pass on a copy of the owner's saves (checklist in the notes folder, studio-check-0.24.md).
  Fixed:
  - Photo opened A Sim from a photo: two functions shared the name `photoDialog` since 0.16, the later one replacing
    the picture export. Renamed `pictureDialog`; a test now refuses two top-level functions of one name in Studio's
    scripts, and a page check presses Photo.
  - Undo didn't take back a setting a Sim or piece didn't have before (a first Look at, face slider, life stage,
    outfit, furniture style): `put` now removes keys the copy hadn't. A furniture style is saved with the scene.
  - 30 seconds of copied movement made 451 frames, one more than the server allows, so the scene couldn't be saved.
  - A link download that dropped part-way said "something went wrong"; now "the website stopped sending it".
  - Pins let go when a whole pose is put on (Undo, saved pose, quick pose, Copy left or right, Hold this moment).
  - No handles or rings on a Sim showing copied movement. The wheel in Every joint mode moves a hand nearer, not turns
    it. Looking at another Sim follows them as they move on the timeline.
  - The copied camera moves with its movement's Starts at. A microphone recording is kept when the tab changes. A link
    with a bad % code is named plainly. A second photo with no face doesn't leave the first one's face to save. Photo
    Sims aren't offered "Keep it with" (they have no page), and the message says only what happened.
  - Through the ages keeps another neighbourhood's Sim's neighbourhood. A couple pose lets go of either Sim's old
    partner and seat. Furniture stops at 64 pieces, as the server does, and autosave says once if it keeps failing. A
    room that can't be made brings back the one before. Deleting the open scene and pressing Undo keeps it linked.
  - Server: the game's sound folders are walked without holding the Studio's lock (saves never wait on it); Studio's
    slow 3D routes stop once an update is installed, as the tracker's do; pictures nothing names any more are cleared
    (the newest 30 kept for Undo); an odd game file in a photo Sim gives a "Couldn't" message; a page file missing from
    the test build is "not found"; the test build refuses the source folder.

- **0.23** (the Scene layout rebuilt, the owner approved the mock on 6 Dec 2026): the top bar is one row in groups
  (Studio's parts; Select, Pose, Look; Undo, Redo; View menu with Front, Side, Top, Close-up, Fit everyone in, Starting
  view; Photo and Animate; File menu with Save scene and Open or start a scene; Help; Close), wrapping to two rows below
  1,100 pixels (three before). Menus keep their place across redraws, close on a choice, a click elsewhere or Escape,
  and put the focus on their first item. A selected Sim's settings are in four tabs (Pose, Face or Head, Looks,
  Animate; arrow keys between them, the last one remembered): Pose has body pose and hands side by side, the chosen
  joint, Turn, then Quick poses, Saved poses and More (handles, mirror as you pose, Let joints bend further than a body
  can, Reset pose, Copy left side to right and right side to left) folded; Animate holds poses, dances and moves, Sound
  and Movement from a video. The timeline bar is Play, the bar, the time "of" its length and Loop, then Pose here,
  Camera point here, Record a video and More (length, breathing and blinking, removing a pose, a camera point or the
  copied camera). Three first steps along the top of the picture, until Got it, replace the first-run box. One Sim's Pose
  tab: 39 controls with Quick poses folded, against 55 in one long column before.

- **0.22** (every neighbourhood, the owner's choice: mix Sims in a scene): each scene Sim keeps their own neighbourhood
  (`hood` in the scene, only when it isn't the scene's; checked by `check_scene`). Add a Sim and Add a household have a
  neighbourhood list (remembered); another neighbourhood's Sims are fetched once with the tracker's own
  `/api/hood/<key>` and kept while Scene is open. Every per-Sim call uses that Sim's neighbourhood (drawing, Studio's
  furniture poses, moves, pictures kept with each Sim's page). Two selected Sims get Their child (another roll of their
  possible children); parents from two neighbourhoods use Studio's `/api/studio/kids/<a>/<b>.json?ha&hb`, the same
  roll as the tracker's child route (face3d.Planner.children takes the two character files; face3d unchanged; no
  First-Born mode across neighbourhoods). Interactions between two neighbourhoods, or with a photo Sim (asked by age and sex: `aa`, `sa`, `ab`, `sb`), use `/api/studio/pair.json` (only
  ages and sexes count); couple poses stay within one neighbourhood (the game's couple portrait scales one Sim to the
  other). The left list names another neighbourhood's Sims. Faces and Babies have a neighbourhood list beside their
  tabs (the tracker's own switch); Babies says how to pair parents from two neighbourhoods in Scene. Tried on a copy
  of the owner's saves: Angel Go (Belladonna Cove) with Cassandra Goth (Pleasantview), an interaction played, their
  daughter drawn, saved and reopened. Not yet: lots and the wardrobe's custom content list stay the scene's
  neighbourhood's (one game folder either way); looking at a Sim, bubbles and Through the ages find a Sim by their ID, so
  two neighbourhoods copied from one another (the same IDs) can mix up who is meant.

- **0.21** (posing any way round, from the owner's request and the posing research in the notes folder: Clip Studio,
  PoseMy.Art, DAZ, Blender, three.js): click a part of the body with Pose to choose the joint that turns it (the nearest
  bone on the screen; the forearm is the elbow's). It gets rings: three in the bone's own directions (twist red, the two
  bends green and blue) or the screen's (Q), an outer ring facing you and a ball inside that turns it any way (half a
  degree a pixel). A ring facing you is dragged like a dial, one seen edge on along itself; Shift snaps to 15 degrees,
  Ctrl turns finely, the turn so far is shown beside it. Elbows and knees have one ring. Every joint's sliders are shown
  whichever points are on: Bend, Side to side and Twist as swing and twist about the bone (each moves on its own, unlike
  three angles one after another; S3.boneFrame, swingTwist, fromSwingTwist with self-tests), named for the joint (Nod,
  Tilt, Turn for the head; Lift and lower for a shoulder; Out and in for a hip), with number boxes; a double-click puts a
  slider back; Reset joint (R) and Same on the other side. Keys on the rings: arrows 5 degrees (Shift 1), [ and ] twist,
  Page Up and Page Down the joint before or after. Hands and feet: pin one (P, a right-click or a long press) and it stays
  where it is while the rest is posed; Shift+drag or the wheel moves one nearer or further away; small handles at the
  elbows and knees swing them out or in. One step of Undo per drag or run of keys. Pins last while the same pose is worked
  on (a new body pose, Undo or the timeline lets them go).
- **0.20** (copy the camera from a video): Copy the camera's moves too, in Copy movement from a video. Ours, two ways: (a) the
  framing of the person the Sim copies (their height in the picture gives the zoom, their hips' place the pan and height,
  in their own body heights); (b) the background (bodyPoints keeps a 160-pixel grey copy of each frame; the shift that
  best matches one frame to the next, the person's box left out): a sudden jump is a cut, where smoothing starts again,
  and a background sliding while they turn suggests the camera went round them (When they turn: They turn / The camera
  goes round them; then the others turn by what's left of theirs). One Euro filtering on every channel. Kept as the
  scene's camera track (one value a frame, 15 a second, `_camtrack` checked), played on the timeline before camera
  points, with Undo, and Remove the copied camera. Tried on the owner's music video (8 s, four dancers, six cuts found):
  zoom 0.49 to 0.98 and a metre of pan followed the framing. Not yet: the camera's tilt (the picture's own up can't be
  told from the dancer leaning), a camera that moves round them with no turning (needs the background's depth), and
  roll.
- **0.19** (files that open, trimming, several people): the owner's MP4s and JPEG were ordinary H.264 and JPEG files; a test
  build left running across an update served new page files from the old program (no model files, no `blob:` media
  policy), so they wouldn't open. `shell.js` now knows its own version (`PAGE_VERSION`, checked against the server's by
  a test) and says to restart when they differ. Videos: .mov and .m4v too, drop a file on the dialog, plain reasons
  (HEVC, sound only); a trim bar (two handles over a strip of frames, a playhead, Set start here / Set end here, I and O,
  arrows); people found by a close look of their own each frame (a square round where they're heading, the pose nearest
  its middle) plus the whole frame and a sweep of overlapping squares every 3 s, the clothes' colour (nine torso points)
  telling people apart and lost people joined back up; MediaPipe thresholds 0.3. On the owner's three-dancer clip the
  people were followed in 99%, 74% and 69% of frames (before: one person, swapping between dancers), 6 s in 32 s. Click a
  person on the video to give them to the Sim. Photos: their own way up (EXIF), up to 1280 px, HEIC named; the pose model
  finds the people and each head is looked at close, so full-length and group photos work (three tiny faces found in
  0.5 s); several faces boxed and numbered, click one. Also: dialogs now hand their own box to what they listen for, so
  listeners no longer pile up on the shared dialog layer (Try on and sound added one each time they opened).
- **0.18** (step 13a research written up, 13b the lot shell): A lot from this neighbourhood, on the right with nothing
  selected: the game's low-detail model kept in each lot file (the "imposter" its neighbourhood view draws: the ground,
  each wall section with its own small texture, the roofs; the map's from-above pictures already read it), drawn around
  the scene as the room is. Where the scene is: in front of the buildings (the lot's y = 0 side, taken as its front: to
  check in game), among them, or the middle of the lot; the lot half turned so its front faces the camera, and any
  quarter turn more. The ground at the spot is the floor; the lot's ground paint is see-through where the game shows the
  neighbourhood's grass, so it's laid on a lawn green of ours. Lot files are read only, shared. Not drawn yet: the
  things on the lot (the plan's 13c; their records, walls, floors, terrain, roofs and pools are worked out in the notes'
  step 13 research, from the open-source OpenTS2 and NeoTS2 engines and the Mod The Sims wiki) and the imposter's flat
  pictures of trees and objects. Also: lot textures are named with the lot file's time and size, so a lot saved again
  never shows an old cached picture.
- **0.17** (step 12a, your mod collection, read only): Try on, for a Sim in Scene: every outfit (whole outfits and tops,
  every category Create-a-Sim offers) and hairstyle the tracker's 3D index knows for their age and sex, the game's and
  the Downloads folder's (custom content first, its file named, with what the custom content checker last found in
  that file); worn by the same code that dresses Sims (face3d's body and hair), so what shows is what the tracker can
  read. Kept with the scene (`wear`: the part's key and name); Other outfits and Their own put a game outfit back. A
  couple pose keeps the Sim's own clothes (its route is the tracker's). Names are the game's part names, tidied
  (Create-a-Sim's display names are in its catalogue strings, not read yet). Making, recolouring and editing items
  (12b-12f) wait for the plan's gates G-g to G-i: each kind needs an in-game test before anything is written.
- **0.16** (step 11, a Sim from a photo, the parts that need no game test): a photo is looked at in the page by
  MediaPipe's Face Landmarker (the face model, 3.7 MB, Apache 2.0, in `studio\vendor\mediapipe`); 478 face points. The same
  model is run on the game's plain head, drawn front on in software (no 3D context), which ties its points to the
  head's own (246 of them to 158 head points for an adult woman). The photo's points are laid on the head's (Horn's
  method) and the difference becomes moves of the head's points, which Create-a-Sim's own 54 sliders (the tracker's
  face basis: the game's `uumod` shapes; fat, teeth, eyelashes, pinch and neck left out) are fitted to, each held within
  -1..1 (`photo_fit`). Checked by fitting faces drawn from known sliders: a plain head gives every slider 0; the pose
  model sees about half of a face's shape change (face length fully, nose size about 40%, jaw width hardly), so the
  fit is made 1.5 times as strong by default (How closely to follow the photo, 50-200%); mouth width, chin height,
  face length and nose size come back in the right direction, jaw width and eye size only faintly. A Sim-style
  likeness, not a portrait. Skin tone (four game tones, by the cheeks' and forehead's brightness; since 8.88 by the whole face, STAGE_LEDGER's 1221), eye colour (the
  middle of each iris) and hair colour (above the forehead) are read from the photo and can be changed. Brows start as Combed.
  Kept in My photo Sims (`<data>\studio\photosims.json`: sliders and colours only, the photo isn't kept), drawn by the same code
  as Babies' parents from a made-up parent record (no save file), and added to Scene from Add a Sim, at any life
  stage, with furniture poses and moves; Change their face and colours on the right. Not built yet, as each needs a
  game test first (the plan's gates G-b to G-f): a face template or saved Sim the game can open, babies from photo Sims,
  hair and clothes matched to the photo.
- **0.15** (step 10, copy movement from a video): a video file (or a direct link to an MP4 or WebM file, fetched by
  the tracker only on the Get it button: public addresses only, checked again on each redirect, 200 MB at most; sites
  such as YouTube are refused with a note to save the video and choose the file) is looked at in the page by
  MediaPipe's Pose Landmarker (tasks-vision from npm, 1.5.0 since 28 Dec 2026, checked against npm's SHA-512, and the "full" pose model;
  Apache 2.0; in `studio\vendor\mediapipe`, about 24 MB). It runs on the processor (no extra 3D context beside
  Scene's own): about 16 frames a second here. People are followed from frame to frame by where their hips are (up to
  4; the model card says it's made for one person, so more is best effort). Our own retargeting (`S3.fromPoints` in
  `s3math.js`, with its own tests): the back turns to match the hips-to-shoulders line and shoulder line, the head
  turns by its change from the clip's usual, hands and feet go where the person's are (scaled to the Sim's limbs, through
  `reach()`, elbows and knees bending towards the person's), the hips drop so the lower foot stays on the floor ("Keep
  feet on the floor"), and the whole body turns as the person does. Kept as the Sim's copied movement on the timeline:
  18 bones at 15 frames a second, up to 30 seconds (about 50 kB for 10 seconds), with when it starts; speed is chosen
  before (half speed to twice as fast). The video plays beside the Sim while the timeline plays (in the same visit).
  Tried on a 13-second ballet clip from Wikimedia Commons (CC BY-SA 4.0): the dancer was found in 99% of frames and the
  Sim's passé matched hers. MediaPipe's script has a usage log that would post to Google every minute: the page's
  policy only lets it connect to the tracker, so the browser refuses it and it stops trying (nothing leaves the PC).
  The page's policy gains `'wasm-unsafe-eval'` and `media-src blob:` only when Studio is on. Also fixed: Scene's
  dialogs sat under the pose handles; Undo of a pose could fail in `oldSide` (since 0.12; it read the wrong skeleton);
  a limb reaching straight out at full length bent nowhere in `reach()` (now towards its pole).
- **0.14** (step 9, sound): each Sim can have one sound on the timeline, with when it starts. The game's own: every
  Sound package in Base and each pack (`TSData\Res\Sound`), found once in about 4.5 s and kept until a package
  changes, grouped as voices, music and radio, sound effects and other sounds (166 sets, about 280,000 clips here,
  the same pack found in two installs listed once). Resource 0x2026960B in three formats: MP3 (sent as it is), Maxis
  XA (EA ADPCM, decoded in `studio\sound.py`, ours) and SPX1 (the voices: Speex ultra-wideband, 32 kHz, decoded by
  libspeex 1.2.1 in `studio\vendor`, BSD licence, MSYS2's 64-bit build checked against MSYS2's SHA-256 and again by
  its own hash each time it loads; the decoder's buffer is sized from the decoder itself, never from the clip's
  header). Every voice clip in both installs (283,844) has the same header: mode 2, 640 samples a frame. Your own:
  a WAV, MP3, OGG or M4A file, or up to 30 s from the microphone, about 3 MB at most, kept by its hash in
  `<data>\studio\sounds` (checked by its first bytes). Lip sync is ours: the jaw opens with loudness and bright
  sounds widen the mouth, read from the sound as it plays (Web Audio), so it suits any voice. Record a video mixes the
  Sims' sounds in (WebM with Opus). The game's voice clips have no names in its files, so they're numbered.
- **0.13** (step 8, photo and video export): Photo asks for a size (as the window, 1080p, 4K, or a height from 200
  to 4320 pixels) and PNG or JPG. Camera effects (G14), live over the view and on pictures and videos: colour looks
  (warm, cool, black and white, old photo; ours) and bloom, vignette, film grain and letterbox, the four settings
  the game's cinematic camera has on its post-processing material (`cameraBloom`, `cameraVignette`,
  `camerafilmgrain`, `cameraletterbox`, read at Code.c:2504062; their amounts are keyed in each cinematic's own
  camera animation, "cinecam" in Sims00.package, so ours). Captions and speech or thought bubbles (G6, up to 10;
  a bubble's tail follows its Sim's head; dragged into place on the picture). Camera points on the timeline (2 to 5,
  eased between while it plays). Record one loop of an interaction, pose or dance as it plays (the timeline's Record
  a video too, with the effects and captions). Keep with the Sim (G7): a copy of a picture (a JPEG of at most 2048
  pixels) in `<data>\studio\pictures`, listed in `kept.json`, shown under "Studio pictures" on each pictured Sim's
  page with Remove and Undo; never written to the game's Album. Not yet: story pages (several shots and text as one
  picture), MP4, sound (step 9).
- **1.04**: couple poses as the game stands them (R8, checked in game 11 Dec 2026): each half played as made, the
  second Sim 0.7 m to the first one's left; 0.12's mirror is gone. A scene saved with a couple on one spot opens
  with each Sim moved to where it was drawn (twice its own sideways offset across), so it looks as it did; a pose
  saved mirrored is put back as made. Wedding line-ups put the couple on the marks either side of the middle. Two
  elders get no couple pose, as in the game. Animations: one-offs hold their last frame, the next fades in over
  233 ms (S3.fadePose), and Stop fades back to the pose.
- **0.12** (owner's requests): couple poses the right way round. The game's six couple portrait poses came with each
  Sim's offset to one side mirrored, so the two stood on the wrong sides: an arm round the shoulder reached into the
  air and a kiss on the cheek missed (each hand 50-80 cm from the other Sim). Mirrored back when Scene loads a couple
  pose, the hands land on the other Sim (10-20 cm: shoulder, waist, cheek), measured for all six; the interactions
  (hug and the rest) were already right. Ours, in Scene only; the shared photo studio code is unchanged. Easier
  posing: Quick poses (arms down, on hips, crossed, together, behind the back, up, wave; feet together, apart, a step
  forward; head ahead, left, right, up, down, tilt), each hand or foot sent to a place on the body with the elbow or
  knee pointing naturally (`S3.reach` takes an optional pole), one step of Undo each; Mirror as you pose (the other
  side follows a hand or foot as it's dragged); the round handles show with Select and move too, and grow under the
  pointer.
- **0.11** (step 7, quick poses, dances and moves; source 1, the game's own): a section for the selected Sim with
  Poses (Nightlife's photo booth: normal, goofy, romantic, vampire; the camera poses; Create-a-Sim's, a man's or a
  woman's; dance practice), Dances (on the spot, goofy, rave, the slap dance, the fire dance) and Moves (cheering,
  reactions), grouped, with a search box. Found once in the game's packages (`studio_server.MOVE_FAMILIES`, kept in
  `<data>\studio\moves.json`; 385 animations, the adults' 150 or so offered at their age, children's where the game
  has them, start, stop and teaching clips left out), named from the game's own names in plain words. Choosing one
  plays it on the Sim (face3d.anim_frames on their own skeleton); Hold this moment keeps that pose (the skeleton at
  that moment, face3d.pose_skeleton) as one step of Undo, to change by hand. Shared code unchanged. Not yet: the
  two-Sim photo booth poses, carry poses, pose packs from Downloads, and the famous dances the game hasn't got.
- **0.10** (step 6, own animations, E4 and G13): Animate shows a timeline under the picture (2 to 30 seconds).
  Pose here keeps the selected Sims' poses at that moment (each Sim's `keys` in the scene: every bone's turn and
  place, and where they stand; up to 30 a Sim and 200 a scene); moving along the timeline shows that moment, ready
  to change. Playing moves each Sim smoothly between their poses (every bone turned the shorter way round, eased in
  and out of each pose), once or round and round; Record a video plays it once and saves a WebM video. Alive (ours):
  breathing in the chest about every 3.6 seconds and blinking for 0.15 s every 2 to 6 seconds while it plays, off
  for photos. Checked in the decompile: the game's "kBlinkOnTime" / "kBlinkOffTime" (read at Code.c:1177375) are
  its interface's flashing (kBlinkOnTime=500 in the UI package), not Sims' eyes; the game blinks with its face
  animations. Not yet: the game's own animations as a starting point on the timeline (step 7).
- **0.9** (step 5, parents with their possible children): Babies' Open in Scene brings both parents and the
  child of the roll shown (and the twin, if shown), each posed like any Sim. A child is a scene record of its own
  (`kid`: the roll as the tracker's child route takes it, and which face), fetched through that route with
  `studio=1`, accepted only when Studio is on; `face3d.Planner.children(..., studio=False)` sends every face's
  skeleton (studio_for) when asked. Checked: the 62 face3d outputs (Sims, 18 babies, 20 pet views) identical before
  and after, and again with Studio fetching children with skeletons first. Life stage menu (toddler to elder),
  Through the ages, and Another child (a new roll in the same place; everyone else keeps their pose). Body poses
  work; furniture poses, interactions and couple poses aren't offered for a child yet.
- **0.8** (step 4b, Sims using furniture): 13 more poses on furniture from the game's own object animations
  (`studio_server.USES`; adults' "a2o-..." and children's "c2o-..." where the game has them; read by Studio from
  the same packages as face3d's body poses, indexed once in `<data>\studio\anims.json`): legs crossed, dozing,
  knitting, lounging and napping along a sofa, at the table legs crossed, knitting at the table, eating from a bowl,
  relaxing / watching TV / listening to music / asleep on one side in bed, and warming hands by the fire. Ours,
  labelled: the game holds most of these hands to points on the piece that it attaches while playing (the hand
  targets `l_handcontrol1` / `r_handcontrol1` keep only a few centimetres of offset, and their parent isn't in the
  animation), so the arms had no keys and stood straight out; each hand now rests on a point on the Sim's own body
  (thigh, lap, belly, behind the head) with the arm bent to reach it (face3d's own two-bone solver). The game's
  seated idles start elsewhere on the seat (knitting sat behind the sofa's back), so each use is moved across the
  floor until the hips are where the game's plain sitting or relaxing pose has them (the plan's "offset the
  knitting idles"). Things held (a bowl, knitting) aren't drawn (drawn since 0.91). Shared code unchanged.
- **0.7** (step 4b, first part): furniture styles: each of the photo studio's 14 kinds of piece offers every style
  of that kind in the game's Objects packages (shapes named the same way, "sofa...", "beddouble...", lower-detail
  copies left out), named from the game's own run-together names split into words (`studio_server._words`);
  `face3d.Planner.object_stage(key, model=None)` gets the model option, off everywhere else (the 14 pieces without
  it hashed identical before and after). A dining set (table and four chairs facing it). Rooms: a floor 8 by 6 tiles
  and three walls 3 m high in the game's own coverings (`floor_..._txmt` and `wall_..._txmt` from the Objects
  packages; a wall's picture is kept as "<name>-base"; coverings made of others, trims and test pieces left out),
  drawn first with the floor shadows laid on top, left out of the framing and the shadows, saved with the scene.
  Not yet in 4b: Sims using furniture (TV, stereo, piano, eating) from the game's `a2o` animations, bed spots from
  each bed's own slots, seated knitting, colours (the game's recolours) and custom furniture from Downloads.
- **0.6** (step 4, the rest, and R3): one 3D context for every face on Faces and Babies (R3): `shell.js` wraps the
  tracker's `f3dView` (unchanged) so each plain face sheet draws into one shared off-screen WebGL canvas and is copied
  to its place; a page check finds each picture identical, value for value, to the face's own view, a forced graphics
  card reset brings them back, and closing a face frees everything it put on the card. Ready-made group poses (E6):
  family portrait, wedding (a married couple, or the first two chosen, in the middle in one of the game's couple
  portrait poses, guests behind), team photo and party, each Sim given a body pose their age has. Ghosts (G3): Sims
  who have died join a scene, drawn see-through in their ghost colour (The Sims Wiki's list for The Sims 2, shades
  ours; the game keeps the cause on the grave, which the tracker doesn't read, so it's chosen per ghost, old age
  first) or as they were in life; ghosts cast no shadow; the legacy line-up brings heirs who have died. Pets (G4):
  `face3d.Planner.pet_face(..., studio=True)`, a new option off everywhere else, sends a pet's meshes at rest with
  their bone data and its skeleton in the pose's start; Scene offers its body poses, its head and front paws to drag
  and its joints (neck, jaw, ears, back, legs, tail), and look at the camera; no joint limits for pets (ours are for
  people). Checked: 62 face3d outputs (Sims, 18 babies and 20 pet views: head, whole body in each pose, an
  animation) identical before and after. The classic photo studio still says pets come later.
- **0.5**: floor shadows (G16) made the game's way (its settings simShadows, shadowSize, shadowCameraDistance,
  shadowBlurRadius, shadowResolution at Code.c:585639-585760; the game's files hold no values and no Sim shadow
  texture, so the sizes and darkness are ours): each Sim or piece drawn from above into a 128-pixel picture,
  blurred, laid on the floor, made again only when it changes; a tick box turns them off. Any life stage (G5) and
  Through the ages (G1): `face3d.Planner.sim_face(..., other_age=True)`, a new option off everywhere else, keeps a
  Sim's current clothes from being borrowed for an age they had none saved for (the game's clothes and hair for
  that age instead). Checked: 42 face3d outputs (Sims at their own age plain, head to toe, posed and formal, and 18
  babies from three couples) were identical before and after, hash for hash, and the face and genetics tests pass.
- **0.4** (step 4, first part): faster drawing (G11): Scene's view poses the meshes on the graphics card (each part's
  96 bone matrices as uniforms, the processor path kept where a card hasn't room; a frame drawn both ways was
  identical pixel for pixel); one Sim or piece added, taken away or changed without making the rest again
  (S3View addStage / dropStage). Group layouts: in a row, two rows, a half circle, a family portrait (tallest at the
  back, shortest in front, from the middle out); Everyone looks at the camera. Not yet: ready-made group poses with
  their own body poses, through the ages (needs G5), legacy line-up, ghosts, pets, a measured group cap.
- **0.3** (step 3, natural posing): joint limits (ours, from human range-of-motion figures, measured from the body
  pose's start; elbows and knees bend 0-150 degrees only) with "Allow beyond a body's range"; a Joints set of handles
  with sliders for the chosen joint; Left to right / Right to left mirroring; copy one Sim's pose to the others
  selected; a balance note; saved poses (`<data>\studio\poses.json`, offered for Sims with the same bones);
  outfits per Sim (Other outfits, Their own); lighting presets (ours) besides the game's portrait lights; face
  sliders on the game's own blend shapes; look at the camera or another Sim (ours until the game's
  cIKStrategyLookAt is traced). Research notes: `side-session-notes\...\studio-step3-note.md`.
- **0.2**: Backgrounds: your own picture (read in the page, drawn again as a JPEG of at most 2048 pixels and kept
  in `<data>\studio\pictures`), a lot's picture from the map, and the colour of Nightlife's photo booth backdrop
  (read from the game's own material, `photoboothbackdrop_backdrop_txmt`: the game's panel has no picture, only
  that colour; offered only when the game has it). Framing guides (square, 4:5, 16:9, 9:16) with a rule-of-thirds
  grid; Photo keeps what's inside the frame. Posing from the keyboard: Tab to a round handle, then the arrow keys
  (Shift for bigger steps), one Undo step for each run of presses. Scene draws with its own WebGL 2 view
  (`web/s3view.js`, drawn as the tracker's `f3dView` draws a photo studio); without WebGL 2 it says so.
- **0.1**: Studio in the side bar (D), with Faces (F) and Babies (B). Babies is the Baby planner with the children
  in 3D in the same panel. Scene fills the window: Sims and furniture listed on the left (hide, lock, remove), the
  selected Sim, pair, piece or the scene's background on the right, tools (Select and move, Pose, Look round), view
  buttons, Photo, saved scenes, an autosave every few seconds, Undo and Redo (Ctrl+Y). "Pose in Studio" on a Sim's
  page and a household page.

## Benchmark (6 Dec 2026, owner's PC: Ryzen 7 7800X3D, RTX 4070, Edge)

`web/bench.js`, loaded by hand on a scratch tracker (`await import("/studio/bench.js"); await StudioBench.run()`):
Belladonna Cove's Sims, households first, at 1024 x 659, skinning on the graphics card, 60 frames each, every frame
waited for on the card. Load times are with the Sims already fetched once (the page's cache); a first load is the
server's work, about a second a Sim. Measured with the browser pane hidden, so treat them as rough.

| Sims | Average frame | 95th percentile | Worst |
|---|---|---|---|
| 1 | 0.3 ms | 0.3 ms | 2.0 ms |
| 8 | 0.4 ms | 0.5 ms | 2.6 ms |
| 16 | 0.6 ms | 0.7 ms | 1.5 ms |
| 24 | 0.9 ms | 1.2 ms | 3.0 ms |
| 32 | 1.2 ms | 1.5 ms | 2.3 ms |
| 48 | 1.6 ms | 2.1 ms | 4.0 ms |
| 64 | 1.5 ms | 2.0 ms | 2.2 ms (61 drawn: 3 townies have no saved face) |

Drawing isn't what limits a group on this PC, so the cap stays at 64 Sims (the scene layout's own limit). Still to
measure: the friend's mid-range PC and Edge with the graphics card off (`--disable-gpu`), and the quality levels
once they exist.

## Mods the tracker makes

From 0.66 Studio has a writer (`dbpf_write.py`) and a checker (`cc_check.py`) for the custom content it will save
into the game (dances, poses, photo Sims, recolours). Nothing else in the tracker writes a package. Each rule below
is enforced by the code, not just written down; the in-game gates (0.67) decide which kinds ship.

- **Only on the player's click, with the game closed, into one folder.** Packages go only into
  `Downloads\Sims 2 Tracker made` of the game the player picked (`MadeFolder.save`). The game must be closed, asked
  at the start and again just before the file gets its name. Each file is written under a temporary name of its
  own (ending `.tracker-part`, which the game doesn't load), read back, checked again from the disk, and only then
  renamed, never over a file that's already there. A part file another save or a crash left is never touched.
  Saving and Undo hold a lock file in `<data>\made`, so two copies of the tracker never change the folder or its
  record at once.
- **A record and Undo.** Each file is recorded in `<data>\made\manifest.json` (hash, size, its resource IDs, and
  anything it needs from Downloads).
  - The record is written as "pending" before the file gets its name. It then becomes "saved", or "damaged" if the
    file on the disk doesn't match, so Undo can always find a file the tracker placed.
  - The record before each change is kept as `manifest.json.bak`.
  - A record that can't be read, or that holds an entry that isn't a proper record (such as a file name outside the
    made folder), stops saving and Undo. It's never written over.
  - Undo moves the file out of Downloads into `<data>\made\undone`, because the game loads every .package in
    Downloads at any depth. A file changed since it was made is left alone, and nothing is ever deleted. Saves and the game's own files are never written. In-game tests use the Legacy copy only, never the
  Ultimate Collection.
- **Adding from Mod The Sims (0.79).** The tracker's own update route (`/api/ccupdate`) with two more actions,
  owner approved 10 Dec 2026: `look` reads a page the player pasted (`ccsources.read_page`, Mod The Sims' own
  domains only) and `add` gets the ticked downloads ready in the tracker's `_incoming` folder (unpacked by
  `ccsources.unpack`, the normal check run with them laid over Downloads, and the deep check on each package).
  Install is the update's own: `modchanges.install` with the game closed, a record first and Undo, never over a file
  that's there (a name already used gets " (2)"). The folder is `Sims 2 Tracker downloads\<page title>`, the title
  made safe for Windows and kept to 60 characters. Refused: a damaged file, a page with no package in its downloads,
  a second job while one is waiting.
  - Undo's record folder goes to the Recycle Bin when the set is closed; Windows asks before deleting one whose path
    is too long for the Bin (seen with a scratch tracker in a deep temp folder), and nothing goes without that yes.
- **The deep check (0.78).** `studio/cc_deep.py`, run by `ccscan.deep` when the player presses Look inside every
  file. Not `cc_check`: that checker is for what the tracker writes and refuses much that is fine in other people's
  files (a third of the game's own textures and meshes fail it: big textures kept in another file, formats the
  tracker never writes, meshes without texture places). The deep readers look only for damage: data that runs past
  its end or stops short of it, a picture whose size doesn't match its format, a triangle, outline or bone that
  points at nothing, an animation whose length doesn't add up, a resource that can't be unpacked.
  - **Measured on the game:** `tools\deep_survey.py "<game folder>"` reads every package in an install. On the
    Legacy game's 4,468 packages (32,394 animations, 34,990 meshes, 37,190 textures) it finds nothing, each read to
    its last byte; textures before version 9 and meshes before version 4 (82 and 550 of the game's) are skipped, not
    reported. Run it again whenever a reader changes: a reader that flags the game's own files would warn players
    about good custom content.
  - **Never raises:** the readers raise only `cc_check.Bad` whatever the bytes (fuzzed in `tests\test_cc_deep.py`),
    and a file that can't be read at all is the normal check's to report.
  - **How it runs:** in helper processes at the lowest priority (the biggest files first), skipping files the
    normal check already found broken, made for another game or too big, and anything over 256 MB. Each file's
    answer is kept in `<data>\ccdeep_cache-<game folder>.json` by size and modified time; a file that couldn't be
    read is tried again next time.
- **Recolours (0.77).** `studio/recolour.py` makes a recolour of an installed part (game or Downloads) as Body
  Shop does, and only through `MadeFolder.save` (record kind "recolour"):
  - **Which parts.** Hair, tops, bottoms and full outfits that Create-a-Sim shows (flags bit 1 clear). For hair,
    every shown part of the same family in the same hair colour, so the style keeps its colour as a Sim ages.
  - **Each part.** A new property set (GZPS) copied from the game's with its own name (`s2t_...`), a new family GUID
    (uuid5, so the same request gives the same bytes), creator zero, flags even, product dropped and hairtone set to
    the nearest of black, brown, blond or red (grey for elders only); a part list (3IDR) copied with the base
    material swapped for ours; a new material (TXMT) with only its base texture changed (bump maps stay the game's,
    found by name); a new texture (TXTR, 32-bit, every level made).
  - **Catalogue entry.** Each part also needs a BINX and its own 3IDR (empty slot, the game's STR#, the game's
    collection 0x6C4F359D, our GZPS), copied from the game's entry in `globalcatbin.bundle.package`; without it
    Create-a-Sim doesn't list the part (seen in game). The checker reads a BINX strictly: exactly the game's seven
    values, a list with the same ID whose part is in the package, a STR#, a collection and an empty or texture icon.
    A package never holds a collection (COLL) itself.
  - **Colour.** The texture's mean colour (solid pixels) moves to the target in Lab: lightness scaled, a and b
    shifted, so the shading and strands stay. Up to 1,024 pixels a side; a 512 hair texture makes about 1.4 MB.
  - **Refused** where the part, its material, its texture or its catalogue entry can't be read, and when the same
    part in the same colour is already in the game (Undo that one first).
  - **Recipes (Make for the game, stage 1).** Instead of one colour, a recipe for each texture: "keep" (the game's
    material and texture stay, not copied), or a style (even, streaks, ombré, tips), two colours, an amount (5 to 95)
    and a layer (a PNG from the page: 8-bit RGB or RGBA, power-of-two sides, read by `paint.png_read` strictly, CRCs
    checked, no unknown critical chunks, at most 6 MB). The layer is laid on shaded by the texture's own light and
    dark; transparency stays the game's. A single colour still makes exactly the 0.77 bytes. The name carries a key of
    the recipe, so two recipes never share a name.
  - **Smaller file.** Textures may be DXT1, or DXT5 where any texel is see-through, every level encoded by
    `paint.dxt` (pure Python: a principal-axis fit per block, refined by least squares only where a block's error
    is high). Measured: a 512 hair texture 1.40 MB to 0.35 MB at 39 dB; a 1,024 dress 5.6 MB to 1.4 MB at 42.6 dB.
- **Furniture colours (Make for the game, stage 1; in-game test passed 12 Dec 2026).**
  `studio/furniture.py` makes a new colour of one of the game's pieces, from its object recolours (MMAT) in
  `Catalog` packages, and only through `MadeFolder.save` (record kind "furniture"):
  - **Tried in the game** (Legacy copy, 12 Dec 2026). A checked green Club Distress sofa showed in Buy mode, was
    bought and placed, and kept its colour after saving, reopening the lot and restarting the game (the owner's
    test). With the file taken out by Undo, the placed sofa went back to the piece's own brown, with no message
    or crash, and still worked.
  - **Which parts.** Each mesh group (subset) the game recolours, where every one of its records is state -1 with
    no state flags (lamps' on and off states are left alone), at most 8.
  - **Each part.** A texture (TXTR) and a material (TXMT) copied from the colour it starts from with the base texture
    swapped, and one MMAT for each object GUID the game's records name, copied from the game's with our material,
    a new family (uuid5 of the name and subset), defaultMaterial false and creator zero. Never an object, an object
    definition or a GUID of our own.
  - **Checked** (`cc_check._mmat_links`): exactly the game's 11 keys, their kinds and flags 0, a GUID that's
    installed, not the default colour, a family that's a GUID and none of the game's own, a subset and state the
    game recolours for that model, our own material in the same package, and the instance equal to
    `mmat_instance` (the CRC-32 of name, GUID and "_mmat", high bit set) so no two colours or objects share one.
    `World.from_install` reads the game's MMATs (9,494 in the Legacy game, all in group 0x8C6965AC) for this.
- **Make-up, brows and beards (Make for the game, stage 2; in-game test passed 12 Dec 2026).** `studio/makeup.py`
  makes a new colour of one of the game's texture overlays, only through `MadeFolder.save` (record kind "makeup"):
  - **What the game has.** Each item is an XTOL (0x2C1FD8A1, a property set of type "textureoverlay", group
    0x2C17B74A) in a `Catalog\Skins` package, with a 3IDR naming one SimSkin TXMT (in `Res\Sims3D`, or `Res\3D`)
    one to four times. Kinds by subtype and bin: lipstick (2, 10), blush (6, 8), eyeshadow (7, 7), eyeliner (7, 6),
    eyebrows (1, 3), facial hair (0, 2), stubble (0, 1); eye colours are (3, 11). Flags 8 shows make-up (12 hides it);
    brows show at 0.
  - **What's made.** A texture moved to the new colour (lightness by adding, not scaling, over the texels that show;
    see-through ones keep the game's bytes), the game's material with that texture, the overlay with every game value
    but its name, a new family, no creator and no pack number, and a 3IDR naming the new material as often as the
    game's does.
  - **The catalogue entry.** Create-a-Sim lists a made overlay only through a BINX naming it (tried in the game: a
    made eyeshadow and eyeliner without one weren't listed). The game lists its own base eyeshadows, blushes and
    eyeliner, which have none, through their collection's text list instead. So every made item gets one: the game
    item's own, with its picture, or another shown item's of the same kind, or else the same subtype (the eyeliner
    shares the eye make-up collection 0x7F9C49C4:CCD8E7B0 with the eyeshadows), without a picture. Its 3IDR is in a
    short order of its own: text list, collection, the new overlay, picture or none.
  - **Checked** (`cc_check.check_xtol`): exactly the game's 17 fields with their kinds; type "textureoverlay"; a name
    starting `s2t_`; a kind in `MAKEUP_KINDS` with its layer, ages, genders, categories, flags, hair and skin tones
    from the game's own; outfit 2, species 1, genetic 0, no creator; a family that's a GUID; a 3IDR of one TXMT in
    the package, named as often as `materialkeyidx` needs (at most 8). A BINX may name an XTOL and a picture (IMG)
    only together.
  - **Eye colours** (record kind "eyes"). The game's five (`uuface_eye_*`, subtype 3, bin 11) are for every age and
    sex, layer 0, flags 0, genetic 1 or 2, and have no catalogue entry: Create-a-Sim lists them through the eye
    colour collection's (0x7F25645D:8CD8E6F7) text list, "eyecolor" and then their names. The alien eyes have an
    entry, but in the game's collection of things Create-a-Sim hides (0x7F9F46ED:0x6DC12DAB, a "clothing" one whose
    list starts "hidden in cas"), so made eye colours that borrowed it weren't listed (tried 12 Dec 2026). A made
    eye colour's entry is made instead from the collection whose list names its game item: that text list and
    collection, `stringindex` the item's line (counting the list's own name as 0, as the game's entries do), no
    picture; the checker refuses a made overlay's entry in the hidden collection (`HIDDEN_COLLECTION`). The texture is the
    whole eye in a 68 by 128 corner of a 512 square; the game's five differ only in the iris (their pupils are greys
    of different shades), so each texel moves by how far apart they are there in colour (`iris_weights`: none up to
    4 in a*b*, all from 16), with its lightness scaled rather than added. The checker takes eye colours only with the
    game's values and genetic 1 or 2. `MadeFolder.save` refuses an overlay kind listed in `AWAITING_OVERLAYS`
    (eye colours were, until the owner's yes to rule C on 12 Dec 2026; it's empty now).
    A Sim's eye genes are its DNA record's key 3 (shown) and 0x10000003 (hidden), each a colour's family GUID; Undo
    (`eye_carriers`) looks for the made colour's family there.
- **Songs (0.76).** The player's own song goes into a station's folder in the game's `Music` folder
  (`MadeFolder.save_song`), only a folder the game made, with the same temporary name, read back, record ("music",
  with its station) and Undo as a package. `gamemusic.check_song` reads it whole first and again from the disk: MP3
  must be MPEG-1 Layer III frames at 44.1 kHz back to back from after any ID3v2 tag to an ID3v1 or APE tag at most
  (a variable bit rate is fine, free format isn't); WAV must be RIFF with one 16-bit PCM format chunk at 44.1 kHz
  and one data chunk, every chunk inside the file. 1 second to 15 minutes, 60 MB at most. All 389 station songs the
  Legacy game ships pass. The game's own `settings` file in each station is never touched.
- **Layout.**
  - Header version 1.1. Index version 7, type 2: 24-byte entries with the second instance. SimPE calls this 7.2 and
    the Mod The Sims wiki 7.1. It's what most of the Legacy game's 4,468 packages use (2,767 are 1.1 with type 2).
  - The dates, user version, flags, hole list and spare header bytes are all 0.
  - Resources sit in key order straight after the header, with no gaps, and the index comes last.
  - Nothing is compressed, so there's no DIR record. The game reads uncompressed resources, and SimPE and Sims2Tools
    write a DIR only when something is compressed.
  - The same contents always give the same bytes.
  - The game's own header check (`FUN_00dac9d0`, Code.c ~1882356) wants "DBPF", major version below 2, the index
    and hole list inside the file, and an index type other than 0. Its DIR has the key E86B1EEF/E86B1EEF/286B1F03
    (Code.c ~1878222), and its QFS reader takes 10FB, 11FB, 90FB and 91FB (Code.c ~1674422). The tracker needs
    none of those.
- **Group.** Everything goes in 0x1C050000, the custom-content group Body Shop and SimPE use (SimPE's
  `CUSTOM_GROUP`). None of the game's packages use it: checked 7 Dec 2026 on the Legacy install, across 9,013
  groups. The checker refuses to pass anything if the installed game ever does.
- **Saved Sims (agreed by the owner, 10 Dec 2026; built in 0.73b).** A photo Sim may go into the game as a
  saved Sim the player loads in Create-a-Sim's Sim Bin, as Body Shop's do (gates c and e passed in the Legacy copy).
  - Only photo Sims, only into the game's `SavedSims` folder, each on the player's click, with the game closed (asked
    before and again just before renaming). Everything else still goes only into `Downloads\Sims 2 Tracker made`.
  - A saved Sim's face set (model, shape, mesh nodes, meshes, material) is in 0xFFFFFFFF, the file's own group, as
    every Body Shop saved Sim's is, names and links included. Since 8.13 its own records (description, baked face,
    skin part, catalogue entry, part lists) are in a group of its own, 0x7F000000 plus 24 bits of a hash of its name
    and contents, so the Sim Bin keys each Sim's picture apart (the game numbers 0xFFFFFFFF Sims by load order).
  - In saved Sims only, these kinds are allowed besides the usual ones, each with strict checks first: AGED, the
    baked face 0xCCCEF852, the skin GZPS and the face mesh pieces (GMND and CRES). Still no BHAV or scripts.
  - The checker's indexes cover SavedSims as well. Every Body Shop saved Sim uses the same names and record
    numbers inside its own file, and three such files loaded each as itself (g2), so names follow Body Shop's
    unless a test shows the tracker's own (`s2t_<id>_<suffix>`) fix the Sim Bin's pictures (only the pictures got
    mixed up).
  - The face mesh in the file is made from the same faces as the baked face record (g1: Create-a-Sim's preview
    draws the mesh, the Sim in play is built from the record).
  - Outfits, hair and skins are the game's own, referenced and never copied.
  - Everything else here holds: temporary name, read back, checked twice, never replacing a file, the record and
    Undo (which moves the file out, never deletes it), the lock.
  - Its in-game gates (g1-g6 in `STAGE_LEDGER.md`) passed on 10 Dec. `studio/savedsim.py` makes one from a
    premade of the same age, sex and skin tone; `cc_check.check_saved_sim` checks it; `MadeFolder.save(...,
    place="savedsims")` writes it, recorded with the photo Sim's id, and Undo moves it out.
  - The game's make-up, eyes, brows and facial hair are worn by family: `savedsim.overlay_families` follows each overlay record in the Skins
    packages to its material and so to its texture (2428, 2 Jan 2027: by name alone, thirteen of the 53 pieces of make-up weren't found, as
    their records are named another way). Twelve of them came with Open for Business: `cc_check.LAYER` lists those one by one, the menus and the
    lipstick suggestion offer only what the player's game has, and any other is left off at Put in the game and named.
  - Glasses and jewellery (656) are six records more a piece, from `studio/worn.py`: `World.add_worn` is told which of the game's items the Sim wears just before
    the save, and `worn.check` refuses any other, or one changed in anything but its name and its points (none more than 10 cm from the game's own).
  - The checker's index of the game leaves out the game's own UserData and NeighborhoodTemplate folders: their
    character files share the premades' numbers by design, and nothing the tracker makes is checked against them.
- **Names and instances.**
  - Scene-graph resources are named `##0x1c050000!s2t_<name>_<suffix>` in lower case, where the suffix is `_txtr`,
    `_txmt`, `_gmdc`, `_shpe` or `_anim`.
  - The instance is the CRC-24 of the name without its prefix, OR 0xFF000000. The second instance is its
    CRC-32/MPEG-2. `ccscan.name_key` works them out the same way, as SimPE's Hashes do. A resource whose IDs don't
    match its name is refused.
  - Create-a-Sim parts, part lists, catalogue entries and text are also in the group, with a second instance of 0.
    A part (GZPS) must have a part list (3IDR) with the same instance.
- **Never a default replacement, never a clash.**
  - No resource may share its type and instance with any of the game's own resources (that would replace it) or
    with anything in Downloads. This holds in any group and whatever the second instance, because the game ignores
    the group when one resource names another.
  - Every installed package's index is checked (`World.from_install`) right before writing. Each package the
    tracker saves is added to that list, so a second one with the same IDs is refused.
  - If the game's files or the Downloads folder couldn't be read, nothing passes.
  - Within a package, no two resources of one kind share an instance.
- **No behaviour.**
  - Not allowed: BHAV, BCON, TTAB, TTAs, TRCN, OBJf, OBJD, GLOB, TPRP, compressed parts, Lua or scripts.
  - Allowed kinds: TXTR, TXMT, GMDC, SHPE, ANIM, GZPS, MMAT, BINX, 3IDR, STR# and CTSS.
  - Mesh nodes (GMND) and models (CRES) are read only in the one layout the game's own face templates use
    (682 of 685 mesh nodes and 518 of 686 models in CASFace.package rebuild byte for byte from their names and
    links), and face templates (property sets of type 0x8C93E35C) only with exactly the game's fields. Saving any of
    the three is still refused until the in-game test of a face template (gate b).
  - Large textures (LIFO) are refused until the mesh study (gate G-g) shows how the game reads them.
- **GUIDs.** The tracker makes no objects, so it never adds an object GUID. An object recolour (MMAT) must name an
  object GUID that's installed, in the game or in Downloads.
- **Every link resolves.** This covers a material's textures, a shape's materials, a part list's parts, and an
  object recolour's model and material. Each must be found in the package, the game or Downloads.
  - A link that names a group must match the group, instance and second instance.
  - A link from a name without a prefix matches the type and instance in any group.
  - Links into Downloads go in the manifest, because the item breaks if that file goes.
- **Textures.** DXT1, DXT3, DXT5, 24-bit or 32-bit. Each side is a power of two up to 1,024; 2,048 is a usual
  cause of pink flashing. Every level is stored inside the file, smallest first, with exactly the bytes its size
  needs, and the file ends with the creator ID and 10.0, as the game's own textures do.
- **Meshes.**
  - GMDC version 4.
  - Every part has its positions, normals and texture places, one of each for every vertex, and every number in
    them is a real number. A part with no vertex data is refused.
  - Every face corner is inside its part's vertex list.
  - At most 32,767 vertices a part (SimPE reads corner numbers as signed) and 20,000 triangles a mesh (ccscan calls
    more "very detailed").
  - Every bone a group names exists, and the mesh has one bone shape for each bone. Each vertex's bones are in its
    group's list.
  - Weights are 0 to 1 and add up to 1. The last weight is left out, as the game stores them.
- **Animations.** These are checked to the last byte, because the game's loader (`FUN_00e12220`) checks nothing.
  - Data version 6 or 7. The game's own animations are 6, and its writer (`FUN_00e13490`) writes 7; which one
    ships is settled in game.
  - Every count and string length agrees. Pointer slots hold the game's placeholder 0x11BA05F0, and padding is
    0, 1, 2.
  - Channels are only the kinds the game's 7,238 animations use, in the places they use them: turns and positions
    (3 parts each) on the skeleton, single values anywhere, and the 2-part kind off the skeleton.
  - No IK chains and no events. The tracker writes neither, so a file with them is refused.
  - Key kinds and fixed-point values, plain and timed, stay inside what the game's own encoders allow.
  - Keys are in time order and not past the end. Two keys may share a time, as in the game's own.
  - Every skeleton channel names a bone that skeleton has.
  - (1.04, plan 1g) Each key's curve slopes are no steeper than the keys either side of it, so the game's curve
    can't swing far past them. Until 1.04 the writer stored every slope as 0, which the game, drawing a Hermite
    curve between timed keys, would show as a stop at every key; it now works each slope out from the keys either
    side (or keeps a clip's own, with in and out slopes where they differ).
  - (1.04) Header float 7, the size the clip was made at, is between 0.5 and 2.0: the game divides by it to fit a
    clip to a Sim (0.94 on its teen-made clips, 1.0 on adults'). The writer used to leave it at 0 and now writes
    1.0. Nothing in Studio saves an animation yet: a clip written this way is loaded in the Legacy game (part 4b of
    the 3D plan) before any dance or pose is saved for players.
- **Property sets.** Binary (as Body Shop writes them) or XML. An XML value must be the kind its label says: a
  number in range, true or false, or a real number.
- **Checked twice.** The checker reads every byte before writing and again from the disk afterwards.
  - `tests\test_ccwriter.py` has about 6,700 broken packages, and each must be refused with a plain reason and no
    crash. Random damage that still passes may only have changed values inside resources, and the tracker's own
    readers must still read the result.
  - The strict readers read 39,122 of the Legacy game's own resources byte for byte (7 Dec 2026; IK chains and
    events were allowed for that run only). The rest are forms the tracker never writes: large textures kept
    elsewhere, 3IDR version 1, the older link list, odd texture sizes, and meshes without texture places or with
    numbers that aren't real numbers.
- **Shared made items** (phase 4.3; owner approved 12 Dec 2026). A shared file (`share.py` reads and writes it,
  `sharing.py` chooses what goes in and adds what comes out) never carries a package: a made item travels as its
  recipe, kept beside the made-items record (`<data>\made\recipes`) when it's made. On the friend's PC it waits in
  Make for the game under From shared files; only their Put in the game makes it, from their own game's files,
  through `make_into_game` and `MadeFolder.save` like anything made there (game closed, checked twice, recorded,
  Undo, Tracker's changes, each kind's own in-game switch). A name that would clash with the game, Downloads or
  something already made gets a new name and so new instances (up to 9 tries); the very same file already made is
  left as it is. The reader takes only the names and sizes it expects (at most 5,000 entries, 8 GB in all, a
  1,000:1 packing ratio), checks every file's SHA-256 against the manifest, and refuses anything else plainly;
  `tools\reader_fuzz.py` damages shared files on every run.

## How it fits together

- `studio_server.py`: routes under `/studio/` (its page files, a fixed list) and `/api/studio/` (scenes, autosave,
  info). Scenes are JSON in `<data>\studio\scenes`, checked against a fixed layout (`check_scene`) on the way in and
  out; deleting moves a file to `<data>\studio\removed` (Undo puts it back). Requests up to 4 MB (a scene of 64 posed
  Sims is about 1.5 MB).
- `server_parts/`: the rest of the Studio server, one file per area (lot reading, Lot check, lot objects, moves,
  scenes, photo Sims, new and copied Sims, into the game, Make for the game, sharing, lot bin and furniture, Lot maker, routes). Since
  8.30 `studio_server.py` runs them into its own namespace in the order of `SERVER_PARTS`, so every name is still
  `studio_server.<name>`; a new name in a part is used from other parts without importing.
- `web/scene.js` and `web/scene/`: Scene's script, one file per area since 8.33; `scene.js` has a line
  `// include scene/<name>.js` for each, and the server sends it put back together (`pagefiles.py`).
- `server.py` touch points: the optional import, two lines that hand `/studio/` and `/api/studio/` over, the larger
  body limit for those routes, `studio` in `/api/status`, and the `--studio` switch.
- `index.html` touch point: `studioBoot` loads `web/shell.js` when `/api/status` says Studio is on.
- `web/shell.js` (always loaded in Studio builds): changes the side bar, keys F/B/D, wraps `renderFacesPanel`,
  `renderBabyPanel`, `renderSimPanel` and `renderFamilyPanel` to add the part tabs and buttons (their own code is
  unchanged), and points tour steps at Studio.
- `web/shell.js` also holds the shared face drawing (R3, `Studio.sheets`): only plain face sheets share (no options,
  nothing waiting on them being ready); the bigger view and the classic photo studio keep their own.
- `web/bench.js`: the benchmark above; never loaded by the page, and not in the released copy.
- `video.py` (0.15): a video from a pasted link (public addresses only, MP4 or WebM, 200 MB at most), kept in
  `<data>\studio\videos` (the last 5). `vendor/mediapipe`: the pose model and its script, served from `/studio/lib/`
  by a fixed list.
- `sound.py` (0.14): the game's sound sets and its three formats, and the player's own sound types; read only. Its
  Speex library is `vendor/libspeex-1.dll` (with `vendor/LICENSE-speex.txt`), loaded only after its hash matches.
- `web/scene.js`, `web/s3math.js` and `web/s3view.js`: loaded the first time Scene opens. Scene draws with its own
  WebGL 2 view and the same server routes as the Photo studio. One scene object holds everything; Undo and Redo keep
  only the parts a change touched (one Sim with their pose, the furniture list, the background), 200 steps.
- `musicvideo.py` and `web/musicvideo.js` (0.75): the music video maker. The page file loads the first time it's
  opened from Scene's Dance from a video and uses Scene's own copying and drawing (`StudioScene.kit`). Each music video is a
  folder in `<data>\studio\musicvideos` (the last 3): its song, the project as plain checked JSON, the scene it's made in
  (8.37, checked as a saved scene is, both ways), each part's movement, and the MP4 as it's written (the page sends pieces with the offset they go at, so a stopped write carries
  on). Its two person re-identification models are in `vendor/onnx` (`LICENSE-osnet.txt`), pinned by hash.
- `videoedit.py`, `web/videoedit.js` (with its parts in `web/videoedit/`, 8.37) and `web/videomake.js` (1.07): the
  video editor (Studio's Videos). Since 8.37 it opens before Scene, which loads quietly behind it (`S.quiet`). Each video is
  a folder in `<data>\studio\edits`: its plan as plain JSON checked against a fixed layout (`check_project`: clips,
  titles, sounds, joins, nothing else), a `media` folder of its clips' videos and pictures (named by random 16-digit
  codes, never by the player's words), each Scene clip's scene, and the finished MP4 as it's written. Clip videos and
  the finished file arrive in pieces with the offset they go at, as music videos do; media no plan names goes a day
  after it was last used, and a deleted video is moved to `removed\edits` (Undo puts it back). The media route
  answers byte ranges, so the preview can jump about in a long clip.
  - (8.45) A clip may have `speed` (0.25 to 4; `rateOf`, and `lenOf` is its length in the video), `vary` (`[[seconds into the media, volume]]`,
    a sound too) and `pair` (a second clip shown with it: `videoedit/effects.js`); `media_of` lists every file a plan uses. Beats are found by
    `musicvideo.js`'s `beatsOf` and kept only while the editor is open (`videoedit/beat.js`).
  - `videoedit.js` is the editor screen. Its `layout` (where each clip starts and how much it overlaps the one before)
    and `drawAt` (one frame of the whole video) are used by both the preview and the export, so what you see is what
    you get.
  - `videomake.js` draws Scene clips: Scene plays the timeline or what's playing as it always does, on a clock this
    file moves on a thirtieth of a second at a time, into a second view of the scene at 1920 x 1080, so no frame is
    dropped however slow the drawing. It also makes the finished video: every frame through `drawAt`, the clips'
    frames read in order with WebCodecs, the sound mixed in an `OfflineAudioContext`.
- `web/mp4write.js` (1.07): the MP4 boxes, the AAC sound description and the index, moved unchanged out of
  `musicvideo.js` for both makers (a page check compares its bytes with the old code's for fixed inputs).
- `dbpf_write.py` and `cc_check.py` (0.66): the package writer, its builders and the made folder, and the strict
  checker. See "Mods the tracker makes"; tests in `tests\test_ccwriter.py`.
- Tests: `tests\test_studio.py` (layout, files, routes, hostile requests) and `tests\test_studio_page.py` (its own
  page-test part, `studio\tests\page_checks_studio.js`). Both are skipped where this folder isn't present.

## Known issues

- Make for the game (stage 2): a made make-up item's picture in Create-a-Sim is the game's picture of the item it
  was made from (so a blue lipstick made from a pink one shows a pink swatch), or a plain face where the game's
  item had no picture of its own. On the Sim it's drawn in its new colour. A made eye colour's picture is always a
  plain face, as the game's own have none to take.
- Make for the game (stage 1): a hat hairstyle's hat band is drawn inside the hair's own picture, so it takes the hair's colour (paint over it to
  change it). Patterns and pictures follow the texture's layout, so they can break at the seams of a part's pieces,
  as Body Shop's do. The stand-in Sim is the same woman or man for every item.

- Standing a seated Sim up (Body pose: Standing, or Not on furniture) leaves them where they sat, inside the
  chair, where the game steps them out in front. Drag them clear before they dance or walk (1.06).
- Voices (0.84): the mood list comes from the event names and may put a few lines in the wrong mood; 1,478 of an
  adult's lines are under "Everything else". Pitch is not changed per Sim.
- Lots (0.83, 0.85): doors with two leaves, the grandfather clock and things the game animates only while used
  keep still, and a texture's turning or growing isn't drawn (1.05); lamps lit at Sunset and Night (1.05) take the
  game's lit pictures but don't light the room. A thing in another thing's slot whose slot node can't be named is
  left out (see 3.5 below). Custom fences and roofs (Downloads) are read
  as custom floors and wallpapers are (1.05), but only those, a custom lamp and the game's own were tried on a lot.
  Modular stairs and a few windows (windowtech) are listed as not drawn: their shapes aren't named after them.
  Things on the lot can't be recoloured or added to from the lot's own catalogue (Add furniture covers the game's pieces).
- Play in bed (0.38): the hands don't land where the game's clip sends them (its targets are 0.5-1.4 m from the
  shoulder in any frame tried, 1.05), so the arms reach out stiffly. Which frame the game keeps them in is asked of
  the research.
- Hot tubs (1.05; the sunken one December 2026): both of the game's, raised and sunken, as a hot tub's two styles, and a lot's own can be sat in
  too. The sunken tub's seats are at the water, level with the ground, and the soaks are made at the raised tub's height, so its stage has
  "sink" (-0.911 m, `sunken_tub`): `pieceUp` adds it as a Sim sits down, and `scene/tubs.js` takes it off again however they leave. The floor
  and the ground under it are left out by the 3D view, as the game leaves them ("holes" on the tub's stage, or on the lot's for its own
  tubs; `s3view.js`), so pictures and videos have the opening as well. On a slope (1592) only the basin's own part is
  left out: ground lower than the deck stays under it, and higher than its top over it. One moved or turned on a lot lies on the highest of the ground under it, with whoever's in it (2213, `bedTub`; nearest the height it had as the drag began, 2255, and again when its style, the setting, the lot's turn or the floor changes, all in that change's step of Undo, 2258, 2259), as it kept its
  height and the slope came up through the water. After 9.02 its deck's sides carry on down a metre (`_tub_sides`, 2265: a dark gap showed under it from downhill), a floor
  counts as under it only where the tub's middle is over it or within 0.3 m, one in a scene kept before heights were gets its height as the scene opens (`bedOpened`),
  Page Down lowers it to the ground it's on even below 0 (2275), and one dragged off a floor and back goes up on it again, in one drag or two (2276): it remembers the floor
  it was dropped off (`bedStart`) until it's back up there, or is raised or lowered, and only uses it on the lot it was dropped on. (2295) That's kept with its place, so Undo and Esc have it,
  but not in a saved scene: an older tracker refuses a place with anything new in it, so one dropped off upstairs and saved there stays down once the scene is opened again. One that was always on the ground stays on it under a balcony, a bridge
  or a house's upper floors, but not under a floor less than 1.5 m above it (2294: out of sight under a house on a raised base). Working out what's indoors from the walls was tried and taken out (2281, 2290, 2291: wrong on some lots, and slow). Two Sims in one (8.47): each half of the game's pair clips is made from its own
  corner seat, the second in the next corner round; `face3d.pair_frames` takes a (turn, x, y) for it.
- Furniture that moves with who's on it (December 2026, `server_parts/moving_pieces.py`, `web/scene/moving.js`): the game's own shapes in a piece's
  mesh, by the names its clips move them by. A seat's cushions go down under a Sim (`chairlivingindents`, one shape a place; two while someone lies
  along it) and spring in time as they bounce on it, and a hot tub's water ripples (`blend_waterripple`, `foamblendshapes`) and is the game's bubbling water with
  its foam while someone's in it (`BUBBLY`; the view's `used`, and a mesh's `when`). `shapeFollow` sits between Scene and any 3D view, so saved pictures and videos have them too.
  Of the game's 94 seats and tubs 65 have shapes. The rest keep still, as in the game: hard seats, and three whose shapes have a name none of the game's clips use
  (sofacomfy, chairlivingcomfy, loveseatsocialite). Beds aren't done: only a propped pillow moves on them, and by bones, not shapes.
- Music videos (0.75): the song's own video cuts are kept where they are; from 1.07 they can be cross-fades instead
  (`fadeAt`: half a second, each side held at its nearest frame outside its own shot, so a Sim stands still for up to
  a quarter of a second at each end of a fade). A
  question left unanswered leaves that performer out
  of that shot. A shot's line-up is one place per Sim (0.86), so dancers who cross each other within a shot keep
  their own copied travel but not the crossing itself. A Sim is drawn about 3% shorter than their performer (the copy's height reading runs a little low). People the people search misses (small, far away or turned away) can't be picked, about 1 in 6
  appearances on the songs measured.
- Copying (0.89): a sit shorter than 0.8 s (1.2 s until 28 Dec 2026) is still copied as a half stand. The beat
  (music videos, and from 1.05 Scene's own copies in the Sims' style) is found only where one stands out; a live
  recording with a crowd gets none, and its poses stay where the person paused.
- Dancing as a couple (1.00): the two Sims keep their own places and facing from the video, not the game's partner
  dance positions, so hands that hold in the game don't meet. Partner dancing unlike the game's (Lindy hop's swing)
  stays matched one by one.
- Babies (0.96, 1.04): a baby held to bounce, nuzzle or pat hangs from the carrier's hand grip as the game's slots
  hang it; carrying and Bounce in the air keep a height and distance measured on the game's clips. On
  their own, babies lie on the floor in the game's floor poses, or in a crib (1.04; in the game they're always held
  or in a crib). The toss, the tummy bite and holding two babies aren't in (see below), nor the sitting holds: in
  the Legacy game (11 Dec), Sit with a baby in arms put the baby down first, so no seated hold was seen to place. A teen uses the adults' holds (the game has no teen holds); its own bounce in the air
  (`t2b-soc-playwithbaby-standing-loopbounce`) differs from the adults' at a teen's size by 2-3 cm at the chest, and
  its baby's place can't be measured the way 0.96 measured the adults', so it isn't used. The game has no toddler
  expressions beyond six idle loops.
- Holding pets (0.97, 0.98): a held puppy's or kitten's place is measured from the clips, not read from the game
  (it hangs from a point on the Sim the clips don't name). A puppy or kitten can be picked up and put down (0.98). Adult dogs can't be held (the game
  has no such clips).
- Babies (8.47): playing with a baby and every seated hold hang from the carrier's left shoulder point (`BABY_HUNG`), found by trying every
  bone: there alone the tummy is at the carrier's mouth in the nibble and the baby overhead when lifted. Not read from the game's own slots.
- Our own dances (8.47, `studio/web/dances.js`): each beat is the whole body (hips, back, head, feet on ball or heel, hands with an elbow
  direction and a palm); planted feet are put down first and the hips lowered until both legs reach. `flow` beats are passed without stopping.
- Twisting legs (8.47, `s3math.js` bendWay, toesAfterKnee): a nearly straight limb's joint is a centimetre off its line, so which way it bent was
  chance, and a sway or a video's noise rolled the whole leg. The way the bone itself faces is kept there, and a copied foot turns out with
  its knee. On a ballet clip the knee and toes were 25 to 28 degrees apart half the time, now 5 to 9; the joints fit the video as closely.

- The bowl goes at the game's table height in front of the Sim, not on the table's own eating place, so at a table
  of another height it sits a little high or low. With no table near, only the spoon is drawn (0.93).
- Hands on furniture follow the game's points on the Sim's own body (0.93), with the fat and pregnant versions for
  those Sims (0.99). How the game mixes them while blending a body point in and out isn't known (Studio moves the
  point all the way, at the weights the game sets).

- A ghost's cause of death is chosen by hand: the game keeps it on the Sim's grave, which the tracker doesn't read.
- Look-at is ours: the game's own (cIKStrategyLookAt, Code.c:1922709) is a fixed per-bone share table whose values
  need reading from the running game (see 0.47).
- A Sim from a photo: a likeness in the game's own sliders, not a portrait (see 0.16); one photo a Sim (several
  photos of one person were measured in 0.69 and gained under 1%, so they aren't offered); glasses, facial hair and lipstick are suggested from it, but earrings, eyeshadow and blush
  aren't read. The closest hairstyle (0.48) goes by outline only and is
  looked for among adult styles; the closest clothes (0.50) by colour and how much of the arms and legs they
  cover, not pattern or cut. Elders are fitted on the adult head and drawn on the
  elder head (0.67). A photo Sim put in the game (0.73b) doesn't keep a fit or fat body shape, and the Sim Bin can
  show an older picture of them until the game draws them again. With no hairstyle chosen they go in with the one Studio
  shows them in. The photo is kept only when asked (0.49).
- Movement from a video: depth comes from one camera, so a limb pointing straight at it can still be placed a little
  short or on the wrong side (the capture helper is the fix). Someone half out of the picture at the edge is followed
  about half the time (0.35). A close-up from behind with the legs out of view isn't tested (no clip of one yet). A
  pose from a photo can put the hands a little high when the arms point at the
  camera. A video copied in an earlier visit plays beside the Sim only while the tracker still has it (the last
  five, and a file from this PC up to 60 MB). Fast spins can confuse which way the person faces.
- Checked in the Legacy game on 9 Dec (0.74): an elder stands stooped in Create-a-Sim, as Studio draws them. (On
  11 Dec the game showed elders upright in borrowed adult clips, so 1.04 took the added stoop off.) Create-a-Sim's face camera, zoomed fully out, puts the pupils 185 px
  apart at 1920 x 1080 against Studio's 190 at the opening distance; the face step opens about 20% closer than that.
  Since part 1 of faces and photo Sims, Studio opens at the game's opening distance and zooms out to its farthest. A Sim who is both fit
  and fat can't be made in normal play (a fat Sim loses the weight before getting fit), so that case stays untested.
  The photo dialog doesn't suggest a body shape (Body is chosen by hand). Create-a-Sim's toddler face camera sits
  lower than a toddler's head in the game's files, so Studio's toddler view is aimed at the head like the child's
  until a screenshot from the game shows where it really is.
- Game portrait view (part 1 of faces and photo Sims): boys and toddlers have no photo poses in Scene's Body pose
  menu (the game has them, `c-uipose-m01`..`08` and `p-uipose-`; the menu's list comes from the face code), and a
  child's portrait camera height isn't known yet, so a child's portrait framing can be up to 10 px off at 256 px.
  Which of the eight photo poses the game picks for a portrait isn't in its files: most are pose 6.
- Face templates into the game: Create-a-Sim's template list can't be added to, only replaced (gate b, 9 Dec: the
  game, its code and Mod The Sims agree), and the tracker never replaces the game's own. So the writer keeps
  refusing templates; photo Sims would go in as a saved Sim instead, once that's tested (gates c and e).
- The photo fit's own working pictures are mirror images (the Sim's left on the picture's left). The face sliders
  are symmetrical, so the fit isn't affected; from 0.72c the dialog's Sim picture, the likeness judge and the
  hairstyle match see the Sim the right way round, as a camera would.
- Sound: one sound per Sim, plus the scene's music (0.47); the game's voice clips are tied to a voice, age and sex
  since 0.84. Lip sync is checked by eye on
  one Sim, not against the game's own lip sync.

## For the owner

- **Try the test build** (close it first if it's open, then double-click Start Studio (test)). Worth a look:
  - **Scene:** posing any way round (click the body, drag the rings or use the sliders, pin a hand), the panel's tabs,
    Add… and the View, File and More menus;
  - **Mixing neighbourhoods:** Add a Sim from another neighbourhood, Their child for two Sims;
  - **Sound and video:** a game voice or your own sound with lip sync; Dance from a video, with the camera;
  - **Photo Sims and Try on:** A Sim from a photo; Try on an outfit or hairstyle;
  - **Settings and output:** a lot from Setting; Save picture, and Timeline with a video from Save picture.
- **What changed for you:** every version's notes are above; screenshots and checklists are in the session notes
  folder.
- **In-game checks** (gates G-b to G-i) are now run by Studio's builder on the Legacy test copy, as agreed on 6 Dec.
- **Still yours:** the SMPL body model sign-up when asked (for the most accurate motion capture).
