# Studio stage ledger: ups and downs per version (from 0.63)

The game-data stage (0.64 to 0.72c) is judged against Studio 0.63 (e5ea617). Each version adds a row to every table
it moves, so a regression can be traced to the version that caused it. "Up" is better, "down" is worse, "same" is
within the measuring noise.

How each number is made:
- **Photo judges:** the ten bench portraits (`StudioBench.photos`, 3 rounds, 120 likeness tries), each photo Sim's
  picture against its photo. SFace (OpenCV zoo, fp32) and FaceNet (facenet-pytorch, VGGFace2) cosine; higher is
  more alike. **Three seeds** of the likeness search (`seed` 0, 1, 2), averaged per portrait: one seed alone moves a
  mean by up to 0.03 (0.63's FaceNet is 0.284, 0.251 and 0.269 on its three seeds), so single-seed numbers only
  screen. F4's rule on the averages: "better" needs both judges' mean up by 0.01 and 7 of 10 portraits not worse
  (within 0.01); "no worse" means neither mean falls by more than 0.005.
- **Face points gap:** the drawn face's points against the photo's after alignment (lower is closer).
- **Other-age faces (M1):** `tools\face_other_age.py` on the Legacy saves. Median millimetres per point between the
  faces a model builds from a Sim's adult face and the faces the game stored.
- **Exact paths:** `tools\face_regress.py` hashes (23,513 face and body parts, babies, pets) against 0.63's.

## Summary

| Measure | 0.63 | 0.64 | 0.64b | Trend |
|---|---|---|---|---|
| Photo likeness, SFace mean (three seeds) | 0.267 | 0.267 (game model off) | 0.262 | down 0.005 |
| Photo likeness, FaceNet mean (three seeds) | 0.268 | 0.268 (game model off) | 0.256 | **down 0.012** (to win back) |
| Face points gap, mean (seed 0) | 0.0316 | 0.0316 | 0.0328 | down 0.0012 |
| Photo Sim drawn as the game would draw it | no | no | yes | up |
| Other ages from an adult face, Create-a-Sim Sims (1,714), median mm | 0.22 to 3.41 | 0.027 to 0.040 | same as 0.64 | up |
| Same, all nine keys within 0.1 mm | 0 Sims | 1,544 Sims | same | up |
| Other ages, premade and born Sims (309), median mm | 1.29 to 3.89 | 1.09 to 1.78 | same | up (but see below) |
| Elder woman built from an adult face | not made | made (0.040 mm) | same | up |
| Expressions against the game's held pose, worst | 0.054 off | within 0.0002 | same | up |
| Saved Sims, babies, pets (exact paths) | — | identical | identical | same |

The close of stage (0.72c) has the full before and after, every aspect against 0.63: see its section below.

**Known downs carried forward:**
- **FaceNet 0.268 → 0.256, SFace 0.267 → 0.262 (0.64b, three seeds):** the game's model can't draw some faces the
  tracker's old model could (ears up to twice Ear Size's reach, larger moves on men). Nearly all of it is one
  portrait, a9 (FaceNet 0.215 → 0.099): a small face in a full-body photo, whose face points miss by three times the
  others' (gap 0.099). Without a9 the two models are level (FaceNet 0.271 against 0.274). First reported on one seed
  as 0.284 → 0.250, before the seed spread was measured. Owner's choice (8 Dec): switch now, win it back from 0.67
  on. Must be at least 0.63's on both judges by 0.72c.
- **Other ages, premade and born Sims:** the medians fall at every key, but some single Sims get worse by more than
  0.1 mm (82 of 309 for toddlers, 74 for children, 9 to 44 at the other keys). These Sims' adult faces aren't made
  from templates and sliders, so neither model can build their other ages exactly. Only Sims without stored face
  shapes use this path in the tracker; saved Sims show their stored faces, which are unchanged.

## Photo likeness per portrait

SFace / FaceNet, each the average of three seeds. 0.64 with the game model off is identical to 0.63.

| Portrait | 0.63 | 0.64b | Change |
|---|---|---|---|
| a1 (m) | 0.133 / 0.125 | 0.152 / 0.165 | up / up |
| a2 (f) | 0.279 / 0.340 | 0.282 / 0.300 | same / down |
| a3 (m) | 0.304 / 0.070 | 0.234 / 0.094 | down / up |
| a4 (f) | 0.376 / 0.523 | 0.333 / 0.498 | down / down |
| a5 (f) | 0.345 / 0.421 | 0.339 / 0.410 | same / down |
| a6 (m) | 0.195 / 0.203 | 0.187 / 0.189 | same / down |
| a7 (m) | 0.276 / 0.229 | 0.272 / 0.255 | same / up |
| a8 (f) | 0.263 / 0.401 | 0.342 / 0.376 | up / down |
| a9 (f) | 0.313 / 0.215 | 0.291 / 0.099 | down / **down 0.116** |
| a10 (f) | 0.184 / 0.154 | 0.188 / 0.175 | same / up |
| **Mean** | **0.267 / 0.268** | **0.262 / 0.256** | down 0.005 / down 0.012 |

Seed 0 alone, as first reported: 0.63 0.267 / 0.284, 0.64b 0.267 / 0.250. Tried in 0.64 and not kept (game model,
seed 0): sliders to ±1.5, 0.246 / 0.235; ridge on the move rather than the value, 0.273 / 0.236.

## Other-age faces (M1) per key, median mm

Create-a-Sim Sims (templates and sliders), old model → new. Keys are age | sex (0 toddler, 1 child, 2 teen, 3 adult,
4 elder; 0 male, 1 female).

| Key | 0.63 | 0.64 |
|---|---|---|
| 0\|0, 0\|1 | 0.519 | 0.027 |
| 1\|0, 1\|1 | 0.221 | 0.034 |
| 2\|0 | 0.592 | 0.028 |
| 2\|1 | 0.406 | 0.034 |
| 3\|0 (other sex) | 0.342 | 0.034 |
| 3\|1 (other sex) | 0.347 | 0.035 |
| 4\|0 | 2.451 | 0.033 |
| 4\|1 | 3.413 (not made) | 0.040 |

## 0.67 tries, one at a time

Each option alone on the game model, then the kept ones together. Screened on seed 0 (0.64b's seed 0: 0.267 /
0.250); a try that looks promising gets seeds 1 and 2 before it's kept. "Kept" needs F4's "better" against 0.64b.

| Try | SFace | FaceNet (seed 0) | Portraits not worse vs 0.63 seed 0 (SFace, FaceNet) | Verdict |
|---|---|---|---|---|
| Face templates join the fit (templates 1) | 0.185 | 0.254 | 0/10, 3/10 | dropped: SFace falls 0.082 |
| Real-Sims prior (B3), strength 1 | 0.274 | 0.234 | 6/10, 4/10 | not at this strength: FaceNet falls 0.016 more |
| Smile and open mouth count for less (B1 baseline, 0.7) | 0.261 | 0.236 | 5/10, 3/10 | dropped: both below 0.64b |
| Lighter ridge (0.01 instead of 0.02) | 0.274 | 0.235 | 7/10, 5/10 | not kept: FaceNet below 0.64b |

**Without the likeness search** (fit and its three rounds only, 1-2 s a portrait and the same every run, so it shows
a fit change's own effect; 0.64b gives 0.180 / 0.194):

| Try (no search) | SFace | FaceNet | Verdict |
|---|---|---|---|
| Expression-aware fit (B1), full strength | 0.189 | 0.189 | mixed |
| Expression-aware fit (B1), half strength | 0.184 | 0.200 | best so far: three-seed test with the search |
| Smile and open mouth count for less (0.7) | 0.185 | 0.188 | mixed |

(B1's face shapes are read from a square round the face, as the face finder does: on the whole full-length a9
photo they weren't found.)

## 0.67a measuring foundations

### Ground truth: game Sims put through the photo fit (`StudioBench.truth`)

Sixteen Strangetown adults (eight women, eight men; most are one face template at full weight, four are mixes) drawn
by Studio's face view with their hair, then fitted as if each picture were a photo (no likeness search, three
rounds). Measured against the face the game stored for them, in mm per point over the whole head. "Aligned": after
the best size, place and turn, which a single photo can't tell.

| Mean of 16 (mm per point) | Raw | Aligned |
|---|---|---|
| Plain head (doing nothing) | 4.62 | 3.62 |
| 0.64b's photo fit (whole fit, re-measured; see the correction below) | — | 4.38 |
| Perfect face points (the true moves at the fitted points) | 2.54 | — |
| The closest the fitted sliders can come | 2.20 | 2.16 |

Twelve faces made from known random sliders (spread 0.4), drawn and fitted the same way: plain 3.87 (aligned),
while perfect face points reach 0.4-0.7 raw.

**Correction (bench bug, found 8 Dec):** the truth bench first read each fit back from the photo dialog's sliders,
which show one group at a time (Nose, the default) in steps of 5. So its "0.64b's fit" numbers (4.81 raw and 3.75
aligned here, 3.83 on the made faces, 2.89 on validation) scored only the nose sliders. The bench now reads the whole
fit from the page (`StudioScene.photoFit`). With the whole fit, 0.64b's fit is worse than doing nothing on game Sims:
4.38 against 3.62 on the test set and 3.60 against 2.72 on validation. The photo judges were never affected: they
compare the pictures the page drew with the whole fit.

**Where the shape is lost (loss breakdown):** not in the server's fit (given the true moves it lands within 0.4 mm
of the best). It's lost in reading the face points. MediaPipe's face points on a drawn Sim follow the true moves
with slopes of 0.0-0.4 and R² mostly under 0.3 across and up, and not at all in depth. A single slider at +1 shows at
30-50% of its true size (Mouth Width 85%; Nose Length, a depth slider, under 5%), and the points don't add up: the
sum of each slider's own seen effect predicts a combined face's seen points with a correlation of only 0.23 across
the face. Drawing noise is small (hair, skin tone and picture size move the points 0.1-0.3 mm). So no fit that
treats the points as a straight-line view of the face can work, which is why 0.64b's fit (worse than the plain
head once measured on its whole fit) and a fit through each slider's own seen effect (tried, 4.83 raw) don't recover
the face.

**Learned mapping (EasyCraft-style, 0.67a step 5):** 800 random-slider faces drawn and their points read; a ridge
regression from the points to the sliders. Held out: about 20 of 54 sliders recovered (R² 0.3-0.87: eye placement,
mouth width and corners, chin height, nose size, brow height, face width); the depth sliders can't be seen from the
front. On the twelve made faces: 3.87 → 2.69 mm aligned (0.64b 3.83). On the sixteen game Sims it made things worse
(3.62 → 4.06), because it had never seen a template face: retrained below on faces with templates, aiming at the
closest slider-only face.

**Splits (fixed from here):** the 16 Sims above are the **test** set, judged only when a choice is made. Seventeen
other Strangetown adults (24 picked, 7 without a drawable stored face) are the **validation** set, used to choose
settings. Training drawings never include Strangetown: photo Sims with random sliders and templates, and game Sims of
the other five neighbourhoods (their stored faces give the answers). Validation starts closer to the plain head
(2.72 mm aligned; 0.64b's whole fit 3.60).

| Mapping (ridge), mm aligned | Validation (17) | Test (16) | Slider faces (12) |
|---|---|---|---|
| Plain head | 2.72 | 3.62 | 3.87 |
| 0.64b's fit (whole fit) | 3.60 | 4.38 | 3.90 |
| 1,700 photo-Sim drawings with templates, head-point features | — | 3.41 | 2.71 |
| 4,800 photo-Sim drawings, raw face points, light ridge (100) | 3.06 | 3.58 | 2.69 |
| Same, strong ridge (10,000) | 2.62 | — | — |
| Same, plus 118 game-Sim drawings | 2.54 | — | — |
| 1,991 game-Sim drawings alone (five other neighbourhoods), ridge 3,000 / 100 / 10 / 1 | 2.35 / 2.26 / 2.17 / 2.12 | — | — |
| Both, game drawings counted 4 times, ridge 1,000 | 2.28 | — | 3.14 |
| Both, game drawings counted 3 times, ridge 300 | 2.28 | — | 3.02 |
| Both, game drawings counted 10 times, ridge 300 | 2.18 | — | 3.27 |
| Both, game drawings counted 30 times, ridge 30 (best on validation) | 2.08 | 2.53 | 3.35 |
| Both, game drawings counted 30 / 100 times, ridge 10 | 2.07 / 2.10 | — | — |

The best on game Sims is both kinds of drawing with the game ones counted 30 times (ridge 30): validation 2.08 mm, and
on the test set 3.62 → 2.53 mm with all 16 Sims closer (0.64b's whole fit 4.38). The more the game's drawings count,
the worse the made slider faces do (3.02 at the lightest, 3.35 there): game Sims and photo Sims are drawn
differently (skins, brows, make-up). The page computes exactly what the offline tool does (validation 2.076 in the
page, 2.077 offline).

**The face judges agree with the millimetres on game Sims.** Each truth run's drawn Sim against its fitted Sim
(the right answer is known here):

| Fit | SFace, validation / test | FaceNet, validation / test | mm aligned, validation / test |
|---|---|---|---|
| 0.64b's fit | 0.707 / 0.682 | 0.764 / 0.729 | 3.60 / 4.38 |
| Learned mapping (game ×30, ridge 30) | 0.772 / 0.754 | 0.827 / 0.786 | 2.08 / 2.53 |

**Real photos are a third kind of picture.** On the ten portraits without the likeness search (0.64b: SFace 0.180,
FaceNet 0.194), the mappings rank the other way round. A real face's points sit further from the drawings the mapping
learned from (1.74 training SDs on average, against 0.97 for the validation Sims; a9, the full-length photo, 3.62):

| Mapping, no search | SFace | FaceNet | Portraits not worse (SFace, FaceNet) | Validation mm | Test mm |
|---|---|---|---|---|---|
| 0.64b's fit | 0.180 | 0.194 | — | 3.60 | 4.38 |
| Photo-Sim drawings only, ridge 10,000 | 0.181 | 0.193 | 8/10, 6/10 | 2.62 | 3.14 |
| Both, game ×3, ridge 300 | 0.164 | 0.196 | 5/10, 7/10 | 2.28 | 2.68 |
| Both, game ×30, ridge 30 | 0.133 | 0.133 | 4/10, 3/10 | 2.08 | 2.53 |
| Same, plus 3 rounds drawn, seen and corrected through the mapping | 0.104 | 0.082 | 1/10, 3/10 | — | — |

(The test-set column for the first two mappings was looked at while choosing, so for those it counts as a second
validation set.) The photo-only mapping holds 0.64b's likeness on real photos and is still well ahead on game Sims,
so it went to the three-seed test with the search:

| With the search (seeds 0 / 1 / 2) | SFace | FaceNet | Mean |
|---|---|---|---|
| 0.64b's fit (ph-064, g-base-s1, g-base-s2) | 0.267 / 0.248 / 0.271 | 0.250 / 0.262 / 0.256 | 0.262 / 0.256 |
| Photo-only mapping as the start | 0.229 / 0.234 / 0.247 | 0.235 / 0.243 / 0.259 | 0.237 / 0.246 |

Not kept: down 0.025 and 0.010. Without the search the two starts were level, so the search does less from the
mapping's face than from 0.64b's.

**Second round: 0.64b's fit held towards the mapping's guess** (`lmAim`: each slider held towards the game-heavy
mapping's value instead of 0, so what the photo's points show still decides and the mapping fills in the rest).
Without the search, hold 1: SFace 0.183, FaceNet 0.190 (10/10 and 8/10 not worse); hold 3: 0.179 / 0.172. On the
validation Sims, hold 1 gives 3.55 mm against 0.64b's 3.60: the points, asked for at 1.5 times, still decide, so
the mapping's gain on game Sims doesn't come through. Not taken further.

**Stopping rule applied (two rounds without a gain on real photos):** the learned mapping isn't adopted for photo
Sims. What it showed stays: on drawn Sims the face points can be read about twice as well as 0.64b reads them, and the
face judges agree with the millimetres there, so the shortfall on real photos is the gap between drawn and real
faces, not the judges. Closing that gap needs training pictures that look like real photos, which is the research
pass's job (step 5: identity-only face reconstruction, newer face points). The mapping, its tool and the bench
options (`lmReg`, `lmAim`, `pointRounds`) stay for measuring. The model is made locally
(`tools\make_face_points_model.py --lam 30 --game-weight 30`, about a minute) and isn't kept in the repo (839 KB).

A small network on the 1,700 drawings: test 3.17, slider faces 2.96 (it overfits within 20 rounds of training, so it
needs more drawings). The strong ridge doing best on game Sims shows a gap between photo-Sim drawings and the
game's own drawings of its Sims (their skins, brows and make-up), which is why game Sims join the training.

**Fixed on the way:** Studio's face view failed on game Sims whose face comes with one texture rather than a list
(`(entry.tex || []).map is not a function`). Four of the seven validation Sims that couldn't be drawn now draw; the
other three have no readable stored face. The validation numbers above stay on the first seventeen.
Also, the scratch tracker's picture tidy-up deletes pictures nothing names, which took the bench's portraits away
mid-stage, and the bench then waited for ever on a photo it couldn't fetch. A `portraits` bench file now names them,
and the bench lists a photo it can't fetch as an error and goes on.

### Cheat upper bound (0.67a step 3; measuring only, never for photo Sims)

The likeness search let loose on 0.64b's fit: no face points guard (normally each try must keep the face points
within 15% of the fit's), sliders to the game's ±1.5, 400 tries instead of 120 (`score: {guard: false}`, seed 0).
The search chases the page's SFace, so FaceNet is the fair judge here:

| Seed 0 | SFace | FaceNet | Portraits not worse (SFace, FaceNet) | Face points gap |
|---|---|---|---|---|
| 0.64b (ph-064) | 0.267 | 0.250 | — | 0.0328 |
| Cheat upper bound (cheat-s0) | 0.363 | 0.353 | 9/10, 10/10 | 0.0360 |

FaceNet rises as much as SFace (+0.10, every portrait level or better; a7 0.255 → 0.640), so the gain isn't only the
search fitting its own judge: the game can draw faces much closer to these people than the photo fit finds. The gap
is in the search's guard, range and length, not the game's own limit. Which of the three matters, and whether the
faces stay believable without the guard, is measured in 0.67 straight after B12-B14 (below: the shared push),
screened on the tuning set, then three seeds, then the held-out set. Next after it (owner, 8 Dec): the photo's age, an Age menu with a suggestion (B11),
so children's and teens' photos are fitted on their own age's head; it gets its own table here.

### Bigger portrait set (0.67a step 4)

Twenty-five more Pexels portraits (8 Dec; `downloads\golden-portraits2\SOURCES.txt` has each one's page, hash and
size), chosen to widen the first ten: broad smiles and laughs, four children and five teenagers, five people over
70, glasses and sunglasses, full beards, three-quarter and side views, tilted heads, and faces small in the frame,
with deep, medium and light skin and both sexes. Named b1-b25 on the bench. **Split, fixed once:** b2, b5, b6, b8,
b11, b14, b17, b20, b23 and b25 are held out (judged only when a version closes); the other fifteen join a1-a10 as
the tuning set (25 portraits).

### The shared push: people against game Sims (8 Dec)

The owner asked whether mapping people onto the game's exaggerated heads undermines the game-Sim tests. A no-search
run (three rounds) on the 25 tuning portraits (`prop-ns`; 24 fitted, one face not found), set against the 45 game Sims
fitted the same way (`test-b3`, `val-b3`, `made-b3`):

| Fitted sliders | Real people | Game Sims |
|---|---|---|
| Mean size (0-1) | 0.51 | 0.25 |
| At the ±1 limit | 24.8% | 3.0% |
| Following the people's average push (cosine, median) | 0.68 | 0.05 |

About 42% of a typical person's slider movement is the same for everyone. The largest shared moves (people's mean,
game Sims' mean in brackets): Nose concave/convex −0.79 (−0.08), Eye orbit up/down +0.79 (−0.09), Brow back/forward
−0.73 (−0.11), Mouth up/down +0.72 (+0.02), Eyes squint/wide −0.58 (−0.08), Nose up/down +0.58 (+0.16), Face
short/long −0.33 (+0.02). On those sliders half to two-thirds of people end at the limit, so the fit spends range
undoing the game's own proportions (the longer nose and shorter lower face, D2) before reaching what makes a person
look like themselves. That fits the cheat bound's gain from a wider range.

What this means for the game-Sim exam: its findings stand (the loss in reading face points, the learned mapping not
adopted, the cheat bound), but it can't see this push, because game Sims have no such gap. Nothing was adopted on
game Sims alone. How much of the push is anatomy and how much is the face point reader misreading the Sim head isn't
known yet; the lifelike test heads (B13) answer that. The owner added three items to the start of 0.67 (8 Dec: "Yes,
add all three"):
- **B12 people's likeness test:** a blind page with "which looks more like them" pairs and line-ups, and the judges'
  identity margin (own photo against the other portraits'), so a change that only makes every Sim look more human
  doesn't count; the cheat bound is re-scored that way too.
- **B13 lifelike test heads:** MakeHuman heads with a known 3D shape rendered in Blender, run through the photo reading
  and scored in mm against the true shape.
- **B14 the exact mapping:** average human plus what's distinctive, carried across to the average Sim (literal copying
  kept as a candidate), solved exactly on the game's formula; its settings chosen by people's choices.

### A human-made reference: Rod Humble (8 Dec)

The owner pointed out that FreeTime's NPC Rod Humble (EA's Sims label head at the time) was made by the game's artists
to look like the real man. His face is stored in EP7's `objects.package` (group 0x7fb8b3df, "NPC - Unique - Rod
Humble 2", all twelve keys), with his own hairstyle `amHairRodHumble`. Photo: the only free-licence one, a 2011 crop
by Chris Hecker (CC BY-SA 2.0; `downloads\rod-humble\SOURCES.txt`), three years after FreeTime.

- **The artist's Rod** is 7.06 mm per point from the plain male head (the 16 Strangetown test Sims average 4.62), with several
  values past ±1 (Mouth width −1.34, Brow roll −1.22, Nose long/short −0.99): a strong, caricature-like face. Templates
  and sliders rebuild it to 1.07 mm (Cmay 0.65 plus sliders), sliders alone to 2.42 mm.
- **The artist didn't apply the shared push:** the cosine of his sliders with the people's average push is 0.14.
- **Our fit is a different face:** 9.83 mm from the artist's Rod without the search and 9.95 mm with it, further than
  the plain head (7.06). Its sliders point nowhere near the artist's (cosine −0.07 and 0.00) and close to the shared
  push (0.54, 0.46). The fit picked dark brown eyes; his are blue.
- **The judges**, all four faces drawn the same way (light skin, dark blue eyes, the same brown hair, not his own
  style). Score against his photo, then the identity margin (against the mean of ten other tuning-set men) and his
  photo's rank among the eleven:

| Face | SFace | margin | rank | FaceNet | margin | rank |
|---|---|---|---|---|---|---|
| Plain head | 0.044 | −0.064 | 7 | 0.027 | −0.069 | 8 |
| The artist's Rod | 0.159 | +0.010 | 5 | 0.026 | −0.062 | 7 |
| Our fit, no search | 0.120 | +0.011 | 5 | 0.180 | +0.136 | 1 |
| Our fit, with the search | 0.173 | +0.049 | 4 | 0.108 | +0.029 | 4 |

One photo and single pairs, so these are well inside the judges' noise; neither judge picks out the artist's Rod
clearly. By eye, the artist's Rod keeps his long, narrow face, narrow chin and small mouth, while our fits come out
wider in the jaw, cheeks and mouth. It's one example, but it points the same way as the shared push: a human maker
carries over what's distinctive, the literal fit copies proportions, and the face judges can't be trusted to tell
the two apart. B12's people's test is the measure; Rod's game face and photos join it as a reference case.

**Two more photos (the owner's, 8 Dec; source and licence unknown, measuring only, `downloads\rod-humble`):** longer
hair, closer to the game's era. Photo 2 is front on, photo 3 slightly turned.
- **Our fit is steady without the search:** the three photos give faces 1.3-2.4 mm apart (sliders cosine 0.87-0.95).
  With the search they scatter to 3.5-9.6 mm apart (cosine 0.61-0.76), so the search wanders far from what the photo
  shows. That's a measure for 0.67's search work: the same person's photos should give the same face.
- **Still a different face from the artist's:** every fit is 9.0-10.5 mm from the artist's Rod (cosine −0.07 to
  0.06), and the mean of the three less the shared push is no closer (8.1 mm, cosine −0.20). Run through the same
  photo reading, the drawn game Rod reads only partly back (6.78 mm from its own face, cosine 0.29, as the game-Sim
  exam found), and the photo fits don't match that reading either (cosine −0.19 to −0.05). The fit picked a different
  eye colour from each photo (dark brown, dark blue, green); his are blue-grey.
- **The judges, every face against all three photos and ten other men** (margin: mean over his three photos less the
  mean over the others; rank: where each of his photos falls among the ten men, 1 = above all of them):

| Face | SFace margin | SFace ranks | FaceNet margin | FaceNet ranks |
|---|---|---|---|---|
| Plain head | −0.065 | 7, 7, 9 | +0.062 | 8, 3, 3 |
| The artist's Rod | +0.021 | 5, 5, 5 | +0.085 | 7, 3, 3 |
| Our fit of photo 1, no search | −0.014 | 5, 6, 6 | +0.249 | 1, 1, 1 |
| Our fit of photo 2, no search | +0.033 | 4, 4, 4 | +0.253 | 4, 1, 1 |
| Our fit of photo 3, no search | +0.043 | 4, 4, 4 | +0.266 | 4, 1, 1 |
| Our fit of photo 2, search | +0.165 | 2, 1, 1 | +0.309 | 2, 1, 1 |
| Our fit of photo 3, search | +0.162 | 2, 1, 1 | +0.272 | 4, 1, 1 |

  The searched fits chase SFace on their own photo, but they also rank first on his other photos, which they never
  saw, and FaceNet agrees. So both judges find our fits more like him than the artist's Rod, on photos the fit didn't
  use. By eye the artist's version still keeps his long, narrow face better; our fits carry a half smile into the
  mouth corners (Mouth corners at +1 on photos 2 and 3), which is B1's expression problem.

So Rod doesn't settle literal against distinctive: the judges prefer our literal fits, while the eye and the artist
prefer the narrow caricature, and the judges are known to favour human-like proportions. That's exactly the
disagreement B12's people's test is for, and Rod is now its reference case: the artist's version, our fits and the
B14 candidates, judged by people against his three photos.

**Added to 0.67 from this (owner, 8 Dec: "Yes, add both"):**
- **B4 rewritten:** the Sims-style face copies the artist's method. The expression comes off, then the shared push;
  what's distinctive is measured in human spread, and only what's beyond the reading's own noise is kept. Those
  features are carried onto real Sims' average face in the game's spread with a gain above 1, then a template start
  and an exact solve. It's built in 0.67 beside B14, and Rod is its calibration case once B13 shows the reading gets
  face width and jaw shape right.
- **D3 hair made to the photo:** the closest game hairstyle reshaped to the photo's hair outline and recoloured in its
  own texture, drawn by the existing hair code. Rod's own `amHairRodHumble` is the reference. Studio only until 0.73's
  mesh study.
- **A new search check:** one person's photos should give the same face. Rod's three photos give faces 1.3-2.4 mm apart
  without the search and up to 9.6 mm apart with it.

### B12, the people's likeness test: first set (8 Dec)
`tools/likeness_test.py` serves a blind page on 127.0.0.1 (never 8722-8799) and keeps every answer the moment it's
given, so a session can stop and carry on. The page never learns which method made a face: labels stay on the
server, and the sides are swapped at random. `summary` gives each pair's counts, a Bradley-Terry score per method
and each method's line-up hits against chance.

The first set is 136 questions, about 15 minutes, kept in `Desktop\Claude\likeness-test` with its 111 pictures:
- **Four faces per portrait** (the 24 tuning portraits and Rod's three photos), from the no-search fit (`prop-ns`):
  plain (no sliders); literal (the fit as it is); distinct (the shared push for that sex taken off); and a first
  Sims-style try (distinct, small values under 0.15 dropped, the rest × 1.6, within ±1.5). Rod also has the
  artist's face.
- **98 pairs:** literal, distinct and Sims style against each other for every portrait; plain against literal for 8
  (a sanity check: literal should win); the artist's Rod against our three for each of his photos.
- **38 line-ups:** 12 portraits × 3 methods, plus the artist's Rod and our literal Rod. Each has the right photo and 4
  foils of the same sex, nearest in age band (child, teen, adult, elder, read from the pictures; nothing about
  background or skin tone is labelled).
- **Every Sim has the same hair, brows, eyes and skin tone**, so this set judges face shape alone. The set with each
  Sim's own hair and colours follows once D1 and B10 exist.

**The owner's answers (8 Dec, 118 of 136; a first try judged on a different question was set aside):**

| Pair | Picks | Can't tell | Sign test p |
|---|---|---|---|
| distinct against Sims-style try | 17 : 2 | 5 | 0.001 |
| plain against literal | 6 : 1 | 0 | 0.13 |
| literal against distinct | 13 : 9 | 1 | 0.52 |
| Sims-style try against literal | 12 : 10 | 1 | 0.83 |
| the artist's Rod against our three | 5 : 3 | 0 | (too few) |

Bradley-Terry: plain 1.93, artist 1.00, distinct 0.91, literal 0.71, Sims-style try 0.45. Line-ups: the owner
picked the right person 20 times in 29 (69%, chance 20%): literal 9 of 11, Sims-style 5 of 8, distinct 5 of 9, the
artist's Rod 1 of 1. While answering, the owner noted that the literal faces' features look far too small on a Sim
head: the shared push narrowing the eyes and shrinking the ears.

**The judges against people:**

| Judge | Agrees on pairs (ties left out) | p | Line-ups right |
|---|---|---|---|
| SFace | 43 of 75 (57%) | 0.25 | 9 of 30 |
| SFace, identity margin | 41 of 75 (55%) | 0.49 | |
| FaceNet | 41 of 75 (55%) | 0.49 | 9 of 30 |
| FaceNet, identity margin | 44 of 75 (59%) | 0.17 | |

What this says, with one rater and small counts:
- **Neither judge passes B12's check.** Their pair picks are no better than a coin, and they find the right person in
  a line-up 9 times in 30, against the owner's 20 in 29. So they can't steer the mapping's settings, and a search
  that chases them (0.63's) may be moving faces in ways people don't see. This agrees with Rod's searched faces
  scattering. From here F4's "better" needs people's choices as well; the judges stay as a guard against big drops.
- **The Sims-style try is too strong.** Gain 1.6 lost to distinct 17 to 2. B4 starts at the research's 15-45% steps.
- **Plain beat literal 6 to 1.** It's only 7 pairs, but it points at the fit adding changes that make faces look less
  like the person. The photo reading's exam (B13) is the way to find out which ones.
- **Literal against distinct is open** (13 to 9). Taking the push off didn't lose likeness, and the owner sees the
  literal faces' features as too small, so B14 tries both, with B13's heads to separate real anatomy from misreading.

A second, shorter round comes once B13 and B14 have candidates: plain against distinct, three Sims-style gains, and
each Sim's own hair and colours.

### B13, lifelike test heads with a known shape (8 Dec)
**The heads.** 48 MakeHuman heads made with its Blender add-on (MPFB, outputs CC0), rendered in Cycles with skin,
eyes, brows, hair, clothes and studio light. They cover men and women at four ages (child, teen, adult and elder), with
an average head and five varied heads for each pair. Each head has four views: front (85 mm lens at 1.2 m), turned
15° and 30°, and a selfie (26 mm at 0.4 m), so 192 pictures. Downloads are in `Desktop\Claude\downloads\mh-heads` with
hashes and licences: Blender 5.3.1 portable (its zip matches the official hash), MPFB and the CC0 asset pack. The tools
are in `tools/test_heads` (`make_heads.py`, `heads_blender.py`, `upload.py`, `read.js`, `analyse.py`), for measuring
only. Each face point is matched to a point on the MakeHuman body that sits within 1.27 mm of it on all eight average
heads.

**The photo reading's error, mm per point** (MediaPipe's points laid on the true points by turn, size and shift; the
shared habit is the part every head has in common):

| View | In the picture | Shared habit | Depth | Depth too deep by | Lens (perspective) |
|---|---|---|---|---|---|
| Front | 2.68 | 1.43 | 15.3 | 15% | 1.31 |
| Turned 15° | 4.44 | 3.79 | 14.7 | 12% | 1.28 |
| Turned 30° | 7.49 | 7.05 | 13.3 | 8% | 1.21 |
| Selfie | 3.01 | 1.93 | 15.8 | 14% | 3.82 |

Front view by region (all, then shared habit): outline 4.16 / 2.13, brows 3.17 / 1.88, nose 2.34 / 1.07, lips 1.98 /
0.91, eyes 1.78 / 0.75. By age: child 2.32, teen 2.95, adult 2.41, elder 2.96.
- **In the picture the reading is good** (2-3 mm front-on; about half of that is a shared habit that can be taken
  off), and worst at the face outline and brows.
- **Turned heads are mostly a shared habit.** At 30° the error is 7.5 mm, of which 7 mm is the same on every head,
  mostly at the outline. So it can be learned and corrected per angle, which matters for B5's side photos.
- **Depth is the weak part:** 13-16 mm, read 8-15% too deep, with the lower face (lips, chin) read too far back.
  Today's fit already gives depth a weight of 0.3, and this supports keeping it low.
- **A selfie's lens adds 3.8 mm** against 1.3 mm at portrait distance.

**The mapping: where the shared push comes from.** Each head goes through the server's photo fit three ways:
- **read**, today's route: the photo's points against MediaPipe's reading of the plain Sim head;
- **middle**: the head's true points against that same reading of the Sim head;
- **true**: the true points against the plain Sim head's own vertices.

| Per sex (24 heads each) | Men | Women |
|---|---|---|
| Size of the average fit (slider units): read / true | 1.81 / 3.83 | 1.74 / 3.19 |
| Average fit against real people's shared push (cosine): read / true | 0.46 / 0.46 | 0.68 / 0.29 |
| Same, depth left out: read / true | 0.51 / 0.41 | 0.64 / 0.35 |
| Sliders at the ±1 limit: read / middle / true | 4% / 33% / 22% | 5% / 28% / 17% |
| Share of the asked move the sliders can't make (resid): read / true | 0.47 / 0.86 | 0.52 / 0.86 |
| Same, depth left out: read / true | 0.46 / 0.62 | 0.51 / 0.59 |

- **The shared push is mostly real.** MakeHuman heads read through today's route get the same push real people get
  (cosine 0.46-0.68). Their true shape against the Sim head points the same way (0.29-0.46), and is about twice as
  big. So a human face really does differ from the Sim head in that direction, as D2's measured gap says. The reading
  isn't inventing it: it sees about half of it, and least of all the depth.
- **Most of the true gap is depth, and the sliders can't make it.** A human face sits about 10 mm further from the Sim
  head front to back than across or up. The fit leaves 86% of the true move unmade with depth, and 60% without it.
  This is why copying a person literally can't work. It also fits the owner's note on B12 that literal features look
  too small: the fit spends its range on a gap the game can't close.
- **What makes a head itself does come through.** Taking each sex's average off both the read and the true fits, so
  that each head's own difference is compared, the reading's difference points the way of the true one at a cosine of
  0.48-0.53 (0.56-0.63 with depth left out). It is 78-92% of the true size. That is clearly better than chance (about
  0 across 60 sliders), but noisy. B14 and B4 should therefore start from "distinct", not "literal", and keep only
  the strongest differences, as B4's step 4 says.
- **The game's ceiling.** With perfect points, a head's own difference from the average head of its sex and age
  (median 4.6 mm per point) is made by the sliders up to a resid of 0.59 (0.52 without depth), with 6% at the
  limit. So the sliders can carry roughly two thirds of what makes a face itself, measured by squared size. Nothing
  past that is worth chasing.

**A bug found on the way, fixed in this version:** the page's shared face model (used by `findFaces`, `headMap` and
the photo dialog) froze in a long visit and gave the first picture's face for every later one (121 of 192 renders).
The cause was a pile-up in the page:
- MediaPipe draws each picture through a WebGL context of its own, even on the CPU.
- `findFaces` made and closed a pose model for every photo, about five contexts each, and closed ones weren't freed.
- After about 440 contexts (some 85 photos), the browser dropped the oldest live one: the shared face model's.
- With that fixed, the next limit was memory: each model made and closed per photo kept its memory until the
  browser tidied up.

The fix:
- Every MediaPipe task in the page is now made by one helper (`mpTask`) on a canvas of its own, and closing a task
  frees its context at once.
- The shared face model and the hair segmenter are made again if their context is ever lost.
- Photos share one pose model, kept like the face model.

Checked: 600 `findFaces` calls in one page with no wrong reading, only three WebGL contexts made in all, and about
ten times quicker. With the scene open, `headMap` works for both sexes, and the Studio page checks pass. Earlier
results stand: 799 fits in 94 bench files have no two portraits with the same fit, which a frozen model would have
given.

### B14, the mapping: first measurements on the B13 heads (8 Dec)
Every figure is the cosine between the sliders a route gives for a head's own difference from its average head and the
sliders the true difference gives (1 = the same direction, 0 = unrelated). 40 varied heads, front view.

| Route | Cosine | Size against the truth |
|---|---|---|
| Today's fit less the average head's fit, in slider units (B12's distinct) | 0.42 | 0.79 |
| The average head's read points taken off first, then one fit (point space) | 0.45 | 0.79 |
| The same, × 1.5 / × 2 | 0.46 / 0.44 | 1.19 / 1.45 |
| Depth weight 0.3 / 0.1 / 0 / 1 (truth at full depth) | 0.43 / 0.44 / 0.45 / 0.42 | |
| Outline and brows counted for less (several weightings) | 0.45 | |
| The mean of the other heads' readings taken off instead of the average head's | 0.43 | |
| Three views averaged (front, selfie, 15°) | 0.45 | |
| Perfect points in the picture, no depth | 0.83 | |
| The same with random noise of 1.6 / 2.3 / 3.5 mm a coordinate | 0.74 / 0.67 / 0.57 | |
| facepoints instead of MediaPipe (point space) | 0.44 | 1.01 |

What it says:
- **Taking the average off in point space is a little better** than taking it off in slider units, and it's the
  route B14 uses.
- **The reading is the limit, and its error belongs to the face, not the picture.** Perfect points would give 0.83,
  and even 3.5 mm of random noise would leave 0.57. MediaPipe's 0.45 is worse than that, and averaging three views
  doesn't help. So MediaPipe reads each face pulled towards its own idea of a face, in ways that depend on the face.
  For B5, this means more photos of one person won't sharpen the shape much. It may still help colours, hair and
  depth.
- **Depth weight, region weights and gains up to 1.5 barely matter** to the direction. Gains only change the size.
- **facepoints** (Myned AI, October 2026, 620 points; weights CC BY-NC 4.0, downloaded for measuring only into
  `downloads\facepoints`, hash checked) reads differences at their full size where MediaPipe reads them at 80%.
  But it points no closer to the truth (0.44), its picture error is about the same (2.77 mm front-on against 2.68),
  and it is worse on turned heads (9.9 mm at 30° against 7.5). Not adopted, so its licence needs no decision.

**Built (measuring only, off by default):**
- `PH.distinct` (bench: `distinct: true`) takes the average person's moves for the photo's sex off before the fit,
  its rounds and the likeness search's guard. The average comes from `studio/web/photo_average_moves.json`: 10 men
  and 14 women from the tuning portraits' no-search run (prop-ns), with the held-out portraits left out.
- `PH.carry` (bench: `carry: true`) carries what's left across to the Sims, slider by slider: the Sim gets real
  Sims' mean plus the person's difference scaled by real Sims' spread over people's (at most 1). The table is the
  same file's `carry` entry: real Sims' mean and spread from `studio/face_prior.json`, people's spread from the
  distinct run b14-d100 on the same portraits. The median scale is 0.40 for men and 0.32 for women, so a person's
  differences shrink to Sim size.
- `PH.styleGain` (bench: `styleGain`) multiplies the carried difference: 0 is the average Sim, 1 makes the person
  as unusual among Sims as among people, above 1 is B4's Sims-style face on every feature.
- `PH.fewTop` and `PH.fewPush` (bench: `fewTop`, `fewPush`) are B4 the artist's way, from the anthropometry session's
  reading of Rod Humble's Sim (`TS2Anthropometry\FACES_VS_REAL_LIFE.md`): only the few features furthest from
  people's average (past 1 SD of people's spread; Eye Closeness, Nostril Width and Upper Lip Pinch left out as
  noise) move, each to `fewPush` of real Sims' spread from their mean, and the rest stay at the average Sim.
- Today's literal fit is unchanged: `b14-lit` gives the same sliders as prop-ns on all 24 portraits, to the last
  digit.

**The ladder on the 24 tuning portraits** (no search, 3 rounds; size is the slider vector's length, men / women):

| Run | Size | At ±1 | Own direction against literal |
|---|---|---|---|
| Literal (today, `b14-lit`) | 4.40 / 4.39 | 24% / 23% | 1.00 |
| Distinct, not carried (`b14-d100`) | 4.10 / 4.27 | 17% / 20% | 0.81 / 0.86 |
| Average Sim (carried, gain 0, `b14-c000`) | 0.26 / 0.27 | 0% | none |
| Carried, gain 1 (`b14-c100`) | 1.51 / 1.34 | 0% | 0.79 / 0.80 |
| Carried, gain 2 (Sims style on everything, `b14-c200`) | 3.00 / 2.60 | 1% / 0% | 0.79 / 0.80 |
| Few features: top 3 / top 4 at 2 Sims SD (`b14-f3`, `b14-f4`) | 0.69 / 0.65, 0.81 / 0.79 | 0% | 0.29-0.34 |
| Few features: top 4 at 3 Sims SD (`b14-f4p3`) | 1.17 / 1.12 | 0% | 0.33 / 0.34 |
| Real Sims, typical (`face_prior.json`) | 1.51 / 1.32 | | |

Carried at gain 1 gives faces exactly as varied as the game's own Sims, with nothing at the limit, and keeps most of
each person's own direction. Distinct alone removes the push but still asks for human-sized differences, which the
sliders can't give without hitting their limits.

On the pictures (photo, literal, carried 1, carried 2, few top 4 at 3 SD, distinct, for a7, a2, b1 and b22), literal
keeps the most of the person (a7's broad nose and full lips) but also their expression (b1's and b22's laughs become
wide mouths, B1's job). Carried and few-features faces look like ordinary Sims and lose some of what stands out. At
2 Sims SD the few-features faces are hard to tell from the average Sim, so round 2 uses 3 SD: the artist's Rod moved
his few features further still, several past ±1.

**Round 2 of people's choices** (`Desktop\Claude\likeness-test\round2`, 144 questions, about 20 minutes): 120
pairs, five per portrait (average against carried, carried against few features, carried against Sims style, Sims
style against distinct, distinct against literal), and 24 line-ups (carried and few features for 12 portraits).
Each Sim wears its own hair, skin, hair and eye colours. The answers decide the mapping and B4's settings; the
judges are only a guard.

**The owner's answers (144, 8 Dec):**

| Pair | Result |
|---|---|
| Average Sim against carried | 8 to 14 (2 can't tell) |
| Carried against few features | 14 to 10 |
| Carried against Sims style | 16 to 8 |
| Sims style against distinct | 22 to 2 |
| Distinct against literal | 16 to 8 |
| Bradley-Terry | carried 1.87, Sims style 1.33, few features 1.21, average Sim 1.05, distinct 0.32, literal 0.21 |
| Line-ups | carried: the right person 6 times in 10 (2 by chance); few features 2 in 10 (chance) |

The judges, as a guard (no search, 23 portraits): SFace literal 0.157, carried 0.141, Sims style 0.149, few features
0.118, average Sim 0.113; FaceNet 0.130, 0.123, 0.148, 0.103, 0.087. Both judges rank the faces nearer to a human
higher, as in round 1, where they agreed with the owner no more often than chance.

**Decision:** the carried face (gain 1) is the photo dialog's default for adults (`PHOTO_DISTINCT`, `PHOTO_CARRY`
in scene.js; the bench can still set `distinct: false` for the literal fit). It's the clearest winner in both pairs
and line-ups, and makes faces exactly as varied as the game's own Sims. B4's Sims-style face starts from it: gain 2
on everything lost 8 to 16, and a few strong features lost 10 to 14 with line-ups at chance, so neither is the
Sims-style default yet. The automatic likeness search no longer runs by itself (`PHOTO_AUTO_SEARCH`): it chases the
judges, which pull the face back towards literal; Find a closer likeness still runs it on request. The search's
guard, range and length are the next item, judged by people's choices and the same-person check.

Not yet covered: children and teens keep the literal fit, because the averages are the adult head's. They need
their own average moves (B11's tuning portraits by age band). Elders are fitted as adults since B11 (below), so they
get the carried face.

### B1 and B11 on the ground-truth exam (8-9 Dec)
Game Sims from Strangetown drawn by Studio's face view and put through the photo fit as if they were photos (literal
fit, no search, three rounds), against the face the game stored for them, in mm a point over the head.

**B1, the expression** (16 adults, drawn with the game's own smile and laugh; the answer is still their neutral face):

| Run | Neutral | Smile | Laugh |
|---|---|---|---|
| Nothing done | 5.34 | 6.44 | 8.33 |
| Smiling points count for less (0.7, the cheap baseline) | 5.35 | 6.45 | 8.23 |
| Expression taken off, half strength | 5.28 | 6.22 (12 of 16 closer) | 7.31 (15 of 16) |
| Expression taken off, full strength | 5.32 | 6.13 (13 of 16) | 6.62 (16 of 16) |
| The same with the round guard (below) | 4.94 | | 6.35 (16 of 16) |

The plain head is 4.62. Taking the expression off at full strength wins clearly and costs nothing on neutral faces;
the cheap baseline does nothing, so it isn't used. **Adopted:** `PHOTO_EXPR = 1` (the bench's `expr` still sets
it). Because the carried face takes the average person's moves off, the averages are rebuilt with each portrait's
expression taken off first (run `b1p-lit`; they move by up to 2.5 mm a point, mostly the average smile), so the
smile isn't taken off twice.

**The round guard.** The fit's three rounds draw the Sim, read it again and ask for what's still off. Where the
face model barely sees a slider's change (girls' and teen girls' heads: slopes of seen against true moves near 0,
against 0.1-0.4 for boys and adults) each round asks for more until sliders sit at their ends: teen girls fitted on
their own head ended with 6.8 sliders at ±1 and 4.8-7.4 mm against 2.7-3.6 for doing nothing. **Adopted:**
`PH.bestRound` (on by default) draws each round's fit and keeps the one whose drawn face came closest to what was
asked. Neutral adults 5.34 to 4.94 mm (11 of 16 closer, none worse); laughing 6.62 to 6.35 (8 closer, none worse).

**B11, the photo's age** (24 Sims: 4 children, 4 teens and 4 elders of each sex, drawn at their own age). The
first runs were void: the server hadn't been restarted, so its fit ignored the age and every drawn Sim was refused (a
blank picture). Re-run on 9 Dec with the new code:

| Fitted on | Child | Teen | Elder men | Elder women |
|---|---|---|---|---|
| The adult head (as before) | 2.99 | 3.96 | 5.01 | 3.46 |
| Their own age's head | 2.12 | 3.73 | 5.09 | 3.84 |
| The adult head, with the round guard | 2.89 | 3.66 | 4.94 | 3.29 |
| Their own age's head, with the round guard | **1.97** | **3.58** | 5.04 | 3.48 |
| Doing nothing | 1.75 | 2.76 | 5.07 | 3.22 |

Children and teens fit clearly closer on their own head; elders don't (their sliders mostly reach as far as an
adult's, and the elder scales that differ make it worse). **Built:** an Age menu beside Sex in the photo dialog
(Child, Teen, Adult, Elder; Adult first chosen). Children and teens are fitted on their own head with the game's
scales for it; elders are fitted as adults (adult head, averages and carried face) and then drawn and saved as
elders. The photo Sim keeps the age and is first shown at it in a scene. The old "put them in the scene as an elder"
step is now a hint to choose Elder. The exam also found that Studio draws elder women on the adult woman's head
(571 points, plan A1b), so the server's fit uses that head's columns for them. No automatic suggestion yet: research
found no age model with a clear licence for this use (MiVOLO's weights are non-commercial; Kámárí's training data and
author are unclear), so the menu ships alone, as the plan allows.

The exam's fits are all still worse than doing nothing, at every age: the photo reading of a drawn Sim is the limit
(B13), so these figures compare methods rather than promise likeness.

### The likeness search on the carried face: guard, range and length (9 Dec)
Find a closer likeness (CMA-ES, 120 tries, the face-points guard at 1.15 of the start's gap) run on the new
default (carried face, expression taken off, round guard) for the 24 tuning portraits and Rod's three photos. New
measuring setting `PH.searchHold`: each slider kept within that many real-Sims spreads (the carry table) of where
the search started, so it can only refine the face it was given.

| Run | Rod's 3 photos apart | Moved from no search | SFace own / margin | FaceNet own / margin | Rod, his other photos: SFace / FaceNet margin |
|---|---|---|---|---|---|
| No search | 1.47 mm | | 0.135 / +0.022 | 0.122 / +0.050 | −0.099 / +0.058 |
| Held within half a spread | 2.57 | 1.28 mm | 0.157 / +0.043 | 0.148 / +0.074 | −0.052 / +0.076 |
| Held within one spread | 3.50 | 2.12 | 0.184 / +0.069 | 0.172 / +0.100 | −0.041 / +0.080 |
| Today's search | 5.42 | 4.95 (up to 10.7) | 0.244 / +0.133 | 0.235 / +0.162 | +0.110 / +0.272 |

Margin: a Sim's likeness to its own photo less its mean likeness to the other photos of that sex. The last column
is the fairest the judges can give: a Sim made from one of Rod's photos against his other two photos, which its search
never saw, less against the other men's (6 pairs, so rough). What it shows:
- Both judges' gains grow with how far the search moves, and so does the scatter between one person's photos.
- Today's search gains much more than the held ones, on the unseen photos too. So by the judges it adds something
  of the person, not only of the photo. But the judges agreed with the owner no more often than chance in round 1,
  and the search is built to please them, so this needs people's choices.
- **Round 3 of people's choices** (`Desktop\Claude\likeness-test\round3`, 114 questions, about 15 minutes):
  no search, held within one spread, and today's search, in pairs for every portrait and Rod's photos; line-ups
  for 12 portraits (no search and today's); and line-ups where the Sim made from one of Rod's photos has to be found by
  another of his photos (all three). The search stays as it is (on request only) until the answers are in.
- **The answers (owner, 9 Dec, all 114):** Bradley-Terry no search 1.64, held within one spread 1.10, today's search
  0.25. No search beat today's 24 to 3 and the held one 16 to 11; held beat today's 22 to 5. Line-ups (right of
  five; 20% by chance): today's search 7 of 12, no search 6 of 14, held 0 of 3 (too few to read). So people don't
  see the judges' gain: the further the search moves the face, the less they like it, with no clear gain in being
  picked out. The default stays no search, and B2's closer look stays unbuilt.
- **Kept (owner's choice): "Find a closer likeness" stays, held within one spread** (`PHOTO_SEARCH_HOLD = 1`;
  `PH.searchHold = 0` is the free search, for measuring). Checked on three made faces with 40 tries: held, no slider
  moved more than 1.00 spread from the face it started from; free, up to 4.31. If the spread table can't be read,
  the button leaves the face as it is rather than searching freely.

### D1, hair outlines on the whole head (9 Dec)
Until now each hairstyle's outline counted every hair triangle, including hair that sits behind the head (the back
of a ponytail, a bun, long hair falling behind). A photo only shows hair in front of the head, so those styles looked
bigger than they are. New: the outline leaves out hair that the face or the bald scalp (`<stage>hairbald`) covers.
Each cell keeps the nearest head depth in front, and a hair point counts only if it is at that depth or nearer.
Elders use the adult scalp, as in the game.

**The hairstyle exam** (`StudioBench.hairs`): 24 game Sims (16 adults, 8 elders) drawn with their own hair. Each
picture goes through the photo's hairstyle search, and the exam records where their own style comes (colours of one
style count as one). 7 wear a hat or a Create-a-Sim-only style that isn't in the list, so 17 can be found. Two faults
in the first run were the exam's, not the search's:
- "casie_" styles were counted as missed even when they came first.
- The drawn head's grey backdrop hid grey hair from the photo's hair finder. A blue backdrop hid red hair instead.

Both were fixed: names now match without "casie_", and the exam draws on beige (Studio's head drawing takes a
backdrop colour, grey by default as before). Four other backdrops gave the same picture:

| Outline | Own style first | In the top five | Median place |
|---|---|---|---|
| Every hair triangle (as before) | 7 | 11 | 3 |
| Hair behind the head left out | **8** | **16** | **2** |

8 Sims came closer and 2 dropped one or two places (an updo 1 → 3, a combed crop 3 → 4). On Rod Humble's three
real photos his own style (`amhairrodhumble`) went from 17th, 14th and 14th to 5th, 4th and 4th. **Adopted**
(`HAIR_HEAD`). Still open: very short grey crops on elders score near zero on every backdrop, because the photo's
hair finder doesn't see them. That is a limit of the hair finder, not of the outline. (Found in 3D plan B,
`HAIR_GREY`.)

### D3, the hairstyle made to the photo (9 Dec)
Built, off by default (`PHOTO_HAIR_SHAPE`), because it waits on people's choices. After the closest style is found,
the server bends it towards the photo's hair (`hair_shape_fit`):
- The head's outline seen front on (face and bald scalp) is measured in 72 directions from a point a little above
  its middle.
- For each direction, it compares how far the photo's hair reaches past that outline with how far the style's
  visible hair does. A stray patch further out doesn't count, and nor does a direction where the photo ends before
  the hair.
- The ratios become one smooth factor round the head: a short wave series (9 numbers), held gently, and limited to
  0.9-1.4 of the style's own reach.
- Hair outside the head's outline moves in or out by that factor. The roots, everything inside the outline, the
  depth and the back stay as the style made them.
- The shape is kept only if the outline comes closer to the photo's hair. It is stored with the photo Sim as
  `hshape` and drawn wherever their own style is (a small `reshape` hook in face3d's hair code, which does nothing
  unless it's given one).

**The exam:** the 17 game Sims whose style can be found, each starting from the closest style that isn't their own,
scored on how much of that style's outline overlaps their real style's outline:

| Limit on the factor | Better | Worse | Mean overlap with their real style |
|---|---|---|---|
| None (as found) | | | 0.727 |
| 0.75-1.4, 4 waves | 7 | 2 (−0.014, −0.047) | 0.739 |
| 0.75-1.4, 2 waves | 7 | 2 | 0.739 |
| 0.6-1.6, 6 waves | 7 | 2 (−0.028, −0.051) | 0.739 |
| 0.9-1.6, 4 waves | 8 | 1 | 0.742 |
| **0.9-1.4, 4 waves (chosen)** | 8 | 2 (−0.004, −0.008) | **0.741** |

The worse cases at the wider limits were short men's crops shrunk too far, following the photo's hair finder, which
misses the soft edges of short hair. 1.4 was kept as the top limit, because 1.6 gained nothing worth the risk of
hair the game wouldn't draw. Drawn side by side (closest style, then made to the picture), the made styles move the
right way with no torn triangles: a short style fills out at the sides towards the real messy cut, and a slicked
style grows fuller.

The gain is real but small (+0.014 overlap), and the photo's hair finder sets the ceiling: even their own style
overlaps the picture's hair by only 0.62. **Next:** put it in front of people in the next blind round (same Sim,
closest style against made to the photo), and switch it on only if they pick it. Recolouring to the photo's own hair
colour waits for B10 (0.69).

### B3, D2 and B2 after the carried face (9 Dec)
All three were planned against the old literal fit. The carried face (B14, adopted from round 2) changes what each
one would do:
- **B3, a prior from real Sims: retired.** The carried face already places every slider at real Sims' average plus
  the person's difference times real Sims' spread over people's. So it is centred and spread as real Sims are, which
  is what B3's prior was for. Adding the prior to the fit underneath would pull the person's difference from
  people's average, a quantity in human units, towards the Sims' average, counting the same thing twice. On the
  literal fit it was already tried and not kept (strength 1: FaceNet down 0.016, table above).
- **D2, the game's head against people's: done by construction.** The carried face removes the average person's
  photo reading (which holds the human-to-Sim gap: the longer Sim nose, the shorter lower face) and adds the
  average real Sim. So game-shaped features aren't read as the person's own, which is what D2 was to make sure of in
  B2 and B4.
- **B2, a closer look at unusual values: not needed for the default face.** Each carried slider's distance from real
  Sims' average, in real Sims' spread, is the person's own distance from people's average (at gain 1). So B2's two
  tests (past the game's 99th percentile, past 2.5 human SD) become one. On the 27 tuning portraits and Rod's photos:

| Run | Sliders past real Sims' 99% (expected by chance: 1%) | At ±1 | Median distance (real Sims' SD) |
|---|---|---|---|
| Carried face, no search (the default) | 9 of 1,431 (0.6%) | 0 | 0.65 |
| Search held within half a spread | 27 (1.9%) | 0 | 0.73 |
| Search held within one spread | 54 (3.8%) | 0 | 0.86 |
| Today's search (Find a closer likeness) | **334 (23.3%)** | 9 | 1.34 |

  The default face is no more unusual than real Sims are, so a closer look has nothing to catch. Today's search is
  another matter: almost a quarter of its sliders end further out than 99 in 100 real Sims, and every portrait has
  several. That goes into the round 3 decision. If people pick today's search, B2's check is built for its result
  (each slider held within the game's 99% unless a second look at the photo confirms it). If they pick the held
  search, or none, B2 stays unbuilt.

### 0.68, photo Sims as parents (E1, A6; 9 Dec)

- **How:** a photo Sim becomes a parent record of the shape `Planner.parent` gives (`photo_parent`): no stored
  faces, so `_shape` makes each age's and sex's face from their sliders with GameFaces (the §7 formula: one set of
  values, every stage head; babies plain). `Planner.children` / `_children` / `_load_parent` take such a record in
  place of a character file (the game folder then comes from the other parent, or the scene's neighbourhood); a
  file path is handled exactly as before.
- **Genes** (`photo_genes`): hair, skin and eye colours on both sides of each gene, as Create-a-Sim gives a new Sim;
  gene 5's dominant face parts drawn once by `ts2gen.reference.assign_dominant_regions` (the game's FUN_008fd490
  table) seeded by the photo Sim's id, so they never change. Real Sims in the scratch saves carry 1-7 dominant parts
  (mostly 3-5), which this matches.
- **Route:** `/api/studio/kids/<a>/<b>.json` takes `p<16 hex>` for a photo Sim; one no longer in My photo Sims is a
  404. Scene's Their child offers it for a photo Sim shown as a teen, adult or elder; saved scenes accept `p<id>`
  parents and carriers.
- **Checked:** photo + game Sim (red hair and green eyes from the photo Sim reach the baby's genes), photo + photo
  with twins (13 s, the same roll twice gives the same child), the child drawn in a scene; face_regress 63 of 63
  identical against HEAD (b2fe5a7), so game Sims' babies, faces and pets are untouched.
- **Not done here:** the tracker's Baby planner itself (index.html) doesn't list photo Sims; Babies points to Scene
  instead. Photo Sims into the game wait for 0.73's gates.

### 0.69, colours, several photos, body (B10, B5, B6, custom skins; 9 Dec)

**B10 colours from the game's own values.** A colour exam was built first (`StudioBench.colours`): photo Sims of
known skin tone, hair and eye colour (15% elders with grey hair) drawn at 512-720 px, some turned, under changed
light (brightness 0.6-1.3, warm or cool tint up to 0.15 a channel), saved as JPEG and read back by the dialog's own
reader. 37 real portraits (a1-a10, b1-b25, c1-c3) were labelled by hand from a contact sheet, borderline ones
allowing either answer. `tools/studio_colours.py` scores both.

| Colour reader | Exam, seed 777 (160) | Real portraits (labelled) |
|---|---|---|
| Hair, today's thresholds | 30% | 18 of 32 |
| Hair, nearest game colour (adopted) | 93% | 23 of 32 |
| Skin tone, today's thresholds | 43% | 17 of 37 |
| Skin tone, nearest game tone (built, off) | 77% | 20 of 37 |
| Eyes (unchanged) | 38% | 4 of 4 |

- **Hair (adopted, `PHOTO_GAME_COLOURS`):** the segmenter's hair from its darker half (past the shine, which made
  real black hair read brown), matched in L\*a\*b\* (lightness weighted 0.3) to the exam's means for the game's
  five colours; grey hair turns on the elder suggestion as before, and the colour picked is then the nearest of
  the other four.
  Exam per colour: black 34/34, blond 9 to 23 of 24, brown 4 to 36 of 40, grey 1 to 23 of 29, red 0 to 33 of 33.
  Real portraits: grey found 6 times in 8 (2), black 5 (3), brown 11 (12, one lost).
- **Skin tone (built, left off, `PHOTO_GAME_SKIN`):** segmenter face skin, evened by the whites of the eyes when
  they're seen clearly (white lighter than skin, chroma 10 or less). Better on the exam for every tone and on the
  real labels (17 to 20), but on 37 portraits the drawn Sim's skin came further from the photo's (colour gap 12.24
  to 13.21) and it read one deep-skinned boy (b9) as Light. Darker skin in real photos still reads too light under
  both rules; that's the next thing to fix before it goes on.
- **Eyes:** the exam's means did worse on real eyes (1 of 4), so the old rule stays.
- **F4 on the ten tuning portraits (3 seeds), hair only against 0.68:** SFace 0.151 to 0.151, FaceNet 0.114 to
  0.121, skin gap 12.55 to 12.54: no worse.
- **Custom skins:** none installed on this PC and none in the scratch saves, so offering them by nearest colour is
  parked until a test skin is available (the reader can't be checked on nothing).

**B5 several photos of one person, measured on the lifelike heads (B13) before building.** 48 heads, four views
each (front, selfie, turned 15 and 30 degrees); the photo reading's 3D shape laid on the true head, mm per point.

| Reading | mm |
|---|---|
| Front photo alone | 15.31 |
| Best other single view (turned 30) | 15.07 |
| Front + turned 30, laid together and averaged | 15.12 |
| All four averaged | 15.19 |
| All four, depth from the views (affine factorisation) | 15.20 |
| Front + selfie, depth from the views | 30.45 |

Averaging views gains at most 0.2 mm (about 1%), and depth from the views is no better than the face reader's own
until all four are used. The reading's error is mostly its own habit (B13: what every head shares), which more
photos of the same person repeat rather than cancel. So the multi-photo dialog isn't built: the stopping rule's
round with no measurable gain. Scripts: `b5_exam.py`, `b5_tri.py` (session scratchpad).

**B6 Body menu:** fit and fat need the outfit shapes and fitness skins (C1, C2), which aren't drawn anywhere yet.
It moves to 0.72 with them, where a photo Sim's Body menu uses the same machinery.

### 0.69b, the area colour reader (owner, 9 Dec: "an actual colour matching technique")

The photo's colours read area by area, as a colour checker would (`colourAreas`, `areaColours` in scene.js):
- **Skin:** nine areas (forehead and each side of it, under each eye, each cheek, the nose's bridge, the chin), each
  only where the segmenter finds face skin; in each, the darkest quarter (shadow, stubble) and brightest sixth (shine)
  left out and the median of the rest taken. Areas more than 8 L\* from the middle one (a shadowed side, a fringe)
  are dropped and the rest averaged. Replaces three small spots averaged with everything in them.
- **Eyes:** each iris's coloured ring (0.4 to 0.9 of its radius) inside the eyelid outline, the pupil, lashes and the
  window's reflection left out. Replaces a disc at the iris's middle, which was mostly pupil.
- **Light:** evened by the whites of the eyes, only when they're clearly white (colour within 12 of grey, L\* 50 or
  more and no darker than the skin). The picture's brightest pixels did best on the exam (95%) but worst on real
  portraits (12 of 37), because the exam's light change scales the whole picture and real photos don't; a colour cast
  alone did no better than the whites.
- **Matched** to the game's tones and iris colours as Studio draws them, read the same way (exam means, seed 4242).
- **Colour codes:** the dialog shows what it read under the colour menus ("From the photo: Skin #D8A9A7, eyes
  #4C5E76, hair #440217", with swatches), so the player can see why a choice was made.

| | Before | Area reader |
|---|---|---|
| Skin tone, fresh exam (160, seed 777) | 43% | 86% |
| Skin tone, 37 labelled portraits | 17 | 22 |
| Eye colour, fresh exam | 38% | 96% |
| Eye colour, 23 labelled portraits (newly labelled from eye close-ups) | 15 | 18 |
| SFace / FaceNet, ten tuning portraits | 0.151 / 0.121 | 0.146 / 0.119 (within F4's 0.005) |
| SFace / FaceNet, the other 26 | 0.118 / 0.109 | 0.119 / 0.116 |
| Drawn skin's colour gap to the photo, 37 | 12.23 | 12.12 |

- Light eyes are now found (grey, green, light blue: a2, a8, b1, b12, b15, Rod's three); before, almost every eye
  was dark brown. An iris too dark to read (L\* under 12) stays dark brown, which fixed three dark-eyed portraits.
- **Still weak:** exposure. A camera exposing for a dark face against a black background brightens it (a4 reads
  Light), and dim warm light darkens a light face (a1, a10 read Dark). Only 11 of 37 portraits show the eye whites
  clearly enough to even the light. The player can change any pick.
- Scripts: `areas_an.py` to `areas_an5.py` (session scratchpad); exam `col-areas-a`, `col-areas-b2`; real
  `col-real-areas`, `col-real-areas2`; judges `col-f4-hair` / `col-f4-areas`, `col-f4b-hair` / `col-f4b-areas`.

### 0.70, make-up and facial hair (B7, B9; 9 Dec)

**Make-up menus (B7).** The photo dialog gains Lipstick, Eyeshadow, Eyeliner and Blush menus listing the game's own
Create-a-Sim items (26, 20, 2 and 5; `studio/web/makeup.json`, built by `tools/make_makeup_table.py` from the
anthropometry session's make-up catalogue; items the game applies itself, costumes, face paint and full-face bases
left out). They're painted on the face texture in the game's layer order (blush, eyeshadow and eyeliner under facial
hair, lipstick over it), children to elders, as the game offers them.

**Lipstick suggestion.** `makeupColours` reads the lips (between the lip outline and the mouth's opening), the upper
eyelids and the cheeks as L\*a\*b\* offsets from the forehead's and nose's skin, so light and camera mostly cancel.
- **Exam with exact answers:** a plain Sim drawn bare and with each item at the four skin tones (216 drawings,
  `StudioBench.makeupSeen`, all read) gives each item's seen change from bare lips.
- **Bare reference:** bare lips' offset follows skin lightness in real photos (a straight line per channel, fitted
  on the 37 a/b/c portraits, nearly all bare).
- **Rule:** the photo's lips less that line, matched to each lipstick's drawn change at the nearest tone (lightness
  at a quarter); suggested when the lips are 1.5 of the line's spread from bare and the item is 10 units closer than
  none, for a woman of teen age or older as the player set her.
- **Labelled set:** 25 free portraits with make-up (`downloads\makeup-portraits`, Pexels, hashes in SOURCES.txt;
  d1-d25, 23 faces found), lipstick labelled by family.

| Lipstick suggestion | Result |
|---|---|
| Bare portraits given lipstick (37; leave-one-out line) | 0 (a5, a child, is the only near miss) |
| Make-up portraits with coloured lipstick given one | 12 of 17 (red and orange as Terracotta or Classic red, pink as Bright pink, dark as Dark maroon) |
| Nude or pale lips given one | 0 of 6 |
| Drawn Sim's lip colour gap to the photo, 12 given lipstick | 34.2 to 18.6 (all 12 closer) |
| SFace / FaceNet, 12 given lipstick (no search, paired) | +0.010 (9 of 12 no worse) / +0.017 (10 of 12) |
| SFace / FaceNet, all 23 | 0.129 to 0.135 / 0.157 to 0.166 |
| Ten tuning portraits | none given lipstick, so unchanged |

- **Eyeshadow and blush stay menu only:** the eyelid and cheek readings didn't separate made-up from bare faces
  (eyeshadow: 3 of 11 without it flagged at the margin that found 6 of 10 with it; blush: 2 of 3 found with 2 bare
  portraits flagged). The brow's shadow and the photo's light outweigh them. Eyeliner is too thin to read.
- Scripts: `mk_lib.py`, `mk_an.py` to `mk_an7.py`, `mk_dist.py` (session scratchpad); runs `makeup-seen-f`,
  `makeup-real`, `makeup-real-d`, `mk-d-on` / `mk-d-off`, `mk-a-on`.

**Facial hair suggestion (B9).** 0.63's suggestion (the face recogniser's guess) was dropped when the second judge
disagreed; B9 retries it by colour round the mouth and jaw.
- **Reading:** `makeupColours` also reads the moustache's place (between the nose's base and the upper lip), the
  chin and each side of the jaw below the mouth's corners: colour against the skin, plus speckle (the spread of
  lightness between the 20th and 80th percentiles, less the skin's own), which is what stubble shows.
- **Exam with exact answers:** a plain man drawn with each of the dialog's seven choices and none, at four skin tones
  and five hair colours (160 drawings, `StudioBench.beardSeen`, all read).
- **Labelled set:** 46 free men's portraits (`downloads\beard-portraits`, Pexels, hashes in SOURCES.txt; e1-e46),
  plus the 17 men and boys of the a/b/c set: 13 clean-shaven, 13 stubble, 12 moustache, 3 goatee, 22 beard.
- **Rule:** the three areas less the median of the clean-shaven photos, matched to each choice's drawn change at the
  photo's tone and any hair colour (the beard's colour then follows the hair picked), lightness at a quarter; None
  wins unless a choice is 5 units closer. Men of adult age or older, as the game's facial hair is.

| Facial hair suggestion | Result |
|---|---|
| Clean-shaven given facial hair | 0 of 13 |
| With facial hair given some | 32 of 50 (beards often as full stubble; moustaches 4 of 12) |
| Drawn Sim's jaw colour gap to the photo, 32 given some | closer for 24, 3.7 units on average |
| SFace / FaceNet, 32 given some (no search, paired) | +0.010 (22 of 32 no worse) / +0.068 (24 of 32) |
| SFace / FaceNet, all 59 men | 0.120 to 0.126 / 0.067 to 0.104 |
| Ten tuning portraits (a3 given a moustache, a6 full stubble) | -0.002 / +0.003 (no worse) |

- **Misses:** dark beards on dark skin show little contrast with it (e4, e13, e42 and others), and grey or white
  beards on light skin likewise (b16). These get no suggestion, the same as before. A learned classifier on the
  labelled photos did no better (29 to 33 of 63 right) and isn't used.
- A labelled set for B8 (glasses, sunglasses, earrings, nose rings) was downloaded at the same time:
  `downloads\accessory-portraits`, g1-g71 (g68 failed to download).
- **Bench note:** the picture tidy-up keeps only 30 unnamed pictures, so a long bench run lost its early drawings
  before its results named them. Runs of more than about 25 portraits are now split, and the new portraits are named
  in `bench\portraits-0.70.json`.
- Scripts: `bd_an.py` to `bd_an3.py`, `bd_dist.py`, `paired.py`; runs `beard-seen`, `beard-real`, `bd-on-0` to
  `bd-on-4` (merged `bd-on2`), `bd-off`.

### 0.70c, glasses and jewellery (B8; 9 Dec)

- **Menus:** a Glasses and jewellery tick box in the photo dialog, off unless the Sim already has some (the owner's
  rule: off by default). Ticked, it shows Glasses (8 glasses and 25 sunglasses looks), Earrings (27) and Nose (10),
  each look listing only what the game has for the photo's age and sex. They come from `studio/web/accessories.json`
  (`tools/make_accessory_table.py`, from the anthropometry session's accessory catalogue and mask survey): the game's
  Create-a-Sim items, less hidden ones (flags bit 1), costume pieces and anything skinned past the head bone. An
  earring look is both ears' items.
- **Drawing:** each item is the game's own mesh with its own materials; untextured groups (lenses, most jewellery)
  take the material's colour and see-through amount (clear lenses 0.5, base sunglasses 0.78). Points are fitted to
  the photo Sim's face the game's way (section 23): points on the mask's anchors hold on (snap to a face corner, else
  move as the 3 nearest corners do), the rest move as their 5 nearest held points; items with no mask stay put on
  the head. The page's head picture lays lenses over the face instead of hiding it.
- **Finding the meshes:** the tracker's index leaves accessories out, so Studio looks through the game's 3D
  packages once (746 packages, about 10 s) and keeps the answer in `studio_accessories.json` until they change. No
  index version change, so the tracker's own index and its face caches stay as they are.
- **Only Studio shows them:** face3d's `_parent_face` gained a hook (`P["extras"]`) only photo Sims in Studio's
  scene and dialog use; Faces and Babies draw photo Sims without them. `face_regress` hashes: 63 of 63 identical.
- **Fit untouched:** glasses are left off the drawn Sim while the face is fitted, so they can't move its face points.

| Glasses suggestion (segmenter class 5, "other", round the eyes and across the bridge) | Result |
|---|---|
| Labelled photos read | 168 (56 with glasses or sunglasses, 112 without, from a-g) |
| With glasses found | 55 of 56 (g35's thin rims missed) |
| Without glasses given some | 0 of 112 (nose rings g67 and g71 come closest) |
| Glasses or sunglasses told apart | 53 of 55 |
| Edge strength alone (the plan's first idea) | at best 22 found with 3 wrong: not used |

- The suggestion, once the box is ticked, is a plain style the game has at every age (thin rims, or the hip
  sunglasses): the reading can't tell frames apart.
- **Judges** on 24 glasses photos (no search, the same fit, paired): SFace 0.137 to 0.143 (+0.006), FaceNet 0.148 to
  0.110 (-0.038). Thick black rims instead: SFace 0.130 (-0.007), FaceNet 0.129 (-0.019), no better overall. Drawn glasses rarely
  match the person's own frames, and FaceNet reads the mismatch as a different face. That is why they stay off by
  default; the judges agree with people only at coin level (B12), so people decide at 0.72c.
- Earrings and nose jewellery are menus only: too few labelled photos (under 40) to judge a suggestion.
- **Also fixed:** saving a photo Sim dropped its make-up (0.70) and a made hairstyle shape (0.67, D3); both are now
  kept.
- Scripts: `gl_an.py` to `gl_an3.py`, `acc_probe*.py`; labels `glasses_labels.json`; runs `glasses-real`,
  `glasses-real-g`, `glasses-real2`, `gl-off-0/1`, `gl-on-0/1` (merged `gl-off`, `gl-on`), `gl-thick-0/1`.

### 0.71, Sims-style face and movement (B4 finished, part of C9; 9 Dec)

**The Sims-style face tick box.** In the photo dialog, for adults and elders (the carried face is only for them). It
makes the face again from what's distinct about the person (kept from the fit, so ticking and unticking is
instant and exact; for a saved photo Sim with no fit to hand, worked back from its face), with those differences
made stronger (`SIMS_STYLE`). Saved photo Sims keep the choice (`sims` in photosims.json). Checked in the dialog:
ticked gives the gain 1.5 face to the last digit, unticked gives the face back to the last digit.

**Choosing its strength.**
- **Rod Humble, the artist's reference** (his three photos against the game's own Rod, `rod_style.py`):

| Setting | mm from the artist's Rod | Sliders' direction against his | mm from the plain head | Spread between his photos |
|---|---|---|---|---|
| Carried, gain 1 (today) | 6.39 | 0.03 | 2.37 | 1.47 |
| Gain 1.5 | 6.37 | 0.01 | 3.72 | 2.20 |
| Gain 2 | 6.65 | 0.01 | 5.09 | 2.93 |
| Top 4 at 3 SD, rest average (round 2's few features) | 7.51 | 0.05 | 1.53 | 1.76 |
| Carried, top 3 pushed to 3 / 4 SD | 6.47 / 6.57 | 0.00 / −0.02 | 2.41 / 2.57 | 1.76 / 2.18 |
| Carried, top 4 at 3 SD / top 6 at 3 SD | 6.47 / 6.65 | 0.02 / 0.02 | 2.47 / 3.95 | 1.85 / 4.07 |
| The artist's Rod | 0 | 1 | 7.06 | |

  No setting points the way the artist's does (cosine about 0), because the photo reading itself sees him
  differently (0.67's finding: it reads his lower face wide where the artist made it narrow). So Rod sets only the
  strength to aim for: the artist's Sims sit about 7 mm from the plain head, gain 2 at 5. The few-features
  settings barely move from the carried face, because the sliders' limit stops them.
- **The 17 adult and elder tuning portraits** (`st-g100`, `st-g150`, `st-g200`, `st-bold`, no search): face size
  1.43, 2.11, 2.76 and 1.95 (real Sims 1.3-1.5); gain 2 puts 1 slider a face at the limit; "bold" (carried, the four
  most distinctive features pushed to 4 Sims SD, up to the game's 1.5) has 0.4 a face past 1.
- **Round 4 of people's choices** (`Desktop\Claude\likeness-test-round4`, 92 questions, about 12 minutes; port 8804):
  "Which is the better Sims 2 version of this person?", pairs carried against gain 1.5, gain 1.5 against 2, gain 1.5
  against bold, gain 2 against bold for each portrait; line-ups for gain 1.5, gain 2 and bold on 8. Its own folder,
  so the owner's test folder stays as it was. `likeness_test.py` gained a per-set question for it.
- **The answers (owner, 9 Dec, all 92):** for the better Sims 2 version of the person, Bradley-Terry carried 1.58,
  gain 1.5 1.25, bold 0.68, gain 2 0.50. Gain 1.5 beat gain 2 14 to 3; carried beat gain 1.5 only 10 to 7; bold and
  gain 2 drew 8 to 8 (1 can't tell); gain 1.5 against bold 10 to 7. Line-ups (right of five photos; 20% by chance):
  bold 6 of 8, gain 2 5 of 7, gain 1.5 5 of 8, so every version still looks like the person. Small samples (17
  pairs a comparison, 7-8 line-ups a version).
- **Kept: the tick box uses gain 1.5** (the owner chose it from these answers). Stronger settings were clearly liked
  less; the unticked face stays the default, as it narrowly won.

**Sims-style movement, the face** (`gameFace`; with "Move like a Sims 2 animation" ticked). Each frame's copied
face is matched to the nearest of the game's own 18 expressions (read from the game, `S.expressions`) or none; a
new one only after three frames, eased in over 0.4 s, drawn with every face shape the game's expression has (up to
26 shapes, values as the game stores them, some past 1: the scene's motion check now allows 32 shapes and ±3).
The person's own jaw opening (their talking) and gaze are kept.

| The expression exam (8 game Sims × 18 expressions and none × full and 0.6 strength, `StudioBench.exprExam`) | Right expression | Neutral kept neutral | Distance from the game's weights |
|---|---|---|---|
| Copied as today | | | 0.425 |
| First try (the nine shapes alike) | 47 of 304 | 2 of 8 | 0.392 |
| Adopted: no nose scrunch, jaw counted twice, a floor of 0.3 | **85 of 304** | **6 of 8** | **0.364** |

- Smile, laugh, surprise and interested are found at full strength 7 times in 8; anger, frown, sorrow, fear and the
  one-sided ones mostly aren't: the face reading doesn't see the nose scrunch, mouth-corner depth or nose shapes
  those use. Neutral Sims read with their brows slightly raised, hence the floor.
- **Found on the way: Studio's head pictures are mirror images.** `drawHead` puts the face's −x, the Sim's own left
  (its left arm and left eye bone are at −x), on the left of the picture. The exam flips its pictures to a true
  front view. Copying a face from video is unaffected (a person's left goes to the Sim's left), and so is the
  photo fit, since the face sliders are symmetrical. It does show a one-sided item (a left nose ring, a parting) on
  the picture's wrong side, and the closest hairstyle compares outlines mirrored. Changing it means rebuilding the
  face-point calibration, so it's left for 0.72c's audit.

**Sims-style movement, the hands** (`gameHands`): now the game's own hand library (the anthropometry session's
survey of 6,019 clips, `hand_poses.json`: flat, slightly open, relaxed, grip, fist, point, each its most used exact
pose) instead of the tracker's hand menu, which has a thumbs up and a peace sign the game never uses (8 samples of
10,402). The tracker's own hand menu is unchanged.

- Ordinary copying (the box unticked) is unchanged: the same face shapes and values as before.
- No face3d change, so no face_regress run is needed.
- **Also seen:** a1 (light skin, harsh light) is drawn with Dark skin since 0.69b's area colour reader (Tan before);
  0.69b was better overall (22 of 37 right, from 17), and a1 is one of its misses. Every round 4 version has the same
  colours, so the pairs stay fair. Noted for 0.72c.
- Scripts: `rod_style.py`, `make_trials4.py`, `st_sheet.py`, `expr_tune.py`; runs `rs-*`, `st-*` (merged), `st-tick`,
  `expr-exam` (mirrored, not used), `expr-exam2`, `expr-exam3`.

### 0.72, bodies, movement and Create-a-Sim's view (C1-C4, C8, C9, H1, B6; 9 Dec)

**Fat, pregnancy and fitness (C1, C2).** The saves' Body Flags (person data 0x51, offset 0xAE) are now read
(`sims2data`, decoder 27: one re-read on the next tracker release): 0x1 fat, 0x2 pregnant and showing, 0x4 half way,
0x8 not showing yet, 0x10 fit. On the scratch saves the 59 Sims with 0x10 read fitness 70-100; of the 41 with 0x1, 26 read 0-30
and 15 premade Sims with no character file (never drawn) read 100. In every whole-body view (the tracker's and Studio's):
- fat Sims get their outfit's `fattop`/`fatbot` shapes at full strength (up to 52 mm on a suit) and the game's soft
  bare skin (`nudesoft`); fit Sims the toned one (`nudecut`); fit wins over fat for the skin, as the game's meter
  does; teens, adults and elders only (the younger ages have no such skins);
- pregnant Sims (0x2, 0x4) wear their own maternity outfit from their character file (kind 256) when they have one,
  as the game dresses them, then the `pregtop`/`pregbot` shapes at 1 or 0.5 (up to 93 mm on a long dress);
- outfits without those shapes (all toddler and baby ones, costumes, most custom content) keep their shape, as in
  the game. Checked on Edmund Mole (fat), Julien Cooke (fit), Samantha Ottomas (half way), Pascal Curious (showing)
  and Brandi Broke (not showing yet: unchanged).
- Shapes only at the Sim's own age, and only for teens to elders (`body_flags`): 9 children and toddlers carry a
  flag in the saves (fit, mostly), and they're drawn as they always were. Drawn at another age (Through the ages)
  everyone is as before.

**The teen skeleton (C3).** Built as the game builds it, from the adult skeleton stretched by 0.94 along each
joint's own axis and weight (`stretched_skeleton`, `STRETCH_AXES`), instead of the spare `tuskel` file. It matches
`tuskel` within 0.075 mm on its 57 bone joints; it differs on `breathe_trans` (33 mm) and the five hair joints
(18-19 mm), which is where the game's own teens differ from `tuskel` too. Hair is weighted to the head here, so
what's drawn moves at most 0.2 mm (the body) and 0.003 mm (face and hair).

**Clips scaled the game's way (C4).** An adult clip on a smaller Sim now scales only heights: the hips'
(`root_trans` z) and the free hand targets' (hand IK controls and hand controls); the hips' travel across the floor,
the foot targets and every pole stay as they are, so feet land where the game puts them. Before, all three axes of
every target were scaled. Teens use their own t-, t2t- and t2o- clips wherever the game has them, so on the scratch
saves all 32 teen animations and every teen stance came out unchanged. Two-Sim clips keep one shared floor scale
(`scaled_pair_anim`, unchanged), so a teen and an adult still meet; the teen skeleton's bone joints move under
0.1 mm, so their contacts stay as they were.

**The elder stoop (C8).** Elders' own clips carry their stoop already, but they borrow adult ones for waving, thumbs
up, ta-da and the photo poses. Those now get the game's still layer `e-idle-bentspine-fk` (upper back +10.8 and
+9.2 degrees, neck -8.1, head -14.4, collarbones and hands a little), as the game adds it to elders' idles. An
adult's stand with it comes within 28 mm of an elder's own stand on average (74 mm without; the head 36 mm against
134). Not yet checked against the game itself: on the in-game list (G4).

**Sims-style movement from the game's figures (C9).** With "Move like a Sims 2 animation" ticked:
- each move between key poses is eased with the game's own speed curve (the anthropometry session's 21,549 moves:
  0.34, 0.74, 1.16, 1.27, 1.34, 1.33, 1.25, 1.01, 0.70, 0.31 of the mean in ten parts; `S3.gameEase`), instead of
  smoothstep, which peaks higher (1.49 against 1.34);
- the biggest quarter of the moves of 10 degrees or more go 12.5% past and come back in the last fifth of the move
  (the game's share: 25.3%, median 12.5%; `S3.overshootMoves`);
- while the person talks (their jaw moving over half a second), the jaw opens and shuts about 1.4 times a second as
  wide as they open theirs, starting and stopping shut, as the game's 252 talk clips do; otherwise the jaw is theirs.
- Ordinary copying is unchanged: the golden run doesn't use the option, so its numbers can't move. Per-joint ranges
  and speeds (§13) weren't added: the person's own movement already sits inside Studio's joint limits, and capping
  speed would cut real fast moves. C5 (travel scaled by size) and C7 (head turned on the upright axis only) were
  left out: both would move the copy away from the person's path and tilt without a way to measure a gain.

**Create-a-Sim's view (H1).** From the podium's camera bones and lights (`cas_camera_lighting.json`):
- Studio: View, then Create-a-Sim: level, 0.67 m from an adult (teen 0.68, child 0.56; elders use the adult's), 6.8
  degrees to the Sim's left, the lens 32 degrees tall (54 wide at 16:9). The camera's distance is new in the view
  (`lens`); any other view, Fit or Home puts the usual one back, and it isn't kept with the scene. Lighting gains
  "As Create-a-Sim lights a Sim": key from the left-front 38 degrees up (1.5), fill from the right-front (0.825),
  bounce from below (0.7), the mirror's bounce from behind on the right (0.8) and the skylight (0.3).
- The tracker's Faces: a "Create-a-Sim view" button beside Real sizes (the one index.html control the owner agreed,
  with a tour step in "Family & love"); faces only, whole bodies keep their own camera. Its What's new line waits
  for the next tracker release: "3D faces can be shown as Create-a-Sim shows them: its own camera and lights."
- Not yet compared with a Create-a-Sim screenshot (G4: the pupils should be about 190 px apart at 1920×1080).

**Body menu for photo Sims (B6).** Clothes gains Body: normal, fit or fat (not for children), kept with the photo
Sim (`body`, `PHOTO_BODIES`), drawn through the same Body Flags: fat moved one test Sim's clothes up to 46 mm and
gave the soft skin, fit the toned skin with the same shape. There's no suggestion from the photo: the test set has
no labelled full-length photos to measure one against, so it waits for them.

**Checks.**
- `face_regress hashes`: 63 before, 63 after, 9 changed, all the whole-body baby views' teen stage (three couples ×
  three seeds), from the teen skeleton: body points at most 0.19 mm, face and hair 0.003 mm. Every face, every
  baby face and every pet view is identical.
- Every Sim (`face_regress sims`, 0.71's code against 0.72's, the tool now passing each Sim's Body Flags as the
  tracker does): 23,513 outputs, 128 changed, the face view's shoulders and the whole body of 64 Sims, every one a
  flagged teen, adult or elder: 49 fit, 8 fat, 5 half way and 2 showing (all 8 fat Sims with a character file to
  draw; the one not showing yet is unchanged, as it should be). No face moved, and no Sim without a flag.
  **Corrected in 0.72c:** the tool drew every teen on the adult head (it didn't pass the Sim's age), so it
  couldn't see teens' changes. Run again with ages: 243 Sims changed, the 64 above plus all 191 teens' whole
  body (skeleton, hair joints and face placement, from C3, and 98 teens' animation list), as C3 and C4 meant.
  No child, toddler or unflagged adult or elder changed.
- The offered poses and animations per age and sex: identical before and after C3, C4 and C8 (`offers-before`,
  `offers-c8`).
  **Corrected in 0.72c:** not quite. Teen boys lost "Stretch and sigh"; fixed in 0.72c (see there).
- New tests: Body Flags read, `body_shape`, `shaped` on a made-up mesh, the stretched skeleton's rule, clips scaling
  heights only, the stoop layer, the photo Sim's body kept; the page's own checks for the game's ease and overshoot.
- Fresh-eyes review: nothing serious. Fixed: Create-a-Sim's camera now ends when another scene opens; a photo
  Sim's body shape shows only from teen to elder, and as a parent in Babies too; the talking jaw finishes its
  cycle instead of snapping shut; toddlers got the teen's Create-a-Sim camera. For 0.72c: a fat or pregnant
  body's lighting still follows the slim shape (the morphs' normals aren't read); and whether every adult stand
  keys the stoop's bones (a bone without a key would lose its rest turn).
- Not done here (on the list for 0.72c or the owner): H2 (the portrait bench in the game's lens and light) and the
  G4 checks in the Legacy game (an elder standing, a fit and fat Sim, a Create-a-Sim screenshot).

### 0.72c, close of stage: fixes found while closing (9 Dec)

- **The regression tool drew children, toddlers and teens on the adult head.** `tools/face_regress.py` called
  `sim_face` without the Sim's age, which the tracker always passes for anyone younger than a young adult
  (`server.FACE3D_STAGE`). So until now its every-Sim comparison never saw a child, toddler or teen as the tracker
  draws them. Fixed (`_age`), and every baseline made again with the fixed tool on 0.63, 0.71 and 0.72's code. The
  tracker itself was never affected.
- **What that hid in 0.72: teen boys lost "Stretch and sigh".** With teens drawn at their own age, 0.72 changed all
  191 teens' whole-body views (expected: the game-built teen skeleton) and dropped one animation from teen boys'
  list. 0.72 scaled an adult clip's hand targets in height only; the game's rule (STUDIO_DATA.md section 10, and C4
  in the plan) scales their forward reach too. With both, the arm reaches the stretch's top to within 21 mm, fully
  straight, as the game draws it; `stance_reaches` now allows hands 25 mm (feet stay at 20 mm). Every age's poses,
  animations, two-Sim animations and couple poses are now exactly 0.71's (checked per age and sex, 1 to 4).
- **Head pictures the right way round where it matters.** `drawHead` draws the Sim's mirror image. The fit reads its
  face points from that picture, and the face sliders can't tell left from right, so the fit is unchanged. But the
  photo dialog's Sim picture, the likeness judge and the hairstyle match now see the Sim as a camera would
  (`asSeen`), and the photo's hair grid is turned to match. Hairstyle exam (24 game Sims, 17 findable): own style
  first 8 to **10**, in the top five 16 to 16, median place 2 to **1**. Control: the old mirrored pictures fed to the
  new code give 6 first and 15 in the top five, so the hair match now reads left and right the right way.
- **Fat and pregnant bodies lit as their shape.** The outfits carry a normal change for every blend shape (element
  0xCB6F3A6A, on all 297 of 300 outfit meshes with a fat shape); `shaped` now applies them, so a fuller belly is
  shaded as one.
- **The stoop on bones a clip doesn't turn.** 19 of the 44 adult stands elders borrow leave the forearms and hands
  at rest; the stoop gave them a turn from zero, dropping their resting turn. It's now added to the resting turn
  (`_q_euler`). No visible change: the arms' reach-to-target step sets those turns afterwards (hands within 0.1
  degrees either way), so this only keeps it right if that ever changes.
- **a1's skin tone (Dark, truly Light): left as it is.** a1 is lit hard from one side (left cheek 0.85, right 0.28).
  So are a5 and a7 (L* gaps of 45 to 52), whose true tones are Medium and Dark. Every rule tried that reads the lit
  side (alone, with the middle areas, or the shadowed side dropped, at gaps of 10 to 40 L*) fixes a1 but breaks a5
  or a7: 20 to 23 of 37 right against today's 22. Not adopted; the tone menu stays the remedy.

**Shared code, 0.63 against 0.72c (face_regress with ages; 9 Dec).**
- Hashes: 63 before, 63 after, 10 changed: the expression list (laugh and surprise, B1b) and the whole-body baby
  views' teen stage (3 couples × 3 seeds; teen skeleton and the game's clip scaling). Every Sim face, baby face and
  pet view identical.
- Every Sim: 23,513 outputs (18 errors, the same 18 before and after), 243 Sims changed: the 64 flagged teens to
  elders (fit, fat, pregnant: body only) and all 191 teens' whole-body view (skeleton, hair joints, face placement).
  No face view changed except flagged Sims' shoulders; no child, toddler, unflagged adult or elder changed; every
  teen's animation list is as 0.63's.
- 0.72 to 0.72c alone: 9 hashes (the same baby teen stages: hands now reach forward the game's way) and 201 Sims:
  191 teens' bodies, 98 teen boys' animation list (the stretch back), 10 fat adults and elders (lighting).

**M1, the other-age test, on 0.72c (9 Dec).** Exactly as recorded at 0.64: of 1,714 Sims made by templates and
sliders, 1,544 within 0.1 mm on every key (0.63's model: 0). Median mm per point, 0.63 → 0.72c: toddler 0.52 →
0.027, child 0.22 → 0.034, teen 0.59/0.41 → 0.028/0.034, adult 0.34/0.35 → 0.034/0.035, elder 2.45/3.41 →
0.033/0.040. Unchanged since 0.64, as it should be (nothing in 0.65-0.72c touched the face model).

**Fresh-eyes review of the whole stage (four reviewers, 0.63 to 0.72c by area; 9 Dec).** Fixed:
- **Photo dialog (two serious):** the Sims-style face was on for every photo Sim once My photo Sims had loaded
  (the tick box's setting shared a name with the Sim list; since 0.71), and saved with them; now its own setting.
  A second photo in the same dialog was read with the first photo's expression (the face shapes were kept under
  the canvas's name as text); now keyed on the photo itself. The bench cleared that setting before every run, so no
  number in this ledger was affected; the ground-truth exam would have had it on (`truth` passed its list of Sims as
  the tick box), but none has run since 0.71.
- Photo dialog, smaller: the face shapes are read from the photo, not the copy with face boxes drawn on it; their
  model is closed with the others and tried again after a failed load; the hairstyle match for a child, teen or
  elder photo compares that age's own hairstyles in its own head's box (it compared adult hair); a photo Sim's
  children in the scene are drawn again when the photo Sim is changed or removed; the glasses reading is kept only
  for the current photo; the grey-hair hint (pointing at the Age menu) shows only where that menu is.
- Create-a-Sim view: only in a panel with its button (it also changed the Faces panel, which has none).
- Studio server: the move of pre-0.64 photo Sims to the game's model waits until the game's files are read (a
  Scene opened early marked every old photo Sim as not movable for good), counts a failing install as "try again
  later" rather than "can't be moved", makes its backup copy only when it changes something (it made one on every
  try that couldn't finish), keeps the "not movable" mark when the page saves the Sim again, and fits outside the
  Studio's lock. A photo Sim whose make-up, accessory, hair shape or body the game's tables no longer know is
  listed without that extra, and saving or removing another photo Sim no longer drops entries that can't be listed.
  The hairstyle-to-photo route answers an odd custom hairstyle with a clear message and refuses a box with no size;
  the toddler's scalp is the toddler's ("pu"; it took the baby's); the hair outline cache includes the age and sex;
  the glasses index is kept in Studio's own folder.
- Shared code: `game_faces` uses the install the face rig was made for (on a PC with two installs it could read the
  other one and keep its rig over this one's every run), and reads a broken install once, under a lock; a pregnant
  Sim's own everyday outfit counts as their own when the maternity one can't be drawn.
- Tools: `face_regress compare` lists outputs that failed in either run (18, the same in every run: the game's
  Unsavory Charlatans and Social Bunnies, which have no face to draw), names two Sims with one name apart, and has
  `--fresh` (every cache made again by the code measured); M1's workers each keep their own cache copy and "every
  key within 0.1 mm" counts only Sims with every key; the bench's rounds default to the dialog's 3; the likeness test
  refuses a trial set with one id twice. New tests: hands reach within 25 mm, hand targets' forward reach scaled
  and a target below the floor kept, the regression tool's ages equal to the tracker's, the migration's new rules,
  photo Sims kept when an extra no longer passes.
- Not changed, with the reason: hand targets scale about the clip's own origin while the hips' travel doesn't, so a
  travelling adult clip on a teen leaves the hands up to 6% of the travel behind; that is the game's own rule (§10),
  and offered animations travel 0.35 m at most (2 cm). A custom default-replacement head would mislead the
  game-exact face builder as it did the old model (an edge case, recorded). One unused helper removed
  (`GameFaces.all_keys`).
- After the review fixes (`face_regress --fresh`, every cache made again): the 63 hashes are identical to the run
  before them. Every Sim: 60 outputs moved, the body of 30 adults and elders with no saved outfit at all. 0.72 marked
  the made-up outfit they're drawn in as "their own" (it counted the first two outfits tried, and with none saved the
  made-up one was among them); now it isn't. Nothing drawn changed.

**Every aspect, 0.63 against 0.72c (9 Dec).** The frozen 0.63 build (`Desktop\Claude\studio-before-063`, e5ea617)
and 0.72c run side by side on their own scratch copies of the same saves, same inputs and seeds. "Now" is what the
photo dialog does by itself (the carried face, your pick from round 2; no search); "now + search" is with Find a
closer likeness pressed. 0.63 ran its search by itself.

| Aspect | Measure | 0.63 | 0.72c | Verdict |
|---|---|---|---|---|
| Saved Sims, babies, pets | 63 exact-path hashes | — | identical but the 10 listed (expressions, babies' teen stage) | same |
| Every saved Sim's 3D views | 23,513 outputs | — | 273 changed, all listed: flagged bodies, teens' skeleton, made-up outfits' "own" mark | as planned |
| Other ages from an adult face (M1) | Create-a-Sim Sims within 0.1 mm on all nine keys | 0 of 1,714 | 1,544 | up |
| Same | median mm a point, toddler to elder | 0.22 to 3.41 | 0.027 to 0.040 | up |
| Elder woman from an adult face | made at all | no | yes (0.040 mm) | up |
| Expressions against the game's held pose | worst channel | 0.054 off | within 0.0002 | up |
| Photo likeness, held-out portraits (10, never tuned on; three seeds) | SFace / FaceNet, now + search | 0.219 / 0.191 | **0.253 / 0.236** (7 and 6 of 10 not worse) | **up** |
| Same, no search | SFace / FaceNet | | 0.163 / 0.193 | see below |
| Photo likeness, tuning portraits (10; three seeds) | SFace / FaceNet, now + search | 0.267 / 0.268 | 0.268 / **0.240** | SFace same, **FaceNet down 0.028** |
| Same, no search | SFace / FaceNet (one run, the same every time) | | 0.153 / 0.128 | see below |
| People's choices | round 2's pairs (literal is 0.63's way of fitting) | literal 0.21 (Bradley-Terry) | carried 1.87; line-ups 6 in 10 right (chance 2) | up |
| One person's photos give one face | Rod Humble's three photos, mm apart | up to 9.6 (with its search) | 1.47 (no search) | up |
| Smiling and laughing photos (game Sims, exact answers) | mm a point, laughing | 8.33 | 6.35 (16 of 16 closer) | up |
| Children's and teens' photos | mm a point on their own age's head | 2.99 / 3.96 (adult head) | 1.97 / 3.58 | up |
| Hair colour | exam / labelled portraits | 30% / 18 of 32 | 93% / 23 of 32 | up |
| Skin tone | exam / labelled portraits | 43% / 17 of 37 | 86% / 22 of 37 | up |
| Eye colour | exam / labelled portraits | 38% / 15 of 23 | 96% / 18 of 23 | up |
| Hairstyle match | own style first / top five / median place (24 game Sims) | 7 / 11 / 3 | 10 / 16 / 1 | up |
| Lipstick | lip colour gap, the 12 given one | 34.2 (none offered) | 18.6; bare lips given one 0 of 37 | up |
| Facial hair | men with some given some / clean-shaven given some | dropped in 0.63 | 32 of 50 / 0 of 13 | up |
| Glasses | found / wrongly given | not offered | 55 of 56 / 0 of 112 (off unless ticked) | up |
| Babies from photo Sims | made | no | yes, by the game's own blend | up |
| Fat, pregnant and fit Sims | drawn as the game draws them | all slim | 64 flagged Sims; lit by their shape | up |
| Teen skeleton | built as the game builds it | spare `tuskel` file (helpers up to 33 mm off) | stretched adult skeleton, within 0.075 mm on the bone joints | up |
| Adult clips on teens | feet where the game puts them | 6% too close in | the game's rule; every age's poses and animations as 0.63's | up |
| Elders borrowing adult poses | mm from an elder's own stand | 74 | 28 | up |
| Sims-style movement | ease peak (game 1.34) / expression exam distance | 1.49 / 0.425 | 1.34 / 0.364 | up |
| Clip copying (golden run, Lindy hop and Hiplet, 8 s each) | torso lengths off / PCK / facing | 0.443 / 25% / 0.43; 0.544 / 5% / 0.12 | identical to four places | same |
| Speed, making a photo Sim | seconds a portrait (median) | 36 to 57 (search always ran) | 1.1; 37 with Find a closer likeness | up |
| Speed, copying a clip | seconds for 8 s | 71 / 48 | 71 / 49 | same |

**What isn't better, and why.**
- **The judges on the dialog's own face (no search), tuning portraits 0.267 / 0.268 → 0.153 / 0.128.** This is the
  carried face, which round 2 chose over the literal fit by 14 to 10 and 16 to 8 and which picked the right person
  in line-ups 6 times in 10. Both judges rank faces nearer to a human higher, and in round 1 they agreed with you no
  more often than chance, so from 0.67 they count only where people's choices agree. On the held-out portraits the
  same face is level on FaceNet (0.193 against 0.191).
- **FaceNet with the search, tuning portraits 0.268 → 0.240.** SFace is level (0.268 against 0.267) and both judges
  are up on the held-out portraits (+0.034 and +0.045). Most of the fall is two portraits, a4 and a5 (FaceNet 0.52
  to 0.33 and 0.42 to 0.30). a4's skin reads Light where 0.63 read Medium (a dark face against a black background,
  recorded at 0.69b; the Skin menu puts it right); a5's tone is now right, so its fall is the face itself. How far the search may move the carried face is round 3's question (held
  within one spread, half a spread, or free), so the search keeps 0.67's setting until those answers are in. The
  stage's own rule (two rounds without a gain) also stops it: the guard, range and length were each tried in 0.67.
- **The ground-truth exam's fits are still further off than the plain head** (children 1.97 mm against 1.75,
  teens 3.58 against 2.76; adults likewise). Each is closer than 0.63's, but reading face points off a drawn Sim is
  the limit there (B13, B11), so these figures compare methods rather than promise likeness. Elders didn't improve
  (men 5.04 against 5.01, women 3.48 against 3.46); their sliders reach as far as an adult's.
- **Face points gap 0.0316 → 0.0384.** By design: the carried face moves away from the photo's exact points towards
  how much faces vary in the game.
- **Two clips found nobody on either build** (You da One from 20 s, the walking-away clip): the same on both, so the
  inputs, not a change; left out of the table.

**Round 5 of people's choices** (`Desktop\Claude\likeness-test-round5`, 50 questions, about 8 minutes; port 8806):
the held-out portraits, 0.63 against now and now + search, in pairs and line-ups. 0.63's pictures were mirror
images and are shown turned the right way round, so nothing gives the version away. Its answers are the stage's
final word on likeness.

**Round 5 answered (10 Dec, the owner, 50 of 50).**

| Pair | Picked | Can't tell |
|---|---|---|
| 0.63 against now | now 10, 0.63 0 | 0 |
| 0.63 against now + search | now + search 9, 0.63 1 | 0 |
| now against now + search | now 9, now + search 0 | 1 |

Bradley-Terry: now 2.61, now + search 0.33, 0.63 0.06. Line-ups (which of five photos the Sim was made from, chance
2 in 10): now 7 of 10 right; 0.63 3 of 10 (3 of the 4 it tried; "can't tell" on the other 6).

- **The stage passes on people's word:** today's photo Sim beat 0.63's on every one of the ten held-out portraits,
  and was placed in a line-up more than twice as often.
- **The search makes faces less like the person,** again (round 3: none 1.64, held 1.10, free 0.25). This round's
  search was the free search: the set was built (9 Dec, 19:49) before the held search was adopted (3bae479, 23:21).
  The judges said the opposite (held-out SFace / FaceNet up with the search), so they stay a guard only.
- Default unchanged: no search. The owner chose (10 Dec) to keep "Find a closer likeness" in the dialog, held within one spread, for players who want to try it.

**Every function as a player (9 Dec).**
- Tracker: Babies with Create-a-Sim view on (7 faces drawn), the Faces panel (no Create-a-Sim view there, as it
  should be), a teen's Whole body with all 15 animations and 17 poses ("Stretch and sigh" plays), a pet (Ariel, large
  dog), Find anything ("3D faces", Sims by name), Settings. No page errors.
- Studio: the photo dialog (Sims-style face off until ticked, the Age menu, colours read and shown as codes, Save),
  the saved Sim kept as an elder with the Sims-style face, Undo and Redo, Remove from My photo Sims with its message
  and Undo (the Sim drawn again after Undo). The only page errors are the face model's attempts to report home,
  blocked by the page's own rule, as intended.

### H2, the game's own portraits (9 Dec)

**The cut-out.** Every saved portrait carries its outline in an "ALFA" segment (PackBits), which ordinary picture
readers skip, so it looks like a head on black. Decoded on all 2,155 single-stage portraits in the Legacy saves (each
exactly 256 x 256); glasses lenses come out half see-through, as in the game. The tracker's portrait reader keeps the
JPEG whole, so the outline is there for anything that wants it; the tracker still shows portraits on black, as before.

**The portrait camera.** The anthropometry notes (§17) say portraits use the game's thumbnail camera, 20 degrees
wide, with its position in a gap in the decompile (about 1.4 m from the framing). The tracker has used the UIPieMenu
rig's camera, 3.39 m away with an 8.5-degree view, since it was fitted on 74 portraits (2 Dec). Both frame the same
0.50 m at the face; only the perspective differs. Tested on 62 saved Sims (36 adults, 17 elders, 6 children, 3 teens;
pets left out): each drawn by the tracker's own 3D view in all five portrait head poses, with the best pose kept, and
its outline compared with the portrait's cut-out (overlap, best shift within 6 px) and its colours where both are solid.

| Camera distance (same framing) | 1.0 m | 1.43 m (20 degrees) | 2.0 m | 3.39 m (today) | 6.0 m |
|---|---|---|---|---|---|
| Outline overlap, mean | 0.9099 | 0.9120 | 0.9125 | 0.9123 | 0.9118 |
| Colour gap, median (of 255) | 16.7 | 15.7 | 16.3 | 16.0 | 15.7 |

The differences are a tenth of the spread between Sims (the nearer camera is closer for 26 of 62), so the portraits
can't tell the distance apart and the tracker keeps 3.39 m. The best shifts average out to nothing (0.4 px across,
1.0 px down), so the framing is right. What's left is pose: the shifts reach ±6 px because the game poses portraits
with its own `a-uipose` set (§17), not the five `a-face-thumbnail` poses the tracker offers. Recorded for later; no
change made.

**The ground-truth exam on the game's pictures.** `StudioBench.truth({portraits: true})` now puts each Sim's own
saved portrait (cut out and laid on the exam's grey) through the photo fit instead of Studio's drawing, so the exam
sees the game's light, hair and lens. Today's defaults, no search, three rounds:

| Sims | Studio's drawing | The game's portrait | Plain head |
|---|---|---|---|
| 15 adults | 4.47 mm | 4.65 mm (4 of 15 closer) | 4.43 mm |
| 7 children (own head) | 2.37 | 2.75 (1 of 7) | 1.85 |
| 5 teens (own head) | 3.55 | 3.79 (3 of 5) | 3.25 |
| 7 elders | 4.46 | 4.36 (4 of 7) | 4.23 |

Six Sims have no saved portrait for their age and are left out. On the game's own pictures the fit is about 0.2 mm
further off than on Studio's drawing (the portraits are 256 px with the face about 90 px high, and lit by the game),
and still not closer than the plain head on average. So the earlier exam was slightly kind, and its conclusion (the
face point reading is the limit on game Sims) holds.

**G4, the in-game checks: not done.** The Legacy test copy was backed up
(`Desktop\Claude\legacy-backup-2026-12-09`) and started through Steam, but the game window can't be controlled until
it is approved in the Claude app on the PC, which can't be done over Remote Control. The game was closed before a
neighbourhood was loaded (it rewrites 13 neighbourhood files as it starts; all 138,277 resources read back cleanly).
No Sim in the saves has both the fit and fat flags (51 fit, 40 fat), so that check needs one made in the game first.
Still open: an elder standing, a fit and fat Sim, and a Create-a-Sim screenshot.

### 0.73 and 0.74, the parts that need no game (9 Dec)
The owner said to save the in-game checks for later and do what can be done now.

**Face templates in the checker (0.73, I1).** How the game builds its own (Base `CASFace.package`, group 0x1C0532FA;
`Catalog\Skins\Skins.package`, group 0x2C17B74A):

| Piece | Game's own | One layout | The tracker's reader |
|---|---|---|---|
| Template property set (0x8C93E35C) | 214, all XML | the same 10 fields in all 214 | exactly those fields; `facearchetype`, flags 0, species 1, one shape, no creator; ages 1-16, sex 1, 2 or 255 |
| Part list (3IDR) | 214 | one shape | must start with the template's shape |
| Shape (SHPE) | 685 | 328 with no material of their own | the existing reader; 685 of 685 read |
| Mesh node (GMND) | 685 | 682 (version 12, no extensions) | rebuilt byte for byte from its name and mesh: 682 of 685 |
| Model (CRES) | 686 | 518 (one empty "thumbnailExtension" list, one shape, at the origin) | rebuilt byte for byte from its names and shape: 518 of 686 |

- The reader for mesh nodes and models takes out the names and links and insists the bytes are exactly what the
  builder makes from them, so nothing but that one layout passes. Flipping any byte of the game's own node or model
  that isn't a letter of a name is refused (a test checks every byte).
- `dbpf_write.face_template` makes the six pieces (template, part list, shape, mesh node, mesh, model) from one
  name, an age, a sex, a family ID and the head mesh. A shape now also needs its mesh node to be found.
- **Not saved yet.** `MadeFolder.save` refuses a package holding a template, mesh node or model until gate b, the
  in-game test, passes (`AWAITING_GAME_TEST`). The rules in CLAUDE.md and the README say so.
- **The gate b package.** `tools/cc_template_test.py` remakes the game's adult female "Caus" template under the
  tracker's name and its own family ID (6 resources, 22,999 bytes). It passed the full check against the Legacy
  install and its Downloads folder, and was written only to a scratch folder. Open for the in-game test: whether
  Create-a-Sim lists it, whether a Sim made from it saves and loads, and whether the game misses the 24 expression
  shapes the game's own template meshes carry (the tracker's mesh writer makes none).
- Large textures (LIFO) are still refused.

**Lot files fuzzed (0.74).** 3,000 damaged lot files through `lot_stage`: none hung, and every failure was caught by
the route. A corner that isn't a number already ended in the "no model" message, but a huge one (3e38) drew a lot
300 million million million metres wide. Lots now need every corner within 1,000 m (the 271 lots in the test saves
reach 60 m at most). A test runs 400 damaged files and the three odd corners.

**Drawing rests while the game is in front (0.74).** While something plays, the page asks every 2 seconds whether
the game's window is the one in front (`gamefocus.game_in_front`: it only looks at the front window's program).
If it is, the 3D drawing stops; the clock, sounds and any recording carry on. Work such as tracking a video doesn't
pause, so it can finish while the player plays. Seen with the game itself in front on 9 Dec (below).

### In the Legacy game (9 Dec, owner at the PC)
Run on the Legacy test copy (backed up first to `Desktop\Claude\legacy-backup-2026-12-09`), Belladonna Cove (E001),
game at 2560 x 1440. The test package was taken out of Downloads afterwards; Downloads holds only its own five mods.
- **Gate b: not passed.** Create-a-Sim's whole-face list ("Change Face", step 3) holds 27 adult female templates
  with the tracker's test template in Downloads and 27 without it, and its pictures look the same. A second package,
  the same template made 15% larger (`cc_template_test.py --marked`) so it would stand out, changed nothing either.
  So the game loaded neither as a template it offers. What differs from the game's own: its records are XML in
  group 0x2C17B74A named `<age><sex>arch<id>_<id>`; ours are binary, in the tracker's group, named `s2t_...`. The
  game also lists 27 of its 28 adult female sets, the elf among them though its flags are 9, so "odd flags hide it"
  isn't the rule either (only Alien is left out). Until a route is found `MadeFolder.save` keeps refusing
  templates, meshes and models.
- **Gate b research (9 Dec, reading only).** Three sources agree that the list can't be added to:
  - *The game.* Both test packages above, each with its own property set, part list and family, were left out.
  - *Mod The Sims, 2005-2007.* AllenABQ's replacement templates (modthesims.info/d/106077) say no way is known of
    adding templates; his base templates (t=106081) say the number is fixed. Every face template mod found replaces
    the game's own meshes (default replacements), which the tracker never makes.
  - *The decompile.* Template property sets are indexed by the same catalogue code as clothing
    (`FUN_00f7de80`, Code.c 2218000-2218230), and the catalogue has its own "Archetype" category (0x20,
    Code.c 2192701, 2225017). So the record type itself isn't refused. The face grid (`FUN_009f603f`,
    Code.c 1144345) fills from a list held by another game object (interface 0xEB7D6513), asked per age and sex.
    That object is reached only through virtual calls, so the filter that leaves custom templates out couldn't be
    traced without the class layout. The UI files set no bin name for the grid (`kCAFArchetypeBinName` unset in
    every ui.package; only `kCAFArchetypesGridNumColumns` and `kArchetypeThumbnailScript` are set).
  - What this rules out: a fixed count of 27 isn't the rule either, since elders and children have their own
    counts, and the modders' adult-only templates 21 and 25 follow which property sets exist.

  Routes left, for the owner to choose:
  1. **A saved Sim** (gates c and e): the photo Sim's face baked into a Sim the player picks in Create-a-Sim, as
     Body Shop's saved Sims are. Writes outside `Downloads\Sims 2 Tracker made` (the SavedSims folder), so it needs
     the owner's agreement and its own rules.
  2. **One test in the game's own group** (0x2C17B74A, a new instance, never a replacement): would show whether the
     list is filtered by group. The tracker's rules forbid that group, so only with the owner's say, on the Legacy
     copy, and removed afterwards.
  3. **Stop here:** photo Sims stay in Studio, which is where they are today.

  The owner chose the saved Sim (10 Dec).

### Saved Sim route, first look (10 Dec)
- **What a Sim the game can offer looks like.** No SavedSims folder or Body Shop exists on this PC, but the game's
  own premade Sims are kept the same way in `Catalog\Bins\globalcatbin.bundle.package` (208 of them, each in its own
  group). Each has:
  - AGED, the body record (age, sex, skin, hair and eye colours, outfit list);
  - 0xCCCEF852, the baked face;
  - a skin GZPS;
  - the face mesh chain (GMDC, GMND and SHPE, two of each where there's a LOD15, plus CRES and a TXMT);
  - three 3IDR link lists;
  - a BINX catalogue entry, whose 3IDR points to the AGED as the object and to a collection (COLL, type
    `gamesim`) as its bin.

  Create-a-Sim's Sim Bin (the button beside the dice on step 1) lists Sims of the age and sex chosen on step 1. Its
  other tab is the player's own collections, and it has no way to save a Sim.
- **A mistake in the first four tests.** AGED age 16 is elder (0x10; adult is 8, as `ccscan.AGES` has it), so the
  "adult women" the tool copied were elder premades, and the tests looked for them in the adult women's list. So the
  first four tests (plain and hex file names, the file's own group and a group of its own, SavedSims and Downloads)
  showed nothing either way.
- **A real saved Sim (10 Dec, owner's yes):** "Toothless Joe" by DinaMarBoobs on Mod The Sims (base game, no custom
  content; kept in `Desktop\Claude\downloads\savedsim-reference` with its hashes, read only). Its .Sims2Pack holds one
  SavedSims package, `b4aa8631_9af3ed76.package`, of 15 records, all in group 0xFFFFFFFF (plus the compression
  directory). Its scene-graph names keep Body Shop's own group text (`#0x6f004a75!`). Its catalogue entry (BINX) points
  to the AGED and to the saved Sims collection 0x0FFEFEFE:0x0FFE0001, with binidx 1 and objectidx 2. Its AGED and
  skin GZPS carry fields the premades' lack: product 0, allowedparts 63, a creator ID and validparts 0xFFFFFFFF on
  the AGED; version 6, product 65535 and priority 0 on the skin. Put in the Legacy copy's SavedSims folder, Joe was
  listed first among elder men with the custom content star, and loaded.
- **Gate c passed: a tracker-made saved Sim is listed.** `tools/savedsim_test.py --saved --fields aged,skin` (an
  elder premade copied into group 0xFFFFFFFF, filed as Joe's file is, with his extra fields) was listed first among
  elder women with the star, and loaded with her own face and clothes. A man made with only the AGED fields was
  listed too, but drawn as Joe: both files used AGED 0xFFFFFFFF:1 and the same record numbers, so the game mixed
  them up. **So each saved Sim needs record numbers no other saved Sim uses.** Whether the extra fields are needed
  wasn't separated (the woman had both kinds).
- **Gate e passed: Create-a-Family keeps her.** Named, given an aspiration and turn-ons, and accepted as the
  "Savedsim" family: the game saved the neighbourhood and wrote her character file (E001_User00491) with her name
  and her own copy of the face record. Every stored age and sex (24 keys) matches the saved Sim's file within
  0.024 mm, except the two baby keys (0x5 and 0x105, key byte 0 being 5 for babies), which the game rebuilt
  (up to 8 mm). (First written here as the elder keys: corrected the same day.) So a photo Sim's baked faces
  would carry into the game, and a born child's genes would then come from that copy.
- **Left in the Legacy copy:** the Savedsim family in Belladonna Cove's Family Bin (test neighbourhood only; the
  backup from 9 Dec is unchanged). The SavedSims folder was removed again and Downloads is back to its five mods.
- **What a real feature would need (owner's decision first):** writing into SavedSims (a new place for the
  tracker to write, beside `Downloads\Sims 2 Tracker made`); group 0xFFFFFFFF with record numbers unique per Sim,
  where today's rules require group 0x1C050000; the checker taught AGED, 0xCCCEF852, GMND, CRES and BINX; and a
  photo Sim's own faces baked for every age and sex by the §7 formula (A6) with its face mesh, in place of the
  premade's.

### Plan: photo Sims into the game as saved Sims (0.73b; owner said yes to planning, 10 Dec)
Nothing below is built until the owner agrees the rule changes in step 1.

1. **Rules first** (CLAUDE.md "Mods the tracker makes" and Safety, wording for the owner's OK):
   - **A second place to write:** the game's `SavedSims` folder, for photo Sims only, each on the player's click,
     with the game closed (asked before and again just before renaming). Everything else stays in
     `Downloads\Sims 2 Tracker made`.
   - **Group:** a saved Sim uses 0xFFFFFFFF, the file's own group, as Body Shop's do; everything else stays in
     0x1C050000.
   - **Kinds:** in saved Sims only, AGED, the baked face 0xCCCEF852, BINX, the skin GZPS, 3IDR, and the face
     mesh pieces (GMDC, GMND, SHPE, CRES, TXMT), each with strict checks first. Still no BHAV and no scripts.
   - **Unchanged:** written under a temporary name, read back, checked, then renamed; never replacing a file;
     manifest and Undo (moves the file out, never deletes); the lock file; the checker twice.
   - **No clashes:** the checker's indexes also cover SavedSims, and each Sim's mesh names carry its own id
     (`s2t_<id>_...`), so no two saved Sims share record numbers.
   - **Kept as they are:** outfits, hair and skins are the game's own, referenced and never copied.
2. **In-game gates** (Legacy copy, before any button):
   - g1: which record draws the face, 0xCCCEF852 or the face mesh (swap one at a time);
   - g2: two tracker saved Sims and Joe together, each drawn as itself (unique names);
   - g3: which of the extra AGED and skin fields are needed, and whether a plain file name is enough;
   - g4: a photo Sim put in at each age (child to elder), and one aged up in play, drawn right;
   - g5: a baby of a photo Sim in the game, compared with Studio's Babies prediction;
   - g6: Undo while the Sim is in a family: the family keeps her (her character file has its own copy).
3. **Build:**
   - `ts2gen/lxnr.py` gains a writer; parse then write gives the same bytes on every stored face on the PC.
   - The photo Sim's 24 face keys (every age and sex, with LOD15) from the game's own formula (GameFaces, A6,
     which matched the game within 0.1 mm on 1,482 of 1,646 Sims).
   - The face mesh for the age chosen: that age's head with the face moved, expression shapes kept.
   - AGED from the photo Sim: age, sex, skin tone, hair and eye colours, the outfits picked in Studio.
   - `studio/savedsim.py` puts it together; `MadeFolder` gains the SavedSims place; `cc_check` learns the new
     kinds strictly; the fuzz suite covers them.
   - Studio's photo Sim list gets "Put in the game" (shows the file and asks), and Undo.
4. **Check:** two photo Sims (one Sims-style) put in, made a family, played on a lot, a baby born; screenshots
   beside Studio's drawing. Full build, push hidden.

Not in this step: made hair (D3), custom skins, make-up and glasses in the game.

### 0.73b, under way (10 Dec)
- **Rules agreed** by the owner (10 Dec) and written into CLAUDE.md and `studio/README.md` (Mods the tracker
  makes, Saved Sims). Saving a saved Sim stays refused until gates g1-g6 pass.
- **The baked face writer** (`ts2gen.lxnr.build`): the pool merge the game's writer uses (each vector joins the
  first pool entry within 1e-4 on every axis). Parse then build gives the same bytes for all 2,068 stored faces in
  the Legacy copy's six neighbourhoods (format versions 2 to 5; 2,560 character files, 15 processes, 1 min 53 s).
- **Names:** every saved Sim, Joe's too, names its face mesh pieces `age4_0_gmdc7` and so on, so those names (and
  their record numbers) are shared by all of them. What made the test man draw as Joe is for g2 to settle.
- **The desktop:** the first run stalled because Windows' 3D Text screensaver (from 00:51) had the screen, not a
  lock. It was closed, and the display was held awake only while the checks ran.
- **g1, passed: the baked face decides the Sim.** A premade's records with another premade's baked face swapped in:
  Create-a-Sim's preview drew the face from the file's mesh (the first premade's), but once she was saved in a
  family (Gateone Gatetest, E001_User00492) her baked face was the swapped-in one exactly (every key but the babies'),
  and the game rebuilt her face mesh from it (within 0.1 mm of the second premade's). So a photo Sim's file needs its
  face mesh made from the same faces as its baked face record, or the preview and the Sim differ.
- **g2, passed for the Sims, not for their pictures.** Three saved Sims at once, all using the same names and record
  numbers (as every Body Shop saved Sim does), each loaded as herself. The Sim Bin's pictures were wrong: two showed
  Joe, whose file wasn't even there any more. The pictures come from `Thumbnails\CASThumbnails.package` (16,546
  pictures, all group 0xFFFFFFFF, instance a number the caller passes, Code.c 1384700); it wasn't rewritten by these
  runs, even after quitting from the game's menu. So the earlier "test man drawn as Joe" was only his picture. Open:
  how the game numbers and makes a saved Sim's picture (a file the tracker never writes; the rules don't change).
- **g3, passed: no extra fields or special names needed.** A copy with none of Joe's extra AGED and skin fields, and
  one with them, both named "Sims 2 Tracker test four/five.package", were both listed and loaded.
- **g4, passed:** an adult (age 8) copy was listed among adult women and loaded as an adult; elders as before.
  In play (second run, an adult couple from two saved Sims, family Gatefour, moved into a house for sale), the
  husband was set to his birthday with the testing options and grew up into an elder. His face record afterwards
  was his saved Sim file's exactly, except the two baby keys the game always rebuilds, and his elder face mesh is
  built from that record (within 0.015 mm).
- **g6, passed:** the Gatetest family's Sim is drawn in the Family Bin after her saved Sim file was removed (her
  character file has its own copy). The second run's couple were then played on a lot with their saved Sim files
  still in place; Undo with a played family on a lot is covered by the same copy in the character file.
- **g5, passed: a baby born to two saved Sims matches the tracker's birth maths bit for bit.** Legacy's Tombstone
  of Life and Death has no "make pregnant" item, but its "Simulate genetic merger with..." made the wife pregnant
  by the husband (then "Speed up my Pregnancy"); a boy was born and saved (E001_User00495). Run through
  `ts2gen.genetics.child_faces` with the parents' face records (wife as parent 1; eyes from parent 2, the other
  five regions from parent 1), his face meshes match at every age, bit for bit: baby 464/464, toddler, child, teen,
  adult and elder 521/521 each. So a photo Sim's babies follow the same exact path as any Sim's, once its face
  record is right.
- **Driving notes:** the game ignores the shift held by the computer-use click, so shift-clicks were sent with
  Windows' own `keybd_event`/`mouse_event`; the Create-a-Family "add a Sim" button is above the family's portraits
  (clicking a portrait edits that Sim). Legacy now also holds the family Gatefour (wife, elder husband, baby).
- **All six gates passed (10 Dec).** Building 0.73b can start.
- **A Sim made, saved and loaded without the test package:** Gateb Gatebtest (E001_User00490, heavier body) was
  made in Create-a-Sim, put in the Family Bin (the game saved the neighbourhood), and after the package was taken
  out and the game restarted, her family opened and she was drawn normally. Her file holds her own baked face
  (0xCCCEF852), as the notes said: a saved Sim never needs the template again.
- **Elder standing (C8):** an elder in Create-a-Sim stands with the upper back bent forward and the head ahead of the
  shoulders (seen side-on in the mirror); the same Sim as an adult stands straight. That matches the stoop Studio
  adds. Borrowed poses with the stoop aren't compared yet.
- **Create-a-Sim's face camera (H1):** the face step opens with the pupils 297 px apart at 2560 x 1440 (223 px at
  1920 x 1080); zoomed fully out with the mouse wheel, 247 px (185 px at 1920 x 1080), against the 190 px Studio's
  view predicts at 0.67 m. So Studio's view matches the camera's farthest setting within 3%, and the game opens about
  20% closer. A view at the opening framing would be a small later change.
- **Fit and fat together:** Create-a-Sim offers only fat; fitness comes from exercise, and a fat Sim loses the
  weight before getting fit, so normal play doesn't make the pair. Left untested; Gateb (fat) can be compared with
  Studio's fat drawing later.
- **Drawing pause:** with the game in front, Studio's check answered `{"game": true}` and Windows reported
  Sims2EP9 as the front window. So the page stops drawing, as its tests check.

### Fresh-eyes reviews of the whole Studio (0.74, 9 Dec)
Four read-only reviews (server; scene editing; photo dialog; copying movement). Every confirmed finding was fixed
except one small one, now in Known issues:
- **Scene editing:** opening another scene while a slow change was still being made put the old scene's Sims into
  the new scene's Undo (each scene now has its own number, and changes from another are dropped; opening waits for
  the change). "Getting the animation ready" could stay up for good after arrowing back to a cached move. Esc in a
  text box closed the whole Scene (it now just leaves the box). Focus is kept on the picture after opening a scene.
  A new speech bubble said "Hello!" (now "Hello").
- **Photo dialog:** the old settings could be saved while a new photo was being fitted, saving the game's plain head
  with the new photo's colours (the panel now waits). The closest clothes were always looked for at adult age.
  Ticking Sims-style face threw away moved sliders and a closer likeness. Undo after removing a photo Sim left their
  children in the scene marked as errors. Editing could drop glasses if the list didn't load. A teen or child photo
  Sim was named Adult as "their own age" (they now keep the photo's age; scenes from before still open the same).
- **Copying movement:** a search could finish on a different video chosen meanwhile; Use could start while Find the
  people was running, and after Use, picking who to follow stayed blocked. A failed search always blamed the pose
  model. The slower cut search could wait for ever. A swapped Sim's late textures were never freed.
- **Server:** a damaged or locked photosims.json, kept.json or sounds.json was read as empty and then written over
  with one entry, losing the rest (now refused, as poses already were; a test checks all three). A link fetch could
  outlast the 5-minute limit (one byte every 20 s), a system proxy defeated the address check, a bad port gave a bare
  "bad request", and a video chosen again could be the next one deleted.

### Research pass, part 3 (8 Dec; reading only, nothing downloaded)
Full notes in the session notes (`model_research_8dec_part3.md`). What each open item starts from:
- **B11 age:** MiVOLO v2 (best open model in a February 2026 test of 34) in the capture helper. Its weights are
  CC BY-NC 4.0, so it suits a free app but nothing sold. The page fallback, Kámárí CNN v0 (ONNX, Apache-2.0), is the
  only candidate reporting error by age group and skin tone, and is worse for under-18s with darker skin. But it was
  trained on non-commercial sets and its author is unknown. No candidate reports accuracy by sex, so B11's own
  fairness check decides. DeepFace is ruled out (it outputs race).
- **B13 heads:** MakeHuman / MPFB2 in Blender Cycles (CC0 outputs, every age band). GNM Head has no texture and no
  children.
- **D3 hair:** the closest game hairstyle, bent to the photo's outline by a Laplacian/ARAP least-squares solve in our
  own code (no model or GPU). HairDeck and SAFE-Hair (late 2026) have no released code yet.
- **B4:** studies of caricatures agree with the rewrite: exaggerate from people's average, not slider zero, scaled
  by spread (about 15%, 30% and 45% steps). Colour cues (skin, brows, hair) count as much as shape for faces people
  know, and big eye changes cost likeness first.

### 0.75, music videos: cast once, copied in parts, drawn as an MP4 (10 Dec)
Plan items 0.75-0.77 in one version. File menu, Make a music video: a song's video, the performers clicked once,
found again in every shot by their look, each copied onto their own Sim in parts, then drawn in the page as an MP4
with the song's own sound. Files: `studio/musicvideo.py` (the folder per video, checked JSON, the MP4 written in
pieces at the offset the page gives), `studio/web/musicvideo.js` (the dialog, the people search, the matching, the
MP4 writer), and two small hooks in `scene.js` (`StudioScene.kit`, and `cameraFrom` taking the framing to keep) and
`s3view.js` (`hidden`: a Sim not in a shot isn't drawn and casts no shadow).

**Hand labels.** Two songs labelled by hand from a YOLO + ByteTrack pass (offline, in the measuring scratch only):
Vroom Vroom (5 performers, 127 cuts, 313 people of whom 145 are the cast) and Hiplet (6 performers, 111 people).
Every decision is one (shot, performer) pair: found right, found wrong, rightly absent, missed, or asked.

**Which look to go by (offline, labelled boxes, from the click alone).** Rank-1 from the click, of 120 (Vroom):

| Look | Vroom rank-1 | Vroom asks at 2% wrong | Hiplet rank-1 (of 63) |
|---|---|---|---|
| Colour of clothes and hair alone (colourOf) | 41/104 | never under 2% | 29 |
| Person re-identification, OSNet-AIN (MSMT17 + Duke + CUHK03) | 100 | 36% | 16 |
| OSNet plain (Market-1501) | 66 | 43% | 49 |
| Face (SFace, where the head is 24 px or more) | 56/84 | 20% | |
| AIN + 0.5 face | 105 | 9% (0 wrong) | 26 |
| AIN 0.5 + plain 0.5 + colour 0.5 + face 0.25 | | 16% (5 wrong, 3 missed) | 47 (19% asks) |

No single look carries both songs: the AIN model is best on Vroom's sharp, front-on stage and worst on Hiplet's
dancers in near-identical black; the plain model the other way round. So the page adds both, with colour and the
face. The bar for "sure" is set from each song's own spread: the 95th centile of scores between people seen in the
same frame (always different people), measured on the song before anything is decided.

**In the page (the real people search, MediaPipe pose, not YOLO).** The first run found only 2 of 5 people in wide
shots: 57 of 125 labelled appearances of the cast had a page person to match, and 54 decisions were missed because
the page never found the person. Fixed with three overlapping squares across a wide frame as well as the whole frame,
linking a person's frames by hip distance as well as overlap, joining a person split into two pieces, and setting
the bar from same-frame pairs only. After: 105/125 found on Vroom, 40/69 on Hiplet (small, far-off dancers in black).
The setting was then tuned on the page's own features exported from both songs (`StudioMusicVideo.findBench`,
replayed offline with every question answered rightly), choosing the fewest questions with no more than 2 in 100
wrong or missed on either song: AIN 0.7, plain 0.5, colour 0.5, face 0.25, sure at the bar, a 0.3 band below it
for "ask", 0.05 margin over the runner-up.

| In the page, tuned setting | Questions | Wrong + missed after answering | Missed (never found) |
|---|---|---|---|
| Vroom Vroom (515 decisions) | 23% | 1.2% (replay) | 11 |
| Hiplet (114 decisions) | 51% | 1.8% (replay) | 3 |

Tuned on both songs with no song held out, so a new song will do somewhat worse; the bar from the song's own
spread is what carries it to a new one. The looks of 117 shots took 245 s on Vroom (3.3 minutes of song), the cut
search 6.4 s.

**End to end in the real dialog** (scratch tracker, port 8861, clicks driven by script, answers from the labels):

| Clip | What it tests | Result |
|---|---|---|
| ATE the Apple Dance (15 s, one shot, 2 performers) | the whole path, small | copied, drawn and kept; sound identical; 0 decode errors |
| Vroom Vroom (3:22, 117 shots, 5 performers) | a full song | finding 245 s; 121 questions answered; 0.8% wrong or missed after that; copied in 10 parts (about 6 minutes per crowded 23 s part at full speed); drawn and kept; sound identical; 0 decode errors |
| Vroom close-ups (30 s cut from Vroom, 1 performer, 24 shots) | close-ups and the camera | 151 s from Go to the finished file; sound identical; 0 decode errors |

Drawing the whole of Vroom Vroom again (6,075 frames, 1280 by 720, 30 a second, H.264 in the page) took 10.2 s on
the RTX 4070. The page's memory stayed between 114 and 127 MB throughout, sampled every 2 s, with no climb. "Sound
identical" means the AAC packets in the made file hash the same as the song's (sha256 over every packet); the
edit list keeps the song's leading silence, so the picture and the sound line up as in the source.

**The camera on close-ups.** The first full make framed each close-up as a wide shot: the pose model loses a
performer who shows only head and shoulders, so the camera had nothing to follow and stayed where it was, and the
framing compared against one fixed height. Now:
- The camera follows each performer's stature, not their box. Where their feet are out of the picture, stature is
  told from shoulder width, ear span and nose-to-shoulder height (about 0.23, 0.09 and 0.10 of a person's height),
  taking the middle of the three.
- Frames the pose model lost are filled from where the people search found them in that shot.
- The starting framing is the scene camera's own, so a Sim is drawn as tall in the picture as their performer is in
  the video.
- A music video's camera may come in 10 times closer than one clip's (one clip keeps its 4 times), and follows the
  lead's hip height.
On the close-ups clip the singer's Sim is now framed head and shoulders where the video is. Some shots still aim
too low, where the performer bends right over; left as it is.

The full Vroom video was then copied again with this camera (50 parts, about 26 minutes; sound identical, 0 decode
errors). Its project's people search had run before the stature change, so its stored boxes had no stature and the
first remake still framed close-ups wide; working stature out for those 441 boxes from the same frames (what a new
project does on its own) and copying again fixed it. The singer now fills the frame in the close-ups at 2:24 and
2:36. Still not right: on stage shots (0:24, 0:36) the Sim sits higher in the picture than the performer; in group
shots the Sims stand at their scene places, not where the dancers are, so a group can sit off-centre; and at 2:24
the singer's Sim sits down, because only her top half is in view and the copied pose crouches (the movement, not
the camera).

**The golden run (single-clip copying).** Every change to shared code is gated so that only a music video reaches
it: `cameraFrom`'s new `ref0` argument, and s3view's `hidden`, are unused elsewhere. Measured in the same headless
Edge against the unchanged commit (c0e4253, in a temporary checkout on the same port):

| Clip | Unchanged commit | 0.75 |
|---|---|---|
| Hiplet, 30-38 s: torso lengths off / PCK / facing | 0.1038 / 0.9244 / 0.0844 | identical to four places |
| Lindy hop, 5-13 s: same | 0.2274 / 0.6365 / 0.2969; again 0.1970 / 0.6856 / 0.2395 | 0.2128 / 0.6315 / 0.1945 |
| Copy time, Lindy / Hiplet | 179 to 185 s / 61 s | 174 s / 54 s |

Lindy varies by about this much from one run to the next on the same code (the second look's timing), and 0.75
falls inside that spread. These numbers aren't comparable with 0.72c's (0.443 / 25% / 0.43): that run was in the
app's own browser pane, where the pose model saw the Lindy dancer in every frame; in headless Edge it sees them in
about 72%, for the old code and the new alike.

**Found and fixed in review.**
- Closing the dialog stops any job and lets go of the song and the looks.
- A song whose length the browser reports as unknown (some WebM files) is measured by seeking to the end.
- The made MP4 keeps several edit-list entries, so a song with leading silence stays in time. The encoder is always
  closed, even after an error.
- A lost graphics context stops the drawing with a message, and it carries on from where it stopped.
- A performer hidden from a shot has the thing they hold hidden too.
- The file is sent to the tracker in slices, with the state kept on the last slice. Frames out of order stop it.
- Each cast Sim's pose and expression are put back when the drawing ends.
- Keeping only the last 3 music videos never moves one being worked on, or one touched in the last 10 minutes.
  Folders with no project, over a day old, go.
- A finished video sits in its own `made` folder, so it can never take the song's place. A name Windows reserves
  (CON, NUL and so on) gets "Music video " in front. The old file stays until the new one is whole.
- The song and the finished video are streamed from disk in 1 MB pieces, never read whole into memory.
- Removing a performer clears their answers and the copied parts that included them.
- The time-left guess weighs each part by how many performers are in it, and waits 20 s before showing.

**The window must stay open while copying.** Edge gives a minimised or hidden window no animation frames and slows
its timers to about one a second. Copying already rests on purpose while the page is hidden, so the dialog now
says: "Keep the tracker's window open while it copies: it rests while the window is minimised."

**Licence: accepted by the owner (10 Dec).** The two re-identification models (`studio/vendor/onnx`,
`LICENSE-osnet.txt`) are MIT-licensed code and weights from torchreid. They were trained on Market-1501, MSMT17,
DukeMTMC and CUHK03, whose own terms are for research. That is common for released re-identification weights; the
owner said it's fine, so it doesn't hold back a public release.

**Left for later.**
- Travel starts again at each part (up to 24 s), so a Sim can jump at a part's edge.
- The camera follows the first cast performer in a shot.
- No effects, captions or cross-fades.
- Unanswered questions are left out of the video.
- The people search misses about 1 in 6 appearances: small, far-off dancers, and dancers in matching black.
- A held-out song: the setting was tuned on both measured songs, so a new song will do somewhat worse.

### 0.76, songs into the game (10 Dec, overnight run)
Scene's File menu, Put a song in the game: the page sends the song in 2 MB pieces (`/api/studio/gamesong/piece`,
the request limit being 4 MB) into `<data>/studio/gamesong.part`, then `/api/studio/gamesong` checks it and
`MadeFolder.save_song` writes it into `Music\<station>` (place "music", with its station, in the per-game record).
- **The check against real files.** All 389 station songs in the Legacy install's Sound packages (Pop, Jazz, CAS,
  Buy, Build and the rest, every one MPEG-1 Layer III at 44.1 kHz) pass. The 275 sound effects at 32 kHz and the six
  at 22.05 kHz are refused, and they aren't station music. The only songs elsewhere on the PC were 44 test WAVs inside
  a Python library, all unusual kinds (24-bit, float, big-endian, cut short), and all were refused with a reason.
- **In the Legacy game.** A 208-second Pop song taken from the game's own files was put in as "Sims 2 Tracker Studio
  test song" (the same writer as the button). After a restart the game listed it with Pop's own songs in Options,
  Audio, switched on. The station's `settings` file wasn't changed by the tracker, and wasn't changed by the game
  either (it's written when the list is changed). Undo then moved the song out.
- **The dialog** (scratch copy): a 5 MB song sent in three pieces and saved, listed with its station, and undone.
  The steps name where the song is found in the game.

### 0.77, recolours into the game (10 Dec, overnight run)
- In the Legacy game (game closed while saving, opened after): a green recolour of the high-collar jacket outfit
  came first among everyday full outfits in Create-a-Sim, drawn right; a blue recolour of pagepunk hair came first
  under black, drawn with its strands; made a teen, the Sim kept the blue hair (the family link across ages works).
  The first try without catalogue entries wasn't listed at all, which is why every part now carries a BINX.
- Blue hair first went under grey (nearest colour), which adults can't pick: grey is now for elders only.
- Both packages passed the checker against the Legacy game and Downloads, before writing and from the disk; Undo
  moved them out. Through the dialog on the scratch tracker: an outfit saved, listed, refused a second time with a
  plain message, and undone; a maroon shirt in a portrait read as maroon for "Clothes in the photo's colour".
- Not done: a smaller texture format (DXT) would make outfits about a quarter of the size (a 1,024 outfit is 5.6 MB).

## Version notes

- **0.64** (4e0f662): the game's face model, the held-pose expressions, the regression and other-age tools. Photo
  fit on the game's model built but off.
- **0.64b:** photo Sims fitted on the game's model by default (owner, 8 Dec). `S2T_STUDIO_GAME_FACES=0` brings back
  the 0.63 fit for measuring. Older photo Sims move to it only when they land within 0.5 mm of their old face, with
  the file copied first.
- **0.69:** photo hair colour matched to the game's five colours (exam 30% to 93%, real 18 to 23 of 32);
  skin tone version built but off; several photos measured on the lifelike heads and not built (under 1% gain); Body
  menu moved to 0.72; custom skins parked (none to test).
- **0.69b:** the area colour reader: skin from nine areas, eyes from the iris ring, light evened by the eye
  whites; skin tone 43% to 86% on the exam (17 to 22 of 37 real), eyes 38% to 96% (15 to 18 of 23); colour codes
  shown in the photo dialog.
- **0.70:** make-up menus (the game's lipsticks, eyeshadows, eyeliners and blushers) with a lipstick suggestion
  (12 of 17 coloured lipsticks found, no bare face given one, lip colour gap 34 to 19, both judges up), and a facial
  hair suggestion by colour round the jaw (none of 13 clean-shaven given any, 32 of 50 found, FaceNet +0.068). Glasses
  and jewellery follow as 0.70c.
- **0.70c:** glasses, sunglasses, earrings and nose jewellery from the game, fitted to the face the game's way,
  behind a tick box that's off by default; glasses suggested from the photo (55 of 56 found, none of 112 wrong),
  though FaceNet rates Sims with drawn glasses less alike (-0.038). Make-up is now kept when a photo Sim is saved.
- **0.71:** the Sims-style face tick box (gain 1.5, confirmed by round 4 of people's choices), and with "Move like
  a Sims 2 animation" the face snaps to the game's own expressions (right 85 of 304 on the exam, from 47) and the
  hands to the game's own hand library. Studio's head pictures found to be mirror images (left for 0.72c).
- **0.72:** fat, pregnancy (with maternity outfits) and fitness skins in every whole-body view; the teen skeleton
  built from the adult one as the game does; adult clips on teens scaled in height only; the elder stoop on borrowed
  clips; Sims-style movement eased and overshot as the game's own moves, with the game's talking jaw; Create-a-Sim's
  camera and lights in Studio and the tracker's Faces; a Body menu for photo Sims.
- **0.73b:** photo Sims into the game as saved Sims (owner, 10 Dec, after gates g1-g6). "Put in the game" in a
  saved photo Sim's dialog, with an Age in the game menu, a second click to confirm, and Undo.
  - `studio/savedsim.py` starts from one of the game's own premades of that age, sex and skin tone (133 premades
    pass the strict reading, covering every age, sex and tone), keeps its own pieces byte for byte, and changes:
    the baked face record (every key of every age and sex, LOD0 and LOD15, by the game's formula from one set of
    written values: sliders with Create-a-Sim's dead zone and ±1, templates 0-1); the face meshes moved by the same
    offsets (within 0.15 mm of the record); the face material's layers (skin, eyes, facial hair, make-up, brows, as
    the photo Sim's); the description (age, sex, skin, eye and hair colours, the teen's 0.94 height); the hair and
    the chosen clothes (the game's own, or the premade's when theirs aren't made for that age).
  - `cc_check.check_saved_sim` reads every resource strictly: exactly the kinds a saved Sim has, all in
    0xFFFFFFFF, none over the game's own (the game's UserData and NeighborhoodTemplate folders left out: their
    character files share the premades' numbers by design), the description's fields and values, the skin part,
    every part the Sim wears in the game or Downloads, the face record laid out as the game writes it (each key's
    corners, nothing moved over 10 cm, the vectors pooled as the game pools them; a check in 1 ms instead of
    rebuilding the record in 0.6 s), the premade's own pieces unchanged, every face texture one of the game's.
  - Tests: `tests/test_savedsim.py` (28, about 17 s, skipped where the Legacy install isn't there): made Sims pass,
    each rule refused, and fuzzing (every header and index field, each resource cut or padded, 150 cuts, 300 random
    byte changes passing only inside the meshes' and face record's free numbers, junk); saving and Undo into a
    temporary SavedSims. `test_studio` covers the routes with the maker stood in for.
  - Tried by hand on a scratch copy of the Legacy saves: Test Ana saved (346 KB) into the copy's SavedSims, listed
    with Undo, and Undo moved the file into the data folder's `undone`.
  - In the Legacy game (10 Dec): three photo Sims put in with the same code as the button (b25 with the Sims-style
    face, made an adult; g49 from a portrait; Test Ben), 340-361 KB each. All three were listed in Create-a-Sim's
    Sim Bin with the custom content star, loaded with their own faces, skin tones and hair colours, and were accepted
    as the Photosim family (E001_User00496-498). Each character file's face record is the saved Sim file's exactly
    on all 20 non-baby keys (0 mm). Undo then moved the three files out and the empty SavedSims folder was removed.
    Then the family moved into a house, and the Tombstone of Life and Death's "Simulate genetic merger with..." made
    Bea pregnant by Ben. Their girl Pia (E001_User00499) was born and saved. Her face meshes from
    `ts2gen.genetics.child_faces` (Bea as parent 1, who gave mouth, jaw and ears) match the game's bit for bit as a
    baby, toddler, child and teen; as an adult and an elder one coordinate of one point differs in its last bit
    (0.00000006 mm). Her character file must be read after the game saves from its own menu: until then its index
    isn't written. The game stopped at start-up once with a runtime error while the screensaver
    was on, and started normally with the screen on.
  - With no hairstyle chosen, a Sim keeps the hairstyle of the premade they're built from, which can be a hat (g49
    got a cowboy hat style). The game's hat styles aren't named as hats, so this is noted rather than guessed at.
  - The dialog spells out the steps (owner, 10 Dec): choose a hairstyle (with the hat warning when none is chosen,
    and how to choose one when the photo wasn't kept), close the game, put them in, then in the game add a Sim of the
    chosen age and sex, open the Sim Bin at the top of the first panel, and find them first with a star. A warning
    shows when the Sim was changed since the last Save, since the game gets the saved version.
  - Fresh-eyes review: nothing could write outside SavedSims, Downloads' made folder or the data folder, or replace a
    player's file. Fixed from it: a damaged or unfinished save is listed with its Undo; a file that can't be read
    back stays recorded for Undo; a damaged record is shown in the dialog; the game's index is kept only while none
    of its 1,700 packages changes (0.2 s to check) and never when the game couldn't be read; a game with no Downloads
    folder counts as empty Downloads without borrowing a temporary folder; "Try again" left off where it can't help.
  - Not carried: a fit or fat body shape (AGED fitness stays 0). The Sim Bin keeps its own picture cache, so a Sim
    saved under a name used before can show the old picture until the game draws it again.
- **0.75:** music videos: a whole song's performers clicked once and found again in every shot by their look (two
  re-identification models, colour and face, a bar set from each song's own spread), asked about where unsure,
  copied onto their own Sims in kept parts and drawn in the page as an MP4 with the song's own sound. Vroom Vroom:
  23% asked, 0.8% wrong or missed after answering; a 3:22 song drawn in 10 s. Golden run unchanged.

### 1.05, play with baby measured again (11 Dec; plan Part 5)
- Tummy bite, lift up high and bounce in the air hung frame by frame from carrier bones (_hung_baby, adult woman):
  root_grip: hands 5-9 cm, but the baby 8-9 cm from the carrier's spine2/neck bones (inside the chest) and bounce
  in the air 47 cm below 0.96's place; spine2: 10-37 cm clear, lift up high 30-64 cm in front, bounce 20-30 cm
  low; neck about the same; r_hand_grip past reach (hands 1.1-1.6 m). None matches 0.96's measured bounce, so the
  game's point is unknown: asked of the research (coordination note). The teen's own bounce hangs on the same
  answer. All left as they were; nothing changed in code.

### 1.05, the animal officer's carry; bed play set aside (11 Dec; plan Part 5)
- Carry them (wk): `a2{w,k}-npccop-carry` is a still pose (0 ticks, 30 bones), the pet's half
  `{w,k}2a-npccop-carry-loopbreathe` a 1,000 ms loop with its root on the floor, as the palm holds. The right hand's
  target is on the pet's rump (type 2), the left's on the Sim's own spine2 (type 1, offset 0.121, -0.021, 0.374 in
  that bone's frame). `_held_pet` now hangs the pet from that point as the bone moves (posed each frame), and a
  still half takes the other half's length. Hands to the pet's nearest bone: 4.0-4.5 cm (puppy and kitten), as the
  palm holds. The 90 other pairs byte-identical.
- Bed play (a2a-bed-cuddler/cuddlee-playin, loops 1-4), measured again: the free (type 0) hand targets sit
  0.5-1.4 m from the shoulder however they're framed (the Sim's space, the root's place, its place and turn, the
  turn alone), and every weight is 1. So the miss isn't the arm or the slots: which frame the game keeps these in
  is a question for the research chat (asked in the coordination note). Left as it is.

### 1.05, the tosses start to end; a cat plays dead (11 Dec; plan Part 5)
- PET_SEQUENCES: "toss" (cat) and "tossup" (puppy, kitten) play start, loop1, loop2 and stop one after another as a
  one-off (`_pet_names`, the halves joined by `_joined_anim`), in place of loop1 looping. Each part is the same length
  in both halves (cat 3133, 3400, 2433, 3500 ms; puppy 633, 1100, 1200, 867; kitten 666, 1200, 1200, 600). The
  cat's loops key only the hand targets on the cat (no handcontrol0 or its weight), so `_joined_anim` now takes a
  weight a part doesn't key as 0 there, and a bone it doesn't key holds where the part before left it.
- Measured (adult woman): during the loops the hands are where loop1 alone had them (cat: right hand 2-8 cm, left
  16-22 cm, as before; up to 30 cm with the cat in the air); the start picks the cat up from the floor (hands 56-66
  cm off, then 9-11 cm) and the end puts it down. Puppy and kitten: hands 2-17 cm all through. No jump at a join
  (the biggest frame-to-frame moves are the cat in flight, 23 cm a frame). Every other pair byte-identical
  (90 hashed: KID_PAIRS and PET_PAIRS for every letter).
- Play dead for a cat: the game has only `a2f-soc-command-succeedplaydead-short` for the Sim's half, so the cat's
  entry uses the short pair (`f2a-...-short`). Before, it was offered to cats and couldn't be read.

### 1.05, at the crib: put in, lift out, tuck in (11 Dec; plan Part 5)
- KID_PAIRS "cribput", "cribget", "cribtuck" (a2b, dist "crib"); the baby's half from CRIB_PARTS, joined by
  `_joined_anim` (30 keys a second, a turn kept within half a turn across a join), the "hand" parts hung from the
  carrier's bellytarget_surface over the carrier's same stretch of time (`_cut_anim`, `_hung_baby`), the "crib"
  parts keyed in slot_crib_0's frame in the carrier's (`_root_framed`). The crib's nodes from object_stage
  (cribcheap): route_crib_0_n (0.1, 1.0, 0, half a turn), slot_crib_0 (0.3, 0.1024, 0.5, a quarter turn), so the
  slot is (-0.2, 0.898, 0.5) in the carrier's frame, turned a quarter less a half.
- Measured (adult woman, baby boy): the put's join moves the baby's pelvis 2.5 cm in one frame (the research's
  check: 2.4 cm); the lift-out's join 4.0 cm at the fast lift. The biggest frame-to-frame move elsewhere is the
  put's swing up (7.7 cm a frame, about 2.3 m/s, as in the 4d screenshots). Hands to the nearest baby bone: the
  put 2-9 cm while holding (to 4.3 s), then letting go; the lift-out 3-10 cm once it has the baby (from 1.5 s);
  the tuck-in's left hand comes to 6 cm, its right stays 40 cm off (the blanket, which isn't drawn).
- Game data read: both hand-overs end with the carrier turned half round on the spot (the hips 180 and 178
  degrees; the left foot's toe points back), as the 4d pick-up shows her walking off with the baby; the root
  doesn't turn, so the pair's `turned` (from the hips) is what the page adds to the carrier's turn when a
  hand-over has played to its end. The tuck-in ends as it started.
- Toddlers' crib clips (a2p-crib-put/get/tuckin, p2a halves, p2o cry loops, the escape) are there too; Studio's crib
  is for babies only, so they aren't used. The crib's own clips (o2a-crib-*, two bones) aren't played.

### 1.05, dances as the game does, its fade in copies, repeatable renders (11 Dec; 3D plan A)
- **Dance as the game does** (Animate, Dances: `studio/web/gamedance.js` decides each move, scene.js plays it,
  `studio_server.game_dance_anim` and `game_dance_pair` give the clips). From the research's chooser decode
  (`TS2Anthropometry/data/dance_chooser.json`, notes `dance_chooser_r14.md`, `list_d_seats_dances_shy.md`):
  - Solo rave: skill bands 0-2, 3-6, 7-10 from the experience totals (global BCON 0x150, one a move), the type roll
    (50/65/75/100), the repeat rule, pose changes 50/50 to either other pose. Shy (Outgoing 0-1 points and the most
    extreme of the five traits, a coin flip on ties; never a child, a photo Sim or a Sim with no personality): the
    six shy loops only. Specials when others dance the same dance within 2 tiles in the right direction: the
    clockwise quarter turn (mirrored for the left), the step to the next tile only facing one of the room's four
    ways with that tile free. Couples rave (join start and accept, pose A only, no transitions, no outro); goofy;
    the slap dance in step for everyone selected (the shared move and variant tables); the fire dance lit and
    unlit (its own skill 0-3, a burn ends it); poplocking; streaking's hula (six clips at random); the hobby
    practice poses (start, one loop, stop); Nightlife's slow and close dances and Apartment Life's classic dance
    (same age only, with the dip kiss).
  - Clips the game never picks (list D) stay out: a page check runs every family's chooser and finds none.
  - Every clip each family can choose was fetched through the tracker on the scratch copy: 92 one-Sim clips and
    30 partner pairs (adult with elder), none refused or missing.
  - Each move fades into the next with Part 2's rule (`S3.fadeMs`, 233 ms or half the shorter clip, centred on the
    end, `S3.fadePose`). A move that ends turned or a tile away carries the Sim on from there: the last clip's own
    turn (hip line, start to end, 30 degrees or more, to the nearest eighth) and its root's place, laid on the next
    clip's start. Measured on the clips: the rave turns end at -84.7 and -85.5 degrees (a quarter turn), mirrored
    +84.7; the slap dance's turns at +90.05, -90.08 and 178.7; the slow dance's step 1.00 m, its turn a quarter
    about the pair's middle (both halves -90 degrees, 0.35 m and 0.35 m); a hip line compared across two clips
    misread pose B's turn as 45 degrees (pose B stands at an angle that differs by clip), so the turn is each
    clip's own.
  - Partner dances: each half starts at its own origin facing ahead, so the second Sim stands facing the first at
    the game's social distance (0.7 m, `face3d.SOCIAL_DISTANCE`, sized to the two by `pair_frames`).
  - Not in: children's dances, the rave's electric sphere, the fire sticks, the tired face (no Energy setting),
    each Sim's own dance skill from the save (PARKED.md).
- **The game's fade in copies.** `gameMoves` switches between matched game moves with the same fade (21%, 50% and
  79% on the frames round a switch at 15 a second, each bone slerped), where it was a weighted sum over 4 frames.
  Two movements copied in the Sims' style join with it too (the movement now keeps `style: "game"`); other joins keep
  the 0.4 s cosine, whose comment had called it the game's.
- **Overshoot** from the research recount: keyed ("timed") channels overshoot in 15.7% of moves by a median 8%,
  which is what Studio's key poses are; the 25% at 12.5% was the frame-by-frame channels'.
- **Repeatable renders.** Blinks are seeded from the Sim's id and place in the scene. Lip sync is worked out from the
  whole sound before it plays, 60 steps a second, as the live analyser read it (a 1,024-sample window, Blackman, the
  analyser's smoothing): the same every time, whatever the frame rate.
- **Music videos** draw the scene's effects, captions and bubbles (a bubble points at the Sim's head in that frame).
- **Scene's copies on the beat**: Sims-style copies in Scene find the clip's beat as music videos do.
- **The dance library** isn't kept when it came back empty (files not readable yet), by the tracker or the page.
- **Couple closeness** for partner-dance matching 2.5 to 2.8 torso lengths, so Hiplet's front pair (2.72) counts as
  a couple. Survey of every pair seen together on the five golden clips: Hiplet 2.72; You da one 1.43, 1.52, 1.59,
  1.62, then 3.19 and up; JumpStyle 5.70; nothing else between 2.5 and 2.8.
- **Measured** (golden clips, 8 s, same port, data and photo; before = main 710051f, after = this branch; err2,
  err3, jitter):
  - Normal copying: Hiplet 0.0461, 0.0675, 0.0419 both; JumpStyle 0.0543, 0.0809, 0.0751 both; You da one 0.0573,
    0.0715, 0.0241 both; Ghana 0.0735, 0.0926, 0.0548 both. Lindy 0.1165 / 0.0739, 0.1741 / 0.1036, 0.0833 / 0.1521:
    the code it runs is unchanged; Lindy varies from run to run (0.95's notes).
  - Sims style (game moves), before / after: Hiplet 0.0550 / 0.0549, 0.0792 / 0.0794, 0.0484 / 0.0492; JumpStyle
    0.0651 / 0.0651, 0.0916 / 0.0917, 0.0699 / 0.0701; Lindy 0.0759 / 0.0679, 0.0967 / 0.0888, 0.0887 / 0.0941
    (18 / 23 moves); You da one 0.0616 / 0.0608, 0.0819 / 0.0809, 0.0262 / 0.0269; Ghana 0.0776 / 0.0772, 0.1008 /
    0.1009, 0.0580 / 0.0582. The game's shorter fade costs 0.2-2.7% jitter, 6% on Lindy.
  - Peak speeds of the Sims-style copies (the median of each turn's top speed, turns of 10 degrees or more between
    still moments): the head 73-109 degrees a second on the five clips; the game's own 105 dance clips counted the
    same way 154 (middle half 105-223), upper arms 325 and 335. The copies' upper arms had too few turns (2-5 a clip)
    and were too spiky (87 to 2,408) to compare. A copied head moves at half to two-thirds of the game's speed; not
    tuned (it would exaggerate the dancer's movement; PARKED.md; 1.06's trial below found it wouldn't).
  - Quick sits: the CDC clip's sits all last 27-32 frames; the only shorter seated run (Hiplet's misread, 8 frames)
    has the hips lower (0.72 of leg length) than the real sits (0.80-0.89), so the 18-frame rule stays (PARKED.md).
  - The golden run is one clip at a time, so joins between movements aren't in it.
- **Tried, not adopted:** "Use the closest for the rest" for music video questions: on Vroom Vroom's 143
  questions the performer wasn't in the shot for 94, and the closest was right in 36 of the other 49 (PARKED.md).

### 1.06, Sims style's pace (11 Dec; 3D plan A; on at 0.5, the owner's choice)
- **What slows Sims style**: each move, key to key, measured on the five golden clips (8 s each) and the game's 105
  solo dance clips (top speed, size and length of every turn of 10 degrees or more between still moments, and the
  share of frames moving faster than 20 degrees a second). Medians:

  | | head speed | head move | head moving | forearm speed | forearm moving |
  |---|---|---|---|---|---|
  | The game's dances | 154 | 11.4 deg | 74% | 210, 232 | 76%, 77% |
  | Copy as it is | 103 | 13.5 deg | 77% | 319, 310 | 77%, 76% |
  | Sims style | 85 | 10.6 deg | 83% | 165, 136 | 84%, 80% |

  A move is the same size as the game's: Sims style is slower because each move is spread over the whole time to
  the next pose, so the body is almost never still. The plain copy is faster than Sims style, so a quicker Sims
  style moves nearer the dancer, not past them.
- **`CAPTURE.pace`** (scene.js; `M.easeBetween`'s new `span`): each move is made in that share of its time, the
  pose before held first, so it still arrives on its key (the beat). 1 is as before (byte-identical: the old
  formula). Golden clips, Sims style, err2 at pace 1 / 0.75 / 0.6 / 0.5: Hiplet 0.0549 / 0.0554 / 0.0568 / 0.0582,
  JumpStyle 0.0651 / 0.0661 / 0.0676 / 0.0690, You da one 0.0608 / 0.0613 / 0.0629 / 0.0644, Ghana 0.0772 / 0.0787
  / 0.0803 / 0.0815, Lindy 0.0686 / 0.0747 / 0.0793 / 0.0703 (varies run to run). Speeds and stillness at 0.75 /
  0.6 / 0.5: head 98 / 100 / 106 deg/s, moving 81% / 76% / 73%; forearms 175, 162 / 163, 166 / 158, 189.
- **Why only a fifth faster**: with the game-move blend off (`CAPTURE.match`), pace 0.5 nearly doubles the head
  (48 to 88 deg/s on Hiplet and You da one): most of a Sims-style head's speed comes from the matched game moves,
  which keep their own timing. Speeding those up too would play the game's own moves faster than the game does.
- **For the owner**: side-by-side video (You da one, Sims style as it is on the left, pace 0.5 on the right):
  `plan-a-pace-trial.webm` in the plan chat's notes folder. The owner chose it (11 Dec): 0.5 is the default.
- **Golden run with 0.5 as the default** (Sims style only; plain copying doesn't go through the pace), err2, err3,
  jitter: Hiplet 0.0582, 0.0848, 0.0551; JumpStyle 0.0690, 0.0964, 0.0769; You da one 0.0644, 0.0860, 0.0321; Ghana
  0.0815, 0.1058, 0.0627, each the same as the trial at 0.5; Lindy 0.0881, 0.1197, 0.1487 (varies run to run).
  Head 106 deg/s, moving 72%; forearms 172 and 189 deg/s, moving 68% and 69%.
- **Saved scenes and kept copies**: a scene with a Sims-style copy and two plain copies (the second kept after the
  first) made at pace 1, saved through the tracker and opened again at 0.5, comes back with every value of every
  copy as saved, and plays. Copying runs only when a copy is made, never when a scene opens.

### 0.78, the deep check in the tracker's Downloads check (10 Dec, overnight run)
- The owner agreed (10 Dec) that Studio's checker joins the tracker's Downloads check as a deep check. Running
  `cc_check`'s strict readers over every Legacy package first showed why it can't join as it is: 4,352 meshes without
  texture places, 24,722 textures kept partly in another file, 2,411 in formats the tracker never writes, and
  hundreds more the strict rules refuse. So the deep check has its own readers (`studio/cc_deep.py`) that look only
  for damage.
- Calibrated on the game until nothing was found: the channel header is 16 bytes before its flags, an animated
  texture's shared fields come once before its frames and each frame ends with 8 bytes, names in animations can be
  long, and a mesh's outlines give their triangle count before their corners. Then each kind was read to its last
  byte, still with nothing found on the game's 104,574 textures, meshes and animations (28 s for the whole install
  on 14 processes).
- Tests: good files pass, a cut-off, a wrong picture size and a triangle past its corners are found, 4,500 damaged
  resources and 300 damaged packages raise nothing but Bad; the Downloads part and the route (`action: "deep"`,
  `deep_available`, the kept answers).
- On a scratch tracker: Look inside every file found the damaged test dance and nothing in the five Legacy mods or a
  copy of a 149 MB game package (22 s the first time, under 4 s the second).
- Not done: the bar stands still while one very big file is read (the time shown still moves).

### 0.79, add from Mod The Sims (mod tools 12a; 10 Dec, overnight run)
- The owner agreed (10 Dec) that mod tools may install a Mod The Sims item the player picks, into its own "Sims 2
  Tracker downloads" folder, with the game closed, checked, recorded and with Undo.
- Built on the update route the tracker already has (download, unpack, check, install with Undo), so the only new
  writing is a new folder name: `look` and `add` actions, the deep check on each new package, and a dialog in
  Studio's File menu.
- Tests (Mod The Sims stood in for): a page read, bad addresses and file lists refused, the picked file planned into
  its folder, the clash with an older copy reported, nothing written before Install, linked to its page after, Undo
  taking it out; a damaged download refused at Install.
- Live, on a scratch tracker: Michelle's "Base Game Frame Recolours" page read (12 downloads listed), one ticked,
  downloaded, unpacked (5 packages), checked (nothing wrong; notes on long paths in the deep temp folder and two
  versions of one recolour inside the download itself) and installed in 18 s, linked for updates. Undo moved the
  five files out; Windows then asked before deleting Undo's own record folder, whose path was too long for the
  Recycle Bin in the deep temp folder (the existing behaviour: nothing is deleted without that yes).
- Not done: an in-game look at the installed item (the files are the author's own, copied unchanged).

### 0.80, what the tracker put in the game (mod tools 12f; 10 Dec, overnight run)
- One list in the File menu of everything Studio added to the neighbourhood's game (saved Sims, songs, recolours),
  from the same records and Undo routes as their own dialogs, so no new writing. Page checks open and close it and
  the Add from Mod The Sims box (which now says to open a neighbourhood first when there isn't one).
- 12b (recolours) was 0.77; 12c-12e (edited and new meshes, objects) need their in-game gates first.

### 0.81, music video loose ends (10 Dec, overnight run)
- Travel across a split shot: each part's path starts at 0, so a dancer crossing the stage in a 40-second shot
  jumped back at 24 s. The drawing now adds where the part before left each performer (chained back to the shot's
  first part, so carrying on a half-made video works), only where the part boundary isn't a cut. The turn isn't
  carried (each part sets the facing from its own clearest frame), noted in Known issues.
- The camera's lead: was the first cast member present; now the one whose found body is tallest in that shot.
- Page checks with made-up parts and shots; no full make re-run (the music video session's scratch on 8861 was left
  alone).

### 0.82, pet faces (10 Dec, overnight run)
- Found: pet heads carry 15 blend shapes (dogs; cats 8, puppies and kittens a few, e.g. `closelids`, `sad`) in
  groups `dufaceblends`, `lufaceblends`, `fufaceblends`, `wufaceblends`, `kufaceblends`, and the game's EP4 pet
  animations key them on targets of the same names (thousands of clips; the lids sit near 1 most of the time, a
  growl, howl or yawn moves the mouth). The animation reader dropped them (it kept only `faceblends`).
- Built: `read_anim` keeps them as `petmorphs` (not `morphs`, so the tracker's pet animations hash the same);
  Studio's pair maker merges them into the pet's half; `pet_face(studio=True)` adds the head's shapes
  (`pet_morphs`, piece by piece, as only the face piece of the head mesh has them; cut to the drawn points);
  s3view's express takes the pet groups. Checked on 8 pets of the scratch copy (each head's shape count matches
  its drawn points) and on praise with a large dog (13 face channels on the pet's half).
- Regression: 63 of 63 hashes identical against 0.81's code. A unit test for the piece-by-piece read.
- Found while checking: the bed cuddle, children together and pets with Sims were already in Studio's Scene
  (0.36-0.38); PARKED.md updated.

### 1.05, hot tubs, sitting on the floor, diagonal floors, the bowl, double-click (11 Dec; 3D plan part C)
- Hot tub (hottubraisedvalue): its CRES slot0-3_grip are the four corner seats, at (1.264, 1.263), (1.264, 0.263),
  (0.264, 0.263), (0.264, 1.263), all 0.911 m up, turned 135, 45, -45 and -135 degrees (each facing the middle);
  water at 0.904. The soaks (a2o-hottub-soak-loop1/2/3, -talkidle) play from the slot: Studio lifts the Sim's root
  to the slot height. Seated in u-tubtalk: root 0.577 m (seat 0.454 + the clip's 0.123), pelvis 0.67, head 1.171
  (27 cm above the water). Adult clips only in the game; teens and elders take them, children have none.
- Floor sit (a-idle-crosslegged-breathe, c- for children): hip joints 0.083 m, root (0, -0.125, 0.066), feet 0.036,
  head 0.653, as research list D 1a.
- Diagonal floors: a tile's four values are quarters (triangles to the x-1, y+1, x+1, y-1 edges). On the installed
  lots' ~2,000 half-floored tiles, the floored half meets floored neighbours across those edges (e.g. values 0 and 1
  covered: x-1 same 477, y+1 same 495; x+1 empty 509, y-1 empty 511). 714 tiles with two coverings and 2,154 half covered were drawn whole in one;
  now each quarter in its own (Pleasantview Lot 12's wood deck and white paving meet along the railing, not in steps).
- Custom content on lots (lot_planner, _LotView): Downloads packages holding an OBJD, MMAT or a floor/wall, roof or
  fence catalogue entry are indexed (CRES, SHPE, GMND, GMDC, TXMT, TXTR, LIFO names, Downloads' over the game's)
  and their catalogue GUIDs added to the lot tables; textures of Downloads' get "cob-" ids. Tried with three Mod
  The Sims downloads (an Etagere floor lamp, Honeywell's mosaic floors, sailfindragon's stone tile floor and wall;
  hashes and sources in Desktop\Claude\downloads\lot-cc-test) on a scratch copy of 113 Wright Way with two
  floors, a wallpaper and the 7 garden uplights switched to them: base code 80 things "not drawn" and the house's
  ground floor bare (grass through it); now 9 not drawn, the mosaic floor laid, the wallpaper and floor textures
  "cob-wall_faaa0045", "cob-floor_c430d337", "cob-floor_5aa9fded", and 3 of the 7 lamps drawn (the lot's 360
  hidden things are its triangle budget, as before). Custom material names carry their own group prefix
  ("##0x7fcbf1d1!floor_c430d337"): read bare.
- Lamps lit (lot.json lit=1 when the scene's light is Sunset or Night; LIT_PART): of the game's 982 "_unlit" lamp
  materials 977 have a "_lit" twin, 698 of them pointing at a picture of their own. Pleasantview lots asked with
  and without lit (those read in the 38 s allowed, up to lot 77): lots 11, 18 and 49 change (1, 2 and 6 pictures, e.g.
  lightingfloorquaint-shade-beigelit, lightingtabledesginershade-plainshadeon); nothing else on any lot changes.
  Pictures of Lot 49's quaint floor lamp by daylight and at night in the plan notes.
- Things moving (lot.json "moves"; LOT_LOOPS, LOT_DOORS): 6,671 object clips in the game; doors play o-door-open-cw
  and -ccw (25 frames, 0.84 s, keying r_door_rot), fans o-ceilingfan-spinlow-loop (44 frames), the windmill
  o-windmillloopslow (174). Each moving mesh is hung on its node, so a frame is the node's turn and shift from rest,
  sent as P D P^-1 in the scene (the lot's place P); the page poses them as bones (30 a second). A one-leaf door's
  two clips swing opposite ways on every door tried; which way is from its route spots (route_door_0_n/_s, a
  diagonal door's _nw/_se). The game keeps two records per doorway (one per side, turned to face, or two the same),
  each the whole door: the first is drawn (Pleasantview, first 50 lots: 226 moving doors). The installed
  neighbourhoods' lots have 11 grandfather clocks (kept still, bone-weighted) and no fans or windmills.
- Moving textures (_uv_anim): 172 of the game's 19,281 materials move theirs, 83 as a strip of pictures ("tile",
  e.g. lightingwallcolonial_flame_lit 4 by 1 at 10 a second, pinballmachineshark_score 4 by 20 at 15) and 89 slid
  ("transform"). A flame's mesh spans the whole strip (u and v 0 to 1), so one picture is shown at a time. 11 of
  Pleasantview's lots have one; on Lot 36's pinball machine only its score display changes between frames
  (703 pixels, nothing else).
- Foundation brick sides: already drawn since 0.88 (wall kind 23, "foundationbrick" from the catalogue scripts).
- Bowl: moved from the hand's reach onto the table's nearest slot_table_eat_ point (within 0.3 m; none at the dining
  set's between-tile places, so it stays put there).
- Double-click: a ray against the lot's ground and floor triangles (skipping cut-away storeys); 113 Wright Way patio,
  porch (ground floor), balcony (first floor) and grass each landed on their own level.
- Checks: face_regress hashes 63/63 identical; offers 63 identical, 8 changed as listed first (uses child, teen,
  adult, elder gain only u-tub* and u-floorsit).

### 1.04, children's own seat poses and pets' whole back leg (11 Dec; 3D plan part D)
- **Seat poses by age** (face3d OBJECT_POSES). The plain seat poses named the adults' clips, so a child had the
  adults' sit shrunk to their size: hips 0.41 m on a living chair and 0.44 m at a dining chair, inside a 0.49 m seat.
  Each age now has its own clip first (teens and elders then the adults', as everywhere): a child sits with
  c-idle-outdoor-chairliving/chairdining-deepbreath (hips 0.55 and 0.57 m, feet off the floor, the height Studio's
  own child uses have had since 0.36) and lies asleep on their back with c2o-bed-sleep-back-loop. The game has no
  child relax-in-bed clip and no toddler clip for any of the four, so those aren't offered. Studio's photo studio
  stage (studio_for) now lists the furniture poses for children and toddlers too (before: teens up), so the tracker's
  photo studio seats a possible child; Studio's Scene keeps its own child uses. Clips read in memory only, so no index
  version change.
- **Pets' back legs** (s3math reach with [hip, upper]): the hip swings first so the hip-to-paw line points at the
  drag, then the knee and calf bend for the distance; the paw lands exactly and keeps its turn (self-test). Before,
  only the knee and calf bent. Checked on screen with a large dog, side on.
- **Children face the table** (face3d faced_forward). The children's chair idles (c-idle-outdoor-chairdining and
  chairliving, c2o-chairdining-sitfwd-breathe-45) key a half turn on root_rot, where the adults' clips and the
  child's own putting a plate down (c2o-chairdining-putplate) key none and the getting-out clips key 0 to 180
  degrees: the game takes the root's heading as the Sim's facing and seats them along the slot. Drawn as keyed, a
  child sat facing away from the table, in Studio's child uses since 0.36/0.91 (eating from a bowl) as well. A seat
  pose facing more than three eighths of a turn backwards is now turned half round about the vertical through its
  root, its foot and free hand targets with it: a child's knees 17-23 cm in front of the hips, as an adult's.
- **The Legacy screenshots (4d, 11 Dec).** Relaxing in bed: "the left lies across with its fingertips at the
  midline, the right's fingers just above it", so each wrist is out to its own side, the right a little higher,
  as drawn (wrists 11 and 14 cm out, the right 6 cm higher); the Sim-frame reading put the wrists at the groin and
  the chest. Carrying (the two-arm cradle): the baby at about 1.05-1.22 m, on the forearms at elbow height, so
  carrying goes back to its measured place (1.09-1.28 m; hung from the belly point it was 1.23-1.36 m). The standing
  holds (bounce, nuzzle, pat) weren't shown and stay hung from root_grip, to compare in game. The game offered no
  seated hold: with a baby in arms, Sit put the baby down first.
- **The pillow fight's pillow** (face3d PAIR_OBJECTS, pair_frames' objects). The left hand's reach chain names
  the pillow's slot_accessorypillow_leftcorner_surface (C's reading). The pillow's own clip for each half
  (o2a-/o2c-pillowfight-*, the Sim's clip with "o2" and their age letter in front) keys its root still at
  (0.042, 0.004, 0), its right corner on the bone it hangs from. Of the Sim's right-side bones, only r_hand_grip
  keeps both halves' left hands within reach all through the loop (r_hand: up to 7 cm out in 2 frames of 30;
  others 6-95 cm). Hung there, each Sim's hands stay 22-27 cm apart (the pillow's corners are 25 cm apart), where
  on the Sim's own right hand they were 2-16 cm. The left wrist comes out of a backwards twist (forearm to hand
  87-177 degrees before, 25-125 after; standing 18, seated 59). face_regress: hashes 63/63 and offers 71/71
  identical, anims only the three pillow fights changed.
- **The crib** (R5). face3d.OBJECTS gains "crib" (cribcheap; object_stage gives its slot_crib_N points as its
  places: (0.3, 0.102, 0.5), turned 90 degrees, in every crib read), Studio's Add furniture lists it (scene.js
  furniture(), not the tracker's F3D_OBJECTS) with every style (OBJ_FAMILY "crib"). USES gains u-cribawake,
  u-cribsleep and u-cribcry (b2o-crib-idle/sleep/cry loops), babies only (use_pose refuses them at other ages and
  refuses a baby anything else; sim_use asks at age 5 for a baby), each lifted by CRIB_SLOT_Z = 0.5. Read on the
  game's files: the baby's hips at 0.554 m, head 0.56, lying along the crib. Checked on screen (Belladonna Cove's
  baby, from above: on the mattress, in the middle). Left: the put-in and lift-out hand-overs (a2b-crib-put /
  -get with b2a-crib-put-puttee / -gettee, R5's 2.4 cm check), and the tuck-in.
- **The pillow drawn** (owner, 11 Dec: draw it). studio_server pair_prop and /api/studio/pairprop.json: the pillow's
  meshes posed by its own clip's first moment, hung from the Sim's r_hand_grip at rest and placed in the r_hand
  bone's space, so Scene ties it to the hand as it does USE_PROPS' pieces (scene.js a.pairProp, set by playPair,
  put away by stopPlay). About 64 cm long, as the game's. Checked on screen: Mary and Jonathan each swing their own,
  held by the top corners, and both are gone when it stops. Not in the tracker's own Photo studio: with Studio on,
  Scene takes its place, and with Studio off there's no route to draw it from. The pillow's own bends (its sag
  bones) aren't played: it's drawn stiff, posed as at the clip's start.
- **Left to the end:** bed play's free hand targets miss by up to 24 cm over the relax base,
  waiting for the bed's slots (C); a grapple misses by up to 11 cm in 3% of frames.

### 1.05, furniture on its joints, bed places, older lots, the first lot (11 Dec; 3D plan part C)
- Joints: a piece's mesh with no joint list ("<piece>_chairdining_rot_gmdc"; "_tslocator_gmdc" meshes are in the
  piece's own space) hangs on the scene-graph node it's named for (face3d.object_nodes, mesh_joint, on_joint).
  Dining chairs' chairdining_rot rests 0.30 m up and bar stools' root_rot 0.554 m (R2), so every dining chair, 11
  of 17 bar stools and the Murphy bed were drawn sunk into the floor. Seat tops by a ray down at the hip point
  (slot + the clip's hip offset), every installed seat: dining chairs 0.153 / 0.194 / 0.505 (min / median / max,
  48 drawn under the floor) to 0.453 / 0.493 / 0.514 (0), matching the research on 46 of 46 within 1 cm; bar stools
  0.138 / 0.158 / 0.718 (11 under) to 0.692 / 0.712 / 0.718 (0), 17 of 17. Sofas (48), loveseats (21) and
  living chairs (32) are all object-space meshes and unchanged (seat tops 0.42-0.53; sofaClub 0.518-0.522 against
  the research's 0.515-0.517). Downloads furniture goes through the same object_stage, so it follows the rule.
- The furniture index read 300 bytes of each scene graph for its name, and a graph lists 4 bytes per block first:
  every double bed (127 blocks), the baby carrier and 92 more were missed (8,204 named before, 8,298 after; 3
  cut-off names such as "sto" gone; no other entry lost or moved). OBJECTS_FORMAT 3 reads it again once. Downloads'
  furniture list had the same 300-byte cut ("a bed's only scene graph is its thumbnail's").
- Bed places for part D: object_stage gives "lie" (slot, the route it's got into from, its side and whether the
  clip is mirrored: research R4) and "points" (every slot, route, grip and surface node, placed through its
  parents; fire effect spots left out). A bed's "slots" stay the measured ones until D lays Sims at "lie".
  The pillow fight's object bone 3794347146 is accessorypillow's slot_accessorypillow_leftcorner_surface
  ((-0.218, 0.035, 0) from the pillow's root, under topleftcorner_rot); the Murphy bed's unresolved 008db46f and
  4980d3e2 are its slot_1_bed and slot_0_bed.
- object_stage over every piece of every kind (462): 179 identical, 181 gain only "points", 49 dining chairs and
  the Murphy bed lifted, 37 double and 21 single beds gain "lie", 7 pieces with a mesh on a joint (fireplaces, a
  bookcase, a living chair) move that part onto it, and 8 that raised an error (a mesh with fewer texture points
  than corners, which the lots already skipped) now draw 6 and give "can't read" for 2.
- Older lot records: object records of block version 15 and 16 (base-game lots) give each mesh name its own
  material list, where version 17 has one list after a number of its own. 3,330 of 3,335 unread records with a
  model now read (the 5 left are "null" routing helpers); nameless records and effect, step-over and conversation
  helpers no longer count as custom things (E001 Lot 10's "not drawn" 36 to 5).
- First lot: the ground textures, floors, roofs, fences and wall patterns were each read once per run, and the game
  folder walked three times (lot_ground_textures 2.8 s, floor_materials 1.5, the catalogue 1.0). Now one walk and a
  saved copy (studio_lot_tables.json beside the furniture index, made again when a file's size or time changes).
  With E001 Lot 10's 301 things: first lot 7.0 s before, 2.9 s after; later lots 1.9-2.3 s both. Also a shape
  index by name (each piece looked through 9,800 names) and labels worked out once per model.
- Checks: face_regress hashes 63/63, offers 71/71, anims 1,806/1,806 identical (expected none); 8,298 scene graphs
  whole and 12,000 damaged copies through object_nodes, object_places and object_slots, no error, none over 2 s.

### 1.04, legs before arms and babies hung from the carrier (11 Dec; 3D plan part D, first steps)
- **Legs posed before the arms** (face3d `_limb_order`). A hand resting on the Sim's own leg reached for the leg as
  keyed, before the leg was bent to its own target: the crossed-legs uses' hands missed their thighs by 6-10 cm (the
  thigh as keyed sat up to 21 cm below where the leg ends up). No foot's target hangs on an arm, so the legs now go
  first. Hand to its leg target as finally drawn, before and after: praising a pet 9-16 cm to 0; the teen girl's
  Relaxed 7.3 cm to 0; crossed legs on a sofa and at the table 6-10 cm to 0.
- **Regression (anims, 1192f5e against this).** Faces and babies' faces identical; the children's whole-body views
  change (their poses). 26 animation outputs change, all with a hand on a leg: the crossed-legs uses, the teen
  girl's Relaxed and Breathe, praising each kind of pet, sofa cuddles and apologising (adults' and children's).
  Offered lists: elders gain the knee rub (its hand now reaches the thigh; it missed by 32 mm); nothing lost.
- **Babies in arms hung from the carrier** (studio `_hung_baby`, `BABY_HUNG`; R5). The game's containment slots hang
  a baby from one of the Sim's bones, and the baby's half keys its root as a small offset in that bone's frame:
  the carrying idle from `bellytarget_surface` ("carry-belly"), the standing holds (bounce, nuzzle, pat) from
  `root_grip` ("carry-root"); the research's crib hand-over lands within 2.4 cm this way. Before, BABY_PLACE moved
  each by a fixed amount found by trying. Now, for an adult carrier: carrying, the baby across the front of the chest
  at 1.23-1.36 m (was 1.09-1.28 m); the holds, upright with its head over the left shoulder, 1.18-1.63 m (was
  1.03-1.48 m), as the research measured the game's (pelvis 1.44 m, head 1.60 m). The hands hold the baby
  exactly either way. Bounce in the air keeps its BABY_PLACE (no slot named). Regression: only the four holds change
  (the baby moves up to 28 cm). Checked by drawing both skeletons side and front; a Legacy screenshot of a standing
  hold is asked for.
- **Relaxing in bed and lounging, against the Legacy game** (4d screenshots, 11 Dec). The relax hands' offsets are
  in the belly point's own frame, as the code already took them: the wrists sit level with the belly point, 11 and
  14 cm either side, so the fingers meet across the tummy, as the game shows (side and front). Taken in the Sim's
  frame instead, one wrist would be at the groin and the other on the chest. Lounging on a sofa: the head on one hand,
  the other hand on the hip, as R4 read it and as drawn.
- **Already settled by part 1:** the puppy and kitten put-down; the lounge, bed, nap, sleeping and fireplace hands
  land on their targets; the remote's left hand is on the clip's own keys at the moment drawn, as the clip says (its
  hip weight is 0 from 0.5 s to 1.7 s, while it uses the remote). The children drawn as adults through `sim_face`
  was the regression tool's own mistake, fixed in 0.72c.

### 1.04, changing animations and couple portraits as the game does (11 Dec; 3D plan Part 2)
- **Loops and one-offs (2d, R6, 4a).** face3d.clip_loops: a clip loops when the game names it so ("-loop", a
  breathing idle, a dance); the frames carry "loop". A one-off holds its last frame (in game: held 0.75-1.0 s, then
  the next move eased in over 0.15-0.35 s). The tracker's Whole body gains Play again for one-offs.
- **The fade (2a-2c, R1).** The frames carry "parents" (each bone's nearest drawn parent), and the pages blend each
  bone's turn and place relative to it over 233 ms (half a clip under 467 ms), straight-line weight: F3D_FADE in
  index.html, S3.fadePose in s3math.js, the same sums, each with its own tests (an arm keeps its length half way).
  Used by the tracker's Whole body (animation to animation; a still Body pose has no bones, so None cuts back), its
  Photo studio (play from the posed Sims, Stop back to them) and Studio's two-Sim moves, game moves and Stop. Not
  done: a bone the new clip doesn't key staying on the old clip (our frames carry every bone).
- **Couple portraits (2e, R8, 4a).** COUPLE_GAP 0.7: the second Sim on the first one's left, both facing the same
  way, halves as made; couple_contacts finds the partner on that mark. Measured on the six poses, adult pair (hand
  nearest the partner's body, hips apart): one spot as the tracker had them 11-53 cm and B on A's right in all six;
  Studio's mirror 7-19 cm; the game's marks 8-15 cm, hips 0.32-0.48 m (in game 0.35-0.40), B on A's left in all six.
  Studio's mirror gone; a scene saved with a couple on one spot opens with each Sim moved to where it was drawn.
  Two elders get no couple pose (in game: Pictest and the Goodies).
- **Regression (1f against Part 2).** Faces and babies' faces identical; the whole-body hashes that changed carry the
  offered Body poses (1f) and the pets' new frame fields. Offered lists identical. Animations: 115 outputs and the
  pairs gain "loop" and "parents" with nothing moved; the teen-with-adult couple poses move the hand on the partner
  2-54 mm (to where the partner stands on the game's mark, as drawn); same-age couple poses don't change.
- **2f.** s3view.js's skinning comment brought up to date.

### 1.04, pair clips stretched as the game does, and the animation writer (11 Dec; 3D plan Parts 1f and 1g)
- **Pair clips (1f, R12).** The second Sim's half is time-stretched to the first's length (key times by f, slopes
  by 1/f, reach and morph keys too) instead of both being cut to the shorter one. Hand to its target, every pair:
  none worse; the big hug 8.2 cm at most (0.6% of frames over 5 cm) to 0. With the second Sim leading instead the
  numbers are the same to 0.1 cm, so the first leads (which half the game takes isn't in the decompile). The
  Create-a-Sim idle moment (_stance_moment) refuses only hands held on another Sim or an object, as anim_plays.
  Offered Body poses gain, losing none: the personality idles (active, mean, nice, serious, shy, sloppy) for adults
  and elders, four for teen boys, shy for children. The teen girl's Relaxed is now her own clip at its middle, hands
  on her hip and thigh (within 1.2 cm; up to 34 cm from before, where the arm hung free). Every other change: pair
  frame counts (the stretch) and Studio uses with nothing moved. To be looked at on screen with Part 2's
  screenshots.
- **The writer (1g).** dbpf_write.animation keeps real curve slopes (its own, or worked out from the keys either
  side; 0x12 with in and out slopes where they differ) and writes the made-at size as 1.0; cc_check refuses a
  slope steeper than the keys either side and a made-at size outside 0.5-2.0. Round trip tested through face3d's
  reader. Not yet loaded in game: nothing saves an animation until part 4b has.

### 1.04, hands as the game reaches them, and elders as the game has them (11 Dec; 3D plan Parts 1d and 1e)
- **Reach (1d, R4/R7/R13).** The clips' reach chains are read (per chain 0x46 bytes, then 0x2B per target: kind 0
  free, 1 on the Sim's own bone, 2 on the other Sim or an object; bone, channel, turn and offset channel by
  CRC-32/MPEG-2), and the plain "handcontrol0" weight. Each hand goes to its targets blended by their weights (held
  0-1, place and turn), the plain weight blends the reached arm with the arm's own keys (all 2,306 clips where it
  lets go key the arm: checked), and the forearm's twist bone takes 0.75 of the hand's twist. A target the clip keys
  only the turn of sits on its bone (the skeleton's resting l_handcontrol1 is a metre out: sofa cuddles had reached
  a metre off). Several targets on one channel: the first (when the game moves on is a research question).
- **Pairs.** pair_frames puts a hand on the bone of the other Sim the chain names (PAIR_HOLD gone; PAIR_ATTACH kept
  for the pillow, an object's bone), unless that leaves it out of reach in more than one frame in ten (Sims not yet
  placed as the game places them; part D). Studio's three workarounds for the old 0.5 switch (_with_first_targets,
  _arms_by_second, _unused_first_targets) are gone.
- **Measured** (hand to its blended target, held frames, 1c code against 1d): no pair worse; puppy and kitten put
  down 19-20 cm to 0 at most, pick up 2-5 cm to 0; hug, kiss, peck, romantic and leap hugs, slow dances, holding
  hands, bed spoon, make out (old medians 2-86 cm) to 0; sofa cuddles 175 and 184 cm at most to 0 and 0.5 cm; bed
  kiss and bed make out to 0. Still off (all better than before): kid bed play (24 cm at most), the pillow fights
  (21 and 14 cm), a grapple (23 cm, 2% of frames), a big hug (8 cm, 0.6%). Relaxing in bed now rests both hands
  12-15 cm either side of the tummy point (the arms stood out to the sides).
- **Elders (1e, R3, checked in game on 11 Dec).** No stoop added to an adult's clip (stooped_anim and
  e-idle-bentspine-fk gone): elders' borrowed poses move up to 13 cm at the head (the upper back 20 degrees). The
  game's elder idles offered to elders: an elbow, a hand, a stiff neck (the knee rub misses its thigh by 32 mm).
- **What's offered.** anim_plays checks every frame, and only refuses a hand held on another Sim or an object (one
  on the Sim's own body is drawn): "Cry" offered to teens, adults and elders; a teen girl's Breathe is now her own
  clip (it fell back to the adults' before). Nothing lost in any of the 71 offered lists.
- **Regression (anims, 1c against 1d+1e).** Changed: 663 outputs, nearly all only the forearm twist bones (l_wrist
  in 229, r_wrist in 249: turned up to 66 degrees, nothing moved more than 0.1 mm); 40 move more than 5 mm: the bed
  relax hands (up to 1.03 m, the fix), the elders' borrowed poses (10-13 cm), the child's Neat (19 cm, a hand partly
  on its second target at the held moment, now blended) and the teen yawn (11.5 mm). 40 new outputs (the elder
  idles at every age; none offered under elders).

### 1.04, the game's key times and curves (11 Dec; 3D plan Parts 0 and 1a-1c)
- **Measuring first (Part 0).** `tools/face_regress.py` gains `anims` (1,766 outputs: every offered animation, body,
  couple and furniture pose, Studio's uses, every 8th move, the dance library, pairs, kid and pet pairs, face
  animations, expressions, pet expressions and four pets' animations, for every age and both sexes; hashes plus every
  5th frame thinned, so `compare` sizes a change in mm and degrees; 3 minutes on 8 workers) and `offers` (every list
  a player is offered, per age and sex, two-Sim interactions and Studio's pairs included; `compare` names what was
  gained or lost). `tools/playback_check.py` works out the research's R16 values from the game's own clips.
- **1a key times.** Evenly spaced keys at the game's own times (key i at round(i x 33.333332 + 0.16666667) in more
  than float32 precision: 0, 33, 67, 100, 133 ms), not spread over the channel's own length field, which the game
  never reads. A clip's clock stops at its header length (5,318 clips key past it).
- **1b curves.** Timed keys keep their stored slopes (kind 1 one slope both ways; kind 2 in and out; the float kinds
  0x11 and 0x12) and are drawn as the game's Hermite curve (`Keys`, `_key_at`). Helpers that size or shift a clip by
  one amount keep the slopes (`keys_mapped`: scaled_pair_anim, the hips' height and hands' reach in scaled_anim,
  stooped_anim, `_shifted`, `_lifted`, `_held_targets`); those that change values another way sample the curve at
  the game's times (`keys_resampled`: a hand's height in scaled_anim and `_held_targets`). `facepose` reads its keys
  with the shared decoder, so a time's top bit is the value's lowest bit, as everywhere else.
- **1c one frame count.** `anim_frame_count` (round half up, as the page) in `anim_frames`, `anim_plays`,
  `morph_frames` and `face_anim`. Checking every frame in `anim_plays` (0.3 s more for an adult's list) dropped the
  hand kiss: at 4.2 s its kisser's left hand hands over to a target 85 cm away at a weight of exactly 0.5, which
  today's switch at 0.5 can't reach. So the 40-moment check stays until hands blend by weight (1d).
- **Checks.** `playback_check.py`: 22 of 22 within 0.00001 (20 rows, the hula recheck, and the clock stopping at the
  header: a2o-sloppy-trashsalvage-start holds 181.50 past 3,250 ms, not its last key's 156.54). Slopes read over all
  25,043 clips: median ratio to the neighbours' central difference 0.999 (as the research), 60.3% within 2% on the
  adults' dances (the research: 73-80% on 49 of them), 47.2% over every clip. Unit tests on made-up keys (the game's
  times, every slope slot, the curve, the clock, the helpers).
- **Regression (anims, 1,702 outputs before the pets were added).** Changed: animations 103 of 160 (median 84 mm),
  every dance clip, moves 112 of 142, pairs 58 of 58, kid pairs 37 of 52, pet pairs 37 of 38, uses 88 of 112, the
  Create-a-Sim idles held mid-clip (34 of 250 body poses, median 7 mm), face animations 12 of 26, still expressions
  8 of 18 (largest 0.063: the embarrassed smile's nose, 1.0 to 1.063, the curve's own overshoot), pet faces 23 of 34.
  Unchanged: Standing, the photo, couple and furniture poses (216 of 250 body poses; 144 of 144 couple poses), and the
  quick set's faces and babies (63 hashes: only the pets' breathe and the expressions changed). Offered lists
  identical, hand kiss included. Feet: one pair (a teen and an elder fighting) dips 4 mm below the floor.
- **Large moves explained.** The biggest (up to 1.06 m on one frame, a rave move) are the old reader landing a frame
  half-way through a stored jump of nearly 360 degrees (r_upperarm x from 100.85 to -250.15 between two keys 33 ms
  apart); with the game's times the frames land on the keys.
- Left: how the game blends between two keys that jump by nearly a whole turn (listed for the research chat); clips moving
  more than 2 cm are looked at on screen with 1d, when hands blend.

### 3D plan B: faces and photo Sims (10-11 Dec)
Session B of the 3D plan (worktree `Sims2Tracker-planB`, branch `plan-b-faces`). Each item lists its numbers before
and after.

**Create-a-Sim's view (R10).**
- Distances from `babies_pets_faces.json` (R10_CAS_zoom), each age's [opening, nearest, farthest]: adult and elder
  0.669 / 0.525 / 0.795 m, teen 0.676 / 0.531 / 0.794, child 0.555 / 0.506 / 0.753, toddler 0.462 / 0.392 / 0.592.
  The wheel moves the camera along its line between the nearest and farthest, dropping by the zoom direction's slope
  (adult 0.249 m a metre, toddler rising 0.035).
- Lens, measured in the page on a 1.006-wide canvas: 54.0 degrees across and 53.7 down (was 32 degrees down, so 32
  across on that canvas: a square or tall window showed far less than the game). The wheel test: 20 steps in stop at
  0.525 m, 40 out at 0.795 m, the lens 54.0 degrees throughout.
- Heights above the head joint, from the head joints measured in Studio's standing pose (adult 1.6743 m, teen 1.5804,
  child 1.1331, toddler 0.585) and the game's camera bones: adult 0.026 and child 0.037 as before; **teen 0.067 →
  0.010** (it was 5.7 cm above the game's camera). The toddler's bone (0.351 m, tilted 2 degrees up) is below a
  toddler's head joint, so it isn't in the same frame as the others; the toddler view is aimed 0.02 m above the head
  joint, level, until a Legacy screenshot settles it (on the list for Part 4b).
- Kept with the scene (`camera.cas`: the age and distance, checked by `_cas_camera`); a scene saved without it is
  unchanged byte for byte. Checked by reloading the Studio window: the toddler view came back at 0.462 m and 54
  degrees.

**Smaller fixes.**
- Hair colour changed while editing a photo Sim: the chosen style is looked up in the new colour
  (`/api/studio/photo/haircolours.json`, `hair_colours`: the same name but for the colour, in the same file).
- No hat as hair in the game: with no hairstyle chosen, `savedsim.pick_hair` took the premade's own hair, and where
  that was left out of the hair list the alphabetically first style, `amhairbigfoot` for men. On the Ultimate
  Collection's 133 premades, 13 wear a hat, cap or beret (6 of 28 adult and elder men, 4 of 33 boys, 2 of 42 women,
  1 of 30 girls) and 8 more a style the list leaves out (semi-bald, or a part the index can't name). Now it takes
  the style Studio draws them in (the hairstyle plan with seed 1, as `photo_face` draws a photo Sim).
- Babies lists photo Sims (teens and older) in both parent menus. With one chosen, the card shows both parents and
  Open in Scene, which adds them and a possible child through Scene's own route (`/api/studio/kids/<a>/p<id>.json`).
  Scene's `addPhoto` now asks again when a photo Sim isn't in the list it read earlier (found by the new page check:
  a photo Sim made after Scene opened was refused as "not there any more"). The page check for Babies' own Open in
  Scene ran after the results were sent, so it was never counted; it now runs before (it passes).

**The portrait pose test (R9).** `StudioBench.portraitPoses` draws each saved Sim in Scene in Standing and the eight
photo poses (the game's `a-uipose` clips), through the portrait camera (3.3868 m, 8.5 degrees top to bottom, level
with the middle of the face plus 5 mm, the camera left where Standing put it), 256 x 256, and lays the outline on the
saved portrait's own cut-out (its ALFA segment) at the best shift within 10 px, with the median colour gap where both
are solid. 40 Veronaville Sims (27 adults, 5 elders, 4 children, 3 teens, 1 toddler); 37 have photo poses in Scene
(two boys and the toddler don't: below).

| Pose | Outline overlap, mean | Colour gap, median | Best on outline | Best on colour |
|---|---|---|---|---|
| Standing | 0.837 | 20.1 | 3 | 3 |
| Photo pose 1 | 0.836 | 20.0 | 4 | 5 |
| Photo pose 2 | 0.837 | 22.7 | 4 | 3 |
| Photo pose 3 | 0.834 | 21.0 | 1 | 1 |
| Photo pose 4 | 0.817 | 25.0 | 7 | 7 |
| Photo pose 5 | 0.827 | 24.0 | 1 | 0 |
| **Photo pose 6** | **0.874** | **14.7** | **17** | **15** |
| Photo pose 7 | 0.824 | 19.7 | 1 | 4 |
| Photo pose 8 | 0.830 | 23.7 | 2 | 2 |

- Both measures pick pose 6 for 15 Sims (chance would be about 4). Where they agree on another pose, it varies by
  Sim (1, 2, 4 and 7), with no link to aspiration or sex. So the game picks per Sim, most often pose 6; what decides
  the rest isn't in the files (R9 found no code naming the poses). Mirrored pictures are worse for 34 of 40, so the
  portraits aren't stored mirrored.
- H2's shifts, the same 37 Sims: Standing overlap 0.837 with 26 of 37 best within 6 px (mean |dx| 4.5 px, |dy| 0.9);
  Photo pose 6 0.874, 28 of 37 (3.8, 1.4); each Sim's best pose 0.899, 29 of 37 (2.9, 3.0). The children's best
  shifts reach 10 px down and across: their camera height isn't the adults' (on the list).
- Used for Scene's new View, Game portrait: the portrait camera aimed at the face's middle from the head joint (4.4 cm
  in front, 6.0 cm up, as on an adult's bind pose; the face mesh itself isn't where Scene's skeleton draws a teen's or
  a stooped elder's face: teen 3.9 cm up, elder 8.9 cm behind). Checked by eye on Renee Andrews in Photo pose 6
  against her saved portrait.
- Not changed: the tracker's own 3D faces (index.html) keep their five head poses, and children's poses aren't
  framed yet.

**The photo fit's four tries (F4 and the identity margin).** Ten tuning portraits (a1-a10), no likeness search
(3 rounds, so each run is exact and repeatable), judged by SFace and FaceNet. Better needs both judges' means up
0.01 and 7 of 10 portraits not worse; no worse means neither mean falls more than 0.005. The identity margin is the
Sim's likeness to their own photo minus its mean likeness to the other photos of the same sex.

| Run | SFace | FaceNet | Margin SFace / FaceNet | Against today |
|---|---|---|---|---|
| Today's face (carried, gain 1) | 0.154 | 0.128 | +0.055 / +0.069 | |
| Mouth and chin trusted less when smiling, half (`smile: 0.5`) | 0.155 | 0.117 | +0.055 / +0.055 | worse (FaceNet −0.011) |
| Mouth and chin trusted less when smiling, full (`smile: 1`) | 0.152 | 0.135 | +0.052 / +0.067 | no worse, not better |
| Distances in eye spans (`eyeSpan`, own average) | 0.157 | 0.120 | +0.058 / +0.059 | worse (FaceNet −0.009) |
| Sims style, gain 1.5 on everything (the tick box) | 0.169 | 0.149 | +0.074 / +0.087 | |
| Sims style, top 2 / 3 / 4 features at 2 spreads | 0.128 / 0.137 / 0.132 | 0.083 / 0.091 / 0.103 | +0.021-0.030 / +0.031-0.047 | worse than gain 1.5 by 0.03-0.04 and 0.05-0.07 |
| Eye spans with Sims style 1.5 | 0.168 | 0.138 | +0.072 / +0.080 | worse than gain 1.5 (FaceNet −0.011) |

- **Eye spans** (`PH.eyeSpan`, bench `eyeSpan`): the photo's points are laid on the head by every point, then
  sized so the outer eye corners match (point 33 has no head vertex, so the span is measured from the full point
  sets). It needs its own average person, made the way `photo_average_moves.json` was (the 24 tuning portraits with
  a face, the expression's moves taken off); the same script rebuilds the shipped average exactly (difference 0.0),
  and the eye-span average differs from it by 59% (men) and 84% (women) of its size, because a Sim's eyes span more
  of the face. Not adopted: FaceNet falls on both faces.
- **The reader's bias per measure:** not built. `reader_bias_portraits.json` is the same MediaPipe reader on eight
  men from the same Pexels portrait sets. The distinct face (0.67) already takes off the average person's moves read
  by that reader on 24 such portraits (10 men, 14 women), which is the human average plus the reader's bias, per head
  point rather than per measure. Taking the eight-man bias off as well would take it off twice.
- **Smiling:** the expression's own moves already come off before the fit (B1), so trusting the mouth less on top of
  that changes little either way. Not adopted.
- **A few features at about 2 spreads:** loses clearly to gain 1.5 on both judges and the margin, as it lost to
  carried in the owner's round 2 (10 to 14, line-ups at chance). Gain 1.5 stays the Sims-style face.
- Kept as measuring options (off): `eyeSpan`, `avgOverride` (an average person given by the bench).

**The old face model: left as it is, with its reason.** The plan was to move `FaceModel.basis` to `GameFaces` where
M1 passes (GameFaces: 0.027-0.040 mm from the game's stored faces, 1,544 of 1,714 Sims). The tracker's made faces
already use GameFaces wherever a Sim has no stored shapes (0.64, `_shape`'s "game" route), and stored shapes come
first, so FaceModel is drawn only on an install where GameFaces can't be built. What's left on it is the look-alike
score (`Lookalikes`, outside B's part), which uses FaceModel's columns only as a distance between two fitted faces.
Moving it would re-rank every look-alike pair in every neighbourhood, and nothing measures whether the new ranking is
better (no right answers exist for "looks alike"). So it stays, and the move goes to the open list with that reason.

**Short grey crops found (`HAIR_GREY`, adopted).** D1 left very short grey crops scoring near zero against every
style. Reading the segmenter on four Strangetown elders showed why: above the forehead it calls short grey hair
"other" (class 5) or even clothes (class 4), and only a ponytail gets class 1. Now a cell above the head picture's
point 10, between the face's sides (widened 10%), counts as hair when the segmenter calls it clothes or other and its
3 x 3 colour is grey (brightest channel 90 or more, saturation under 0.16). Face skin (class 3) is left out: on a
first try that included it, a brown crop's shading read grey and his own style dropped from 4th to 7th.

| The hairstyle exam (24 Strangetown Sims, `hair-b-base` against `hair-b-grey2`) | Before | After |
|---|---|---|
| Own style first / in the top five / median place (17 findable) | 10 / 16 / 1 | 10 / 16 / 1 |
| amhairchoppypeak_grey, overlap with the best style | 0.002 (first only by a tie at nothing) | 0.709 (his own) |
| casie_amhairclosecrop_grey (not in the list), best style | ponytail, 0.005 | short combed, 0.629 |
| afhairfrenchbraid_grey, own place | 13th | 11th |
| casie_afhairfeather_grey, best style | rosettes, 0.065 | flowers, 0.673 |
| Any Sim's own style placed lower | | none |

- On the 34 real portraits no top-three pick changed (two scores moved by under 0.01). The bald man (b3) stays at
  almost no hair. A white hat band (a cowboy hat, not in the list) now counts as hair, as a hat would on a photo if
  it's grey.

**The hair-shape blind round, ready for the owner** (`Desktop\Claude\likeness-test-hairshape`, README.txt inside).
Each of the 34 portraits with a face (24 tuning, 10 held out) went through the photo dialog with Find the closest
hairstyle pressed, once as today (`hr-near-*`) and once with D3's shape on (`hr-made-*`); both runs picked the same
style every time. The made shape was kept (its outline came closer to the photo's hair) for 29; for a2, b3 (bald),
b5, b10 and b23 it wasn't, so they have no pair. Each Sim is drawn whole-head, front on, through `drawHead`'s new
`frame` and `rise` (0.6 and 0.15; the defaults leave every other drawing as it was). 29 pairs, each asked twice
with the sides shuffled, about 10 minutes. The page was opened once to check it (no answers given). The answers
decide `PHOTO_HAIR_SHAPE`.

### 1.03, review fixes (10 Dec)
- A read-only review (another agent, given the code and no conclusions) of 0.89-1.02's dance, couple, beat and
  carry code: five findings, all confirmed, plus two edge cases; all fixed.
  - `pairMoves` key thinning compared with the previous raw key: A [0,4,8,12,16] with B [0,2,6,10,14,16] left [0,16].
    Now against the last kept (page check: [0,4,8,11] from [0,4,8,11] and [0,2,6,10,11]).
  - Cost: `ownBest` cached per person and move (`pairing.own`); `copyTogether` async, a pause between each make and
    pair, `job.off` checked (music video Stop).
  - `turnCarry`'s ease ran across a cut inside the part: now ends at its first cut (page check).
  - `travelCarry` left out parts without x (travel rejected): the Sim went back to their place mid-shot. Now such a
    part is carried as staying put (page check: [800, 0]).
  - `onBeat`'s comment: reach a third of a beat against marks every half beat snaps every key inside the beats;
    behaviour kept (measured in 0.89), comment made true.
  - `gameMoves` with no clips (partner dances only, and those off) skips the move rather than throwing; partner
    halves paired case-blind.
- Hiplet pair again (forced closeness, as for 1.00): 7 of 27 moves shared (couples rave head bob 4, backbend 2, drop
  move 1); err2 0.0547 / 0.0534 and 0.0979 / 0.0972 apart / together. you da one: 0 of 21 this run (1 of 24 before;
  its tracking varies).
- Left: an empty library from a passing read failure is kept until the tracker restarts (as other Studio caches).

### 1.02, facing carried across a split shot (10 Dec)
- `turnCarry(P, getPart)` (musicvideo.js, used when drawing beside `travelCarry`): at a part boundary that isn't a cut,
  the gap between the part before's last turn as drawn (its own carry included, worked out once per part) and this
  part's first, wrapped to the short way round, is added in full at the start and less each frame to none after
  `TURN_EASE` 1.5 s (23 frames at 15 a second); a gap under 1 milliradian is left. Not across a cut, nor for
  someone absent from the part before. Page checks: carried and eased, cut, absent.
- Checked on the page checks only: no long-shot song was made again.

### 1.01, every clip at the size it was made for (10 Dec)
- Found looking at teens' own baby clips: `t2b-`/`b2t-soc-playwithbaby-standing-*` are the full-body ones (44
  bones, like the adults'); the plain `t2b-` ones are upper-body layers (33 bones), as the adults' `-sit` ones.
- Header float 8 (f9[7]) over all 25,043 clips: 1.0 or 0.94 only. 0.94 on t- 193 of 203, t2t- 238 of 242, t2o- 334
  of 335, a- 112 of 3,196, a2o- 501 of 3,590, a2a- 84 of 1,737, a2c- 15, a2p- 8, o2a- 2. Every c-, p-, b-, pet and
  object clip 1.0.
- Every teen clip is named for "auskel" (113 of 117 sampled with their hips at about 0.95 m, the teen's height), so
  anim_scale gave them 0.94 again. `read_anim` now keeps the value ("ref") and `anim_scale` divides by it.
- Knees (the straighter of the two at the clip's stance moment, degrees, median): teens' own idles 132.8 before,
  158.0 after (28; under 150: 28 before, 9 after); adults on teen-made clips 133.3 before, 158.6 after (17; under
  150: 17, 4); every other adult clip 157.6 both (367; 121 under 150 both).
- face_regress (scratch saves): hashes 63, the 9 changed are the three couples' children in the whole-body view,
  and of those only the teen stage (toddler, child, adult, elder, baby, parents, poses and portraits identical).
  Every Sim: 573 keys changed, all teens' whole body, face on the body and hair (191 teens); no plain face, adult,
  elder, child, toddler, baby or pet. (The two Unsavory Charlatans' unreadable-file entries are listed both runs.)
- Offered lists (two teens, two adults, two elders, drawn at their own age): animations, poses, pairs, couple poses
  and object poses identical. Poses drawn differently: teen girl 10 of 22, teen boy 7 of 18; adults and elders 0.
  (The scratch offers script passed no age, so it drew teens as adults; fixed for this run.)
- Studio: the uses' only teen-made clip is warming hands at the fireplace; 15 of the moves (the shy dance, two
  aspiration reactions, dance practice) and the five pets' praise loops.
- Teens' own bounce in the air: against the adults' at 0.94, the carrier differs by 2.2-3.2 cm (head, chest,
  shoulders) and 6.5 cm at the hips, the baby's half by 4.4 cm. Its arms follow only their targets, so the hands
  can't be met against the baby to place it (0.64-0.74 m off with the targets left out): not used.
### 1.00, two people dancing as a couple (10 Dec)
- `copyTogether(list)` (music video parts, Scene's copy of several people, captureBench `opts.pair`): each made with
  motionFrom, which keeps its matching inputs on the motion (`pairing`: lib, base, before, keys; not enumerable, so
  never saved); pairs that are close (`apartOf`: median hip distance in torso lengths over frames both are seen, at
  least a third; `MATCH.near` 2.5) and share moves (`pairMoves`) are made again with `pts.pairPlan`, most shared
  first, each person in one pair at most.
- `pairMoves`: keys merged from both (3 frames apart at least, cuts kept); duos = A's partner clip with B's other half
  (`-sima-`/`-simb-` swapped, same length; mirrored with mirrored); per move, every duo, stretch and start, distance
  the mean of the two halves' `moveDist`, carrying on free and changing `MATCH.change`; shared where under
  `MATCH.poor` and within `MATCH.pair` 0.02 of the mean of each person's own best. `gameMoves(..., plan)` uses the
  plan's keys and its clip for shared moves (marked `pair`, counted as `paired`).
- Library: `PAIR_DANCES` now `couplesdance-rave-(beg|med|dif)-sim[ab]-<move>` (not join, start, accept, reject) and
  slow and close dance `loop<n>`: 40 for an adult (28 + 12); before, the rave's level in the name hid all 28.
- Measured (8 s, Sims style, apart / together; err2 for each person; shared moves; apart in torso lengths):
  - Hiplet (30 s): 0.0525 / 0.0542, 0.0978 / 0.0981; 5 of 21 (couples rave easy head bob 3); 2.72 apart, so shared
    only with the closeness check loosened (the bench's forced run).
  - you da one (5 s): 0.0502 / 0.0465, 0.0466 / 0.0460; 1 of 24 (drop move); 2.28 apart.
  - Lindy (5 s): pairMoves on its couple's copies, 0-1 of 20-24 moves shared (11-12 with no closeness-to-own limit);
    the tracking found 5 or 6 people and a different second dancer from run to run, so whole-copy numbers vary.
- Bug found by the bench and fixed before release: a person's points are a list with fields; remaking a couple copied
  them as a plain object.
- Normal copying unchanged: Hiplet golden err2 0.0461, err3 0.0675, jitter 0.0419.

### 0.99, body points for fat and pregnant Sims (10 Dec)
- The adult skeleton's twins, against the plain point on the same bone (m): belly fat +0.029 forward, pregnant
  +0.080; left and right hip fat 0.029 out and 0.039 back. Teens' the same (on the stretched skeleton).
- The game: `FUN_007ad9e0` sets the Sim's body weights `_fat` = flags & 1 and `_pregnant` = 1 / 0.5 / 0 (bit 2,
  bit 4, neither), the same values it gives the fattop/fatbot and pregtop/pregbot shapes.
- Furniture poses binding a hand to those points (adult woman's clips): u-relax, u-bedtv, u-bedmusic, u-bedlaugh
  (both hands on the belly), u-lounge (left on the hip; the right on the head), u-remote (left on the hip, but its
  arm isn't held there at the pose's moment, so it doesn't move).
- Measured on the posed skeleton (adult woman and man, teen girl, elder man): the hands move 0.029 (fat), 0.040
  (pregnant, middle stage), 0.080 (late), lounging 0.049 (fat); the hand stays the same distance from its point as
  a plain Sim's (0.126-0.151 belly, 0.299-0.319 hip, the clip's own offset). Plain Sims' poses: the skeleton is the
  same object, so identical.
- face3d.py unchanged.

### 0.98, more with puppies and kittens; baby clips tried (10 Dec)
- New pet pairs (puppy and kitten): `soc-givelove-start` / `-stop` with the pet's `-start-onfloor` /
  `-stop-onfloor`, `soc-givelove-looppet`, `soc-playwith-loopshake`.
- Picking up: the pet's half lifts itself (root 0.12 m to 1.36 m), so it isn't hung. Facing the Sim, hands' meeting
  error by distance (kitten / puppy, m): 0.6 0.111 / 0.120; 0.65 0.073 / 0.078; 0.7 0.060 / 0.051; 0.75 0.082 /
  0.071; 0.8 0.120 / 0.113. Adopted 0.7, the cat's. At 0.7 the pick-up's last pose puts the kitten's root within
  about 5 cm of where the palm hold has it. Putting down: 0.32-0.35 at every distance (its hands let go rather than
  meet), so the pick-up's 0.7, since its first and last poses are the pick-up's last and first.
- Held hands after the arm solve (adult woman): stroke, shake and pick up 0.000 m; put down right hand up to 0.089
  (kitten) and 0.072 (puppy), the arm at full stretch.
- Babies hang from no hand target (their holds key none to hang from), so 0.96's measured places stand.
- Tried and left out:
  - seated holds (`-sit`): the carrier's half keys only the spine, arms and head, a layer over a seated pose. Laid
    over the sofa cuddle's base (`a-idle-outdoor-chairliving-deepbreath`), the baby's pelvis and head matched to
    where the standing holds keep them in the carrier's chest frame: best 0.231-0.272 m off, at the search's edge.
    A different hold (the baby on the lap, likely), so no place for it.
  - tummy bite and lift up high (`playwithbaby-loopbitetummy`, `-loophigh`) at bounce in the air's place (0, 1.5):
    hands within reach (0.12-0.47 m) and clear of the spine (0.16, 0.28 m), but the baby's own pelvis swings
    0.2 to -0.18 m (tummy) and 0.2 to -0.32 m (high) front to back, so it passes up to 0.25 m behind the carrier's
    head. Seen on screen. The baby rides a moving point on the carrier that neither half names.
  - two babies at once (`portraitpose-holdtwobabies`): needs three Sims in one interaction.
- Seen in the page: a kitten picked up from the floor, stroked, shaken. face3d.py unchanged.

### 0.97, holding pets (10 Dec)
- The game's clips (`a2{f,k,w}-`, Studio's animation search): the cat's `soc-hug-accept` (one clip, picks the cat up
  and puts it down) and `soc-play-tossinair` (start, two loops, stop); puppies' and kittens' `soc-givelove-loophold`
  and `-loopsnuggle`, `soc-playwith-looptickle`, `soc-play-tossinair`, and the animal officer's `npccop-carry` (left
  out). No small or large adult dog holds.
- Hand points from the clips' IK chains (`_hand_binds` against the pet skeleton): cat hug and toss, both hands on
  `shouldertarget_surface`; puppy and kitten hold, tickle and toss, the right hand on `rumptarget_surface`, the left
  on its own first target; snuggle, the left on the shoulder as well. (0.37 had looked for the toddler's points and
  found none.)
- Where the pet goes, tried and measured (hands' meeting error where a hand switches from its first target to the
  pet, and the held hand's distance from its shoulder):
  - kittens' and puppies' halves keep their root at the floor (0, 0.05, 0) all through, while the Sim's left
    target climbs from 1.31 to 1.82 m in the toss's start: the pet hangs from the Sim. Same-spot meeting gave
    0.14 m forward from tickle and 0.33 m from snuggle (disagreeing), so it isn't a fixed place.
  - hung from (right-hand reach, min-max, m): the left hand 0.20-0.45 with its turn, 0.29-0.62 without; its grip
    0.20-0.40 / 0.27-0.60; the left first target with its turn 0.13-0.49 over hold, snuggle, tickle and toss
    (kitten and puppy), without its turn 0.21-0.54, by place alone 0.22-0.64 (toss loop 0.59-0.64, past the arm).
    Adopted: the target with its turn, the hand's own frame (the toss loop 0.42-0.49).
  - cats: their half lifts itself (root up to 1.49 m), so it isn't hung. Same spot as the Sim: meeting 0.75 m
    (hug), 0.62 (toss start). Facing the Sim, by distance (hug / toss start, m): 0.5 0.207 / 0.205; 0.6 0.109 /
    0.106; 0.7 0.032 / 0.017; 0.8 0.102 / 0.097. Adopted 0.7, held hands 0.57-0.61 m from the shoulder at most.
- Held hands' distance from their point after the arm solve: 0.86 m (the right arm hanging) until either target
  bends the arm (`_arms_by_second`); then 0.000 for every hand of every held pair, for an adult woman and a teen boy
  (cat 0.68 m apart for the teen, the pair scale).
- Seen in the page: a kitten held to the chest (front and side, clear of the body), snuggled, tickled lying in the
  left hand, tossed overhead; a large-dog puppy held; an adult cat hugged to the face and held out under the forelegs.
- face3d.py and server.py unchanged, so no regression run. Tests: the held-pet frame (a quarter turn about x,
  every frame keyed, a lifted half and a Sim without a target left alone, angles the short way), the arm weights,
  the table and the route.

### 0.96, babies in Scene and carrying them (10 Dec)
- The baby's whole body in Studio: face3d gains Studio-only paths (the outfit `bubodynaked_nude_s5`, key
  `2c17b74a:cc9c4600`, hidden and category 128, so `outfit_choices` never offers it; the body texture
  `bubodynaked-nude-s<tone>`; the skeleton `buskel_cres`, 93 nodes). Before: `/api/face3d/...?studio=1` for a baby
  sent a face with no body, no skeleton and no poses; now one body part and the studio skeleton (about 6 s cold).
- Baby clips found (all `b-`): the floor loops (`b-floor-idle/sleep-loopbreathe`, `b-floor-cry-loopfastsquall`,
  pelvis 6 cm up, lying on the back), `b-pose-neutral-stand` (the in-arms pose, pelvis 1.03 m up: not offered),
  `b-uipose-01..04` (held up, 1.5 m), the carrying idle and the `b2a-` halves of every `a2b-` social.
- Placing a baby in arms (no half keys the slot). Tried first: a constant lift alone, chosen so the hand targets sit
  0.42 m from the shoulders (0.84 m for the holds): the arm-length rule alone fits a whole ring of places, and on
  screen the baby sat inside the carrier's chest. Then the game's portrait holds, made in one space, measured as the
  truth: the baby's trunk joints 0.19 m (left arm) and 0.21 m (right arm) from the carrier's spine. Clearance against
  forward distance at the 0.84 m lift: hold and bounce 0.128 at 0, 0.176 at 0.08, 0.204 at 0.12; nuzzle 0.120,
  0.160, 0.188; pat 0.086, 0.143, 0.177. Picked (forward, up): carry 0.32, 1.14 (clearance about 0.19, hand target
  0.47-0.5 m from the shoulder); hold and bounce 0.10, 0.84; nuzzle 0.12, 0.84; pat 0.14, 0.84; bounce in the air
  0, 1.5 (clearance 0.32).
- Hands on the baby, an adult woman with a baby boy, worst over the loop (nearest baby joint): carry 0.08 m (left;
  the right arm is the clip's own, under the baby); hold and bounce 0.07 / 0.06; nuzzle 0.07 / 0.06; pat 0.07 /
  0.09 (left 0.72 before its unused first target was dropped: the arm stood out at rest); bounce in the air
  0.09 / 0.07; portraits 0.04 / 0.06 and 0.08 / 0.07.
- Seen in the page (front and side): carried across the arms at the waist, clear of the body; held upright against
  the chest with the head by the shoulder (bounce, nuzzle, pat); lifted above the head in front; both portrait
  holds; lying awake, asleep and crying on their own. "Fit everyone in" on a lone lying baby showed only its legs
  (frame 0.2 m tall, then zoomed 3.1 times): now the whole baby.
- Regression (face3d and server.py touched): `tools/face_regress.py` hashes 63 before, 63 after, 0 changed; sims
  23,513 before, 23,513 after, 0 changed (the same 18 Unsavory Charlatan files fail to draw before and after).
- Tests: the a2b kind and its pairs, `BABY_PLACE`, the list sent to the page, the unused first target, and that
  face3d offers a baby's poses only in Studio.

### 0.95, more game moves to dance in (10 Dec)
- Mirrored (`withMirrors`, `CAPTURE.mirrorMoves`): each library clip reflected as `S3.mirror` does (a bone's change
  from the Sim's resting skeleton, in its parent's room space, y and z of the turn negated, put on the other side's
  bone), worked out once per library. Partner dances (`PAIR_DANCES`, `CAPTURE.partnerMoves`): the loops of each
  Sim's half of couples rave, slow dance and close dance from Base and Nightlife (joins, turns, ends and kisses left
  out), adults' clips scaled for teens and elders; 12 for an adult woman. Stretch (`MATCH.stretch` 0.8, 1, 1.25): a
  matched stretch sampled at s + j x r, continuation judged from where the stretched move ends.
- Library: 77 clips, 5,410 frames (154 clips with mirrors), 8.7 s the first time (the partner index then kept in
  `<data>/studio/pairdances.json`).
- Measured, Sims style, 8 s each (err2, err3, jitter; moves, median distance, mean blend, dances, mirrored, partner,
  stretched), 0.92's matching / 0.95's:
  - Hiplet: 0.0542 / 0.0547, 0.0784 / 0.0790, 0.0466 / 0.0482; 22, 0.067 / 0.063, 0.35 / 0.38, 13 / 13, 14,
    0, 19 (unmatched 0.0555).
  - JumpStyle: 0.0645 / 0.0644, 0.0908 / 0.0909, 0.0694 / 0.0696; 20, 0.081 / 0.075, 0.26 / 0.28, 10 / 12, 10, 0,
    16 (unmatched 0.0621).
  - Lindy: 0.0823 / 0.0694, 0.1013 / 0.0847, 0.0853 / 0.1016; 20, 0.103 / 0.086, 0.15 / 0.17, 14 / 17, 8, 1, 19
    (unmatched 0.0672). Lindy varies a lot from run to run; the partner loop matched once.
- Normal copying unchanged: Hiplet golden err2 0.0461, err3 0.0675, jitter 0.0419.
- Seen side by side (JumpStyle: dancer, unmatched, 0.92, 0.95): the dancer's moves kept, no arm on the wrong side
  from a mirrored match, small changes from 0.92.
- Tried, not adopted: a beat from the dancer's own movement where the song gives none (Scene's copy, live
  recordings), for poses to land evenly in time. Envelopes at 15 a second from the plain copy (upper body slowing,
  speeding up, stillness, the hips' bounce, and mixes), each through beatsFrom's tempo and beat chain. On the two
  clips whose 8 s had a readable song beat (JumpStyle 84.6 a minute, you da one 103.1), the movement's beats fell
  within a frame of the song's 7-54% of the time (chance about 30%), tempos off by 5-100%; the bounce repeats most
  clearly (4-5 times the median) but at 65-70 a minute on four of five clips whatever the music, so a pattern of
  the copy, not the dance. Too unsure to move poses by.

### 0.94, pet expressions (10 Dec)
- Each kind's face channels (`read_anim`'s petmorphs): dogs 15 (top and bottom lids, angry, sad and outer brows
  each side; sniff, smile, snarl, growl, howl), cats 11 (pullcorner, snarl, smile; raised, angry and both lids each
  side), puppies and kittens 3 (sad, smile, closelids). Clips found with Studio's own animation search (the
  planner's index holds only some pet clips: first try found 1-2 expressions a kind).
- Picks, sampled 40 times a clip (brows and mouth at their strongest, lids at the median):
  - large dog: calm smile 0.36; happy smile 0.56, lids 0.33; sad brows 0.73; whining brows 0.70 and angry 0.30;
    growling angry brows 1.0, growl 0.79, snarl 0.33; howling howl 1.0, sniff 0.35; yawning howl 0.84, lids 0.8;
    asleep (`floor-sleep-dream1`) lids 1.0. Small dogs the same (they share the clips).
  - cat: happy smile 1.04, raised brows 0.54, pullcorner 0.7; whining smile 0.91, raised brows 0.88, angry 0.68;
    hissing snarl 1.0, angry brows 1.0, bottom lids 0.95; yawning; asleep lids 1.0.
  - puppy and kitten: happy smile 0.56 / 1.06; sad 0.75 / 0.76; whining sad 0.92 / 0.6; yawning; asleep.
- Left out: sniffing (`idle-sit-sniffaround` peaks on brow moves that aren't a sniff), growling for cats (their
  growl clip moves no face), hissing for dogs (none).
- Seen in the page: an elderly large dog growling (brows down, teeth bared), sad, howling, asleep (eyes shut); a
  kitten sad; an adult cat hissing. A saved pet's expression comes back after a reload, drawn before the pet is
  selected. The face close-up framed a kitten's forehead and a cat's ears: it now aims halfway between the jaw and
  the top of the head (the large dog's framing unchanged within 3 cm).
- Tests: the clip face picker on built keys (a peak, a blink left out, tiny weights dropped) and the per-kind lists
  from stand-in clips (first clip found, a faint one and a clip with no face left out, worked out once).

### 0.93, hands on furniture as the game holds them (10 Dec)
- The IK chains in each use's clip name the second hand target's point by hash (the point, its mirror, then the
  target's channels, 5 bytes apart). Read for all 16 uses: crossed legs and at the table on the front of each thigh,
  relaxing, TV, music and laughing in bed on the belly, lounging and the remote on the head (right) and left hip;
  knitting on the piece (0.91); napping, sleeping on one side and the fireplace hold both hands by the first target
  in the room; eating, dozing and bouncing key their arms. Every skeleton from baby to elder has the points.
- The target's place in the point's space is keyed on `l/r_handcontrol1_noxyzoffset` (the target channel keys only
  a turn): crossed legs (0.041, 0.011, -0.027) m, lounging hip (-0.013, 0.024, 0.317) m. Posed with it, each hand
  lands on its target: hand-to-point distance equals the offset's length (0.050 m crossed legs; 0.12 m head, 0.30 m
  hip lounging), for adults, teens and elders alike. Hands on the thighs sit 0.09-0.10 m above the thigh line (the
  anthropometry notes' reading of the same clips gave 0.12 m).
- The fireplace clip binds the right hand to the left wrist (`l_bracelet_grip`) but keys that target off
  (only `_handcontrol0_a`), so its hands stay where the room target puts them.
- Seen in the page: crossed legs on a sofa (hands on the thighs), lounging (head on the hand, other hand on the
  hip), relaxing in bed (hands on the belly). The bowl hides with the table hidden and comes back with it shown;
  an eating pose saved 0.45 m too high is replaced by the seated one, a 0.1 m change of the player's kept.
- Tests: the chain reader on built bytes (the point's pair, a point not on the Sim, a mismatched pair, none), and
  its hash against ccscan's.
### 0.92, dancing in the game's own moves (10 Dec)
- Library (`dance_library`, route `/api/studio/move/<hood>/<guid>.json?dances=1`): every clip in the Dances menu
  (On the spot, Goofy, Rave, Slap dance, Fire dance; 65 for an adult woman, 3,982 frames), the Sim's own skeleton
  posed at 15 a second, turns of the 13 upper-body bones relative to their parents (the copy's space). 5.3 s the
  first time per age and sex, then kept with the planner.
- Matching (`gameMoves`, after `gameStyle`, on the copy as it was before the easing): each key-to-key move against
  every stretch of the same length in every clip (loops wrap), at four moments, distance mean of w x (1 - dot^2)
  (arms 2, clavicles and spine 1, hands, neck and head 0.5). Carrying on in the same clip from where the last move
  ended costs 0, changing costs `MATCH.change` 0.01. Blend `MATCH.mix` 0.6 (hands 0.3) x confidence (1 at distance
  0.03 or less, 0 at 0.12 or more). Switches faded linearly over 2 x round(0.117 x 15) frames, centred.
- Measured, Sims style, matching off / on (8 s each, err2, err3, jitter; moves, median distance, mean blend,
  different dances):
  - Hiplet (30 s): 0.0555 / 0.0542, 0.0793 / 0.0783, 0.0465 / 0.0467; 22 moves, 0.067, 0.35, 13 dances (top: Easy
    head bob A, Hard hand flow up B).
  - JumpStyle (10 s): 0.0621 / 0.0645, 0.0877 / 0.0908, 0.0684 / 0.0694; 20, 0.081, 0.26, 10 (top: rave C medium).
  - Lindy (5 s): 0.0674 / 0.0850, 0.0919 / 0.1336, 0.1084 / 0.0923; 23, 0.047, 0.34, 9. Partner dancing (arms
    holding a partner) matched to solo moves: the largest loss; err2 within Lindy's run-to-run spread, err3 not.
- Seen side by side (JumpStyle): the dancer's moves kept, arms a little more like the rave clips, head steadier.
- Normal copying unchanged: Hiplet golden err2 0.0461, err3 0.0675, jitter 0.0419 (as 0.90).
- Not done: mirrored clips (left-right swapped) as more matches; time-stretching a game move to the beat.
### 0.91, knitting needles, bowl and spoon (10 Dec)
- Knitting: `accessoryknitting` (GMDC 198 corners, 9 joints, joint number = bone number), its clips
  `o-idle-knit-knitting-sittingliving-loop` / `-sittingdining-loop` the same length as the Sim's (1,525 ticks). Its
  root is the Sim clip's origin: the needles 23 cm in front of the chest at shoulder height. The Sim clips key
  l/r_handcontrol1 a few centimetres off the piece's `slot_left_ik` / `slot_right_ik` (handcontrol1_a = 1); with the
  game's own pairing (l to slot_left_ik) both hands reach their points within 0.4 mm. The swapped pairing put each
  hand 7-10 cm off; on screen the game's pairing crosses the needles between the hands as the game draws them.
  Rest pose skins back onto the mesh within 3e-8 m. Teens: the piece's root up and forward by the stretch, as the
  hand targets.
- Eating: `a2o-bowl-eat-loopnormal-table` events: spoon (`utensilspoon`) on `R_Hand_grip` posed by
  `o2a-bowl-eat-loopSlurp-table-spoon-in-LHand-pose`; bowl on the table's `slot_table_eat_0`; `foodEatBowl` on the
  bowl's `slot_bowl_0` (1.2 cm up). Every dining table's eat slots are 0.80 m up (11 tables read). The spoon's food
  dips lowest at 0.74 m in the loop, so the bowl at 0.80 m has the spoon reach its bottom.
- Eating and dozing clips key no root or legs (checked across all 16 uses: only those two). Before: the Sim stood
  at the chair (root 1.01 m); now the seat idle's hips and legs (root 0.605 m dining, 0.563 m living, as the other
  seated uses).
- Tests: object_skeleton on a built scene graph (tree, transforms, six broken ones refused), posed-piece skinning
  and the rigid fallback, the two tables.
### 0.90, game timing for hands, seated thighs (10 Dec)
- Source: TS2Anthropometry notes\anim_blend_dance_sit.md and anim_dance_sit_hands.md (read-only work on the game's
  25,043 clips). Dance hands: library-pose changes 0.24 a second a hand in energetic dances; a change takes a median
  5 frames at 30 a second (p10 2, p90 18; 2.4% snap); ramp = Hermite with Catmull-Rom end slopes, median k 0.43/0.45,
  mean progress 0.06 ... 0.94. Sitting: thighs -9 (dining), -5 (living chair, sofa), -7 (stool) degrees.
- `gameHands`: a new shape needs 3 frames nearer (as before) and `HAND_HOLD` (1 s) since the last change; ramp over
  round(0.167 x MOTION_FPS) frames, k 0.4. Changes a second (nearest library shape each frame, old rule / new;
  includes the ramp's passing frames): Hiplet L 1.12/0.62, R 0.99/0.50; Lindy L 0.50/0.50, R 0.87/0.62;
  Bharatanatyam L 1.74/0.62, R 0.25/0.12. A 2 s hold would come nearer the game's 0.24 but loses gestures in
  hand-led dances.
- `S3.seatFix`: target thigh 83 degrees from straight down (`SEAT_THIGH`), was 90.
- Golden (flags on): Hiplet err2 0.0461, err3 0.0675, jitter 0.0419, wrists as 0.89 (identical); Lindy 0.0433, in
  its spread.
- Not used, for later: clip cross-fades are a linear 233 ms per joint; looped clips wrap without blending (first and
  last pose must match); the game doesn't align dances to the beat (Base dance bounce 433 ms, solo loops drift).
### 0.89, natural hands, chair sitting, poses on the beat (10 Dec)
- Hands (`naturalHands`, off the Sims-style path, which keeps `gameHands`' snapping): a softmin mix of the six
  game hand shapes (`exp(-(d - nearest) / 60)` on the summed angle difference), gaps of up to 6 frames keep the hand
  pass's filling, longer ones hold the last mix and ease to relaxed over 15 frames; mixes eased over 3 frames each
  side. Game dances (30 clips, this session's survey): wrist bend median 22-25, p90 about 50, p99 71-76 degrees;
  finger shapes fist 39%, relaxed 9%.
- Palm (`palmFromHand`): the hand reader's wrist-to-index and wrist-to-little-knuckle directions, carried through
  `detailPass`'s smoothing (`lPalm`, `rPalm`, `lSeen`, `rSeen`). Its 3D directions agree with its own 2D points
  (median 10 and 14 degrees in the picture plane, Bharatanatyam clip); against the body reader's rough hand points the
  palm normal was 70-80 degrees apart. Used at half weight (`PALM_MIX` 0.5): full weight raised Hiplet's left wrist
  median from 29 to 45 degrees, half to 35. Wrist easing (`S3.easeWrist`): tanh knee at 40 towards 70 degrees, twist
  kept.
- Golden run (flags off against on): Hiplet err2 0.0461 / 0.0461, err3 0.0675 / 0.0675, jitter 0.0419 / 0.0419
  (body unchanged); wrists (median, p90, p95) left [29, 56, 66] to [35, 63, 66], right [35, 51, 60] to [38, 56, 71].
  Lindy within its usual spread (err2 0.056-0.082 over six runs, on and off alike).
- Sitting (`S3.seatFix`, after `bodyFrame`): CDC chair-stand clip (Commons, public domain) read knees 0.28 m in front
  of the hips and 0.19 m below (thighs 34 degrees down), so the hips dropped 0.25 m and the Sim stood with bent knees.
  Both legs: thigh over 35 degrees from straight down, knee in front by 0.4 of the thigh, shin more down than
  forward, foot not behind the hips; run of 18 frames (1.2 s) or more, weights eased over 4 frames. A first try at 8
  frames fired on Hiplet (16 frames of a dancer on her toes seen from behind) and moved its err2; at 18 it doesn't.
  Sits of 38-40 s and 42-44 s copied seated; quick sit-to-stand repeats under 1.2 s still half stand.
- Beat (`beatsFrom`, musicvideo.js, once a song, `P.beat`, only with Move like a Sims 2 animation): 11,025 a second,
  512-sample frames every 128, log spectral flux less its half-second average; tempo the best autocorrelation lag at
  60-200 a minute weighted towards 120; refused when that lag's value is under twice the median (live swing band
  1.1x, two dance tracks 6x and 22x); beats a dynamic-programming chain (Ellis 2007). Clicks at 90, 128 and 174
  found within 0.5% and 15 ms. Tracks against a bass-band check: 103 and 169 agree (169 is twice its 84 peak).
  `onBeat`: each key pose (not the first or last) to the nearest beat or half beat within a third of a beat.
### 0.88, roof caps, valleys and storey heights (10 Dec)
- Storeys: the wall graph's header (`<9i>` after "cWallGraph") is (0, 0, lowest level, w, h, levels, ...); the
  lowest level is -1 on lots with a pool level and 0 on the rest, and the level tables (0x2A51171B, heights and floor
  tiles) start from it. The code read every lot as starting from -1, so on lots without a pool each wall stood a
  storey high. Now level -1 is added under level 0 (its heights, no tiles). Checked against the stand-in's own wall
  tops on the Legacy copy's 264 lots with walls: lots matching went from 39 to 173; lots with walls too high from 201
  to 33, mostly attic walls, which are now cut to the roof. 322 Bay View Drive now offers the ground outside, ground
  floor and first floor, and stands on its 0.75 m foundation.
- Caps and valleys (`_roof_lines`, from the stand-in's roof triangles): a ridge or hip is an edge two faces of one
  roof share where each lies below the other's plane; a valley is where two roofs cut into each other. Faces steeper
  than a wall's slope are skipped. Cap strips are 0.40 of a cell (cell row 3, column 3), valleys 0.17 (cell 1, 1,
  along its diagonal). `_roof_seen` keeps a line only where it is the top surface (another roof within 0.3 m above a
  cap, or 0.8 m above a valley, counts as over it) and the surface falls away (caps) or rises (valleys) on both
  sides, in 0.2 m samples; overlapping coplanar pieces are drawn once. Over 268 lots (209 with roofs): 5,614 caps,
  5,726 valleys, 2.88 s in all, slowest lot 0.43 s.
- Walls under roofs: sampled every 0.25 m, a wall stops 0.1 m under the lowest roof over it and both its faces; an
  attic wall (walls.txt kind 3, "verticalSpan floorToRoof") goes up to it; one wholly under a roof isn't drawn.
- Depth (s3view `zclip`): the old depth was linear in distance, which the card interpolates wrongly across big
  triangles; a roof 15 m across let the walls 10 cm under it show through as pale stripes (proved by moving them
  1.5 m down: the stripes went). Now a lens's depth between the nearest (at least 10 cm) and farthest drawn, 24-bit.
  Sims close up, rooms and the lot views checked after.
- Foundations: walls.txt kind 23 walls with "foundationbrick", named in the catalogue scripts (wallPatterns.txt:
  material wall_brick_base, texture ob-wall-brickchimneyredaged-base). The sides of a wall: the layer's first
  pattern is on the left looking from the first node to the second, with the graph's second room (its first room
  is on the right in 23,525 of 24,102 walls between a room and outside), so the brick and the shared sidings land outside on 322 and 310 Bay View Drive.
- Picture checks on the scratch copy (port 8805, closed after): 322 Bay View Drive's hip roof with caps, its two
  storeys and foundation brick close up; 310 Bay View Drive (a pool lot, its tables unchanged) as before with caps;
  Lot 2's thatch with ridge and hip caps.
- Left: custom wallpapers, fences and roofs (Downloads): the catalogue readers look only in the game's folders and
  the Legacy copy has no custom content to test them on (README Known issues).

### 0.87, lot textures at full size (10 Dec)
- Cause: the lot's own GMDC is the neighbourhood stand-in (terrain_txtr and walls_N_txtr 128 x 128, windows painted
  in). Replaced, part by part, from the lot's records (formats in studio_server's 0.86 notes): paints 0x4B58975B and
  blend maps 0x6B943B43 (0x5CBC + k), wall graph 0x0A284D0B with layer 0x8A84D7B0 and cStringMap 13, roofs
  0xAB9406AA with the catalogue's 0xACA8EA06 texturetop, fences by GUID in the wall layer with 0x2CB230B8's
  post/rail/diagrail models. The shaders' scales from Materials.package (terrain.matShad: canvas 20 tiles, detail 4,
  alpha test 10/255, diffuse 0.9; roof definitions clamp their texture).
- Roof atlas: every game roof is 5 x 5 cells (roof-tile-key numbers them; roof-template shows green plain tiles,
  yellow ridge caps, orange valleys). The plain cell is row 3, column 0: it tiles best on 24 of 31 roofs by a
  seam test and is plain on the template. Hips run corner to corner in the cells, so the game lays a cell per floor
  tile seen from above; ours does the same with the rows along the eave.
- Small textures everywhere: Planner._objects indexed TXTRs only, and most Objects textures keep their bigger sizes
  in LIFOs, so every piece fell back to the TXTR's own 64-128 px level. LIFOs now indexed (OBJECTS_FORMAT 2, the
  saved index made again once, 15 s cold on this PC): wallpapers 64 x 128 to 256 x 512, floors and the club sofa
  64-128 to 512 x 512, roof cells 26 to 102 px. Ids now "ob-" (the browser keeps textures a day). Lot 10 with its
  things: 194 textures, 77 MB unpacked in the page (museum 52, Central Park 19).
- Shared code: face_regress hashes before (HEAD 9e43193) and after: 63 of 63 identical (Sims, babies, pets).
- Fences: the stand-in drew its pictures solid, so their see-through parts were black (a black band along the back
  fence of 310 Bay View Drive); now the game's models, and the stand-in's other walls alpha-cut at 0.5.
- Timing: first lot after start 4.6 s (catalogue 0.7, ground textures 1.0, walls 1.15, fences 0.8, things 1.4);
  later lots 0.6-1.9 s.
- Picture checks on the scratch copy (port 8805, closed after): 310 Bay View Drive's roofs in rows of red tiles, the
  back fence as the white courtyard fence, wallpapers and stone paving sharp at close range, a window's opening on
  its frame; Belladonna Cove Art Museum and Central Park drawn without errors.
- Left: ridge caps, hips and valleys (the game's roof mesh picks cells per piece); custom wallpapers, fences and
  roofs; a foundation's brick sides (no texture named; the game draws them with deck support models).

### 0.86, music video framing and line-up (10 Dec)
- The three faults the full Vroom Vroom make (0.81 camera) showed: stage shots framed by a box that shrank when the
  performer crouched, group shots off-centre or off the edge (every Sim stood where the scene placed them), and the
  singer sat down in a waist-up close-up at 2:24.
- Height (`stature`): each part that keeps its length gives a height by its share of a person's height (torso 0.302,
  shoulders 0.191, thigh and shin 0.239, upper arm 0.153, nose above the shoulders 0.106, ear to ear 0.080; with the
  whole body in view, the eye-to-heel box over 0.93), the second largest taken, points outside the picture left out.
  Shares tuned on 487 Vroom sightings; within-shot spread on close-ups 0.037 to 0.019. The camera track takes the
  median of 5 frames within the shot, which removed a one-frame jump at 0:24.
- Black bars (`barsOf`): 24 frames sampled once per song (`P.view`, also filled in for a song cast before); a row or
  column is picture if lit (luma over 32) in 15% of them. Vroom: [0, 0.139, 1, 0.861].
- Line-up (`lineUp`, when drawing, so no new copy needed): per shot, each Sim's place against the lead's, across
  from the picture and nearer or further by their size against the lead's (clamped 0.5-2.5), the median over the
  shot, added to their copied travel. Shots too short to have sightings copy the shot before.
- Legs out of view (scene.js, only for tracks the music video maker marks: `view` and `fresh`, set in
  musicvideo.js alone): points in the bars or past them count as out of view; knees and feet under 0.7 in the
  picture, or under 0.9 past its edge, count as unseen (5.9% of Vroom's in-view knees score under 0.7); a new shot's
  unseen limbs start from standing; a foot out of view isn't planted. 2:24 had three causes in turn: one frame's
  knee below the bar at 0.69, spread over four frames by the smoothing; then a planted foot that the hips' path bent
  out; then, in the next shot, a small whole body the model laid over her top half (hips at her chest, knees 0.59 to
  0.67). After all three the thigh holds the standing pose through both close-ups.
- Full make, 0.81 camera to 0.86: group shots' middle off (median) 0.236 to 0.022, spread ratio 1.01 (|log| mean
  0.06), off the edge 10 to 1 of 18; single-performer shots' size ratio median 0.92 to 0.97, |log| mean 0.12 to
  0.04, |dx| median 0.008, top edge 0.079 to 0.051. 0 decode errors, sound identical; the copy 1,412 s.
- Still open: 1:48 is a dark shot with two of the five found, drawn as a pair; a Sim reads about 3% shorter than the
  performer (README Known issues).
- Regression (golden run, same port, data and photo, against e2901cd): Hiplet identical in every measure; Lindy,
  which varies run to run, err2 0.053 against 0.063-0.087 for the earlier runs. Page checks for stature (steady
  between standing and crouching, legs in a bar left out) and the line-up offsets.

### 0.85, lots 13d-13g (10 Dec)
- Heights: c3DArray 0x2A51171B instance 1, (w+1) x (h+1) corners a level, index x*h + y, level 0 the basement, 1
  the ground, each 3 m up, a foundation's 0.75 m (checked on E001 Lot 10, N001 Lots 12 and 82).
- Floors: instance 0 of the same type, four u16 a tile on the same levels; the numbers are cStringMap 0xCAC4FC40
  instance 14 (0xD is walls, 0x1E fences): hex catalogue GUIDs, all 13 on Lot 10 found in the Catalog packages'
  0xCCA8E925 property sets (2,168 floors, 0.6 s), plus a few by material name. Laid only over the lot's ground.
- Picture checks on the scratch copy (port 8805, closed after): Bay View Drive cut away matches the game's look
  (screenshot sent); first floor stood on with its gym; the bench taken off the lot keeps its place (3, 3 from
  the next bench) after a double-click move and a floor change, with Carlos seated on it; Follow keeps him central;
  Put back, Add who lives here ("in the scene already") and the floor names checked.
- Camera: over a lot, zoomed out steps back (to 80 m) with the far plane 60 m past the target; Sims and rooms as
  before.

### 0.84, voices (10 Dec)
- Index: `studio/voices.py`, from VOICES.md. Real build on the Legacy copy: 59 voice sets, 22.3 s, 29,085 lines,
  90,202 clips; afa 2,910, afb 2,906, ama 2,918, amb 2,913, tfa 3,004, tma 3,005, efa 2,909, ema 2,917, ca 1,626,
  p 222, b 32, sev 2,909, nda 160. Cached file 3.7 MB, read back in 0.07 s.
- Runs: 8 s runs for afa laugh, amb talk, ca cry and nda (any mood) in 0.01-0.02 s each, 32 kHz mono, voiced 22-53%
  of the time.
- Page, on the scratch copy (port 8804, closed after): Mary Gavigan (Voice Type 43967, odd) shown as "Adult woman,
  voice B (theirs)"; 14 moods with counts; Laughing 45 lines; Use put `voice:afb:laugh:6:<seed>` on her, and the
  browser decoded the WAV (6.0 s, 32 kHz).
- Mood regexes checked by hand on the event list: hi-fives as happy, "stretch" not disgusted (retch), "poker" and
  "slapper" not angry.
- Settled from the game's own code (10 Dec; VOICES.md, "How the game picks"; the suffix builder read from the
  running Legacy program and disassembled): even Voice Type is A, odd B; students use the teen voice; ghosts their
  own; `nda` is the large dog and `nla` the small one (the labels were swapped).

### 0.83, lots 13c: the things on a lot (10 Dec, overnight run)
- Format (from the step 13 notes, checked on the scratch copy): 0xFA1C39F7 per placed object; `cObject` block (id
  0xFA1C39F7, version 17) either right after the 64-byte name or after a cAnimatable block; model name, a name list,
  u32 12, the recolour pairs (material, mesh group), then x, y, z and a quaternion. Positions are in the lot model's
  metres (terrain 0-50 on a 5×5 lot; objects 0-48.5). 598 of 616 records read on the biggest lot (the rest are
  other block layouts, left out).
- Drawn: game pieces by model name from the Objects index (as Studio's furniture), recolour applied per mesh
  group, shadows and lower-detail copies left out, merged by picture. Not drawn: custom objects (not in the index:
  22-56 a lot, counted in `lot.things.custom`), invisible helpers.
- Sizes: the biggest lot 24 MB of mesh data at 400k triangles, so the cap is 250k and it's a tick box.
- Seen in Scene on the scratch tracker (port 8803, closed after): the coffee shop's tables, chairs, sofa, counter
  and windows in place and in their colours; a house's front fence. Tests: the record reader (both layouts,
  damaged and cut-short records), the turn, the scene's lot setting, the shell unchanged without things.
- Also: the furniture-prop route (knitting, bowls) traced and written into PARKED.md; not built tonight.

## Code review of 1.03-1.05 (11 Dec, plan Part 5)
Three fresh-eyes read-only reviews (playback, Studio server and Scene, dances and music video), each finding checked
against the code first. Fixed:
- `faced_forward` turned a free hand target's turn node (`l_handcontrol0rot`) as well as the target, so both hands of
  the children's chair idles came out half round (checked on cuskel with the game's two chair clips: 180° before,
  0.0° after). It now runs inside the body pose's error guard too.
- `trimmed_anim` re-timed every channel but the plain reach weight; a partly held arm blended a bone twice where
  the forearm's parent is the upper arm (not on the game's skeletons); `pair_frames` rounded its frame count to even
  where `anim_frame_count` rounds half up (clips exactly half a frame long now get their last frame).
- face_regress anims, main 56d47fd against the fixes: 10 of 1,838 changed, all explained: the four child chair
  poses (hands turned round, fingertips up to 80 mm), and six pair clips exactly half a frame long (holdhands 322.5,
  c2c apologise 256.5, c2c cheerup 214.5, bedspoon) gaining their last frame (sampled frames identical; the 2° the
  tool shows is its rounding floor). Offers 71 of 71 identical.
- Stop in a game-style dance chose its ending from the chooser's state after the move it had already picked and
  then dropped: each pick now notes the state before it (`mark`), and Stop ends from that.
- A couple pose saved before 1.04 whose partner never opened kept `oneSpot` on the record, which the server refuses,
  so every autosave failed: it isn't saved now.
- `lot_tables` saved a half-read copy when a package couldn't be read: such a read isn't saved, so it's read again.
- The film grain is seeded (a music video carried on later keeps its grain); `okToDrop` asks when it can't tell;
  gamedance.js's header no longer says game dances repeat (each Dance press is a new seed).
- Left: `lot_thing` draws a lamp taken off a lit lot unlit; the lot tables' signature doesn't see a new package
  inside an existing Catalog folder; a damaged scene graph could recurse in `node_skeleton` (game files only).

## Part 5 closing pass (11 Dec, evening, plan chat)

- **Against the 7.83 release** (face_regress on a scratch copy of the Legacy saves): every Sim, 23,641 outputs: no face
  or baby's face changed; only whole bodies (1,801), body poses (1,687) and animations (1,686) differ, as Parts 1, 2
  and D meant (the same 18 template Sims fail to draw in both). Offers: nothing lost except children's and toddlers'
  Relaxing in bed, lost in 1.04 part D (each age's own clip, and the game has none for them): given back, the
  adults' clip at their size as 7.83 had it. Gained since 7.83: cry, elder idles, body poses, uses, crib and pet pairs.
- **The 4b in-game checks** (notes folder `4b-ingame-findings.md`): Studio's dining-chair sit matches the game's side
  view (upright, thighs level, hands on the thighs, feet under the knees); Stop in a game-style dance matches the
  game's (the move finishes, one transition, then still).
- **Fresh-eyes review fixes** (four reviewers, by area):
  - `_two_bone` brings the world pose up to date after the hand's own turn, so a target on a bone under that hand
    (the other hand on `r_hand_grip`) is found where the reached hand is.
  - `over_base` keeps the base's reach chains and plain reach weights where the half has none (sofa pairs over the
    chair idle keep the thigh target's bone).
  - `node_skeleton` cuts a parent link that would close a loop (a damaged scene graph recursed in `_skeleton_world`),
    and a parent that isn't in the graph.
  - `frame_times`: a clip played once has its end (the pose the game holds, R6) as its last frame, the count kept.
  - The writer's slopes are monotone (Fritsch and Carlson) from the values as stored (float32), and slopes it's given
    are held to the checker's rule; the checker's rule is per segment (out slope at most 3 times the segment after,
    in slope 3 times the one before): a quick move's slope carried into a hold, which bulged to 4.3 times the step,
    is refused. Stricter, never looser.
  - `_joined_anim` counts only a first target as held without a weight (as `hand_weights`); `_held_pet` finds a
    chain bone given only by its hash.
  - Page: a first tick timed before t0 holds frame 0 (it read before frame 0, NaN bones); the bigger view carries on
    a clip when drawn again; an overdue elder shows "no Sim days left"; aspiration at -99 or lower is "Failure";
    "age bar" for the countdown everywhere players read it.
  - Studio's scene.js findings (nine) went to session A.
- **face_regress, main 6554f66 against these fixes:** offers 4 of 71 changed (children and toddlers gain Relaxing in
  bed); hashes 1 of 63 (a toddler's object pose list); anims 50 of 1,843, all one-offs' last frame (moves and pet
  animations, up to 26 mm on the pets' Attention end, otherwise the tool's 2° rounding floor) and the four new child
  and toddler relax poses.

## Make for the game, stage 1 (12 Dec, asset-editor branch)

Shared code, and what it can change for Sims, babies and pets:
- `recolour.py`: `plan` now uses only the materials a part's overrides name (a hair's 3IDR may list other colours'
  first); `make` with one colour gives the 0.77 bytes exactly: the test game's hair in three colours, and the
  Legacy game's afbodyadamtopjeans_brown (5,594,499 bytes, identical), both against `git show 5924e19`'s code. The
  Legacy game's afhairaline_brown can't be compared: 0.77's `InstallSource.family` raises a TypeError on real hair
  (a local named like its argument), fixed here. Nothing 3D faces, Babies or Scene draw reads this file.
- `studio_server.wear_on` takes `bottom=None`; only the maker's stand-in passes one, so every other call is as
  before. `_recolour_source` gives the source the planner's meshes (read only for streaks and ombré).
- `cc_check`: the MMAT rules are stricter (game form, family, own material, instance); `World` takes the game's
  object materials and families, read by `from_install`. Never looser: the fuzz suite and every earlier test pass.

| Measure | Before | Stage 1 | Trend |
|---|---|---|---|
| Hair recolour file, 512 texture | 1.40 MB | 0.35 MB with Smaller file (39.3 dB) | up |
| Dress recolour file, 1,024 texture | 5.6 MB | 1.4 MB (42.6 dB, about 6 s to encode) | up |
| Ombré and streaks follow the hair's strands | no | yes (from its meshes: height up the head, angle round it) | up |
| Furniture colours | not made | made and checked against the real game (club sofa: 177 KB, passes with 2,452 object materials), passed its game test (placed, saved, reloaded; back to the game's own colour after Undo), put in the game | up |

## End-of-work plan, phase 2: photo matching uses everything (13 Dec)

Exams (bench.js, on a scratch tracker with the Legacy copy's Belladonna Cove): each split in two by the Sim's id
(`halfOf`), one half to tune on and the other held back to judge. Adopt only if right first on the held-back half
rises by 10 points or more, with the top five no worse.

**Hair exam on the game's own portraits** (`hairs({portraits: true, half})`: the game's saved portrait as the photo,
the closest-hairstyle list run on it, and where the Sim's own style comes, any colour counting). Of the tuning half's
141 Sims, 66 could be judged (35 have no saved portrait, 9 no 3D face, 30 wear a style that isn't in the list at all,
such as hats and hidden styles).

| Tried on the tuning half (66 Sims) | Right first | Top five | Median rank |
|---|---|---|---|
| As released (plain outline overlap) | 14 | 44 | 4 |
| Fringe ×2 | 13 | 47 | 4 |
| Sides ×2 | 15 | 43 | 4 |
| Fringe ×2, sides ×2 | 11 | 46 | 4 |
| Fringe ×3, sides ×1.5 | 15 | 48 | 3 |
| Crown ×0.3 | 16 | 44 | 4 |
| Fringe ×3, sides ×1.5, crown ×0.3 | 15 | 47 | 4 |
| Fringe ×4, sides ×2, crown ×0.5 | 14 | 48 | 4 |
| Fringe ×3, sides ×1.5, no crown | 16 | 45 | 4 |
| One cell of give at the edges | 17 | 37 | 4 |
| Two cells of give | 16 | 35 | 5 |
| One cell of give, crown ×0.3 | 18 | 37 | 5 |

Held back (75 Sims): as released 19 right first, 44 top five, median 3; fringe ×3 and sides ×1.5 19, 46, 3.
**Not adopted**: no change to right first. What's missed is mostly buns and braids at the back and short men's
styles with nearly the same outline (PARKED). The weights stay at 1 (`HAIR_FRINGE`, `HAIR_SIDE`, `HAIR_CROWN`,
`HAIR_TOL` in scene.js) for later tries.

**Clothes exam** (`outfitsExam({half})`, new): each Sim drawn whole in Scene in their everyday outfit, straight on, on
a light backdrop, the closest-outfits list run on the picture, and where their own outfit comes. Uniforms and
costumes the game hides from Create-a-Sim are counted apart ("not offered": 56 on the tuning half, 61 held back),
since photo matching never offers them.

| | Right first | Top five | Same outfit, any colour, first | Median rank |
|---|---|---|---|---|
| Tuning half, as released (RGB colours, weights 2, 1.5, 1), 70 Sims | 11 | 21 | 12 | 16 |
| Tuning half, Lab colours, same weights | 16 | 31 | 17 | 7 |
| Tuning half, Lab, 3, 2, 0.5 (chosen) | 19 | 35 | 20 | 6 |
| Tuning half, Lab, 2, 1.5, 0.5 | 17 | 36 | 18 | 5 |
| Tuning half, Lab, 2, 1.5, 0.25 | 19 | 34 | 20 | 6 |
| Tuning half, Lab, 3, 1, 0.5 | 18 | 37 | 19 | 5 |
| Tuning half, Lab, 3, 2, 0 (no cover) | 12 | 28 | 12 | 12 |
| Held back, as released, 85 Sims | 8 | 26 | 11 | 14 |
| Held back, Lab, 3, 2, 0.5 | 20 | 44 | 21 | 5 |

**Adopted**: right first 9% to 24% (+14 points) and top five 31% to 52% on the held-back half (`LOOK_W`,
`LOOK_LAB`). The face model and the hair pick aren't touched, so the drawn-face exam doesn't change.

**Skin marks**: built (found on the face's skin, placed on the head's texture, drawn as a face layer, each with its
tick box), then measured on 13 Dec on Roboflow Universe "acne-test-data-v2" v1 (CC BY 4.0; 43 close-up face photos,
429 x 598; labels spot 155, acne 114, mole 99, scar 51; acne counted as neither missed nor false; deleted after
measuring, zip SHA-256 13a2ee8c...e619f1), with `marksExam`:

| Settings | Photos | Real marks found | False marks per 5 photos |
|---|---|---|---|
| As released, all | 43 | 49 of 305 (16%) | 70.9 |
| As released, tuning half | 19 | 28 of 139 (20%) | 71.8 |
| No scars or birthmarks (scar 9, mole up to 0.15) | 19 | 27 of 139 (19%) | 8.4 |
| The same, k 4.5 | 19 | 8 of 139 (6%) | 2.4 |
| The same, k 6 | 19 | 4 of 139 (3%) | 1.1 |
| k 4.5, minD 12 | 19 | 8 of 139 (6%) | 2.4 |
| k 4.5, mole up to 0.06, edge 0.07 | 19 | 7 of 139 (5%) | 4.2 |

Asked for: 80% found and no more than one false mark in five photos. **Not adopted**; the held-back half wasn't run,
as nothing passed on the tuning half. As released, 430 of the 652 marks found were "scars" and 141 "birthmarks", most
of them the nose's and cheeks' shading. `PHOTO_MARKS` stays off and, by the owner's choice, Find skin marks is hidden
(`PHOTO_MARKS_FIND`).

## Parked items measured on labelled photo sets (13 Dec, after 7.90)

Downloaded with the owner's yes, each in its own folder with hashes, and deleted after measuring. Run on a scratch
tracker; the photos went in through the picture route and were read as the photo dialog reads a photo.

**Skin tone, darker skin.** Google's Monk Skin Tone Examples (research use only, not for training models): 130 photos
of 19 people, six or seven each, read out of the 5.6 GB zip by byte ranges. Each person has one Monk tone; the bands
taken as the game's tones were Monk 1-3 as 1, 4-5 as 2, 6-7 as 3 and 8-10 as 4.

| Photos | n | Tone right | Within one | Correlation, Monk and tone |
|---|---|---|---|---|
| All | 130 | 34% | 64% | 0.18 |
| Facing the camera, well lit | 61 | 41% | 72% | 0.38 |
| Head down (the set's "frontal") | 37 | 19% | 54% | -0.12 |
| Poorly lit | 38 | 29% | 47% | 0.08 |

The best raw measures, on well-lit photos facing the camera, were the segmenter's skin (L*, correlation 0.69) and the
cheeks' tone angle (ITA, 0.71). Tone cut-offs fitted on either half of the people did no better on the other half
than the current reader (24% and 54% right, against 24% and 54%), so the reader stays. The Ebony test skin was
suggested 20 times: 19 in poorly lit photos, 12 of them for Monk 7 or lighter. Well-lit faces never read darker than
L* 33, so `CUSTOM_SKIN_MIN_L` (30) now keeps custom skins out when the face reads darker: one suggestion in the 130,
Monk 9 in good light. Neither the photos' brightest white nor their background brightness told dim photos apart.

**Hairstyle length.** 274 FairFace portraits (CC BY 4.0, the 1.25-margin crops, 448 pixels) of adults with hair not
gathered, labelled by Microsoft's Hairmony (research use only): 90 short, 35 chin, 69 shoulder, 80 longer. Length is
how far the outline reaches below the chin, beside the face, in face heights; cut-offs set on the tuning half.

| Length from | Correlation with the label | Right on the held-back half | Within one |
|---|---|---|---|
| The picked style's outline | 0.86 | 71% | 97% |
| The photo's hair outline | 0.79 | 73% | 94% |

Of the misses on the held-back half, 16 of 30 shoulder-length were taken as longer: the grid ends 0.28 face heights
below the chin, so shoulder and longer hair look the same there. Not changed.

**Body shape.** Amazon BodyM (CC BY-NC 4.0), test sets A and B: 487 people, one front and one side outline each, with
height and weight. Width of the outline at each height and its area, for its height, against the body mass index:

| Measure | Correlation with BMI |
|---|---|
| Front outline's area | 0.85 |
| Front width at 42% of height (waist) | 0.85 |
| Side width at 42% | 0.82 |

A straight-line fit on half the people (263), judged on the other half (224, 28 with a BMI of 30 or more): front area
alone, mean error 2.2 BMI points, 18 of 28 heavy people found at a cut of 30, 8 wrongly called heavy (all BMI 25-30);
front and side together, mean error 1.8, 22 of 28 found, 10 wrong (all 25-30). Not built: these outlines are people
standing arms out in tight clothes, and no labelled everyday full-length photos are at hand to check against.

**Skin marks, learned finder.** Hugging Face "skin-problem-detection-demo" (YOLO26n, CC BY 4.0, 9.8 MB ONNX; classes
mole, acne, rosacea, wrinkle) runs in the page with the ONNX Runtime Web already vendored (640 x 640 letterboxed
input, 300 boxes out). On ten of the skin-tone portraits it found nothing but two wrinkles. Measured on the Roboflow
"Facial condition detection" v2 set (CC BY 4.0, downloaded by the owner, deleted afterwards): its 186 photos left as
taken (valid and test; the training part is flipped and recoloured copies), 115 moles, 114 scars, 79 bruises, many
of them close-ups. A mole counted as found when a box's centre fell in its labelled box or the other way round; a box
on a labelled scar or bruise counted as neither.

| Counted as a mark | Confidence | Tuning half (56 moles, 96 photos) | Held-back half (59 moles, 90 photos) |
|---|---|---|---|
| Its mole class only | 0.25 | 1 found (2%), 0.10 false per 5 photos | 5 found (8%), 0.17 false per 5 |
| Mole, acne and rosacea | 0.10 | 17 (30%), 4.06 false per 5 | 20 (34%), 4.44 false per 5 |
| Mole, acne and rosacea | 0.20 | 8 (14%), 1.15 false per 5 | 16 (27%), 1.00 false per 5 |
| Mole, acne and rosacea | 0.35 | 6 (11%), 0.26 false per 5 | 10 (17%), 0.11 false per 5 |

None of the moles under a tenth of the picture's width was found by its mole class. Asked for: 80% found and no more
than one false mark in five photos. **Not adopted**; Find skin marks stays hidden. The finder is quiet (few false
marks) but misses most moles and calls the ones it sees acne or rosacea: it was trained on close-up skin photos, as
its card says.

**Photos from other angles (13 Dec 2026).** The photo window takes up to five more photos of the same person, each
marked face on, angled, side or back (read from the photo's turn, changeable). Each photo that shows the face is
compared with the plain head drawn at its own turn and wearing its own expression; the moves it asks for are joined
with the face-on photo's, weighted by how well that turn shows each direction (sideways from the front, depth from the
side). Back photos, and any photo, can be picked for hair and clothes.

Drawn game Sims (24, slider settings known, 4.83 mm mean error from one face-on picture):

| Extra pictures | Mean error |
|---|---|
| Turned 0.5 and -0.9 rad | 4.83 mm (no change) |
| Two near face on, a little up and down | 4.72 mm |
| Near face on and turned, mixed | 4.64 mm |
| Two near face on, smiling and laughing, each read with its own expression | 4.67 mm |
| The same, read with the first photo's expression (the old way) | 4.84 mm |
| Turned, read flat (2D only, either sign of turn) | 6.50 and 7.13 mm, left out |

Real photos, scored by whether the same person's two Sims (each from its own photos) come out closer to each other
than to anyone else's of the same sex, by slider distance. FEI face database (research use only, 36 people, all
photos taken in one sitting) and Labeled Faces in the Wild (36 people with 8 or more photos, taken on different days,
in different light, with different hair). Both downloaded with the owner's yes and deleted afterwards.

| Photos per Sim | Picked first | Mean rank |
|---|---|---|
| FEI, one face on | 24 of 36 | 3.6 of 24 |
| FEI, face on and two at about 25-45 degrees | 30 of 36 | 1.8 of 24 |
| FEI, face on and a second face on, smiling or dim (own expression) | 16 of 36 | 3.9 of 24 |
| The same, the old way | 14 of 36 | 4.0 of 24 |
| LFW, one photo | 6 of 36 | 10.5 of 27 |
| LFW, three photos from different days | 9 of 35 | 7.0 of 26 |

(The LFW and FEI angle runs used the first photo's expression for all; the own-expression reading came after.)
**Adopted:** other angles in the fit (weights 1, depth 2), each photo's own expression. Turned photos help most; an
extra face-on photo helps when it's plain and well lit, and not when it's smiling or dim, so the window's hint asks
for turned photos. Photos taken years apart still help. The flat reading was left out.

## Photo window round 2: sex, weak photos, light colour, hair from turned photos (13 Dec, after bc0e629)

Labelled photo sets downloaded with the owner's yes into their own folders and deleted after measuring; run on a
scratch tracker, each photo read as the photo window reads it.

**Sex from the face.** 1,200 FairFace validation photos (CC BY 4.0, ages 10 and up, all seven of its ethnic groups).
A straight-line rule (logistic regression, L2 0.03) on SFace's 128 features made unit length, fitted on 600 and
judged on the 539 others where a face was found:

| Said when it's at least | Photos it speaks for | Right |
|---|---|---|
| 50% sure (always) | 539 (100%) | 81% |
| 70% | 356 (66%) | 89% |
| 80% | 224 (42%) | 94% |
| 90% | 81 (15%) | 99% (80 of 81) |

At 80% the groups ran from 30 of 35 to 30 of 30 right; teenagers (10-19) were the weakest, 17 of 22. **Adopted** at
90%: a wrong guess is worse than none, and Sex can be changed. Smiling, dim or tilted photos are mostly left alone.

**Light colour from the skin's shine.** 380 Monk photos (19 people, up to 10 well-lit and 10 poorly lit each, no
masks; shrunk to 1,600 pixels to fit the picture limit), 367 with a face found. Tone bands as in the last entry.

| Photos | Reading | Tone right | Within one | Monk and tone | Each person's spread (Lab) |
|---|---|---|---|---|---|
| Well lit (184) | as now | 43% | 74% | 0.37 | 9.8 |
| | shine, half | 45% | 72% | 0.31 | 11.3 |
| | shine, full | 43% | 73% | 0.29 | 14.2 |
| Poorly lit (183) | as now | 26% | 49% | 0.26 | 11.6 |
| | shine, full | 30% | 51% | 0.30 | 12.5 |

The gap between each person's well-lit and poorly lit skin stayed 31 (Lab) every way, and the game hair colour was
the same in all their photos for 5 of the 19 people every way. **Not adopted** (`PHOTO_SHINE_WB` off): poor light
is mostly darkness, not colour, and the shine moves well-lit faces about. A Known issue says to choose the tone.

**Hairstyle from turned photos.** The server now draws each style's outline turned round the head's middle, as the
page draws a turned head. A first try found the Sim's own style almost never (1 of 167 first): the turned head map
kept the face-on drawing's scale and middle, and the outlines' meshes run the other way across from drawHead's, which
face on hides (the box is nearly centred) but turned needs the box and middle mirrored. Fixed, on 60 drawn game Sims
(their own hair, 0.6 radians):

| Picture | Own style first | In the top five |
|---|---|---|
| Face on | 22 | 35 |
| Turned only | 3-5 | 14-15 |
| Face on and turned together | 20 | 32 |

**Not adopted** in the window (bench only): a turned picture shows less of the hair's outline. The turned outlines
and each photo's hair outline (kept in the photo Sim's `look`) stay for custom hair made from photos later.

**Weak extra photos** (blurred, dim, small or smiling, read from the face's light, sharpness, size and expression)
get a note on their card. Counting them for less (`PHOTO_MORE_Q`) is built and off: not measured, as the FEI set
had been deleted.

**Hair colour made from the photo** is now worn by the photo Sim as soon as it's made (the recolour's family as
their custom hair colour).

## Phase 4b, group 1: colour reading (items 20-25; 15 Dec, after 7.92)

Measured on a scratch tracker (the Legacy copy's Belladonna Cove). Labelled photos: 380 of Google's Monk Skin Tone
Examples (research use only; 19 people, up to 10 well-lit and 10 poorly lit each, no masks, read out of the 5.6 GB zip
by byte ranges into their own folder and shrunk to 1,280 pixels; deleted after measuring), 367 with a face found.
Tone bands as before (Monk 1-3 Light, 4-5, 6-7, 8-10 Dark). The tuning half is the people with even subject numbers,
the held-back half the odd ones. Drawn exams: the colour exam (`StudioBench.colours`, seeds 4242 to tune and 777 held
back) and, for light, `StudioBench.coloursVariants` with harder light (`hard`: exposure 0.45-1.5, warm or cool cast up
to 0.3) and each face lit from a random side (`side`). Scored by `tools/studio_colours.py set` and `variants`.

**Hair from its middle tones (items 24-25).** The hair's pixels between the 30th and 70th brightest (past shadow and
shine), against the game's four read the same way (`GAME_HAIR_LAB_MID`: the tuning exam's means, 240 drawn Sims).
The Monk set has no hair labels, so the real-photo measure is steadiness: each person's share of their photos in
their most common reading.

| | Exam, tuning (237) | Exam, held back (233) | Monk tuning, well / poorly lit | Monk held back, well / poorly lit |
|---|---|---|---|---|
| Darker half (as released) | 223 right | 222 | 0.75 / 0.80 | 0.77 / 0.74 |
| Middle tones | 225 | 223 | 0.80 / 0.78 | 0.85 / 0.78 |

**Adopted** (`PHOTO_HAIR_MID`): steadier on both held-back groups, the exams no worse. F4 (nine of the bench
portraits in `downloads\golden-portraits`, 3 rounds, no likeness search, so each run repeats exactly): eight of the
nine Sims came out byte-identical; the bearded man's hair went from black to brown. F4_RESULT
When none of the game's four is near (more than `HAIR_FAR`, 19, from the nearest: the tuning exam's 95th percentile;
17.4 held back; 27 of 367 Monk photos) the Colours tab says so and points to Hair in the photo's colour.

**The best-lit photo leads (item 22).** With several photos, the colours are read from the one whose face is
brightest (`photoQuality`'s light), unless the first is within `LEAD_MARGIN`. In each person's mixed pairs (one
well-lit, one poorly lit), the brighter face was the well-lit photo 95% of the time. On every ordered pair of one
person's photos (first photo, extra photo):

| Margin | Tuning: right, first only / best-lit leads | Within one | Held back: right | Within one |
|---|---|---|---|---|
| 0 | 0.456 / 0.489 | 0.645 / 0.707 | 0.211 / 0.249 | 0.568 / 0.676 |
| 10 | 0.456 / 0.492 | 0.645 / 0.711 | 0.211 / 0.251 | 0.568 / 0.671 |
| 20 (chosen on tuning) | 0.456 / 0.499 | 0.645 / 0.716 | 0.211 / 0.248 | 0.568 / 0.666 |
| 30 | 0.456 / 0.500 | 0.645 / 0.713 | 0.211 / 0.239 | 0.568 / 0.658 |

**Adopted** (`PHOTO_COLOUR_LEAD`, margin 20): on the held-back pairs, right 21% to 25% and within one 57% to 67%. A
clicked white point keeps the first photo leading. The Colours tab names the photo the colours came from.

**A clicked white or grey (item 21).** The drawn exams' backdrop (grey before the light) stood for the clicked spot.

| Hard light, side lit, 120 Sims | Tuning (4242): tone / hair / eyes | Held back (777) |
|---|---|---|
| As released | 0.558 / 0.750 / 0.625 | 0.508 / 0.742 / 0.758 |
| Its colour taken out of everything (`cast`) | 0.500 / 0.858 / 0.708 | 0.533 / 0.833 / 0.825 |
| Taken as white, brightness and all (`white`) | 0.467 / 0.758 / 0.858 | |
| Hair and eyes by its colour, skin as before (`hairEyes`) | 0.558 / 0.858 / 0.708 | 0.508 / 0.833 / 0.825 |

**Adopted** as `hairEyes` (`PHOTO_REF_MODE`): it lost skin tone on the tuning half when the skin was evened too, and
taken as white it guesses the brightness of something that may be grey. Real photos with a known white or grey
weren't at hand, so this rests on the drawn exam.

**Colours under the photo's own light (item 20).** Built (`litTones`, `litTone`): the game's four tones drawn on the
average face, lit from ahead and from either side, read area by area as the photo is; the photo's light colour and
brightness from the whites of the eyes (and colour from a clicked white); the nearest tone and side across the nine
skin areas wins. Without a clear white the light can't be told from the skin, so it applies only when the whites
are seen clearly (21% of well-lit Monk photos on the tuning half, 11% held back, 2-3% poorly lit).

| | Monk tuning, well lit: right / within one | Held back, well lit | Hard drawn exam, tuning / held back: tone |
|---|---|---|---|
| As released | 0.52 / 0.73 | 0.28 / 0.74 | 0.558 / 0.508 |
| Lit like the photo | 0.49 / 0.77 | 0.28 / 0.74 | 0.567 / 0.525 |

**Not adopted** (`PHOTO_LIT_TONES` off): it changed 9 of 367 photos and nothing on the held-back half; on drawn Sims
it gained under two points. Darkness in a poorly lit photo still reads as darker skin.

**The photo beside the chosen colours (item 23):** the Colours tab shows the photo's cheek, hair and iris beside the
colour chosen for each (the game's colour as Studio draws it, or the custom item's), with the note that light in the
photo can make them look different. Not measured: it's a check for the player.

**Faces, babies and pets unchanged:** no Python changed in this group (face3d.py, the babies and pets are as in
7.92), so face_regress has nothing to compare. In the page, `drawHead` without a light draws as before
(`test_draw_head_unchanged_without_a_light`), and on F4 eight of the nine Sims came out identical. Checked by hand in
the photo window: the cheek, hair and eye crops, a click on a grey T-shirt (eyes and hair read again, the hint says
so) and Forget the white point (back to the first reading).

## Phase 4b, group 2: likeness (items 9, 8, 10, 11, 12, 13, 14; 15 Dec)

**Item 9, an eye colour from the photo:** **Eyes in the photo's colour** (under In the game, once saved) opens Make
for the game on the game's eye colour nearest the photo, in the photo's iris colour; when it's put in the game the
photo Sim wears it (`eyeg`, the new overlay's family). Not offered when the iris was too dark to read (lightness under
12, already read as dark brown). Tried on the scratch copy: made, listed under Eyes by its name, worn. Found on the
way: the maker let its start go once used, so "they wear it" never ran for **Hair in the photo's colour** either
(13 Dec); it now goes by the item it was started on. Not measured: the colour is the photo's own, as read for the
Colours tab.

**Item 8, brows:** each brow is laid on a grid along its own landmarks (24 along, 12 across, darkness against the skin
above and below, less its mean, length one), and the game's three brows are drawn on the photo Sim and compared with
the photo's by correlation. Exam on drawn Sims (random faces, tones, hair colours and sexes; the choices drawn on a
plain face, so not the answer itself; nothing tuned, so both seeds are held back):

| Seed | Brow pick | Combed every time (before) |
|---|---|---|
| 4242 | 34 of 45 | 15 of 45 |
| 777 | 35 of 45 | 15 of 45 |

Most misses are Thin read as Combed. F4 (nine portraits, 3 rounds): six Sims changed brows, SFace 0.168 -> 0.169,
FaceNet 0.137 -> 0.139. **Adopted** (`PHOTO_BROW_PICK`; off since 27 Dec, round 7). A brow the player picked from Downloads stays. "Make one":
**Brows in the photo's colour** recolours the chosen brow in the photo's brow colour (its darkest third), and the Sim
wears it; brows were already made and tested in the game in Make for the game's stage 2 (12 Dec), so it's on.
Custom brows from Downloads aren't drawn as choices: there were none on the scratch copy to measure with.

**Item 10, facial hair by outline (not adopted):** a 20 by 16 grid of darkness over the lower face (cheek to cheek,
from under the nose to below the chin), compared with the eight choices (none, four stubbles, beard, goatee,
moustache) drawn on a plain face. Drawn men, 48 per seed:

| Seed | Today's suggestion | Outline | Outline + darkness (k 0.5, tuned on 4242) |
|---|---|---|---|
| 4242 (tuning) | 29 | 28 | 31 |
| 777 (held back) | 29 | 32 | 33 |

The gain is all light stubble that today's suggestion leaves out on purpose (fitted on 63 labelled men so that no
clean-shaven man is given facial hair). Where today's suggestion finds facial hair, its choice is right 46 of 48 times;
the outline's 38. Kept as it is.

**Item 11, marks by a click:** under Extras, choose Mole, Freckles, Scar or Birthmark, then click it in the photo.
The mark is sized as a share of the face (mole 2.2%, freckles spread over 8%, scar 8% by 0.8%, birthmark 7% by
4.5%), coloured from the darkest quarter round the click (a birthmark from the whole patch) and moved to the Sim's skin
as found marks are, then laid on the head by the same code (`marksOnHead`), listed with a tick box. Tried on the
scratch copy: a mole on the cheek is listed as "Mole, right cheek" and passes the saved-form check. Not measured: the
player places it.

**Item 12, age lines:** measured first on FairFace's validation set (CC BY 4.0, 224 by 224): 150 faces per age band
from 20-29 to 70+, 859 found, halves by row. Fine detail (each pixel against its 3 or 5 pixel mean, eye span scaled to
60 pixels) in the crow's feet, under the eyes, the nose-to-mouth lines and the forehead, from YuNet's five points:

| Measure | Rank correlation with age, tuning / held back | Twenties against over 60 (AUC), held back |
|---|---|---|
| Under the eyes | 0.245 / 0.224 | 0.68 |
| All four areas | 0.237 / 0.161 | 0.63 |
| Forehead | 0.302 / 0.171 | 0.61 |

Too weak to set a strength from (0.5 is a guess), so the photo doesn't set them. Built instead as the player's choice:
**Age lines** under Extras with Light, Medium or Strong, which are the game's own `uuface-aging1-3` (research R5: one
picture at about 0.37, 0.71 and 1 times, mean alpha up to 0.17 round the eyes, peak 0.8, dark brown), drawn at their
own layer 60 on adults and elders (`agel`). Put in the game leaves them out (`AGE_LINES_IN_GAME` off) until a Legacy
copy test. No change for Sims without them: the layer list is the same (tests), so faces, babies and pets are as before.

**Item 13, likeness round 6** (`Desktop\Claude\likeness-test-round6`, 41 questions, about 7 minutes; port 8806): nine
held-out portraits (b23 left out, its face wasn't found right in any version), today against the brows as before
Phase 4b and against sliders up to 1.5 (item 14), in pairs, and today and the wide sliders in line-ups. Pairs where two
versions gave the same picture are left out (b8, b11 and b14 chose Combed either way). Waiting for the owner's answers.

**Item 14, sliders past the menu range:** the wide run went past 1 on five of the ten portraits (one to 16 sliders
each). Not adopted until round 6 favours it and an in-game test on the Legacy copy shows the game drawing such a face
right (the photo limit stays 1).


**Lipstick and facial hair suggestions from custom items (Phase 4b, group 2).** How an item shows on a photo is learnt
from the game's own: each game lipstick's and facial hair's texture, read as custom ones are (`custom.game`; facial hair
per area, upper lip, chin and jaw, `_tex_areas`, the boxes placed from the game's beard textures), against its seen
change (makeup.json), per skin tone and channel, as c1 x alpha x colour + c0 x alpha. Left out one at a time:

| | Seen change predicted within (median / 90%) | Nearest other item | Right item named |
|---|---|---|---|
| Lipstick (26, one left out) | 2.3 / 5.3 | 7.3 | 103 of 104 |
| Facial hair (7 styles x 5 colours, a whole style left out) | 6.5 / 16.5 | 6.4 | 111 of 140 |

Adopted: a custom lipstick takes the suggestion when it's closer than the game's best (the same 10-unit and
not-bare rules); a custom beard or stubble must also beat the game's best by 5 units, as None must. Tried on the scratch
copy with a Studio-made blue goatee: chosen for a reading made from its own prediction, not for the game goatee's, and
a real photo (b5) still gets the game's goatee. Nothing changes for players with no custom lipstick or facial hair.

**Glasses and jewellery as a new kind in Make for the game (Phase 4b group 2).** The game keeps them as mesh
overlays (XMOL, 0x0C1FE246) in its Skins packages: read on the Legacy copy, 1,312 shown Sims' ones, 116 of subtype 5
(base game glasses and earrings, no outfit) and 1,196 of subtype 8 (the packs' jewellery, outfit 32), 1 to 3
overrides each naming the material of one group of meshes (frame, lens, earring...), lists of 4 to 11 parts with a
fixed empty third slot. `studio/accessories.py` makes a colour as makeup.py does (new texture and material for each
override but lenses, the overlay with the game's every value but name, family, creator and pack, its list with the
materials swapped, the game's catalogue entry); `cc_check.check_xmol` holds a made one to the game's values per
subtype. Textures are read from the game's 3D packages directly (3D faces' index leaves these out). Of the 1,050
overlays with a catalogue entry, 394 have a coloured texture to change (most of the packs' rings and studs are metal
coloured only by a reflection map: not offered); on the scratch copy 389 of the 394 make a file the checker passes.
Switched off until the Legacy copy test (PARKED). Tests: test_accessories (6).

**Face details as a made make-up layer (Phase 4b group 2b, items 11 and 12's route into the game).** Read on the
Legacy copy: the game's ten blushes (subtype 6, layer 20) include five made for one skin tone only and one face paint;
the plain base game blush `uuface_makeup` (every tone, children to elders) is the one copied. Its texture is 512 by
512, the face's own layout, so the details picture (the game's age lines at the chosen strength, then the marks layer
Studio draws, both laid at 512) needs no moving. On the scratch copy a photo Sim with a mole, freckles and Medium
age lines made a 352 kB file the checker passes; the picture was checked by eye. Not measured for likeness: it carries
what the player already chose into the game. Off until its Legacy test (PARKED). Tests: test_makeup.FaceDetails.

**Face shape beyond the sliders (Phase 4b group 2b).** After the slider rounds, the fitted face is drawn, its points
found as the photo's were, and what's still off at each point (the person's own difference from the average adult,
as the sliders aim at) is made into a shape on top: the step at each point's texture place, times a gain, added to the
shape so far, smoothed over the neighbouring points (a Gaussian of `extraSpread` in texture units), depth counted 0.3,
held within 4 mm; laid on every head point by a Gaussian of 0.035 faded where there are no points; the round whose
drawn face came closest is kept (round 0 is the sliders alone, so it never comes out further than without). No
likeness search, 3 slider rounds, F4's judges, the identity margin against the other photos of the same sex.

| Run | Tuning 9: SFace / FaceNet | Margin | Held-back 10: SFace / FaceNet | Margin |
|---|---|---|---|---|
| Sliders alone (today) | 0.169 / 0.139 | +0.061 / +0.089 | 0.142 / 0.155 | +0.019 / +0.112 |
| Shape, gain 1.5, spread 0.06, 3 rounds | 0.174 / 0.146 | +0.059 / +0.088 | | |
| Shape, gain 2, spread 0.06, 5 rounds | 0.176 / 0.148 | +0.059 / +0.089 | 0.145 / 0.151 | +0.022 / +0.103 |
| Shape, gain 1.5, spread 0.1, 4 rounds | 0.175 / 0.139 | +0.062 / +0.086 | | |

Not adopted: on the tuning half it falls short of F4's "better" (both up 0.01), and on the held-back half FaceNet and
its margin fall. The drawn face's point gap moves by a few hundredths either way from round to round whatever the gain,
so the face points don't show what the sliders miss clearly enough to shape it. Held back as `PHOTO_EXTRA` (bench
`extra`, `extraGain`, `extraSpread`, `extraRounds`); a 3D face model from the photo was tried next (below), with no clear gain either.
Checked: the shape moves the head points it's put on (a single place moved its own point most, 2.7-2.9 mm). Tests:
test_photomatch.ExtraShape.

**3D face model from one photo: FaceVerse_v4 and HRN trials (Phase 4b group 2b, measuring only).** FaceVerse_v4
(its ResNet-50 reading a 156-number identity shape from the photo, cropped by the page's own face points as its
pipeline does) was run on this PC from its own downloads folder, never the repo; each portrait's identity shape at a
neutral expression, face on, gave MediaPipe's 468 points through the model's own point list, and the average person
was the mean of the tuning portraits' shapes for that sex (as `photo_average_moves.json` is made). Bench hook
`pointsFor` (measuring only); its moves stand in for the photo's own, with the expression the Sim is drawn with added
back so the draw-compare-adjust rounds compare like with like. Same bench as the extra shape (3 slider rounds, no
likeness search, F4's judges, identity margin).

| Run | Tuning 9: SFace / FaceNet | Margin | Not worse | Held-back 10: SFace / FaceNet | Margin | Not worse |
|---|---|---|---|---|---|---|
| Photo's own points (today) | 0.169 / 0.139 | +0.061 / +0.089 | | 0.142 / 0.155 | +0.019 / +0.112 | |
| FaceVerse's points instead | | | | 0.125 / 0.110 | +0.008 / +0.061 | |
| FaceVerse's depth only, the photo's across and up | 0.179 / 0.139 | +0.072 / +0.086 | 4 of 9 | 0.147 / 0.163 | +0.024 / +0.122 | 6 of 10 |

Not adopted. FaceVerse's whole shape in place of the photo's points is clearly worse (its identity space is built
from East Asian scans and reads every face towards it; its points are smooth where the photo's show the person). Its
depth alone is no worse on average, but the halves disagree (the tuning half gains on SFace only, the held-back half
mostly on FaceNet, from two portraits), and fewer than 7 of 10 are no worse: within the spread a changed fit path
gives. So no clear gain, and its model files' missing licence isn't put to the owner. HRN wasn't run: it needs
pytorch3d, nvdiffrast and a TensorFlow face parser, built and tested only on Linux with NVIDIA's CUDA, and rests on the
Basel Face Model, which needs a licence agreement to download; its gain over a plain 3D face model is fine detail
(wrinkles, pores), which the sliders can't take and the extra shape above showed face points don't carry. Downloads
deleted after measuring. Tests: none (bench only).

## Phase 4b, group 2c: closer custom content online (15 Dec)

**Which picture model ranks Mod The Sims' cover pictures against a photo (re-measured, as the plan asked).** 159 cover
pictures from Mod The Sims' Sims 2 listings, read at the pace its robots.txt asks (31 s a request): hair (forums 372
and 374, 50), everyday clothes (359 and 353, 51) and glasses (379: 36 from its newest two pages, then 22 more from
pages 3 to 22 kept by title, since that listing is mostly nails, jewellery and masks: 1 glasses item in its newest 36).
89 were labelled by eye (hair length and colour; clothes type and colour; glasses thin, thick or sun, and colour); the
other 70 (two Sims in one picture, children, hats, nails and the like) stay in as pictures that never count as a match.
Against them, 62 crops of the earlier labelled photo sets (hair, glasses and top, placed round the face box): a cover
picture matches a crop when it has the same length, style or type and shares a colour. Pictures padded square with
grey, nothing cut off. "Centred" takes away each side's average first; here each kind is centred by the other kinds'
averages, so the figure isn't flattered by the set it's scored on. Top 5: crops with a match in the five closest;
chance: the same for five picked at random.

| Model | Hair top 5 (of 20) | MRR | Glasses top 5 (of 23) | MRR | Clothes top 5 (of 13) | MRR |
|---|---|---|---|---|---|---|
| Chance | 5.7 | | 4.1 | | 3.0 | |
| SigLIP 2 B/16-224, plain | 10 | 0.32 | 13 | 0.35 | 6 | 0.31 |
| SigLIP 2, centred | 12 | 0.40 | 12 | 0.31 | 10 | 0.48 |
| **SigLIP 2 with 8-bit weights, centred (adopted)** | **12** | **0.40** | **11** | **0.31** | **10** | **0.48** |
| nomic-embed-vision 1.5, centred | 10 | 0.27 | 8 | 0.20 | 8 | 0.43 |
| nomic-embed-vision 1.5 8-bit, centred | 9 | 0.26 | 11 | 0.27 | 6 | 0.35 |

SigLIP 2 still leads, so it's kept: 33 of 56 crops have a right match in its five closest (59%, chance 23%). Its
picture half was made into ONNX here (timm's model from Google's own weights; the same results as the original,
cosine 1.00000), then its weights stored in 8 bits (MatMulNBits, block 32: the sums stay in full precision; 107 MB,
0.9999 alike to the full model on every picture, while ONNX Runtime's usual 8-bit gave 0.80-0.91 and 4-bit 0.97). In
Studio's own ONNX Runtime Web (1.31.1, one thread) it loads in 0.3 s and takes about 1 s a picture, using 420 MB
(the full model 1.4 GB). The averages it centres by are kept in `online_means.json` (from all 62 crops and 159
pictures). Ranking 50 pictures took about a minute the first time (each picture's numbers are kept for the session).

**Built; switched on 15 Dec 2026 (`ONLINE_ON`, `PHOTO_ONLINE`)** once release "models-1" was published: Get the
model fetched it from the release's real address (107,147,842 bytes, SHA-256 a090e1c6...b4a6dd, nothing partial left)
and Find online then read Mod The Sims, LeeFish and the Internet Archive in the page and ranked the 71 hairs with it. Find online… beside Hairstyle and Clothes in the photo window
(and Find glasses online… when the photo shows glasses) opens a panel in the window: Look on Mod The Sims reads the
listings for the Sim's sex (`studio/online.py`: robots.txt first each time, 31 s between listing pages, 2 s between
cover pictures, kept a week; glasses by title), the page ranks the cover pictures against the item's part of the photo
and lists the ten closest, each linking to its page; Add runs the usual Add from Mod The Sims steps in the panel (its
download checks, the Phase 4c gate, Install and the Custom content page's Undo). The other places the owner approved
are listed with why they aren't searched. Checked in a scratch tracker with the finds seeded from the measuring set and
the network stubbed: the panel draws, ranks (dark long hair first for a photo with dark long hair), and both Add and
Look fail with plain messages. The model is fetched once from the tracker's own GitHub release "models-1" (owner, 15
Dec 2026), kept only if its size and SHA-256 match, credit in `vendor/onnx/LICENSE-siglip2.txt`. Waiting: that release
to be published; searching LeeFish, the Internet Archive and Around the Sims 2. Tests: test_online, StudioRoutes.

**Block B: trying the closest three on before keeping one (built, switched off with the rest).** Try the closest 3 on
them gets their downloads into a holding folder (`<studio>/online/trial`, never the game's; at most 4 files a page and
150 MB a try, files named for the Sim's age and sex and meshes first, all at Mod The Sims' 31 s pace), unpacks them
with the Add steps' guards, leaves out any the deep check finds damaged, and reads them into a trial index: a copy of
the 3D index with the trial packages laid on last, as Downloads are (`face3d.overlay_index`), drawn by a trial planner
with its own model, textures, lists and texture ids (`t<try>-...`). The shared index, its files on disk, the main
planner's caches and the main model's meshes are never changed (tests: test_online.Overlay). The three are then
ranked by Find the closest's own hairstyle and outfit searches, limited to them; Wear draws one on the Sim, Keep runs
the usual Add (checks, Install, the record and Undo) and puts the kept one on; closing puts back what they wore unless
the worn one was kept, and empties the holding folder (as does the next start). Saving waits while they wear one not
kept. Measured on the scratch copy against the real Mod The Sims, for a photo of a woman with long dark hair:

| Hair, the three closest cover pictures | Packages | On the Sim in 3D |
|---|---|---|
| Anne Hair | 5 | 66% alike, first |
| Alicia Hair | 21 | 58% |
| Sue Hair (V2) | 18 | 47% |

The 3D order kept the cover pictures' order. Anne Hair was kept: 5 files in `Downloads\Sims 2 Tracker
downloads\Anne Hair`, "Checked: nothing wrong found". The shortlist's top-5 rate is block A's (33 of 56). For clothes,
a head-and-shoulders photo can't be compared (they stay to wear, unranked) and the three closest dresses had no
everyday adult outfit: one was for children, one formal (its Qipao draws), and one's adult mesh is another download,
which the panel now says.

**Other places (built, switched off with the rest).** Look in other places too reads LeeFish's Sims 2 Bodyshop and
CAS galleries (Members Uploads and Leefish's own; its other download areas hold objects), the Internet Archive's
search API (single items: whole-site archives over 100 MB, collections and adult titles left out) and, for clothes,
Around the Sims 2's lists for the Sim's sex and age (the site moved to aroundthesims2.com; its "hair" is hair
colours, so it isn't read for hair). Each after its robots.txt (none at Around the Sims 2: no rules), 5, 2 and 3 s
between requests, kept a week, through a fetcher that goes to those sites only. LeeFish and the Archive name items
only by title, so hair, glasses and clothes are told apart by title words and items plainly for the other sex left
out. Their items join the ranked list with the site named and open in the browser (LeeFish's downloads need a
membership; none of them go through Add). Read for real on the scratch copy:

| Kind (woman, adult) | Mod The Sims | LeeFish | Internet Archive | Around the Sims 2 |
|---|---|---|---|---|
| Clothes | 59 | 30 | 80 | 28 |
| Hair | 58 | 8 | 5 | (not read) |

For the long-haired photo an Internet Archive hair recolour ranked third, between Mod The Sims' Alicia and Sue.
Found on the way: Downloads hair whose parts are named `casie_...` (as many creators name
them) was left out of Find the closest, as only the game's own Create-a-Sim copies should be; now only those are. The
first Wear after a try takes several seconds while the trial planner reads its textures.

## Phase 4b, group 3: skin tones of the player's own (items 15-19; 15 Dec)

**What a skin tone is in the game (read on the Legacy copy).** One SKIN record (0x4C158081, group 0x2C17B74A: age 63,
creator nothing, family `0000000N-0000-...`, flags 0, gender 3, genetic 0.1/0.3/0.6/0.9, name, preview empty, species
1, type "skintone") and the Create-a-Sim parts of type "skin" whose `skintone` names that family: faces and bald heads
for every age, the nude tops, bodies and bottoms, each list naming the game's model and shape and the tone's material.
Medium has 75 part names; 17 are left out of a copy (`_fried` electrocution and werewolf parts naming pack materials,
and the young adults' `_clone` repeats), so a made tone has 58 parts, 58 materials and 33 textures. A Body Shop tone
(SleepyTabby's Imperfection, Mod The Sims) was read for the rest: the parts keep the game's names and family, the
tone record gets a catalogue entry (BINX) whose list names the first part's model, shape and material, a 64x64 PNG
icon (IMG), the name (STR#), the built-in skin tones collection 0x0FFEFEFE:0x0FFE0008 (no file in the game) and the
record. Only the game's Zombie tone has one of its own. Genetic 0 (research r2) makes a Create-a-Sim Sim "pure": with
a game-tone partner their children always get it. On the scale, a baby gets any installed tone between its parents'
values, so a made tone can turn up in other families. A baby always gets one whole tone, never a mix.

**Built (`studio/skins.py`, switched off: `skins.ON`, `SKINS_IN_GAME`, SKIN in `cc_check.AWAITING_GAME_TEST`).**
Make for the game gains Skin tones: start from one of the game's four, a photo Sim's skin (from the nearest game tone)
or a colour from a photo. Every texture's lightness is scaled and its colour moved to the chosen colour in Lab,
weighted by how coloured each texel is, so eye whites, teeth and greys stay the game's. Children: Not genetic (0, the
default) or On the scale (the colour's lightness placed among the four game faces' afface-s1..s4, 0.1 to 0.9, shown
in the page). `cc_check.check_skintone`, `check_skin_part` and `check_icon` hold a made one to the game's values: one
tone a package, its own family, faces for every age, parts only for that tone, the icon a 64x64 RGB PNG and the
catalogue entry the built-in collection's. Made from Medium on the scratch copy: 15.8 MB, passes every check with all
links in the game, about 65 s the first time (pure Python DXT) and 0.05 s again. Tests: test_skins (14), and
test_studio's skin tone routes. Wearing a made tone from Put in the game waits (PARKED).

## Phase 4b, group 4: hairstyles made to a photo (15 Dec)

**What a hairstyle is in the game (research r3, read on the Legacy copy).** Each colour's Create-a-Sim part (outfit 1)
and its list name a model (CRES), a shape (SHPE) and one material a group. The shape names mesh nodes (GMND), each
linking to its mesh (GMDC version 4: the opaque cap "hair" and the strand shells "hairalpha3" and "hairalpha5", every
point weighted to the head and hair bones). The far mesh is a second node: the later packs (EP9's A-line) list both in
the one shape; the earlier ones have a second shape named with "LOD15", which the model doesn't link and the game finds
by name. The game's 3D packages are each pack's `TSData\Res\Sims3D` or (later packs) `Res\3D`: 378 files, more than
the 3D faces index reads, so the maker reads them itself.

**Built (`studio/hairstyles.py`, switched off: `hairstyles.ON`, `HAIRSTYLES_IN_GAME`, CRES and GMND in
`cc_check.AWAITING_GAME_TEST`).** Make for the game gains Hairstyles, from a photo Sim only. The photo window now keeps,
with each photo's hair outline, the grids and box in the server's way round (`look.hair[].fit`). The style's shape is
made face on with D3's fit (`hair_shape_fit`), then from the most turned photo (0.6 radians or more) in that view after
the first (`turned_reshape`, `hairstyle_steps`); each step is kept only when the outline comes closer. The made style
copies the game's chain byte for byte with its own names (lower case, s2t_..., the far shape as the game looks it up)
and links, its mesh points and bounding points moved; bones, weights, groups, layers, shaders and materials stay the
game's, and every shown colour of the style at that age comes along. The checker takes a copied model or mesh node
only when it is one of the game's own apart from its names and links (`World.add_copied`: SHA-256 with link keys
zeroed and names cut to their endings), as the face-layout readers refuse it otherwise. Sharing carries only the steps
(the shape numbers, turn and centre), never the photo; the same steps remake the same bytes.

**Measured on the scratch copy.** A-line (EP9) reshaped to the long style's outline: face on 0.28 to 0.35 alike, turned
0.57 to 0.62, largest move 5.4 cm; passes every check with all links in the game; the planner's mesh and the GMDC's
points are the same 543; remade from the recipe alone, the same bytes. Of the game's 140 adult styles (one a model),
126 make and pass, all with both levels of detail; 10 fail the checker as their plain recolours do, 2 have no
catalogue entry, 1 has no model in its list, 1 isn't named after its model, and the top hat and crown need materials
of their own. Tests: test_hairstyles (13), and test_studio's hairstyle routes. Found on the way: group 3's except
clauses nested the accessory and skin tone errors in a tuple, so a skin tone error was a server error rather than a
message (not released; fixed, the skin tone route test now checks the message).

## Likeness round 6's answers, and round 7 (27 Dec 2026)

**Round 6** (41 answers): before Phase 4b's brows against today's 5 to 1; before against sliders to 1.5, 5 to 3 and one
"Can't tell"; today against sliders to 1.5, 6 to 2. Bradley-Terry: before 1.50, today 0.90, wide 0.60. Line-ups: today 7
of 9, wide 6 of 9 (chance 20%). **Sliders past the menu range aren't adopted**: the photo limit stays 1. The brows were
left open: six pairs is too few, and the owner couldn't turn the faces to see them.

**Round 7, brows only** (its folder and round 6's were deleted on 27 Dec, on the owner's yes): 30 pairs from
66 portraits, answered 27 Dec (below). Both Sims of a pair are one fitted face, drawn with the brows chosen by shape (25
Bushy, 5 Thin) and with Combed, at nine turns from -60 to 60 degrees that the page turns together
(`tools/likeness_test.py`, a list of pictures after a Sim's own). Left out: portraits whose choice was Combed anyway (25), and
from the photo alone, brows that can't be judged. The rule was set first: a win is a two-sided sign test under 0.05 on
the answers that aren't "Can't tell" (21 of 30). Before winning puts Combed back; no change to the brows until then.

**Round 7's answers: a tie.** 15 to 15, no "Can't tell", in under two minutes (middle answer 3.6 seconds); the owner said "they looked
identical to be honest". The pictures do differ. Bushy 14 against Combed 11; Thin 1 against Combed 4; men 10 to 5 for the brows chosen by
shape, women 5 to 10. None of these passes the rule, and they were looked at afterwards, so nothing is read into them. By
the rule the owner chose: "Yes, back to Combed". `PHOTO_BROW_PICK` is off for the release after 8.87; the brow colour is still read.

**Round 7's first answers don't count.** The owner said afterwards: "I didn't realise we were looking at eyebrows, I thought it was the
browline". The browline is the same on both Sims of every pair, so the tie says nothing about the eyebrows. The round is
set up again with a question that says so. The change to Combed isn't released, and waits for the second go. Round 6's remark about brows
being hard to check may have meant the browline too.

**Round 7 taken again, on the eyebrow hair (27 Dec): Combed wins, 23 to 7**, no "Can't tell" (two-sided sign test 0.005; 21 was needed).
Against Bushy 19 to 6, against Thin 4 to 1; women 13 to 2, men 10 to 5. The exam on drawn Sims (34 and 35 of 45 right) didn't carry
over to people's photos. `PHOTO_BROW_PICK` stays off, settled.

## Skin tone and hair colour from the whole face (1221, 27 Dec 2026)

**The fault.** Photo Sims' skin came out up to three tones wrong: shine on dark skin was taken as skin (and evening by the
whites of the eyes lightened it more), and pale skin in dim light reads the same as dark skin in good light. On 165 of
our portraits, labelled by hand, the tone was right 103 times (62%) and two or more out 24 times; hair right 120 of 160.

**What didn't help:** every rule on the pixels alone (the segmenter's skin, bands from shadow to shine, each side of the
face, the background; 50-58% right on faces left out), SFace's 128 features (49-58%), and rules fitted on drawn Sims alone (54%).

**What does:** OSNet-AIN, shipped since 0.75 to tell dancers apart. Its 512 numbers for the face and for the whole head
(each with a mirror image), with the pixels' own reading beside them, in a straight-line rule (`studio/web/photo_look.json`,
`wholeGuess` in photo_sim.js). Two tones that score within 0.1 are averaged. A third rule tells a drawn Sim, and leaves it to the
pixels: a rule fitted on people reads drawn Sims badly (26% right on the exam, the pixels 86%).

**Fitted on FairFace** (CC BY 4.0; 1,000 validation photos aged 10 and up, 920 with a face found and labelled by hand
by Claude), not on our portraits: they're Pexels', whose terms (clause 8, Oct 2026) forbid unauthorised machine learning use. Every
setting was chosen on FairFace faces left out of the fit (six parts). A first fit on 570 of them, few of them very pale, did no
better on our portraits than before (61%), which is why the rest were labelled.

| | Before | After |
|---|---|---|
| FairFace, left out: tone right / two or more out | 46% / 19.5% | 71% / 2.6% |
| Our portraits (165), through the page: right / two or more out / three out | 103 / 24 / 6 | 112 / 9 / 1 |
| Our portraits, hair right (of 160) | 120 | 129 |
| Drawn exam, seed 777: tone, eyes, hair | 86%, 95%, 94% | the same (all 330 of three seeds told as drawn) |

Right on our portraits before and after the averaging: light 70% and 69%, medium 55% and 70%, dark 48% and 59%. It takes about a third
of a second more a photo. The portraits were looked at four times along the way, but nothing was set by them.

**Limits.** The labels are one judge's, by eye. Still two or more out: a5, e7, e12, e28, e42, g20, g29, g55 and a1, mostly pale men
with dark beards read too dark. Brown hair is read as black more often than before (28 of 47 right, not 36), grey no better. e2,
bald, now comes out grey, not blond; it should be black. Not tried on screenshots from the game itself, only on Studio's drawings.
A custom skin or hair colour is offered only where the pixels and the whole face agree.

**Afterwards** (the twentieth check's 1293 to 1298, 1312 and 1316, 27 Dec 2026).
- The labels are in the project (`studio/tests/photo_colour_labels.json`; no photos), and `tools/studio_colours.py photos` and `labelled`
  read and score them again. Portraits: tone 110 of 164 right, 10 two or more out, hair 130 of 159 (the pixels alone 101, 21 and 120), within a
  photo or two of the table: no face was found in one this time. FairFace: tone 846 of 934 (423 by the pixels), hair 736 of
  794 (573), but it was fitted on those, so that only shows nothing broke. The fitting scripts are beside the photos in `downloads/fairface-colours/scripts`.
- For measuring in the page: `StudioScene.photoLook = false` reads by the pixels alone (`"keep"` also keeps the model's numbers in
  `raw`; `undefined` puts it back), and `StudioScene.wholeGuess(src, L, read, feats)` runs the rule itself, on numbers given to it if you like.
- Small faces: 116 of the portraits shrunk to 40, 24 and 14 pixels between the eyes' corners gave the right tone 79, 75 and 75 times
  (79 at full size; the pixels 67, 62 and 57) and hair 89, 85 and 74 of 111 (92; the pixels 83, 81 and 73), so there's no special case.
- Not measured: children under 10. FairFace has photos of them, left out of the 1,000 downloaded.
- Not mended: brown read as black, and some tones one or two out. It would take a new fit with more brown hair in it, never on
  the portraits. What's new now says to change them under Colours.
- Numbers the rule wasn't made for, and a face no tone fits, are now left to the pixels by a check, not by luck.
- Too bright: over a fifth of the face pure white is said by the photo, and no lipstick is suggested on skin lighter than L* 90. Both
  were set on 374 of FairFace's photos made up to 2.6 times brighter. A very dark photo already says it's dim.

**Fitted again on twice the photos** (1298, 1312 and children, 28 Dec 2026). 1,191 more of FairFace's validation photos, labelled the same way: 275 of
children under 10, 52 of bearded men. The rule now stands on 2,076 with a face found. Everything was chosen on faces left out (six parts, two or three draws).

| | The first rule | Now |
|---|---|---|
| The 1,191 new faces, never fitted: skin right / two or more out | 77.2% / 2.9% | 80% / 2.5% |
| of them under 10 | 78.5% / 1.1% | 83% / 1.1% |
| of them bearded men (51) | 80% / 5.9% | 73 to 76% / 5.9% |
| Hair right (black, brown, grey, blond right) | 84.6% (92, 62, 80, 65%) | 86.4% (93, 67, 73, 70%) |
| Our portraits, an outside check: skin right / two or more out / three out, of 164 | 110 / 10 / 0 | 115 / 4 / 1 |
| Our portraits, hair right of 159 (brown of 46) | 130 (29) | 133 (28) |

- **How to read this table (1537):** the first four rows are on FairFace faces left out one sixth at a time, scored by the scripts named below, not by
  anything in the project. What the project can score again is the portraits (`tools/studio_colours.py`): skin 115 of 164 (70%), hair 133 of 159 (84%),
  brown hair 28 of 46, which is no better than before. The better figures don't carry over to every kind of photo.
- **Elders (1578):** when the player says the Sim is an elder, hair the pixels call blond is grey if the whole face scores grey above blond. For everyone it found no
  more of the 71 grey heads and lost two of the 45 blonds, so it's only for elders.
- **What it was given made no difference:** the skin above and below the nose, how much darker the lower half is (a beard), the hair where light falls, its
  brightest, the brows, and hair or brows against the skin, alone and together, were all within half a point of the rule without them. So the page reads what it
  did, and only the weights changed. The photos did it.
- **Bearded men are no better.** Eleven to thirteen of the 51 are still read too dark, whatever was tried, counting each three or six times in the fit included. Two or
  three faces either way is chance.
- Black has to beat brown by 0.05 now (`brown` in the file). It costs one or two in a hundred of the black and gains five of the brown.
- Two runs at once in a page change each other's settings, so a run needs a fresh page. The readings, labels and scripts are in
  `downloads/fairface-colours/scripts/refit-28dec`.

## Clothes by shape (P1, 30 Dec 2026, after 9.06)

197 photos of adults from the Fashionpedia validation set (Creative Commons, some of them non-commercial), whose own labels say the kind of clothes, sleeve and length. The 191 that show the whole legs were matched with the
women's outfits, and the 72 of them in trousers or shorts with the men's too. Half (by the photo's number) set the two weights and the other half only judged them. Percent right for the closest one
found: kind (dress, trousers, shorts, skirt), sleeves, length, all three together, and all three right somewhere in the first five.

| | Kind | Sleeves | Length | All three | In first five |
|---|---|---|---|---|---|
| Women's outfits, by colour and cover (as now), judged half | 48 | 72 | 44 | 20 | 48 |
| **Women's outfits, by shape, judged half** | 67 | 75 | 74 | **45** | 71 |
| Men's outfits, by colour and cover, judged half | 74 | 71 | 97 | 49 | 80 |
| **Men's outfits, by shape, judged half** | 83 | 77 | 89 | **71** | 86 |

What ships from them (2343): one average, in `clothes_looks.json`, made from the tuning half's 64 photos under CC BY or BY-SA only. The non-commercial ones were used to measure
and to choose the two weights, and nothing of theirs ships; the figures above are with the shipped average.

On the tuning half all three were right for 51% (24% before) and 62% (35%). The weights hardly matter: arms and legs covered at 0.2 to 0.6 and the whole figure at 0.2 to 0.5 give 43 to 46% and 69 to 71% on
the judged half. No photos of children, teens or elders, and no Downloads clothes, were tried.

**The owner's blind sheet** (31 Dec 2026, 11 of these photos, the two ways' first choices drawn side by side in mixed order, one person's view): the choice by colour was closer in 9, the choice by shape in 2.
Some had a better bottom half and a worse top, or the other way about. Several went against the kind of clothes in the photo (a jacket and trousers for a long navy dress), and the owner confirmed they marked the closest. So the
percentages above, which count only the kind, sleeves and length, don't say what looks closest to a person: matching by shape stays off unless ticked. Not tried: each half chosen on its own, or shape and colour together.

## Five ideas measured, one kept (27 Dec 2026, after 8.88)

- **The closest bottom (637): kept.** 24 of the game's own Sims drawn in their clothes, their outfit looked for: in the first five 11 times before, 13 with the bottom
  compared as worn; typically 6th before, 4th after.
- **Make it loop (652): kept.** Five copied dances: the join jumped 0.7 to 1.4 m before and closes after; the steps either side of it are within the movement's usual ones. Feet slide 4 to 8 cm a
  second (30 where someone travels 1.1 m; over half a metre the message says so).
- **A close-up lens taken out of the face points (641): not adopted.** 36 made-up heads with known shapes, drawn from 1.2 m, 0.6 m and 0.4 m with a phone's lens. Moving each point by how near it is
  brought the points from 3.73 to 3.15 mm out at 0.4 m (2.95 for the portrait), and sliders fitted straight from the points 16% closer to the same head's portrait. Through the whole photo window it
  made no difference: 0.90 from the portrait's sliders without it, 0.92 with, 13 heads better and 17 worse. The average face taken off and the search that follows already absorb it. The lens was to be
  read from the photo's own notes. Not kept in the code.
- **The hair grid reaching further down and to the sides (643's cheap half): not adopted.** 264 of the game's Sims drawn, their own style first 83 times at the head's size, 82 at 1.2 and 82 at 1.35 times; in the
  first five 139, 133 and 138. The other half, the picture-matching model, wasn't tried: it's a 107 MB download.
- **Looser head, neck and hand limits on copies (655): not adopted.** Four dances: the same error and the same head speed, as heads and necks never reach the limits.

**The clothes exam by shape** (30 Dec 2026, `outfitsExam({count: 40, half: "b"})`, the same 40 drawn Sims both ways; a shape is one choice, so read the right outfit in any colour):

| | The right outfit first | In the first five |
|---|---|---|
| By colour, as released | 13 | 27 |
| By shape | 23 | 33 |

**The nearest glasses** (P3, 30 Dec 2026). The rule was set on 166 people from FairFace and Wikimedia Commons (free licences), each labelled by eye with the game's
frame that suits them: rimless 46, thick 23, thin 44, round 53. Held out by person, 85% right (rimless 76, thick 91, thin 75, round 96). Then 34 labelled portraits it never saw:

| | A frame that suits them |
|---|---|
| The plain pair for everyone, as released | 18 of 34 |
| The nearest | 27 of 34 |

Sunglasses, by the game's own drawings: 47 photos looked at, sensible in most, not scored. The frame's colour: looked at on 163 photos in the app. Black, blue, teal, red and
tortoiseshell frames read right nearly everywhere; about one in fifteen thin or shiny frames took a reflection's colour. In the test copy a pair of red round glasses was made
from a photo and worn, saved and opened again. Not tried: children's photos, the game itself.

**Facial hair as in the photo** (P2, 30 Dec 2026). Set on 546 men labelled by eye (moustache, chin and jaw: none, some or full), 457 from FairFace and 89 from Wikimedia Commons (free licences, for
the white, grey and ginger beards FairFace has few of); 261 have some. Each photo was read by a rule that hadn't seen it. Then 46 labelled portraits that set nothing, 40 with some.

| | Released (9.06) | New |
|---|---|---|
| Clean-shaven FairFace men given some | 55 of 156 (35%) | 15 of 274 (5%) |
| FairFace men with some, found | 87 of 110 (79%) | 127 of 183 (69%) |
| the darkest third by skin: found, and bare ones wrong | not counted | 48 of 63 (76%), 3 of 89 (3%) |
| White, grey and ginger beards (Commons), found | not counted | 30 of 51 (59%; 22% before those photos were added) |
| Portraits: found, and bare ones wrong | 27 of 40, 0 of 6 | 31 of 40, 1 of 6 |

So more are missed than before, and far fewer invented; for a missed one the player picks As in the photo. The released rule was counted on the first 266 of the FairFace men, before the rest were labelled. Which parts have hair is
asked only once there's some, and those rules are set on the bearded men alone: a chin is wrongly given to 24% of the bearded men without one (41% when set on everyone) and a jaw to 25% (40%), with 80%
and 76% of them found. Looked at on 60 men in the app: shapes and colours right for most. White moustaches alone, ginger beards on fair skin and light stubble are still missed fairly often. The outline model's hair class shows nothing for
beards and isn't used. In the test copy four Sims (adult and elder) went into a made-up game folder with it switched on, and passed the checker. Not tried: the game itself.

**Earrings in the photo** (P5, 30 Dec 2026). Set by the research chat on 1,711 ears from Open Images and FairFace labelled by eye (498 with earrings), fixed, then checked once on 396 Pexels portraits marked by
eye before any model saw them:

| In the photo | Says earrings | Says nothing |
|---|---|---|
| Earrings | 87 of 109 | 22 |
| A bare lobe in view | 0 of 121 | 121 |
| Ear hidden or turned away | 2 of 119 | 117 |

Stud, drop or hoop right for 71 of the 87, gold, silver or coloured for 50 of the 62 that could be judged. Those portraits are used up as a check. The app's own cuts give the same answers: on 37 of the teaching
photos the scores differ by 0.5 in the middle and 2.4 at most. The stone's colour was looked at on 17 coloured studs: greens, purple and yellow right, red said once for a dark one, black given a clear stone; none took
the hair's colour. Tried in the window with a stud and a hanging pair. Not tried: children's photos, the game (these are the game's own earrings, already allowed on photo Sims).

**A necklace on a photo Sim** (P7, 30 Dec 2026). All 28 of the game's items behind the eight looks read and laid out as expected. Looked at in the photo window: a woman in each of the eight, a man, a teen,
a child and an elder; a high collar hides or cuts them. In Scene a fat woman sitting on the floor keeps hers in place. Saved Sims with one pass the checker at four ages, alone and with
glasses, earrings and a nose piece. Not tried: the game itself.

**Glasses in the photo's shape** (P8, 30 Dec 2026). Five frames given round, square, small and large lenses, looked at from the front and the side on a woman, a man and a boy: clean, square ones keep
their corners on frames of about 12 points a side, and the bridge stays out of the nose. The first outline was looked at on 29 Commons photos of people in glasses taken near enough face on: right or
nearly right on about 18, nearly all of them with a rim that can be seen; rimless and half-rimmed ones, glare and dark photos are off, and the player moves the line. A rim found finer than 0.015 broke up on the Sim, so none starts finer (2345). Those photos were used in setting it, so this
isn't a check. Tried in the window: dragging an edge, moving the pair, the sliders, off and on, saved and in a made-up SavedSims folder at four ages with the switch on, where the
checker passed them. Not tried: the game itself.

**A solid beard in the photo's outline** (P9, 30 Dec 2026). Set on about 100 of the Commons beard photos (those with a face turned less than about a third of the way): the outline follows the beard, or the bare chin,
on nearly all of them; a hand at the chin, a very pale old photograph and a second face beside theirs put it out. How far it ends below the chin parts long beards from the rest: 0.4 of the distance between
the eyes' outer corners is the line. Checked on photos not used for that: of 46 Pexels men it gave one a solid beard and of 260 FairFace faces one, both rightly, and nobody wrongly. Beards that end just
below the chin stay painted; the player can choose Solid beard. The game's beard was drawn at six outlines from three sides, and its widths come out within about 0.15 of those asked for (0.2 at the longest). It opens and
shuts with the mouth. **By the outline alone (2344):** without asking for hair read by its colour at the chin or jaw, it would also give one to 11 of the bearded men of Commons and the accessory portraits it was leaving bare, nearly all white
beards, and wrongly to one with a microphone at his mouth. Of 657 more FairFace faces (about half men) the two readings together gave three, all rightly; the outline alone picked two more men rightly and four wrongly, of whom two were
in profile. So by itself it's a button, not worn. Tried in the window: dragging, sliders, away and back, start again, saved, and in a made-up SavedSims folder at four ages with the switch on (none for a child or teen), where the checker
passed them and the records match the game's own bearded Sims'. Not tried: the game itself.

**Photo clothes to solid beards, the Legacy sitting** (31 Dec 2026). Thirteen photo Sims at sixteen ages put in, a family of eight played, saved, closed, loaded again; then a second man with the mended beard.
| Part | Sim Bin, Create-a-Sim, play | After a birthday | Loaded again |
| --- | --- | --- | --- |
| Painted facial hair (P2) | right on light, dark and elder skin | went (2353); mended: turned grey | right |
| Made glasses (P3) | right | stayed | right; plain white with its file gone |
| Necklace (P7) | right | stayed (child to teen, adult to elder) | right |
| Glasses in the photo's shape (P8) | the game's own shape | the same | the same |
| Solid beard in the photo's outline (P9) | the game's own shape | turned grey | the same |

The game's own facial hair is one item a hair colour, five sharing a family ID (grey for elders); ours was one alone. On by the owner's yes the same day: P2, P3 and P7. The mended one followed blond and red hair in Create-a-Sim and came back as the photo's with the
photo's hair colour. A saved Sim's own mesh is shown only in the Sim Bin's stored picture: for anything worn beside the face the game goes back to the item's. Not tried: plastic surgery, dyeing hair at a mirror in
play, Undo after the Sim is in a family.
