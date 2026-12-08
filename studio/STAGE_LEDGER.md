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

## Version notes

- **0.64** (4e0f662): the game's face model, the held-pose expressions, the regression and other-age tools. Photo
  fit on the game's model built but off.
- **0.64b:** photo Sims fitted on the game's model by default (owner, 8 Dec). `S2T_STUDIO_GAME_FACES=0` brings back
  the 0.63 fit for measuring. Older photo Sims move to it only when they land within 0.5 mm of their old face, with
  the file copied first.
