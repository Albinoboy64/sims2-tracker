# Studio stage ledger: ups and downs per version (from 0.63)

The game-data stage (0.64 to 0.72c) is judged against Studio 0.63 (e5ea617). Each version adds a row to every table
it moves, so a regression can be traced to the version that caused it. "Up" is better, "down" is worse, "same" is
within the measuring noise (photo judges about ±0.02 per portrait, ±0.005 on the mean).

How each number is made:
- **Photo judges:** the ten bench portraits (`StudioBench.photos`, 3 rounds, 120 likeness tries), each photo Sim's
  picture against its photo. SFace (OpenCV zoo, fp32) and FaceNet (facenet-pytorch, VGGFace2) cosine; higher is
  more alike. F4's rule: "better" needs both judges' mean up by 0.01 and 7 of 10 portraits not worse; "no worse"
  means neither mean falls by more than 0.005.
- **Face points gap:** the drawn face's points against the photo's after alignment (lower is closer).
- **Other-age faces (M1):** `tools\face_other_age.py` on the Legacy saves. Median millimetres per point between the
  faces a model builds from a Sim's adult face and the faces the game stored.
- **Exact paths:** `tools\face_regress.py` hashes (23,513 face and body parts, babies, pets) against 0.63's.

## Summary

| Measure | 0.63 | 0.64 | 0.64b | Trend |
|---|---|---|---|---|
| Photo likeness, SFace mean | 0.267 | 0.267 (game model off) | 0.267 | same |
| Photo likeness, FaceNet mean | 0.284 | 0.284 (game model off) | 0.250 | **down 0.034** (to win back) |
| Face points gap, mean | 0.0316 | 0.0316 | 0.0328 | down 0.0012 |
| Photo Sim drawn as the game would draw it | no | no | yes | up |
| Other ages from an adult face, Create-a-Sim Sims (1,714), median mm | 0.22 to 3.41 | 0.027 to 0.040 | same as 0.64 | up |
| Same, all nine keys within 0.1 mm | 0 Sims | 1,544 Sims | same | up |
| Other ages, premade and born Sims (309), median mm | 1.29 to 3.89 | 1.09 to 1.78 | same | up (but see below) |
| Elder woman built from an adult face | not made | made (0.040 mm) | same | up |
| Expressions against the game's held pose, worst | 0.054 off | within 0.0002 | same | up |
| Saved Sims, babies, pets (exact paths) | — | identical | identical | same |

**Known downs carried forward:**
- **FaceNet 0.284 → 0.250 (0.64b):** the game's model can't draw some faces the tracker's old model could (ears up to
  twice Ear Size's reach, larger moves on men). SFace is unchanged. Owner's choice (8 Dec): switch now, win it back
  in 0.67 onwards. Must be at least 0.284 by 0.72c.
- **Other ages, premade and born Sims:** the medians fall at every key, but some single Sims get worse by more than
  0.1 mm (82 of 309 for toddlers, 74 for children, 9 to 44 at the other keys). These Sims' adult faces aren't made
  from templates and sliders, so neither model can build their other ages exactly. Only Sims without stored face
  shapes use this path in the tracker; saved Sims show their stored faces, which are unchanged.

## Photo likeness per portrait

SFace / FaceNet. 0.64 with the game model off is identical to 0.63, so it isn't repeated.

| Portrait | 0.63 | 0.64b | Change |
|---|---|---|---|
| a1 (m) | 0.106 / 0.071 | 0.156 / 0.144 | up / up |
| a2 (f) | 0.256 / 0.314 | 0.293 / 0.248 | up / down |
| a3 (m) | 0.324 / 0.095 | 0.227 / 0.097 | down / same |
| a4 (f) | 0.379 / 0.534 | 0.308 / 0.476 | down / down |
| a5 (f) | 0.362 / 0.420 | 0.326 / 0.412 | down / same |
| a6 (m) | 0.174 / 0.223 | 0.219 / 0.185 | up / down |
| a7 (m) | 0.285 / 0.236 | 0.272 / 0.255 | same / same |
| a8 (f) | 0.286 / 0.461 | 0.383 / 0.399 | up / down |
| a9 (f) | 0.334 / 0.252 | 0.307 / 0.148 | down / down |
| a10 (f) | 0.169 / 0.231 | 0.177 / 0.135 | same / down |
| **Mean** | **0.267 / 0.284** | **0.267 / 0.250** | same / down |

Tried in 0.64 and not kept (game model): sliders to ±1.5, 0.246 / 0.235; ridge on the move rather than the value,
0.273 / 0.236.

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

## Version notes

- **0.64** (4e0f662): the game's face model, the held-pose expressions, the regression and other-age tools. Photo
  fit on the game's model built but off.
- **0.64b:** photo Sims fitted on the game's model by default (owner, 8 Dec). `S2T_STUDIO_GAME_FACES=0` brings back
  the 0.63 fit for measuring. Older photo Sims move to it only when they land within 0.5 mm of their old face, with
  the file copied first.
