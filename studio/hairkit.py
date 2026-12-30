"""The hair maker, an optional download (29 Dec 2026): fetching it, and running studio/hair_helper on this PC with it.

It's about 4 GB: TripoSG (MIT) with its DINOv2 picture reader (Apache 2.0), which make a shape from a photo, a face finder (YuNet, MIT), and a Python of their own with
the libraries they need, so nothing on the PC is changed. hair_kit.json lists its files (tools/hair_kit.py writes it). They come only from the tracker's own GitHub
release, only on the player's click, and each is kept only if its size and SHA-256 match. Everything stays in <data>/studio/models/hair and can be taken away again.
The photo never leaves the PC: hair_make.py is a program run here, below normal priority, one at a time."""
import atexit
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile

from winwords import why

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, "hair_kit.json")
SCRIPT = os.path.join(HERE, "hair_helper", "hair_make.py")
log = logging.getLogger("tracker")
MOST_TIME = 60*60            # (without a graphics card that can do it, a hair takes about twenty minutes)
KEPT = 6                     # finished hairs kept, so the last few can still be put in the game or made again with another choice
JOB = re.compile(r"[0-9a-f]{16}")
WORDS = {"no_face": "it couldn't find a face to line the hair up with. A clear photo from the front works best",
         "no_photo": "the photo couldn't be read",
         "no_hair": "there isn't enough hair in the photo to go by",
         "empty": "there isn't enough hair in the photo to go by",
         "inside": "the hair came out inside the head. Another photo may work better"}


class KitError(ValueError):
    """Why it couldn't be done, as a plain phrase."""


def kit():
    """{"url", "files": [{"name", "size", "sha256", "to" ("onnx", "py" or "lib"), "zip"}], "unpacked" (bytes)}, or one with no files where it isn't offered."""
    try:
        with open(LIST, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"url": "", "files": [], "unpacked": 0}


