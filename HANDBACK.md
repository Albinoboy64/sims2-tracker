# Hand-back: reading floorplans (brief 9)

Branch `handover/floorplan-reading`. Only new files: `docs/research/floorplan-reading.md`, `studio/roomsizes.py`,
`tests/test_roomsizes.py`, `tools/floorplan_ocr_trial.py` and this note. Nothing in the app uses them yet.

## What's done

- **Research:** OCR options ranked and measured, wall-finding methods, pitfalls, open questions.
- **The reader:** `roomsizes.parse(text) -> [Room(name, width, depth, max, approx, text)]`, and
  `roomsizes.read_order(boxes)` to turn recognition's text boxes back into labels.
- **Tests:** 67 label lines, junk that must find nothing, the max and approximate marks, a whole plan of text, box
  ordering, 3,000 randomly damaged inputs and very long hostile text. 10 tests, under a second.

## What Phase 6 should know

- A size is read only when it can't be taken for something else: sides joined by "x" or "by" with a unit on at least
  one, or two sides written to two decimal places. "10 x 8" is ignored on purpose.
- `Room.name` is "" when no label is beside the size.
- Widths and depths are in the order written, not matched to the drawing.
- First choice for OCR is the PP-OCR models in the page; Windows' own OCR needs no download but is weak on
  imperial-only plans. Details and figures in the research note.
- The figures come from drawn plans, which are easier than real ones.
- Walls: nothing tried yet.

## What isn't done

- No test in ONNX Runtime Web, and no real UK listing plan.
- The wall-finding methods are described, not tried.

## What I'd change in existing files

Nothing for this brief.

## Downloads

With the owner's yes, in `Desktop\Claude\downloads\floorplan-trial` (382 MB, sources and hashes in `SOURCES.txt`),
kept out of the repo: a Python environment with RapidOCR (316 MB unpacked, more than the 110 MB download I quoted),
Tesseract.js with English data (64 MB), and five Wikimedia Commons plan images. Delete the folder when the plan chat
no longer needs it.
