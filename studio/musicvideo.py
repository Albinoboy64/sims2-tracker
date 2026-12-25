"""Sims 2 Tracker Studio: music videos (0.75), kept so a long song can be made in parts and carried on later.

Each music video is a folder <data>/studio/musicvideos/<id> (16 hex characters) holding:
- project.json: what the page made of the song (its cuts, the cast, who was found in each shot, the choices), as the
  page sends it, checked to be plain data of a limited size (shape_ok) and never read for anything but sending back;
- source.mp4 or source.webm: the song's video, copied from the videos the tracker keeps (only the last five are kept
  there, and a music video can take an evening);
- scene.json (8.37): the scene it's made in, checked by the scene's own checker on the way in and again on the way
  out, so Carry on can open its setting and dancers again;
- parts/<n>-<who>.json: each finished stretch's movement for one performer, so nothing is lost if the page closes;
- out.part, then <name>.mp4: the video as it's written. The page writes the whole file (it encodes the pictures and
  copies the song's own sound samples); this only appends, at the offset the page says, so a stopped write carries
  on from where it got to.
Nothing here touches the game or anything outside the folder.
"""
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
MAX_PROJECT = 2_000_000       # (the project's JSON: a 5-minute song with a hundred shots and six performers is about 100 kB)
MAX_PART = 3_800_000          # (one performer's movement over one stretch; the route's body limit is 4 MB)
MAX_PIECE = 2_600_000         # (bytes of the video in one request, sent as base64)
MAX_OUT = 4_000_000_000       # (the finished video: far more than 5 minutes at Studio's sizes)
MAX_PARTS = 400
KEEP = 3                      # (music videos kept; the oldest goes when a fourth is started)
_lock = threading.Lock()


class MusicVideoError(ValueError):
    """Why it couldn't be done (shown to the player after "Couldn't ...: ")."""


def shape_ok(x, depth=0, budget=None):
    """Plain data only: finite numbers, short strings, booleans, None, lists and objects with short simple keys,
    nested at most 8 deep, at most 600,000 values in all."""
    budget = budget if budget is not None else [600_000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 8:
        return False
    if x is None or isinstance(x, bool):
        return True
    if isinstance(x, int):
        return abs(x) < 2 ** 53
    if isinstance(x, float):
        return math.isfinite(x)
    if isinstance(x, str):
        return len(x) <= 300
    if isinstance(x, list):
        return all(shape_ok(v, depth + 1, budget) for v in x)
    if isinstance(x, dict):
        return all(isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_]{1,32}", k) and shape_ok(v, depth + 1, budget) for k, v in x.items())
    return False


_RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)   # (Windows' device names, which no file can have)


def _safe_name(name):
    name = re.sub(r"[^\w .'()-]", "", str(name or ""), flags=re.UNICODE).strip(" .")[:80]
    if _RESERVED.fullmatch(name):
        name = "Music video " + name
    return name or "Music video"


