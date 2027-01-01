# Working on Sims 2 Tracker

The owner plays The Sims 2 and isn't a programmer: explain things in plain English, and ask before anything that
touches their real game or their own copy of the tracker.

## Safety

- Never write to game files. The only exceptions, each only when the owner clicks: Versions & Backups moving whole
  neighbourhood folders (`hoodversions.py`), and custom content put aside / put back in a Downloads folder
  (`modchanges.py`: game closed, a record of Downloads first, never deleting, a second yes for files in use).
  Where a game has no Downloads folder, the tracker may make one when the player says yes, and its Undo may take it
  away again, only while it's empty (owner approved, 28 Dec 2026).
  A third, also only on the owner's click: installing, updating or undoing TS2 Extender (`modinstall.py`): game
  closed, a confirmed list of exactly which files change, every replaced or set-aside file backed up first with a
  manifest and a journal (recovered at start), hashes checked after, Undo. It downloads only from the author's own
  GitHub release and refuses a file whose SHA-256 doesn't match GitHub's `digest`; never bundle or re-host the mod
  (it has no stated licence). Program Files needs Windows' own UAC prompt (`run_elevated`), never a workaround. The
  tracker bridge (`TS2Tracker.lua`, `bridge.py`) only reads in the game and writes only to its own `TS2Tracker`
  folder: never call the game's `Set…`/`Create…`/`Remove…` functions, `DataWriter` or `ExecuteCommand` from it
  (a test checks); on a lot it reads the Sims there for live data (`live.py`), and the tracker writes only its
  request file `TS2Tracker\want.txt` next to it. Test on copies of saves (a scratch folder with its own `--data` folder and a port outside
  8722-8799, the range the owner's own tracker can use), never the real `Neighborhoods` folder.
  Studio only (owner approved, 6 Dec 2026), each on the player's click, game closed, with Undo and never a default
  replacement: the player's music copied into the game's own Music folders, and Studio dances and poses saved as
  custom packages in `Downloads\Sims 2 Tracker made` (each kind only after its in-game test); photo Sims as saved Sims
  in the game's `SavedSims` folder (owner approved, 10 Dec 2026, after their in-game gates); and an item from a Mod
  The Sims page the player pastes, into `Downloads\Sims 2 Tracker downloads\<page title>` through the update route
  (`modchanges.install`: game closed, checked, recorded, Undo; owner approved 10 Dec 2026, tested on Legacy only).
  Shared made items (owner approved 12 Dec 2026): a made item from a friend's shared file, remade from this PC's own
  game files and saved only through `MadeFolder.save`, on the player's Put in the game (see "Mods the tracker makes").
  Lot maker (owner approved 13 Dec 2026, Phase 6: "the lot bin first"): a made lot into the game's `LotCatalog`
  folder as the lowest free `cx_<n>.package`, through `MadeFolder.save` (place "lotcatalog") on the player's click,
  game closed, checked against the game's lot template it was made from, never over a file, recorded, Undo; only
  after its in-game sitting (`LOTS_IN_GAME`). The player places it with the game's own tool; the tracker never writes
  a lot into a neighbourhood. Doors, windows and things on it (stage 4, `studio/lotthings.py`) are copies of records
  from the game's own shipped bin lots, read from the install and never written back, renumbered and placed by the
  copier only; the lot checker reads them on their own terms and refuses anything else; switched off on their own
  (`THINGS_IN_GAME`) until their sitting.
  Phase 6 (owner approved 13 Dec 2026): a made wall or floor has a new GUID of its own, a covering's catalogue GUID
  and never an object's, clash-checked against every covering and object GUID in the game and Downloads, recorded,
  and gone again with Undo (see "Mods the tracker makes").
  Phase 6 stage 5 (owner's narrow exception, r11): a made table (`studio/measured.py`) is a copy of one of the game's
  own tables, its BHAV, BCON, OBJf, SLOT, TTAs, GLOB and FWAV copied byte for byte from the base game's
  objects.package and never written or edited; only its OBJD's name, GUID and price (and its proxy GUID, which
  the game sets to the object's own), its catalogue text, its model list and its NREF name change (research r19). A
  game table whose code holds its own GUID or group is never copied. Saved only through `MadeFolder.save` into Downloads, recorded, Undo; switched off
  (`MEASURED_IN_GAME`, and OBJD held in `cc_check.AWAITING_GAME_TEST`) until its Legacy sitting.
  Phase 6 stage 6 (same exception): made decor from a photo is a copy of the game's Vase Collection sculpture made the
  same way, its mesh a shape from the player's photo (`studio/photoshape.py`) and its one material the game
  sculpture's wearing the photo. Its group holds a TTAB (its pie menu table), the first TTAB the tracker copies: byte
  for byte, never written or edited, like its BHAV and BCON. Same switch and hold.
- Never launch The Sims 2 without asking first. The one standing exception (owner, 6 Dec 2026): Studio's in-game
  tests may start, drive and then close the **Legacy** test copy (`Documents\EA Games\The Sims 2 Legacy`; game
  `C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection\EP9\TSBin\Sims2EP9.exe`), backing up
  that user folder once first. Never the Ultimate Collection copy, and never the owner's own saves.
- Network: the tracker contacts GitHub (its own update check; TS2 Extender's latest release and download, only when
  the owner opens its note or presses a button) and, only when the owner presses a custom content button, Mod The
  Sims' own domains (`ccsources.mts_host`). Studio only (owner approved, 6 Dec 2026): a video from a link the player
  pastes, only on their Get it button (`studio/video.py`: public addresses only, checked on the connection itself;
  MP4 or WebM; 200 MB at most, and at most 5 minutes to fetch, however long the video plays). Studio's Find online (Phase 4b, 2c; `studio/online.py`, on since 15 Dec
  2026, `ONLINE_ON` switches it off): Mod The Sims' Sims 2 listing pages and cover pictures, through `ccsources._get`, only on the player's
  click; robots.txt read first each time, 31 s between listing pages, 2 s between pictures, never `/search.php`;
  on Look in other places too, LeeFish's gallery listings, the Internet Archive's search API and Around the Sims 2's
  clothes lists, through `online.other_get` (those hosts only, https, the final address checked too), each after its
  robots.txt at 5, 2 and 3 s between requests; and its picture-matching model once, from the tracker's own GitHub release "models-1" (owner, 15 Dec 2026), kept only if
  its SHA-256 matches (`online.fetch_model`). Hair from a photo's hair maker (about 4 GB, `studio/hairkit.py`; owner approved
  30 Dec 2026), only on the player's click after its size is shown, from the tracker's own GitHub release "models-3", each file kept
  only if its size and SHA-256 match `studio/hair_kit.json` (`online.fetch_model`). It has its own Python, run only by the tracker and
  only on this PC: the photo never leaves it. The Lot maker's From a real building (Phase 6 stage 7): OpenStreetMap's
  public Overpass API (`osm_outline.fetch_area`: the position the player typed, 80 m round it, one request at a time,
  answers cached in `<data>/studio/osm`, a User-Agent naming only the app), only on their Find buildings; a map file
  they saved is read without the network. An address or postcode typed there instead of a position (owner chose
  "all as recommended", 21 Dec 2026, interface item 35) goes first to OpenStreetMap's own search, Nominatim
  (`osm_outline.find_place`: nominatim.openstreetmap.org only, https, the final address checked, one request at a
  time at least 1.5 s apart, answers cached in the same folder, the same User-Agent), on the same click. Tests
  never touch the network (stub `ccsources._get`, `modinstall._get`, `studio.video._open`, `osm_outline.fetch_area`,
  `osm_outline.find_place` or its `_open_search`,
  or give `online.Finder` a fetch and `online.fetch_model` an opener).
