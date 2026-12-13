# Hand-back: reading and writing Sims2Pack files (brief 7)

Branch `handover/sims2pack`. Only new files: `sims2pack.py`, `tests/test_sims2pack.py` and this note. Nothing in the
app calls the module yet.

## What's done

- `sims2pack.read(path) -> Pack`: the header, the manifest (kind, GameVersion, ArchiveVersion, CodeVersion) and each
  packed file (name, type, length, offset, Crc, Guid, Version, DisplayName, Description). The packages' bytes come
  from `PackedFile.read()` only when asked for, through `safefile.open_shared`. Before anything is used, every file
  is checked: it lies inside the pack, nothing overlaps, each starts with a whole DBPF header (`dbpf.header`), and
  each name is a plain file name (no folders, drive, `..`, device names such as `con`, or odd characters), since
  Phase 6 will install them under those names. A file that changes after reading is refused on `read()`.
- `sims2pack.write(path, pack)`: the manifest in the game's own layout (LF line endings, two-space indents, CDATA
  for DisplayName and Description, no newline at the end), then the packages one after another. It checks the pack
  first (names, types, text XML can hold, every file a package, the limits), writes to a temporary file ending in
  `safefile.TEMP` next to the target and renames it into place. A failed write leaves the old file as it was, with no
  temporary file left behind. The same input always gives the same bytes.
- Errors are `dbpf.Damaged` (re-exported as `sims2pack.Damaged`) with a plain reason; limits use `why="limit"`.
  Limits: 1,000 files, 4 MB of manifest, 64 K characters in one value, 200 in a name, and 2 GB in all (the header's
  offset is a signed 32-bit number). A manifest that declares a document type is refused outright (no entity
  tricks).
