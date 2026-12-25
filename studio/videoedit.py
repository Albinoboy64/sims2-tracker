"""Sims 2 Tracker Studio: the video editor's store (1.07). One folder per video, <data>/studio/edits/<id> (16 hex
characters), holding:
- project.json: the video's plan (its clips in order, titles, music and sounds), checked against a fixed layout
  (check_project) on the way in and out, so nothing else is ever kept or sent back;
- media/<m>.mp4: a clip's own video, drawn frame by frame in the page (a moment from Scene) or a copy of a music
  video the tracker made; media/<m>.jpg or .png: a picture; media/<m>.json: the copy of the scene a clip came from,
  checked as saved scenes are, so Change it in Scene can open it again;
- out.part, then made/<name>.mp4: the finished video as it's written, carried on after a stop as music videos are.
A video's media is written only through this file, inside the video's own folder. Nothing here touches the game.
"""
import base64
import json
import math
import os
import re
import shutil
import threading
import time

import safefile
import upkeep

ID = re.compile(r"[0-9a-f]{16}")
MEDIA = re.compile(r"[0-9a-f]{16}\.(mp4|jpg|png)")
CLIP_ID = re.compile(r"[0-9a-f]{8}")
# (as a scene's music names its sound; (Phase 5, P9) "radio:" a song put on the game's radio)
SOUND_SRC = re.compile(r"game:[a-z0-9_.-]{1,60}:[0-9a-f]{8}|own:[0-9a-f]{16}|radio:[0-9a-f]{16}")
MAX_PROJECT = 1_000_000
MAX_PIECE = 2_600_000         # (bytes of a video in one request, sent as base64)
MAX_MEDIA = 2_000_000_000     # (one clip's video: a minute at 1080 lines is about 80 MB)
MAX_OUT = 4_000_000_000
MAX_PICTURE = 25_000_000
MAX_SECONDS = 600             # (a video of up to 10 minutes)
MAX_CLIPS, MAX_TITLES, MAX_SOUNDS = 200, 100, 100
NAME_LEN = 80
JOINS = ("cut", "xfade", "black", "white", "slide")
CAMS = ("none", "in", "out", "left", "right")
TITLE_STYLES = ("low", "mid", "top", "roll")
FONTS = ("plain", "bold", "film")
COLOURS = ("white", "black", "yellow", "pink", "blue")
INK_CODE = re.compile(r"#[0-9a-f]{6}")
CARD_BGS = ("black", "white", "grey", "blue", "green", "pink")
_lock = threading.Lock()


class EditError(ValueError):
    """Why it couldn't be done (shown to the player after "Couldn't ...: ")."""


# ---- the plan's fixed layout
def _bad(what):
    raise EditError(what)


def _obj(v, keys, what):
    if not isinstance(v, dict) or any(not isinstance(k, str) or k not in keys for k in v):
        _bad(f"the video's {what} is damaged")
    return v


def _num(v, lo, hi, what, default=None):
    if v is None and default is not None:
        return default
    if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > 1e15 or not math.isfinite(v) or not lo <= v <= hi:
        _bad(f"the video's {what} is damaged")
    return round(float(v), 3)


def _txt(v, n, what, pat=None, default=""):
    if v is None:
        return default
    if not isinstance(v, str) or len(v) > n or re.search(r"[\x00-\x1f\x7f]", v) or (pat and not re.fullmatch(pat, v)):
        _bad(f"the video's {what} is damaged")
    return v


def _pick(v, allowed, what, default):
    if v is None:
        return default
    if v not in allowed:
        _bad(f"the video's {what} is damaged")
    return v


def _ink(v):
    """(8.37, item 48) a title's colour: one of the named ones, or a colour code "#rrggbb" from the colour picker."""
    if isinstance(v, str) and INK_CODE.fullmatch(v):
        return v
    return _pick(v, COLOURS, "colour", "white")