- The owner's own tracker runs from their Downloads folder and updates itself from GitHub releases: don't quit it.
  `dist\` is only the build output.
- The tests never touch real saves, the network or other windows: keep it that way (stub `os.startfile`,
  `webbrowser.open`, `server.show_in_explorer`; the phone view binds `127.0.0.1` in tests, so Windows never asks
  about its firewall).

## Mods the tracker makes

Studio's custom content follows these rules. The full reasons and sources are in `studio/README.md` under the same
heading.
- **One way to write.** Only `studio/dbpf_write.py` writes packages, and only through `MadeFolder.save`, each on the
  player's click.
- **Where it goes.** Only into `Downloads\Sims 2 Tracker made`, with the game closed (asked before and again just
  before renaming). Each file is written under its own temporary name, read back, checked, then renamed. It never
  replaces a file that's already there, and never touches another save's part file. A lock file in `<data>\made`
  keeps two copies of the tracker apart, and a Windows lock named after the game folder keeps apart two copies
  with different data folders (nothing is written into the game).
- **Record and Undo.** A manifest is kept in `<data>\made`.
  - A file is recorded as pending before it's renamed, so Undo can always find it.
  - The record before each change is kept as `manifest.json.bak`.
  - A damaged manifest stops saving and Undo; it's never written over.
  - Undo moves a file out of Downloads (never deletes it) and leaves a changed file alone.
  - Put it back (Tracker's changes) saves an undone file's kept copy again through `MadeFolder.save`, only if
    its hash still matches the record, checked as new by its own kind's rules (`server_parts/put_back.py`; 8.44: every
    kind and place). What a check needs of the game's is worked out again from its files, never kept with the copy.
    A kind switched off again stays out: `_made_switched_on` is asked, and a record's `uses` names the switches it was made with
    (`_lot_uses` for lots: a new lot switch goes in `LOT_SWITCHES` and there).
- **Checked twice.** `studio/cc_check.py` checks every package in memory before writing and again from the disk.
  Never skip it or loosen it to make something pass. For lots, made tables, hairstyles and face models it reads some records with the
  writer's own functions, so a fault there passes both checks: `tests/test_gamebytes.py` holds those records against the
  game's own files: lots, made tables, shapes, face models (CRES), mesh nodes and a hairstyle's copied models (skipped without the Legacy copy).
  A new record the writer and checker share goes in there too.
- **Layout.**
  - Header version 1.1; index version 7, type 2 (24-byte entries; "7.1" on the Mod The Sims wiki).
  - Uncompressed, so no DIR record. Dates and spare fields are 0.
  - Resources in key order with no gaps, the index last. The same input always gives the same bytes.
- **Group.** Everything goes in 0x1C050000 (Body Shop's and SimPE's custom group). The game never uses it, and the
  checker refuses if it ever does.
- **Saved Sims** (owner approved, 10 Dec 2026; full rules in `studio/README.md`). Photo Sims only, into the game's
  `SavedSims` folder, on the player's click with the game closed. (8.13, r74-r80) The Sim's own records (AGED, baked
  face, skin GZPS, catalogue entry, part lists) in a group of its own (`savedsim.own_group`), the face set (CRES,
  SHPE, GMND, GMDC, TXMT) at 0xFFFFFFFF with its names and links, as Body Shop writes it; never an own-group link
  inside a record (it crashed the game). AGED, the baked
  face 0xCCCEF852, the skin GZPS, GMND and CRES allowed there only, with strict checks first. The checker also covers
  SavedSims; names follow Body Shop's (see the README). Outfits, hair and skins are
  the game's own, never copied. Its in-game gates passed (10 Dec); built in Studio 0.73b.
  One face layer may be the tracker's own (8.06): a photo Sim's face details (`##0x<group>!s2t_...`), allowed by
  `check_saved_sim` only after the skin layer and only when its texture is in a file in
  `Downloads\Sims 2 Tracker made`; any other custom layer is still refused. A skin tone made in Studio (17 Dec
  2026, written only with `studio_server.MADE_TONE_IN_GAME` on, on since 18 Dec after its Legacy test): the AGED's skincolor, the skin
  part's and face material's tone may be its family, and the skin layer then must be its face texture in a file in
  `Downloads\Sims 2 Tracker made`; its bare-skin parts are linked, never copied. Other custom layers and Downloads tones:
  see Custom looks below.
