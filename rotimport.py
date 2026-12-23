"""Which round of the rotation you're on, from somewhere other than the tracker's own count.

The tracker counts rounds from the first household it saw played, so a player who was already on round 12
before installing it sees "Round 1". The game itself doesn't keep a round number, so this looks where
players write it down:

- in the save: the neighbourhood's story, each household's story, photo album names and captions, and the
  player's own notes in the tracker ("Round 12", "Rotation 12", "round #12");
- in a rotation spreadsheet (.xlsx or .csv): a cell or tab named like that, or a column headed "Round",
  plus the household order (the order the households' names appear in it).

Read-only: the spreadsheet is only read, and nothing is changed until the player says yes on the page.
"""
import csv
import io
import re
import zipfile
import zlib
import xml.etree.ElementTree as ET

MAX_FILE = 15_000_000        # a rotation spreadsheet is a few hundred KB at most
MAX_PART = 5_000_000         # one file inside an .xlsx, unpacked (audit 7.46: 60 MB took 45 s and ~1 GB to parse)
MAX_UNPACKED = 20_000_000    # all the parts read from one .xlsx, unpacked
MAX_SHEETS = 60
MAX_ROWS = 5000
MAX_COLS = 200
MAX_ROUND = 9999
MAX_NOTES = 2000            # notes one import adds at most

# "Round 12", "rotation #12", "Round no. 12", "ROTATION: 12", "Round12"
ROUND_RE = re.compile(r"\b(?:round|rotation)\s*(?:#|no\.?|number)?\s*[:.\-]?\s*(\d{1,4})\b"
                      r"(?!\s*(?:%|sim\s+days?\b|days\b|day\b(?!\s*\d)))", re.I)


def round_mentions(text):
    """Round numbers written in a piece of text, in order: "Round 3 of the Pleasants" -> [3]."""
    out = []
    for m in ROUND_RE.finditer(str(text or "")):
        n = int(m.group(1))
        if 1 <= n <= MAX_ROUND and not (len(m.group(1)) == 4 and 1900 <= n <= 2100):   # "Rotation 2026": a year
            out.append(n)
    return out


def _short(text, n):
    """The words around a mention, for the page to show where it was found."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    m = re.search(r"\b(?:round|rotation)\s*(?:#|no\.?|number)?\s*[:.\-]?\s*%d\b" % n, t, re.I)
    if not m or len(t) <= 80:
        return t[:80]
    a = max(0, m.start() - 30)
    return ("…" if a else "") + t[a:a + 76].strip() + "…"


def find_in_save(data):
    """Round numbers the player wrote in this neighbourhood (`data` as Store.hood gives it): [{"n", "where",
    "text", "when"}], the highest first (rounds only go up), at most 8."""
    found = []

    def add(text, where, when=None):
        for n in round_mentions(text):
            found.append({"n": n, "where": where, "text": _short(text, n), "when": when})
    add(data.get("about"), "the neighbourhood's story")
    fams = {f["id"]: f["name"] for f in data.get("families") or []}
    for f in data.get("families") or []:
        add(f.get("about"), f"the {f['name']} household's story")
    for p in data.get("pictures") or []:
        fam = fams.get(p.get("family"))
        album = p.get("album") or ""
        add(album, f"the name of the photo album “{album}”" if album else "a photo album's name", p.get("taken"))
        add(p.get("caption"), f"a photo caption{' in ' + album if album else ''}{' (' + fam + ')' if fam and not album else ''}", p.get("taken"))
    sims = {s.get("guid"): f"{s.get('first', '')} {s.get('last', '')}".strip() for s in data.get("sims") or []}
    for subject, entries in (data.get("journal") or {}).items():
        who = fams.get(int(subject.split(":", 1)[1])) if subject.startswith("family:") and subject[7:].isascii() and subject[7:].isdigit() else sims.get(subject)
        for e in entries or []:
            add(e.get("text"), f"your note about {who}" if who else "one of your notes", e.get("created"))
    # one entry per number, the latest mention of it
    best = {}
    for x in found:
        if x["n"] not in best or (x["when"] or 0) > (best[x["n"]]["when"] or 0):
            best[x["n"]] = x
    return sorted(best.values(), key=lambda x: -x["n"])[:8]


# ---------- reading a spreadsheet ----------

class SheetError(ValueError):
    """The file can't be read as a spreadsheet; the message says why, in plain words."""


