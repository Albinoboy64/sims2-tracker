# Build and buy mode: walls, floors, paintings and copied objects

Research for Phase 6 (the Lot maker's wallpapers, floors, paintings and furniture). It covers how the game stores
what goes on and in a lot; `docs/research/lot-format.md` (branch `handover/lot-format-research`) covers the lot
itself.

Each point is marked:
- **exact**: read from the game's own files on this PC, counted with `tools/build_mode_survey.py`, or from the
  tracker's own code;
- **inferred**: from public documentation or forums, with the source.

## Sources

- The Legacy Collection on this PC (`C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection`),
  read only with the game closed, 13 Dec 2026. Each pack's `TSData\Res\Catalog` (86 packages), `TSData\Res\Objects`
  (16) and `TSData\Res\Sims3D\Objects*.package` with `TSData\Res\3D` (351). That gave 33,390 materials, 21,974
  textures and 108,650 object records (11,333 objects: each pack's `objects.package` repeats the earlier packs').
- `py -B tools\build_mode_survey.py "<game folder>" --out survey.json` repeats every count here in about 30 s.
- The catalogue scripts in `Base\TSData\Res\Catalog\Scripts` (`wallPatterns.txt`, `floorPatterns.txt`, `walls.txt`),
  whose comments describe their own fields.
- The tracker's own readers: `ccscan.py`, `studio/studio_server.py` (lot floors and walls, 10 Dec 2026),
  `studio/furniture.py` (object recolours, 12 Dec 2026) and `studio/cc_check.py`.
- `TS2Anthropometry\notes\end_e5_lot_object_slots.md` (research E5: slot numbers and bones).
- Public pages, read 13 Dec 2026:
  - SimsWiki on Mod The Sims: [OBJD](https://modthesims.info/wiki.php?title=OBJD),
    [SLOT](https://modthesims.info/wiki.php?title=SLOT), [TTAB](https://modthesims.info/wiki.php?title=TTAB),
    [GLOB](https://modthesims.info/wiki.php?title=GLOB). The OBJD page's field table is mostly pictures, so only the
    fields named in its text could be read.
  - HystericalParoxysm, [How to make Walls, Floors, and Ground Cover](https://modthesims.info/showthread.php?t=147840)
    (Mod The Sims, 2006, updated 2007-2008; the HomeCrafter tutorial).
  - tiggerypum, [How to find your poly count and what is reasonable](https://modthesims.info/showthread.php?t=230733)
    (Mod The Sims, 2007).
  - The SimPE wiki (`wiki.simpe.ca`) didn't answer, and the Mod The Sims wiki has no page on object cloning.

OBJD positions below are **16-bit word numbers counted after the 64-byte name**, as the SimsWiki page writes them
(byte = 64 + 2 x word). This was checked: the GUID that `ccscan` reads at byte 0x5C is word 0x0E. The price at word
0x12 is 180 for "Painting - Vertical - Bella".

## 1. Wall and floor coverings

### 1.1 What one is (exact)

A covering is three resources, linked by name:

1. **A catalogue entry**: a property set of type 0xCCA8E925 (`ccscan.T["XOBJ"]`) with `type` "wall" or "floor".
   All 2,329 of the game's (1,517 walls, 812 floors) are XML `cGZPropertySetString` with these keys:

   | Key | Kind | What it holds |
   |---|---|---|
   | `type` | text | `wall` or `floor` |
   | `name`, `description` | text | Catalogue name and text, XML-escaped (`&quot;`) |
   | `guid` | uint32 | The covering's GUID. Lots name floors and walls by it (Studio's lot floors, 10 Dec 2026) |
   | `cost` | uint32 | Price per wall section or floor tile: walls mostly 3-12, floors mostly 2-16 |
   | `material` | text | The material's name (`wall_..._base`, `floor_...`), without `_txmt` |
   | `subsort` | text | Walls: wallpaper, paint, paneling, poured, siding, brick, tile, masonry, other. Floors: carpet, tile, stone, lino, brick, wood, other, poured |
   | `surfacetype` | text | Floors' footstep sound: cpet, marble, cment, lino, wood, grass, gravel, wdeck. Empty on walls |
   | `routingcost` | float | Floors 1 or 0.5 (a few 4); walls 0 |
   | `showincatalog`, `deprecated` | uint32 | 1 and 0 on all but a handful |
   | `version` | uint32 | 2 (1 on 201 older ones, which also lack the next two keys) |
   | `nicenessmultiplier`, `crapscore` | float | 1 and 0 on nearly all |
   | `brightness` | uint32 | 5 on every one |
   | `resourcerestypeid`, `resourcegroupid`, `resourceid` | uint32 | The entry's own type, group and instance |
   | `stringsetrestypeid`, `stringsetgroupid`, `stringsetid` | uint32 | A STR# (0x53545223) with the catalogue text; instance 123 (0x7B) on every one |
   | `filename` | text | An internal name (`001Hol_wall_holiday_bellagreen_k_wh`) |

   No price sort, product or thumbnail key exists. The catalogue's picture is drawn from the material (inferred: no
   thumbnail resource is linked).

2. **A material (TXMT)** named `<material>_txmt`, in the pack's `Sims3D` or `3D` packages (or beside the entry):
   - walls: type `Wallpaper` (602), `StandardMaterial` (568), `WallpaperBump` (294) or `BaseTextureMaterial` (53);
   - floors: type `Floor` on all 812, with `floorMaterialScaleU`/`V` (2.0 in the example) and usually
     `reflectStrength`. Thirty floors add a normal map (`stdMatNormalMapTextureName`).
   - Both name their picture in `stdMatBaseTextureName`, with addressing `tile`.

3. **A texture (TXTR)** under that name plus `_txtr`. Of all 2,329 (every one found):

   | | Sides | Format | Mip levels |
   |---|---|---|---|
   | Walls | 256 x 512 on 1,479; 4 x 4 on 20 (plain colours); a few 256 x 768, 256 x 514, 768 x 768 | DXT1 on 1,490; raw RGB 18; DXT3 9 | 10 on 256 x 512 |
   | Floors | 256 x 256 on 612; 512 x 512 on 145; 1,024 x 1,024 on 43; one 2,048 x 2,048 | DXT1 on 804; raw RGB 8 | 9, 10 or 11 (down to 1 x 1) |

   A wall texture is one wall section across and a storey high (Studio draws it so). A floor texture covers one tile
   at scale 1; `floorMaterialScaleU/V` of 2 suggests it spans more (inferred, not measured).

The game's own entries sit in `Catalog\Patterns\catpatterns.bundle.package` (one group, 0x4C8CC5C0, for all) and in
`Catalog\Bins\H05.bundle.package`, whose holiday coverings each have their own group with the entry, a STR#
(instance 0x7B), the TXMT and the TXTR. That is the layout a custom covering copies. The catalogue scripts
(`wallPatterns.txt`, `floorPatterns.txt`) are a second, older list by pattern name, used for a few named cases
(`blank` = `wall_wallBoard`; Studio's `_catalog_scripts`). A new covering doesn't need a line there (inferred: custom
coverings don't touch them).

### 1.2 What a minimal custom one needs

- **Exact, from the game's layout:** a 0xCCA8E925 entry with the keys above and a new `guid`, a STR# with its name
  and description, a TXMT of the right kind, and a power-of-two DXT1 texture with full mips (256 x 512 for a wall,
  256 x 256 or 512 x 512 for a floor).
- **Inferred (HomeCrafter tutorial):** HomeCrafter, Maxis' own tool, makes walls, floors and ground cover from
  bitmaps. Walls must be 256 x 512 ("Walls at 256x768 ... will show as grey for Mac users"); floors and ground cover
  256 x 256. Suggested prices: walls 1-10 (up to 20), floors 1-15. Its files work with "any EPs and just the base
  game". The output goes to `Downloads` with names starting `wall_`, `floor_` or `terrainPaint_`.
- **Inferred:** the material type a custom wall should use. The game uses `Wallpaper` and `StandardMaterial` about
  equally. `WallpaperBump` adds a bump map.
- **Within the tracker's own rules:** `cc_check` already allows TXMT, TXTR and STR#. The 0xCCA8E925 entry is a new
  kind for it (a property set like MMAT), and the `guid` is a new GUID the tracker makes up. See the open questions:
  the current rules say the tracker never adds an object GUID, and a covering's GUID may count as one.

Ground cover (terrain paint) is the other property set in the same bundles: type 0x4DCADB7E with `type`
"terrainPaint", 37 of them, cost 0 (exact).

## 2. Paintings and picture frames

### 2.1 How the game's paintings are made (exact)

- 274 objects have painting-like names ("Painting", "Poster", "Picture"...). Nearly all have function sort 0x20
  (decorative, section 3.2: 1,941 of 2,145 records across the packs' copies). Their semi-global group is
  `PaintingGlobals`, which 3,405 GLOBs name.
- **Most of the game's paintings can't be recoloured.** Each is its own object with its own model
  (`STR#` 0x85 "object models": `paintingVertical`, `paintingHorizontalLandscape` and so on), picture and all.
  "Painting - Vertical - Bella" has no object recolour (MMAT) at all.
- **41 painting objects have recolours**, 211 MMATs in all. Each MMAT names the object's GUID, its model and one
  part (subset); the recolour swaps that part's material. The part that is the picture is called `painting` (10
  objects), `canvas`, `poster`, `surface`, `mask`, `relief`, `tapestry` and others. Some add a `frame` part. The
  picture's texture:

  | Picture shape | Sides seen | Examples |
  |---|---|---|
  | Square | 256 x 256, 512 x 512 | Canvas Bohemian, Sunset, Large Comic, Large Metro |
  | Portrait | 256 x 512, 128 x 256 | Fantasy Tapestry, AtomicAgeKids, posters |
  | Landscape | 512 x 256, 256 x 128, 1,024 x 256 | Sophisticated Metro, Gearhead, AtomicAge |

  DXT1 (105) or DXT3 (56, for parts with see-through edges), with full mips.
- Base game paintings with recolours: only Central Asian Wall Tapestry, China Mask and Neon Flamingo. The rest come
  with packs (University to Apartment Life). A painting from a photo therefore needs a pack, or a new object (3.4).

### 2.2 What a painting recolour needs (exact, from `studio/furniture.py`)

The same as the furniture colours Studio already makes (passed in game on 12 Dec 2026): a TXTR of the picture, a TXMT
copied from the part's material with the new texture's name, and an MMAT copied from the game's own for that part
with the new material, a new family and `defaultMaterial` false. Nothing new is needed in the writer; the only new
work is cropping a photo to the part's shape. `furniture.py` offers only parts with no states (object state -1),
which covers every painting part above.

## 3. Copying an object by what it does

### 3.1 Where the parts are (exact)

Each object in an `objects.package` has its own group (0x7Fxxxxxx; the base game's 3,314 objects use 1,583 groups,
since a multi-tile object shares one). "Painting - Vertical - Bella" (group 0x7F292E88) holds:

| Resource | Instance | What |
|---|---|---|
| OBJD | 0x41A7 | The object record |
| OBJf | 0x41A7 | Its function table (same instance as the OBJD, as for every object) |
| NREF (0x4E524546) | 0x41A7 | Its name, `Painting_Vertical` |
| CTSS | 0x07D0 | Catalogue name and description (OBJD word 0x29) |
| SLOT | 0x0080 | Slots (OBJD word 0x14) |
| STR# | 0x0085 | Its model's name, `paintingVertical` |
| GLOB | 0x0001 | Its semi-global group's name, `PaintingGlobals` |
| BHAV | 0x1000, 0x1001 | Its own code: "Function - Init", "Function - Main" |
| BCON | 0x1001, 0x1002 | Tuning: view and critique |
| FWAV (0x46574156) | 1-5 | Sound names |

The interactions themselves (TTAB, and most code) are in the **semi-global group**: its group number is
`CRC24(name in lower case) | 0x7F000000` (SimsWiki GLOB page; `ccscan.crc24`). This was checked on 1,693 of the
base game's 1,710 objects with a GLOB: the group is in the same package. Its TTAB is found through OBJD word 0x07
in the object's own group for 769 objects and in the semi-global group for 402. For 920 (mostly objects with no
menu of their own: memories, templates, effects) it is in neither (exact, base game).

The model (CRES, SHPE, GMND, GMDC, TXMT, TXTR) lives in the 3D packages by name, not by group, and object recolours
(MMAT) in the Catalog packages by object GUID.

### 3.2 OBJD fields that decide what an object is

Exact (counted) unless marked:

| Word | Field | What was found |
|---|---|---|
| 0x00 | Version | 0x008B on base game objects (SimsWiki: 0x008C with packs; not counted) |
| 0x07 | Interaction table (TTAB instance) | Resolves in the object's own or semi-global group (3.1) |
| 0x09 | Object type | 4 = object on nearly all furniture; others from SimsWiki: 2 person, 5 architectural support, 7 Sim type, 8 doors and arches, 9 windows, 10 stairs, 13 vehicles, 14 outfit, 15 memory, 16 template, 19 tiles (inferred) |
| 0x0B | Multi-tile sub-index | 0xFFFF on single and master objects (SimsWiki); each tile of a multi-tile object is another OBJD in the same group, its lead object at word 0x3F |
| 0x0E-0x0F | GUID | The object's own (the low word first) |
| 0x12 | Price | Simoleons: 180 for Bella, 615 for "Chair - Dining - Club"; 0 on unbuyable and sub-tile objects |
| 0x14 | SLOT instance | Found in the object's group for 1,966 of 1,967 objects that set it |
| 0x15-0x16, 0x17-0x18 | Diagonal and grid-aligned GUIDs | Doors and windows point at their diagonal versions (1,715 and 1,643 records) |
| 0x1D-0x1E | Original GUID (likely) | The object's own GUID on 98,666 of 108,650 records; another object's on 9,827 (NPCs point at "TemplatePerson") |
| 0x27 | Room sort | A bit per room. The bits agree with SimPE's labels: kitchen 0x01 (tables), bedroom 0x02 (beds), bathroom 0x04 (plumbing), living 0x08 (seats), outside 0x10, dining 0x20, misc 0x40, study 0x80, kids 0x100. Paintings mostly 0xAA. Labels inferred, bits exact |
| 0x28 | Function sort | Seating 0x01 (1,661 seat records), surfaces 0x02 (1,805 tables), plumbing 0x10 (484 toilets, showers, tubs and sinks), decorative 0x20 (1,941 paintings), misc 0x40, lighting 0x80 (1,668 lamps), hobbies 0x100. Appliances 0x04 and electronics 0x08 by SimPE's labels (inferred) |
| 0x29 | Catalogue strings (CTSS instance) | 0x07D0 on nearly every object; found in its group for 1,175 |
| 0x2D | Niceness multiplier | 0x0190 on decorative objects, 0x0064 otherwise (SimsWiki); 0x0190 on Bella |
| 0x40, 0x41 | Pack flags | Section 5 |
| 0x46-0x47 | A "master" object's GUID | Another object's on 98,816 records: dining chairs point at "Chair - Dining - Club", paintings at "Painting - Square - Blobs", Sims at "TemplatePerson". Likely the object it was cloned from, for its shared code. Meaning **inferred** |

Comfort, hunger, fun and the other motive values are **not in the OBJD**. They are in the TTAB's motive
advertisements (SimsWiki TTAB: each interaction has a minimum, a delta and a personality type per motive) and in the
BCON tuning the BHAVs read. So a copy keeps its original's comfort and fun as long as it keeps the original's TTAB
and code.

### 3.3 Slots (exact, with research E5)

- OBJD word 0x14 names the object's SLOT (instance 0x80 for Bella). Every pack's `objects.package` has 1,600-3,100
  SLOT resources.
- A slot is a routing slot (where a Sim stands or sits), a container slot (where an object goes on it) or a target
  slot (SimsWiki SLOT). Its place comes either from its own X/Y/height numbers or, when "Expect Bone Info" is 2, from
  a bone of the model: the bone's name is entry N of the object's STR# 0x90 (SimsWiki SLOT int 9; research E5
  checked 759 of 760 objects).
- **So a new shape keeps its slots working if its model has bones with the same names, in the same place relative to
  the object** (inferred from the above, not tried in game). Slots that use numbers instead of bones stay where they
  were, whatever the shape. A made table must keep its container slots' bones where its top is. A made chair must
  keep its routing slot (where a Sim sits) at the seat's height, or Sims will sit in the air.

### 3.4 What a copy needs new so it doesn't clash

Exact from the game's own layout; the steps are **inferred** (no public cloning page could be read; SimsWiki OBJD:
"The Object Data Editor is the place where you allocate a new unique GUID to an object you have cloned"):

| Item | New? | Why |
|---|---|---|
| GUID (word 0x0E) | **New** | Lots, MMATs and the catalogue know an object by it |
| Diagonal and grid-aligned GUIDs | New, or 0 | They point at the original's versions |
| Original GUID (word 0x1D) | Unsettled | The game's own clones keep their own GUID here; whether a custom clone should keep the original's is open |
| Master GUID (word 0x46) | Keep the original's | So the copy uses the same shared code (inferred) |
| Group | **New** | Every object has its own; the tracker uses 0x1C050000 for scene files, but an object's own resources need a group of their own (open question) |
| OBJD, OBJf, CTSS, SLOT, STR# 0x85 and 0x90, NREF | Copied into the new group | Same instances, so the OBJD's words still resolve |
| GLOB | Copied unchanged | Keeps the semi-global group, and so the original's interactions, comfort and fun |
| BHAV and BCON in the object's own group | Copied, or the object won't initialise | They are the object's own code ("Function - Init", "Function - Main"). The tracker's rules forbid writing BHAVs today |
| Model (CRES, SHPE, GMND, GMDC), TXMT, TXTR | New names | `##0x1c050000!s2t_...` as the tracker already names them |
| STR# 0x85 | Names the new model | The OBJD's model list |

The catch for the tracker: **an object copy needs code resources (BHAV, BCON, OBJf, TTAB in its own group)**, which
`studio/README.md`'s "No behaviour" rule forbids. A recolour (section 2) needs none.

## 4. Limits

- **Textures (exact, the game's own):** walls 256 x 512; floors up to 1,024 x 1,024 (one at 2,048); paintings up
  to 512 x 512 (one at 1,024 x 256); all power-of-two sides apart from a handful (256 x 768, 256 x 240, 240 x 238),
  DXT1 or DXT3 with full mips.
- **Textures (inferred):** walls in any size other than 256 x 512 show grey on the Mac version (HomeCrafter
  tutorial). Very large textures (2,048 and up) are a known cause of "pink flashing", the game running out of
  texture memory (the r/sims2help wiki, already used by `ccscan.BIG_TEXTURE`). The tracker's own limit is 1,024
  (`cc_check`), which every game covering and painting meets.
- **Meshes (exact, the game's own):** 2,686 object meshes (GMDC) in the 3D object packages: median 228 triangles,
  90 % under 1,386, 99 % under 6,315, the largest about 20,500 (a locator model). The tracker's own limit is
  20,000 (`cc_check`).
- **Meshes (inferred):** "aim for 800 poly or less per tile that the object takes up". A count "twice Maxis amounts"
  is high but "perhaps justifiable" (tiggerypum, 2007).
- **Crashes:** nothing reliable found in public pages for build items. Known from the tracker's own research (G8)
  and `cc_check`: damaged packages, animations with bad data, and meshes whose bones or weights don't add up. The
  same checks cover made objects.

## 5. Which objects need which packs

- **Where an object ships (exact):** each pack's `objects.package` holds its own objects and repeats every earlier
  pack's. New objects per pack: base 3,314, EP1 734, EP2 850, EP3 630, EP4 935, EP5 1,357, EP6 1,424, EP7 781, EP8
  988, EP9 320. In this Legacy install, the stuff packs' folders add none that EP4 to EP9 lack: their objects are
  already in the expansion packs' files.
- **How an object says so: OBJD words 0x40 and 0x41 (exact, counted on the objects each pack adds):**

  | Pack | Flag | Objects it adds with that flag |
  |---|---|---|
  | Base game | none (0x0000 0x0000) | 3,314 of 3,314 |
  | University (EP1) | 0x0001 or 0x0002 in word 0x40 | 503 and 74 (157 with none) |
  | Nightlife (EP2) | 0x0004 | 837 of 850 |
  | Open for Business (EP3) | 0x0008 | 606 of 630 |
  | Family Fun Stuff / Glamour Life Stuff | 0x0010 / 0x0020 | 71 and 132 (in EP4's files) |
  | Pets (EP4) | 0x0040 | 698 of 935 |
  | Seasons (EP5) | 0x0080 | 1,355 of 1,357 |
  | Bon Voyage (EP6) | 0x0400 | 1,420 of 1,424 |
  | FreeTime (EP7) | 0x2000 | 778 of 781 |
  | Apartment Life (EP8) | 0x0001 in word 0x41 | 969 of 988 |
  | Mansion & Garden (EP9) | 0x0002 in word 0x41 | 320 of 320 |

  The SimsWiki table (base 0x0001, University 0x0002, ...) is one bit off from what the files show for University,
  and the files have both bits on University's objects. Which bit University itself means is **open**. The rest
  match a bit per pack.
- **Coverings have no pack field (exact):** the 0xCCA8E925 entry has no product key, and HomeCrafter's coverings
  work in any game (inferred, tutorial). A custom wall or floor made from a photo needs no pack at all.
- **What a player without the pack sees** (an object whose flags or semi-global group they lack) isn't stated in any
  page read: in-game test or decompiled code.
- **A recolour needs whatever its object needs:** 38 of the 41 recolourable paintings come with packs (section 2.1).

## Open questions for the plan chat's research session

Each needs the decompiled code or an in-game test on the Legacy copy:

1. **Covering GUIDs.** Is a made wall or floor's `guid` an "object GUID" under the tracker's rule that it never adds
   one? It must be new and must not clash with the game's 2,329 or Downloads'. Needs the owner's decision more than
   research.
2. **A minimal custom covering.** Does the game list and draw one with only the entry, STR#, TXMT and TXTR in a
   Downloads package, in group 0x1C050000? Which TXMT kind (`Wallpaper` or `StandardMaterial`) should a wall use? An
   in-game test, as for each Studio kind.
3. **The catalogue picture** for a custom covering: drawn from the texture (likely), or from a resource the game's
   bundles don't show?
4. **Painting from a photo**: of the 41 recolourable paintings, only 3 are base game. Is a pack-only painting fine,
   or does the Lot maker need a new painting object (and so code resources)?
5. **Object copies need code resources** (BHAV, BCON, OBJf and the TTAB in the object's own group). The "No
   behaviour" rule forbids them. Is copying them unchanged from the game's object allowed? An owner decision, then
   an in-game test.
6. **OBJD words 0x1D (original GUID) and 0x46 (master GUID)**: confirm their meaning and what a clone should hold.
   Decompiled code or SimPE's source.
7. **The University pack flag**: 0x0001 or 0x0002 in word 0x40? Also what the game does with an object whose pack
   is missing (hidden from the catalogue, removed from lots, or shown).
8. **Slots on a new shape**: does a made chair's routing slot follow the new mesh's bones? In-game test with one
   chair.
9. **TTAB lookup for 920 objects** whose word 0x07 resolves in neither group: does the game also look in a global
   group, or do they really have no menu? Decompiled code.
10. **Texture sizes the game accepts**: does a 512 x 1,024 wall or a 2,048 floor draw (the game has one 2,048 floor)?
    The tracker keeps 1,024 as its limit either way.