- **Songs** (0.76): the player's own MP3 or WAV into a station's folder in the game's `Music` folder, through
  `MadeFolder.save_song` only, checked by `studio/gamemusic.check_song` before and after writing (MP3 or 16-bit WAV
  at 44.1 kHz, like the game's own), with the same record and Undo. Never into a folder the game didn't make.
- **Recolours** (0.77): the game's own hair and clothes with a new texture, through `studio/recolour.py` and
  `MadeFolder.save` only (record kind "recolour"). Each part keeps a catalogue entry (BINX and its 3IDR naming the
  game's STR# and collection 0x6C4F359D), checked strictly; a package never holds a collection. Bump maps stay the
  game's; never a default replacement. Full rules in `studio/README.md`. Make for the game (stage 1) paints them by
  a recipe (`studio/paint.py`, strict PNG layers) and may save DXT textures; a single colour still makes the 0.77
  bytes.
- **Furniture colours** (stage 1): the game's own pieces with a new texture, material and MMATs (record kind
  "furniture", `studio/furniture.py`), checked strictly against the game's own MMATs (`_mmat_links`, `mmat_instance`).
  Their in-game test passed on 12 Dec 2026 (placed, saved and reloaded; a placed piece goes back to the game's own
  colour after Undo), so Put in the game is on (`FURNITURE_IN_GAME`).
- **Make-up, brows and beards** (stage 2): the game's own texture overlays (XTOL: lipstick, blush, eyeshadow,
  eyeliner, eyebrows, facial hair, stubble) with a new texture and material (record kind "makeup",
  `studio/makeup.py`), checked strictly by `cc_check.check_xtol` against the game's own values per kind
  (`MAKEUP_KINDS`). Each gets a catalogue entry (BINX): Create-a-Sim lists made ones only through one. An item
  without its own borrows a same-kind or same-subtype item's (never one in the game's hidden collection), or gets
  one made from the collection whose text list names it, without its picture. Their in-game test passed on
  12 Dec 2026 (listed and drawn in Create-a-Sim), so Put in the game is on (`MAKEUP_IN_GAME`). Eye colours (record
  kind "eyes") passed their in-game test on 12 Dec 2026 (listed, drawn, inherited; brown after Undo) and the owner
  said yes to rule C the same day, so Put in the game is on (`EYES_IN_GAME`). Children inherit them, so their Undo
  first names the Sims who carry one and asks.
  Face details (a photo Sim's marks, age lines held to half the game's strength and shadow under the eyes, as
  one copy of the game's first blush, record kind "makeup") and glasses and jewellery colours (XMOL, record
  kind "accessories", `studio/accessories.py`) passed their Legacy copy tests on 16 Dec 2026 and are on in
  8.06 (`DETAILS_IN_GAME`, `AGE_LINES_IN_GAME`, `ACCESSORIES_IN_GAME`; XMOL out of
  `AWAITING_GAME_TEST`).
- **Hair from a photo** (record kind "hairstyle", `studio/madehair.py`; owner approved 30 Dec 2026): at each age a copy of one of the
  game's own hairstyles (CRES, GMND, SHPE and the Create-a-Sim entry renamed as `hairstyles.copies` does) with a mesh and pictures of
  the tracker's own, drawn and never copied from the game's artwork. Checked as every made hairstyle is, saved only through
  `MadeFolder.save`, recorded, Undo. Into the game while `PHOTO_HAIR_IN_GAME` is on (on since its Legacy sittings, 29 and 30 Dec
  2026).
- **Walls and floors** (Phase 6 extra): a covering's catalogue entry (0xCCA8E925, the game's own XML layout), its
  STR# (name, description, price), a material copied from the game's covering with the new texture's name, and a
  DXT1 texture at one of the game's sizes (walls 256 x 512 or 512 x 1,024, floors 256 to 1,024 square), through
  `studio/coverings.py` (record kind "covering"). `cc_check.check_covering` checks every key and value against the
  game's own, the four resources and nothing else, and that its GUID is new. A name whose texture or material
  number the game already uses steps to the next (`coverings.free_name`: the game numbers its own by the same
  24-bit hash). Switched on in 8.04 after Phase 6's Sitting 1 (`COVERINGS_IN_GAME`; COVER out of the checker's
  `AWAITING_GAME_TEST`).
- **Lots** (Phase 6 stage 2, `studio/lots.py`): an empty lot made from one of the game's own lot templates
  (`<pack>\\TSData\\Res\\LotTemplates`), every part of the template copied byte for byte (its SimAntics lot data and
  object records included, never changed), plus only what every bin lot has: a name and description in its lot
  definition (its flags kept: no "has a house" 0x02 on an empty lot, r14), the name list STR# 0xA46, the empty token
  list, 0xCD8B6498 and five plan pictures (`studio/jpegflat.py`). Group
  0xFFFFFFFF, as the game's lots. `cc_check.check_lot` refuses any other part, any changed part of the template's and
  any other change to the definition. Record kind "lot", place "lotcatalog". Put in the lot bin waits for Phase 6's
  first sitting (`LOTS_IN_GAME`).
- **A lot with a room** (Phase 6 stage 2b, `studio/lotwalls.py`): the same, plus one room of ordinary walls (type 1)
  and a floor, both named by a catalogue GUID the player's game has, on flat ground at least 2 tiles from the
  sides and back and 11 from the street edge (`lotwalls.safe_area`, r25). It rewrites only the template's tile arrays (grown to the ceiling level as the game's one-storey lots are),
  wall graphs 5, 6, 7, 0x16 and 0x18 (their level count too), wall layer 4, string maps 0xD and 0xE, the world
  record's top level (0x49FF7D76; the game takes the levels from it and never adds one on load, r15), and sets
  "has a house" 0x02; rooms are
  filled in by the writer, since the game never numbers them on load (r14 B5). `lotwalls.check_built` checks those
  records on their own terms. Its own switch, `ROOMS_IN_GAME`, after the sitting.
- **The builder** (Phase 6 stage 3, `lotwalls.built_lot`): the same records from the player's plan: any whole-tile
  walls on level 0, each side's covering its own, several rooms, and floor tiles with or without walls, all on flat
  ground in the same area. The page sends the plan as walls `[xa, ya, xb, yb, right, left]` and floors `[x, y, guid]`;
  the room of stage 2b is a plan of one rectangle (byte for byte the same records). Same switch.
- **Stairs** (8.44, `studio/lotthings.py`): the game's own straight staircase, copied whole like any thing from a shipped
  bin lot: nine parts, five on the ground floor and four upstairs, where the floor is left open over three tiles
  (`stair_spots`; the server drops those tiles, the plan keeps them). The checker reads it on its own terms
  (`_stairs_right`). Into the game while `STAIRS_IN_GAME` is on (on since its Legacy test, 22 Dec
  2026).
- **The newest lot version** (8.46, `studio/lotversion.py`): a made lot is brought up to version 216 only when something on it comes from a
  newer lot than its template: the object list's version and its last 4 zero bytes, and each live object's state record padded as the game
  pads it on reading (field 57 to 255 below 177); nothing else, the lot's value record included. A template with two records for one
  live object isn't raised. The checker undoes it on its own numbers and wants the template's own bytes back. Spiral and sweeping stairs
  (`studio/lotstairs.py`) come from those lots: a table of tiles for placing, and the checker's own from other shipped lots. Into the
  game while `NEWEST_THINGS_IN_GAME` is on (on since its Legacy test, 22 Dec 2026).
