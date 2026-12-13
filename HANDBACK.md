# Hand-back: building outlines from OpenStreetMap (brief 2)

Branch `handover/osm-outlines`. Only new files: `studio/osm_outline.py`, `tests/test_osm_outline.py`,
`tests/data/osm/` (10 small samples) and this note. Nothing in the app calls the module yet.

## What's done

- `outlines(osm_bytes, centre=None)` reads OpenStreetMap XML (`.osm`, including Overpass's `out geom` layout) and
  Overpass JSON, and returns the buildings in the shape the brief gives. Ways tagged `building=*` and multipolygon
  relations tagged `building=*` are both handled, including outer outlines split over several ways (drawn either
  way round). `building=no`, points tagged as buildings and non-building ways are left out.
- Metres use a flat projection around the centre (x east, y north), rounded to the centimetre. With no centre, the
  middle of all the buildings' outlines is used.
- Heights: `height` first (metres, feet, feet and inches, a comma for the decimal point), else `building:levels`
  × 3 m, else None. `min_height`, `building:min_level` and every other tag stay in `tags`.
- Damaged or odd input gives a `ValueError` with a plain message: damaged XML or JSON, a DOCTYPE or entities
  (refused outright), missing nodes or ways, unclosed outlines, gaps in a relation, outlines that cross themselves
  or fold back, positions off the Earth, buildings over 3 km from the centre, outlines of more than 2,000 points,
  and input over 5 MB (refused before it's read).
- `fetch_area(lat, lon, radius_m=60, cache_dir=None)` asks the public Overpass API, with radius capped at 150 m,
  User-Agent `Sims2Tracker-LotMaker/1.0`, one request at a time with 5 s between requests, a 30 s timeout, and
  answers kept in memory and in `cache_dir` by position rounded to about 11 m. Its errors follow the repo's
  "Couldn't ...: reason. Try again." wording. It has never been run: no network requests were made in this work.
- `ATTRIBUTION = "Map data © OpenStreetMap contributors, ODbL"`.
- 15 tests (`cd tests && py -B -m unittest test_osm_outline`), all passing in about 0.05 s. They cover the four
  samples the brief asks for, the clockwise rule, holes, heights, a given centre, 2,000 buildings staying quick, and
  the damaged samples plus other odd input, each failing within 2 s.

## What isn't

- **The samples are hand-made**, not downloaded: the owner hasn't yet agreed to fetching real OpenStreetMap data.
  They're written in the real formats with invented ids and positions near 52° N, 1° W, and the test file and each
  sample say so. Once the owner agrees to the download, real samples can replace or join them; those need the ODbL
  credit (`osm_outline.ATTRIBUTION`) in the test file and next to the files.
- `fetch_area` is untested against the real Overpass service, for the same reason. Its question and cache names
  are tested; nothing calls it in tests (a test that stubs `osm_outline._open` could be added if wanted).
- The repo's full build wasn't run (the brief says the plan chat runs it when merging). The new files compile
  cleanly with SyntaxWarnings as errors and have no tabs or control characters, as `check_sources` wants.

## How the Lot maker should call it

```python
from studio import osm_outline

data = osm_outline.fetch_area(lat, lon, radius_m=60, cache_dir=os.path.join(data_dir, "studio", "osm"))
buildings = osm_outline.outlines(data, centre=(lat, lon))   # metres around the player's pin
```

- Call both in a worker thread with `withProgress`: `fetch_area` can take up to about 35 s (5 s spacing and a
  30 s timeout), and it holds a lock so only one request is out at a time.
- Catch `ValueError` and show its message as it is; every message is written for the player.
- Pass the same `centre` the player picked, so (0, 0) is the pin. Each building gives `outline` (closed, clockwise
  with north up, last point repeating the first) and `holes` (closed, anticlockwise). If the game's grid has y
  pointing south, flipping y turns clockwise into anticlockwise: worth remembering when turning metres into tiles.
- Show `osm_outline.ATTRIBUTION` wherever a map or an outline from OpenStreetMap appears, and keep it with
  anything saved from the data.
- A relation with several separate outer outlines gives one building each: `relation/<n>`, `relation/<n>#2`, ...

## What I'd change in existing files (not changed)

- `CLAUDE.md`, "Network": add Overpass (`overpass-api.de`) once the owner approves it, only on the player's click
  in the Lot maker, and note that tests stub `studio.osm_outline._open`.
- `docs/PARKED.md` or the plan: a line for "real OpenStreetMap samples, after the owner agrees to the download".
- `tools/build_portable.py`, `took`: nothing needed. The file takes well under 0.5 s, the default.
- README: credit OpenStreetMap (ODbL) once the Lot maker uses it.
- `.gitignore`: its `data/` line (meant for the tracker's data folder) also matches `tests/data/`, so the samples
  were added with `git add -f`. A `!tests/data/` line after it would stop later samples being missed.

## Questions for the owner

1. May the tracker contact the public Overpass API (OpenStreetMap's map service) when the player presses a button
   in the Lot maker? And may a few small real samples be downloaded for the tests, credited under the ODbL?
2. One damaged building makes `outlines` refuse the whole file, as the brief says. Real OpenStreetMap areas
   sometimes have one broken building among many good ones. Would you rather it skipped broken buildings and said
   which ones, so the rest can still be used?
3. The brief doesn't say which way holes run. They run anticlockwise (the usual rule, opposite to the outline), and
   "closed" is taken to mean the last point repeats the first. Say if the Lot maker would rather have either the
   other way.
4. Overpass's own guidance asks for a User-Agent that identifies the app; `Sims2Tracker-LotMaker/1.0` names only
   the app. It could carry the tracker's version from `server.py` once it's wired in, if wanted.

## Anything surprising

- A symmetric bow tie has zero area, so the crossing check has to come before the area check or it reads as "no
  area". Flat outlines (all points in a line) are caught as folding back on themselves.
- The first commit on this branch, "Add the hand-made OpenStreetMap test samples", holds the whole piece (module,
  tests, samples and this note): the earlier commit meant for the module stopped at the ignored `tests/data/` and
  never happened, and the branch was already pushed, so the message was left as it is.
