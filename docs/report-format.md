# The problem report format (version 1)

What the tracker's "Report a problem" button sends to the report relay (`services/report-relay`), and what it gets
back. The app side (Phase 4c) builds to this; the relay's tests check the relay keeps to it.

## Sending

- `POST https://<the relay's address>/report` with `Content-Type: application/json` and the report as UTF-8 JSON, no
  more than 64 KB in all.
- Send it from the tracker's Python side (`urllib`), not from the page: the relay sends no CORS headers, so a
  browser page on `127.0.0.1` can't call it directly. Use a timeout of about 20 seconds.
- `GET /health` answers `ok` (plain text, status 200) when the relay is there. Use it for "is the service there";
  it doesn't check GitHub or count towards anything.
- The relay's address is the owner's to choose when it's set up (a `workers.dev` address to start with). Keep it in
  one constant in the app.

## The report

```json
{
  "format": 1,
  "client_id": "k3J9vQx2mT8pLw4ZaR7c",
  "version": "7.93",
  "windows": "Windows 11 23H2",
  "editions": ["Legacy"],
  "studio": true,
  "summary": "The Sim's page shows the wrong age after a birthday",
  "details": "It happened after the twins aged up.",
  "last_error": "KeyError: 'age'",
  "log": ["12:00:01 started", "12:00:05 read N001"],
  "crash": "",
  "checks": {"save": "No problems", "downloads": "3 files set aside", "stability": "Fine"}
}
```

| Field | Kind | Needed | Limit | Notes |
|---|---|---|---|---|
| `format` | number | yes | exactly `1` | Anything else is refused. |
| `client_id` | text | yes | 16-64 characters | Letters, digits, `-` and `_` only. Made once per install at random and kept; never a name, email or machine id. Used only, hashed, for the daily limit. |
| `version` | text | yes | | The tracker's `VERSION`, such as `7.93` (digits and dots, and one optional lower-case letter at the end, as `0.73b`). Goes in the issue title (no labels). |
| `windows` | text | yes | 100 | May be empty. |
| `editions` | list of text | yes | 10 items, 60 each | May be empty. Extra items are dropped. |
| `studio` | true or false | yes | | Whether Studio is on. |
| `summary` | text | yes | 300 | The player's one line. Must not be empty once trimmed. |
| `details` | text | yes | 2,000 | May be empty. Line breaks are kept. |
| `last_error` | text | yes | 2,000 | May be empty. Line breaks are kept. |
| `log` | list of text | yes | 200 lines, 300 each | May be empty. Past 200, the last 200 are kept. Each line loses its line breaks. |
| `crash` | text | no | 4,000 | Leave it out, or `""` or `null`, when there's no crash explanation. |
| `checks` | object | yes | 300 each | May be `{}`. Only `save`, `downloads` and `stability` are kept, each optional text. |

How the relay treats the text:
- **Cut, not refused.** Text over its limit is cut to the limit (counted in characters, so letters with accents and
  emoji aren't split). Leading and trailing spaces are trimmed. Control characters are removed. One-line fields
  (everything except `details`, `last_error` and `crash`) have line breaks turned into spaces.
- **Wrong kinds are refused.** A missing field that's needed, or a field of the wrong kind (a number for text, text
  for a list), is refused with a reason naming the field.
- **Unknown fields are dropped** without comment, so a later app can add fields before the relay knows them.
- **User folders.** The app removes names and paths first (`helpdetails.py`). As a second guard, the relay replaces
  the name in anything shaped like a Windows user folder (`C:\Users\<name>`, also with `/`, doubled `\\`, no drive
  letter, or `Documents and Settings`) with `<user>`.
- The IP address and `client_id` never go in the issue.

## Answers

Every answer to `/report` is JSON, one of:

```json
{"ok": true, "id": "3f9a1c07be"}
{"ok": false, "reason": "The report's summary is empty."}
```

`id` is a 10-character reference also written at the top of the issue, so the owner can find a report a player
quotes. Show it to the player ("Sent. Reference 3f9a1c07be.").

`reason` is plain words, fit to show the player as it is. The app shouldn't need to read it; go by the status:

| Status | Meaning | What the app does |
|---|---|---|
| 200 | Filed. | Show the reference. |
| 400 | The report was wrong (the reason names the field, or says it isn't valid JSON or isn't a known format). | A fault in the app, not the player's: log it and show the reason. |
| 404, 405 | Wrong address or method. | A fault in the app. |
| 413 | Over 64 KB. | Send fewer log lines. |
| 429 | This install has sent five reports today, or this connection ten (counted per UTC day). `Retry-After` gives the seconds until midnight UTC. | Say so; don't retry. |
| 502 | GitHub couldn't be reached or didn't accept the report. | Offer to try again later, and Copy details as the fallback. |
| 503 | The relay isn't set up yet (its limits store included), GitHub is limiting it, or the whole service has had 200 reports today. | As 502. |
| 500 | Something unexpected in the relay. | As 502. |

Only reports that are filed count towards the five a day; refused or failed ones don't.

## Later versions

A change that an older relay would misread gets `"format": 2`, and the relay refuses formats it doesn't know with a
400 and the reason "The report format isn't one this service knows." Adding an optional field doesn't need a new
format: the relay drops what it doesn't know.
