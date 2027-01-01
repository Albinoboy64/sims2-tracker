# Sims 2 Tracker: technical details

How the save files are read, how the app is built and what was checked in the game. The player's guide is the
[README](../README.md).

- **From the source files:** double-click **Start Tracker.bat** (needs Python 3,
  standard library only). To build the portable app: `py tools\build_portable.py`
  (it keeps an existing `dist\Sims 2 Tracker\data` folder, and the zip never
  includes it). If `dist\_runtime` holds Python's official Windows embeddable zip
  (for example `python-3.15.3-embed-amd64.zip` from python.org), the app's private
  Python is made from it; otherwise from the Python installed on the PC, which must be the version
  `PYTHON` in `tools\build_portable.py` names. An update never replaces a copy's Python, so older copies keep theirs:
  `updater.OLDEST_PYTHON` is the oldest the app runs on (an update needing a newer one is refused with what to do), and
  `py -3.14 tools\build_portable.py --tests-only` runs every test with an older one.
  A build that skipped tests for a reason not in `SKIPS_ALLOWED` (no Edge, no game, no `lupa` on any of the PC's Pythons for the Live link's
  Lua) still makes the app, says at its end that it's only for trying, and isn't noted as passed, so neither a push to main nor a release can
  follow it. So a release needs the Legacy Collection, 7-Zip, Edge and `lupa` on this PC. `lupa` lives in Python 3.14's own packages (2.8 on
  26 December 2026; there was none for 3.15). If it goes missing (`py -3.14 -c "import lupa"` says so), `py -3.14 -m pip install lupa` puts it
  back, about a megabyte from pypi.org: ask the owner first, as for any download. Until then there is no release, and a push only with
  `S2T_PUSH_ANYWAY=1`, on the owner's word. Every build switches on `tools\hooks\pre-push`; when only `.md` files have changed since the last build that passed, the hook
  runs their two test files instead of asking for another build.
  `py -B tools\old_code_check.py` runs new and changed tests against the code from before their commit: a test of a fault ought to fail
  there. Run it after mending faults. A test that only calls the fix's own helper can't tell whether the fix is joined up, so
  `tests\test_wired.py` goes through the button or the reading instead.
  The launcher is built only when its source changes (`--launcher`, kept in `tools\launcher`), so it's the same program from one release to the next. The build runs the tests in `tests\` first and stops if any
  fail (it first checks the source files, then runs the tests in eight processes at once, about a minute, and says what was skipped and why; a process still running after 5 minutes is reported as slow, not failed; only one still running after 30 minutes, set by `S2T_TEST_LIMIT`, counts as stuck, prints where it was and is stopped with any Edge windows it opened. Builds and releases take the PC's shared heavy run lock (`tools\heavylock.py`), so they wait while another project's full run or build holds it); run them yourself with `py -m unittest discover -s tests`. `py tools\release.py --bump` (or `--notes "..."`) releases the committed version: it first brings in GitHub's newer commits (stopping on a clash), with `--bump` raises the version and moves the waiting What's new lines in, then builds and tests (a stuck test group is tried once more), checks the zip, starts the built copy on the last release's data, pushes, uploads it as a draft, checks GitHub's copy matches, publishes it, and finally starts the published copy on the previous version's data to check it answers (`tools\release_check.py`). They use
  temporary fake neighbourhoods, never real saves. `tests\test_page.py` also
  checks the page itself: it opens it in an invisible Microsoft Edge window with a
  made-up neighbourhood, and `tests\page_checks.js` clicks every button, panel and
  tab, tries the keyboard shortcuts and search, checks that names from a save are
  shown as text and never run, and checks the page's small helpers (skipped if Edge
  isn't installed).
- The page is served at http://127.0.0.1:8722 (or the next free port, if another
  program already uses that one) and only answers requests from its own page on
  this computer. Each tracker says which data folder it belongs to (`home` in
  `/api/ping`), so Sims 2 Tracker.exe only ever opens its own folder's tracker,
  never another copy of the tracker that happens to have the port. The window
  opens on a small "Starting Sims 2 Tracker..." page on disk, which moves on
  once the launcher marks the tracker ready in `data\starting-port.js` (Edge 158
  and later won't let that page read the tracker's answers itself). Opening the
  tracker's page from there is the one request allowed from outside its own page.
- Files: `server.py` (web page and save watcher), `phone.py` and `phone.html`
  (the phone view: a separate, read-only server on port 8780 or the next free one,
  answering only home-network addresses, asked for by IP, with its key in the
  path; the tests keep it on 127.0.0.1), `db.py` (the tracker's
  database), `sims2data.py` (reads Sims, families, relationships, wants,
  portraits, family trees, turn-ons, genes, badges and hidden skills from the save), `dbpf.py`
  (reads `.package` files), `health.py` (health check), `savebackup.py`
  (neighbourhood backups), `build_tables.py` (career and want names, pay and hours
  from the installed game), `updater.py`, `xlsx.py` (Excel export) and
  `hoodversions.py` (neighbourhood versions: the only code that changes the game's
  Neighborhoods folder, by moving whole neighbourhood folders when you ask), `modchanges.py` (the only code that changes a Downloads folder: custom content put aside, put back or cleared when you click), `ccdeps.py` (who uses each custom content file),
  `discovery.py` (finds the game's installs and save folders), `cc.py` (custom content a neighbourhood's Sims use),
  `ccscan.py` (the full custom content checker for a Downloads folder), `hoodmap.py`
  (the neighbourhood map: land, water, roads, trees and lots read from the save, and who lived where), `safefile.py`
  (safe writes of the tracker's own files, and tidying up after a crash), `face3d.py` (the
  3D faces in Faces and Babies, read from the game's own 3D files) and `index.html`
  (the page). Since 8.31-8.32 the page's styles and script are in `page/`, one file per area
  (`tracker.css`, `table.js`, `faces.js` and so on): `index.html` has a line such as
  `<!-- include page/table.js -->` where each was, and `pagefiles.py` puts the page back together when
  it's served, so the browser gets the same single page, with one script, as before.
- How the map is read (worked out on three saves and the game's 13 neighbourhood
  templates, every one read to its last byte): the land is resource `0xABCB5DA4`
  (water level, terrain type, then 129 × 129 heights 10 units apart; since 7.17
  the map takes its size from this record, up to 1025 points, for neighbourhoods
  other tools made bigger); trees,
  decorations, road tiles (124 bytes each) and bridges (165 bytes) are sections of
  `0xABD0DC63`; each lot record (`0x0BF999E7`, SimPE's LTXT layout) gives a corner
  in 10-unit tiles and the side its road is on, which places 299 of 306 lots beside
  their road. The map is the file's x axis reversed, as the game's camera shows it.
  Houses from above come from each lot's imposter (the mesh and textures in
  `Lots\<code>_Lot<n>.package` the game shows from far away): its ground and roof
  parts, drawn from straight above. Its coordinates are lot tiles, less a 10-tile
  strip on the street side the lot's rotation gives; roofs have no texture
  coordinates of their own and use the ground's. Mirrored onto the map (checked
  against the game's photos of the lots).
  A foundation (22 Dec 2026, the 28 shipped lots with one; exact on all 2,119 raised tiles and 794 edge walls of the 14 whose
  edges are all straight): a level of its own. Level 0 is the ground, level 1 its top (0.75 m up at the raised tiles' corners
  and one corner round them, 3 m elsewhere), the house on level 1, upstairs on 2. Edge walls are type 23 on level 0, pattern
  "foundationbrick" inside; the space under it is a room. Every raised tile has a floor on level 1 and none on level 0. Array
  0x14 is 0 there and 0xFFFFFFFF elsewhere. Porch steps are flights one tile wide of seven objects (a top, two steps, an end,
  a landing each end, an opening), listed as a group in ObjM 2 and chained by data fields 80 (next down) and 81 (next up);
  templates keep dead flights' groups there, so new ids start past every number those name. A state record's f32 at 94 is a
  step's height on the lot (0 for landings and openings; 242 of 242 match the object's own) and its i32 at 98 the flight's
  number in ObjM 2 (374 of 374). In ObjM's table a flight's entries are 3 << 16 | the tick its script next runs, the top and
  end 4 later than the rest. With another lot's height and number the steps draw but no Sim routes over them; with 0xFFFF
  ("never") the game restarts their scripts on load.
  How the game writes an imposter (22 Dec 2026, 343 lots): it draws one only when something is built on the lot, never for
  playing or saving. Its names are `<any text>!imposter_gmdc` and so on, the IDs worked out from the part after the "!", so
  every lot's are the same. Walls: a rectangle for each side of each straight run a storey, facing out from that side, its
  picture 8 pixels a tile and a metre on 128 x 128 pages (`walls_0` up). Ground and light map from above at 2 pixels a tile;
  corners every 10 tiles, from the lot definition's heights. `studio/lotmodel.py` writes the same form.
- Game stability (`stability.py`, read only): the game writes `Logs\<PC name>-config-log.txt` each time it starts.
  On the Ultimate Collection and the discs it holds Graphics Rules Maker's block and a "Texture memory" line; the
  Legacy Collection writes neither and prints the card as `<<NOT FOUND IN DATABASE!>>`, which is harmless there
  because its Graphics Rules.sgr no longer looks cards up. The rules work out `$textureMemory * 1024 * 1024` in
  32 bits, so a setting of 4096 MB or more wraps round (12010 becomes 3818; 4096 and 8192 become 0), and the
  Ultimate Collection's rules fall back to 32 MB when a card isn't known. A crash report
  (`Sims2Exception yyyy.mm.dd hh.mm.ss.txt`) gives the error code, the memory in use, the neighbourhood and lot,
  the program part it stopped in and every part loaded. The 4 GB flag is bit 0x0020 of the program's header.
  Pink soup comes from objects stored above 2 GB once the game can use 4 GB (TS2MemCapRemover's findings, April
  2026); TS2 Extender fixes it from 0.8.0. Which files arrived before a crash comes from their creation dates. The
  page reads it all through `/api/stability`, never while the game runs (it shows what it read before), and
  each crash report is read once.
  The Legacy Collection writes no crash report. Its program starts Crashpad (`crashpad_handler.exe` next to it),
  which keeps a minidump of each crash in `%TEMP%\TS2Legacy\reports\<id>.dmp`; the folder name is next to
  "crashpad_handler.exe" in Sims2EP9.exe. The tracker reads only a few parts of each dump (Microsoft's
  `minidumpapiset.h` layout): the exception (code and address), the list of loaded program parts (so the address
  becomes "Sims2EP9.exe+0x56798e"), the process start time from MiscInfo (how long it ran) and the memory map
  (address space in use below 4 GB). Dumps from another copy of the game are left out.
  Memory in use while playing is the same figure taken from the running game: Windows' `VirtualQueryEx` walks the
  game's address space below 4 GB (read only; about 5 ms, nothing is read from the game's memory itself). The
  block 64-bit Windows reserves above 2 GB in a program without the 4 GB flag isn't counted; with it left out the
  figure matched Windows' own for a 32-bit program on this PC (331 MB).
  Since phase 3.2 the tracker also looks every 30 seconds while the game runs and keeps the highest figure of the
  session for each game (a new session replaces it). Game stability shows it as **Last session**, and Make for the
  game, a Mod The Sims install or update, putting files back from the archive and TS2 Extender warn when it came
  within 10% of the limit, with what usually helps: Material Detail at Medium in the game's Options (the research
  found textures are the biggest use of memory, and Medium loads each at half its width and height), or fewer
  large custom textures. No session recorded, no warning.
  **One gate into the game and the breaking-point gauge (phase 4c, research r9):** every route into the game (Make
  for the game, shared items, saved Sims, Mod The Sims installs and updates, putting a file back from the mod archive)
  goes through `gamegate.py`. It reads each package by seeking: every texture's header, every mesh's unpacked size and
  the parts listed as compressed. Textures the tracker writes must have power-of-two sides, every smaller size and be
  DXT1 or DXT5 (or 32-bit where the player chose full colour), and no compressed part may unpack to 16 MB or more
  (the game refuses it): `MadeFolder.save` refuses anything else. Since 8.28 the same holds for each texture
  **Make smaller** changes (`texshrink`): it comes out a power of two with every smaller size, in DXT1 or DXT5 (a DXT3
  or 32-bit texture becomes DXT5, a 24-bit one DXT1, made again from the size it's shrunk to), and the server checks
  the copy against these rules before it goes in. The gauge is the last session's measured peak plus
  what's added, against 4,096 MB (with the program's large-address flag) or 2,048 MB: textures by their format
  (DXT1 half a byte a pixel, DXT3/DXT5 one, 32-bit and 24-bit four, a third more for the smaller sizes), each
  distinct texture and mesh once however many copies, and 28 bytes for each part in Downloads. Material Detail only
  drops the largest sizes of power-of-two textures over 32 by 32 that have smaller sizes (Medium one, Low two), as
  the game's loader does; odd-sized textures or ones without smaller sizes keep full size. The Downloads check and
  Game stability add what arrived since the measured session. Material Detail comes from `optionMaterialDetail` in
  the user folder's `Config\userProps.xml` (1 Low, 2 Medium, 3 High, as the game's `Graphics Rules.sgr` names them;
  research r9b); a file without the line counts as High, and an unreadable one as High with a note. The crash
  explanation also lists what the tracker changed by any route in the day before a crash (Tracker's changes's
  records), not only new files in Downloads.
  **A check before you play (phase 4c):** a session that ends without a crash report (or, on the Legacy Collection,
  a crash dump written after it started, looked for 30 seconds after the game closes) is kept as the last good one.
  When the game starts, the packages written to Downloads since that session started go through the gate; if one
  can't be read, would be refused in part, or takes the game near its limit, the page says so while the game loads.
  **Find the troublemaker (phase 4c):** `halves.py` keeps the count per game folder in the tracker's settings; each
  round is a change set (`modchanges.put_aside`, then Undo before the next), so one Undo always puts everything back.
  A round's set is never asked about after play ("It works" would empty its half) and can't be confirmed. If the
  last suspect was never set aside in a round where the problem went away, one more round sets it aside alone.
  Object error logs (`Logs\ObjectError_*.txt`; the program holds `ObjectError_%s_t%d.txt`) are written only with
  testingcheats on. `objecterrors.py` reads them (layout at its top, from 11 real logs) and tells the same error at the same step once. Each
  step names its tree and where that's from: `global` is group 0x7FD46CD0, any other name is 0x7F000000 with the name's CRC-24, which was right
  for every tree the logs name that the game has. The steps are looked up in the behaviours the last Downloads check kept
  (`ccscan_cache-<n>.json`), and in the game's kept index (`game_index.bin`, never made for this) to tell a step the game doesn't have itself.
  The tree's version in the log is the signed 32-bit value at 0x48 of its BHAV.
