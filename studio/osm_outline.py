"""Sims 2 Tracker Studio: building outlines from OpenStreetMap, for the Lot maker (phase 6, stage 7).

outlines() reads OpenStreetMap XML (.osm) or Overpass JSON and gives each building's outline in metres around a
centre: x east, y north, using a flat projection (fine within a few hundred metres). Buildings come from ways tagged
building=* and from multipolygon relations tagged building=*, whose outer rings may be split over several ways.

Every outline and hole is closed (its last point repeats the first), has no repeated points next to each other and
doesn't cross itself. Outlines run clockwise and holes anticlockwise, seen with north up.

A broken building (a missing node, an outline that isn't closed or crosses itself, and so on) is left out, and
read_area() says which and why; the rest are still given. Damage to the whole file (bad XML or JSON, not map data,
over MAX_BYTES) gives a ValueError with a plain message, never a crash; input over MAX_BYTES is refused before it's
read.

fetch_area() asks the public Overpass API for the buildings around a point. Nothing in the app calls it yet, and the
tests never do: it's the only part that touches the network. Turning metres into the game's tiles belongs to the Lot
maker, not here. Standard library only.
"""
import hashlib
import json
import logging
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

log = logging.getLogger("tracker")

ATTRIBUTION = "Map data © OpenStreetMap contributors, ODbL"

MAX_BYTES = 5_000_000       # far more than 150 m of a dense city centre
MAX_RING_POINTS = 2_000     # a real building outline has tens of points, rarely a few hundred
MAX_SPREAD_M = 3_000        # the flat projection is only good near the centre
LEVEL_HEIGHT = 3.0          # metres a level, when a building gives levels but no height
EARTH_RADIUS = 6_371_008.8  # metres (the mean radius)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "Sims2Tracker-LotMaker/1.0"
MAX_RADIUS = 150
TIMEOUT = 60                # seconds for one request: Overpass often takes 30-45 s to start answering
GAP = 10.0                  # seconds between two requests to Overpass, however many callers there are
_fetch_lock = threading.Lock()
_last_fetch = [0.0]
_memory_cache = {}           # the latest answers, newest last (at most MEMORY_KEPT)
MEMORY_KEPT = 20
ASK_AGAIN = 14 * 86400      # seconds an answer is used for before asking again: a building mapped since then shows up (plan 140)
_asked_at = {}              # {an answer's key, or "place_" and a place's: when it was asked for}, for the ones in memory
WHOLE_TIME = 120            # seconds for one answer in all


# ---- Reading the data ------------------------------------------------------------------------------------------

MOST_CORNERS = 2_000   # (OpenStreetMap's own limit for one way; checking an outline takes longer by its square)


class _Broken(ValueError):
    """One building can't be used; the message is the reason, written to follow "left out because"."""


def outlines(osm_bytes, centre=None):
    """Parse OpenStreetMap XML or Overpass JSON. Return a list of buildings:
    {"id": str, "outline": [(x, y), ...] in metres around centre (lat, lon) or the data's middle,
     "holes": [[(x, y), ...], ...], "levels": int | None, "height": float | None (metres),
     "roof": str | None (roof:shape), "kind": str (building=*), "name": str | None, "tags": dict}
    Ways and multipolygon relations both handled; outlines closed, clockwise, duplicate points removed.

    "id" is "way/<n>" or "relation/<n>"; a relation with several separate outer rings gives one building for each,
    numbered "relation/<n>#2" onwards after the first. Buildings come in the order the data lists them (ways first,
    then relations). Broken buildings are left out; read_area() also says which and why."""
    return read_area(osm_bytes, centre)["buildings"]