def _join(v):
    v = _obj(v if v is not None else {}, ("k", "d"), "join")
    return {"k": _pick(v.get("k"), JOINS, "join", "xfade"), "d": _num(v.get("d"), 0.1, 2, "join's length", 0.5)}


CLIP_KEYS = ("id", "kind", "m", "name", "len", "in", "out", "join", "cam", "camFrom", "camTo", "vol", "text", "text2", "font", "colour", "bg", "sound", "speed", "vary", "pair")
PAIR_KEYS = ("id", "kind", "m", "name", "len", "in", "out", "sound", "vol", "speed", "place")
PLACES = ("right", "left", "bottom", "tl", "tr", "bl", "br")   # (8.45: where the second of two pictures goes)
VARY_MOST = 12


def _speed(v):
    """(8.45) how fast a clip's own video plays, or None for as it is."""
    v = _num(v, 0.25, 4, "clip's speed", 1.0)
    return None if v == 1 else v


def clip_seconds(c):
    """How long a checked clip lasts in the video."""
    return (c["out"] - c["in"]) / c.get("speed", 1)


def _vary(v, length):
    """(8.45) a volume that changes: [[seconds into the media, 0 to 1]], in order; [] for none."""
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > VARY_MOST or len(v) == 1 or any(not isinstance(p, list) or len(p) != 2 for p in v):
        _bad("the video's volume is damaged")
    out = [[_num(m, 0, length + 0.001, "volume"), _num(g, 0, 1, "volume")] for m, g in v]
    if any(b[0] <= a[0] for a, b in zip(out, out[1:])):
        _bad("the video's volume is damaged")
    return out


def _pair(p):
    """(8.45) the second of two pictures shown at once: a clip's file and part, and where it goes."""
    p = _obj(p, PAIR_KEYS, "second picture")
    kind = _pick(p.get("kind"), ("scene", "mv", "vid", "pic"), "second picture", None) or _bad("the video's second picture is damaged")
    q = _clip({k: v for k, v in p.items() if k != "place"} | {"kind": kind})
    return {**{k: q[k] for k in PAIR_KEYS if k in q}, "place": _pick(p.get("place"), PLACES, "second picture's place", "right")}


def _clip(c):
    c = _obj(c, CLIP_KEYS, "clip")
    kind = _pick(c.get("kind"), ("scene", "mv", "vid", "pic", "card"), "clip", None)   # (vid: a video file from the PC, 1.07)
    if kind is None:
        _bad("a clip in the video has no kind")
    length = _num(c.get("len"), 0.1, 3600, "clip's length")
    a, b = _num(c.get("in"), 0, length, "clip's start", 0.0), _num(c.get("out"), 0, length, "clip's end", length)
    if b - a < 0.099:
        _bad("a clip in the video is too short")
    m = _txt(c.get("m"), 40, "clip's file", MEDIA.pattern if kind != "card" else r"", "")
    if (kind != "card") != bool(m):
        _bad("a clip in the video has no file" if kind != "card" else "a title card has a file")
    if kind == "pic" and not m.endswith((".jpg", ".png")) or kind in ("scene", "mv", "vid") and not m.endswith(".mp4"):
        _bad("a clip's file isn't the right kind")
    out = {"id": _txt(c.get("id"), 8, "clip", CLIP_ID.pattern) or _bad("a clip in the video has no ID"), "kind": kind, "m": m,
           "name": _txt(c.get("name"), 120, "clip's name"), "len": length, "in": a, "out": b, "join": _join(c.get("join")),
           "cam": _pick(c.get("cam"), CAMS, "camera move", "none"), "vol": _num(c.get("vol"), 0, 1, "clip's volume", 1.0),
           "sound": bool(c.get("sound")) if isinstance(c.get("sound"), bool) or c.get("sound") is None else _bad("the video's clip is damaged")}
    if c.get("camFrom") is not None or c.get("camTo") is not None:   # (8.37: a split clip's share of its camera move)
        f0, f1 = _num(c.get("camFrom"), 0, 1, "camera move", 0.0), _num(c.get("camTo"), 0, 1, "camera move", 1.0)
        if f1 < f0:
            _bad("the video's camera move is damaged")
        out.update({"camFrom": f0, "camTo": f1})
    speed, vary = _speed(c.get("speed")), _vary(c.get("vary"), length)
    if speed is not None:
        if kind in ("pic", "card") or (b - a) / speed < 0.099:
            _bad("a clip's speed is damaged")
        out["speed"] = speed
    if vary:
        out["vary"] = vary
    if c.get("pair") is not None:
        if kind == "card":
            _bad("a title card can't have a second picture")
        out["pair"] = _pair(c["pair"])
    if kind == "card":
        out.update({"text": _txt(c.get("text"), 120, "title"), "text2": _txt(c.get("text2"), 120, "title"),
                    "font": _pick(c.get("font"), FONTS, "lettering", "plain"), "colour": _ink(c.get("colour")),
                    "bg": _pick(c.get("bg"), CARD_BGS, "card's colour", "black")})
    return out