- Unknown elements (such as SimPE's `Sims2CommuniytExt` block) are kept and written back.
- **Tests** (`py -B -m unittest test_sims2pack`, under a second): the game's exact layout read and written back byte
  for byte, read-write-read identical, a pack made from scratch with two files, odd text (`]]>`, `&`, `<`, accents,
  an emoji), the shorter layout other tools write, unknown elements kept, files out of order and bytes after the
  last, a file changed after reading, and each kind of damage: not a pack, cut off, wrong lengths and offsets,
  overlaps, junk and hostile XML, missing fields, unsafe names, duplicate names, a packed file that isn't a package,
  too many files, too big a manifest, plus what the writer refuses and a failed rename. The random-damage test runs
  360 seeded cases (cut, flipped, junk, a wrong header offset, changed numbers, junk in the manifest): each must give
  `Damaged` or read cleanly, within a second, and cut or junk ones must never read as whole. I also ran it under 20
  more seeds (7,200 cases): no failures.
- `RealPacks`, skipped unless `S2T_SIMS2PACK_SAMPLES` names a folder: every `.sims2pack` under it must read, its
  packages must open with `dbpf.Package`, and one in the game's layout must be written back byte for byte.

## Real files checked

Read-only, the game not running:

| File | Where | What it is | Result |
|---|---|---|---|
| `Toothless Joe.Sims2Pack` | `Desktop\Claude\downloads\savedsim-reference\extracted` (from 10 Dec) | A saved Sim, made by the game. Kind `Sim`, one file of type `sim`, 15 resources | Reads; package opens; written back byte for byte |
| `midcentury modern.Sims2Pack` | `Desktop\Claude\downloads\sims2pack-samples` (downloaded today) | A lot, made by the game. Kind `Lot`, one file `lotSegmentForUpload.sims` of type `Lot`, 2,903 resources, 18 GameVersion entries | Reads; package opens; written back byte for byte |
| `Wild Wanderlust Ranch_SP.Sims2Pack` | the same | A lot in a shorter layout from another tool (no ArchiveVersion, CodeVersion, Identifiers or DisplayName; Crc straight under PackagedFile). 1,235 resources | Reads; package opens; written back in the game's layout with the same content |

No other Sims2Pack is on this PC (searched the downloads folder, Documents, Downloads and the Legacy game folder).
**Not checked against an installer:** the Legacy Collection has no installer of its own, the Clean Installer isn't
on this PC, and the game wasn't launched. The reader's view matches the manifest's own lengths, and every package
opens with the tracker's DBPF reader.

## Format points the research didn't settle

1. **Crc and Guid.** 32 hex digits, equal to each other in both game-made packs, but **not** the MD5, SHA-1 or
   SHA-256 of the packed file, of the file without its header, of its index, or of its resources together. How the
   game works them out is still open. The writer keeps them as read. For a new file it uses the MD5 of the file's
   bytes, which is repeatable but may not be what the game expects. **Check in game** before Phase 6 relies on it: does
   the installer take a pack whose Crc doesn't match the game's own rule? The Clean Installer may use the Guid to spot
   duplicates.
2. **Types.** Seen: `Lot` for a lot's `lotSegmentForUpload.sims`, `sim` (lower case) for a saved Sim's package, and
   the root's `type` of `Lot` or `Sim`. Not seen in a real file: the types for bundled custom content, households
   (`familySegmentForUpload`) or the Sims of a lot (`Persons`).
3. **More than one file.** Every real pack here holds one file. That files follow each other in manifest order, with
   offsets counted from the end of the manifest, is from the research and the reader's checks, not from a real
   multi-file pack. A lot with custom content bundled would settle it (none of the two downloads had any).
4. **GameVersion.** One `2141707388.<n>.<m>` entry per product. The lot made with every pack listed 18, the saved
   Sim 2. What the installer does with them (refuse a pack listing a product the player lacks?) is unknown. The
   writer's default is the base game alone. The Lot maker should probably list only what the lot really needs.
5. **CodeVersion 17 and ArchiveVersion 1** in both game-made packs. 17 matches the lot format's object-record
   version that brief 1 noted (version 17 and later keep one material list), which may be no coincidence. Unsettled.
6. **The inner lot package** is DBPF 1.2 with index 7.2, as in the lot bin (brief 1). The tracker writes 1.1, so the
   same open question from brief 1 applies to lots inside a Sims2Pack.
7. **Choices of mine:** bytes after the last file are allowed and counted (`Pack.trailing`), not written back. Gaps
   between files are allowed. Overlapping files are refused (one region claimed twice could make an install much
   bigger than the pack). Names are compared without case for duplicates, as Windows would.

## What I'd change in existing files (not changed)

- `ccscan.py`: the Downloads check notes a stray `.sims2pack` by its name alone. With this module it could say what
  it holds (a lot, a Sim, custom content) and whether it's damaged.
- `docs/PARKED.md`: the in-game check of point 1, before the Lot maker's export is switched on.

## Downloads

With the brief's leave, into `Desktop\Claude\downloads\sims2pack-samples`, kept out of the repo, sources and hashes
in its `SOURCES.txt`. Fetched one request every 31 s (Mod The Sims' robots.txt), no search page. Five requests in all
(the downloads index, the Residential listing, three lot pages) and the two files:
- "Desert Midcentury Modern no CC" by barbieandkensims (https://modthesims.info/d/700908): zip 2,386,588 bytes, sha256
  `70c5ab8aae085782631d28b1344f167d9b11e2b3a7389fdadd025326fcb0b81c`.
- "Wild Wanderlust Ranch: A rarity of simplicity" by SimoleonPrincess (https://modthesims.info/d/701856): zip 626,298
  bytes, sha256 `1726309cdd16f3b68acc47108d886b72cbfbc3eef677c7b439c26f21e4caa149`.

Each creator's own terms apply (free to download; not to be re-uploaded). Delete the folder when the plan chat no
longer needs it.

## Surprises

- Two layouts exist in the wild; the shorter one (no Identifiers) probably comes from another packing tool. Both
  read.
- The game-made packs come back byte for byte from `write`, so a lot the game shared can be opened and passed on
  unchanged.