def read_area(osm_bytes, centre=None):
    """As outlines(), and also the buildings left out: {"buildings": [...], "left_out": [{"id": str, "reason": str}]}.
    A reason reads after "left out because", such as "its outline crosses itself". Raises ValueError only for damage
    to the whole file."""
    if isinstance(osm_bytes, str):
        osm_bytes = osm_bytes.encode("utf-8")
    if not isinstance(osm_bytes, (bytes, bytearray)):
        raise ValueError("The map data should be bytes or text.")
    if len(osm_bytes) > MAX_BYTES:
        raise ValueError(f"The map data is too big ({len(osm_bytes):,} bytes; at most {MAX_BYTES:,}).")
    if centre is not None:
        centre = _check_centre(centre)
    head = bytes(osm_bytes[:200]).lstrip(b"\xef\xbb\xbf \t\r\n")
    if head.startswith(b"{"):
        nodes, ways, relations = _read_json(osm_bytes)
    elif head.startswith(b"<"):
        nodes, ways, relations = _read_xml(osm_bytes)
    else:
        raise ValueError("This isn't OpenStreetMap XML or Overpass JSON.")
    found, left_out = _buildings(nodes, ways, relations)
    if not found:
        return {"buildings": [], "left_out": left_out}
    if centre is None:
        lats = [p[0] for b in found for ring in [b["outer"]] + b["inner"] for p in ring]
        lons = [p[1] for b in found for ring in [b["outer"]] + b["inner"] for p in ring]
        centre = ((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)
    result = []
    for b in found:
        try:
            outline = _ring_in_metres(b["outer"], centre, clockwise=True)
            holes = [_ring_in_metres(r, centre, clockwise=False) for r in b["inner"]]
        except _Broken as e:
            left_out.append({"id": b["id"], "reason": str(e)})
            continue
        tags = b["tags"]
        levels = _levels(tags.get("building:levels"))
        height = _length(tags.get("height"))
        if height is None and levels is not None:
            height = levels * LEVEL_HEIGHT
        result.append({"id": b["id"], "outline": outline, "holes": holes, "levels": levels, "height": height,
                       "roof": tags.get("roof:shape") or None, "kind": tags["building"],
                       "name": tags.get("name") or None, "tags": dict(tags)})
    return {"buildings": result, "left_out": left_out}


def _check_centre(centre):
    try:
        lat, lon = (float(v) for v in centre)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("The centre should be a latitude and a longitude.") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("The centre isn't a real latitude and longitude.")
    return lat, lon


def _coord(lat, lon, what):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{what} has no usable position.") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):   # also refuses NaN
        raise ValueError(f"{what} has a position that isn't on the Earth.")
    return lat, lon


def _node_position(lat, lon):
    """A node's (lat, lon), or None when it has none that's usable (only the buildings using it are left out)."""
    try:
        return _coord(lat, lon, "A node")
    except ValueError:
        return None


def _ident(value, what):
    text = str(value).strip()
    if not re.fullmatch(r"-?\d{1,20}", text):
        raise ValueError(f"{what} has an id that isn't a number.")
    return int(text)


def _read_xml(data):
    # The data never needs a DOCTYPE; refusing one keeps out entity tricks that blow up in memory. OpenStreetMap's own
    # files are UTF-8: in another encoding (UTF-16) the DOCTYPE would slip past this look at the bytes (audit of 8.47)
    if b"\0" in data[:1000] or not re.match(rb"(?:\xef\xbb\xbf)?\s*<", data[:100]) \
            or re.match(rb"(?:\xef\xbb\xbf)?\s*<\?xml[^>]*encoding\s*=\s*[\"'](?!utf-8[\"'])", data[:300], re.IGNORECASE):
        raise ValueError("The map file isn't in the form OpenStreetMap's files are (UTF-8 text).")
    if re.search(rb"<!DOCTYPE|<!ENTITY", data[:100_000], re.IGNORECASE) or b"<!ENTITY" in data:
        raise ValueError("The map file has a DOCTYPE or entities, which OpenStreetMap files never need.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise ValueError("The map file is damaged.") from None
    if root.tag != "osm":
        raise ValueError("This XML isn't an OpenStreetMap file (it should start with <osm>).")
    nodes, ways, relations = {}, [], []
    for el in root:
        tags = {t.get("k"): t.get("v", "") for t in el.findall("tag") if t.get("k")}
        if el.tag == "node":
            nid = _ident(el.get("id"), "A node")
            nodes[nid] = _node_position(el.get("lat"), el.get("lon"))
        elif el.tag == "way":
            wid = _ident(el.get("id"), "A way")
            refs, geom = [], []
            for nd in el.findall("nd"):
                refs.append(_ident(nd.get("ref"), f"Way {wid}"))
                if nd.get("lat") is not None:           # Overpass "out geom" gives positions in the way itself
                    geom.append(_node_position(nd.get("lat"), nd.get("lon")))
            ways.append({"id": wid, "refs": refs, "geom": geom if len(geom) == len(refs) else None, "tags": tags})
        elif el.tag == "relation":
            rid = _ident(el.get("id"), "A relation")
            members = [{"type": m.get("type"), "ref": _ident(m.get("ref"), f"Relation {rid}"),
                        "role": m.get("role", "")} for m in el.findall("member")]
            relations.append({"id": rid, "members": members, "tags": tags})
    return nodes, ways, relations


def _read_json(data):
    try:
        doc = json.loads(bytes(data).decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("The map data is damaged.") from None
    except RecursionError:
        raise ValueError("The map data is nested too deeply to be map data.") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("elements"), list):
        raise ValueError("This JSON isn't Overpass data (it has no list of elements).")
    remark = doc.get("remark")
    if isinstance(remark, str) and "error" in remark.lower():
        raise ValueError(f"Overpass reported a problem: {remark[:200]}")
    nodes, ways, relations = {}, [], []
    for el in doc["elements"]:
        if not isinstance(el, dict):
            raise ValueError("The map data has an element that isn't an object.")
        kind = el.get("type")
        tags = el.get("tags") or {}
        if not isinstance(tags, dict):
            raise ValueError("The map data has tags that aren't a list of names and values.")
        tags = {str(k): str(v) for k, v in tags.items()}
        if kind == "node":
            nid = _ident(el.get("id"), "A node")
            nodes[nid] = _node_position(el.get("lat"), el.get("lon"))
        elif kind == "way":
            wid = _ident(el.get("id"), "A way")
            refs, geom = el.get("nodes") or [], el.get("geometry")
            if not isinstance(refs, list):
                raise ValueError(f"Way {wid} has a broken list of nodes.")
            refs = [_ident(r, f"Way {wid}") for r in refs]
            if geom is not None:
                if not isinstance(geom, list) or not all(isinstance(g, dict) for g in geom):
                    raise ValueError(f"Way {wid} has broken positions.")
                geom = [_node_position(g.get("lat"), g.get("lon")) for g in geom]
                if refs and len(refs) != len(geom):
                    raise ValueError(f"Way {wid} has a different number of nodes and positions.")
                if not refs:
                    refs = list(range(-1, -len(geom) - 1, -1))   # stand-in ids; only the positions are used
            ways.append({"id": wid, "refs": refs, "geom": geom, "tags": tags})
        elif kind == "relation":
            rid = _ident(el.get("id"), "A relation")
            members = el.get("members") or []
            if not isinstance(members, list) or not all(isinstance(m, dict) for m in members):
                raise ValueError(f"Relation {rid} has a broken list of members.")
            relations.append({"id": rid, "tags": tags, "members": [
                {"type": m.get("type"), "ref": _ident(m.get("ref"), f"Relation {rid}"), "role": m.get("role") or ""}
                for m in members]})
    return nodes, ways, relations


# ---- Finding the buildings -------------------------------------------------------------------------------------

def _is_building(tags):
    return bool(tags.get("building")) and tags.get("building") != "no"


def _way_points(way, nodes):
    """The way as a list of (node id, (lat, lon))."""
    if way["geom"] is not None:
        points = list(zip(way["refs"], way["geom"]))
    else:
        points = []
        for ref in way["refs"]:
            if ref not in nodes:
                raise _Broken(f"it uses node {ref}, which isn't in the data")
            points.append((ref, nodes[ref]))
    for ref, pos in points:
        if pos is None:
            raise _Broken(f"node {ref} has a position that isn't on the Earth" if ref > 0 else
                          "one of its points has a position that isn't on the Earth")
    return points


def _buildings(nodes, ways, relations):
    """The buildings as (lat, lon) rings, and the ones left out with their reasons."""
    by_id = {w["id"]: w for w in ways}
    used_as_outer = set()
    found_relations, left_out = {}, []
    for rel in relations:
        tags = rel["tags"]
        if tags.get("type") != "multipolygon" or not _is_building(tags):
            continue
        ways_used = [m for m in rel["members"] if m["type"] == "way" and (m["role"] or "outer") in ("outer", "inner")]
        used_as_outer.update(m["ref"] for m in ways_used if (m["role"] or "outer") == "outer")
        try:
            found_relations[rel["id"]] = _relation(rel, ways_used, by_id, nodes)
        except _Broken as e:
            left_out.append({"id": f"relation/{rel['id']}", "reason": str(e)})
    found = []
    for way in ways:
        if not _is_building(way["tags"]) or way["id"] in used_as_outer:
            continue   # (an old-style outer way tagged as the building itself is the relation's, not a second one)
        try:
            points = _way_points(way, nodes)
            if len(points) < 4 or points[0][0] != points[-1][0] and points[0][1] != points[-1][1]:
                raise _Broken("its outline isn't closed")
        except _Broken as e:
            left_out.append({"id": f"way/{way['id']}", "reason": str(e)})
            continue
        found.append({"id": f"way/{way['id']}", "outer": [p for _, p in points], "inner": [], "tags": way["tags"]})
    for rel in relations:
        found.extend(found_relations.get(rel["id"], []))
    return found, left_out


def _relation(rel, members, by_id, nodes):
    outer, inner = [], []
    for m in members:
        if m["ref"] not in by_id:
            raise _Broken(f"it uses way {m['ref']}, which isn't in the data")
        (outer if (m["role"] or "outer") == "outer" else inner).append(_way_points(by_id[m["ref"]], nodes))
    outer_rings, inner_rings = _join(outer), _join(inner)
    if not outer_rings:
        raise _Broken("it has no outer outline")
    holes = [[] for _ in outer_rings]
    for ring in inner_rings:
        home = [i for i, o in enumerate(outer_rings) if _inside(ring[0], o)]
        if not home:
            raise _Broken("it has a courtyard outside the building")
        holes[home[0]].append(ring)
    return [{"id": f"relation/{rel['id']}" + (f"#{n + 1}" if n else ""), "outer": o, "inner": h, "tags": rel["tags"]}
            for n, (o, h) in enumerate(zip(outer_rings, holes))]


def _join(pieces):
    """Join a relation's ways end to end into closed rings of (lat, lon)."""
    rings, open_pieces = [], []
    for p in pieces:
        if len(p) < 2:
            raise _Broken("it has a way with fewer than two nodes")
        (open_pieces if p[0][1] != p[-1][1] else rings).append(list(p))
    while open_pieces:
        ring = open_pieces.pop(0)
        while ring[0][1] != ring[-1][1]:   # joined by position, so stand-in ids never join by mistake
            end = ring[-1][1]
            for i, p in enumerate(open_pieces):
                if p[0][1] == end:
                    ring.extend(p[1:])
                elif p[-1][1] == end:
                    ring.extend(reversed(p[:-1]))
                else:
                    continue
                del open_pieces[i]
                break
            else:
                raise _Broken("its outline has a gap in it")
            if len(ring) > MAX_RING_POINTS:
                raise _Broken("its outline has too many points")
        rings.append(ring)
    return [[pos for _, pos in ring] for ring in rings]


def _inside(point, ring):
    """Whether a (lat, lon) point is inside a closed ring (ray casting)."""
    y, x = point
    hit = False
    for (y1, x1), (y2, x2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


# ---- Shapes in metres ------------------------------------------------------------------------------------------

def _ring_in_metres(ring, centre, clockwise):
    if len(ring) > MAX_RING_POINTS:
        raise _Broken(f"its outline has too many points ({len(ring):,})")
    lat0, lon0 = centre
    k = math.pi / 180 * EARTH_RADIUS
    across = math.cos(math.radians(lat0)) * k
    points = []
    for lat, lon in ring:
        dlon = (lon - lon0 + 180) % 360 - 180   # the short way round, across the date line too
        x, y = round(dlon * across, 2), round((lat - lat0) * k, 2)
        if abs(x) > MAX_SPREAD_M or abs(y) > MAX_SPREAD_M:
            raise _Broken(f"it's more than {MAX_SPREAD_M:,} m from the centre")
        if not points or points[-1] != (x, y):
            points.append((x, y))
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if len(points) < 3:
        raise _Broken("its outline has fewer than three corners")
    if len(points) > MOST_CORNERS:
        raise _Broken("its outline has more corners than a building has")
    if _crosses_itself(points):
        raise _Broken("its outline crosses itself")
    area = _signed_area(points)
    if abs(area) < 0.01:
        raise _Broken("its outline has no area")
    if (area < 0) != clockwise:
        points.reverse()
    return points + [points[0]]


def _signed_area(points):
    """Positive when the points run anticlockwise (x east, y north)."""
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1])) / 2