_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _cell_value(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _col_index(ref):
    letters = re.match(r"[A-Z]+", ref or "")
    if not letters:
        return None
    n = 0
    for ch in letters.group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _read_xlsx(blob):
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        raise SheetError("it isn't a spreadsheet Excel can open") from None

    unpacked = [0]

    def part(name):
        try:
            info = z.getinfo(name)
        except KeyError:
            return None
        unpacked[0] += info.file_size
        if info.file_size > MAX_PART or unpacked[0] > MAX_UNPACKED:
            raise SheetError("it's far bigger than a rotation spreadsheet")
        if info.flag_bits & 1:
            raise SheetError("it's protected with a password")
        return ET.fromstring(z.read(info))
    try:
        book = part("xl/workbook.xml")
        if book is None:
            raise SheetError("it isn't a spreadsheet Excel can open")
        rels = part("xl/_rels/workbook.xml.rels")
        targets = {}
        for r in (rels if rels is not None else []):
            t = r.get("Target") or ""
            t = t.lstrip("/") if t.startswith("/") else "xl/" + t
            targets[r.get("Id")] = re.sub(r"[^/]+/\.\./", "", t)
        strings = []
        sst = part("xl/sharedStrings.xml")
        for si in (sst if sst is not None else []):
            strings.append("".join(t.text or "" for t in si.iter(_NS + "t")))
        out = []
        sheets = book.find(_NS + "sheets")
        for s in list(sheets if sheets is not None else [])[:MAX_SHEETS]:
            name, target = s.get("name") or "", targets.get(s.get(_REL + "id"))
            root = part(target) if target else None
            rows = []
            for row in (root.iter(_NS + "row") if root is not None else []):
                if len(rows) >= MAX_ROWS:
                    break
                cells = {}
                for k, c in enumerate(row.findall(_NS + "c")):
                    col = _col_index(c.get("r"))
                    col = k if col is None else col
                    if col >= MAX_COLS:
                        continue
                    t, v = c.get("t"), c.find(_NS + "v")
                    if t == "s":   # a shared string; one past the table is damage, not a number
                        if v is None or not (v.text or "").isascii() or not (v.text or "").isdigit() or len(v.text) > 9 or int(v.text) >= len(strings):
                            continue
                        val = strings[int(v.text)]
                    elif t == "inlineStr":
                        val = "".join(x.text or "" for x in c.iter(_NS + "t"))
                    elif v is not None and v.text is not None:
                        val = v.text
                        if t not in ("str", "e", "b"):
                            try:
                                val = _cell_value(float(val))
                            except ValueError:
                                pass
                    else:
                        continue
                    cells[col] = str(val).strip()
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)] if cells else [])
            out.append((name, rows))
        return out
    except ET.ParseError:
        raise SheetError("part of it is damaged") from None
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, NotImplementedError, OSError):
        raise SheetError("part of it is damaged, or saved in a way the tracker can't read") from None
    except RuntimeError:   # zipfile: encrypted (NotImplementedError, a kind of RuntimeError, is caught above)
        raise SheetError("it's protected with a password") from None


def _read_csv(blob):
    if blob[:2] in (b"\xff\xfe", b"\xfe\xff"):   # Excel's "Unicode Text" (.txt) is UTF-16
        try:
            return _rows_of(blob.decode("utf-16"))
        except UnicodeDecodeError:
            raise SheetError("it isn't a text spreadsheet (.csv)") from None
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = blob.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if "\x00" in text:
        raise SheetError("it isn't a text spreadsheet (.csv)")
    return _rows_of(text)