- **Foundations and porch steps** (8.45, `studio/lotfoundation.py`, `studio/lotsteps.py`): a foundation is a level of its own,
  as the game keeps it: the ground stays level 0, its top is level 1 at 0.75 m, the house stands on level 1 and an upstairs on
  2. The rooms rise, with any floor that touches them; the page keeps storeys (0 and 1) and the server turns them into
  levels (`_lot_build`'s `level_of`). Its sides are walls of type 23, the game's brick inside. Porch steps are the game's own
  deck steps, two flights of seven objects copied whole from a shipped bin lot, never made up; `lotfoundation.problem` and
  `lotsteps.strip` are the checker's own reading. A lot without a foundation is written byte for byte as before. Each step
  keeps its own height and its flight's number in its state record, and the times its scripts next run
  (`lotsteps._wakes_ok`): without them the steps look right and no Sim will climb them. Into the game while
  `FOUNDATIONS_IN_GAME` is on (on since its Legacy test, 22 Dec 2026).
- **Stairs built step by step** (8.47, `studio/lotflights.py`): the porch steps' way of building grown to a storey: one tile wide, twenty-two
  objects copied whole from a shipped bin lot's flight (sixteen steps, two landings, four openings), three styles with a rail each side. The
  storey above is open over the four tiles of steps. Put on last of all; `lotflights.strip` is the checker's own reading. On since its
  Legacy test (`BUILT_STAIRS_IN_GAME`, 22 Dec 2026).
- **A made lot's distance model** (8.44, `studio/lotmodel.py`): what the neighbourhood view shows, a GMDC, GMND, SHPE, CRES, TXMTs
  and TXTRs in the exact form the game writes for its own lots, in place of the template's flat one: the one exception to
  "refuses any other part". `lotmodel.strip` works the mesh out again from the lot's own walls, roofs and heights and wants
  the same bytes; pictures must be plain 128 x 128. No code. On since its sitting (`MODEL_IN_GAME`, 22 Dec 2026).
  A model with no roof piece isn't drawn at all, so rooms and terraces no roof covers get a flat one (`lotmodel._flat`).
  Its byte layout is unforgiving (one field out crashes the game as the lot is picked up in the bin): any change to it needs
  another sitting.
- **Custom looks on photo Sims** (8.44, the owner's yes on 22 Dec 2026 to OUTSTANDING item 25): with
  `cc_check.CUSTOM_LOOKS` on, a saved Sim may wear a face layer or skin tone from Downloads, only when that very
  texture (type, group and both IDs) is there. An overlay made for a hair colour or skin tone goes in only on a Sim who
  has it: the game takes any other off again as it loads the Sim. On since its Legacy test (22 Dec 2026).
  `CUSTOM_HAIR` is its own switch, on since its Legacy test (28 Dec 2026).
- **Which way round a lot is** (Phase 6 stage 3, from the game's own files): every lot template's street floors are
  its tiles x 0 to 9 across the whole of y, so a lot runs back from the street along its arrays' first axis, and a
  template named `WxD` is D tiles along the street and W back. The Lot maker's plan and bin picture are the lot from
  above with the street at the foot: plan tile (x, y) is the lot's (W - 1 - y, D - 1 - x). That's a mirror, so the
  page swaps each wall's two coverings as it sends the plan (`lotmaker.js` `toLot`, `lots.plan_picture`).
- **A wall's two sides** (checked on the game's own 169 shipped lots): a wall from node A to node B has its graph's
  first room on the (dy, -dx) side every time (29,451 walls), and its layer's first pattern faces that room (sidings,
  bricks and stucco face outdoors). Scene's `lot_wall_parts` had them the other way round from 0.86; fixed in Phase 6,
  and `test_lot_walls_drawn_on_their_own_sides` reads a `built_lot` room back to hold the two together.
- **Roofs** (Phase 6 stage 3b, research r16 Q3): `built_lot` also writes the ROOF record (0xAB9406AA), which every
  template has empty at version 1, as the game's roof tool does: version 3, a 44-byte row a roof (id, corner A, its
  level, corner B, its level, style, covering GUID, pitch 0.5, catalogue id), its corners on whole tiles at the ceiling
  level (1), A the low corner. Shapes: gable style 4 / id 3, hipped 5 / 4, tall gable 3 / 2 (`lotwalls.ROOF_SHAPES`).
  The game keeps one covering a lot (an XROF 0xACA8EA06 entry's GUID, 0 for its own); `check_built` refuses two. Up
  to 64 roofs. A lot without roofs keeps the template's record byte for byte. Every corner under a roof must be flat.
- **Later in 8.45** (22 Dec 2026, on since that day's second Legacy sitting): up to three storeys above the ground, each written as the
  first (`lotwalls.STOREYS`, `TALL_IN_GAME`); sheds (styles 1 and 2, high on corner B's side, their attic walls in `gable_ends`;
  `SHEDS_IN_GAME`), and mansards with a floor laid as their flat top (`MANSARDS_IN_GAME`); a lot's value in its SIMI record, only its totals and globals 48 and 49
  written and each copied thing's field 41 set to its catalogue price (`studio/lottotals.py`, checked by `lottotals.check`;
  `TOTALS_IN_GAME`); and walls and floors made in Make for the game, used by their GUID and packed in the lot's Sims2Pack only while
  their hash still matches the record (`MADE_COVERINGS_ON_LOTS`).
- **Upper storeys** (Phase 6 stage 3, r16 Q4): the first storey above the ground is level 1 without a foundation. The arrays grow by
  two levels (heights +3 and +6 m), the world record's top level is 2 and the graphs' level count 3. Upstairs walls are
  level-1 nodes in the same graphs, its rooms sit in maps 9/0xA/0xB at level index 1 with ids running on from the
  ground floor's (one numbering a lot), and array 0x14 stays 0xFF. A ground-floor lot is written byte for byte as
  before. The page sends a last 1 on an upstairs wall, floor or roof (8.45: 1 to 3; the server refuses anything else, booleans
  included) and lets upstairs go only over the ground floor's floors and room insides (load doesn't check support).
- **Kept lots and Scene sets** (Phase 6): the Lot maker keeps the lot being built in `<data>/studio/lotplans/<id>.json`
  (`LotPlans`; deleted ones in `studio/removed/lot_<id>.json`) and a scene can stand on one (`S.scene.lot.made`, drawn
  by the 3D view's route with a `where`). Both hold the request Check sends and are read through `_lot_ask`, so a
  damaged or hand-edited file is refused; neither writes to the game. A shared scene keeps its made lot.
- **Lots as Sims2Packs** (Phase 6 extra): `lots_sims2pack` writes only to the tracker's outgoing folder, but another
  player installs what it makes, so it's refused while Put in the lot bin is (`LOTS_IN_GAME`, and `ROOMS_IN_GAME`
  for a lot with walls or floors). It packs exactly the bytes Put would write, held to the same check
  and gate first.
