"""Room names and sizes from floorplan text, as it comes from text recognition or as a player types it (brief 9).

    parse("Kitchen 4.20m x 3.10m (13'9\\" x 10'2\\")") -> [Room("Kitchen", 4.2, 3.1, ...)]

Sizes are in metres. Where a label gives both metric and imperial, the metric one is used; imperial alone is converted.
A size is only read when it can't be taken for something else: two sides joined by "x" or "by", each carrying a unit,
or metric sides written to two decimal places ("3.45 x 2.90"). Whole numbers without units ("10 x 8") are left alone.
The reader never raises on any string."""
import re
from dataclasses import dataclass

MAX_TEXT = 20_000       # characters read; a plan has a few hundred
SIDE_MIN, SIDE_MAX = 0.3, 40.0   # metres: a side outside this isn't a room
NAME_MAX, NAME_WORDS = 40, 6


@dataclass
class Room:
    name: str           # "" when the text gives a size on its own
    width: float        # metres, the first side as written
    depth: float        # metres, the second
    max: bool           # marked as the widest point ("max", "into bay")
    approx: bool        # marked approximate
    text: str           # what it was read from


# Every replacement here is one character for one, so positions in the cleaned text are positions in the original.
CHARS = {ord(c): "x" for c in "×✕✖⨉X"}
CHARS.update({ord(c): "'" for c in "‘’′´`"})
CHARS.update({ord(c): '"' for c in "“”″"})
CHARS.update({ord(" "): " ", ord("\t"): " ", ord("\r"): " "})


def clean(text):
    """The text with look-alike characters and safe text-recognition slips put right, the same length."""
    t = text.translate(CHARS).replace("''", '" ')
    t = re.sub(r"(?<=\d),(?=\d{1,2}(?!\d))", ".", t)                    # 4,20
    t = re.sub(r"(?<=\d\.\d)[Oo](?![a-zA-Z])|(?<=\d\.\d)[Oo](?=m)", "0", t)   # 4.2O, 4.2Om
    t = re.sub(r"(?<=\d\.)[Oo](?=[\dOom ])", "0", t)                    # 4.O5, 4.Om
    t = re.sub(r"(?<=\d\.0)[Oo](?=m|\b)", "0", t)
    t = re.sub(r"(?<=\d')[Oo](?=\")|(?<=\d' )[Oo](?=\")", "0", t)   # 14'O" (r28: a real plan's inches as the letter)
    return t


_N = r"\d{1,4}(?:\.\d{1,3})?"
_UNIT = r"(?:mm|cm|metres?|meters?|mtrs?|m)(?![a-wyzA-WYZ0-9²])"     # ("x" may follow: "2.6mx3.4m")
_FT = r"(?:ft\.?|feet|foot|')"
_IN = r"(?:inches|inch|ins?\.?|\")"
# feet, then optionally inches: 13' 9", 13'9, 13ft 9in, 13 ft, 13'-9"
_IMP = rf"(?<![\d.])(\d{{1,3}}) ?{_FT}(?: ?-? ?(\d{{1,2}}(?:\.\d)?)(?![\d.'])(?: ?{_IN})?)?"
_MET = rf"(?<![\d.'])({_N})(?: ?({_UNIT}))?"
_MARK = r"(?:max(?:imum)?|min(?:imum)?|approx(?:imately|imate|\.)?|into (?:the )?(?:bay|recess|wardrobes?|alcove))"
# between the sides: "x" or "by", with an optional mark ("max", "into bay") after the first side and a line break
_X = rf"(?: ?\(?{_MARK}\.?\)?)?[ \n]{{0,3}}(?:x|by\b)[ \n]{{0,3}}"

PAIRED_MI = re.compile(rf"{_MET} ?\( ?{_IMP} ?\){_X}{_MET} ?\( ?{_IMP} ?\)", re.I)    # 4.2m (13'9") x 3.1m (10'2")
PAIRED_IM = re.compile(rf"{_IMP} ?\( ?{_MET} ?\){_X}{_IMP} ?\( ?{_MET} ?\)", re.I)    # 13'9" (4.2m) x 10'2" (3.1m)
IMPERIAL = re.compile(rf"{_IMP}{_X}{_IMP}", re.I)
METRIC = re.compile(rf"{_MET}{_X}{_MET}(?![\d.]| ?(?:inch|ins\b|\"|'|ft|feet))", re.I)

# what may sit between the metric and imperial forms of one size
_JOIN = re.compile(rf"^(?:[ \n()\[\]/|,;:=~\-–—.]|{_MARK})*$", re.I)
# marks straight after a size: "max", "(into bay)", "max."
_TAIL = re.compile(rf"(?:[ ]*\n?[ ]*[(\[]?[ ]*{_MARK}(?![a-zA-Z])\.?[ ]*[)\]]?)+|[ ]*[)\]]", re.I)
_IS_MAX = re.compile(r"(?<![a-z])(?:max(?:imum)?|into (?:the )?(?:bay|recess|wardrobes?|alcove))(?![a-z])", re.I)
_IS_APPROX = re.compile(r"(?<![a-z])approx(?:imately|imate)?(?![a-z])|~", re.I)


def _metres(value, unit, other_unit):
    unit = (unit or other_unit or "").lower()
    v = float(value)
    return v / 1000 if unit == "mm" else v / 100 if unit == "cm" else v


def _feet(feet, inches):
    i = float(inches or 0)
    if i >= 12:
        return None
    return int(feet) * 0.3048 + i * 0.0254


