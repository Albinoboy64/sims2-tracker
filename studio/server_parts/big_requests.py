# (audit of 8.47, item 6) A request bigger than MAX_BODY, sent in pieces. One request is never read past MAX_BODY, so a
# floor plan photo, a room scan or a recolour with several photos in it was refused before its handler, which allows far
# more, ever saw it. The page (web/bigsend.js) sends such a request's JSON text in pieces to /api/studio/pieces; the last
# piece runs it as if it had come whole. Only the routes below, each to its own limit. Pieces wait in memory, a few
# requests at a time, and are dropped when the rest doesn't come.
def _big_limits():
    from studio import osm_outline, planread, roomscan
    b64 = lambda n: n * 4 // 3 + 10_000   # (the file as base64, and the rest of the request)
    made = 40_000_000                     # (a picture for each part of what's made)
    return {"/api/studio/lots/planread": b64(planread.MAX_BYTES), "/api/studio/lots/scan": b64(roomscan.MAX_BYTES),
            "/api/studio/lots/area": b64(osm_outline.MAX_BYTES),
            "/api/studio/make/preview": made, "/api/studio/make/check": made, "/api/studio/make": made,
            "/api/studio/make/draft/keep": MAX_DRAFT, "/api/studio/made/again": MAX_DRAFT,
            "/api/studio/tables/shape": made, "/api/studio/tables/check": made, "/api/studio/tables/put": made,
            "/api/studio/decor/shape": made, "/api/studio/decor/check": made, "/api/studio/decor/put": made}


BIG_AT_ONCE = 4        # requests arriving in pieces at the same time
BIG_WAIT = 60          # seconds between two pieces before the request is dropped
TOO_BIG = "it's too big to send"
_big = {}
_big_lock = threading.Lock()


def big_request(h, body):
    """One piece: {"id", "path", "at", "total", "text"}. Answers {"got": n} until the last, then what the request answers."""
    rid, path, at, total, text = (body.get(k) for k in ("id", "path", "at", "total", "text"))
    whole = lambda n: type(n) is int
    if (not isinstance(rid, str) or not re.fullmatch(r"[0-9a-f]{16}", rid) or not isinstance(text, str) or not text
            or not whole(at) or not whole(total) or not 0 <= at < total or at + len(text) > total):
        raise Bad("bad request")
    limit = _big_limits().get(path) if isinstance(path, str) else None
    if limit is None or total > limit:
        raise Bad(TOO_BIG)
    now = time.monotonic()
    with _big_lock:
        for k in [k for k, r in _big.items() if now - r["t"] > BIG_WAIT]:
            del _big[k]
        r = _big.get(rid)
        if at == 0:
            if r is None and len(_big) >= BIG_AT_ONCE:
                raise Bad("the tracker is still busy with other big pictures")
            r = _big[rid] = {"path": path, "total": total, "n": 0, "bits": [], "t": now}
        elif r is None or r["path"] != path or r["total"] != total or r["n"] != at:
            _big.pop(rid, None)
            raise Bad("part of it didn't arrive")
        r["bits"].append(text)
        r["n"] += len(text)
        r["t"] = now
        if r["n"] < total:
            return h._send(200, {"got": r["n"]})
        del _big[rid]
    try:
        asked = json.loads("".join(r["bits"]), parse_constant=_big_constant)
    except (ValueError, RecursionError):
        raise Bad("bad request") from None
    if not isinstance(asked, dict):
        raise Bad("bad request")
    return handle_post(h, path, asked)


def _big_constant(name):   # (NaN and Infinity are refused, as in a whole request)
    raise ValueError(name)
