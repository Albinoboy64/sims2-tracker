# Hand-back: brief 1, lot format research

Branch `handover/lot-format-research`, 13 Dec 2026.

## Done

- `docs/research/lot-format.md`: a section for each of the brief's seven questions, each point marked exact,
  inferred, community or not found, with its source. It ends with ten open questions for the research chat that has
  the decompiled code.
- Sources: the Mod The Sims wiki's format list and LOT page, SimPE's type list and Sims2Pack code (read, not copied),
  the Sims2Pack Clean Installer manual, the LotCatalog Refresh Project, the Sims Wiki's corruption guide, the owner's
  E5, E9, R7 and summary notes, and the tracker's own lot readers.
- Follow-up (owner's yes, 13 Dec): the lot bins on disk were read, read only, with the game closed. Legacy
  (`Documents\EA Games\The Sims 2 Legacy\LotCatalog`, 64 lots) and the Ultimate Collection
  (`Documents\EA Games\The Sims™ 2 Ultimate Collection\LotCatalog`, 50 lots), plus the names of the Legacy
  install's shipped `LotCatalog` folders. No neighbourhood or save was read. Points settled this way are marked
  "exact (disk, ...)" in the doc.

## Now checked on disk

- The bin's folder and file names in both editions, the `cx_Character_<lot>_<hex>.package` files for households
  binned with a lot, and that the game renumbers shipped lots into one run (so a number means a different lot in
  each edition).
- The thumbnail is inside the lot package: 5 to 12 JPEGs, 300 × 300, type 0x856DDBAC, instances 0x35CA0000 and up.
- Every type a bin lot holds, including several the brief didn't list (HOUS, SIMI, WRLD, VERS, NHVW, SREL and three
  SimPE can't name). Bin lots hold no light records and no LIFO.
- The lot definition's versions per pack, its sizes in blocks and the flags seen.
- Bin lots are DBPF 1.2 with index 7.2, compressed, all in group 0xFFFFFFFF.

## Still open

- What the game rebuilds on load, what the unnamed records hold, whether the bin needs numbers without gaps or takes
  a header 1.1 package, and what the game's Sims2Pack installer checks. All are in the doc's open questions.
- Placed lots in `Neighborhoods` weren't read, so whether they carry types the bin lots don't is open.
- The Ultimate Collection's game install isn't on this PC, so its shipped lots weren't listed.

## Surprising

- The Sims2Pack header is 18 bytes, `Sims2 Packager 1.0`, then a 4-byte offset. In the reference file that offset's
  first byte is 0x37, so the header looks like "1.07" in a text viewer. The game's own manifest has no dependency
  list; SimPE's dependency block is its own extension.
- The Mod The Sims list and SimPE disagree on which of 0xC9C81B9B and 0xC9C81BA3 is the ambient light (moot for
  bin lots, which have neither).
- Even empty shipped lots hold Sim records (SIMI, dozens of SREL, most have SCOR).
- The tracker writes packages as DBPF 1.1; the game's bin lots are 1.2. Worth settling before the Lot maker writes
  one.

## Changes I'd suggest in existing files

None needed. If the owner wants it, the README's "For the technically curious" section could link to the new note.

## Questions for the owner

None open. (Reading the savedsim-reference file and the lot bins was approved on 13 Dec.)
