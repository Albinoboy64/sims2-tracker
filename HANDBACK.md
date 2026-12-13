# Hand-back: which image-matching model to use (brief 6)

Branch `handover/image-match-research`. Only new files: `docs/research/image-match-models.md` (the report),
`tools/image_match_trial.py` and `tools/image_match_trial_ort.mjs` (the trial), and this note.

## What's done

- A ranked shortlist of five with licences read from each model card and project licence: SigLIP 2 B/16, nomic-embed-
  vision v1.5, DINOv2 ViT-S/14, TinyCLIP ViT-8M/16, DINOv3 ViT-S/16. OpenAI CLIP, LAION's OpenCLIP, Apple's
  MobileCLIP (both versions) and jina-clip-v2 were ruled out on their licences, with the wording quoted.
- A trial of the top three against a colour-histogram baseline: 20 Mod The Sims hair previews and 10 crops of openly
  licensed Commons photos, each labelled by hand.
- **First choice: SigLIP 2 B/16's picture half, "centred".** It put a sensible match in the top five for 8 of 10
  crops (the most possible), against about 4 by chance. Its mean reciprocal rank was 0.68 (0.80 with previews cut to
  the Sim's head), and about 30% of its top five were sensible, three times chance. Nomic is a close second and
  comes with official ONNX files ready to use.
- **The colour histogram is no better than chance** on this job, and adding it to a model mostly made things worse.
- Speed in the page (ONNX Runtime Web, one thread, as Studio runs it): about 0.43 s a picture at 8 bits, 0.9-1.0 s
  at full precision; about 300 MB of memory at 8 bits.
- The downloaded pictures were deleted after measuring. The models, labels, sources and results files are in
  `Desktop\Claude\downloads\image-match-trial`.

## What isn't

- SigLIP 2 and DINOv2 weren't run in ONNX Runtime Web. Making their ONNX files needs the `onnx` Python package, a
  download the brief didn't allow. Their page times are estimated from nomic's measured time (same model shape for
  SigLIP 2) and the PyTorch times.
- TinyCLIP and DINOv3 weren't tried.
- No 8-bit SigLIP 2 was measured.
- The test set is small: 10 crops and 20 previews, labelled by one person. The top two can't be told apart reliably
  from it, though every measure leans the same way.

## What the plan chat should ask the owner

1. **Which model file:** make SigLIP 2's picture half into ONNX (needs the `onnx` Python package on a developer PC,
   a download to ask about), or use Nomic's official ONNX files as they are. Either is Apache 2.0, and neither
   model's training data has a stated licence.
2. **The model download itself** (about 93-97 MB at 8 bits) for players: bundled with Studio or fetched on first
   use, like Studio's other models.
3. **Whether to build a bigger labelled test** (about a hundred previews across hair, clothes and glasses) before
   group 2c relies on it.

## Findings worth knowing for group 2c

- **Hubs.** Photos and game renders sit in different parts of a model's space, so without help a few previews come
  out closest to every photo. Plain nomic used only 11 of 20 previews across all ten top fives. Taking each side's
  average away first ("centring") fixed it for every model and costs nothing. In the app the averages come from a
  reference set worked out once. In the trial they came from the trial's own pictures, which flatters the centred
  figures a little.
- **Compare like with like.** Previews are whole Sims, sometimes two, sometimes a room scene with text on top. Cutting
  them to the Sim's head lifted SigLIP 2's mean reciprocal rank from 0.68 to 0.80. Studio already finds faces in
  pictures, so this step needs no new model.
- **The suggestion list is a list.** Even the best model gets one in three right in its top five, so it should order
  what the player chooses from.

## What I'd change in existing files (not changed)

- `CLAUDE.md`, Network: Mod The Sims' listing pages and `thumbs2.modthesims2.com` (where previews live) would need
  adding to the Mod The Sims rule when group 2c reads them, with the 30-second crawl delay from its robots.txt.
- `studio/studio_server.py` (`MP_FILES` and its hash list) and `studio/vendor/onnx`: the chosen model would join
  SFace and OSNet there, pinned by SHA-256, with its licence file.
- `docs/PARKED.md`: TinyCLIP and DINOv3 as untried options, with the reasons.

## Downloads

All with the brief's leave (models only from official sources; pictures for the test set):
- **Models**, kept in `Desktop\Claude\downloads\image-match-trial` for the plan chat (2.06 GB). Sources, sizes and
  SHA-256 hashes are in the report's "Sources".
- **Pictures:** 20 previews from Mod The Sims (one request every 31 s, no search page) and 12 Commons photos (10
  used). All deleted after measuring; credits are in the report.
- **Not downloaded:** no Python packages. The trial ran on the Python environment an earlier session set up in
  `Desktop\Claude\downloads\face-judge2\venv` (torch, timm, numpy, Pillow), read-only (`-B -I`, nothing installed or
  changed). Node.js is the portable copy from brief 5.

## Surprises

- Nomic's raw score (8 of 10) looked best at first, but it was mostly the hub effect: it showed much the same five
  previews for every photo. The fixed-list check in the trial script catches this, and is worth keeping for any later
  test.
- Commons answered 429 (too many requests) after a burst of searches; the download script waits and retries as told
  by `Retry-After`.
