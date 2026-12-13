# Hand-back: brief 1, lot format research

Branch `handover/lot-format-research`, 13 Dec 2026.

## Done

- `docs/research/lot-format.md`: a section for each of the brief's seven questions, each point marked exact,
  inferred, community or not found, with its source. It ends with nine open questions for the research chat that
  has the decompiled code.
- Sources: the Mod The Sims wiki's format list and LOT page, SimPE's type list and Sims2Pack code (read, not copied),
  the Sims2Pack Clean Installer manual, the LotCatalog Refresh Project, the Sims Wiki's corruption guide, the owner's
  E5, E9, R7 and summary notes, and the tracker's own lot readers.

## Not done

- Nothing in the game's folders was looked at, so the lot bin's folder name per edition (`LotCatalog` in each user
  folder) is inferred, not checked. A plain folder listing on the Legacy copy would settle it.
- What the game rebuilds on load (question 2) and what its Sims2Pack installer checks (question 4) aren't in any
  public source I found: both are in the open questions.

## Surprising

- The Sims2Pack header is 18 bytes, `Sims2 Packager 1.0`, then a 4-byte offset. In the reference file that offset's
  first byte is 0x37, so the header looks like "1.07" in a text viewer. The game's own manifest has no dependency
  list; SimPE's dependency block is its own extension.
- The Mod The Sims list and SimPE disagree on which of 0xC9C81B9B and 0xC9C81BA3 is the ambient light.
- `hoodmap.py` calls the neighbourhood's lot record (0x0BF999E7) "LTXT", as SimPE does; the Mod The Sims wiki calls
  it LDEF or DESC. Same record.

## Changes I'd suggest in existing files

None needed. If the owner wants it, the README's "For the technically curious" section could link to the new note.

## Questions for the owner

- I read the header of the reference saved Sim's Sims2Pack in `Desktop\Claude\downloads\savedsim-reference` (read
  only, nothing copied) to check the layout. The brief didn't name that folder; say if it should have been left out.