- **Doors, windows and things** (Phase 6 stage 4, `studio/lotthings.py`, research r16 Q5, r18): copied whole from a
  shipped bin lot (`<pack>/TSData/Res/UserData/LotCatalog/cx_*.package`) into the made lot: each object's state
  record (XOBJ, or XMTO for a door's second part), its OBJT, an objt entry by GUID, an ObjM pair and slot, and its
  tiles in array 0xC. `offers` lists only objects whose thread runs only their own code and names only their own
  set (its frames and the object ids after them), not in a slot, one tile each, with a model: doors (two parts, data field 13 = 4), windows (one, 164) and one-tile things. The copy gets new ids
  after the lot's highest, new slots (0x0000FFFF; ObjM's table is indexed id - 1), the room from array 9, the height
  from array 1, and the direction's turn on its place and on a door part's offset; its data fields are padded to the
  lot's version (`VERSION_FIELDS`, never newer into older, `fits`). A door or window must have a wall on its tile's
  edge behind it (`WALL_EDGE`). `strip_things` is the checker's side: it reads each copied thing back, checks it
  against the rules above and the lot's own records, and hands the rest to `check_built` without them. Only base-game
  templates (version 171) take base-game lots' things so far; the sitting (S10) checks doors cut their walls.
- **The Lot maker's 3D view** (`/api/studio/lots/view`): the made lot's records read as Scene reads a placed lot's
  (`lot_floor_parts`, `lot_wall_parts`) on a flat lawn, drawn by S3View with a frame sized to the lot. S3View's tilt
  looks down for values below 0. Roofs (`lot_view_roofs`, `roof_faces`) are the Lot maker's own drawing of the ROOF
  rows (45 degrees, 0.4 m eaves, gable ends as plain wall), not the game's; the sitting compares them.
- **What the game finds by name or shape** (8.47, each learnt from a failed sitting): an object's mesh needs a bounding shape of its solid triangles
  (`dbpf_write.click_shape`), or nothing on it can be clicked; a fence's shape must be named `<model>_fence_shpe`, or it's never drawn on a
  lot; a ground paint needs a second picture `<texture>_detail`, the same with every point 221 of 255 solid (DXT3). The checkers want all three.
- **Pet coats, moving paintings, new shapes, roofs, fences, ground paints, furniture from sizes** (8.47): `studio/petcoats.py`,
  `movingpicture.py`, `reshape.py`, `outdoors.py`, `fences.py`, `madeshapes.py`, each with its own switch, all on since the 22 Dec 2026
  sittings. Furniture from sizes follows the made tables' narrow exception: the game's code files byte for byte, only names, GUIDs, price,
  model and mesh its own.
- **Paintings** (Phase 6 extra): furniture colours of the game's flat paintings (`furniture.PAINTINGS`, 28 models,
  each looked at with a photo in it), so every furniture rule applies. The photo is laid on as drawn (the recipe's
  `flat`, `studio/paint.py`), in the picture's own area of its texture and turned upright (`furniture.picture_box`).
