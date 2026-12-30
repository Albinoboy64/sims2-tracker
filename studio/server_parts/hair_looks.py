# (637's other half, 28 Dec 2026) What the picture-matching model makes of each hairstyle's drawing, for finding the
# closest hairstyle to a photo by its look (web/scene/hair_match.js). The game's own come with Studio
# (web/hair_looks.json); a Downloads hairstyle's are worked out on this PC the first time it's compared and kept in
# <data>/studio/hairlooks.json. Each is numbers only: a view's 768, as signed bytes in base64, front and part turned.
# They belong to one model: with another, the file is started again. Clothes' numbers (P1; clothes_looks.py) are kept the same way in a
# file of their own, three views each.
HAIR_LOOKS_MOST = 6000
HAIR_LOOK_BYTES = 768 * 2
_HAIR_LOOK_ID = re.compile(r"(Adult|Teen|Child|Elder)\|[fm]\|[^|\x00-\x1f]{1,200}\|[^|\x00-\x1f]{1,300}\|[0-9]{1,16}-[0-9]{1,16}")


def hair_stamp(planner, pi):
    """"size-time" of the Downloads file a hairstyle comes from, so a changed file's hairstyles are looked at again."""
    pkgs = planner.install.idx.get("pkgs") or []
    if not _is_cc(planner, pi) or not 0 <= pi < len(pkgs):
        return ""
    try:
        s = os.stat(pkgs[pi])
    except OSError:
        return ""
    return "%d-%d" % (s.st_size, int(s.st_mtime))


def _hair_look_ok(k, v, size=HAIR_LOOK_BYTES):
    if not isinstance(k, str) or not _HAIR_LOOK_ID.fullmatch(k) or not isinstance(v, str) or len(v) != (size + 2) // 3 * 4:
        return False
    try:
        return len(base64.b64decode(v, validate=True)) == size
    except ValueError:
        return False


def _hair_looks_path(h, name="hairlooks.json"):
    return os.path.join(_scenes(h).root, name)


def _hair_looks_kept(h, name="hairlooks.json", size=HAIR_LOOK_BYTES):
    try:
        doc = Scenes._read(_hair_looks_path(h, name), HAIR_LOOKS_MOST * (size + 2500))
    except Bad:   # (damaged: they're worked out again)
        return {}
    if not isinstance(doc, dict) or doc.get("model") != MODEL["sha256"][:16] or not isinstance(doc.get("looks"), dict):
        return {}
    return {k: v for k, v in doc["looks"].items() if _hair_look_ok(k, v, size)}


def hair_looks(h, name="hairlooks.json", size=HAIR_LOOK_BYTES):
    """{"model": is the picture-matching model on this PC, "looks": the Downloads hairstyles' kept numbers}."""
    here = ONLINE_ON and os.path.isfile(model_path(h))
    return {"on": ONLINE_ON, "model": here, "of": MODEL["sha256"][:16], "model_job": dict(_model_job), "model_mb": round(MODEL["size"] / 1e6),
            "looks": _hair_looks_kept(h, name, size) if here else {}}


def hair_looks_keep(h, body, name="hairlooks.json", size=HAIR_LOOK_BYTES):
    """Keeps a few more: {"looks": {id: numbers}}. The oldest go once there are HAIR_LOOKS_MOST."""
    got = body.get("looks")
    if set(body) != {"looks"} or not isinstance(got, dict) or not 1 <= len(got) <= 100 or not all(_hair_look_ok(k, v, size) for k, v in got.items()):
        raise Bad("bad request")
    with _lock:
        old = {k: v for k, v in _hair_looks_kept(h, name, size).items() if k not in got}
        keep = {**old, **got}
        keep = dict(list(keep.items())[-HAIR_LOOKS_MOST:])
        os.makedirs(os.path.dirname(_hair_looks_path(h, name)), exist_ok=True)
        safefile.write_json(_hair_looks_path(h, name), {"model": MODEL["sha256"][:16], "looks": keep}, separators=(",", ":"))
    return {"kept": len(got)}
