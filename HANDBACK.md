# Hand-back: build and buy mode formats (brief 8)

Branch `handover/build-mode-research`. Only new files: `docs/research/build-mode-formats.md`,
`tools/build_mode_survey.py` and this note.

## What's done

All five points are answered in `docs/research/build-mode-formats.md`, each marked exact or inferred, with ten
open questions at the end.

- **Walls and floors:** the full catalogue entry (0xCCA8E925, every key and its values over the game's 2,329), the
  material kinds, and the texture sides and formats. Every covering was traced to its texture: walls 256 x 512 DXT1,
  floors 256 x 256 to 1,024 x 1,024 DXT1. Also where the game keeps them and which layout a custom one copies.
- **Paintings:** most of the game's paintings can't be recoloured (each is its own model). 41 can, and 38 of those
  come with packs. The table lists each one's picture part and texture shape. A painting recolour is exactly what
  `studio/furniture.py` already makes.
- **Copying objects:** which resources sit in an object's group and which in its semi-global group (checked on
  1,693 objects), and the OBJD words, each confirmed by counting rather than taken from the wiki: GUID, price, slot,
  catalogue strings, room and function sort, pack flags, and the diagonal, original and master GUIDs. Then how slots
  find their bones, and what a copy needs new.
- **Limits:** the game's own textures and meshes measured (median 228 triangles, 99 % under 6,315), beside the
  community advice.
- **Packs:** the pack flag bits, read from the objects each pack adds: one bit per pack, Apartment Life and Mansion
  & Garden in the second word.

`tools/build_mode_survey.py "<game folder>" --out x.json` repeats every count in about 30 s, read only.

## What isn't

- Nothing was tried in game; the open questions list what needs a test or the decompiled code.
- No public page on cloning objects could be read (the Mod The Sims wiki's page is empty; the SimPE wiki didn't
  answer). The cloning steps are worked out from the game's own layout and marked inferred.
- Only the Legacy Collection was surveyed, not the Ultimate Collection copy.

## For the plan chat to decide

- **Object copies need code.** Copying a table or chair "by function" means copying the original's BHAV, BCON,
  OBJf and TTAB into the copy's own group. The repo's "No behaviour" rule (CLAUDE.md, `studio/README.md`) forbids
  writing those. Either the rule gets a narrow exception (copied unchanged from the game's own object), or Phase 6
  sticks to recolours and coverings.
- **Covering GUIDs.** A made wall or floor needs a new `guid`. The rule "the tracker never adds an object GUID of its
  own" may or may not cover it.
- **Paintings from photos** are pack-only, apart from three base-game items (a tapestry, a mask and a neon sign).

## What I'd change in existing files (not changed)

- `ccscan.property_set` reads only `AnyString` values from an XML property set, so `guid`, `cost` and the other
  numbers in a catalogue entry come back missing. The survey has its own `props()` for that. Worth widening it if
  Phase 6 reads catalogue entries through `ccscan`.
- `ccscan.T` calls 0xCCA8E925 "XOBJ", but the game uses it for wall and floor catalogue entries too. A comment
  there would help.

## Surprises

- Each pack's `objects.package` repeats every earlier pack's objects (108,650 records for 11,333 objects), so
  counting objects per pack needs the "first pack that has it" rule.
- Wall and floor materials of the packs live in each pack's `TSData\Res\3D` folder (the base game's in `Sims3D`):
  a reader that looks only in `Sims3D` finds 355 of 1,517 wall textures.
- The SimsWiki pack-flag table is one bit off for University; the files show both 0x0001 and 0x0002 on its objects.

## Downloads

None.