class Kit:
    """The hair maker in one data folder."""

    def __init__(self, root):
        self.root = os.path.join(root, "models", "hair")
        self.work = os.path.join(root, "hair")
        self.lock = threading.RLock()
        self.getting = {"state": "idle"}
        self.job = {"state": "idle"}
        self.proc = None
        self._stop = False
        self._seen = {}
        atexit.register(self.close)
        for n in os.listdir(self.work) if os.path.isdir(self.work) else ():    # (a hair cut off as the tracker closed: its photo isn't left behind)
            if JOB.fullmatch(n) and not os.path.isfile(os.path.join(self.work, n, "hair.json")):
                shutil.rmtree(os.path.join(self.work, n), ignore_errors=True)

    # ---- the download
    def _place(self, m):
        return os.path.join(self.root, "onnx" if m["to"] == "onnx" else "parts", m["name"])

    def _have(self, m):
        """That file here and right: a zip once it's unpacked (its mark says from which), anything else by its own hash, read once while it stays as it is."""
        if m.get("zip"):
            try:
                with open(os.path.join(self.root, m["to"], "from.txt"), encoding="ascii") as f:
                    return f.read() == m["sha256"]
            except (OSError, ValueError):
                return False
        path = self._place(m)
        try:
            st = os.stat(path)
        except OSError:
            return False
        if st.st_size != m["size"]:
            return False
        now = (st.st_size, st.st_mtime_ns)
        if self._seen.get(path) == now:
            return True
        note = path + ".ok"   # (3.7 GB takes a while to read: what was found is kept with the file's own size and time)
        try:
            with open(note, encoding="ascii") as f:
                if f.read() == "%s %d %d" % (m["sha256"], *now):
                    self._seen[path] = now
                    return True
        except (OSError, ValueError):
            pass
        sha = hashlib.sha256()
        with open(path, "rb") as f:
            for b in iter(lambda: f.read(1 << 22), b""):
                sha.update(b)
        if sha.hexdigest() != m["sha256"]:
            return False
        self._keep_note(note, "%s %d %d" % (m["sha256"], *now))
        self._seen[path] = now
        return True

    @staticmethod
    def _keep_note(path, text):
        try:
            with open(path, "w", encoding="ascii") as f:
                f.write(text)
        except OSError:
            pass

    def here(self):
        files = kit()["files"]
        return bool(files) and all(self._have(m) for m in files)

    def state(self):
        k = kit()
        size = sum(m["size"] for m in k["files"])
        return {"offered": bool(k["files"] and k["url"]), "here": self.here(), "gb": round(size/1e9, 1), "disk_gb": round(k.get("unpacked", 0)/1e9, 1), "getting": dict(self.getting)}

    def get(self, opener=None):
        """(the player's click) Fetches what isn't here yet, in the background; state()["getting"] follows it."""
        import savebackup
        k = kit()
        if not (k["files"] and k["url"]):
            raise KitError("The hair maker isn't offered yet.")
        with self.lock:
            if self.getting.get("state") == "running":
                return dict(self.getting)
            want = [m for m in k["files"] if not self._have(m)]
            if not want:
                self.getting = {"state": "done", "progress": 1.0}
                return dict(self.getting)
            os.makedirs(self.root, exist_ok=True)
            try:
                savebackup.check_space(self.root, sum(m["size"] for m in want) + (k.get("unpacked", 0) - sum(m["size"] for m in k["files"]) if any(m.get("zip") for m in want) else 0), "the hair maker")
            except ValueError as e:
                raise KitError(str(e)) from None
            self._stop = False
            self.getting = {"state": "running", "progress": 0.0, "error": ""}
        threading.Thread(target=self._get, args=(want, k["url"], opener), name="hair-kit", daemon=True).start()
        return dict(self.getting)

    def _get(self, want, url, opener):
        from studio import online
        total, done = sum(m["size"] for m in want), 0
        try:
            for m in want:
                path = self._place(m)
                online.fetch_model(dict(m, url=url + m["name"]), path, progress=lambda p, m=m, d=done: self.getting.update(progress=round((d + p*m["size"])/total, 4)),
                                   opener=opener, stop=lambda: self._stop)
                if m.get("zip"):
                    self._unpack(path, m)
                else:
                    st = os.stat(path)
                    self._keep_note(path + ".ok", "%s %d %d" % (m["sha256"], st.st_size, st.st_mtime_ns))
                done += m["size"]
            shutil.rmtree(os.path.join(self.root, "parts"), ignore_errors=True)
            self.getting = {"state": "done", "progress": 1.0}
        except InterruptedError:
            self.getting = {"state": "stopped"}   # (what's whole stays, so it goes on from there)
        except ValueError as e:
            self.getting = {"state": "error", "error": str(e).replace("picture-matching model", "hair maker")}
        except OSError as e:
            log.warning("Studio: the hair maker couldn't be fetched: %r", e)
            self.getting = {"state": "error", "error": "GitHub couldn't be reached, or the files couldn't be kept. Check the internet connection and try again: it goes on from where it stopped."}
        except Exception:   # noqa: BLE001
            log.exception("Studio: fetching the hair maker failed")
            self.getting = {"state": "error", "error": "Couldn't fetch the hair maker: something unexpected stopped it (the details are in the tracker's log). Try again."}

    def stop_getting(self):
        self._stop = True
        return {}

    def _unpack(self, path, m):
        """A zip of the kit into its own folder, whole or not at all: every name plain and inside the folder."""
        to = os.path.join(self.root, m["to"])
        new = to + ".new"
        shutil.rmtree(new, ignore_errors=True)
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                parts = i.filename.replace("\\", "/").split("/")
                if i.filename.startswith(("/", "\\")) or ":" in i.filename or ".." in parts:
                    raise ValueError("The download was damaged or changed on the way, so it wasn't kept. Try again later.")
            z.extractall(new)
        if m["to"] == "py":   # (it looks nowhere but in its own folder and the kit's libraries)
            name = next(n for n in os.listdir(new) if n.endswith("._pth"))
            with open(os.path.join(new, name), "w", encoding="ascii") as f:
                f.write("%s\n.\n../lib\n" % name.replace("._pth", ".zip"))
        with open(os.path.join(new, "from.txt"), "w", encoding="ascii") as f:
            f.write(m["sha256"])
        shutil.rmtree(to, ignore_errors=True)
        os.replace(new, to)
        os.remove(path)

    def remove(self):
        """Takes the download away again (the hairs already made stay)."""
        with self.lock:
            if self.getting.get("state") == "running" or self.job.get("state") == "running":
                raise KitError("the hair maker is busy")
            self._seen.clear()
            shutil.rmtree(self.root, ignore_errors=True)
            self.getting = {"state": "idle"}
            if os.path.isdir(self.root):
                raise KitError("some of its files are still in use")
        return {}

    # ---- a hair
    def folder(self, job):
        """The folder of a hair made here, or KitError."""
        path = os.path.join(self.work, job) if isinstance(job, str) and JOB.fullmatch(job) else None
        if not path or not os.path.isdir(path):
            raise KitError("that hair isn't here any more")
        return path

    def start(self, spec, pictures, game, again=None, processor=False):
        """Starts one: spec (hair_make's job.json), pictures {file name: bytes}, game (its game.json's path). again: an earlier hair of the same photo, whose
        shape is used once more, so only the finish is done over. {"job"}."""
        if not self.here():
            raise KitError("the hair maker isn't downloaded")
        with self.lock:
            if self.job.get("state") == "running":
                raise KitError("another hair is being made")
            job = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
            to = os.path.join(self.work, job)
            shape = None
            if again:
                shape = os.path.join(self.folder(again), "shape.npz")
                shape = shape if os.path.isfile(shape) else None
            os.makedirs(to)
            for name, raw in pictures.items():
                with open(os.path.join(to, name), "wb") as f:
                    f.write(raw)
            with open(os.path.join(to, "job.json"), "w", encoding="utf-8") as f:
                json.dump(spec, f)
            shutil.copyfile(game, os.path.join(to, "game.json"))
            if shape:
                shutil.copyfile(shape, os.path.join(to, "shape.npz"))
            self.job = {"state": "running", "job": job, "progress": 0, "what": "starting", "error": "", "notes": [], "at": time.time()}
            self._sweep(job)
        cmd = [os.path.join(self.root, "py", "python.exe"), "-B", SCRIPT, to, os.path.join(self.root, "onnx")] + (["--processor"] if processor else [])
        threading.Thread(target=self._run, args=(job, cmd, to), name="hair-maker", daemon=True).start()
        return {"job": job}

    def _sweep(self, now):
        """Only the newest few hairs stay (each about 10 MB)."""
        got = []
        for n in os.listdir(self.work):
            p = os.path.join(self.work, n)
            if JOB.fullmatch(n) and n != now and os.path.isdir(p):
                got.append((os.path.getmtime(p), p))
        for _, p in sorted(got, reverse=True)[KEPT - 1:]:
            shutil.rmtree(p, ignore_errors=True)

    def _run(self, job, cmd, to):
        said, p = "", None
        mine = self.job
        try:
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
            with open(os.path.join(to, "log.txt"), "w", encoding="utf-8") as errors:
                p = subprocess.Popen(cmd, cwd=to, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors, text=True, encoding="utf-8", errors="replace", env=env, creationflags=flags)
                self.proc = p
                if mine.get("stopped"):
                    _kill(p)
                timer = threading.Timer(MOST_TIME, lambda: (mine.update(late=True), _kill(p)))
                timer.daemon = True
                timer.start()
                for line in p.stdout:
                    m = re.match(r"progress (\d+) (\w+)", line)
                    if m:
                        mine.update(progress=min(100, int(m[1])), what=m[2])
                    elif line.startswith("note "):
                        log.info("Studio's hair maker: %s", line[5:].strip()[:300])
                        if "graphics card" in line:
                            mine["notes"].append("processor")
                    elif line.startswith("error "):
                        said = line[6:].strip()
                p.wait()
                timer.cancel()
            ok = p.returncode == 0 and not said and os.path.isfile(os.path.join(to, "hair.json"))
        except OSError as e:
            ok, said = False, "it couldn't start (%s)" % why(e)
        finally:
            self.proc = None
        for n in ("game.json", "photo.png", "hair.png", "what.png") if ok else ():   # (2325: the photo isn't kept; the page sends it again to make it again)
            try:
                os.remove(os.path.join(to, n))
            except OSError:
                pass
        if ok:
            mine.update(state="done", progress=100, unseen=True)
            return
        if mine.get("stopped"):
            shutil.rmtree(to, ignore_errors=True)
            mine.update(state="stopped")
            return
        log.warning("Studio's hair maker stopped: %s", said or _end_of(os.path.join(to, "log.txt")))
        shutil.rmtree(to, ignore_errors=True)
        mine.update(state="error", unseen=True, error="it took longer than an hour" if mine.get("late") else WORDS.get(said) or (said if said.startswith("it couldn't start") else "something stopped it (the details are in the tracker's log)"))

    def cancel(self):
        if self.job.get("state") == "running":
            self.job["stopped"] = True
            _kill(self.proc)
        return {}

    def status(self):
        return {k: v for k, v in self.job.items() if k in ("state", "job", "progress", "what", "error", "notes", "unseen")}

    def shown(self, job):
        """The page has shown it: the next one opened starts afresh, rather than with this."""
        if self.job.get("job") == job:
            self.job["unseen"] = False

    def close(self):
        self._stop = True
        if self.job.get("state") == "running":
            self.job["stopped"] = True
            _kill(self.proc)


def _kill(p):
    if p is not None and p.poll() is None:
        try:
            p.kill()
        except OSError:
            pass


def _end_of(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()[-600:]
    except OSError:
        return "without a word"