def _title(t):
    t = _obj(t, ("id", "at", "dur", "text", "text2", "style", "font", "colour", "fade"), "title")
    return {"id": _txt(t.get("id"), 8, "title", CLIP_ID.pattern) or _bad("a title in the video has no ID"),
            "at": _num(t.get("at"), 0, MAX_SECONDS, "title's time"), "dur": _num(t.get("dur"), 0.2, MAX_SECONDS, "title's length"),
            "text": _txt(t.get("text"), 120, "title"), "text2": _txt(t.get("text2"), 120, "title"),
            "style": _pick(t.get("style"), TITLE_STYLES, "title's style", "low"), "font": _pick(t.get("font"), FONTS, "lettering", "plain"),
            "colour": _ink(t.get("colour")), "fade": t.get("fade") is not False}


def _sound(s):
    s = _obj(s, ("id", "row", "src", "name", "at", "in", "dur", "len", "vol", "fade", "vary"), "sound")
    length = _num(s.get("len"), 0.1, 3600, "sound's length")
    a = _num(s.get("in"), 0, length, "sound's start", 0.0)
    vary = _vary(s.get("vary"), length)
    return {**({"vary": vary} if vary else {}), "id": _txt(s.get("id"), 8, "sound", CLIP_ID.pattern) or _bad("a sound in the video has no ID"),
            "row": _pick(s.get("row"), ("music", "sounds"), "sound's row", "music"),
            "src": _txt(s.get("src"), 80, "sound", SOUND_SRC.pattern) or _bad("a sound in the video has nothing to play"),
            "name": _txt(s.get("name"), 120, "sound's name"), "at": _num(s.get("at"), 0, MAX_SECONDS, "sound's time"),
            "in": a, "dur": _num(s.get("dur"), 0.1, length - a + 0.001, "sound's length"), "len": length,
            "vol": _num(s.get("vol"), 0, 1, "sound's volume", 0.8), "fade": s.get("fade") is not False}


def check_project(p):
    """The video's plan in its fixed layout, every value checked; raises EditError otherwise."""
    p = _obj(p, ("v", "name", "join", "start", "end", "size", "clips", "titles", "sounds"), "layout")
    if p.get("v") != 1 or isinstance(p.get("v"), bool):
        _bad("this video was made by a newer Studio" if isinstance(p.get("v"), int) and not isinstance(p.get("v"), bool) and p["v"] > 1
             else "the video is damaged")
    clips, titles, sounds = p.get("clips") or [], p.get("titles") or [], p.get("sounds") or []
    if not all(isinstance(x, list) for x in (clips, titles, sounds)):
        _bad("the video is damaged")
    if len(clips) > MAX_CLIPS or len(titles) > MAX_TITLES or len(sounds) > MAX_SOUNDS:
        _bad("the video has too many clips, titles or sounds")
    out = {"v": 1, "name": _txt(p.get("name"), NAME_LEN, "name").strip(), "join": _join(p.get("join")),
           "start": _pick(p.get("start"), ("fade", "cut"), "start", "fade"), "end": _pick(p.get("end"), ("fade", "cut"), "end", "fade"),
           "size": _pick(p.get("size"), ("720", "1080"), "size", "1080"),
           "clips": [_clip(c) for c in clips], "titles": [_title(t) for t in titles], "sounds": [_sound(s) for s in sounds]}
    for kind, items in (("clip", out["clips"]), ("title", out["titles"]), ("sound", out["sounds"])):
        if len({x["id"] for x in items}) != len(items):
            _bad(f"two {kind}s in the video have the same ID")
    if len({x["id"] for c in out["clips"] for x in (c, c.get("pair")) if x}) != len(out["clips"]) + sum("pair" in c for c in out["clips"]):
        _bad("two clips in the video have the same ID")
    if sum(clip_seconds(c) for c in out["clips"]) > MAX_SECONDS + 1:
        _bad("the video is longer than 10 minutes")
    return out


