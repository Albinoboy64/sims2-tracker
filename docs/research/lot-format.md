# How The Sims 2 stores lots

Research for the Lot maker (phase 6), 13 Dec 2026. Reading only: no code was changed, nothing was downloaded and the
game wasn't run. It sets what public modding documentation says beside what the tracker's code already reads.

Each point is marked:

- **exact**: stated in documentation, or read from the code or a file, with the source;
- **inferred**: my reading, with the reason;
- **community**: players' or tool authors' reports;
- **not found**: needs the game or its decompiled code (collected at the end under "Open questions").

## Sources

- Mod The Sims wiki, [List of formats by name](https://modthesims.info/wiki.php?title=List_of_Formats_by_Name) and
  the [LOT page](https://db.modthesims.info/wiki.php?title=LOT). Called "MTS formats" and "MTS LOT" below.
- SimPE's own type list, `fullsimpe/__Data/tgi.xml`, and its Sims2Pack reader and writer,
  `fullsimpe/SimPe Sims2CommunityPack/Sims2CommunityPack.cs`, in
  [frankwilco/SimPE](https://github.com/frankwilco/SimPE) (GPLv2). Read for understanding only; nothing is copied
  here. Called "SimPE types" and "SimPE S2CP".
- [Sims2Pack Clean Installer manual](https://sims2pack.modthesims2.com/index.php?page=4) (Mootilda).
- [LotCatalog Refresh Project](https://db.modthesims.info/d/667821/) on Mod The Sims (lot bin layout as a modder
  ships it).
- The Sims Wiki, [Avoiding corruption](https://www.thesimswiki.com/wiki/Game_guide:Avoiding_corruption).
- EA forums: [Legacy crash on a custom beach lot](https://forums.ea.com/discussions/the-sims-2-en/the-sims-2-legacy-collection-crashes-on-empty-beach-lot/11881195).
- The owner's research notes (`TS2Anthropometry\notes`): `end_e5_lot_object_slots.md` ("E5"),
  `end_e9_savedsim_cc_dependency.md` ("E9"), `r7_save_write_order.md` ("R7"), `end_research_summary.md` (E8 row).
- This repo at main: `studio/studio_server.py` (lot readers), `hoodmap.py`, `ccdeps.py`, `dbpf.py`,
  `studio/STAGE_LEDGER.md`.
- One Sims2Pack already on the PC, the reference saved Sim downloaded on 10 Dec
  (`Desktop\Claude\downloads\savedsim-reference\extracted`): only its header was read, to check the layout.

Where the MTS list and SimPE's list give different names for one type, both are shown.

## 1. The lot package

A placed lot is one DBPF package, `<hood>\Lots\<hood>_Lot<n>.package` (exact: `_lot_files` in
`studio_server.py`). The neighbourhood package holds a second description of each lot (see 1.2).

### 1.1 Resources a lot package holds

| What | Type ID | Names (MTS / SimPE) | What the tracker knows |
|---|---|---|---|
| Lot definition | 0x6C589723 | LOT "Lot Definition" / LOTD | Layout in MTS LOT (see 1.2). Not read by the tracker. **exact** (docs) |
| Floor heights per level | 0x2A51171B instance 1 | 3ARY "3D Array" | `cc3DArray`: width, height, levels (u32), then a float per grid corner per level, corner (x, y) at `x * height + y`. **exact** (`lot_levels`) |
| Floor coverings | 0x2A51171B instance 0 | 3ARY | Four u16 per tile (its quarters: the x-1, y+1, x+1, y-1 edges), 0 = no floor. **exact** (`lot_tiles`, `lot_floor_parts`) |
| Number → name maps | 0xCAC4FC40 | SMAP "String Map" | `cStringMap`. Instance 0xE: floor numbers → catalogue GUID in hex or material name. Instance 0xD: wall pattern numbers, same idea. **exact** (`_string_map`, `LOT_FLOOR_MAP`, `LOT_WALL_MAP`) |
| Wall graph | 0x0A284D0B | WGRA "Wall Graph" | `cWallGraph`: header of 9 ints (the third is the lowest level, -1 with a pool level, else 0), nodes (id, x, y, level), a list, then walls (id, node, room, node, room). **exact** (`_wall_graph`, `_lowest_level`) |
| Wall layer | 0x8A84D7B0 | WLL / WLAY "Wall Layer" | `cWallLayer`: count, then (wall id, type, left pattern u16, right pattern u16); 0xFFFF = none. A fence puts its catalogue GUID where a wall puts its type. **exact** (`_wall_layer`) |
| Fence posts | 0xAB4BA572 | FPL / FPST "Fence Post Layer" | Not read by the tracker. **exact** (docs, name only) |
| Roofs | 0xAB9406AA | ROOF | Version, count, then entries of 36 / 40 / 44 bytes for versions 1 / 2 / 3 (corners, level, pattern GUID at byte 32). **exact** (`lot_roofs`) |
| Ground paint names | 0x4B58975B | TMAP "Lot or Terrain Texture Map" / LTTX "Lot Texture" | Base texture name, then each paint layer's texture name. **exact** (`lot_paints`) |
| Ground paint blends | 0x6B943B43 instance 0x5CBC + k | 2ARY "2D Array" / LOTG "Lot Terrain Geometry" | `cc2DArray` per paint layer, one byte a quarter tile, (4w + 1) × (4h + 1), x major. **exact** (`lot_paint_map`) |
| Terrain heights | not found | | The tracker takes heights from 0x2A51171B instance 1 (level 0 or 1 is the ground) and the stand-in model. Whether a separate terrain record exists: **not found** |
| Pools | 0x0C900FDB | POOL "Pool Surface" / unnamed in SimPE | Not read by the tracker. **exact** (MTS name only) |
| Placed objects | 0xFA1C39F7 | OBJT "Singular Lot Object" | One `cObject` record per placed object: model name, materials, position and turn, then a node pose list. See section 5. **exact** (`lot_object_record`, E5) |
| Object state | 0x584F424A (XOBJ), 0x584D544F (XMTO) | "Object Class Dump" / "Object XML", "Material Object?" | SimAntics state, same instance as the object record; container id and slot number in its int16 array. **exact** (E5, `lot_state_slot`) |
| Object list | 0x6F626A74 | MOBJT "Main Lot Objects" / OBJT | Every object kind the lot has loaded: GUID, name, GUID again. Lists kinds that may have been sold since. **exact** (`ccdeps.py`) |
| Object ids | 0x4F626A4D | ObJM "Object Metadata" / OBJM "Object Material?" | E5 tried mapping object ids through it and got worse matches than the plain instance rule. Its role: **not found** |
| Lights | 0xC9C81B9B, 0xC9C81BA3, 0xC9C81BA9, 0xC9C81BAD, 0xAC06A676, 0x6A97042F, 0xAC06A66F | LGHT (ambient, directional, point, spot), draw state, environment cube, linear fog | MTS and SimPE swap the names of 0xC9C81B9B and 0xC9C81BA3 (ambient / directional). **exact** (docs disagree) |
| Light overrides | 0xADEE8D84 | NLO "Light Override" | **exact** (SimPE name only) |
| Level information | 0xED534136 | LIFO | MTS lists it as "Level Information"; SimPE's code uses it as the `cLevelInfo` block of a texture. Which one a lot uses: **inferred** texture (SimPE's wrapper), not checked in a lot |
| Stand-in model (imposter) | 0xAC4F8687 (GMDC) and 0x1C4A276C (TXTR) | | Low-detail mesh and textures the neighbourhood view draws. **exact** (`hoodmap.lot_from_above`) |
| Lot pictures | 0x856DDBAC, group 0xFFFFFFFF | IMG / JFIF | JPEGs; the last by instance is the 300 × 300 street view with the roof on. **exact** (`hoodmap.lot_picture`) |

Rooms and routing: neither list names a resource for them, and the wall graph carries a room number on each side of
each wall. **inferred**: rooms are kept only as those numbers, and routing is worked out by the game (see 2).

### 1.2 Lot description: two copies

- **In the lot package**, 0x6C589723 (MTS LOT, **exact**): 64-byte file name; version (6, 7 Bon Voyage, 8 Free Time,
  11 Apartment Life); two DWORD sizes; lot type byte; roads byte (bits: 1 left, 2 top, 4 right, 8 bottom); rotation
  byte (0-3, "the sun's corner"); flags DWORD (0x02 has house, 0x08 remove furniture after eviction, 0x10 hidden);
  name and description as 7-bit-length strings; a counted block; then version-dependent fields (apartment count and
  rents in version 11).
- **In the neighbourhood package**, 0x0BF999E7 (MTS "LDEF", SimPE "LTXT", MTS calls the same layout DESC, **exact**):
  the same fields with u32-length strings, plus the lot's corner in the neighbourhood, elevation, lot number and
  road side. The tracker reads it in `hoodmap._lot`.
- Lot types (both, **exact**): 0 home, 1 community, 2 dorm, 3 Greek house, 4 secret society, 5 hotel, 6 secret
  vacation lot, 7 hobby lot, 8 apartment base, 9 apartment sub-lot, 10 magic realm lot.

### 1.3 How they refer to each other

- **By number within the lot** (exact): the floor and wall tables hold small numbers; the string maps turn them into
  catalogue GUIDs in hex or material names; the game's catalogue (0xCCA8E925, roofs 0xACA8EA06, fences 0x2CB230B8)
  turns GUIDs into textures and models.
- **By catalogue GUID** (exact): roofs and fences name the GUID straight away.
- **By instance** (exact, E5): an object record and its state record share an instance; field 11 of the state array
  is that instance; field 2 names the container's instance.
- **By model name** (exact): the object record names its model and materials as text, not by key.
- **By lot number** (exact): the lot package's file name carries the lot number, which is the instance of its
  0x0BF999E7 record in the neighbourhood package.

## 2. What the game works out itself

Public documentation doesn't say this directly. What can be said:

- **Rooms**: **inferred** rebuilt from the wall graph. Each wall stores the room on each side, so the game must
  number rooms when walls change; whether it trusts stored numbers on load is **not found**.
- **Routing**: **inferred** worked out at load. No routing resource is named in either type list, and objects carry
  routing slots in their own SLOT resources (E5), not in the lot.
- **Lighting**: **inferred** mostly worked out. Light records exist in the lot (1.1), but which are written per lot
  and which come from the game is **not found**. The time-of-day light states are the game's (E3 in the research
  summary).
- **Slotted objects' place**: **inferred** worked out at load from container and slot; the stored lot-space copy goes
  stale in 444 of 1,663 cases (E5).
- **Stand-in model and pictures**: **inferred** made by the game when the lot is saved, as players see a lot's
  picture update after a save. Whether a lot without them loads, or gets them made on placing: **not found**.
- **Object list (0x6F626A74)**: **inferred** rebuilt by the game; it lists every kind loaded, controllers included
  (`ccdeps.py`), which looks like a load-time cache.

Must be right in the file (**inferred**, as nothing else holds them): floor heights, floor and wall tables with their
string maps, the wall graph and layer, roofs, ground paint, object records and their state records, the lot
definition.

## 3. The lot bin

- **Folder** (community, LotCatalog Refresh Project and tutorials): lots in the bin are `LotCatalog\cx_<8 digits>.package`
  in the game's user folder (`Documents\EA Games\<edition folder>\LotCatalog`). The game's own starting lots are
  copied from the install's lot catalogue into a new save folder; the Refresh Project ships both a "Documents"
  LotCatalog and a "Program Files" one. Modders number their own above the shipped ones ("any number greater than
  cx_00000063").
- **Edition folders** (exact, `discovery.py`): user folders are found under `Documents\EA Games` (and
  `Documents\Electronic Arts` for some Legacy installs): `The Sims 2` for the disc game, `The Sims 2 Legacy` for the
  Legacy Collection, and the Ultimate Collection's own folder. **inferred**: `LotCatalog` sits in each of them; not
  checked on this PC, as the brief rules out touching the game's folders.
- **What makes one entry**: **inferred** one package per lot, the same kind of package as a placed lot, with the
  pictures (0x856DDBAC) inside it. No separate thumbnail file is mentioned in any source.
- **Thumbnail**: **inferred** the game's own picture made when the lot is saved or binned (1.1, "Lot pictures").
  Modders replace it with their own JPEG (the Refresh Project's labelled thumbnails), which fits it being an image
  resource in the package.
- **Binning an occupied lot** (community, Avoiding corruption): it makes stub character files for the family and Sims
  tied to them, and placing that lot elsewhere copies the stubs.
- Where the game's install keeps its own shipped lots per pack, and the exact Ultimate Collection folder name:
  **not found**.

## 4. Sims2Pack

### 4.1 Layout (exact)

Read from SimPE S2CP and checked against the reference file's header:

1. 18 bytes of ASCII, `Sims2 Packager 1.0` (SimPE writes `Sims2 Packager x.1` when its own compression is used).
2. A little-endian int32: the offset where the first packed file starts, which is 22 + the XML's length. In the
   reference file it's 823; its low byte is 0x37, so the header reads as "Sims2 Packager 1.07" in a text viewer.
3. The XML manifest, UTF-8.
4. The packed files, one after another, each a whole DBPF package, at the manifest's `Offset` from the end of the
   XML.

### 4.2 Manifest (exact)

From the reference file (a saved Sim, made by the game's own packager):

```xml
<Sims2Package type="Sim">
  <ArchiveVersion>1</ArchiveVersion>
  <GameVersion>2141707388.153.1,2141707388.182.1</GameVersion>
  <CodeVersion>17</CodeVersion>
  <PackagedFile>
    <Name>…</Name> <Length>…</Length> <Type>sim</Type>
    <Identifiers> <Crc>(32 hex)</Crc> <Guid>(32 hex)</Guid> <Version>0</Version> </Identifiers>
    <Offset>0</Offset> <DisplayName/> <Description/>
  </PackagedFile>
</Sims2Package>
```

- `GameVersion` lists one entry per installed product; **inferred** these are what the installer compares with the
  player's packs.
- Lot Sims2Packs carry named files such as `lotSegmentForUpload` (the lot), `familySegmentForUpload` (a household) and
  `Persons` (its Sims), plus "Game object" files for custom content (community, Clean Installer manual). The `Type`
  values used for lots and objects: **not found** in a real file.

### 4.3 Dependencies

- The game's own manifest has **no dependency list** (exact, reference file). It bundles the custom content inside
  as extra packaged files instead (community, Clean Installer manual; E9 §3).
- SimPE's "Sims2 Community Pack" adds a `<Sims2CommuniytExt>` block (spelt so) per file with author, title,
  `GlobalGUID` and a `<Dependency>` list of `PackagedFile` entries (name, GUID, optional). This is SimPE's extension,
  not the game's (exact, SimPE S2CP).

### 4.4 What the game's installer checks

- **not found** in public documentation. The Clean Installer marks known hacks and duplicates itself; what the
  game's own installer refuses (missing packs, a lot already installed) needs the game or code.
- The Legacy Collection has no installer of its own for Sims2Pack files (exact, `gamemods.py`, Clean Installer
  entry).

## 5. Objects on a lot

All **exact** from E5 and `lot_object_record` unless marked.

- **Which object**: the object record (0xFA1C39F7) names the model (`cObject` name, 7-bit-length string) and the
  materials per mesh group. The object's GUID is not in it; **inferred** it is in the state record or found through
  the model, not settled.
- **Position and turn**: 7 floats after the material list: x, y, z, then a quaternion. Version 17 and later keep one
  material list; versions 15 and 16 (base-game lots) keep a list per name.
- **Node poses**: after the 7 floats, every node of the model (`<name>_objt`, slots, routes, lights) with 7 floats,
  each relative to its parent node.
- **Level**: **inferred** from z against the floor heights (the tracker does this). A stored level field: **not
  found**.
- **Slot or parent**: in the state record (XOBJ/XMTO, same instance): field 2 container id, field 3 slot number
  (-1 none), field 11 own id, field 19 lead tile id. A slotted object stores (0, 0, 0) in its own 7 floats. Slot
  number → bone comes from the container's SLOT (0x534C4F54) and STR# 0x90.
- **Its own data**: the rest of the state record's int16 array (labels in the game's text list 0x008D). Which fields a
  new object needs set: **not found**.
- **Clones told apart**: **inferred** by GUID. A cloned object has its own OBJD GUID, and the lot's object list
  (0x6F626A74) lists GUIDs, which is how `ccdeps.py` finds custom objects on a lot. How the game reacts to a GUID it
  can't find on load: **not found** (players report missing objects vanish).

## 6. Units

- **Tile**: 1 game unit = 1 metre, a wall section is one tile long. **exact** (the code draws walls a tile across and
  a fence rail is a tile long, `lot_wall_parts`, `lot_fence_parts`).
- **Storey**: 3 m from floor to floor. **exact** (`lot_levels` comment, the 3.0 fallback in `lot_wall_parts`), read
  on the Legacy copy's lots.
- **Foundation**: 0.75 m on the Legacy copy's lots. **exact** (`LOT_FOUNDATION` comment). Other foundation heights
  (two-step foundations from mods): **community**, not measured.
- **Lot sizes**: a lot of W × D in the game's naming is 10W × 10D tiles; the neighbourhood is 128 × 128 tiles of 10
  world units. **exact** (`hoodmap.py`). The stand-in model leaves out a 10-tile strip on the street side (exact,
  `hoodmap.py`), so **inferred** the 10-tile road strip belongs to the lot's grid but isn't buildable.
- **Grid**: the floor-height table has one more corner than tiles each way. **exact** (`lot_floor_parts` reads
  corners at x + 1, y + 1).

## 7. Known traps

- **A damaged header or index**: the game leaves the package out rather than crashing. **exact** (E8). Bad contents
  (meshes, scene graphs) are what crash.
- **Deleting a lot file by hand** leaves half a lot: the lot lives in both the `Lots` folder and the neighbourhood
  package. **community** (Avoiding corruption). A Lot maker must never write into a neighbourhood.
- **Sim references in lots**: lot sharers clean lots with LotCleaner and LotCompressor first, "or you risk
  contaminating future save files with old sim references". **community** (LotCatalog Refresh Project). A made lot
  should carry no Sim, family or memory references.
- **Binning an occupied lot** makes stub character files. **community**. A made lot should be empty.
- **Missing custom content**: the lot's object list keeps GUIDs of kinds that may be gone; **inferred** objects whose
  GUID isn't installed are dropped on load. Removing custom content in use is on the community's corruption list
  (E9 §2).
- **Lot size against the spot**: the Legacy Collection crashed placing custom or large lots on beach lots in
  Belladonna Cove; EA says a patch fixed it. **community** (EA forum).
- **Saving while the file is held open**: the game's rename fails and that package goes unsaved. **exact** (R7). The
  Lot maker must write to the bin only with the game closed.
- **Stairs**: shipped lots have had staircase errors (the Cape Cod house fixed in the Refresh Project); **community**.
  Stairs and their tiles are not covered by this note.

## Open questions for the game or the decompiled code

1. Which lot resources the game rebuilds on load or placing (rooms, routing, lights, the object list 0x6F626A74, the
   stand-in model, pictures), and whether a lot missing any of them loads.
2. What 0x4F626A4D (ObjM) holds and whether a lot needs it.
3. Which light record types a lot package holds, and which of 0xC9C81B9B / 0xC9C81BA3 is ambient.
4. Where the placed object's GUID is kept (state record field, or through the model), and which state fields a new
   object needs.
5. The pool record 0x0C900FDB, the fence post layer 0xAB4BA572 and the lot definition 0x6C589723's counted block.
6. Whether terrain height on a lot has a record of its own besides the floor-height table.
7. The lot bin: the folder name for each edition (Ultimate Collection especially), whether `cx_` numbers must be
   unique or in order, and what the game does with a gap or a clash.
8. What the game's Sims2Pack installer checks, and the `Type` values it uses for a lot and its objects.
9. Whether a binned lot keeps a link to the neighbourhood it came from, and what placing it rewrites.
