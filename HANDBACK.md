# Hand-back: brief 4, the accessibility check

Branch `handover/accessibility-check`, from main at 1642015 (13 Dec 2026). New files only: `tools/a11y_check.py`,
`tests/test_a11y_check.py` and this note. Nothing existing was changed.

## Done

- `py -B tools\a11y_check.py [--studio] [--json out.json]` runs against the test tracker and prints the report: a
  summary, counts per kind and per place, then each place's findings (what, where as a short selector and the visible
  text, and why it matters). It always exits 0, even when it can't run (it says why).
- It reuses the page test's set-up: it subclasses `test_page.PageTests` (or `test_studio_page.StudioPage` with
  `--studio`), so it gets the same made-up neighbourhood, test server, blocked requests and Edge profile handling.
  Its own script replaces `page_checks.js` in the page. It starts Edge the way `run_part` does (those few lines are
  repeated, since `run_part` also asserts on the page checks' results).
- The walk: the main page, the toolbar's menus, every tool on the side bar (found from the page, so new tools are
  picked up), each tab in each, three Sims' pages, every household page and the finder (Ctrl+K). With `--studio`
  also Faces, Babies, Scene, Videos and Make for the game. 79 places, or 82 with Studio, in about 40 s.
- `tests/test_a11y_check.py`: 29 made-up HTML cases for the rules and 4 for the page-wide ones, run in one Edge window with `--dump-dom` (no
  server), plus the report's layout and the always-exit-0 rule. About 1 s. Skipped without Edge.
- The repo's source check passes. No full build was run.

## First full report (13 Dec 2026, test tracker, `--studio`)

15 findings in 3 of the 82 places looked at. Contrast wasn't checked for 3 pieces of text over a picture or gradient.
Without `--studio`: the same 13 contrast findings, 79 places.

| Kind | Count |
|---|---|
| Low contrast | 13 |
| Focus left behind | 1 |
| Tab leaves the window | 1 |
| No name, No alt text, Mouse only, No Enter or Space, Tab order changed, Tab stops here, No Escape, Heading skips a level, ID used twice | 0 |

| Place | Count |
|---|---|
| Main page, Show menu | 2 |
| Rotation | 11 |
| Scene | 2 |
| Everything else (79 places) | 0 |

The findings:
- Show menu: the "Hide townies you rated ugly" line at 4.0:1 and its small print at 2.5:1.
- Rotation: the list's link buttons (Move up and down, Rotation choices) at 4.0:1; its small print ("This round",
  "Next birthday") and the drag grip at 3.6:1; the "Played" tag at 3.7:1; the initials in the face circles at 3.5:1.
- Scene: opening it leaves focus on the page, and Tab from its last control (`#scTabP-scene input`) isn't kept in.
  **Check these two by hand.** Scene was checked in its in-page fallback (`Studio.here`, as the Studio page test
  runs it, since the test game has no 3D files), and the check sends Tab as a script event. Scene does have a Tab
  trap (`trapTab` in `scene.js`), so either the fallback misses it or something stops the key before it.

## How the rules work, and their limits

- **Names** are worked out as browsers do, in short: aria-labelledby, aria-label, a label, the content (pictures by
  their alt), then title or placeholder.
- **Contrast** lays each piece of text and its backgrounds over white, including opacity. Text over a picture or
  gradient is skipped and counted. Text hidden until hover (opacity 0) isn't checked. Only the light theme is checked.
- **Mouse only** needs a pointer cursor of the element's own. A container that only listens for clicks on what's
  inside it, and a backdrop over the whole page, are passed over. These were the false alarms of the first run
  (`#shade`, `#spaceBanner`, `#notePicked`, `#dBody`).
- **Keyboard and dialogs** use script key events, which can't move focus themselves. Tab is "stuck" when a handler
  swallows it without moving focus. A window marked `aria-modal` must keep Tab inside itself. Native modal
  `<dialog>`s are left to the browser, and only fail if the page cancels their Escape. Escape is tried three times
  on each window.
- **Headings** are checked per place for skipped levels. **Duplicate IDs** are checked across the whole page.
- Each finding is listed once, under the first place it was seen.
- Not covered: confirm dialogs (`#ask`) and other windows that only open after an action, the lightbox, the phone
  view, and what a real screen reader says. Make for the game is a `role="dialog"` without `aria-modal`, so it isn't
  held to keeping Tab inside. Whether it should be modal is a design question for the redesign.

## Things to change in existing files (not changed here)

- `tools/build_portable.py`, `took`: `test_a11y_check` isn't listed (counts as 0.5 s). It takes about 1 s, so no
  change is needed unless the list is meant to be complete.
- The 13 contrast findings and the Scene focus ones are for the redesign or Phase 7; the tool changes nothing.

## Surprises

- The page is already in good shape: no unnamed controls, missing alt text, heading jumps or duplicate IDs anywhere
  the walk went.
- On a console that isn't UTF-8 (Windows' usual), symbols such as the grip and the tick print as `⠿` escapes.
  The `--json` file keeps them as they are.