def _crosses_itself(points):
    """Whether any two edges of the ring (given without its closing point) meet, other than neighbours at their
    shared corner. Edges are swept from west to east, so only edges that overlap east-west are compared."""
    n = len(points)
    edges = sorted(((min(points[i][0], points[(i + 1) % n][0]), max(points[i][0], points[(i + 1) % n][0]), i)
                    for i in range(n)))
    active = []
    for x_min, x_max, i in edges:
        active = [e for e in active if e[1] >= x_min]
        for _, _, j in active:
            if abs(i - j) in (1, n - 1):
                if _overlap_along(points, i, j, n):
                    return True
                continue
            if _segments_meet(points[i], points[(i + 1) % n], points[j], points[(j + 1) % n]):
                return True
        active.append((x_min, x_max, i))
    return False


def _overlap_along(points, i, j, n):
    """Neighbouring edges that fold back along each other (a spike) count as crossing."""
    if (j + 1) % n == i:
        i, j = j, i
    a, b, c = points[i], points[(i + 1) % n], points[(j + 1) % n]
    cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    dot = (a[0] - b[0]) * (c[0] - b[0]) + (a[1] - b[1]) * (c[1] - b[1])
    return abs(cross) < 1e-9 and dot > 0


def _segments_meet(p1, p2, p3, p4):
    def side(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def on(a, b, c):
        return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])

    d1, d2, d3, d4 = side(p3, p4, p1), side(p3, p4, p2), side(p1, p2, p3), side(p1, p2, p4)
    if d1 != d2 and d3 != d4 and 0 not in (d1, d2, d3, d4):
        return True
    return ((d1 == 0 and on(p3, p4, p1)) or (d2 == 0 and on(p3, p4, p2)) or
            (d3 == 0 and on(p1, p2, p3)) or (d4 == 0 and on(p1, p2, p4)))


