# Hand-back: the problem-report relay (brief 5)

Branch `handover/report-relay`. Only new files: `services/report-relay/` (`worker.js`, `wrangler.example.toml`,
`README.md`, `package.json`, `.gitignore`, `sample-report.json`, `test/worker.test.mjs`), `docs/report-format.md`
and this note. Nothing was deployed, no account was made, and no GitHub key was seen or used.

## What's done

- `worker.js`: a Cloudflare Worker in module syntax with no dependencies, as the brief asks. `POST /report` and
  `GET /health` (also `HEAD`); any other path is 404 and any other method 405 (with `Allow`). Bodies over 64 KB are
  refused with 413, by `Content-Length` or as the body is read (so a missing or false length doesn't get a big body
  through). Bad UTF-8, bad JSON and anything that isn't a JSON object are 400. Each field is checked as in
  `docs/report-format.md`: text trimmed, control characters and direction overrides removed, cut to its limit by
  characters; unknown fields dropped; `C:\Users\<name>` style paths get `<user>`.
- Issues go to `POST https://api.github.com/repos/{REPO}/issues` with `GITHUB_TOKEN` and `REPO` from the
  environment. Title `"<version>: <first 60 characters of summary>"`, labels `from-app` and `v<version>`, the body
  in Markdown sections with the log in a fenced block.
- The daily limit: five a day per SHA-256 of `client_id|IP|UTC date`, in KV through `LIMITS`, kept two days. A
  missing binding skips the limit with a log line, as the brief says.
- `wrangler.example.toml`, the owner's `README.md` (step by step, including a test with `sample-report.json` from
  PowerShell), and `docs/report-format.md` for Phase 4c.
- **Tests:** `node --test services/report-relay/test`, 72 tests in under a second: a good report, each kind of bad
  input (32 field cases plus bad JSON, UTF-8 and shapes), over 64 KB three ways, exactly 64 KB, routes and methods,
  health, the limit (and that another install or connection isn't caught by it), a missing or broken KV, GitHub
  unreachable and eleven kinds of GitHub answer, missing or malformed secrets, an unexpected failure, and leaks
  (no answer or log line carries the token or IP). The random-damage test runs 300 seeded cases (cut, flipped,
  inserted junk, pure junk, wrong kinds of values) that must all get clean JSON and never a 500. I also ran it once
  with 20,000 cases (`RELAY_DAMAGE_CASES=4000`): all clean.
- The repo's source check (`build_portable.check_sources`) passes. No Python test or the build looks at
  `services/`, and the release zip only takes its own list of files, so nothing here ships with the tracker.

## Choices I made that the plan chat may want to change

- **Answers:** 200 for filed (not 201: nothing is made at the relay's address), 400 bad report, 413 too big, 429
  over the limit with `Retry-After` until midnight UTC, 502 when GitHub can't be reached or refuses, 503 when the
  secrets are missing or GitHub is rate-limiting, 500 for anything unexpected. GitHub's words only go in the
  Worker's own log, and only its status number.
- **The reference** is 10 random hex characters written at the top of the issue, not the issue number (which would
  tell anyone how many reports there are).
- **Only filed reports count** towards the five, so a player isn't locked out by GitHub being down or by an app bug.
  Abuse that never reaches GitHub costs nothing.
- **A broken KV store doesn't stop reports** (the limit is skipped and logged), the same as a missing binding.
- **Which fields are needed:** all but `crash` (the brief marks only that one optional). `checks` is needed but may
  be `{}`, and each of its three entries is optional. `details`, `last_error`, `windows`, `editions` and `log` may
  be empty.
- **Strict fields:** `client_id` must be 16-64 of `A-Z a-z 0-9 - _`, and `version` must look like `7.93` or `0.73b`,
  because both go into a hash key and a GitHub label. Everything else is cut, not refused.
- **Mentions and links:** every piece of player text goes into a fenced block or a code span, so a report can't
  @-mention someone on GitHub, link other issues, or show an image. Fences are always longer than any in the text.
- **The path guard is wider than the brief's `C:\Users\<name>`:** also forward and doubled slashes, `Documents and
  Settings`, and no drive letter (`%SystemDrive%\Users\x`, `\\pc\c$\Users\x`, a log line cut before the drive). It
  needs a `\`, `/`, `:` or `%` (or the start of a line) before `Users`, so ordinary words like "Users/players" are
  left alone. A user name with spaces is replaced up to the next `\` or `/`, or the end of the line, so the
  surrounding words can go too: the safe side.
- **No CORS:** the app should send from the Python side (`urllib`), not from the page. Said in the format doc.

## For Phase 4c

- Build the app side to `docs/report-format.md`. `helpdetails.py` already makes the hidden-names text for Copy
  details; the report's `last_error` and `log` can come from the same place, so there's one way of hiding names.
- Make `client_id` once per install with `secrets.token_urlsafe(24)` (32 characters, in the allowed set) and keep it
  in the data folder.
- Keep the relay's address in one constant. Until the owner has set it up, the button can say the service isn't
  ready, or fall back to Copy details.
- Tests on the app side must stub the send, as `ccsources._get` and the others are (the network rule in
  `CLAUDE.md`).

## To check when the owner first sets it up

- **Labels.** GitHub's docs say labels on a new issue are set only when the token's user has push access ("Labels
  are silently dropped otherwise"). The owner owns the repo, so they should stick. The docs don't say whether a
  label that doesn't exist yet is made automatically, so the README has the owner make `from-app` by hand. Whether
  each new `v7.93` label appears by itself is to be seen on the sample report (it uses `v7.92`). If it doesn't, the
  issue is still filed, just without that label.
- **Free plan limits:** 1,000 KV writes a day, so the limit stops being counted after 1,000 filed reports in a day
  (the Worker logs it and carries on). Far beyond what's expected.
- KV's read-then-write isn't atomic, so two reports sent at the same moment can both pass when only one is left.
  Fine for a five-a-day limit.

## What I'd change in existing files (not changed)

- `CLAUDE.md`, Network: once the button is wired in, add the relay (contacted only when the player presses Send),
  and that tests stub it.
- `README.md` (the tracker's): a line in the privacy part on what a report carries and where it goes, when 4c
  lands.
- `docs/PARKED.md`: the six-month clean-up (a scheduled Worker would need a token that may delete issues, which is
  more than this one can do).

## Surprises

- Node.js wasn't installed on the owner's PC. With the owner's yes (13 Dec 2026), the official portable zip was
  downloaded to run the tests. It's not installed, and nothing was added to the PATH:
  - `Desktop\Claude\downloads\nodejs\node-v26.15.0-win-x64.zip` (v26.15.0 LTS "Lithium"), from
    `https://nodejs.org/dist/v26.15.0/`, 41,178,511 bytes, SHA-256
    `879421a4c4fc4c77a55c8e12ac1e1dadb3c4d4a52292d89d86a853468ba97f53`, matching nodejs.org's `SHASUMS256.txt`
    (fetched over HTTPS; its GPG signature wasn't checked). MIT licence. Unpacked beside it (112 MB). Kept for the
    plan chat's merge check; delete the folder when it's no longer needed.
- The owner needs Node.js too, for Wrangler, so the README has them install it.