def media_of(p):
    """Every clip of a checked video that has a file, the second pictures too."""
    return [x for c in p["clips"] for x in (c, c.get("pair")) if x]


def blank(name=""):
    return {"v": 1, "name": name, "join": {"k": "xfade", "d": 0.5}, "start": "fade", "end": "fade", "size": "1080", "clips": [], "titles": [], "sounds": []}


_RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)   # (Windows' device names, which no file can have)


def _safe_name(name):
    name = re.sub(r"[^\w .'()-]", "", str(name or ""), flags=re.UNICODE).strip(" .")[:80]
    if _RESERVED.fullmatch(name):
        name = "Video " + name
    return name or "Video"


def _b64(data, limit):
    if not isinstance(data, str) or len(data) > limit * 4 // 3 + 8:
        _bad("that piece didn't arrive properly")
    try:
        return base64.b64decode(data, validate=True)
    except ValueError:
        _bad("that piece didn't arrive properly")


class Edits:
    def __init__(self, studio_root):
        self.studio = studio_root
        self.root = os.path.join(studio_root, "edits")

    def _dir(self, vid):
        if not isinstance(vid, str) or not ID.fullmatch(vid):
            _bad("that video isn't one the tracker knows")
        d = os.path.join(self.root, vid)
        if not os.path.isdir(d):
            _bad("that video isn't kept any more")
        return d

    @staticmethod
    def _read(d):
        try:
            with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
                return check_project(json.load(f))
        except (OSError, ValueError):
            raise EditError("its saved plan couldn't be read") from None

    def list(self):
        """The videos, newest first: [{id, name, at, clips, dur, file}]."""
        out = []
        if not os.path.isdir(self.root):
            return out
        for vid in os.listdir(self.root):
            d = os.path.join(self.root, vid)
            if not ID.fullmatch(vid) or not os.path.isdir(d):
                continue
            try:
                p = self._read(d)
                at = os.path.getmtime(os.path.join(d, "project.json"))
            except (EditError, OSError):
                continue
            out.append({"id": vid, "name": p["name"], "at": int(at), "clips": len(p["clips"]),
                        "dur": round(sum(clip_seconds(c) for c in p["clips"]), 1), "file": self._final(d) or ""})
        return sorted(out, key=lambda r: -r["at"])

    def save(self, vid, project):
        """Keeps the plan (a new video when vid is None). Answers {id}."""
        p = check_project(project)
        raw = json.dumps(p, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_PROJECT:
            _bad("it holds too much")
        with _lock:
            if vid is None:
                vid = os.urandom(8).hex()
                d = os.path.join(self.root, vid)
                os.makedirs(os.path.join(d, "media"), exist_ok=True)
            else:
                d = self._dir(vid)
            safefile.write_bytes(os.path.join(d, "project.json"), raw)
            # (each file the plan names is marked as used now, so one taken out of the plan is kept for a day after
            # its last use, where Undo can still bring it back; see _prune)
            now = time.time()
            for c in media_of(p):
                for f in ([c["m"]] + ([c["m"][:-4] + ".json"] if c["kind"] == "scene" else [])) if c["m"] else []:
                    try:
                        os.utime(os.path.join(d, "media", f), (now, now))
                    except OSError:
                        pass
        return {"id": vid}

    def get(self, vid):
        d = self._dir(vid)
        p = self._read(d)
        self._prune(d, p)
        return {"id": vid, "project": p, "media": self._media(d), "out": self._out_state(d)}

    @staticmethod
    def _media(d):
        try:
            return sorted(f for f in os.listdir(os.path.join(d, "media")) if MEDIA.fullmatch(f))
        except OSError:
            return []

    def _prune(self, d, p, older=86400):
        """Media no clip names any more goes a day after it was last used (so Undo can still bring a clip back the
        same day); a clip's video left half-written goes too."""
        used = {c["m"] for c in media_of(p) if c["m"]}
        used |= {c["m"][:-4] + ".json" for c in media_of(p) if c["kind"] == "scene"}
        folder, now = os.path.join(d, "media"), time.time()
        try:
            names = os.listdir(folder)
        except OSError:
            return
        for f in names:
            if f in used or not re.fullmatch(r"[0-9a-f]{16}\.(mp4|jpg|png|json|part)", f):
                continue
            path = os.path.join(folder, f)
            try:
                if now - os.path.getmtime(path) > older:
                    os.remove(path)
            except OSError:
                pass

    def media_path(self, vid, name):
        """(its type, its path) for a clip's video or picture."""
        d = self._dir(vid)
        if not isinstance(name, str) or not MEDIA.fullmatch(name):
            _bad("that clip isn't one the tracker knows")
        path = os.path.join(d, "media", name)
        if not os.path.isfile(path):
            _bad("that clip's file isn't kept any more")
        ext = name.rsplit(".", 1)[1]
        return {"mp4": "video/mp4", "jpg": "image/jpeg", "png": "image/png"}[ext], path

    # ---- a clip's own video, drawn in the page and written in pieces
    def media_out(self, vid, body):
        """op "start": a new file (answers its name m); "add": bytes at offset `at` (anything past it is cut off
        first); "patch": a few bytes near the start; "end": the file made whole (renamed from .part to .mp4)."""
        d = self._dir(vid)
        op = body.get("op")
        if op == "start":
            m = os.urandom(8).hex()
            raw = _b64(body.get("data"), MAX_PIECE)
            with _lock:
                safefile.write_bytes(os.path.join(d, "media", m + ".part"), raw)
            return {"m": m + ".mp4", "size": len(raw)}
        m = body.get("m")
        if not isinstance(m, str) or not re.fullmatch(r"[0-9a-f]{16}\.mp4", m):
            _bad("that clip isn't one the tracker knows")
        part = os.path.join(d, "media", m[:-4] + ".part")
        if op == "drop":
            try:
                os.remove(part)
            except OSError:
                pass
            return {"dropped": True}
        with _lock:
            size = os.path.getsize(part) if os.path.isfile(part) else -1
            if size < 0:
                _bad("the clip's video wasn't started")
            if op == "end":
                # (1.07: a video file from the PC comes this way too) an MP4 or MOV starts with its ftyp box
                with open(part, "rb") as f:
                    head = f.read(12)
                if len(head) < 12 or head[4:8] != b"ftyp":
                    try:
                        os.remove(part)
                    except OSError:
                        pass
                    _bad("it isn't an MP4 or MOV video")
                os.replace(part, os.path.join(d, "media", m))
                return {"m": m}
            raw = _b64(body.get("data"), MAX_PIECE)
            at = body.get("at")
            if op == "add":
                if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at <= size:
                    _bad("the clip's pieces arrived out of order")
                if at + len(raw) > MAX_MEDIA:
                    _bad("the clip is too big")
                with open(part, "r+b") as f:
                    f.truncate(at)
                    f.seek(at)
                    f.write(raw)
            elif op == "patch":
                if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at <= 4096 or len(raw) > 64 or at + len(raw) > size:
                    _bad("that piece didn't arrive properly")
                with open(part, "r+b") as f:
                    f.seek(at)
                    f.write(raw)
            else:
                _bad("that isn't something Studio can do")
            return {"size": os.path.getsize(part)}

    def save_scene(self, vid, m, scene):
        """The copy of the scene a clip came from, checked as saved scenes are, beside the clip's video."""
        from studio.studio_server import check_scene, Bad
        d = self._dir(vid)
        if not isinstance(m, str) or not re.fullmatch(r"[0-9a-f]{16}\.mp4", m):
            _bad("that clip isn't one the tracker knows")
        try:
            doc = check_scene(scene)
        except Bad as e:
            raise EditError(str(e)) from None
        safefile.write_bytes(os.path.join(d, "media", m[:-4] + ".json"), json.dumps(doc, separators=(",", ":")).encode("utf-8"))
        return {"saved": True}

    def scene(self, vid, m):
        from studio.studio_server import check_scene, Bad
        d = self._dir(vid)
        if not isinstance(m, str) or not re.fullmatch(r"[0-9a-f]{16}\.mp4", m):
            _bad("that clip isn't one the tracker knows")
        try:
            with open(os.path.join(d, "media", m[:-4] + ".json"), encoding="utf-8") as f:
                return {"scene": check_scene(json.load(f))}
        except FileNotFoundError:
            raise EditError("that clip's scene isn't kept") from None
        except (OSError, ValueError, Bad):
            raise EditError("that clip's scene couldn't be read") from None

    def add_picture(self, vid, data=None, kept=None):
        """A picture into the video: one from this PC (data, base64 PNG or JPEG) or a kept Studio picture (its id)."""
        d = self._dir(vid)
        if kept is not None:
            if not isinstance(kept, str) or not ID.fullmatch(kept):
                _bad("that picture can't be found")
            src = os.path.join(self.studio, "pictures", kept + ".jpg")
            if not os.path.isfile(src):
                _bad("that picture isn't there any more")
            with open(src, "rb") as f:
                raw = f.read(MAX_PICTURE + 1)
        else:
            raw = _b64(data, MAX_PIECE)   # (the page makes a big photo smaller first: 2,560 pixels at most, as a JPEG)
        if len(raw) > MAX_PICTURE:
            _bad("the picture is too big")
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            ext = "png"
        elif raw[:3] == b"\xff\xd8\xff":
            ext = "jpg"
        else:
            _bad("it isn't a PNG or JPEG picture")
        m = os.urandom(8).hex() + "." + ext
        with _lock:
            safefile.write_bytes(os.path.join(d, "media", m), raw)
        return {"m": m}

    def add_music_video(self, vid, mv_id):
        """A copy of a music video the tracker made (music videos keep only their last three)."""
        from studio import musicvideo
        d = self._dir(vid)
        try:
            name, src = musicvideo.MusicVideos(self.studio).file(mv_id)
        except musicvideo.MusicVideoError as e:
            raise EditError(str(e)) from None
        m = os.urandom(8).hex() + ".mp4"
        tmp = os.path.join(d, "media", m[:-4] + ".part")
        shutil.copyfile(src, tmp)
        os.replace(tmp, os.path.join(d, "media", m))
        return {"m": m, "name": name[:-4]}

    def kept_pictures(self):
        """Every picture kept with Sims, newest first: [{id, made, guids, hood}]."""
        try:
            with safefile.open_shared(os.path.join(self.studio, "kept.json")) as f:
                got = json.loads(f.read().decode("utf-8"))
        except (OSError, ValueError):
            return []
        seen, out = set(), []
        for k in got if isinstance(got, list) else []:
            if not isinstance(k, dict) or not ID.fullmatch(str(k.get("id", ""))) or k["id"] in seen:
                continue
            seen.add(k["id"])
            out.append({"id": k["id"], "made": k.get("made") if isinstance(k.get("made"), int) else 0,
                        "guids": [g for g in k.get("guids") or [] if isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g)],
                        "hood": k.get("hood") if isinstance(k.get("hood"), str) else ""})
        return out

    # ---- the finished video
    def _final(self, d):
        try:
            got = [f for f in os.listdir(os.path.join(d, "made")) if f.endswith(".mp4")]
        except OSError:
            return None
        return got[0] if got else None

    def _out_state(self, d):
        p = os.path.join(d, "out.part")
        try:
            with open(os.path.join(d, "out.json"), encoding="utf-8") as f:
                state = json.load(f)
        except (OSError, ValueError):
            state = None
        return {"size": os.path.getsize(p) if os.path.isfile(p) else 0, "state": state if isinstance(state, dict) else None, "file": self._final(d) or ""}

    def out(self, vid, body):
        """The finished video, written in pieces, as music videos are (studio/musicvideo.py: out)."""
        from studio import musicvideo
        d = self._dir(vid)
        op = body.get("op")
        p = os.path.join(d, "out.part")
        raw = _b64(body.get("data"), MAX_PIECE) if op in ("start", "add", "patch") else b""
        state = body.get("state")
        if state is not None and (not isinstance(state, dict) or not musicvideo.shape_ok(state)):
            _bad("that piece of the video didn't arrive properly")
        with _lock:
            if op == "start":
                try:
                    os.remove(os.path.join(d, "out.json"))
                except OSError:
                    pass
                with open(p, "wb") as f:
                    f.write(raw)
            elif op in ("add", "patch"):
                at = body.get("at")
                size = os.path.getsize(p) if os.path.isfile(p) else -1
                if op == "add":
                    if not isinstance(at, int) or isinstance(at, bool) or at < 0 or size < 0 or at > size:
                        _bad("the video's pieces arrived out of order")
                    if at + len(raw) > MAX_OUT:
                        _bad("it's too big")
                    with open(p, "r+b") as f:
                        f.truncate(at)
                        f.seek(at)
                        f.write(raw)
                else:
                    if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at <= 4096 or len(raw) > 64 or at + len(raw) > size:
                        _bad("that piece of the video didn't arrive properly")
                    with open(p, "r+b") as f:
                        f.seek(at)
                        f.write(raw)
            elif op == "end":
                if not os.path.isfile(p):
                    _bad("the video wasn't started")
                name = _safe_name(body.get("name")) + ".mp4"
                made = os.path.join(d, "made")
                os.makedirs(made, exist_ok=True)
                os.replace(p, os.path.join(made, name))   # (end plan 1.4) the new video first: the old one goes only after
                for f in os.listdir(made):
                    if f.endswith(".mp4") and f.lower() != name.lower():
                        try:
                            os.remove(os.path.join(made, f))
                        except OSError:   # (held open by a player: left for the next make)
                            pass
                try:
                    os.remove(os.path.join(d, "out.json"))
                except OSError:
                    pass
                return {"file": name}
            else:
                _bad("that isn't something Studio can do")
            if state is not None:
                safefile.write_bytes(os.path.join(d, "out.json"), json.dumps(state, separators=(",", ":")).encode("utf-8"))
            return {"size": os.path.getsize(p)}

    def file(self, vid):
        d = self._dir(vid)
        name = self._final(d)
        if not name:
            _bad("it hasn't been made yet")
        return name, os.path.join(d, "made", name)

    # ---- (Phase 5, P10) made videos on the pages of the Sims in them, as kept pictures are: the Sims are those of
    # its clips from Scene (each clip keeps a copy of its scene). Remove takes a video off one Sim's page only (kept
    # in <studio>/video_pages_off.json as [{id, guid, hood}]); the video itself stays in the editor.
    def _off_path(self):
        return os.path.join(self.studio, "video_pages_off.json")

    def _off(self, strict=False):
        try:
            with safefile.open_shared(self._off_path()) as f:
                got = json.loads(f.read().decode("utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            if strict:
                _bad("the list of videos taken off Sims' pages couldn't be read, so nothing was changed")
            return []
        return [x for x in got if isinstance(x, dict) and ID.fullmatch(str(x.get("id", "")))] if isinstance(got, list) else []

    def _sims_of(self, d, p):
        """{(neighbourhood, Sim ID)} of the Sims in a video's clips from Scene."""
        out = set()
        for c in media_of(p):
            if c["kind"] != "scene" or not c["m"]:
                continue
            try:
                with open(os.path.join(d, "media", c["m"][:-4] + ".json"), encoding="utf-8") as f:
                    doc = json.load(f)
            except (OSError, ValueError):
                continue
            hood = doc.get("hood") if isinstance(doc, dict) and isinstance(doc.get("hood"), str) else ""
            for r in doc.get("sims") or [] if isinstance(doc, dict) else []:
                if isinstance(r, dict) and not r.get("photo") and not r.get("kid") and isinstance(r.get("guid"), str):
                    h = r.get("hood") if isinstance(r.get("hood"), str) and r.get("hood") else hood
                    if h:
                        out.add((h, r["guid"]))
        return out

    def for_sim(self, hood, guid):
        """The made videos one Sim is in, newest first: [{id, name, at, file}]."""
        if not isinstance(guid, str) or not re.fullmatch(r"[0-9a-f]{8}", guid) or not isinstance(hood, str) or not hood:
            _bad("that Sim can't be found")
        off = {(x["id"], x.get("guid"), x.get("hood")) for x in self._off()}
        out = []
        for v in self.list():
            if not v["file"] or (v["id"], guid, hood) in off:
                continue
            d = os.path.join(self.root, v["id"])
            try:
                if (hood, guid) in self._sims_of(d, self._read(d)):
                    out.append({"id": v["id"], "name": v["name"], "at": v["at"], "file": v["file"]})
            except EditError:
                continue
        return out

    def off_page(self, vid, hood, guid):
        """Takes a made video off one Sim's page; returns what Undo needs."""
        self._dir(vid)
        if not isinstance(guid, str) or not re.fullmatch(r"[0-9a-f]{8}", guid) or not isinstance(hood, str) or not 0 < len(hood) <= 200:
            _bad("that Sim can't be found")
        with _lock:
            off = self._off(strict=True)
            if not any(x["id"] == vid and x.get("guid") == guid and x.get("hood") == hood for x in off):
                off.append({"id": vid, "guid": guid, "hood": hood})
                safefile.write_json(self._off_path(), off[-2000:])
        return {"was": {"id": vid, "guid": guid, "hood": hood}}

    def on_page(self, entry):
        """Undo of off_page: the video back on that Sim's page."""
        if not isinstance(entry, dict) or not ID.fullmatch(str(entry.get("id", ""))):
            _bad("that video isn't one the tracker knows")
        with _lock:
            off = self._off(strict=True)
            left = [x for x in off if not (x["id"] == entry["id"] and x.get("guid") == entry.get("guid") and x.get("hood") == entry.get("hood"))]
            if len(left) != len(off):
                safefile.write_json(self._off_path(), left)
        return {"id": entry["id"]}

    # ---- deleting, with Undo
    def delete(self, vid):
        d = self._dir(vid)
        gone = os.path.join(self.studio, "removed", "edits")
        os.makedirs(gone, exist_ok=True)
        dest = os.path.join(gone, vid)
        if os.path.exists(dest):
            shutil.rmtree(dest, ignore_errors=True)
        shutil.move(d, dest)
        return {"removed": vid}

    def restore(self, vid):
        if not isinstance(vid, str) or not ID.fullmatch(vid):
            _bad("that video isn't one the tracker knows")
        src = os.path.join(self.studio, "removed", "edits", vid)
        if not os.path.isdir(src):
            _bad("it isn't kept any more")
        if os.path.exists(os.path.join(self.root, vid)):
            _bad("it's already back")
        os.makedirs(self.root, exist_ok=True)
        shutil.move(src, os.path.join(self.root, vid))
        upkeep.back_in_studio(self.studio, "edits/" + vid)
        return {"restored": vid}
