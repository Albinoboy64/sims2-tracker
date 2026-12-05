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
import xml.etree.ElementTree as ET

MAX_FILE = 15_000_000        # a rotation spreadsheet is a few hundred KB at most
MAX_PART = 60_000_000        # one file inside an .xlsx, unpacked
MAX_SHEETS = 60
MAX_ROWS = 5000
MAX_COLS = 200
MAX_ROUND = 9999

# "Round 12", "rotation #12", "Round no. 12", "ROTATION: 12", "Round12"
ROUND_RE = re.compile(r"\b(?:round|rotation)\s*(?:#|no\.?|number)?\s*[:.\-]?\s*(\d{1,4})\b(?!\s*(?:%|(?:sim\s+)?days?\b))", re.I)


def round_mentions(text):
    """Round numbers written in a piece of text, in order: "Round 3 of the Pleasants" -> [3]."""
    out = []
    for m in ROUND_RE.finditer(str(text or "")):
        n = int(m.group(1))
        if 1 <= n <= MAX_ROUND:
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
        who = fams.get(int(subject.split(":", 1)[1])) if subject.startswith("family:") and subject[7:].isdigit() else sims.get(subject)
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

    def part(name):
        try:
            info = z.getinfo(name)
        except KeyError:
            return None
        if info.file_size > MAX_PART:
            raise SheetError("it's far bigger than a rotation spreadsheet")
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
                    if t == "s" and v is not None and (v.text or "").isdigit() and int(v.text) < len(strings):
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


def _read_csv(blob):
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = blob.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if "\x00" in text:
        raise SheetError("it isn't a text spreadsheet (.csv)")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    head = text[:4000]
    delim = max((";", ",", "\t"), key=head.count) if any(d in head for d in ";,\t") else ","
    rows = []
    for row in csv.reader(io.StringIO(text), delimiter=delim):
        if len(rows) >= MAX_ROWS:
            break
        rows.append([c.strip() for c in row[:MAX_COLS]])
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
                if round_col is not None and c == round_col and r > head_row and re.fullmatch(r"\d{1,4}", v) and 0 < int(v) <= MAX_ROUND:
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