# ---- Tags ------------------------------------------------------------------------------------------------------

_LENGTH = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(m|metres?|meters?|ft|feet|')?\s*$", re.IGNORECASE)
_FEET_INCHES = re.compile(r"^\s*(\d+)\s*'\s*(\d+(?:\.\d+)?)\s*\"\s*$")


def _length(value):
    """A height tag in metres: "12", "12.5 m", "12,5", "40 ft", "40'" or "12'6\"". None if it can't be read."""
    if not value:
        return None
    m = _FEET_INCHES.match(value)
    if m:
        metres = int(m.group(1)) * 0.3048 + float(m.group(2)) * 0.0254
    else:
        m = _LENGTH.match(value)
        if not m:
            return None
        number = float(m.group(1).replace(",", "."))
        unit = (m.group(2) or "m").lower()
        metres = number * 0.3048 if unit in ("ft", "feet", "'") else number
    return round(metres, 2) if 0 < metres < 1000 else None


def _levels(value):
    """building:levels as a whole number, or None if it isn't one (OpenStreetMap sometimes has "2;3" or "2.5")."""
    if not value or not re.fullmatch(r"\s*\d{1,3}\s*", value):
        return None
    levels = int(value)
    return levels if 0 < levels <= 200 else None


# ---- Fetching from Overpass ------------------------------------------------------------------------------------

def _query(lat, lon, radius_m):
    return (f"[out:json][timeout:25];"
            f"(way[\"building\"](around:{radius_m},{lat},{lon});"
            f"relation[\"building\"][\"type\"=\"multipolygon\"](around:{radius_m},{lat},{lon}););"
            f"out body;>;out skel qt;")


def _still_new(when):
    """Whether an answer asked for at `when` (time.time(), or None) can still be used without asking again."""
    return when is not None and 0 <= time.time() - when < ASK_AGAIN


def _kept(path, most):
    """(the answer kept in a file while it's still new, when it was asked for, the answer kept however old), None for what there isn't."""
    try:
        if not path or os.path.getsize(path) > most:
            return None, None, None
        when = os.path.getmtime(path)
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None, None, None
    return (data, when, data) if _still_new(when) else (None, None, data)


def _keep(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def _cache_key(lat, lon, radius_m):
    """Rounded to 4 decimal places (about 11 m), so a nudge of the map pin reuses the same answer."""
    return f"{lat:.4f}_{lon:.4f}_{int(radius_m)}"


# (8.37, item 35) an address or postcode, turned into a position by OpenStreetMap's own search, Nominatim: only on the
# player's Find buildings when what they typed isn't a position or a map link; one request at a time, at least a
# second apart (Nominatim's usage policy), answers kept, the same generic User-Agent. Never called by tests.
SEARCH_URL = "https://nominatim.openstreetmap.org/search"
SEARCH_GAP = 1.5
SEARCH_MOST = 200            # characters of an address
SEARCH_BYTES = 200_000
_search_lock = threading.Lock()
_last_search = [0.0]
_search_cache = {}


class _SearchHops(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl or "")
        if u.scheme != "https" or (u.hostname or "").lower() != urllib.parse.urlparse(SEARCH_URL).hostname:
            raise ValueError("Couldn't find that place: OpenStreetMap's search sent the tracker somewhere else.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_search(request, timeout):
    """The one place the address search touches the network (tests stub find_place or this)."""
    return urllib.request.build_opener(_SearchHops).open(request, timeout=timeout)


def _ask_search(text):
    """Nominatim's answer to a place typed in (bytes)."""
    url = SEARCH_URL + "?" + urllib.parse.urlencode({"q": text, "format": "jsonv2", "limit": 1})
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with _open_search(request, 30) as answer:
            data = _read_within(answer, SEARCH_BYTES, 40)
    except urllib.error.HTTPError as e:
        raise ValueError(f"Couldn't find that place: OpenStreetMap's search said no (error {e.code}). Try again.") from None
    except (urllib.error.URLError, OSError) as e:
        log.info("OpenStreetMap's search didn't answer: %r", e)
        raise ValueError("Couldn't find that place: OpenStreetMap's search didn't answer. Try again.") from None
    finally:
        _last_search[0] = time.monotonic()
    if len(data) > SEARCH_BYTES:
        raise ValueError("Couldn't find that place: the answer was too big. Try again.")
    return data


def find_place(text, cache_dir=None):
    """(lat, lon, label) for an address or postcode, or None when OpenStreetMap's search knows no such place.
    Problems give a ValueError with a plain message."""
    text = " ".join(str(text or "").split())
    if not text or len(text) > SEARCH_MOST:
        return None
    key = hashlib.sha256(text.lower().encode("utf-8")).hexdigest()[:24]
    path = os.path.join(cache_dir, f"place_{key}.json") if cache_dir else None
    with _search_lock:
        if key in _search_cache and _still_new(_asked_at.get("place_" + key)):
            return _search_cache[key]
        (data, when, old), asked = _kept(path, SEARCH_BYTES), False
        if data is None:
            when, wait = time.time(), _last_search[0] + SEARCH_GAP - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                data, asked = _ask_search(text), True
            except ValueError:
                if old is None:
                    raise
                data, when = old, None   # (no answer today: the one kept before, and asked again next time)
        try:
            rows = json.loads(data.decode("utf-8"))
            if not isinstance(rows, list):
                raise ValueError
            got = None
            if rows:
                r = rows[0]
                lat, lon = _check_centre((float(r["lat"]), float(r["lon"])))
                got = (lat, lon, str(r.get("display_name") or text)[:200])
        except (ValueError, KeyError, TypeError, UnicodeDecodeError):
            raise ValueError("Couldn't find that place: OpenStreetMap's search sent something unexpected. Try again.") from None
        _search_cache[key], _asked_at["place_" + key] = got, when
        while len(_search_cache) > MEMORY_KEPT:
            gone = next(iter(_search_cache))
            _search_cache.pop(gone)
            _asked_at.pop("place_" + gone, None)
        if path and asked:
            _keep(path, data)
        return got


class _Hops(urllib.request.HTTPRedirectHandler):
    """Overpass only, https only, checked before a redirect is followed (readiness review)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl or "")
        if u.scheme != "https" or (u.hostname or "").lower() != urllib.parse.urlparse(OVERPASS_URL).hostname:
            raise ValueError("Couldn't get the map: OpenStreetMap's map service sent the tracker somewhere else.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(request, timeout):
    """The one place that touches the network (tests never reach it)."""
    return urllib.request.build_opener(_Hops).open(request, timeout=timeout)


def _read_within(answer, limit, seconds, clock=time.monotonic):
    """Up to limit + 1 bytes, given up once `seconds` have passed in all (the socket's time limit is for each read)."""
    end, chunks, got = clock() + seconds, [], 0
    while got <= limit:
        piece = answer.read(min(256 * 1024, limit + 1 - got))
        if not piece:
            break
        chunks.append(piece)
        got += len(piece)
        if clock() > end:
            raise TimeoutError("it took too long")
    return b"".join(chunks)


def _remember(key, data, when):
    """Kept in memory, the oldest let go past MEMORY_KEPT (a long session of moving the pin grew without end)."""
    _memory_cache.pop(key, None)
    _memory_cache[key], _asked_at[key] = data, when
    while len(_memory_cache) > MEMORY_KEPT:
        gone = next(iter(_memory_cache))
        _memory_cache.pop(gone)
        _asked_at.pop(gone, None)


def _ask_overpass(lat, lon, radius_m):
    """Overpass's answer (bytes), checked to be usable map data."""
    body = urllib.parse.urlencode({"data": _query(round(lat, 6), round(lon, 6), radius_m)}).encode("ascii")
    request = urllib.request.Request(OVERPASS_URL, data=body, headers={"User-Agent": USER_AGENT})
    try:
        with _open(request, TIMEOUT) as answer:
            data = _read_within(answer, MAX_BYTES, WHOLE_TIME)
    except urllib.error.HTTPError as e:
        if e.code in (429, 502, 503, 504):   # Overpass answers these when it's overloaded
            raise ValueError("Couldn't get the map: OpenStreetMap's map service is busy. Try again in a minute.") from None
        raise ValueError(f"Couldn't get the map: OpenStreetMap's map service said no (error {e.code}). Try again.") from None
    except (urllib.error.URLError, OSError) as e:
        log.info("OpenStreetMap's map service didn't answer: %r", e)
        raise ValueError("Couldn't get the map: OpenStreetMap's map service didn't answer. Try again.") from None
    finally:
        _last_fetch[0] = time.monotonic()
    if len(data) > MAX_BYTES:
        raise ValueError("Couldn't get the map: the answer was too big. Try a smaller distance.")
    outlines(data)   # checks it's usable map data before keeping it
    return data


def fetch_area(lat, lon, radius_m=60, cache_dir=None, told=None):
    """Ask the public Overpass API for buildings within radius_m (capped at 150 m). Returns raw bytes for
    outlines(). Generic User-Agent naming the app only (no personal details), one request at a time, a
    timeout, results cached by rounded position, and Overpass's usage policy followed. Never called by tests.

    Answers are kept in memory, and in cache_dir as well when one is given, and asked for again after ASK_AGAIN;
    if the service doesn't answer then, the kept one is used, and told["kept"] is when it was got (722). Problems (no connection, Overpass busy,
    an answer that isn't map data) give a ValueError with a plain message."""
    lat, lon = _check_centre((lat, lon))
    try:
        radius_m = max(1, min(MAX_RADIUS, int(radius_m)))
    except (TypeError, ValueError):
        raise ValueError("The distance should be a number of metres.") from None
    key = _cache_key(lat, lon, radius_m)
    path = os.path.join(cache_dir, f"osm_{key}.json") if cache_dir else None
    with _fetch_lock:   # one request at a time, from every caller
        if key in _memory_cache and _still_new(_asked_at.get(key)):
            return _memory_cache[key]
        data, when, old = _kept(path, MAX_BYTES)
        if data is not None:
            _remember(key, data, when)
            return data
        wait = _last_fetch[0] + GAP - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            data = _ask_overpass(lat, lon, radius_m)
        except ValueError:
            if old is None:
                raise
            if told is not None:
                told["kept"] = os.path.getmtime(path)
            return old   # (no answer today: the one kept before, and asked again next time)
        _remember(key, data, time.time())
        if path:
            _keep(path, data)
        return data
