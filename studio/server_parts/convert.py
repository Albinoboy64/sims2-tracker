# Sims 2 Tracker Studio's server: a video this window can't play, made into one it can by Windows' own converter (8.47, OUTSTANDING 37;
# studio/videoconvert.py). One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

# The page sends the player's video in pieces into <data>/studio/convert, one at a time; once made, the page takes the new one and both are
# deleted. Anything left from a page that was closed goes when the next starts, or a day later.
CONVERT_PIECE = 2_500_000
_convert = {}       # {"id", "source", "target", "size", "job"} of the one there is


def _convert_folder(sc):
    return os.path.join(sc.root, "convert")


def _convert_clear(sc):
    job = _convert.get("job")
    if job:
        job.stop()
        job.wait(5)
    _convert.clear()
    folder = _convert_folder(sc)
    for f in os.listdir(folder) if os.path.isdir(folder) else ():
        if re.fullmatch(r"[0-9a-f]{16}\.[a-z0-9]{2,5}", f):
            try:
                os.remove(os.path.join(folder, f))
            except OSError:
                pass   # (still open for a moment: gone next time)


def video_convert(sc, body):
    """op "start" ({"name", "size", "data"}: its first piece; {"id"}), "add" ({"id", "at", "data"}), "go" ({"id"}) and "stop" ({"id"})."""
    from studio import videoconvert
    op = body.get("op")

    def piece():
        d = body.get("data")
        if not isinstance(d, str) or len(d) > CONVERT_PIECE * 4 // 3 + 8:
            raise Bad("bad request")
        try:
            return base64.b64decode(d, validate=True)
        except ValueError:
            raise Bad("bad request") from None
    with _lock:
        if op == "start":
            name, size = body.get("name"), body.get("size")
            if not isinstance(name, str) or type(size) is not int or size <= 0:
                raise Bad("bad request")
            ext = os.path.splitext(name)[1].lower()[1:]
            if ext not in videoconvert.KINDS:
                return {"error": "Couldn't convert it: it isn't a kind of video Windows reads."}
            if size > videoconvert.MOST_BYTES:
                return {"error": "Couldn't convert it: it's over 4 GB. Try a shorter one."}
            first = piece()
            if first[4:8] == b"ftyp":   # (Windows goes by the file's name: a wrongly named one gets its own kind's)
                ext = "mov" if first[8:12] == b"qt  " else "mp4"
            elif first[:4] == b"\x1a\x45\xdf\xa3":
                ext = "mkv"
            elif first[:4] == b"RIFF" and first[8:12] == b"AVI ":
                ext = "avi"
            _convert_clear(sc)
            folder, vid = _convert_folder(sc), secrets.token_hex(8)
            os.makedirs(folder, exist_ok=True)
            if shutil.disk_usage(folder).free < 3 * size + 500_000_000:
                return {"error": "Couldn't convert it: there isn't enough room on the disk the tracker's data is on."}
            _convert.update(id=vid, source=os.path.join(folder, "%s.%s" % (vid, ext)), target=os.path.join(folder, "%s.made" % vid), size=size, job=None)
            with open(_convert["source"], "wb") as f:
                f.write(first)
            return {"id": vid, "at": len(first)}
        if not _convert or body.get("id") != _convert.get("id"):
            raise Bad("that video isn't being converted any more")
        if op == "add":
            at, data = body.get("at"), piece()
            if _convert["job"] or type(at) is not int or at != os.path.getsize(_convert["source"]) or at + len(data) > _convert["size"]:
                raise Bad("that piece didn't arrive properly")
            with open(_convert["source"], "ab") as f:
                f.write(data)
            return {"at": at + len(data)}
        if op == "go":
            if not _convert["job"]:
                if os.path.getsize(_convert["source"]) != _convert["size"]:
                    raise Bad("that video didn't arrive properly")
                _convert["job"] = videoconvert.Job(_convert["source"], _convert["target"])
            return {"ok": True}
        if op == "stop":
            _convert_clear(sc)
            return {"ok": True}
    raise Bad("bad request")


def video_convert_state(qs):
    """{"state": "busy", "done", "failed" or "gone", "pct", "why"}."""
    job = _convert.get("job") if qs.get("id", [""])[0] == _convert.get("id") else None
    return {"state": job.state, "pct": job.pct, "why": job.why} if job else {"state": "gone", "pct": 0, "why": "it was stopped"}


def video_convert_file(h, qs):
    job = _convert.get("job") if qs.get("id", [""])[0] == _convert.get("id") else None
    if not job or job.state != "done":
        return h._send(404, {"error": "not found"})
    return _send_path(h, _convert["target"], "video/mp4", {"Cache-Control": "no-store"})