def _rows_of(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    head = text[:4000]
    delim = max((";", ",", "\t"), key=head.count) if any(d in head for d in ";,\t") else ","
    rows = []
    try:
        for row in csv.reader(io.StringIO(text), delimiter=delim):
            if len(rows) >= MAX_ROWS:
                break
            rows.append([c.strip() for c in row[:MAX_COLS]])
    except csv.Error:   # e.g. a quote never closed, running past the field limit
        raise SheetError("part of it is damaged") from None
    return [("", rows)]


def read_sheets(blob, filename):
    """[(tab name, rows of text cells)] from an .xlsx or .csv file's bytes."""
    if len(blob) > MAX_FILE:
        raise SheetError("it's far bigger than a rotation spreadsheet")
    low = (filename or "").lower()
    if blob[:2] == b"PK" or low.endswith((".xlsx", ".xlsm")):
        return _read_xlsx(blob)
    if low.endswith((".xls", ".ods", ".numbers")):
        raise SheetError("save it as .xlsx or .csv first (File, Save as or Download)")
    return _read_csv(blob)


# ---------- what a spreadsheet says ----------

def _norm(name):
    t = re.sub(r"[^\w\s'-]", " ", str(name or "").lower())
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^the ", "", t)
    t = re.sub(r" (family|household|hh)$", "", t)
    return t


def _keys(name):
    """Ways a household's name may be written in a sheet: "Pleasant", "PLEASANT", "The Pleasants",
    "Pleasant family", "Pleasant's"."""
    n = _norm(name)
    out = {n}
    for suffix in ("'s", "s", "es"):
        if n.endswith(suffix) and len(n) > len(suffix) + 1:
            out.add(n[: -len(suffix)])
    return out


HOUSEHOLD_HEADERS = {"household", "households", "family", "families", "household name", "family name", "hh"}
ROUND_HEADERS = {"round", "round #", "round no", "round number", "current round"}


def from_sheets(sheets, families):
    """What a rotation spreadsheet says: {"round": the highest round number in it or None, "round_where",
    "order": household ids in the order the sheet lists them, "missing": names of households not in it,
    "sheet": the tab the order came from}. `families`: [{"id", "name"}] of the households in the rotation."""
    by_key = {}
    for f in families:
        for k in _keys(f["name"]):
            by_key.setdefault(k, []).append(f["id"])
    rounds = []   # (n, where)
    best = None   # (matches, ids, tab)
    for tab, rows in sheets:
        for n in round_mentions(tab):
            rounds.append((n, f"the tab “{tab}”"))
        # a column headed "Household" (in the first rows): only that column counts, so Sims' last names don't
        hh_col = round_col = None
        head_row = 0
        for r, row in enumerate(rows[:6]):
            for c, v in enumerate(row):
                low = _norm(v).rstrip(":")
                if low in HOUSEHOLD_HEADERS and hh_col is None:
                    hh_col, head_row = c, r
                if low in ROUND_HEADERS and round_col is None:
                    round_col = c
            if hh_col is not None:
                break
        ids, used = [], set()
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                if not v:
                    continue
                for n in round_mentions(v):
                    rounds.append((n, f"a cell in {('“' + tab + '”') if tab else 'the sheet'}"))
                if (round_col is not None and c == round_col and r > head_row and re.fullmatch(r"\d{1,4}", v) and 0 < int(v) <= MAX_ROUND
                        and any(x for i, x in enumerate(row) if i != c)):   # (numbers filled in ahead don't count)
                    rounds.append((int(v), "the Round column"))
                if hh_col is not None and (c != hh_col or r <= head_row):
                    continue
                for fid in by_key.get(_norm(v), []):
                    if fid not in used:
                        used.add(fid)
                        ids.append(fid)
                        break
                else:
                    for k in _keys(v):
                        hit = next((fid for fid in by_key.get(k, []) if fid not in used), None)
                        if hit is not None:
                            used.add(hit)
                            ids.append(hit)
                            break
        # the tab that names the most households; with a tab per round, the latest round's
        tab_round = max(round_mentions(tab) or [0])
        if ids and (best is None or (len(ids), tab_round) > (len(best[1]), best[3])):
            best = (len(ids), ids, tab, tab_round)
    top = max(rounds, key=lambda x: x[0]) if rounds else None
    order = best[1] if best and len(best[1]) >= 2 else []
    names = {f["id"]: f["name"] for f in families}
    return {"round": top[0] if top else None, "round_where": top[1] if top else None,
            "order": order, "sheet": best[2] if best and order else None,
            "missing": [names[f["id"]] for f in families if f["id"] not in order] if order else []}


# ---------- what the saves show about how you've been playing ----------

def whole_saves(events, window=2.0, many=3):
    """Lot save times that were the game saving many households at once (loading or setting up the
    neighbourhood, or saving a whole apartment building) rather than you playing one: times at which `many`
    or more households' lots were saved within `window` seconds. `events`: [(time, family id)]."""
    ts = sorted(events)
    out = set()
    for i, (t, _f) in enumerate(ts):
        j = i
        group = []
        while j < len(ts) and ts[j][0] - t <= window:
            group.append(ts[j])
            j += 1
        if len({f for _t, f in group}) >= many:
            out.update(g for g, _f in group)
    return out


def rotation_pattern(events, active, before=None):
    """How the households in `active` (family ids) have been played, from every lot save known: this save's,
    old copies' and game backups' (the latest save of each lot in each), and the plays the tracker saw.
    `events`: [(time, family id)]. `before`: when the tracker started (rounds before it are counted apart).

    The game only keeps when each lot was last saved, so one save gives one play per household (their
    order, not how often). More copies give more plays. A rotation shows as each household played once
    before any is played again; a household played again before the others is a "repeat".

    Returns {"played", "of", "never" (ids), "order" (ids, waited longest first), "plays", "repeats",
    "rounds" (complete rounds seen; a lower bound), "rounds_before" (of them, before `before`), "first",
    "verdict": "rotation" | "likely" | "favourites" | "unknown"}."""
    active = list(dict.fromkeys(active))
    act = set(active)
    whole = whole_saves(events)
    seq = []
    for t, f in sorted(set(events)):
        if f in act and t not in whole and not (seq and seq[-1][1] == f):   # saving again in the same turn: one play
            seq.append((t, f))
    last = {}
    for t, f in seq:
        last[f] = t
    never = [f for f in active if f not in last]
    order = never + sorted(last, key=lambda f: last[f])
    # rounds: everyone played once; a repeat is a household played again before the round is finished
    rounds, before_n, repeats, cur = 0, 0, 0, set()
    for t, f in seq:
        if f in cur:
            repeats += 1
        cur.add(f)
        if cur >= act:
            rounds += 1
            if before is not None and t < before:
                before_n += 1
            cur = set()
    played, n = len(last), len(active)
    if n < 3 or not seq:
        verdict = "unknown"
    elif played / n < 0.8:
        verdict = "favourites"
    elif len(seq) >= 2 * n:   # enough plays to see a pattern
        verdict = "rotation" if repeats <= 0.2 * (len(seq) - n) and rounds >= 2 else "favourites"
    else:
        verdict = "likely"
    return {"played": played, "of": n, "never": never, "order": order, "plays": len(seq), "repeats": repeats,
            "rounds": rounds, "rounds_before": before_n, "first": seq[0][0] if seq else None, "verdict": verdict}


# ---------- a fan-made tracking spreadsheet (7.55) ----------
#
# Checked on 5 Dec 2026 against the sheets players share: Pleasant Sims' tracker (one header row: Rotation, Household,
# Last Name, First Name, Role, Age, ... Generation, Partner, Notes; a household's name in capitals on its first row
# only; the tracker's own export uses the same layout), BellaDovah's templates (the same, with Gen, TS3 Traits, Likes,
# Love Interests, Upcoming Events, Notes), Sims2Squared's rotation tracker (a title row above the headings, a tab per
# neighbourhood, a TEMPLATE row and "Pick ˅" placeholders, and a Graveyard tab with Cause of Death and Notes) and
# Serencie93's tracker (a tab per topic, each Sim as "Last, First" under "Full Name"). What the save doesn't have is
# what the player typed: notes, upcoming events and causes of death become notes on those Sims; the household order
# and round number are read as from_sheets does. Ages, careers and the like come from the saves, so they're left.

PLACEHOLDER = re.compile(r"^(?:pick\b.*|\(premade\)|\(autopopula\w*\)|name|title|first name|last name|-|n/?a|none|0)$", re.I)
NOTE_HEADS = {"notes": "", "note": "", "upcoming events": "Upcoming: ", "cause of death": "Cause of death: "}
# Other ways players head their columns (a custom or unknown tracker, 7.55), each turned into the name used above.
SYNONYMS = {
    "first name": ("first name", "firstname", "first", "given name", "forename", "sim first name"),
    "last name": ("last name", "lastname", "last", "surname", "sim last name"),
    "full name": ("full name", "fullname", "name", "sim", "sims", "sim name", "sim's name", "sims name", "character"),
    "household": ("household", "households", "household name", "family", "families", "hh", "house"),
    "notes": ("notes", "comments", "comment", "remarks", "story", "storyline", "journal", "diary", "thoughts",
              "misc notes", "other notes", "general notes", "sim notes"),
    "note": ("note",),
    "upcoming events": ("upcoming events", "upcoming", "plans", "plan", "to do", "todo", "to-do", "next session",
                        "goals for next round"),
    "cause of death": ("cause of death", "death cause", "died of", "cause", "how they died"),   # ("Death" alone is
    # usually a date)
}
_CANON = {v: k for k, vs in SYNONYMS.items() for v in vs}


def _cell(v):
    v = str(v or "").strip()
    return "" if PLACEHOLDER.match(v) else v


def _header(rows):
    """(row index, {heading: column}) of the first of the top 10 rows naming a Sim's first name or whole name, in any
    of the usual wordings (SYNONYMS): the known names are added beside the sheet's own headings."""
    for r, row in enumerate(rows[:10]):
        heads = {}
        for c, v in enumerate(row):
            h = re.sub(r"\s+", " ", re.sub(r"[#:?*()\[\]]", " ", str(v or ""))).strip().lower()
            if h and h not in heads:
                heads[h] = c
        known = {}
        for h, c in heads.items():
            k = _CANON.get(h)
            if k and k not in known:
                known[k] = c
        if "family name" in heads:   # a surname beside a first name; otherwise the household
            known.setdefault("last name" if "first name" in known else "household", heads["family name"])
        if "first name" in known and "last name" not in known and "full name" in known:
            known.pop("full name")   # ("Name" beside "First": the first name's column, not a whole name)
        if ("first name" in known or "full name" in known) and len(heads) >= 2:   # (a lone title such as "Sims" isn't)
            return r, {**heads, **known}, heads
    return None, {}, {}


def layout_name(sheets):
    """Which fan-made tracker this looks like, for the page to say ("Pleasant Sims", "BellaDovah", ...)."""
    heads = set()
    for _, rows in sheets:
        heads |= set(_header(rows)[2])   # (the sheet's own headings, not the wordings they stand for)
    if "ts3 traits" in heads or "upcoming events" in heads:
        return "BellaDovah's tracker"
    if "days left" in heads or "aspiration by zodiac" in heads or "aspriation by list" in heads:
        return "Sims2Squared's tracker"
    if "full name" in heads:
        return "Serencie93's tracker"
    if "role" in heads and "zodiac" in heads:
        return "Pleasant Sims' tracker"
    return "a tracking spreadsheet" if heads else None


def _name_key(first, last):
    """A name as compared: case and spaces ignored, and a maiden name in brackets left out ("Pleasant (nee Oldie)")."""
    tidy = lambda v: re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", str(v or ""))).strip().lower()   # noqa: E731
    return (tidy(first), tidy(last))


def tracker_import(sheets, sims, families):
    """What a fan-made tracking spreadsheet adds to the tracker. `sims`: the stored Sims ({"guid", "first", "last",
    "dead"}); `families`: [{"id", "name"}] in the rotation. Returns {"layout", "notes": [{"guid", "text"}],
    "matched": number of Sims found by name, "unmatched": names not found (at most 30), plus from_sheets' "round",
    "round_where", "order", "missing", "sheet"}. Nothing is changed here."""
    by_name = {}
    for s in sims:
        by_name.setdefault(_name_key(s.get("first"), s.get("last")), []).append(s)
    notes, matched, unmatched, have = [], set(), [], set()
    for tab, rows in sheets:
        at, heads, _ = _header(rows)
        if at is None:
            continue
        cols = {k: heads[k] for k in NOTE_HEADS if k in heads}
        first_c, last_c, full_c = heads.get("first name"), heads.get("last name"), heads.get("full name")
        for row in rows[at + 1:]:
            get = lambda c: _cell(row[c]) if c is not None and c < len(row) else ""   # noqa: E731
            candidates = []   # (first, last) ways to read the name, the likeliest first
            if first_c is not None:
                candidates.append((get(first_c), get(last_c)))
            else:
                full = re.sub(r"\s+", " ", get(full_c)[:120]).strip()   # (a name, not a paragraph: audit 7.56)
                if "," in full:   # "Pleasant, Mary-Sue"
                    last, _, first = full.partition(",")
                    candidates.append((first, last))
                else:             # "Mary-Sue Pleasant", "Mary Sue Pleasant": every place the surname could start
                    words = full.split(" ")[:8]
                    candidates += [(" ".join(words[:k]), " ".join(words[k:])) for k in range(1, len(words))] or [(full, "")]
            first, last = (x.strip() for x in candidates[0]) if candidates else ("", "")
            whole = re.sub(r"\s+", " ", f"{first} {last}").strip()
            if whole.endswith(":") or whole.lower() in _CANON:   # a label ("Household Name:") or a heading, not a Sim
                continue
            if not first or str(row[heads["household"]] if "household" in heads and heads["household"] < len(row) else "").strip().upper() == "TEMPLATE":
                continue
            found = []
            for f_, l_ in candidates:
                found = by_name.get(_name_key(f_, l_)) or []
                if found:
                    first, last = f_.strip(), l_.strip()
                    break
            maiden = re.search(r"\(\s*n[eé]e\s+([^)]+)\)", last, re.I)
            if not found and maiden:   # "Lothario (nee Goth)": the save may still have her maiden name
                found = by_name.get(_name_key(first, maiden.group(1))) or []
            if len(found) != 1:   # no Sim of that name, or several (two "John Smith"s): not guessed
                name = re.sub(r"\s+", " ", f"{first} {last}").strip()
                if len(unmatched) < 30 and name not in unmatched:
                    unmatched.append(name)
                continue
            g = found[0]["guid"]
            matched.add(g)
            texts = [NOTE_HEADS[h] + get(c) for h, c in cols.items() if get(c)]
            for t in texts:
                t = t[:20000]   # (the longest note the page takes)
                if (g, t) not in have and len(notes) < MAX_NOTES:
                    have.add((g, t))
                    notes.append({"guid": g, "text": t})
    out = {"layout": layout_name(sheets), "notes": notes, "matched": len(matched), "unmatched": unmatched}
    out.update(from_sheets(sheets, families))
    return out
