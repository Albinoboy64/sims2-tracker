# Reading floorplans

Research for Phase 6 (the Lot maker): reading the room sizes printed on a floorplan the player saved from a house
listing, and finding its walls, all on the player's PC with no graphics card. Written 13 December 2026.

## In short

1. **Text:** use the PaddleOCR models (PP-OCR, Apache-2.0, about 31 MB) through the ONNX Runtime Web that Studio
   already ships. They read 116 of 120 made-up room labels, small text included.
2. **No download:** Windows' own text recognition, on the plan enlarged two or three times, is very good on metric
   labels (72 of 72) but weak on imperial-only ones (26 to 36 of 48).
3. **Walls:** start with plain image processing (dark thick lines). The ready-made floorplan models that turned up
   are trained on non-commercial data.
4. Whatever reads the plan, show the result on the grid and let the player correct it, or type the sizes.

The room-size reader is `studio/roomsizes.py`; `tools/floorplan_ocr_trial.py` repeats the measurements.

## Text on the plan

### How it was measured

Plans drawn by the trial script: six rooms, each with a name and its size, text 28, 18, 13 and 10 pixels high, three
fonts, plain, coloured, and one saved as a poor JPEG. 12 plans with metric and imperial together (72 rooms) and 8
with imperial only (48 rooms). A room counts when both sides come out exactly, after `studio/roomsizes`.

**These are easy plans:** printed text on a plain background, nothing crossing it. Real listing plans will do worse.
Use the figures to compare the options, not to promise a success rate. No real listing plan was used.

| Option | Metric and imperial (of 72) | Imperial only (of 48) | Names right (of 120) | Wrong sizes | Time a plan |
|---|---|---|---|---|---|
| RapidOCR 3.10.1, PP-OCRv6 small | 70 | 46 | 116 | 2 | 0.26 s |
| Windows OCR, enlarged 3x | 72 | 26 | 90 | 0 | 0.13 s |
| Windows OCR, enlarged 2x | 68 | 36 | 98 | 2 | 0.07 s |
| Windows OCR, as it is | 22 | 10 | 25 | 0 | 0.03 s |
| Tesseract.js 7.0, sparse text, 2x | 58 | 38 | 91 | 18 | 0.34 s |
| Tesseract.js 7.0, sparse text | 47 | 13 | 58 | 4 | 0.15 s |
| Tesseract.js 7.0, default layout | 47 | 18 | 30 | 7 | 0.17 s |

"Wrong sizes" are sizes read that aren't on the plan, which is worse than a missed one. Times are on the owner's PC
(Ryzen 7 7800X3D); RapidOCR used several threads.

### Ranking

