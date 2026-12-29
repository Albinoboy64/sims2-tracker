"""Sims 2 Tracker Studio: the capture helper (0.32), an optional add-on on this PC only.

The helper is GVHMR (a body fitted to a video, with its path on the floor) in a folder of its own, set up by hand,
never bundled or downloaded by the tracker (its models' licences don't allow passing them on). When it's there,
Studio's Copy movement can send the part of the video being used to it and get back MediaPipe's 33 points per frame
from a real body fit, in the camera's frame (see the helper's checks/studio_export.py).

Nothing goes over the network: the video is handed to a program on this PC, which writes its answer to a file here.
One job at a time; a job is stopped when the tracker closes (a daemon thread), and after 20 minutes.

Videos picked from a file on the page reach the tracker in pieces (upload_part), as the tracker takes no more than 4 MB
a request; they're kept with the fetched ones (studio/video.py's folder, the last few only).
"""
import atexit
import base64
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

from studio import video as _video
from winwords import why

HELPER_ENV = "STUDIO_CAPTURE_HELPER"   # (tests point this at a folder of their own)
TIMEOUT = 20 * 60
MOST = 6                                # people followed in one video, as in Studio's own window
MAX_PART = 3_000_000                    # bytes of video in one piece (base64 in a 4 MB request)


class HelperError(ValueError):
    pass


EXPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capture_helper", "studio_export.py")   # (Studio's own copy)
HANDS = os.path.join(os.path.dirname(EXPORT), "studio_hands.py")
BODY = os.path.join(os.path.dirname(EXPORT), "studio_body.py")
WHO = os.path.join(os.path.dirname(EXPORT), "studio_who.py")
LOOKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "onnx")   # (the models that tell people apart)


def find():
    """The helper's folder if it's set up here (its Python and GVHMR), else None. Only where HELPER_ENV says: it used to
    look in a folder on the Desktop too, so anything able to write there could have had a program of its own run."""
    root = os.environ.get(HELPER_ENV)
    if not root:
        return None
    need = [os.path.join(root, "venv", "Scripts", "python.exe"), os.path.join(root, "GVHMR", "tools", "demo", "demo.py")]
    return root if all(os.path.isfile(p) for p in need) else None


def _export_script(root):
    """The helper's copies of Studio's scripts (the export, and the body's and the hands' it runs), brought up to date from Studio's own when they
    differ. The export's path."""
    _own_copy(root, HANDS)
    _own_copy(root, BODY)
    _own_copy(root, WHO)
    return _own_copy(root, EXPORT)


def _own_copy(root, src):
    dst = os.path.join(root, "checks", os.path.basename(src))
    with open(src, "rb") as f:
        mine = f.read()
    try:
        with open(dst, "rb") as f:
            if f.read() == mine:
                return dst
    except OSError:
        pass
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(mine)
    return dst


# ---- videos in pieces
_uploads = {}   # token: {"path", "next", "size", "at"}
_lock = threading.Lock()


def upload_part(folder, body):
    """One piece of a video: {"token" (from the first piece's answer, absent for the first), "index", "data" (base64),
    "last"}. The last piece's answer is {id, ext, size}, as a fetched video's is; the others' {token}."""
    tok, idx, last = body.get("token"), body.get("index"), body.get("last") is True
    data = body.get("data")
    if not isinstance(idx, int) or isinstance(idx, bool) or not isinstance(data, str) or len(data) > MAX_PART * 4 // 3 + 8:
        raise HelperError("that piece of the video didn't arrive properly")
    try:
        raw = base64.b64decode(data, validate=True)
    except ValueError:
        raise HelperError("that piece of the video didn't arrive properly") from None
    with _lock:
        now = time.time()
        _sweep_uploads()
        if tok is None:
            if idx != 0:
                raise HelperError("that piece of the video didn't arrive properly")
            _sweep_left()
            if len(_uploads) >= 2:   # (no more than two half-sent videos at once)
                _drop(min(_uploads, key=lambda k: _uploads[k]["at"]))
            fd, path = tempfile.mkstemp(prefix="studio-up-", suffix=".part")
            os.close(fd)
            tok = hashlib.sha256(os.urandom(16)).hexdigest()[:20]
            _uploads[tok] = {"path": path, "next": 0, "size": 0, "at": now}
        u = _uploads.get(tok) if isinstance(tok, str) else None
        if not u or idx != u["next"]:
            raise HelperError("the video arrived out of order")
        if u["size"] + len(raw) > _video.MAX_VIDEO:
            _drop(tok)
            raise HelperError("it's bigger than 200 MB")
        with open(u["path"], "ab") as f:
            f.write(raw)
        u["next"] += 1; u["size"] += len(raw); u["at"] = now
        if not last:
            return {"token": tok}
        path = u["path"]
        del _uploads[tok]
    try:
        with open(path, "rb") as f:
            data = f.read()
        return _video.keep(data, folder)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _sweep_uploads():
    """An upload left half-way for 10 minutes goes (called with _lock held)."""
    now = time.time()
    for k in [k for k, u in _uploads.items() if now - u["at"] > 600]:
        _drop(k)