def _metric_pair(a, au, b, bu):
    """Two metric sides, or None. Without a unit on either, both need two decimal places."""
    if not au and not bu and not all(re.fullmatch(r"\d{1,2}\.\d\d", v) for v in (a, b)):
        return None
    return _metres(a, au, bu), _metres(b, bu, au)


def _sizes(t):
    """[(start, end, system, width, depth)] of every size in the cleaned text, in order, none overlapping."""
    found = []
    taken = []

    def add(m, system, pair):
        if pair is None or None in pair or not all(SIDE_MIN <= v <= SIDE_MAX for v in pair):
            return
        a, b = m.span()
        if any(a < end and start < b for start, end in taken):
            return
        taken.append((a, b))
        found.append((a, b, system, round(pair[0], 2), round(pair[1], 2)))

    for m in PAIRED_MI.finditer(t):
        g = m.groups()
        add(m, "both", _metric_pair(g[0], g[1], g[4], g[5]))
    for m in PAIRED_IM.finditer(t):
        g = m.groups()
        add(m, "both", _metric_pair(g[2], g[3], g[6], g[7]))
    for m in IMPERIAL.finditer(t):
        g = m.groups()
        add(m, "imperial", (_feet(g[0], g[1]), _feet(g[2], g[3])))
    for m in METRIC.finditer(t):
        g = m.groups()
        add(m, "metric", _metric_pair(*g))
    return sorted(found)


def _name(gap):
    """The room name in the text before a size: its last line with words on it, or ""."""
    lines = [s for s in (line.strip(" \t()[]{}:;,.|=~-–—*•/") for line in gap.split("\n")) if s]
    if not lines:
        return ""
    name = lines[-1]
    if not re.search(r"[^\W\d_]", name) and len(lines) > 1:      # "BEDROOM" / "2"
        name = f"{lines[-2]} {name}"
    name = re.sub(rf"(?<![a-z])(?:{_MARK}|measuring|measures|size)(?![a-z])\.?", " ", name, flags=re.I)
    name = " ".join(name.split()).strip(" ()[]:;,.|=~-–—*•/")
    if len(name) > NAME_MAX or len(name.split()) > NAME_WORDS or not re.search(r"[^\W\d_]{2}", name):
        return ""
    return name


def read_order(items):
    """Text boxes from text recognition, [(left, top, right, bottom, text)], as one string for parse(): boxes that
    sit one above another (a room's name, then its sizes) are kept together, a blank line between such groups, so
    labels side by side on a plan don't run into each other."""
    return "\n\n".join(text for _, text in blocks(items))


def blocks(items):
    """read_order's groups, each with its box: [((left, top, right, bottom), text)], top to bottom."""
    blocks = []                        # [left, top, right, bottom, height of a line, [items]]
    for x0, y0, x1, y1, text in sorted(items, key=lambda i: (i[1], i[0])):
        h = max(1, y1 - y0)
        for b in blocks:
            near = min(h, b[4])
            if x0 - b[2] < near and b[0] - x1 < near and y0 - b[3] <= 1.3 * near:   # by or under it, and close
                b[0], b[2], b[3], b[4] = min(b[0], x0), max(b[2], x1), max(b[3], y1), h
                b[5].append((y0, x0, h, text))
                break
        else:
            blocks.append([x0, y0, x1, y1, h, [(y0, x0, h, text)]])
    out = []
    for b in sorted(blocks, key=lambda b: (b[1], b[0])):
        lines = []                     # [middle, [(left, text)]]: boxes level with each other make one line
        for y, x, h, text in sorted(b[5]):
            if lines and abs(y + h / 2 - lines[-1][0]) < h / 2:
                lines[-1][1].append((x, text))
            else:
                lines.append([y + h / 2, [(x, text)]])
        out.append(((b[0], b[1], b[2], b[3]), "\n".join(" ".join(t for _, t in sorted(line)) for _, line in lines)))
    return out


def parse(text):
    """The rooms in `text`, in the order they appear."""
    if not isinstance(text, str):
        return []
    text = text[:MAX_TEXT]
    t = clean(text)
    groups = []          # one per room: [start, end, {system: (width, depth)}]
    for start, end, system, w, d in _sizes(t):
        last = groups[-1] if groups else None
        other = {"metric": "imperial", "imperial": "metric"}.get(system)
        if last and set(last[2]) == {other} and end - last[0] < 200 and _JOIN.match(t[last[1]:start]):
            last[1] = end
            last[2][system] = (w, d)
        else:
            groups.append([start, end, {system: (w, d)}])
    rooms = []
    before = 0           # where the previous room's text ended
    for i, (start, end, by_system) in enumerate(groups):
        limit = groups[i + 1][0] if i + 1 < len(groups) else len(t)
        tail = _TAIL.match(t, end, limit)
        while tail:
            end = tail.end()
            tail = _TAIL.match(t, end, limit)
        gap = t[before:start]
        name = _name(gap)
        line_start = max(before, t.rfind("\n", 0, start) + 1)
        said = t[line_start:end]
        begin = line_start
        if name:
            at = t.rfind(name.split()[0], before, start)
            if at >= 0:
                begin = t.rfind("\n", 0, at) + 1 if t.rfind("\n", before, at) >= 0 else max(before, at)
                said = t[begin:end]
        w, d = by_system.get("metric") or by_system.get("both") or by_system["imperial"]
        rooms.append(Room(name, w, d, bool(_IS_MAX.search(said)), bool(_IS_APPROX.search(said)),
                          text[begin:end].strip(" \n|,;")))
        before = end
    return rooms