- How the custom content checker works: it reads each package's index, and the
  parts it needs (behaviour resources in shared groups, OBJD IDs, materials,
  textures, property sets, 3IDR lists and the links at the start of each 3D
  file). Names become resource IDs the game's way: instance = CRC-24 (OpenPGP) of
  the lower-case name OR 0xFF000000, second instance = CRC-32/MPEG-2 (checked on
  custom content from ModTheSims), so materials can be followed to textures and
  recolours to meshes. Shapes (`SHPE`) name a material for each of their parts
  (read to the last byte on all 22,186 of the game's own shapes, versions 6 to 8).
  The game's own files list a few links to nothing (and makes some materials,
  like lot walls and roofs, as it runs), so a missing texture or material is only
  "worth a look"; a missing mesh is a problem. Only an item with the same type,
  group and instance as one of the game's replaces it (a recolour's texture in its
  creator's own group doesn't, whatever its instance; checked on mods from
  ModTheSims). Who uses a file (`ccdeps.py`): a Sim's character file lists the
  parts it wears (3IDR, by group and instance); a lot's object table (`objt`)
  lists each kind of object the lot has loaded, ID, name, ID, so a custom object
  found there is on that lot now or was before. Changes to Downloads
  (`modchanges.py`) are the only place the tracker writes there: each change set
  keeps its record of Downloads and the put-aside files under
  `data\Custom Content Changes`, writes each step down before doing it (so a
  crash halfway is finished at the next start), and copies and checks a file
  before the original goes when it moves between drives. Sources and updates
  (`ccsources.py`): links are kept in `data\Custom Content Sources.json`; a Mod
  The Sims download link is `getfile.php?file=<number>&v=<upload time>`, so a
  newer upload time or a new file on a page is an update; only Mod The Sims'
  own domains (modthesims.info, and modthesims2.com, its file server) are ever
  contacted, and archives are checked so nothing unpacks outside its folder.
  The Mod Archive and backups (`modarchive.py`) are in `data\Custom Content
  Archive` (each mod once, by its SHA-256) and `data\Custom Content Backups`
  (a `list.json` per backup, and a `files.zip` if you chose the files).