def _drop(tok):
    u = _uploads.pop(tok, None)
    if u:
        try:
            os.remove(u["path"])
        except OSError:
            pass


# ---- the job
_job = {}
_proc = {"p": None}


def _kill_tree(p):
    """Stops the helper and everything it started (GVHMR's own Python, ffmpeg): on Windows, taskkill /T."""
    if p is None or p.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run([os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe"), "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=20)
        else:
            p.kill()
    except (OSError, subprocess.SubprocessError):
        try:
            p.kill()
        except OSError:
            pass


def _clear_work(folder):
    """The helper's working folder, gone (a program just stopped can hold its files a moment longer; what's left goes in a day's time)."""
    for _ in range(10):
        if not folder or not os.path.isdir(folder):
            return
        shutil.rmtree(folder, ignore_errors=True)
        time.sleep(0 if not os.path.isdir(folder) else 0.3)


def _at_exit():
    """The tracker closing stops a run still going and (Part 9) takes its files out of %TEMP%: half-sent videos (up to
    200 MB each) and a job's answer and picks that the page never asked for."""
    _kill_tree(_proc["p"])
    _clear_work(_job.get("work"))
    with _lock:
        for tok in list(_uploads):
            _drop(tok)
        _forget_out()


atexit.register(_at_exit)

LEFT = (re.compile(r"studio-up-[A-Za-z0-9_]+\.part"), re.compile(r"studio-(?:picks|helper)-[A-Za-z0-9_]+\.json"))
LEFT_FOLDER = re.compile(r"studio-gvhmr-[A-Za-z0-9_]+")   # (the helper's working folder, hundreds of MB, left when it's stopped part way: 2239)


def _sweep_left(older=24 * 3600):
    """(Part 9) Files of these kinds a tracker that stopped without closing (a crash, a power cut) left in %TEMP%, a day
    old or more: no upload or job lasts that long, so none is another copy's that's still running."""
    folder, now = tempfile.gettempdir(), time.time()
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for n in names:
        path = os.path.join(folder, n)
        if LEFT_FOLDER.fullmatch(n):
            try:
                if os.path.isdir(path) and not os.path.islink(path) and now - os.path.getmtime(path) > older:
                    shutil.rmtree(path, ignore_errors=True)
            except OSError:
                pass
        elif any(p.fullmatch(n) for p in LEFT):
            try:
                if os.path.isfile(path) and now - os.path.getmtime(path) > older:
                    os.remove(path)
            except OSError:
                pass


def _forget_out():
    for k in ("out", "picks"):
        try:
            if _job.get(k):
                os.remove(_job[k])
        except OSError:
            pass


def start(folder, body):
    """Starts the helper on a kept video: {"id" (a kept video's), "from", "length" (seconds), "still", "hands" (False: not read), and (0.53)
    "picks" [{t (seconds into the part), x, y (0 to 1), who (0 to 5, 0 when left out)}] when the player picked who to follow, "cuts" [seconds into the
    part], "most" (1 to 6): how many people to follow when none was picked}. {job}."""
    root = find()
    if not root:
        raise HelperError("the capture helper isn't set up on this PC")
    vid = body.get("id")
    if not isinstance(vid, str) or not re.fullmatch(r"[0-9a-f]{16}", vid):
        raise HelperError("that video can't be found")
    src = next((os.path.join(folder, vid + "." + e) for e in ("mp4", "webm") if os.path.isfile(os.path.join(folder, vid + "." + e))), None)
    if not src:
        raise HelperError("that video isn't there any more")
    fr, ln = body.get("from"), body.get("length")
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (fr, ln)) or not (0 <= fr <= 7200 and 0.2 <= ln <= 60):
        raise HelperError("that part of the video isn't one the helper can use")
    num = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
    picks, cuts, most = body.get("picks") or [], body.get("cuts") or [], body.get("most", 1)
    whole = lambda v, lo, hi: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    if not isinstance(picks, list) or not isinstance(cuts, list) or len(picks) > 200 or len(cuts) > 400 \
            or not all(isinstance(p, dict) and set(p) - {"who"} == {"t", "x", "y"} and whole(p.get("who", 0), 0, MOST - 1) and num(p["t"], 0, ln + 0.2) and num(p["x"], 0, 1) and num(p["y"], 0, 1) for p in picks) \
            or not all(num(c, 0, ln + 0.2) for c in cuts) or not whole(most, 1, MOST):
        raise HelperError("the people picked didn't arrive properly")
    try:
        script = _export_script(root)
    except OSError:
        raise HelperError("Studio's script couldn't be put in the helper's folder") from None
    pk = None
    if picks or cuts:   # (0.53: who to follow, in a file beside its answer)
        try:
            fd, pk = tempfile.mkstemp(prefix="studio-picks-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"picks": picks, "cuts": cuts}, fh)
        except OSError:
            raise HelperError("the people picked couldn't be given to the helper") from None
    with _lock:
        _sweep_uploads()
        _sweep_left()
        if _job.get("state") == "running":
            if pk:
                os.remove(pk)
            raise HelperError("the helper is already busy with another video")
        _forget_out()
        fd, out = tempfile.mkstemp(prefix="studio-helper-", suffix=".json")
        os.close(fd)
        job = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
        _job.clear()
        _job.update({"job": job, "state": "running", "progress": 0, "what": "starting", "out": out, "error": ""})
    cmd = [os.path.join(root, "venv", "Scripts", "python.exe"), script, src, f"{float(fr):.3f}", f"{float(ln):.3f}", "1" if body.get("still") is True else "0", out]
    if pk:
        _job["picks"] = pk
        cmd.append(pk)
    if body.get("hands") is False:   # (985: about ten seconds saved; Studio's own look finds them if they're ticked after all)
        cmd.append("--no-hands")
    if most > 1:
        cmd.append(f"--most={most}")
    threading.Thread(target=_run, args=(job, cmd, root), daemon=True).start()
    return {"job": job}


def _run(job, cmd, root):
    err, p, work = "", None, None
    try:
        work = _job["work"] = tempfile.mkdtemp(prefix="studio-gvhmr-")   # (2239: its working files, hundreds of MB, go with it, however it ends)
        e = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", STUDIO_LOOKS=LOOKS, TEMP=work, TMP=work)
        p = subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             env=e, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        _proc["p"] = p
        if _job.get("job") != job or _job.get("error"):   # (stopped before it had started, so cancel had nothing to stop)
            _kill_tree(p)
        timer = threading.Timer(TIMEOUT, lambda: (_job.get("job") == job and _job.update(error="it took longer than 20 minutes")) or _kill_tree(p))
        timer.daemon = True
        timer.start()   # (a watchdog: a run that hangs without a word is stopped too)
        for line in p.stdout:
            m = re.match(r"progress (\d+) (.*)", line.strip())
            if m and _job.get("job") == job:
                _job["progress"], _job["what"] = min(100, int(m.group(1))), m.group(2)[:120]
            elif line.startswith("note "):   # (what it did another way: ordinary precision, a dark video brightened)
                logging.getLogger("tracker").info("Studio's capture helper: %s", line[5:].strip()[:300])
            elif line.startswith("error "):
                err = line[6:].strip()[:300]
        p.wait()
        timer.cancel()
        ok = p.returncode == 0 and not err and not (_job.get("job") == job and _job.get("error"))
    except OSError as ex:
        ok, err = False, f"the helper couldn't start ({why(ex)})"
    finally:
        if _proc["p"] is p:
            _proc["p"] = None
        _clear_work(work)
    if _job.get("job") == job:
        _job["state"] = "done" if ok else "error"
        _job["error"] = "" if ok else (_job.get("error") or err or "the helper stopped")


def cancel(job):
    """Stops a run the page no longer wants (its dialog closed). {}."""
    if not isinstance(job, str) or not re.fullmatch(r"[0-9a-f]{16}", job):
        raise HelperError("that helper job isn't one this tracker started")
    if isinstance(job, str) and _job.get("job") == job and _job.get("state") == "running":
        _job["error"] = "it was stopped"
        _kill_tree(_proc["p"])
    return {}


def status(job):
    """{state, progress, what, error} of the job, with its result (_check) once it's done (then forgotten)."""
    if not isinstance(job, str) or _job.get("job") != job:
        raise HelperError("that helper job isn't one this tracker started")
    with _lock:
        _sweep_uploads()
    out = {k: _job[k] for k in ("state", "progress", "what", "error")}
    if _job["state"] == "done":
        try:
            with open(_job["out"], encoding="utf-8") as f:
                res = json.load(f)
            out["result"] = _check(res)
        except Exception as e:  # noqa: BLE001 - anything odd in its answer is said plainly, and the job forgotten
            logging.getLogger("tracker").warning("Studio: the helper's answer couldn't be read: %r", e)
            out.update(state="error", error="its answer couldn't be read")
    if out["state"] in ("done", "error"):
        _forget_out()
        _job.clear()
    return out


def _check(res):
    """The helper's answer, checked: {fps, still, alone (more people were asked for, but it could follow one only), back, doubts, people: [{who (which person picked, or None), frames}]}; a person's frame is None where they
    aren't there. Its version 1 (one person, {frames}) reads as one person. back: what took the camera's turn out of
    each frame (3 rows of 3), or None for a still camera. doubts: where it wasn't plain who was who: [{k (which of the people), t (seconds into the part), lost (not found
    from there, rather than perhaps someone else)}]."""
    people = res.get("people") if isinstance(res, dict) and res.get("v") == 2 else [{"who": None, "frames": res.get("frames")}] if isinstance(res, dict) else None
    if not isinstance(people, list) or not 1 <= len(people) <= MOST or not all(isinstance(p, dict) for p in people):
        raise ValueError("not the helper's answer")
    out = []
    for p in people:
        who = p.get("who")
        if who is not None and (not isinstance(who, int) or isinstance(who, bool) or not 0 <= who < MOST):
            raise ValueError("a person isn't right")
        one = _check_frames({"fps": res.get("fps"), "frames": p.get("frames")}, res.get("v") == 2)
        out.append({"who": who, "frames": one["frames"]})
    if len({len(p["frames"]) for p in out}) != 1:
        raise ValueError("the people's parts aren't the same length")
    back = res.get("back")
    if back is not None and not (isinstance(back, list) and len(back) == len(one["frames"]) and all(isinstance(m, list) and len(m) == 3 and all(
            isinstance(r, list) and len(r) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool) and -1.01 <= c <= 1.01 for c in r) for r in m) for m in back)):
        raise ValueError("the camera's turn isn't right")
    doubts = res.get("doubts") or []
    if not (isinstance(doubts, list) and len(doubts) <= 4000 and all(
            isinstance(d, list) and len(d) == 3 and type(d[0]) is int and 0 <= d[0] < len(out) and isinstance(d[1], (int, float)) and not isinstance(d[1], bool) and 0 <= d[1] <= 4000
            and d[2] in ("check", "lost") for d in doubts)):
        raise ValueError("where it isn't sure isn't right")
    return {"fps": one["fps"], "still": res.get("still") is True, "alone": res.get("alone") is True, "back": back, "people": out,
            "doubts": [{"k": k, "t": t, "lost": sort == "lost"} for k, t, sort in doubts]}