class MusicVideos:
    def __init__(self, studio_root):
        self.root = os.path.join(studio_root, "musicvideos")

    def _dir(self, mid, make=False):
        if not isinstance(mid, str) or not ID.fullmatch(mid):
            raise MusicVideoError("that music video isn't one the tracker knows")
        d = os.path.join(self.root, mid)
        if not os.path.isdir(d):
            if not make:
                raise MusicVideoError("that music video isn't kept any more")
            os.makedirs(os.path.join(d, "parts"), exist_ok=True)
        return d

    def list(self):
        """The music videos kept, newest first: [{id, name, at, parts, file, aside}]; aside: set aside when another is
        started (8.35: the page asks first, naming it)."""
        out = []
        if not os.path.isdir(self.root):
            return out
        for mid in os.listdir(self.root):
            if not ID.fullmatch(mid):
                continue
            d = os.path.join(self.root, mid)
            try:
                with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
                    p = json.load(f)
            except (OSError, ValueError):
                continue
            at = self._touched(d)
            out.append({"id": mid, "name": str(p.get("name") or "")[:120] if isinstance(p, dict) else "", "at": int(at),
                        "parts": len(self._parts(d)), "file": self._final(d) or ""})
        out.sort(key=lambda r: -r["at"])
        now = time.time()
        for i, r in enumerate(out):
            r["aside"] = i >= KEEP - 1 and now - r["at"] > 600
        return out

    @staticmethod
    def _touched(d):
        """When anything in the folder was last written (movement and drawing don't touch project.json)."""
        at = 0
        for sub in (d, os.path.join(d, "parts"), os.path.join(d, "made")):
            try:
                with os.scandir(sub) as it:
                    for e in it:
                        try:
                            at = max(at, e.stat().st_mtime)
                        except OSError:
                            pass
            except OSError:
                pass
        return at

    def _parts(self, d):
        try:
            return sorted(f[:-5] for f in os.listdir(os.path.join(d, "parts")) if re.fullmatch(r"\d{1,3}-\d\.json", f))
        except OSError:
            return []

    def _final(self, d):
        """The finished video's file name: kept in its own folder, so no song name can be the song's own copy."""
        try:
            got = [f for f in os.listdir(os.path.join(d, "made")) if f.endswith(".mp4")]
        except OSError:
            return None
        if len(got) < 2:
            return got[0] if got else None

        def made(f):   # (an old one that was being played when it was made again: the newest is the video)
            try:
                return os.path.getmtime(os.path.join(d, "made", f))
            except OSError:
                return 0
        return max(got, key=made)

    def save(self, mid, project, video_id=None, videos=None, scene=None):
        """Keeps the project (a new one when mid is None, with the song's video copied from the videos the tracker
        keeps), and with it the scene it's made in when given (8.37, item 30: already checked by the scene's own
        checker, so the music video can open its setting and dancers again). Answers {id}."""
        if not isinstance(project, dict) or not shape_ok(project):
            raise MusicVideoError("that music video didn't arrive properly")
        raw = json.dumps(project, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_PROJECT:
            raise MusicVideoError("it holds too much: try fewer performers or a shorter song")
        with _lock:
            if mid is None:
                from studio import video
                if not isinstance(video_id, str) or not ID.fullmatch(video_id):
                    raise MusicVideoError("its video wasn't given")
                try:
                    ctype, data = video.read(videos, video_id)
                except video.VideoError as e:   # (Part 9: e.g. one pruned since; said plainly, not "bad request")
                    raise MusicVideoError(str(e)) from None
                mid = os.urandom(8).hex()
                self._trim()
                d = self._dir(mid, make=True)
                safefile.write_bytes(os.path.join(d, "source." + ("webm" if "webm" in ctype else "mp4")), data)
            else:
                d = self._dir(mid)
            safefile.write_bytes(os.path.join(d, "project.json"), raw)
            if scene is not None:
                safefile.write_bytes(os.path.join(d, "scene.json"), json.dumps(scene, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        return {"id": mid}

    def _trim(self):
        """Only the newest few kept: the oldest moved to <studio>/removed/musicvideos (never deleted outright). One
        written to in the last 10 minutes (being made in another window) is never moved, and a folder left without
        its project (stopped while the song was copied in) goes once it's a day old."""
        now = time.time()
        rows = self.list()
        old = [r["id"] for r in rows if r["aside"]]
        listed = {r["id"] for r in rows}
        try:
            stray = [m for m in os.listdir(self.root) if ID.fullmatch(m) and m not in listed and now - self._touched(os.path.join(self.root, m)) > 86400]
        except OSError:
            stray = []
        gone = os.path.join(os.path.dirname(self.root), "removed", "musicvideos")
        for mid in old + stray:
            os.makedirs(gone, exist_ok=True)
            dest = os.path.join(gone, mid)
            if os.path.exists(dest):
                shutil.rmtree(dest, ignore_errors=True)
            shutil.move(os.path.join(self.root, mid), dest)

    def get(self, mid):
        d = self._dir(mid)
        try:
            with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
                p = json.load(f)
        except (OSError, ValueError):
            raise MusicVideoError("its saved state couldn't be read") from None
        out = self._out_state(d)
        scene = None
        try:
            with open(os.path.join(d, "scene.json"), encoding="utf-8") as f:
                scene = json.load(f)
        except (OSError, ValueError):
            pass   # (one started before 8.37 has none; a damaged one is left out, not used)
        return {"id": mid, "project": p, "parts": self._parts(d), "out": out, "scene": scene}

    def video(self, mid):
        """The song's video: (its type, its path), sent from the disk rather than read into memory."""
        d = self._dir(mid)
        for ext, ctype in (("mp4", "video/mp4"), ("webm", "video/webm")):
            p = os.path.join(d, "source." + ext)
            if os.path.isfile(p):
                return ctype, p
        raise MusicVideoError("its video isn't kept any more")

    def save_part(self, mid, n, who, data):
        if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < MAX_PARTS or not isinstance(who, int) or isinstance(who, bool) or not 0 <= who < 6:
            raise MusicVideoError("that part didn't arrive properly")
        if not isinstance(data, dict) or not shape_ok(data):
            raise MusicVideoError("that part didn't arrive properly")
        raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_PART:
            raise MusicVideoError("that part holds too much movement")
        d = self._dir(mid)
        safefile.write_bytes(os.path.join(d, "parts", "%d-%d.json" % (n, who)), raw)
        return {"saved": True}

    def part(self, mid, n, who):
        d = self._dir(mid)
        if not re.fullmatch(r"\d{1,3}", str(n)) or not re.fullmatch(r"\d", str(who)):
            raise MusicVideoError("that part didn't arrive properly")
        try:
            with open(os.path.join(d, "parts", "%d-%d.json" % (int(n), int(who))), "rb") as f:
                return f.read()
        except OSError:
            raise MusicVideoError("that part isn't kept") from None

    def drop_parts(self, mid):
        """The movement made so far set aside (the cast or the choices changed): parts and any video half-written."""
        d = self._dir(mid)
        for f in os.listdir(os.path.join(d, "parts")):
            if re.fullmatch(r"\d{1,3}-\d\.json", f):
                os.remove(os.path.join(d, "parts", f))
        for f in ("out.part", "out.json"):
            try:
                os.remove(os.path.join(d, f))
            except OSError:
                pass
        return {"dropped": True}

    def _out_state(self, d):
        p = os.path.join(d, "out.part")
        state = None
        try:
            with open(os.path.join(d, "out.json"), encoding="utf-8") as f:
                state = json.load(f)
        except (OSError, ValueError):
            state = None
        return {"size": os.path.getsize(p) if os.path.isfile(p) else 0, "state": state, "file": self._final(d) or ""}

    def out(self, mid, body):
        """The video, written in pieces. op "start": a new file with these first bytes; "add": these bytes at offset
        `at` (anything already past it is the end of a stopped write, and is cut off first); "patch": a few bytes
        changed near the start (a box's length once it's known); "end": renamed to the song's name. Each may carry
        `state` (what the page needs to carry on: its sample table so far), kept beside it. Answers {size}."""
        d = self._dir(mid)
        op = body.get("op")
        p = os.path.join(d, "out.part")
        raw = b""
        if op in ("start", "add", "patch"):
            import base64
            data = body.get("data")
            if not isinstance(data, str) or len(data) > MAX_PIECE * 4 // 3 + 8:
                raise MusicVideoError("that piece of the video didn't arrive properly")
            try:
                raw = base64.b64decode(data, validate=True)
            except ValueError:
                raise MusicVideoError("that piece of the video didn't arrive properly") from None
        state = body.get("state")
        if state is not None and (not isinstance(state, dict) or not shape_ok(state)):
            raise MusicVideoError("that piece of the video didn't arrive properly")
        with _lock:
            if op == "start":
                try:
                    os.remove(os.path.join(d, "out.json"))   # (what a stopped write needed to carry on: not this one's)
                except OSError:
                    pass
                with open(p, "wb") as f:
                    f.write(raw)
            elif op == "add":
                at = body.get("at")
                size = os.path.getsize(p) if os.path.isfile(p) else -1
                if not isinstance(at, int) or isinstance(at, bool) or at < 0 or size < 0 or at > size:
                    raise MusicVideoError("the video's pieces arrived out of order")
                if at + len(raw) > MAX_OUT:
                    raise MusicVideoError("it's too big")
                with open(p, "r+b") as f:
                    f.truncate(at)
                    f.seek(at)
                    f.write(raw)
            elif op == "patch":
                at = body.get("at")
                size = os.path.getsize(p) if os.path.isfile(p) else -1
                if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at <= 4096 or len(raw) > 64 or at + len(raw) > size:
                    raise MusicVideoError("that piece of the video didn't arrive properly")
                with open(p, "r+b") as f:
                    f.seek(at)
                    f.write(raw)
            elif op == "end":
                if not os.path.isfile(p):
                    raise MusicVideoError("the video wasn't started")
                name = _safe_name(body.get("name")) + ".mp4"
                made = os.path.join(d, "made")
                os.makedirs(made, exist_ok=True)
                os.replace(p, os.path.join(made, name))
                for f in os.listdir(made):   # (one made again: the old one goes only now the new one is in its place)
                    if f.endswith(".mp4") and f.lower() != name.lower():
                        try:
                            os.remove(os.path.join(made, f))
                        except OSError:   # (being played: it goes the next time)
                            pass
                try:
                    os.remove(os.path.join(d, "out.json"))
                except OSError:
                    pass
                return {"file": name}
            else:
                raise MusicVideoError("that isn't something Studio can do")
            if state is not None:
                safefile.write_bytes(os.path.join(d, "out.json"), json.dumps(state, separators=(",", ":")).encode("utf-8"))
            return {"size": os.path.getsize(p)}

    def file(self, mid):
        """The finished video: (its file name, its path)."""
        d = self._dir(mid)
        name = self._final(d)
        if not name:
            raise MusicVideoError("it hasn't been made yet")
        return name, os.path.join(d, "made", name)

    def delete(self, mid):
        d = self._dir(mid)
        gone = os.path.join(os.path.dirname(self.root), "removed", "musicvideos")
        os.makedirs(gone, exist_ok=True)
        dest = os.path.join(gone, mid)
        if os.path.exists(dest):
            shutil.rmtree(dest, ignore_errors=True)
        shutil.move(d, dest)
        return {"removed": mid, "at": int(time.time())}

    def restore(self, mid):
        """(8.35) Undo for Remove: the music video moved back from the removed folder, if nothing has its place."""
        if not isinstance(mid, str) or not ID.fullmatch(mid):
            raise MusicVideoError("that music video isn't one the tracker knows")
        src = os.path.join(os.path.dirname(self.root), "removed", "musicvideos", mid)
        dest = os.path.join(self.root, mid)
        if not os.path.isdir(src) or os.path.exists(dest):
            raise MusicVideoError("that music video can't be put back")
        os.makedirs(self.root, exist_ok=True)
        shutil.move(src, dest)
        upkeep.back_in_studio(os.path.dirname(self.root), "musicvideos/" + mid)
        return {"ok": True}