- **Photo matching gets every new kind** (owner's end-of-work plan, phase 2): each new kind of item Make for the
  game (the asset editor) makes is offered to photo matching in the same change: photo Sims' menus, Find the closest
  and Check for closer matches. If it can't be, list it in `docs/PARKED.md` with the reason in that change. Today:
  hair and clothes recolours (Studio's wardrobe, `photo_hair_db`, `studio_outfits`), make-up, brows, beards and eye
  colours (the index's `overlays`, by family); furniture colours, paintings, walls and floors have nothing to match
  on a photo (PARKED).
- **Shared made items** (owner approved 12 Dec 2026; end-of-work plan, phase 4.3). A shared file
  (`studio/share.py`, `studio/sharing.py`) never carries package bytes: a made item travels as its recipe (what it
  was made from and how it was painted), which is checked as the maker checks its own (`sharing.check_recipe`). It
  goes into the game only when the friend presses Put in the game in Make for the game, never on opening the file:
  `studio_server.shared_into_game` makes it again from their own game files through `make_into_game`, so it gets
  the same rules as anything made here (game closed, `cc_check` twice, the record, Undo, Tracker's changes, and
  the kind's own in-game switch). If its names would clash with the game, Downloads or something already made, it's
  made under a new name, so its instances are new (up to `SHARED_TRIES`); if the very same file is already made,
  nothing is written. Items made before 7.92 have no recipe and can't be shared. The reader refuses anything outside
  its list of names and sizes; keep `tools/reader_fuzz.py`'s share cases green.
- **The deep check** (0.78): `studio/cc_deep.py` reads other people's packages for damage, for the tracker's
  Downloads check (`ccscan.deep`, on the player's click). It only reads. Its readers must give nothing on the game's
  own packages: run `py -B tools\deep_survey.py "<game folder>"` after any change to them.
- **Names and instances.** Scene-graph names are `##0x1c050000!s2t_<name>_<suffix>`. The instance is the CRC-24 of
  the name OR 0xFF000000, and the second instance is its CRC-32/MPEG-2, as `ccscan.name_key` works them out.
- **No replacements or clashes.** Never a default replacement, never a clash.
  - Each resource's type and instance (in any group) and the group itself are checked against the game's and
    Downloads' indexes (`World.from_install`) right before writing.
  - What the tracker saves is added to those indexes.
  - If the game or Downloads couldn't be read, nothing passes.
  - An object recolour must name an installed object GUID (game or Downloads), and the tracker never adds an object
    GUID of its own.
  - A made wall or floor has a new GUID of its own (owner, 13 Dec 2026): never one any covering or object in
    the game or Downloads has (`World.covering_guids`, `object_guids`), recorded, and gone with Undo.
  - So does a made table (Phase 6 stage 5, owner r11), an object GUID: never one any object or covering in the game
    or Downloads has, nor its game table's, and in an object group (0x7F...) of its own that neither the game nor
    Downloads uses; recorded, and gone with Undo.
- **No behaviour.** No BHAV or other code resources, and no scripts (a lot carries its template's own parts
  unchanged: see Lots). The one exception is a made table (Phase 6 stage 5, the owner's narrow exception in r11):
  `cc_check` lets an OBJD through only when the server has given its world the game's own files
  (`World.allow_objects`), and then `measured.check` reads the whole package on its own terms: every object file the
  game table's byte for byte (the OBJD apart from its name, GUID, proxy GUID and price; the catalogue text; the model list naming
  only the made model; the NREF its own name), the model, mesh node and shape the game's renamed, the mesh inside its tile with its top at
  the game's slot height, the two materials the game table's with one of the game's floor textures or a 256 by 256
  picture of its own; made decor (stage 6) the same, with its TTAB byte for byte too, its mesh a body and a ground
  shadow inside its tile and at most 2 m tall, and its one material wearing its own picture; anything else is
  refused. Only TXTR, TXMT, GMDC, SHPE, ANIM, GZPS, MMAT,
  XTOL, BINX, 3IDR, STR#, CTSS and a wall or floor's catalogue entry. GMND, CRES and face templates (0x8C93E35C) are checked strictly in the game's
  face-template layout; face templates aren't saved until their in-game test (FACE stays in `AWAITING_GAME_TEST`).
  A made hairstyle's GMND and CRES (copies of one of the game's adult hairstyles, names, links and mesh points apart;
  `studio/hairstyles.py`, record kind "hairstyle") are saved since 8.07, after Sitting B on the Legacy copy
  (`HAIRSTYLES_IN_GAME`). Copies of the style's other ages (`HAIRSTYLE_AGES_IN_GAME`) are on since 18 Dec,
  after their own Legacy copy test. LIFO waits for the in-game mesh study.
- **Content checks.**
  - Every link resolves, including its second instance.
  - Textures are power-of-two sides up to 1,024 with exact level sizes.
  - Meshes have full position, normal and texture-place data, corners in range, existing bones with one shape
    each, and weights adding up to 1, within 20,000 triangles.
  - Animations are checked to the last byte, because the game's loader checks nothing. They have no IK chains or
    events.
  - XML property values must be the kind their label says.
- **Tests.** Tests use temporary folders only. The fuzz suite in `tests\test_ccwriter.py` must stay green.

## Checks

- While working, run the test files for what you touched: `py -B -m unittest test_x` in `tests\` (the page test,
  `test_page`, takes about 55 s on its own, or 12-20 s for one of its four parts such as
  `test_page.PageTests.test_part_1`; run it when `index.html` or a file in `page/` changed).
- Don't run the whole suite separately before building: the build runs it (source checks, then every test in eight
  processes) and stops on any failure. Each group has 5 minutes. The page checks' four parts each start a group, and
  every other file, slowest first, joins the group with least so far, by the last build's times on this PC
  (`dist\test-times.json`; `took` in `tools\build_portable.py` only for a fresh clone). Measured 16 Dec 2026: the
  test step took 138 s; after balancing all eight groups by measured time and fixing two slow tests it takes 56 s
  (about 350 s of tests; the page test's parts, about 27 s each, are now the longest pieces).
- Tests never read the PC's real game: `helpers.hide_the_pcs_game` (every `TempCase`) hides the registry, Steam,
  Epic and Games-folder installs and the game's crash dumps, so a test finds only the made-up folders it names. In a
  build, `tools\testgroup.py` fails any test that opens or lists the real save folders, install or crash dumps (it
  doesn't see reads through `safefile.open_shared`). A class that uses the real game on purpose (and skips without
  it) says why in `REAL_GAME`. `wait_for` takes the check first (`wait_for(lambda: ..., what)`);
  `wait_for(self, ...)` ran a test inside itself for 100 s.
- Tests are refused changes to the PC's real game (27 Dec 2026): `tools\realgame.py` stops any write, rename, delete,
  copy, link or date change in the real saves, a game install or the crash dumps before it happens, whichever thread
  asks, `REAL_GAME` or not. It also stops starting a program in or with those folders, starting the game through
  Steam, and the Windows calls that change files or start programs which it knows by name (`WINDOWS`), asked for
  through `ctypes` (use Python's own). The attempt fails the test and the build. `tests\helpers.py` switches it on, so
  every test file imports `helpers`. It stops accidents, not every route, so a test must still stay away from the real
  game by itself. It can't see what another program does once it's running (another Python and the tracker's own reading
  processes included), a Windows call not on its list or asked for by number, a file opened with `CreateFileW`, or
  SQLite's `ATTACH` and `VACUUM INTO`. It doesn't look after Windows' own Downloads, the tracker's data folder or saves
  kept somewhere only a deep search finds, and the tools (`scratch_server`, `release_check` and the like) run without
  it. An install named in `S2T_TEST_GAME` is looked after too. `test_realgame` fails when a
  new file uses `CreateFileW`, `ATTACH` or `VACUUM INTO`: check what it's given before adding it to the list. A Windows call that has to be
  used needs a `sys.audit` line, as `hoodversions.recycle` has, and its name in `PATHS`. Never work round the guard.
- The shuffled run: `set S2T_SHUFFLE=<seed>` before a build (or `py -B tools\testgroup.py` by hand) shuffles which
  files share a group, the order of classes and the order of each class's tests. Run it after changing shared test
  set-up.
- Builds share the PC with every other project's tests. Several test runs at once on the C: drive have made groups
  stall for minutes in plain file writes: check nothing else is running tests (`Get-CimInstance Win32_Process`) before
  a full build or a release.
- After a change to the package readers (`dbpf.py`, `ccscan.read_package`, `cc.py`, `face3d._package_index`) or any
  reader of game files: `py -B tools\reader_regress.py run` with `--code` on the old code (`git archive`) and
  without, on a copy of a user folder and on the game folder, then `compare` (everything identical except the
  changes listed first); and `py -B tools\reader_fuzz.py <copy of a user folder>` (damaged copies through every
  reader). The readers follow the game's own loader (research G8; docs/TECHNICAL.md "How the game opens a package").
- To wait for something in a test, use `helpers.wait_for(test, what)`, not a sleep loop: it returns as soon as the
  thing happens and fails with a clear message after 20 s.
- To prove a change to the save reading, Today, Rotation, Legacy and challenges, family trees or the phone view
  changes only what it should: `py -B tools\app_regress.py record <out.json.gz> --saves <folder of save copies>
  [--owner-db <copy of a tracker.db>]` before (from the parent commit, in a scratch `git worktree`) and after, then
  `compare before after --expect tools\expected\<change>.txt`, with the expected differences written first. It
  reads every neighbourhood into a temporary data folder and draws every panel in an invisible Edge window with the
  clock stopped; about 95 s for 10 neighbourhoods, and two runs give identical records.
- To try a change by hand on real-looking data: `py tools\scratch_server.py <scratch folder> --copy-saves` (copies
  the saves once, then runs the tracker on the copy at http://127.0.0.1:8801/ with its own data folder, no update
  check). Delete the scratch folder afterwards. Never run any copy of the tracker on ports 8722-8799 (the
  launcher's range for the owner's tracker): use 8801 and up.

## Releasing (one release per request, or per item if the owner asks)

1. Raise `VERSION` in `server.py`; update `README.md` for anything a player would notice. Add the version to
   `WHATS_NEW` in `page/whats_new.js` (a file of its own, fetched when What's new opens, so it isn't in the page's text; newest first: a few plain words per change, plus tour steps for big ones; a page
   check fails without it), and give any new major feature a step in the right tour in `TOURS` (`page/tour_steps.js`; the page checks
   run every tour and fail if a step points at nothing), and a "how do I..." page in the player's guide (`HELP` in
   `page/help.js`, Studio's in `Studio.help` in `studio/web/shell.js`, in the buttons' own words; the page checks want
   each page a question). Anything slower than instant shows `progHtml` (a real
   percentage where the tracker can tell, via `App.progress` and `withProgress` for slow requests).
2. Commit as `git -c user.email=358524009+Albinoboy64@users.noreply.github.com -c user.name=Albinoboy64 commit`,
   the message ending with the `Co-Authored-By` line. Never put the owner's real email anywhere.
   Once `signing.PUBLIC_KEYS` lists a key, release.py also signs each release (`tools\signkey.py`; the secret half stays in the
   owner's Windows account and on the spare copy they keep: never print, copy, commit or send it, and never make a new one
   without their yes).
3. `py tools\release.py --bump` (or `--notes "What's new, in plain words."` for a version already raised by hand)
   sets this clone's commit name and email, brings in GitHub's newer commits (replaying this clone's own on top; a
   clash stops it with nothing changed), and with `--bump` raises VERSION by one, moves PARKED's waiting What's new
   lines into `WHATS_NEW` and commits. It also switches on `tools\hooks\pre-push` in the clone, which refuses a push to main
   unless the full build passed for that commit (`dist\last-good.json`; `S2T_PUSH_ANYWAY=1` for words only). It then builds and runs every test (a group slow after 5 minutes is reported;
   one stuck at 30 is stopped and tried once more on its own, and a pass on that retry is listed at the end; test
   files much slower than at the last build are named, times in `dist\test-times.json`), checks the zip, has Windows
   Defender scan it (a threat or an unreadable answer stops it), warns when it's within 10% of the updater's largest
   download, starts the built copy on the last release's data, and only then pushes. A test skipped for a reason not in
   `build_portable.SKIPS_ALLOWED` stops it too. It uploads the zip as a draft, checks
   GitHub's copy matches the zip built here, and then publishes it as a trial version (a GitHub pre-release: only trackers with Try new
   versions first are offered it). `py tools\release.py --everyone vX` gives it to everyone, only on the owner's own word. Last, `tools\release_check.py` downloads the
   published zip, starts it in a scratch folder on data the previous release made, checks it answers with the new
   version and closes it (port 8853); then the previous release's own updater installs the new one into its copy
   (`tools\update_drive.py`, from GitHub, as a player's Update button), which must take only the changed files when
   both have file lists (7.96 on), leave every program file and the launcher as in the new zip, and start on the same
   data as the new version. Updates replace only `app\` and the launcher: a new Python runtime or `Read me.txt`
   reaches players only through a fresh download. A failure before the push leaves nothing pushed; a failure after it leaves
   main pushed but nothing published; an after-release check is tried twice, and a release that is itself at fault goes back to a draft, so no tracker is offered it.
   The launcher is built only when its source in `tools\build_portable.py` changes: `py tools\build_portable.py --launcher`, then commit
   `tools\launcher` with it (`tests\test_launcher.py` runs it). `updater.OLDEST_PYTHON` must name the oldest Python the tests passed on
   (`py -3.14 tools\build_portable.py --tests-only`), since updates leave a copy's own Python alone.

Before each release (end-of-work plan, phase 4; release.py takes the PC's heavy run lock itself, so it waits while another full run or build holds it):
- **Health check:** `py -B tools\health_check.py <scratch folder> --out <this.json> --compare <last release's.json>`
  runs the Save, Downloads and stability checks on a scratch copy as a player sees them. Anything listed as new is
  either a real finding for What's new or a check that has started saying something it shouldn't: look at each.
- **Speed check:** `py -B tools\speed_check.py <scratch folder> --out <times.json>` times startup, the first
  neighbourhood, the Downloads check, 3D faces and Studio's first lot, on a new data folder ("cold") and again
  ("warm"). Use the same copy each time; anything more than 20% slower than the baseline below is looked into
  first. Run it twice if a number looks off (other work on the PC moves them).
- **Speed baseline** (13 Dec 2026, owner's PC; 7.91 and main at 58618bc the same). Single runs vary by up to 30%
  (other work on the PC), so take the middle of three before calling anything slower.
  - The Uber-Megahood (the main one is the scratch copy's only neighbourhood, N373: 979 Sims, 210 lots; the files
    are in `Desktop\Claude\downloads\uber-megahood`), no Downloads yet. Cold: startup 1.0 s, first
    neighbourhood 26 s, Downloads check 4.7 s, 3D faces 5.4 s, Studio's first lot 6.7 s. Warm: 1.0 s, 1.2 s, 0.6 s,
    1.5 s, 1.4 s.
  - A copy of the Legacy user folder (8 neighbourhoods, first E001, no Downloads). Cold: 1.0 s, 11.7 s, 4.3 s,
    7.3 s, 7.9 s. Warm: 1.0 s, 1.1 s, 0.6 s, 2.6 s, 2.2 s.
  - The megahood plus 1,858 test packages (1.5 GB of hair, clothes, make-up and furniture colours, made from the
    game's own files through Make for the game, each checked by cc_check; kept in
    `Desktop\Claude\downloads\test-cc-set`, copied into the scratch copy's `Downloads` in Hair, Clothes, Make-up and
    Objects folders), 15 Dec, main with the fix below. Cold: startup 1.2 s, first neighbourhood 21-32 s, Downloads
    check 7.2 s, 3D faces 6.9 s, Studio's first lot 6.5 s. Warm: 1.0 s, 1.1 s, 2.9 s, 1.5 s, 1.5 s. 7.91 and 7.92
    were the same within the spread. It found one slowdown: after phase 5.5's shared Downloads reading, warm 3D
    faces took 3.5 s, because the 3D index got its file paths spelled as whichever part read the folder first, so
    its kept copy looked out of date (fixed in `face3d.Install._cc_packages`; test in test_notices).
  - 20 Dec 2026 (Phase 7), 8.26 against the Phase 7 code on the same copies, the middle of three, both the same
    within 0.1 s everywhere. The megahood with the test set: cold 1.1-1.6 s, 2.8 s, 7.3 s, 5.8 s, 5.6 s; warm 1.0 s,
    1.1 s, 2.3 s, 1.5 s, 1.5 s. A Legacy user folder copy with 7 neighbourhoods and 11 Downloads files (5 of them
    TS2 Extender and fix hacks, 4 made hairstyles): cold 1.4 s, 1.8 s, 14.6 s, 4.5 s, 5.5 s; warm 1.0 s, 1.1 s,
    6.2 s, 1.3 s, 1.3 s. Its Downloads check was slow because of who-uses-what (`ccdeps.dependents`): it read all
    2,568 character files on every check, 5.7 s warm or cold, while the check itself takes 0.1 s. Since 8.28 each
    Sim's parts are kept in `data\ccdeps_parts.json`: warm 1.0-1.3 s (was 6.1 s), cold the same 13.9 s, the rest the
    same (the Legacy folder copied afresh on 20 Dec, two runs each).
  - Stress test, 20 Dec 2026 (Phase 7 item 10, the megahood): 16 threads for 3 minutes (3,559 requests, none
    failed, memory level at about 400 MB); 20,000 bad requests (no 500s, every other site and wrong host refused,
    memory level at 220 MB); Downloads ten times the test set (18,580 packages): the check in 19.7 s, then 8.6 s,
    peak 334 MB. A 2-hour soak (the game saving every 30-90 s, a page asking every few seconds, backups and checks):
    2,350 requests, 119 saves, 0 errors, handles level; memory 214 MB at a minute, 340 MB at two hours, rising more
    slowly each half hour. tracemalloc puts that on the 3D faces' texture cache (capped at `TEXTURE_BUDGET`, 192 MB)
    and meshes (one per name) filling as more Sims are drawn: capped, not a leak.

## Know-how

- The page's settings go through `store` (`page/basics.js`), never `localStorage` alone: `page/prefs.js` keeps them in the tracker's
  data as well (`uiprefs.py`).
- Open work lives in the repo: known problems in the README's **Known issues**, ideas and parked work in
  `docs/PARKED.md`. Update both in the same commit as the change that adds, fixes or parks something.

- How the save files are read (offsets, formats, what was checked in game) is in `docs/TECHNICAL.md` and in comments next to the code. Add new findings there.
- Windows paths in Python strings: use raw strings or `os.path.join`; the build refuses SyntaxWarnings and tab or
  control characters in source files.
- Output read from Windows programs (tar, 7-Zip, PowerShell) has `\r\n` line endings: normalise it, test the parser
  with the real program's output (not only hand-written samples), and fail closed when a line can't be understood.

- Studio's own window is the tracker's page again (`studioWin` in `page/basics.js`): it draws no table and leaves checks, badges, updates and
  notices to the tracker's window. New polling or start-up work in `page/` asks `studioWin` first (`tests/test_studio_window.py`).
- Every Studio tool with a list of Undo steps keeps `Studio.UNDO` of them (`studio/web/shell.js`); a painting is kept with
  `Studio.keepPicture`, only the squares that changed.

## File size (owner, 18 Dec 2026; the big files were split in 8.30-8.33)

- No source file grows past about 2,000 lines. A new feature goes in a file of its own where it fits:
  - the Studio server: a new file in `studio/server_parts/`, added to `SERVER_PARTS` in `studio/studio_server.py`
    (parts run in that order in one namespace, so a name defined in a part is used elsewhere without importing);
  - the tracker page: a new file in `page/`, with a line `<!-- include page/<name>.js -->` in `index.html` where
    it belongs (`pagefiles.py` puts the page together; the browser still gets one page and one script);
  - Scene: a new file in `studio/web/scene/`, with a line `// include scene/<name>.js` in `studio/web/scene.js`;
  - the Lot maker: a new file in `studio/web/lotmaker/`, with a line `// include lotmaker/<name>.js` in
    `studio/web/lotmaker.js` (parts share its closure);
  - the video editor: a new file in `studio/web/videoedit/`, with a line `// include videoedit/<name>.js` in
    `studio/web/videoedit.js`;
  - anything else: a new module, added to `APP_FILES` in `tools/build_portable.py` if the player's copy needs it.
    The build and `tests/test_shipped.py` stop on an import whose module isn't shipped (`tools/shipped_imports.py`).
- Anything that reads the page's or Scene's text (tests, tools, the phone view) reads it put together, through
  `pagefiles.page_text()`, never `index.html` or `scene.js` alone.
- `face3d.py` and `server.py` stay as they are (owner). The few others a little over (`db.py`, `studio/cc_check.py`,
  `studio/web/lotmaker.js` and some test files) aren't split now, but new work goes beside them, not into them.
- When a file does need splitting, move whole sections and change nothing else in the same commit, and prove it
  unchanged (the parts put back together are the old text, and the full build passes).

## Words (every new piece of text follows this)

- **Spelling:** UK English, except the game's own terms as the game writes them (*Family Bin*,
  *Unsavory Charlatans*, *Rewards catalog*, *Aspiration Reward Points*, Sim Shrink, Re-Nu-You, Kaching, Motherlode,
  sophomore). Write *neighbourhood* (the owner chose it, 3 Dec 2026); folder names on disk such as
  `Neighborhoods` and `Neighborhood Versions` stay as they are.
- **Case:** sentence case for buttons, labels, headings and menus.
- **One word for each thing:** Sim's page / household page · backup (a zip of a neighbourhood) · version (a playable
  copy) · data copies (the tracker's own daily copies) · old saves you kept · set aside (custom content moved out) ·
  Restore (backup) / Switch to (version) / Undo (CC and Extender) · game folder · townies · photos in the Album ·
  Timeline (the change list, a Sim's or household's own too; its Play sessions) · Tracker's changes (what the tracker did, with Undo) ·
  Graveyard · Careers & Iconic Sims · Portraits (the little pictures beside names; Faces is the 3D tool) · Settings (the tracker's only) · Live link (the tracker bridge).
- **Length:** tooltips of 12 words or fewer, and never the only place help lives. Hints are one sentence, with "More
  about this" for the rest.
- **Jargon:** "Reward points", "the Sim carrying the baby"; mesh and ID details go behind Details; folder codes only
  in tooltips; URLs become named links.
- **Tone:** calm and plain. No decorative emoji on headings, buttons, messages or What's new lines; keep only the
  ones that carry meaning: the heart and thumb of Looks, the crown (heir), trophy (challenge) and target (goal), all drawn as line icons, and ⚠ for a warning. No sparkles, party emoji,
  exclamation marks or "Show me".
- **Messages:** "Saved" / "Renamed". Errors read "Couldn't <do it>: <reason>. Try again." Messages at the bottom
  never carry the only copy of something important: errors stay until closed.