- How the save is read: the age countdown is person data 91 (SDSC 0xC2), a signed
  number of days left in the stage. The game takes 1 off at 6 pm each Sim day while
  ageing is on and the household is played, and changes the Sim once it's below 0
  and they're awake (an elder dies), so each stage lasts its length plus 1 day; each
  new stage starts it at the stage's length (person data 156, SDSC 0x144: baby 2,
  toddler 3, child 7, teen 14, adult 28, elder 10-19 plus an aspiration bonus). A
  birthday cake works from 0. Before December 2026 the tracker read 0x144 as the days
  left, so its countdowns never went down: in 82 saves of the owner's game it held
  only stage lengths, while 0xC2 reads 1 for Olive Specter and 0 for Johnny Smith,
  premade Sims near the end of their stage (research note `rules_g1_g4_g5.md`, from
  the game's Age controller). Checked in the game (Legacy, 11 Dec 2026): after one Sim
  day 0xC2 went 28 → 27 (adult), 26 → 25 (elder) and 2 → 1 (baby) while 0x144 stayed;
  after the third 6 pm the baby read −1 and stayed a baby while asleep, grew up the next
  afternoon as a toddler with 3 of 3, and was at 2 after the next 6 pm. A second check
  (Ottomas, 11 Dec 2026): newborn twins started at 2 of 2 and were at 0 two 6 pms later;
  the game's notice "Tommy will grow up in just one day at 6 pm" came with Tommy at 0,
  and he grew into a child with 7 of 7. When a Sim dies the game also empties their
  partner and household in the same save. Aspiration reward points are stored divided by 10 at
  SDSC 0x14E. The aspiration meter is person data 160 (SDSC 0x14C, −100 to 100, the slot the Live link reads),
  named by the game's "Aspiration - Get Level" (platinum from 75, gold from 50, then 25, 0 and −50; research note G2).
  Permanent platinum is value 0x2 of person data 84 (SDSC 0xB4): "CT - Handle Feedback - Lifetime Want" (BHAV 0x11A7,
  group 0x7F739728) sets flag 2 there with the constant 0x119[35] = 2, and the game's flag set counts from 1
  (`1 << (flag - 1)` in its expression code), so not 0x4, which only the 4 vampires hold (with 0x8); read from the
  Legacy objects.package on 12 Dec 2026, not yet seen in a save. Person data 92 (SDSC 0xC4) is the days in earlier
  stages, set by the game's "Sub - Set Days in Previous Ages" (BHAV 0x1036) to the earlier stages' bar lengths (a
  toddler 2, child 5, teen 12, adult 26, elder 54); with the bar less the countdown
  that gives the whole age in Sim days, as the game's own age bar says it (23 Dec 2026, Legacy: an elder with 14 days
  left "Is 54 days old", 55 the day after; the extra day each stage really lasts isn't counted, as 8.52 and earlier did).
  Before that the game shows only the days left: the Ottomas on 23 Dec said 20 and 21 to elder, 7 to adult, 5 to teen and 3 to
  child, each the countdown read here, and Dora "Is 60 days old". In the Legacy copies 1,874 of 2,364 Sims who age by days hold the
  game's sum; the rest (0 for many premade Sims, −100 to −190 for Strangetown's) show no age.
  Lifetime happiness (Free Time and later) is at 0x1BC (person data 216, 0 to
  30,000), the Aspiration Benefit Points it has unlocked at 0x1BE (the most reached, never
  lowered) and those spent at 0x1C0; the steps (2,000, 4,000, 6,000, 9,000, then every 3,000,
  giving 2, 3, 4 … 9, 11, 13 and 16 points) come from the game's own LongTermAspiration
  script. Checked on every save copy of both games (11 Dec 2026, 3,822 Sims): all within
  0-30,000, none holding fewer points than their happiness gives, and 903 of the 1,031
  Legacy Sims with any holding exactly one of the script's own starting values for their age.
  Checked in the Legacy game on 12 Dec 2026 (Desiderata Valley's Aspirs, 2,136 to 20,875): the game's
  Lifetime Aspiration Meter showed the same Aspiration Benefit Points (2, 5, 7 and 8) and the band each
  value falls in (the game's own names: Lifetime Loser from 0, then Depressing Dud, Shoddy Schlub,
  Amateur Aspirant, Diligent Dynamo and Amazing Achiever every 5,000, Perfect Paragon at 30,000).
  The game keeps wants and fears through a save but swaps some when a lot loads (there, every one
  of the grandfather's wants and one or two of the others'); every want and fear it kept showed
  the same points as the save. Each want and fear entry stores the points
  it pays when it comes true (after its value, then the University influence, then a flag
  byte), so a want tree's own score is already in it; turn-ons and turn-offs are bit flags at 0x178/0x17A and 0x17C/0x17E
  (bits 0–13 follow the game's own list, later ones are 2 places on); genes come
  from each Sim's DNA record (hair 1 black, 2 brown, 3 blond, 4 red; key 6 the
  skin tone shown, key 2 the two "skin range" genes, 1 light to 4 dark);
  talent badges are inventory tokens at 333/666/1000 for bronze/silver/gold.
  Each was checked in game on test Sims. Skill offsets were matched against the
  game's career requirements; personality order against zodiac signs.
- Babies genetics (`ts2gen\`), decoded from the game's program
  (Sims2EP9.exe) and checked against a real birth: parent 1 is the Sim carrying
  the baby. Each parent passes one of their two genes, 50/50. Hair (gene 1) and
  eyes (gene 3, eye overlays of subtype 3): the colour with the lower "genetic"
  value in the catalog shows (hair: black and brown 1, blond and red 2, grey 0;
  eyes: dark brown, dark blue and alien 1, light blue, green and grey 2); equal
  values, or a colour the catalog hasn't got, are a coin toss, and a value of 0
  beats everything. The catalog is read from the install and Downloads (hair
  tones 0x8C1580B5, skin tones 0x4C158081, overlays 0x2C1FD8A1), so custom
  colours follow their own values. Skin: the tone shown (gene 6) is any catalog
  tone between the tones picked from the two parents' shown tones; gene 2 (the
  "skin range") is passed on as it is. Face parts: each of nose, brow, mouth,
  eyes, jaw and ears comes whole from one parent (cheekbones go with the eyes,
  cheeks with the mouth), 50/50, except 67% from parent 2 when only parent 2's
  gene 5 lists that part as dominant. Person data 0xA5 (SDSC 0x156) set means a
  Sim passes on no genes (only the Unsavory Charlatans have it): with exactly
  one such parent, the other fills both places and the baby is the opposite sex
  to them. Boy or girl comes from separate dice. Twins: 11%, none in a household
  of more than 6, 50% with the Family "more twins" perk.
- The 3D children are made from each parent's stored face shapes (resource
  0xCCCEF852 in their character file: every age, both sexes) with the game's
  face rules (FaceInfo, 0x46414345) and region masks (the alpha of the CASFace
  meshes, found through Skins.package's property sets): the same float32 steps
  as the game, so a real baby's baby, toddler and child faces come out bit for
  bit (teen and older differ by at most one float step). The masks' weights are
  alpha / 255 in the Legacy Collection's program and alpha × (1/255) in the
  Ultimate Collection's; the tracker reads which from the program's code, or its
  layout when the code is packed. The face rig is kept in `face_rig.json` in the
  data folder (about a second to make), with which game install it was made from,
  so a PC with two installs keeps the one that plays the saves. A Sim's face at any age and sex is
  built the game's way (decompile, checked on the saves): template weights times
  each stage's own template head minus its plain head (the 42 hairneck points
  left out), plus each slider's value times that age's scale on its side times
  the slider's one delta (adult female head minus its mesh, laid on every head
  by texture place). Fitting a Sim's adult face this way predicts their other
  nine stored faces within 0.1 mm for 9 in 10 Sims made in Create-a-Sim. A Sim
  without stored shapes gets their other ages this way. First-Born Syndrome: the game seeds its
  genetics dice from the clock only when it starts, so the first genetics event
  of each session repeats; Legacy Collection patches up to Patch Notes #8 (April
  2025) don't change that. `gamemods.py` lists the file names in the `TSBin`
  folder next to Sims2EP9.exe: `TS2Extender.ini` or an `.asi` with "extender" in
  its name means TS2 Extender, `Sims2RPC.exe` means Sims2RPC. A loader DLL alone
  (dsound.dll) doesn't count. `modinstall.py` installs TS2 Extender: GitHub's
  API names the latest release and each zip's SHA-256 (`digest`); the zip for
  the Legacy Collection (`.LC.zip`: `TS2Extender.asi`, `wininet.dll`) or the
  Ultimate Collection (`.UC.zip`: `TS2ExtenderUC.asi`, `dsound.dll`; not offered
  for the EA app's Ultimate Collection, `gamemods.NO_EXTENDER`: with 1.0.0 its
  Sims2EP9.exe cleared its logs and quit before making its window, with no crash
  report, until Undo put the files back) is checked,
  unpacked (only `TSBin`, `TSData`, `Documents`), then `TSBin`/`TSData` go in the
  folder holding the real Sims2EP9.exe (Legacy `EP9`, Ultimate `Fun with
  Pets\SP9`) and `Documents` into the game's save folder. Backups go to
  `data\Game Mod Backups\<time>\` with a manifest of SHA-256s before and after.
  The installed version comes from the tracker's own record, the .asi's version
  resource, or the bridge; never a guess. TS2 Extender runs every `.lua` in the
  save folder's `Lua` folder; the bridge writes `TS2Tracker\live.json`,
  `session.jsonl` and `notes.jsonl` there, and the tracker reads them with size
  limits and strict JSON. Live data (bridge 2, `live.py`): the game's own Lua
  (not TS2 Extender's) has read functions, and on a lot, 5 s after it loads,
  the bridge uses only these: `nWorld.GetObjectsOnTile` over every tile (2,000
  objects a scan; the next scan goes on from that row, as a big lot has more) to find
  the Sims (objects for which `GetPersonData(id, 31)` gives a neighbour id, kept
  until the game stops answering for them, as busy Sims drop off the tiles),
  then every 5 s `GetPersonData` (55 values), `GetPersonMotive` (0-15),
  `GetNeighborRelationship` (index 0 daily, 1 flags, 2 lifetime, as in the save's
  relationship records) and `GetSimulatorGlobal`. The labels are the game's own
  Lua tables (`PersonData`, `MotiveIndex`, `SimulatorGlobal`, `RelFlags`):
  person data index N is the save's value at 0x0C + 2N, so the save reader's
  decoders are reused. Checked in game (2026-12-02, Pleasantview's Goths): the
  needs panel matched, the clock, household (global 9) and lot (global 10)
  matched the save, and a full read took about 1 ms. Asking the game anything
  while it starts closed it in a test, so the bridge waits for a lot; and
  leaving a lot (the game paused, global 19 "mode" 3) closed it in another, so
  bridge 3 asks about Sims and objects only while global 17 (paused) and 19
  are both 0, and otherwise reads just those two until play goes on (live
  data pauses with the game). It never
  calls a `Set…` function (a test checks), writes only in its own folder, and
  reads `want.txt` there, which the tracker writes: the lot Sims' other ties to
  follow. `live.json` is ignored once it's 30 s old. Bridge 3 (challenges)
  also writes `events.jsonl`: a Sim Shrink arriving (person data 155, the NPC
  type, is 32 for the Shrink, whose object name is "NPC - Unique - Therapist -
  AspirationFailure"; one line per arrival, a Sim the game stops answering for
  and answers again within 10 minutes isn't a new one) and a Sim's aspiration
  (46) changing between two reads from one real aspiration to another at Teen
  or older (age 58: 0x10 teen, 0x13 adult, 0x33 elder, 0x40 young adult), plus
  a `lot_ready` line in `session.jsonl` with the household and lot once the
  Sims are found. A reload is a lot visit of a minute or more with no save of
  that household's lot between `lot_ready` and the next lot, neighbourhood or
  game start (the lot file's time, up to 2 minutes after). Bridge 4 (7.30)
  looks over the lot for Sims a slice at a time, one slice a frame: at most 256
  tiles and about 2 ms each, where bridge 3 asked about every tile (up to
  128 x 128) in a single frame every 30 seconds. `live.json` then also has the
  last pass's time (`scan.pass`: in all and its longest slice, in ms) and the
  longest frame since the last write (`frame_max`). The game's Lua is 5.0, which
  refuses a whole script if any function uses more than 32 upvalues (5.1 allows
  60): bridges 4 and 5 had 34 in one function and never loaded, with no message
  (found in game on 3 December 2026). Bridge 6 (7.32) is the same with that
  function split, and `tests/test_live.py` counts every function's upvalues.
  Bridge 7 (7.33) reads the Sims and their relationships the same way, as one
  job over several frames: about 600 questions to the game a frame and about
  2 ms, where bridge 6 asked up to 8,400 in one frame on a full lot (40 Sims x 73
  values, then up to 1,560 pairs x 4). A pair whose daily relationship gets no
  answer isn't asked for the other three. A small lot is still read in one frame;
  `live.json` is written once the job is done and says how it went (`job`:
  frames, longest frame's share in ms, pairs tried). A pause or leaving the lot
  drops a half-done job, and it starts again when play goes on.
  Bridge 8 (7.43): an object that didn't answer as a Sim was never asked again
  that visit, so Sims asked while the lot was still settling could stay missing
  (two of the Smiths, for hours, in game on 5 December 2026). While a neighbour
  id from the `keep` line isn't found, every object is asked again at the next
  pass: after each of the first 10 passes of a visit, then every 10th (about
  every 5 minutes), so a Sim away at work doesn't mean asking every object every
  30 seconds. A household Sim that doesn't answer is kept for 3 live jobs in a
  row before it's dropped, since a busy Sim isn't always on a tile to be found
  again. `live.json`'s `scan` says how often (`again`) and who's missing
  (`missing`).
  Bridge 9 (7.45): a Sim busy with something isn't on any tile, so bridge 8 found
  them only once they finished (in game, 5 December 2026). Each pass now starts
  with `GlobalObjManager:getPersonIds()`, the game's own list of the people on the
  lot, which its scripts call all the time (restaurants, businesses, finding the
  nearest Sim; seen in `ObjectScripts.package`). Each id is checked the same way
  as one found on a tile. If the list is missing, fails or isn't a table, that
  visit uses only the tiles; `scan.listed` is how many it gave at the last pass
  (`false` if not used).
  Bridge 10 (7.46): while the game is paused, in build mode or leaving the lot,
  nothing is asked, so live.json used to go quiet and the tracker took the lot as
  left after 30 seconds. The last reading is now written again every 5 seconds,
  with the clock's paused (17) and mode (19) values just read. The tracker reads
  `local BRIDGE = N` from the script in the game's Lua folder and compares it with
  the `bridge` in live.json: a lower running number means the game needs a restart.
  Bridge 11 (7.47, from the audit): the last reading isn't written again while
  leaving the lot (mode 3) or when the game gives no answer, so the tracker stops
  showing a lot that's gone; and a person on the game's list is asked again even if
  an earlier answer failed while the lot was loading.
  Bridge 12 (7.50): simulator global 3 ("Selected Person ID", an object id: it held
  Tank's in the probe on 2 December 2026) is added to the clock, and person data 80
  ("ci: Current Interaction Object ID") and 166 ("Interaction Autonomous") to each
  Sim; the object's name (`GetObjectName`) goes in `act`. Three more questions a
  Sim, so a full lot's reading takes a frame or two longer, within the same budget.
  Bridge 13 (7.51): simulator globals 13 and 14 ("Budget Mod 10000", "Budget Div
  10000") give the played household's money (7,225 for the Grunts in the probe, as
  their save says). With Seasons, the game's `WeatherInfo` read functions
  (`getSeason`, `getPrecipitationType`, `getPrecipitationIntensity`,
  `getTemperature`, found in `ObjectScripts.package`) are asked once a reading with
  the lot number, and their answers sent by name from the game's own tables
  (`Seasons`, `PrecipitationType`...). The game's own "Season - Current Season - Get"
  style functions aren't called: they set values in the calling action.
  Bridge 14 (7.52, from the audit): while paused or building, the held reading also
  takes globals 3, 13 and 14 just read (the selected Sim and the money), and the
  temperature isn't asked any more. Each WeatherInfo function is asked with the lot
  number first, then as a method; if the game's functions are methods that ignore
  a wrong first value, the first answer could be wrong, which only the game can show.
  Bridge 15 (7.53): readings every 2 seconds (was 5; the tracker used to hold it to
  5 or more) and a pass over the lot every 10 (was 30), with the same limits per
  frame (about 2 ms and 600 questions); a pass over the Grunts' lot took about 1 ms
  in all in the game. The bridge already slowed itself when a frame's share went past
  4 ms; it now speeds back up a second at a time once the share is under 1 ms. A
  household Sim that doesn't answer is kept for 6 readings (was 3), still about 12
  seconds or more. Also in the clock: free will (30), the utility bills (38, 39),
  ageing (42), the lot's value (46, 47) and its objects' value (48, 49).
  Bridge 16 (7.54): a slight stutter in game with bridge 15 (about 3 ms of a frame
  per reading, every 2 s, and a 272 ms frame once). Now each Sim is 9 person data
  values (31, 46, 58, 63, 155, 156, 160, 80, 166) and 9 motives instead of 57 and
  16, no relationships at all (the tracker sends no pairs), 1 ms a frame (was 2) and
  300 questions (was 600), a reading every 3 s that can speed up to 2. Globals 30,
  38, 39, 42 and 46-49 and the weather are read every 30 s. live.json is written
  only when its clock, Sims or weather change, or every 10 s; the write's time is
  kept (`job.write_ms`) and over 8 ms slows the readings. `scan.listed_err` says why
  `GlobalObjManager:getPersonIds()` gave nothing (in game on 5 December it did); it's
  also tried as a plain call.
  Bridge 17 (7.54, safety and custom content review): an event line is queued and
  written in a frame of its own between passes and readings (rewriting events.jsonl
  mid-slice was a one-frame stutter), and the logs are trimmed at 100 KB (was 200).
  A pass over the lot runs every 30 s once the whole household has been found (every
  10 while someone is missing); readings slow down when the game's own frames go
  past 100 ms (a single frame of a second or more, loading or saving, doesn't count);
  and the list of objects that aren't Sims starts again past 5,000. Measured in a
  pretend game: about 0.1 MB kept on an ordinary lot, 1.5 MB with 15,000 objects
  before the cap, and 12-20 KB a second of short-lived memory: nothing next to the
  game's 4 GB. The Downloads folder plays no part.
  Bridge 18 (7.56, audit): the weather is asked the way the game's own scripts ask
  it, read from ObjectScripts.package (the `getSeason` script: `Neighborhood.new()`,
  its `isValidLot(lot)`, then `w = WeatherInfo.new(lot)` and `w:getSeason()`, and the
  same for `getPrecipitationType` and `getPrecipitationIntensity`); the bridge asked
  `WeatherInfo.getSeason(lot)` directly before, and the owner's live.json never had
  any weather. `GlobalObjManager:getPersonIds()` is called the way those scripts call
  it, and no longer also without its object. Paused and mode are read every frame;
  once mode 3 (leaving the lot) has been seen, nothing about Sims or objects is asked until the next lot or neighbourhood
  loads, or paused and mode have read 0 for 5 seconds (a cancelled leave). Readings
  slow down to every 15 s at most (was 32, past the tracker's 30 s for a lot left),
  want.txt can't ask for slower, and the tracker waits a minute for live.json from
  Live link 18 before taking the lot as left. want.txt has a `family` line, and its `keep`
  list is used only while simulator global 9 is that household; the tracker now
  writes want.txt from its own background check every 10 s while the game runs, so it
  stays right with no tracker page on screen. An event still queued when a lot or the
  neighbourhood loads is written first, not lost; the frame callback runs inside
  pcall; and the count of objects that aren't Sims no longer creeps up through the
  game's own list.
  Checked in the game on 5 December 2026 (Legacy Collection, the Contenders' lot in
  Belladonna Cove, left without saving): Live link 18 starts, the weather came through
  (Summer, no rain, as on screen), the money in globals 13 and 14 matched the game's
  §83,947 and followed `kaching` to §84,947 within seconds (so it is live, not only
  the saved amount), the longest frame was 14 ms, and leaving the lot wrote "hood" at
  once. Bills (§125, §5) and the lot and objects' value (§4,800 and §55,933) weren't
  compared with anything in the game yet.
  The tracker side: a live.json or log line nested very deeply is skipped (it made
  Live, Game mods and challenges fail), a line dated more than 10 minutes ahead is
  ignored (one dated 2099 held back every later event), more than 50 notes in one
  second are taken once, and adding the Live link won't replace a different
  TS2Tracker.lua already in the Lua folder.
  Bridge 19 (December 2026, Part 6 of the 3D plan) also reads person data 91, the age
  countdown: bridges 16 to 18 read only 156, the stage's full length, so Live's ages and
  Sim days since the save stood still. With an older bridge the tracker ignores its age
  reading and Live asks for the update.
  Bridge 21 (17 Dec 2026, research r64) also reads, every 30 seconds, an Open for Business
  lot's takings (`nBusiness.LotHasBusiness(lot)`, then `BusinessInfo.new(lot)`'s
  `getTotals`, `getRank` and `getCurrentPnLData`) and each pet's learned commands
  (`NeighborDataTable.new(nid)`, table 3, only when `hasTable(3)`). It calls none of
  their set, add, remove, spend, refund or new-table functions, and never
  `GenericNeighborDataTable`, which makes a missing table and would change the save. On since 8.11, after a
  sitting on the Legacy copy.
  Bridge 22 (18 Dec 2026, research r73): quitting the game from a lot left a crash dump (Sims2EP9.exe+0x56798e, the
  game's `GetSimulatorGlobal` reading a simulator already gone). The bridge asked for paused and mode every frame;
  now it asks once a second while the game is paused or not in live mode, and nothing at all for 30 seconds after
  the game shows it's leaving the lot (mode 3), or until the next lot or neighbourhood loads.
  Bridge 23 (18 Dec 2026, research r75: all 30 of the game's Lua functions that read the simulation get it the same
  unchecked way, so none can ask whether the game is still running): after a frame over a second (the save before a
  quit) nothing is asked for 2 seconds; a cancelled leave is checked every 2 seconds rather than every second; and
  while held, at most once a second, `last.txt` keeps the time, frame length, paused, mode and leaving (no game call
  of its own), which the next game start or load writes into `session.jsonl` as a `last_held` line, so a crash on
  quitting shows what the game was doing in its last second. Play going on empties it.
  Bridge 5 (7.31) reads a
  `keep` line in `want.txt`: the neighbour ids of the household being played
  (simulator global 9), which on a lot already holding 40 Sims take the place of
  another Sim. The tracker also uses the `lot_ready` lines when it counts plays:
  a household whose lot was saved while only another household was played there
  isn't counted, and a household played on a lot that isn't its own is. Checked in game
  (2026-12-02): no read function gives the household's money while playing
  (`GetLastSavedFunds` with guessed arguments closed the game, and no simulator
  global 0-63 moved with `kaching`), so the bridge never calls a money
  function. (On 5 December 2026 globals 13 and 14 did follow `kaching` with Live link 18:
  the 2 December probe likely read them before the cheat took effect.)
- The 3D viewer copies how the game draws a head: the lights of the light rig
  its saved portraits use (see below), lit per point the fixed-function way
  (colour = min(2 x texture x min(0.4 x lights, 1), 1), no shine: the
  materials' specular settings are unused there), each hair group drawn by its
  own material (blended groups without writing depth; alpha tests at 127, 110
  or 90 only where the material turns one on), the hair meshes' own normals,
  the heads' real sizes for each age, and the face's layers (skin, eyes,
  stubble, beard, make-up, brows) at the game's full 512-pixel size. Face
  normals follow the game's rule, checked bit for bit against the faces it
  stored for a born child and both parents (2026-12-02): the average of the
  unit normals of the triangles round each point, except points the rig's
  "normals" mask touches, which keep the plain head's own. Face meshes carry no
  normal moves for expressions, so an expression moves only the points. A
  Sim's stored face for their current age is the game's own and is drawn as
  is; faces stored for ages already past are stale (some even have the other
  sex's point order). Checked on every Sim in both games' saves (2026-12-02):
  every stored current face has the drawn head's triangles and the game's
  normals rule, every hair's most detailed mesh is drawn whole, and every child
  the game made from two parents rebuilds to within 0.06 mm. Maxis's own Sims
  that the game hasn't saved again keep their life-stage records (AGED) as XML
  text, not binary (317 in the Legacy Collection's saves); their sex, skin and
  outfits are read from that form too. Two of them store a young-adult face
  shape with points at exactly 0, 0, 0; those points are drawn where the plain
  head has them.
- Necks and shoulders: a Sim's character file has one record per life stage
  (AGED) whose outfit lists are keyed category << 16 | part (part 4 top, 8
  whole outfit; category 1 everyday, 8 swimwear, 16 pyjamas, 32 formal, 512
  athletic, 4096 outerwear), each pointing into the file's part list, whose
  entries are the catalog's own parts. A part leads to its mesh (cut off below
  the chest) and its texture, which is see-through where skin shows; under it
  goes the game's bare-skin body texture for the age and skin tone (for example
  `ambodynaked-nude-s3`), so the neck matches the face. The ring at the bottom of
  the face mesh (the loop of open edges through its lowest point; the mouth and
  eyes are separate loops and keep their shape) is kept where the game has it,
  so it meets the outfit's neck with no gap. Textures are sent at the game's own
  full size: 512 pixels for faces and hair, 1024 for outfits and body skin.
  Parents are drawn with the face mesh the game saved for them (the fit to the
  game's templates and sliders, which the children are mixed from, is within
  2 mm for most of the face but can be a few centimetres off for some Sims). The child's outfits come from the parts Create-a-Sim offers for
  that age and kind (no parts flagged hidden from Create-a-Sim, no costumes or
  uniforms, no university-only clothes for adults). Fat, pregnant and fit Sims are
  drawn from the save's Body Flags (person data offset 0xAE: 0x1 fat, 0x2 pregnant
  and showing, 0x4 half way, 0x8 not yet showing, 0x10 fit; checked on the saves
  against the fatness value at 0xB0): the outfit's own `fattop`/`fatbot` and
  `pregtop`/`pregbot` shapes, the maternity outfit kept in the Sim's character file
  (kind 256), and the game's `nudesoft`/`nudecut` bare skins, at the Sim's own age
  only (Studio 0.72). Teens' skeleton is the adult's stretched by 0.94 along each
  joint, as the game builds it, and adult clips on teens scale as the game's do (the hips'
  height, and the hands' height and forward reach; the feet and the travel across the floor
  stay as they are). A fat or pregnant body is lit by the outfit's own normal changes
  for those shapes. A normal moved by several bones keeps its own length (8.58): their average is shorter where a
  joint bends, and drew elbows and knees darker. Outfits are made in the T pose (arms straight out); the tracker lowers
  the arms straight down by the sides (fitted to the game's saved portraits:
  better than 78 degrees for 30 of 48 Sims, worse for 5), elbows slightly bent, moving each point of the outfit
  by the game's own bone weights (up to 4 bones a point) about the skeleton's
  shoulder and elbow joints. The skeleton has the same 65 bones at every age
  (left arm bones 10-23, right 25-38), worked out from each mesh's bind pose.
- Speed: the first time, the game's 3D files are read by up to 8 helper processes
  at Windows' idle priority (2 while The Sims 2 runs; one core if helpers can't
  start), so it takes seconds; similar faces for a whole neighbourhood use helpers
  too. Helpers are only started when there's memory to spare: each needs about
  60 MB (measured peaks 29-56 MB), and 1 GB of memory is always left free (2 GB
  while the game runs), so a small or busy PC simply uses fewer or none; the game only ever gets processor time they
  don't. Textures are sent as the game stores them (DXT blocks) and unpacked in
  the page, and each face's fit to the game's templates and sliders reuses one
  solved matrix, so a new child takes about half a second. Hairstyles are drawn
  as the game's materials say: the solid base (no blending) solid, the strands
  blended by their own transparency.
- Custom content in the 3D faces: the game folder's Downloads folder (and its
  subfolders) is read too, in the game's own load order, so custom content
  replaces the game's parts as it does in the game. Each package's findings are
  kept in `face3d_packages.json` by its size and time, so only new or changed
  packages are read again (tested with 5,122 custom content packages, 4.7 GB:
  6 seconds the first time with helpers, 21 on one core; about a second after
  that). Custom content names drop the "##0x1c050000!" group prefix (as the game
  does), its shapes and materials are also found by type and instance (its own
  references often give no group), meshes over 65,535 points use 32-bit indices,
  textures far bigger than the game's (over 24 MB) are left out, and a damaged
  package, part or texture is skipped. Parents wear their own hairstyle and
  outfit as saved. Checked with real Mod The Sims downloads (Nouk's long wavy
  hair, the 4 o'clock hair mesh, the Outback shirt in all recolours and ages,
  Mina's custom and default skins), which showed how custom content differs
  from the game's own files: recolours often all name their texture the same
  ("top~stdMatBaseTextureName") and are told apart by the group in front of the
  name, so textures are looked up by group first; a shape's geometry node can
  point at a mesh with another name (the node's own link is followed); an
  outfit can have several materials, one per mesh group ("top", "top2"), each
  drawn with its own; names can hold dots; older files have no version in
  their header. A custom skin's own bare-body texture (its "...topnaked..."
  part with the Sim's skin tone id) goes under the clothes.
- 7.74: the neck seam is welded: the outfit's points on the head's neck ring (within 2 mm) take the
  head ring's bone weights (seam_weld), so the two rings can't drift apart when the neck turns against the
  spine (up to 9 mm in the game's animations before, 0 after). A hand's turn in an animation is the turn of
  its target (handcontrol) itself, times the hand's own rest turn when the animation keys none (-90 degrees
  about x); the median gap to the game's keyed hands went from 90 degrees to 1.5. Animations carry the face
  as "faceblends" (and teeth) channels, kind 0 with one component, on their own target: read_anim keeps them
  as morphs and the page sets the blend shapes each frame; the game's face animations (FACE_ANIMS: the
  nuexpressions loops and the facepose loops) are only these. Every life stage in 3D faces: a younger Sim is
  drawn from the face shapes the game stored for their age and their saved face for it ("buskel_cres" is the
  babies' skeleton).
- Photo studio fixes (7.80): a couple pose's two halves were each scaled to their own Sim, so a teen and an adult
  didn't line up; with the other Sim's age (the page sends their guid as `with`), both are scaled across the floor
  by one amount and up and down by their own (scaled_pair_anim), and a hand the game's pose puts on the other Sim
  (within 0.15 m of one of their bones) is moved with that bone as the other Sim is drawn (couple_contacts). The
  talking interactions (chat, joke, cheer up, apologise, yell at) stand 0.7 m apart: the game's global behaviour
  "Route - Social Distance" (objects.package, Globals group 0x7FD46CD0, instance 0x227) sends a Sim to global
  routing slot 33, else one of slots 23-30, else 34, all 0.7 tiles from the other Sim (the global SLOT resource,
  instance 0x64). Make out is made facing (0 m apart: their heads 0.10 to 0.25 m apart, not 0.65 m on one spot), and
  a pillow fight's left hand holds the far corner of the pillow, which hangs from the Sim's right hand grip
  (`r_hand_grip`) in its own animation (`o2a-`/`o2c-pillowfight-*`, PAIR_OBJECTS; before Studio 1.04 the hand went
  to the right hand itself, so the two hands almost touched). Two-Sim
  animations are kept once worked out (the latest 16), and the furniture index is saved in the data folder as
  face3d_objects.json with each Objects package's size and time. Every 3D view keeps its parts' points and
  textures so that after webglcontextlost / webglcontextrestored it rebuilds its programs, buffers and textures and
  draws again; a page check forces it with WEBGL_lose_context.
- Lining up and the studio camera (7.79): each half of a two-Sim animation was scaled to its own Sim's hip height,
  so a teen and an adult missed each other; both are scaled by one amount now (the two Sims' sizes averaged), and
  the typed distance with them. Where the contact is clear (a kiss's two head bones about 0.18 m apart, a head and
  the hand it kisses 0.12 m, two hands 0.07 m) the distance is fine-tuned within a third either way so they touch
  (pair_distance); the others keep their measured distance. Holding hands' held hands go to the other Sim's hands
  even though the arms are keyed. Only kissing a hand has halves for each sex in the game ("...kissee-accept-female"
  and "-male"). Both halves play on one clock (one request, one frame count). The studio's camera has a pan (a
  vertex shader uniform: the point looked at moved across the floor) and a pitch; draw() takes the pan as a fifth
  value and view.camera carries it, so project() and unproject() follow it. The studio keeps one 3D view: its side panel is drawn again on its own and the view is
  made again only when its Sims' meshes or the furniture change (a body pose, adding a piece), not for an
  expression, a hand shape or a drag. Saved pictures are drawn again off-screen at 1080 pixels tall or more
  (f3dView's opts.size). The decoded texture cache is limited by size (384 MB) rather than to 40 textures, so a
  household's all stay. A posed face given an expression is posed again straight after (express used to upload
  the face at rest, taking it off the body).
- Cuddles and held hands (7.78): the furniture pairs ("a2a-sofa-cuddler/cuddlee-...", "a2a-bed-...", in the
  Objects packages) were made in one space with the piece, from a sofa's first seat or a double bed's middle, and
  key only some bones (not a sofa cuddle's legs or hips): the game plays them over a sitting or lying pose, so
  they're laid over one here (over_base). Both Sims are worked out together (pair_frames): a hand target on the
  other Sim goes on the bone of theirs the clip's reach chain names (Studio 1.04, see below), and only for a clip
  that names none they have (a pillow is the game's object) is it the first of the other Sim's upper back, neck,
  collarbones, head... that keeps the keyed target within the arm's reach all through. A named bone that would
  leave the target out of reach in more than one frame in ten (the Sims not yet placed as the game places them on
  a bed or sofa) is left out, and that arm keeps its own keys.
- Furniture (7.77): the game's pieces are put together from their shapes in the Objects packages
  ("<name>_..._shpe": the mesh node, then (mesh group, material) pairs; shadows and opacity planes left out), with
  their materials' and textures' own resources there (read by name, the install index isn't needed). A piece's
  seats are the "slot_<n>" transform nodes in its scene graph (a sofa's three at 0.8 m apart); the sitting
  animation ("a-idle-outdoor-chairliving-deepbreath") has the Sim 0.18 m further forward than a living-room seat's
  slot, where its back meets the cushions; a dining chair seats at its middle. For beds the photo studio still uses
  measured spots: the sleeping animations ("a2o-bed-sleep-back-loop", "a2o-bed-relax-loop-breathe", in the Objects
  packages) lie a Sim along their x axis, head first, so the Sim stands 0.77 m from the headboard (the back, -y),
  turned to face the foot, two side by side in a double bed. The 3D views kept only 1 m either side of the middle of
  the view in depth; a Sim sitting far back was cut away from the front, so it's 8 m now.
- Furniture's own places and joints (Studio 1.05): every node of a piece's scene graph (CRES) is placed through its
  parents (face3d.object_nodes). A mesh with no joint list of its own ("<piece>_chairdining_rot_gmdc", as opposed to
  "_tslocator_gmdc", which is in the piece's own space) hangs on the node it's named for: a dining chair's
  chairdining_rot rests 0.30 m up (chairdining_trans 0.15 + chairdining_rot 0.15) and a bar stool's root_rot
  0.554 m, so both were drawn sunk into the floor until 1.05 (every dining chair, 11 of 17 bar stools and the Murphy
  bed). Seat tops then match the research's ray casts on all 46 dining chairs and 17 stools to 1 cm (median 0.492
  and 0.712 m). Beds do have places in their files; the furniture index read only the first 300 bytes of each scene
  graph for its name, and a graph lists 4 bytes per block before it (every double bed has 127 blocks, the baby
  carrier more), so 94 graphs were missed. A bed lies a Sim at "slot_N" ("slot_bedsingle_N") with the heading of the
  route spot it got in from ("route_N_e" +90°; the getin clip's 0.92 m is the gap from route to slot), mirrored on
  the west side (inferred from the paired pillows); object_stage gives these as "lie", and every slot, route, grip
  and surface node as "points" (research R4).
- Studio and two Sims (7.76): long hairstyles are weighted partly to the skeleton's hair bones (c_, f_, r_, l_ and
  b_hair, numbers 60-64 at every age, hanging from the head's "head_grip"); the game moves them with the hair's own
  motion, and at the skeleton's rest they point outwards, so posed on the skeleton the hair flicked out at the
  shoulders. Their weight is given to the head (held_hair). The fingers curl about their own z axis (the right hand
  positive, the left negative, up to about 100 degrees) and spread about x; the thumb's joints curl about x (read from
  the game's fist and clap animations). Two Sims' animations are the game's "a2a-" pairs, one for each Sim: most were
  made with each Sim at its own spot facing forward, so the second stands in front of the first facing them (0.42 m
  for a hug to 0.62 m for a chat, from where hands meet); a few (making out, a back rub, a headlock) were made in one
  space, so both stand on one spot. A hand held by its second target ("handcontrol1") on the other Sim reaches
  the bone the clip names (pair_frames). The fight loops begin and end with both Sims sunk below the
  floor (inside the game's dust cloud), so only their middle part is played. The couple poses
  ("a2a-couple-sima/simb-portraitpose-...") are played as made with the second Sim standing 0.7 m to the first
  one's left, both facing the same way, as the game stands them on its portrait marks (Studio 1.04; R8, and the
  game's own family pictures checked 11 Dec 2026): the clips' own offsets close the gap, to hips 0.32-0.48 m apart
  with the nearest hand 8-15 cm from the partner. Two elders get no couple pose, as in the game; an elder with an
  adult can have one. Until 1.04 both stood on one spot, which put them on the wrong sides.
- Changing animations (Studio 1.04, R1 and R6, checked in game 11 Dec 2026): a clip loops only when the game names
  it so ("-loop", a breathing idle, a dance: `face3d.clip_loops`, sent as "loop" with the frames); any other plays
  once and holds its last frame, as the game holds a one-off until the next move fades in (Play again plays it
  again). The next animation fades in over 233 ms (half the clip if it's shorter than 467 ms) with a straight-line
  weight, each bone's turn and place blended relative to its nearest drawn parent ("parents" with the frames), so
  limbs keep their length on the way (`F3D_FADE` in the page, `S3.fadePose` in Studio). Stop in the Photo studio
  and in Studio fades back the same way. A bone the new clip doesn't key is blended like the rest (the game keeps
  it on the old clip; our frames carry every bone).
- Pets (7.75): a pet's character file holds its own finished meshes, per life stage ("age3_<n>_gmdc" adults,
  "age4" elders, "age5" puppies and kittens; <n>: 0 head with eyes and teeth, 1 body, 2 fur cards, 3 tail, 4
  ears), with the breed's shape already in them, and a material per mesh group. Each material (SimSkin) paints the
  coat: baseTexture0 all over, then each baseTexture<k> over it where baseMask<k> is light, by baseMaskAmount<k>
  (out of 255; a full 255 isn't written), numTexturesToComposite of them; the colours and masks are the game's own
  pictures (dubodyfl-cblack, dufacefl-mbanditmask, uubody-meye for the eyes...), so the pattern the player painted
  is which colour each mask gets. Fur cards and a tail's brush also have baseMask0, whose transparency makes them
  see-through, and blend. A material's values are scene-graph strings (the long composite name has a 2-byte
  length). The meshes are already in the pet's own skeleton's shape (Sims06: "duskel" large dogs, "luskel" small
  dogs, "fuskel" cats, "wuskel" puppies of both sizes, "kuskel" kittens; posed on it at rest, nothing moves), but
  floppy ears stick out sideways until a pose lets them hang, so a pet stands in the game's "<l>-pose-neutral-stand".
  Species in the record: 2 large dog, 4 small dog, 8 cat; age bits 8 adult, 16 elder, 32 young. The pets' coat
  pictures (du..., fu...) joined the install index in version 12.
- Photo studio (7.73): a single-Sim 3D request with `studio=1` (Whole body only)
  sends the Sim at rest with each mesh's bone data, as for an animation, plus its
  skeleton in the body pose's start (studio_json: each bone's name, parent, bone
  number, and turn and place relative to its parent, parents first). The page
  walks the skeleton itself, moves the points by it (as pose_mesh does), and bends
  an arm or leg to a dragged hand or foot with the same two-bone solver as
  pose_skeleton (the joint keeps bending the way it does, the hand or foot keeps
  its turn); the head turns about its own axes. Each Sim has a place (x, y and a
  turn about the upright) the vertex shader applies; every other view's place is
  (0, 0, no turn), so they're drawn exactly as before. With more than one Sim,
  every body and face is drawn before any hair (see-through hair writes no
  depth). Positions to and from the picture use the shader's own camera maths.
- Joint orientations and smoother playback (7.72): a skeleton bone can carry a
  cBoneDataExtension: a count, 0, a kind, a weight, then a turn (x, y, z, w). Only
  the collarbones (-14 degrees about x) and thumbs (45) have one. An animation's
  keyed turn comes after it (orientation, then x, y, z); without it the game's
  standing pose rolled the collarbones 14 degrees, hunching the shoulders and
  leaving a ridge across the back of the neck; with it they sit within about a
  degree of the skeleton's rest. Animations are keyed 30 times a second; the page
  blends each bone between keys, so they play at the screen's own rate (60 a
  second on most screens).
- Animations (7.71): Whole body can play the game's animations. The tracker
  sends the one face being animated (`anim` and `only` on the 3D request) at rest,
  each mesh with its bone data (its "rig": 4 bone numbers and weights a point, and
  its bind pose), and every bone's place in the room for every frame, 30 a second
  (pose_skeleton per frame, the hands and feet bent to their targets each time).
  The page moves the points itself each frame, the same way as pose_mesh, so it
  plays without asking again. An animation is offered only if, all the way
  through (every frame played, since Studio 1.04), the hands and feet reach their
  targets (within 2 cm), the Sim stays within 35 cm of where it started and
  neither hand is held by a target on another Sim or an object (a hand on the
  Sim's own body, such as an elder rubbing their elbow, is fine). Elders also get
  the game's elder idles ("a-idle-elder-...": an elbow, a hand, a stiff neck;
  the knee rub misses its thigh by 32 mm, so it isn't offered).
  Teens and elders use the adults' animations, as in the game: elders share the
  adult skeleton, and for teens the hip and target positions are scaled by the
  two skeletons' hip heights (0.94), which puts every hand and foot exactly on
  its target (the teen skeleton's top node is called "auskel" too, so the
  skeleton is known by its file's name). The body poses do the same for teens
  and elders. An elder plays an adult's clip upright, as in the game (checked in
  the Legacy game, 11 Dec 2026): their stoop is in their own clips only, so the
  stoop 0.72 added on top of adults' poses is gone (Studio 1.04). The game's camera poses ("camerapose-...-breathe") are held poses
  with a little breathing, so they're body poses here, not animations.
- Body poses (7.70): in Whole body the Sim is posed with the game's own skeleton
  and animations. The skeletons are resources of their own (Sims3D/Sims06:
  "auskel_cres" for adults and elders, "tuskel_cres" teens, "cuskel_cres"
  children, "puskel_cres" toddlers): a tree of nodes, each with its rest place and
  turn relative to its parent and the bone number the meshes' weights use (the
  adult skeleton at rest is within 7 mm of an outfit's own bind pose, all 65
  bones). An animation (cAnimResourceConst; layout learnt from the OpenTS2
  project's notes, keyframe packing confirmed in the decompiled game: packed
  kinds 0/4/12 evenly spaced /128 /1024 /4096, 1/5/13 timed /128 /2048 /8192
  with 17-bit values, 16-18 floats, ticks in milliseconds, 30 keys a second;
  Studio 1.04: evenly spaced key i is at round(i x 33.333332 + 0.16666667) ms
  worked out in more than single precision, so 0, 33, 67, 100, 133 ms, and the
  channel's own length field is ignored, as the game ignores it; timed keys carry
  curve slopes, one used both ways for kinds 1/5/13 and 17, an in and an out slope
  for kinds 2/6/14 and 18, drawn as the game's Hermite curve; before the first key
  the first value holds, after the last the last, and a clip's clock stops at the
  length in its header, which 5,318 clips key past. Checked against the research's
  values worked out from the decompiled game (`tools/playback_check.py`, 22 checks
  within 0.00001))
  sets bones' turns as x, y, z degrees (x first) and places, replacing the rest
  values. Arms and legs mostly aren't keyed: the animation places the hand and
  foot targets in the room ("handcontrol0", "foot_ikctr") and poles for the
  elbows and knees, and they're bent to reach them (two-bone inverse
  kinematics; every standing pose's hands and feet land exactly on their
  targets). Only the adult skeleton has nodes for the hand targets, and the
  toddler's none for the feet: the animations carry them anyway. Each hand has
  up to two targets, each with a weight ("handcontrol0_a", "handcontrol1_a",
  adding up to 1), and the hand goes to the two blended by their weights, place
  and turn (Studio 1.04; before, it switched at 0.5, which left a puppy put down
  7-9 cm short). A plain "handcontrol0" weight (no "_a") brings the whole arm in
  and out of the reach; every clip that has one keys the arm too, so a let-go arm
  is back on its own keys. Which bone each target is on is in the clip's reach
  chains, after the keys: per chain a 0x46-byte record (tag f005ba11 twice, its
  target count at +10, the CRC-32/MPEG-2 of the upper joint's name at +26, the
  hand's or foot's at +36, the pole's at +46, a further root joint at +51 for the
  seated baby holds), then 0x2B bytes per target (its kind at +12: 0 free in the
  Sim's space, 1 on one of the Sim's own bones such as the belly or a hip, 2 on
  the other Sim or an object; the bone at +13, its mirror at +18, the target
  channel at +23, its turn at +28 and the channel carrying its offset at +33).
  A target the clip keys only the turn of sits on its bone itself. The forearm's
  twist bone ("l_wrist", between the elbow and the hand) takes 0.75 of the hand's
  turn about the forearm, as the game's reach does. A Create-a-Sim stance is held
  at a moment (halfway, else the nearest quarter or eighth) where neither hand
  uses a target on the other Sim. A pose is offered only if it reads and its
  hands and feet reach their targets within 2 cm on that age's skeleton (not,
  for example, a child standing on a step for a family picture). The head view
  and the small faces are unchanged: checked byte for byte against 7.69 on 96
  families and single Sims.
- Whole body (7.68): the 3D requests take `body=whole`, and then every outfit is
  sent whole instead of cut below the chest; a top (catalog outfit 4) comes with
  a bottom (outfit 16, now in the 3D index with its meshes, materials and
  textures): the Sim's own saved one with that top, else one picked by the top's
  own key (same age, sex and category, the top's colour where there is one), so
  no dice are rolled and the children and outfits picked are the same as in the
  head view. Bottoms are never offered as an outfit of their own. Checked on 96
  families and single Sims from both games: the head view is byte for byte the
  same as 7.65's. The page asks for the whole body only when Whole body is first
  switched on, and frames the whole Sim (90% of the picture's height); dragging
  up and down then moves the camera along the body, never past the head or feet.
- Custom hair (fixed in 7.65): a catalog part is custom hair when its "outfit"
  property is 1, and its name is read by its own length. Before, a part counted
  as hair only if one of its mesh groups was called exactly "hair" and its name
  was under 32 letters (a longer name's length byte is a printable letter, which
  hid the name), so most custom hair wasn't found and one of the game's
  hairstyles was drawn instead. Each mesh group uses the material its shape
  names (the shape lists group, material name and 9 more bytes after its
  geometry node names), unless the part overrides it; custom hair without any
  "override" properties is drawn from the shape alone. A material the part's
  own reference list holds comes first (a mesh's recolours often call their
  materials the same), then one of that name anywhere. Outfits follow the same
  rule (custom tops with a jacket over the shirt; in the game's own clothes only
  the Grim Reaper's lei changes, now in its own texture). Face layers (make-up,
  eyes, custom skins) keep the "##0x...!" group in front of a texture's name and
  are looked up by group first, as recolours often share one name; the game's
  own layers have none, and every saved Sim's layers read as before (3,936
  checked). The game's own parts
  are found as before, apart from those with long names: the 950 of those are
  found too (a Sim wearing one now shows it), but the 30 long-named copies
  ("..._clone") are left out of the hairstyles picked for children, so those
  picks stay as they were. When a Sim's own saved hair still can't be drawn
  (missing from Downloads, or unreadable), the Bigger view says so beside the
  game's hairstyle shown instead, and tracker.log says why.
- Names of 128 letters or more (2402, 1 Jan 2027): a scene-graph string's length is 7 bits a byte, low part first,
  with the top bit set while more follows, so those take two bytes (`face3d._sg_str`, `_name_at`). Read as one byte
  the name was wrong, and a hair whose model has one was drawn on the game's own style with the same ending.
- The order hair is drawn in (2402): what's see-through goes after everything solid, as it lets through only what's
  drawn already. Strands with a texture of their own come as pieces marked `"after": 1`, which the page draws after
  the hair itself. Over 9,817 hair parts, the game's and 1,879 from Downloads, 380 change, every one with a piece
  that wears its own texture.
- Hair is drawn as the game's materials say: the solid base first, then each
  see-through layer blended over it in the game's order (the number in the
  group's name: "alpha3" before "alpha5"), back faces before front ones. (The
  meshes store their layers in another order, often outer first; against the
  game's saved portraits the name order matches better, for 19 of the 23 Sims
  whose picture the order changes.) The 3D
  views have a dark backdrop like the game's portraits (over a light one the
  see-through gaps between strands showed as light streaks), and hair uses the
  most detailed mesh a shape lists. Package files are read defensively: an
  index or resource claiming more than the file holds is left out, so damaged
  or made-up custom content can't make the tracker reserve memory it doesn't
  need; one 3D request is worked on at a time.
- How the game opens a package (from the game's own loader, decompiled; research note G8, used since the
  Part 6 Downloads work): the tracker's one package reader (`dbpf.py`) and the Downloads check follow the same
  rules. The game refuses a whole package if its header doesn't add up: a version of 2 or more (The Sims 3 and
  4), an index or a list of spare space that starts at or past the end of the file or runs past it, a count of
  134 million entries or more, an index type of 0, or a spare-space list whose count isn't its size divided by
  8. Types 1 (20-byte entries) and 2 (24-byte) are read; files of version 0.x and 1.0 always use 20. Any other
  type passes the header check and then gets no room for its entries, which may crash the game. It sets aside
  memory for every entry the header claims before it reads them (plain `operator new`, which throws when it
  fails), so a header claiming far more entries than the file holds can crash it: the tracker says "may crash"
  from 256 MB and "crashes" from 2 GB, which never fits in the game's 4 GB of address space; a smaller claim is
  just refused. When a header fails, the game looks through the whole file for a 16-byte marker and opens a
  package wrapped inside from the "DBPF" after it (its offsets count from there), and so does the tracker. A
  package the game can't open is skipped without a message, and the rest of Downloads still loads. An entry that
  points past the end of the file doesn't stop the package opening: only that part is lost. A part listed twice
  in one package: the game uses the first copy (in a group of more than 32 parts of one type and group, either
  copy can win). A part is compressed only if the one compression list the game reads (type, group 0xE86B1EEF,
  instance 0x286B1F03) lists it at a bigger size than it's stored at, and then its block must unpack to exactly
  that size; both block signatures the game reads (0x10FB and 0x11FB) are read. The game's decoder doesn't check
  the end of a block or copies from before its start: such a part comes out wrong (a texture with noise, a
  broken item) and rarely crashes the game. Of two Downloads files holding the same part, the one the game
  reads last wins. It reads each folder in the order Windows lists it, going into a subfolder when its name
  comes up: on NTFS drives that's names compared in capitals, so _ [ and ~ come after the letters (research G8
  and its follow-up, 11 Dec). Across the 4,468 packages of the Legacy game and 3,239 in a copy of its saves,
  every file passes and reads exactly as before the change.
- The game's saved portraits: a character file keeps a 256 x 256 JPEG for each
  life stage the Sim has been photographed at (type 0x856DDBAC, instance the
  stage's bit: 0x20 baby, 0x01 toddler, 0x02 child, 0x04 teen, 0x40 young
  adult, 0x08 adult, 0x10 elder; most Sims keep only their current one). Its
  outline is in an "ALFA" chunk inside the JPEG (PackBits: a byte under 128 is
  followed by that many plus one plain bytes, a byte from 128 up repeats the
  next one 257 minus it times); the picture at the stage's bit x 0x100 is a soft
  glow for the interface. Fitted against 74 Sims' portraits, toddler to elder,
  both games (2026-12-02): they are lit by the "UIPieMenu" light rig with its
  tuning file (`Res/Lights/LightRigs/PieMenu.txt`), the rig `LightRig.txt` gives
  Create-a-Sim, the family view and the control panel's head (median colour
  difference 18.7 of 255 with no colour cast, against 26.7 for UIPersonHead and
  32.3 for Make-a-Baby's SimThumbnails), through the same 0.4 rule and with no
  light of their own beyond it; and seen by that rig's camera, 3.387 m in front,
  with an 8.5-degree view, looking level at the middle of the face at every age
  (a toddler's head shows smaller than an adult's), the head in one of the five
  portrait poses. A light rig is a scene graph (CRES) in
  `Sims3D/LightRigs.package`: transform nodes with a position and a rotation,
  each light node pointing (by number) at its light record, which ends with its
  strength, 1, and its colour; each light shines along its node's -z. The
  tracker reads the rig and its camera from the game's files and sends them with
  the 3D faces, and the 3D views use that camera (the picture is taller than
  the portraits, so a little more shows above and below).
- Full beards and moustaches are meshes, not face paint: the game keeps each
  one in the Sim's character file beside their face, fitted to it for each life
  stage ("...!age<N>_1_gmdc", group "beard"), with a shape naming its material
  ("beard!ss_custompart_..._cmpm", in the same file) and that material naming a
  game texture ("amfacebeardfull-grey") and blending like hair. It has the face's
  own expression shapes, so it moves with a smile. 44 of the 3,851 Sims in both
  games' saves have one (2026-12-02), mostly elder men; the parents are drawn
  with theirs. A group with the game's "Null" material isn't drawn. Glasses,
  sunglasses, bracelets and necklaces are kept the same way (how, record by
  record, is at the top of `studio/worn.py`); the tracker draws
  only facial hair (parts named "<age><sex>face...") and leaves accessories out
  rather than draw them wrong (glasses' lenses have no texture, and jewellery
  hangs on arms the tracker poses its own way).
- A material says whether its picture is laid again past its edges
  (stdMatBaseTextureAddressingU, V): of the furniture and scenery materials read
  on 29 Dec 2026, 17,155 say "tile", 12 "clamp" and 1,828 nothing. About one
  piece in five has texture places outside 0 to 1, so its solid parts carry
  "repeat" (`face3d._run_on`) unless the material says "clamp".
- How a material is drawn depends on its kind, the third name after its
  cSGResource header, as the game's material scripts (Materials.package) say:
  - "SimStandardMaterial" (hair strands, the goatee and "devil" moustache): the
    Sim material. It takes 0.4 of the light: the script dims every Sim material
    by simMaterialLightingScale 0.8, a "fudge factor" its own comment says keeps
    DirectX 8 and 9 in line with lighting tuned on DirectX 7. With simHairFlag
    (a stored moustache) a "blend" one writes depth and leaves out pixels of
    transparency 60 or less (SimHairAlphaState). Only its side facing the camera
    is drawn (8.38): its script never sets a cull mode, scripts that want both
    sides say "cullmode none", and none of the game's 11,000 or so Sim materials
    asks for "none". Hairstyles hold each sheet of strands twice, one facing in
    (drawn first) and one out. Drawn both sides, the far sheets covered the near
    ones as a Sim turned; skin and clothes are drawn one-sided for the same
    reason. A few gaps in long hair do show the neck: they're in the texture.
  - "StandardMaterial" (a full beard, the twain and handlebar moustaches, and a
    few hats' parts: earmuffs, crowns, bun flowers, propeller blades): the plain
    material. It isn't dimmed, so it takes 0.5 of the light. simHairFlag means
    nothing to it: a "blend" one doesn't write depth and has no cut-off. It's
    culled by its stdMatCullMode (cullClockwise unless it says otherwise), so only
    its side facing the camera shows: in all the game's meshes the triangles that
    face the viewer turn anticlockwise in the tracker's view. Its faint shine
    (stdMatSpecCoef 0.099) is left out: the portraits match better without it.
    This was why full beards came out a fifth darker than in the game: against
    the saved portraits of all four full-bearded Sims (2026-12-02), the median
    colour difference in the beard fell from about 40 to 15-28 of 255, with the
    darkness gone. Moustaches turned from bluish grey to the game's white.
  - "SimSkin" (a hairstyle's solid base): the game paints the Sim's bare scalp
    under the hair's texture, so wherever the texture is see-through the scalp
    shows. The scalp is the one the game's own bald hairstyles use: an elder's
    ("emhairbald-skin-s2"), the women's for teen and grown-up girls
    ("ufhairbald-skin-s2"), and the men's for everyone else, children and
    toddlers too ("umhairbald-skin-s2"), in the Sim's skin tone. Without it, a
    semi-bald or comb-over head showed the texture's leftover grey where the
    game shows a bald crown.
- Expressions: a head mesh carries its own blend shapes (the names after its
  bones: 27 "faceblends" and teeth shapes for children, teens, adults and elders,
  12 different ones for toddlers), and each point says which 4 of them move it and
  by how much. The game's "a-facepose-<name>-loop" animations (in Sims00.package)
  set them: one key per shape, a signed 16-bit value where 4096 is full strength
  (format 0x0c: one value; format 0x0d: keys of time, value, curve). The tracker
  reads the 18 of them and moves the face's points the same way, in the page.
  Toddlers have no such animations, so they keep a resting face. A "-loop" pose
  holds still, but a few shapes ease in from a first key (laugh, surprise, horror
  and the embarrassed smile), so each shape's value is taken at the clip's middle
  tick, the held pose the game shows. A time's top bit is a flag; the tick is
  its low 15 bits. Negative weights run a shape backwards.
- Head poses: the game's portrait poses ("a-face-thumbnail-<name>" animations:
  down, downright, tiltleft, tiltright and default) hold the neck's and head's
  rotations, one signed 16-bit key per axis in degrees x 128. "default" is exactly
  the skeleton's resting angles (neck 12.00, head -24.99), so the tracker turns
  each bone by a pose's difference from it, about the bone's own axes, moving
  each point of the face, hair and outfit by its own bone weights. Body poses
  (the game's Create-a-Sim idles) aren't used: they place the hands with the
  game's own reaching (IK) controls, which the tracker can't reproduce faithfully.
- Known gaps: the newest
  supernatural turn-ons aren't read. The lightning bolts themselves aren't stored
  (the tracker shows the game's stored chemistry figure instead), and grave
  locations aren't stored in a way the tracker can read. Wants and fears are
  stored for most Sims (each entry carries its Sim's own number: until v6.71 the
  tracker only recognised one Sim's). A record starts with how many lifetime wants
  it holds (0 or 1); until December 2026 the tracker always skipped one, so children
  and adults without a lifetime want showed no wants. Pregnancy: the "Controller - Pregnancy"
  token (0xED4CB1A4) in the expecting Sim's inventory holds the father's Sim
  number (value 2) and how many babies (value 4), checked on a save made just
  before a birth. Base-game records (version 0x20, the Legacy Collection's
  untouched premade townies) don't keep a career at 0xBE (it holds a running
  number there), so those Sims show no career.
- More from the save (v6.72): the biography is the second text in each
  character file's name record (CTSS), a household's description the second text
  of its STR# record, and the neighbourhood's story the second text of the
  neighbourhood file's CTSS; EA's premade texts are in Windows-1252, the rest
  UTF-8. The game that last saved a neighbourhood is in its version record
  (0xEBFEE342): key "0" the game's name, "1" its version. Person data 0x6A-0x72
  is the "genetic" personality (neat, nice, active, outgoing, playful), 0xE2 the
  school (Public d06788b5, Private cc8f4c11) and 0xEA a PlantSim's sunshine. A
  Sim's inventory is named from the game's own object names: "Disease - Token"
  (ill), "Token - Disease Immunity", "Token - Hobby - Membership" (value 1 is the
  club's hobby, 0xCC + its number) and "Career - ..." rewards. Not done yet:
  Seasons weather (0xB21BE28B), pet training (0x3053CF74) and business details
  need a check in the game first (the aspiration meter is read since December 2026).
- Two layouts (v6.73): neighbourhoods still in the base game's format (memory
  record version 0x6F, wants record version 1: the premade neighbourhoods until
  they're played in a newer game) store memories without the newer per-slot
  marker and per-item 8 bytes, and wants without a lifetime want, each entry
  starting with 7 or 8 instead of 0x0A. The tracker tries each known layout and
  only accepts one that reads the whole record; if none does, the Health check
  says the memories can't be read.
- Saves from any copy (v6.96): each Sim and household record is read on its own,
  so one damaged record is left out (and counted for the Health check) instead of
  stopping the whole neighbourhood. For a Sim record version the tracker doesn't
  know, the Sim's ID is taken from the offset where most of that neighbourhood's
  records hold a known character ID (at least 3, or all of them if fewer), worked
  out again for each neighbourhood.
- Changes nobody played (v6.96): a change to a household that already lived on
  its lot and whose lot the game didn't save is stored as off-screen. A birth or a
  growing-up there is something only a mod (such as story progression) can do;
  once one is seen, births like that aren't counted as the player's in Challenges,
  unless that's turned off for the neighbourhood. Several households on one lot
  are all kept on the map (`homes_more`), and a Sim on another household's lot
  shows as visiting in the Live link.
- History from before the tracker, part 2 (7.25): a memory's date is held in its
  token values 1-3 as year, month and day of the game's calendar, starting at
  15 June 1997; the tracker stores it as a day number (`changes.day`, added by a
  migration; stories told by 7.24 get their days filled in once, matched in order).
  About a third of memories carry 0/0/0. Whether households share one calendar
  isn't known, so days are only compared within a household. Grow-ups are counted
  back from the first reading's age and days left with stage lengths of 3 (baby), 4
  (toddler), 8 (child), 15 (teen) and 29 (adult) (a stage's countdown starts at its
  length less 1 and runs to -1; only first readings from December 2026 on, when the
  tracker started reading the real countdown), trimmed to the number of grow-up
  memories the Sim gained since the game's original copy. The original copy is read
  once per neighbourhood after a save (`hood:<id>:template_read`); its differences
  are stored as `source='template'` rows that only the Timeline shows.
- History from before the tracker (7.24): a Sim who turns up after the first reading
  (moved in, or a townie made playable) gets their life so far from their memories,
  "already true when the tracker first saw them"; Challenges count those memories just
  as before. "Add history from old copies" lists the game's own backup save folders
  (`..._backup_<date>`), dated by their name, to read with a tick; copies read before
  are read again with new ones instead of being dropped. The neighbourhood Timeline
  ends with "Before the tracker": births, deaths, marriages and moves the game
  remembers, by household, parents first. Life-stage portraits from stages a Sim had
  already left when the tracker first saw them say "before the tracker". Empty
  history screens say when history starts and link to old copies.
- Page polish (7.23): anything that can't load (a history, a story, the Timeline,
  Health check, Settings, Versions, Stats, the map) says what went wrong in its place,
  with a Try again button; Versions keeps what it was showing and offers Try again in a
  message. Deleting a note can be undone, and the note comes back with its own date.
  After a save, Health check keeps its last answer on screen, with "Checking again…",
  instead of going blank, and stays where you'd scrolled. A Sim found in another
  neighbourhood says "Opening <name> in <neighbourhood>…", or why it couldn't. Add a
  Sims 2 folder shows a folder that's already in the tracker straight away, and says so
  when a new one has no neighbourhoods. Reading at start-up names the folder: "Reading
  N001 (1 of 3)…".
- Safer behind the scenes (7.22): the daily copy of `tracker.db` is checked with
  SQLite's `quick_check` before older copies are removed; a copy that fails is kept
  as `tracker-<date>-damaged.db`, the older ones stay, and Health check says so.
  Getting TS2 Extender ready asks Windows whether the game folder can be written
  (its permissions, read only) instead of writing a test file there. The game
  mods list is read fresh each time, so a TS2 Extender updated in place shows its
  new version (from `TS2Extender.ini` too). Moves of neighbourhood folders and
  mods follow junctions to the drive the files are really on, so a Documents
  folder moved to another drive is copied instead of failing with "close the
  game". An Undo of put-aside custom content that's cut short (a crash, a power
  cut) leaves a mark: its half-copied files are removed at the next start and a
  note offers to finish it. A preview of a big texture stored at one size only
  reads the pixels it shows (a 4096-pixel texture: 0.6 s instead of 9 s).
- Recommended fixes (7.26): `gamemods.RECOMMENDED` lists each fix's page, the
  editions it suits and why not the others, checked on 3 December 2026 against
  the Mod The Sims "Essential Mods Masterlist" and each fix's own page, without
  downloading anything. The separate First-Born, pink flashing, make-up lag and
  "too many iterations" fixes aren't listed because TS2 Extender covers them.
  Object Limit Fix's page was archived on 24 November 2026. When the edition
  can't be told, only fixes for every edition are listed.
- The Legacy Collection Fixer (7.21): on a Legacy Collection, Game mods (in the
  Downloads check, beside Recommended fixes, since 8.37; Live keeps only putting
  TS2 Extender right after it) links to
  this community installer, which puts back IKEA Home Stuff and the radio songs
  EA cut. The tracker never runs it: it can't be undone (it keeps no copies of
  what it replaces), Steam's file check or the EA app's repair takes it out, and
  its DXVK files don't work on AMD graphics cards. It's spotted by its extra store
  items (`Base\TSData\Res\Catalog\Bins\Extra-Items*.package`). It also puts in
  TS2 Extender 0.40 and a second ASI loader (`winmm.dll`); if that leaves an older
  TS2 Extender, one the tracker can't read the version of, or two loaders, Game
  mods and the main-screen note offer to put TS2 Extender right: the usual install
  with backups and Undo, which sets the extra loader aside when TS2 Extender's own
  is already there.
- Copied neighbourhood folders (7.21, GH8): a folder whose files are named after
  another one (Windows' "N001 - Copy") shows as "probably a copy of N001". Players'
  guides agree the game only uses a copied neighbourhood once the folder and every
  file in it have one new name, so it's most likely a backup the game doesn't load.
  It's still read like any other.
- 3D faces and the map at scale (7.19): custom content that's an object or an
  object recolour (an object definition or MMAT and no Sim part) adds only its
  colours to the 3D index; mesh-only object files can't be told from hair meshes
  by their contents, so they're still read. The per-package findings are saved
  every minute while the index is read, and each batch on a helper process has its
  own 15-minute limit (a batch that fails is read on one core, the rest kept).
  Similar faces are signed with the game's own packages and any custom content
  that replaces a head mesh, so new hair or clothes don't mean working out every
  Sim's shape again; above 1,500 Sims, the "alike" levels come from an even spread
  of 1,500 of them. At most two lots are drawn from above at once, a found
  neighbourhood folder is remembered for 2 seconds, and the Versions list adds up
  a neighbourhood's size again only when its save changes. The 3D output is the
  same byte for byte (checked on 417 faces, 179 textures and similar faces).
- Big custom content collections (7.18): the custom content check reads each
  package by seeking (header, index, then only the parts it looks at), hashes
  whole files 1 MB at a time and doesn't look inside a part over 64 MB, so a
  multi-gigabyte merged file can't run it out of memory (one it still can't hold is
  listed as "too big to check"). What it read from each file is kept in
  `data\ccscan_cache-<n>.json` (by path, size and modified time) and reused while
  the file is unchanged, saved every 30 seconds so Stop keeps what's done; the
  update preview reads only the update's own files. Since 7.38 the game's own
  index (about 4,400 packages, 6-7 seconds to read) is kept in
  `data\game_index.bin` and read again only when a package's name, size or time
  changes, so a check with nothing new takes about a second; new packages are read
  ahead on several threads, big meshes are read only as far as their list of parts
  (the same result, 1.7× faster), and the progress bar is weighted by each step's
  real time (bytes still to read, packages to look over). The record of Downloads that
  put aside, Undo and mod-list backups make reuses each unchanged file's SHA-256
  (`data\sha256_cache-<n>.json`). Since 8.28 the parts each Sim wears, for "who
  uses this file", are kept in `data\ccdeps_parts.json` (by path, size and modified
  time), so a check reads only the character files changed since the last one: 0.6
  seconds instead of 5.6 on a Legacy save folder with 2,568 Sims. Put aside and Undo show progress, put aside can
  be stopped until the first file moves (Undo can't: halfway, Downloads would be
  neither as it was nor as it is), and backups show their progress and can be
  stopped. Both caches are throwaway: anything unexpected in them is ignored.
- Custom neighbourhoods (7.17): neighbourhood files are found in any letter case
  (`n001_neighborhood.package` from a Mac or zip copy); a neighbourhood's file
  prefix comes from its own file (`sims2data.file_prefix`), not the folder's name;
  the Live link reads any prefix in a Sim's name but matches it only against
  neighbourhoods the tracker lists; a Sim carrying thousands of things no longer
  makes the memories section unreadable (the limits are the record's own length);
  careers and majors from custom content are named from Downloads by the custom
  content check, else shown as "Custom career" (the stored value doesn't change).
- Fixes and gameplay mods known by their files (12 Dec 2026, I-GF2, I-CC9; each
  author's file read once with the owner's yes, never kept or shipped). In
  Downloads, `knownmods.py` knows Sim Shadow Fix's four shades, both versions of
  Abduction Reaction Fix and Visible Hood FX's three shader sets by "variants":
  the hashes of their parts (read_package's BLAKE2b of each stored part). Sim
  Shadow Fix replaces the game's material shader 0xFF03CFFC in group 0x1C0532FA,
  and Visible Hood FX's shaders replace 0xFF439C10 and 0xFF9BE488 in the same
  group (all in every pack's `Materials.package`), so `read_package` now keeps
  material shaders (0xCD7FE87A) too, with a key and a hash each (cache version 4).
  Each entry says which editions it suits; the Downloads check is told the copy's
  edition and the program files next to it (`Handler._game_copy`). Next to the
  game, `gamemods.PLUGINS` knows Object Limit Fix, TS2MemCapRemover (GitHub's
  published SHA-256), Randomizer Fixes, CAS Makeup Lag Fix, RPCLib and Visible
  Hood FX (read once) by SHA-256, then by file name, in TSBin and TSBin\mods;
  all are made for the Ultimate Collection and disc copies' Mansion & Garden
  program. Body Shop Installer (Inno Setup, Update 6) puts `TS2BodyShop.exe` in
  `<game>\EP9\CSBin`, with `BodyShopHack.dll` and `BodyShopLauncher.exe` as
  options and `unins000.exe` in the game folder; on a copy other than the Legacy
  Collection only those two option files count, since that copy's own Body Shop
  may have a CSBin too. Game mods marks a fix in Downloads found from the last
  Downloads check's kept result (`Handler._downloads_known`).
- Known mods (7.16, `knownmods.py`): the one table that recognises mods by their
  contents (object GUIDs and resource keys only they have), never by file name.
  Each entry lists the game resources it replaces, so a copy of the game without
  them gets "made for a pack this copy doesn't have", which other mods do the
  same job, and the files it comes with. The away tokens are 0x008ED409 (Nopke)
  and 0xEC191A3C (CJH); their values aren't decoded, only that a Sim carries one.
- Fences, ground paint and clicking (8.47, the game's own code and the Legacy copy, 22 Dec 2026). A fence on a lot is drawn from its shape, not
  its model: FUN_00747b30 and FUN_00707930 look up `<model>_<model>` and then `<model>_fence` (the shape's `_shpe` added), where <model> is the
  entry's rail, diagrail or post; the catalogue's picture uses the CRES, so a wrongly named one looks right there and is charged for. A
  ground paint is drawn with `<texturetname>` and `<texturetname>_detail` (all 37 of the game's have both; the detail is the same picture, DXT3,
  its transparency a flat 221). A texture that isn't found is drawn as its own name in blue on brown. The pointer finds an object by its
  GMDC's bounding shape, which on the game's furniture is exactly its solid triangles; clothes and hair have none.
- Step-by-step stairs (8.47): a full flight is 22 objects in ObjM 2: top, 14 steps, end (0.25 tiles and 0.1875 m apart), a landing above, an
  opening over each tile of steps, a landing below turned round; 22 of the shipped lots' flights are whole.
- A saved Sim's AGED "fitness" is read and ignored by Create-a-Sim (8.47): three otherwise identical Sims at 0, 1 and 2 all loaded slim.

## Nothing kept inside a game folder (`discovery.game_folder_over`, since the release after 8.85)

The 3D faces keep their lists (`face3d_index.json` and the rest) in whatever data folder they're given, so a script that
gave them the game's own folder left four files there. `game_folder_over(path)` gives the game folder a path is, or is
inside: a program folder (its own `TSData`, or packs' folders that have one), a save folder itself, or anything in its
`Neighborhoods`. It reads only what's there, so it doesn't depend on which installs are found. A folder of its own beside
the saves is allowed. `Install.ready` stops before anything is read or written, and as every other list is made after it,
none is; the page shows the reason where it shows any other. The tracker won't start with `--data` in such a folder. A
tracker put there without `--data` still starts, as its owner's records are there, and only the 3D parts say so.

## Changes, turns and undone work since 8.53

- `/api/hood/<h>/history` takes `fam`, `since`, `field` and `before=<stamp>,<id>`, and answers `older` (true if there are
  more before the last row), so a household's last turn and the Timeline never depend on the newest rows alone.
- A `stats` row keeps `elder_bars`: an elder's own bar, so a turn in which an adult became an elder counts its days
  (`Store._days_between`).
- Close relatives in Babies are those the game marks as family: parents, children, siblings, grandparents, aunts,
  uncles, nieces, nephews and first cousins (checked in 7 real neighbourhoods; not second cousins). Great-grandparents carry the tie in some saves only; Babies counts the
  whole straight line, up to 6 generations.
- `game-<n>\undone.json` in `Custom Content Changes` keeps the names of what each Undo put back (`Changes._note_undone`; 30 days, 50
  at most) for Tracker's changes, since the set's own folder goes to the Recycle Bin. A set whose last step is taken back closes.
  Rounds of finding the problem file, and an update taken out again because a part failed, aren't noted.
- Rotation's rounds (`rounds.py`): each finished round is marked in `hood:<h>:round_marks` ({"main", "away"}: when the session that
  finished it began, and the households it needed), before and after each save is read and whenever the rotation is worked out. Up
  to the newest mark the rounds come from the marks; after it a round needs the households in the rotation that were
  on a lot (the map's states) by the end of the turn before. The newest mark goes if a skip is undone or a play taken back
  before anyone else is played, or if a household whose leaving finished the round comes back (`<which>_open`: whom the unfinished
  round needed; the mark's `left`). A move-in seen up to 15 seconds after a turn's lot was saved counts as before it: one save writes both.
- First start (`firststart.py`, `page/firststart.js`): neighbourhoods are read newest save first. One without a backup is backed up at
  the next look (`firststart.due`; the owner's rule, 24 Dec 2026, after 8.56 made them wait), and tried again after half an hour if that fails;
  `watcher.first_backups` is only for the notice. `discovery.whole_game`
  turns a pack's folder into its game's; a game running from an unknown place is added (`game_folders_learnt`).
- Error messages go through `couldnt(what, e, next)` (`page/basics.js`), Studio's too: `next` replaces "Try again." where that
  can't help, and an answer with `"final": true` gets no ending added. The server's half is `friendly`, with
  Windows' errors put in words by `winwords.py` (`why`), which Studio's messages use too; Windows' own text goes in the log only.
- The game's Tutorial has no name inside it, so it's compared with the game's original by its folder's name (`health.template_for`).
- `challenges.LTW_CAREER` covers every career want in the game's own table; the four University careers have none.

## Saves that have moved (`movedsaves.py`, 8.53)

Everything the tracker keeps is under `<game folder number>~<neighbourhood folder>`, so a moved game folder found under a
new path used to be a new, empty entry. `MovedSaves.look()` runs at the start of each scan. When an entry's folder is gone,
it's looked for once (the usual places, then every drive unless its own drive is gone too), and each other entry with a neighbourhood folder of the same
name is compared.
- **Which place (503, 604):** sure ones first, then the place with the most neighbourhoods holding the same save or one played on
  from it, then the share of their households' Sims it has (a new game folder has the same folder names), then the most there at
  all. Only household Sims count: the game puts the same strangers in every neighbourhood. Under half of them is another neighbourhood.
  Nothing is asked while the likeliest place is still being read. If part of it can't be (damaged, or stored online only), it's asked
  by the rest, once at least one neighbourhood there is known to be the old one's (`_some_same`, 627). The question says how many neighbourhoods and Sims it has. The
  tracker's own half-moved folders (`HALF_DONE`) aren't waited for (607).
- **Sure:** every neighbourhood is there with the same save time; nothing typed, no version and nothing put aside in the
  new entry; one candidate; the old drive still there. A copy to another drive keeps the files' times but gives folders
  new ones, and `hood_stamp` can be a folder's time (two of six on the Legacy copy), so the newest package time is kept
  too (`hood:<key>:package_time`). An untouched premade neighbourhood has the game's own times and says nothing alone.
- **Asked:** anything less, once the new entry has been read and the names agree. Two entries that were both there for
  more than a day are never joined unasked, and only asked about when their saves are the same. A No is kept (`moved_saves`), and Settings can join them later.
- **Joining** keeps the old entry's number and gives it the new path. What was typed and played in the new entry is
  added, its Timeline too: the next reading then leaves out what those lines already say (`hood:<key>:joined`, once). Written notes from
  both are kept with their photos, one edited since counting as the same note, with its later wording (606; 8.60 dropped them, also from the copies kept for Undo: 8.61's `_photos_back` puts right each join it made, once);
  where both have an answer the new place's is kept, whichever was given last (no time is kept with them; the owner's choice, 24 Dec 2026, 603, and the message says
  so): a rating, the heir of a generation (`_one_heir`), a Sim's goal with the same name, a household's running challenge (`_join_goals`: the old one is finished, not
  lost), and what's set for the neighbourhood, such as who's left out, the founder and turn days (`_join_prefs`; the times rounds began are added together). Rotation
  numbers become one order: the new place's first, then the households only the old one had numbered (508). Backups and the put-aside record follow; none that was there
  at the join is cleared out while it can be undone, and a save the new place had backed up isn't backed up again (`spared`, 602).
- **Undo** for 14 days, for the last move only: the old data is kept whole under `was~<id>~<folder>` and the new entry's
  under `moved~<id>~<folder>`. Anything played or typed since goes with the new entry. Refused if versions or put-aside
  files have changed since. Joining again after Undo adds only the lines that aren't there yet (509). Each entry gets back its own label, custom content links and how far the notes typed in the game had
  been read; the new one keeps what was read since. The kept copies are left out of `Store.sessions()`.
  Both entries' custom content links wait in a setting of their own, `moved_links:<id>`, gone with Undo or after its 14 days (611).
- **The watch on Downloads (`notices.DownloadsWatch`, 613)** listens on the folder the game folder is in, not on Downloads itself: Windows
  won't rename or move a folder while anything inside it is watched, so nobody could move their saves with the tracker open. Changes
  elsewhere under that folder are passed over.

## What the tracker keeps, and clearing it out (`upkeep.py`, since 8.63)

- **The list (141, 143):** `sizes()` puts every entry of the data folder under one heading (`HEADINGS`, first match; anything
  unknown is "other"), so it always adds up to the folder. A new file or folder in the data folder needs a pattern there.
  `server._space` adds the backup details; `spaceHtml` in `page/versions.js` has each row's words and clear button.
- **The weekly clear-out (142)** runs before the weekly VACUUM, with the game closed: what's in `studio\removed`, the undone copies in
  `studio\games\<id>\made\undone`, and pictures no database names. `upkeep.json` holds when each was first seen; it goes 30 days later
  (a file's own date says when it was saved, not deleted). Everything is moved into `_clearing` and sent to the Recycle Bin as one folder.
- **A picture** is kept while tracker.db or any copy in the data folder or `backups` names it. If a daily copy can't be read, no picture
  goes that week. One stored again since the tracker started never goes (`PictureStore.take`).
- **Statistics rows (23)** keep every charted figure for good. The age bars, about three quarters of a row, stay only in the rows next to
  a lot save, up to the first reading, and for the last 60 days (`thin_stats`); Rotation reads no others. Nothing is thinned where a
  community-time mod had Sims out. On the owner's data (256 rows) it halves them, and Rotation, Stats and grow-ups came out the same.
- **Drafts (312):** `studio\drafts-list.json` holds what the list shows of each draft with its file's size and time, so 50 drafts of up to 16 MB
  aren't read whole for their names. A file that has changed since is read.

## Going back to the version before (`Updater.go_back`, since 8.63)

An update keeps the version it replaces as `app.previous`. Settings offers it when it's whole, another version, runs on this copy's Python and
has a `SCHEMA_VERSION` no lower than this one's: **raise `SCHEMA_VERSION` whenever an older version couldn't read the data**. The two folders
change places through `app.new`, with the update's own pending mark, so any launcher since 6.78 starts it by itself, finishes a swap that was cut short, and puts
this version back if the other won't start. `update_left` is the version gone back from: no notice offers it again, Settings does.

## Finding Sims (`page/finding.js`, since 8.56)

- **One rule for searching:** `foldText` (small letters, accents off, one space) and `searchWords` (any order, "quotes" kept
  together), used by the table, Find anything, the Graveyard, Find a partner and the Timeline; `db.fold_text` and
  `db.search_words` are the same for `/api/search`. Change both together.
- **Typing doesn't build the table again:** `render()` with no search keeps its rows (`keepRows`), and `renderSearch` shows those
  that match. Any other `render()` keeps a fresh set. The megahood, 993 Sims, a keystroke with the page laid out:
  21-32 ms to 10-15 (households), 106-156 ms to 48-69 (everyone), 24 Dec 2026.
- **Same names:** `famLabel` and `simWhich` add the lot, or the household and life stage, only when two share a name. New lists of
  households use `famLabel`; new lists of every Sim use `simChoices` (grouped).
