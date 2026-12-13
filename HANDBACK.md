# Hand-back: brief 3, the texture shrinker

Branch `handover/texture-shrinker`, from main at the time of cloning (13 Dec 2026). New files only:
`texshrink.py`, `tests/test_texshrink.py` and this note. Nothing existing was changed.

## Done

- `texshrink.plan(path, min_side=2048)` and `texshrink.shrink(src, dst, min_side=2048)` as the brief describes,
  returning the same report. Each texture entry also has `"remade"`: true when the texture has to be decoded and
  encoded again (the slow way, below), so the Downloads check can warn that it takes a while.
- `tests/test_texshrink.py`: 24 tests, about 3 s. DXT1, DXT3, DXT5, 32-bit and 24-bit textures at 2,048 and 4,096;
  a package with nothing to shrink (written as an exact copy); sizes that aren't powers of two or aren't square;
  animated textures (several pictures); LIFO levels; compressed parts and the compression list; a texture named by
  two materials; damaged packages (cut short, bad index, a part past the end, bad compression, the same part twice),
  each refused in under 2 s with nothing written; the source unchanged and `plan()` equal to `shrink()` every time.
- The repo's source check (`check_sources` in `tools/build_portable.py`) passes. No full build was run.

## How a texture is halved

Most textures already hold their smaller sizes (mip levels). For those, halving means leaving out the biggest
level(s) and keeping the creator's own smaller ones byte for byte: no decoding, no loss of quality, and instant.
This reads "mip levels made again" loosely: the levels kept are the creator's own, not made again. The owner
confirmed this on 13 Dec 2026: no new textures are made when the data is already there.

A texture without enough smaller sizes is remade: decoded, halved, given new mip levels and encoded in its own
format. That takes 13.5 s for a 2,048 DXT5 texture on this PC (measured on noise, the worst case) and should be about
four times that for 4,096. `plan()` itself took 0.02 s.

## Helpers used

Core:
- `dbpf.Package`, `dbpf.read_index`, `dbpf.Damaged`, `dbpf.DIR_KEY`, `dbpf.T_DIR` (reading and the read-back check).
  `qfs_decompress` is used through `Package.data`.
- `safefile.write_bytes` (temporary file, then renamed). Reading goes through `Package`, which uses
  `safefile.read_shared`.
- `face3d.dxt_decode` (remade textures only).
- `ccscan.texture_size` (only to decide whether a texture this module can't read is big enough to list as skipped).

Studio, imported inside functions only:
- `studio.dbpf_write.package_bytes`: lays out every rewritten copy. This means **`shrink()` needs Studio whenever
  anything changes.** Without Studio it raises `CantShrink` (and still writes an exact copy when there's nothing to
  shrink). `plan()` works without Studio and lists textures that would need remaking as skipped.
- `studio.recolour.mip_levels`: new levels for remade textures.
- `studio.paint.dxt` and `studio.paint.see_through`: DXT encoding for remade textures.

I wrote two small pieces of my own that the Studio helpers don't cover (not copies):
- DXT1 cut-outs: `paint.dxt` only writes four-colour DXT1 blocks, so a cut-out texel would turn solid.
  `_dxt1_cutouts` re-does just the blocks that have texels under half alpha, in three-colour mode.
- DXT3: `paint.dxt` writes DXT1 or DXT5. `_dxt3_alpha` swaps each DXT5 alpha half for DXT3's 4-bit alpha.

`dxt_levels` isn't used: it picks DXT1 or DXT5 from the picture, and the brief wants the same format kept.

## Decisions to check

- **LIFOs.** A LIFO holding a level that was left out is removed from the copy, unless another texture in the
  package still names it. That's where most of the memory saving is. A LIFO the package names but doesn't hold is
  only needed to remake a texture; if it's missing, that texture is skipped ("kept in another file").
- **Compression.** Parts not rewritten are copied as stored, still compressed, with their lines in the compression
  list kept. Rewritten textures are stored uncompressed and taken off the list. The list is left out if nothing in
  it is still compressed.
- **Layout.** `package_bytes` gives index type 2 with the resources in key order, so a type-1 package comes back as
  type 2 (second instance 0). Every resource's bytes are kept. Its limits apply to the copy: at most 4,096
  resources, 16 MB a resource and 64 MB in all, and no empty resources. A package outside them raises `CantShrink`.
- **Refused, not damaged** (`CantShrink`, a `ValueError`): the same part listed twice, the copy over its own source,
  the limits above, and no Studio. Damage raises `dbpf.Damaged`. Either way nothing is written.
- **Skipped, kept as they are:** textures in an older layout (not version 9; 82 of the game's 37,190 per
  `cc_deep`), with more than one block, with bytes after their end, with pictures of different level counts, or in
  a format the tracker doesn't know. Formats 6 and 7 (alpha only, grey) are shrunk the quick way but can't be remade.
- **`dst` is replaced if it exists.** Only writing over `src` is refused. Phase 4c may want to refuse an existing
  `dst`, as `MadeFolder.save` does.
- **Report bytes** are the textures' own (every level of every picture, LIFO levels included), as stored: the
  memory figure, not the file size. The top-level `bytes_before` and `bytes_after` are the sums over `textures`.

## For the in-game test

- A texture shrunk the quick way whose new biggest level is still a LIFO (a 4,096 texture with both 4,096 and
  2,048 kept as LIFOs). The test covers the reading; whether the game is happy with a LIFO at the top is untested.
- A DXT1 texture with cut-outs that had to be remade (hair or plants): check the edges. Transparent texels decode
  black, so they can darken the edges a little when averaged into smaller levels.
- Non-power-of-two textures: halved as `width >> 1`, as the game sizes their levels. Worth one in game.
- An animated texture (several pictures).
- A package that was type 1 and comes back type 2, with compressed parts kept.
- Speed of `plan()` on a big real Downloads folder: it decompresses every compressed texture to read its levels.

## Things to change in existing files (not changed here)

- `tests/helpers.py`, `qfs_compress`: a 4-byte match more than 16 KB back takes the 4-byte command, which needs
  5 bytes or more, so `size - 5` is negative and `bytes()` raises. It needs `size >= 5` there or a literal
  instead. My compressed test textures are made of runs of one byte to avoid it.
- `tools/build_portable.py`, `took`: `test_texshrink` isn't listed, so it counts as 0.5 s. It takes about 3 s, so
  add `"test_texshrink": 3.0` if wanted.
- If Phase 4c moves `package_bytes`, `mip_levels` and `dxt` into core, the Studio checks in `texshrink.py`
  (`_studio_present`, the `CantShrink` without Studio) can go.

## Surprises

- `paint.dxt` has no DXT3 or cut-out DXT1 (above).
- Real custom content wasn't read: the brief rules out touching the game and Downloads, so everything was tested
  on packages built in the tests.
