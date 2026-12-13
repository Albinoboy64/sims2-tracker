# Hand-back: building outlines from OpenStreetMap (brief 2)

Branch `handover/osm-outlines`. Only new files: `studio/osm_outline.py`, `tests/test_osm_outline.py`,
`tests/data/osm/` (13 small samples and `SOURCES.txt`) and this note. Nothing in the app calls the module yet.

## What's done

- `outlines(osm_bytes, centre=None)` reads OpenStreetMap XML (`.osm`, including Overpass's `out geom` layout) and
  Overpass JSON, and returns the buildings in the shape the brief gives. Ways tagged `building=*` and multipolygon
  relations tagged `building=*` are both handled, including outer outlines split over several ways (drawn either
  way round). `building=no`, points tagged as buildings and non-building ways are left out.
- Metres use a flat projection around the centre (x east, y north), rounded to the centimetre. With no centre, the
  middle of all the buildings' outlines is used.
- Heights: `height` first (metres, feet, feet and inches, a comma for the decimal point), else `building:levels`
  × 3 m, else None. `min_height`, `building:min_level` and every other tag stay in `tags`.
- **Broken buildings are left out, not fatal** (owner's answer, 13 Dec 2026). A building with a missing node or
  way, an outline that isn't closed, has a gap, crosses itself or folds back, a position off the Earth, a courtyard
  outside it, more than 2,000 points, or that lies over 3 km from the centre is left out and the rest are still
  given. `outlines()` still returns just the list of buildings; `read_area()` returns
  `{"buildings": [...], "left_out": [{"id": "way/123", "reason": "its outline crosses itself"}, ...]}`. Each reason
  reads after "left out because".
- Damage to the whole file still gives a `ValueError` with a plain message: damaged XML or JSON, not map data at
  all, a DOCTYPE or entities (refused outright), a broken file layout (ids that aren't numbers, elements that
  aren't objects), an Overpass error remark, and input over 5 MB (refused before it's read). A readable file with
  no buildings gives an empty list.
- `fetch_area(lat, lon, radius_m=60, cache_dir=None)` asks the public Overpass API, with radius capped at 150 m,
  User-Agent `Sims2Tracker-LotMaker/1.0`, one request at a time with 10 s between requests, a 60 s timeout, and
  answers kept in memory and in `cache_dir` by position rounded to about 11 m. Its errors follow the repo's
  "Couldn't ...: reason. Try again." wording; 429, 502, 503 and 504 read as "busy, try again in a minute".
- `ATTRIBUTION = "Map data © OpenStreetMap contributors, ODbL"`.
- **Real samples** (owner's answer, 13 Dec 2026): three small areas of Cambridge, fetched from the public Overpass
  API on 13 Dec 2026 and saved unchanged, credited in the test file and in `tests/data/osm/SOURCES.txt` ("Map data
  © OpenStreetMap contributors, ODbL"):
  - `real_cambridge_terraced.json` (9.7 KB): 40 m round houses off Mill Road; 12 buildings, terraces, houses and
    Petersfield Mansions (4 levels, no height).
  - `real_cambridge_lodge_and_garage.json` (8.6 KB): 30 m round Newnham College's Principal's Lodge and its garage,
    with The Pightle (2 levels, no height). There's no ordinary private house in it: the garage search found this
    one first, and a lodge with its garage was a good fit without fetching more.
  - `real_cambridge_courtyard.json` (12.3 KB): 30 m round Trinity College's Whewell's Court G to P, a multipolygon
    with one courtyard.
  The hand-made samples (a terraced street, a detached house and garage, a courtyard block, levels with no height
  and six damaged files) stay as they were.
- 20 tests (`cd tests && py -B -m unittest test_osm_outline`), all passing in about 0.05 s. They cover the real
  and hand-made samples, the clockwise rule, holes, heights, a given centre, 2,000 buildings staying quick, broken
  buildings left out with their reasons (alone and among good ones), and whole-file damage failing within 2 s.

## What isn't

- `fetch_area` itself hasn't brought back a sample. Its first real run on 13 Dec 2026 met an overloaded Overpass
  (502s and 30 s timeouts), so its timeout is now 60 s and its gap 10 s, and 502 and 503 count as busy. The samples
  were then fetched one at a time by a small script asking the same question (`osm_outline._query`, same
  User-Agent, 60 s timeout, 15-30 s between requests): each took 33-45 s. Nothing calls `fetch_area` in tests (a
  test that stubs `osm_outline._open` could be added if wanted).
- The repo's full build wasn't run (the brief says the plan chat runs it when merging). The new files compile
  cleanly with SyntaxWarnings as errors and have no tabs or control characters, as `check_sources` wants.

## How the Lot maker should call it

```python
from studio import osm_outline

data = osm_outline.fetch_area(lat, lon, radius_m=60, cache_dir=os.path.join(data_dir, "studio", "osm"))
area = osm_outline.read_area(data, centre=(lat, lon))   # metres around the player's pin
buildings, left_out = area["buildings"], area["left_out"]
```

- Call both in a worker thread with `withProgress`: `fetch_area` can take over a minute (10 s spacing, and
  Overpass often takes 30-45 s to answer), and it holds a lock so only one request is out at a time.
- Catch `ValueError` and show its message as it is; every message is written for the player.
- If `left_out` isn't empty, say so quietly, for example "2 buildings were left out" with the ids and reasons
  behind Details. `outlines()` is the same without the left-out list.
- Pass the same `centre` the player picked, so (0, 0) is the pin. Each building gives `outline` (closed, clockwise
  with north up, last point repeating the first) and `holes` (closed, anticlockwise). If the game's grid has y
  pointing south, flipping y turns clockwise into anticlockwise: worth remembering when turning metres into tiles.
- Show `osm_outline.ATTRIBUTION` wherever a map or an outline from OpenStreetMap appears, and keep it with
  anything saved from the data.
- A relation with several separate outer outlines gives one building each: `relation/<n>`, `relation/<n>#2`, ...

## What I'd change in existing files (not changed)

- `CLAUDE.md`, "Network": add Overpass (`overpass-api.de`, owner approved 13 Dec 2026), only on the player's
  click in the Lot maker, and note that tests stub `studio.osm_outline._open`.
- `tools/build_portable.py`, `took`: nothing needed. The file takes well under 0.5 s, the default.
- README: credit OpenStreetMap (ODbL) once the Lot maker uses it.
- `.gitignore`: its `data/` line (meant for the tracker's data folder) also matches `tests/data/`, so the samples
  were added with `git add -f`. A `!tests/data/` line after it would stop later samples being missed.

## Questions for the owner

1. Answered 13 Dec 2026: yes, Overpass on the player's click in the Lot maker, and a few small real samples for
   the tests (done, above).
2. Answered 13 Dec 2026: yes, broken buildings are left out and listed (done, above: `read_area`).
3. The brief doesn't say which way holes run. They run anticlockwise (the usual rule, opposite to the outline), and
   "closed" is taken to mean the last point repeats the first. Say if the Lot maker would rather have either the
   other way.
4. Overpass's own guidance asks for a User-Agent that identifies the app; `Sims2Tracker-LotMaker/1.0` names only
   the app. It could carry the tracker's version from `server.py` once it's wired in, if wanted.

## Anything surprising

- A symmetric bow tie has zero area, so the crossing check has to come before the area check or it reads as "no
  area". Flat outlines (all points in a line) are caught as folding back on themselves.
- Overpass's main server was overloaded on the morning of 13 Dec 2026: the first tries gave 502 at once or no
  answer within 30 s, and good answers took 33-45 s even for 30 m. The Lot maker should expect that and say
  "busy, try again in a minute" calmly.
- The first commit on this branch, "Add the hand-made OpenStreetMap test samples", holds the whole piece (module,
  tests, samples and this note): the earlier commit meant for the module stopped at the ignored `tests/data/` and
  never happened, and the branch was already pushed, so the message was left as it is.