1. **PP-OCR models (first choice).** Steady at every text size and both kinds of label. Models: detector 9.9 MB,
   reader 21.2 MB, plus a 0.6 MB rotation check ([RapidOCR](https://github.com/RapidAI/RapidOCR) and
   [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR), both Apache-2.0). The tracker takes no new Python
   dependencies, so run them as ONNX files in Studio's page. That means writing the steps RapidOCR does around the
   models (finding the text boxes in the detector's output, straightening each, decoding the reader's letters) in
   JavaScript. **Not measured:** speed and memory in ONNX Runtime Web, and whether these two models load there.
   Score the JavaScript version with the same plans.
2. **Windows OCR** (`Windows.Media.Ocr`, part of Windows 10 and 11). Nothing to download, fast, callable from
   Windows PowerShell as the trial script does. Its weak points: it needs the image enlarged; it often reads the
   foot mark `'` as `1` (12'4" comes out as 1214"), so imperial-only plans lose half their rooms; and it uses
   whatever recognition languages Windows has installed. A sensible first version, or a fallback.
3. **Tesseract** ([tesseract.js](https://github.com/naptha/tesseract.js), Apache-2.0; about 64 MB unpacked with
   English data). Larger than the PP-OCR models and clearly worse on small text. Not worth it.

Also looked at, from public pages only: PaddleOCR's own benchmarks give between 0.7 and 1.8 s a page for the older
mobile models, with 1.5 to 2.2 GB of memory at peak
([benchmarks](https://paddleocr.dev/benchmarks), [docs](https://paddlepaddle.github.io/PaddleOCR/main/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5.html)).
Memory in the page needs checking for that reason. Online recognition services weren't considered: a listing plan
shows someone's home.

### Real plans

Five openly licensed images, none with sizes on the rooms, to see what each makes of unfamiliar drawings. Printed
labels on a coloured plan came through RapidOCR almost perfectly ("master bedroom", "maid's / utility"); Tesseract
lost many. Joined handwriting was poor in both ("kitden", "lirrngroom"). A tilted photo of a drawing on paper gave
RapidOCR some numbers and little else, and Tesseract nothing. So ask the player for the plan image itself, not a
photo of it.

### From boxes to labels

Recognition gives separate boxes, often a whole row of names then a row of sizes. `roomsizes.read_order(boxes)`
puts each label back together (boxes one above another stay together; labels side by side stay apart). Pass its
result to `roomsizes.parse`.

## Finding walls

### Plain image processing (recommended first)

UK agents' plans are usually flat drawings: thick dark walls, thinner lines for doors and fittings, often pale room
fills. For those:

1. Grey, then keep only dark pixels.
2. Shrink and grow the dark areas by about half a wall's width, which removes text, furniture and door arcs and
   leaves walls.
3. Take long horizontal and vertical runs as wall pieces; join and snap them. Angled walls need a line finder
   (Hough transform), which can wait.
4. Rooms are the light areas enclosed once door gaps are bridged. Each labelled room's area gives pixels per metre.

All of this works on a canvas in the page with no library. **Not tried here.** It will struggle with walls drawn as
two thin lines, hatched walls, heavy coloured plans and photos.

### Scale

Match each parsed label to the enclosed area that contains it, work out pixels per metre from both sides, and take
the **median** over rooms (better than an average: one L-shaped room or misread size then changes nothing). Rooms far
from the median are the ones to show the player. Then round to whole tiles (1 tile = 1 m), with one rule for inside
and outside walls.

### Ready-made models

| Model or data | Licence, as reported | Note |
|---|---|---|
| [CubiCasa5K](https://github.com/CubiCasa/CubiCasa5k) and models trained on it | Non-commercial (CC BY-NC, exact variant differs between sources) | Most of what turned up is built on it |
| [xmarva/floorplan-detection](https://github.com/xmarva/floorplan-detection) | Trained on CubiCasa5K, so the same limit | Wall and room detector |

The licence terms are as search results reported them; the repositories weren't read directly. The tracker is free,
but it is shared with other people, so avoid non-commercial weights unless the owner decides otherwise. No suitable
model with a clear permissive licence turned up, and none was tried.

## Pitfalls for the Lot maker

- **Not to scale.** Agents say so on the plan. Trust the printed sizes over the drawing; use the drawing for shape.
- **Widest point.** Sizes often include a bay, alcove or wardrobe. `Room.max` marks the ones that say so, and many
  don't say.
- **L-shaped and bay rooms.** Two numbers can't describe them. Leave them out of the scale, or weigh them least.
- **Metric and imperial together** are one room (`roomsizes` prefers metric). Imperial-only plans are common on
  older listings.
- **Which side is which.** "4.20 x 3.10" doesn't say which runs across the page. Choose the way round that fits the
  room's drawn shape.
- **Several floors on one image.** Split by the empty space between drawings and by "Ground floor" / "First floor"
  labels; scale each the same, and line up the stairs.
- **Total areas** ("Approx. 84.5 sq m") aren't rooms; `roomsizes` ignores them, and they're a useful check on the
  result.
- **Rooms with no size** (halls, landings) come from the walls and the scale.
- **Privacy.** Plans and everything read from them stay on the player's PC.

## Open questions

1. Do the PP-OCR models load and run acceptably in Studio's ONNX Runtime Web, and in how much memory?
2. How well do the options read real UK listing plans? Needs a set the owner saves themselves (not for sharing).
3. Is a 31 MB model download acceptable to the owner, and is it shipped with releases or fetched on first use?
4. How far does the simple wall method get on those same plans?