def _check_frames(res, gaps=False):
    """One person's frames, checked: {fps, frames: [{w: 33 x [x, y, z, sure], img: 33 x [x, y], root: [x, z],
    hands (670, on frames where one was found): {l, r: 21 x [x, y, z]}}]}."""
    num = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
    if not isinstance(res, dict) or not num(res.get("fps"), 1, 120) or not isinstance(res.get("frames"), list) or not 1 <= len(res["frames"]) <= 4000:
        raise ValueError("not the helper's answer")
    frames = []
    for fr in res["frames"]:
        if fr is None and gaps:
            frames.append(None)
            continue
        if not isinstance(fr, dict):
            raise ValueError("a frame isn't right")
        w, img, root = fr.get("w"), fr.get("img"), fr.get("root")
        if not (isinstance(w, list) and len(w) == 33 and all(isinstance(p, list) and len(p) == 4 and all(num(c, -50, 50) for c in p) for p in w)):
            raise ValueError("a frame's points aren't right")
        if not (isinstance(img, list) and len(img) == 33 and all(isinstance(p, list) and len(p) == 2 and all(num(c, -20, 20) for c in p) for p in img)):
            raise ValueError("a frame's picture points aren't right")
        if not (isinstance(root, list) and len(root) == 2 and all(num(c, -500, 500) for c in root)):
            raise ValueError("a frame's place isn't right")
        frames.append({"w": w, "img": img, "root": root})
        hands = fr.get("hands")
        if hands:
            if not (isinstance(hands, dict) and set(hands) <= {"l", "r"} and all(isinstance(h, list) and len(h) == 21 and all(isinstance(p, list) and len(p) == 3 and all(num(c, -2, 2) for c in p) for p in h)
                                                                                 for h in hands.values())):
                raise ValueError("a frame's hands aren't right")
            frames[-1]["hands"] = hands
    if not any(frames):
        raise ValueError("a person is never there")
    return {"fps": float(res["fps"]), "frames": frames}
