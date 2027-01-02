"""Sims 2 Tracker Studio: shared files (end-of-work plan, phase 4.3 and 4.4).

One file, `<name>.s2tshare`, carries a photo Sim, a scene, made items or a video project to a friend who also has the
tracker; "Export all my Studio work" and the daily copy of Studio's work use the same format. It's a zip holding:
- manifest.json: {"format": FORMAT, "version": VERSION, "kind", "title", "made_with", "made" (a date), "files":
  {name: [size, sha256]}, "counts", "needs", "left_out"}; every other entry is listed in "files", and nothing else;
- the Studio's own files under fixed names (NAMES below): photosims.json, scenes/<id>.json, pictures/<id>.jpg,
  sounds.json and sounds/<id>.<ext>, videos/<id>.mp4, edits/<id>/..., musicvideos/<id>/... (Export all only),
  poses.json and kept.json (Export all only), made/recipes.json and made/manifest.json;
- (Phase 6) lotplans/<id>.json: a lot from the Lot maker as it keeps them, {"saved", "lot"}; the friend's tracker
  builds it from its own game's walls, floors and things, through its own checks, only when they put it in.

Made items travel as their recipe (what they were made from and how), never as a package to drop in the game: the
friend's tracker makes them again from its own game's files, through the same checks and record as anything else
Studio makes (studio_server.shared_into_game).

Reading follows the rules of the other readers (CLAUDE.md, "Checks"): limits on the file's size, on the number of
entries and on each entry by its kind; names only from the fixed list (no folders of their own, no "..", no drive
letters); no encrypted or duplicated entries; every entry's size and SHA-256 checked against the manifest while it's
read, never trusting the zip's own figures; a format version newer than this tracker's is refused with a plain
reason. Only this module opens a shared file. It never writes outside the folder its caller names."""
import hashlib
import json
import os
import re
import secrets
import time
import zipfile

import safefile
from studio.plaintext import file_words

FORMAT = "sims2-tracker-share"
# (806: 2 only for a file with a chosen bottom in it, which 8.63 and older take for a damaged one; N4: 3 only for a face moved past the
# old ends of its sliders, N2: a copied Sim's own face shape or N3: an outfit for each occasion, which 9.14 and older do; 1 otherwise)
VERSION = 3
EXT = ".s2tshare"
KINDS = ("photo", "scene", "made", "video", "all", "lot")
KIND_WORDS = {"photo": "made Sims", "scene": "a scene", "made": "made items", "video": "a video project",
              "all": "all Studio work", "lot": "a lot"}

MAX_FILE = 6_000_000_000      # the whole shared file (Export all with every video file of a big Studio)
MAX_TOTAL = 8_000_000_000     # everything inside it, unpacked
MAX_ENTRIES = 5000
MAX_MANIFEST = 2_000_000
MAX_RATIO = 1000              # unpacked size per packed byte, for any entry over 1 MB (a "zip bomb" is far above)
MEDIA_RATIO = 4               # the same for pictures, sounds and video, which the tracker stores as they are (readiness)
CHUNK = 1 << 20
ID = r"[0-9a-f]{16}"
SAFE_OUT = r"[A-Za-z0-9 _().,'-]{1,120}"   # (a finished video's own name, as videoedit._safe_name leaves it)

# name -> its largest size; one of these patterns or the entry is refused
NAMES = (
    (r"photosims\.json", 8_000_000),
    (r"scenes/%s\.json" % ID, 4_000_000),
    (r"shapes/%s\.face" % ID, 1_200_000),     # (N2: a copied Sim's own face shape, named by what's in it)
    (r"pictures/%s\.jpg" % ID, 25_000_000),
    (r"sounds\.json", 1_000_000),
    (r"sounds/%s\.(?:wav|mp3|ogg|m4a|webm)" % ID, 8_000_000),
    (r"videos/%s\.(?:mp4|webm)" % ID, 200_000_000),
    (r"edits/%s/project\.json" % ID, 1_000_000),
    (r"edits/%s/media/%s\.json" % (ID, ID), 4_000_000),
    (r"edits/%s/media/%s\.(?:jpg|png)" % (ID, ID), 25_000_000),
    (r"edits/%s/media/%s\.mp4" % (ID, ID), 2_000_000_000),
    (r"edits/%s/made/%s\.mp4" % (ID, SAFE_OUT), 4_000_000_000),
    (r"musicvideos/%s/project\.json" % ID, 2_000_000),
    (r"musicvideos/%s/parts/\d{1,3}-\d\.json" % ID, 4_000_000),
    (r"musicvideos/%s/source\.(?:mp4|webm)" % ID, 200_000_000),
    (r"musicvideos/%s/made/%s\.mp4" % (ID, SAFE_OUT), 4_000_000_000),
    (r"poses\.json", 16_000_000),
    (r"kept\.json", 2_000_000),
    (r"made/recipes\.json", 40_000_000),
    (r"made/manifest\.json", 8_000_000),
    (r"lotplans/%s\.json" % ID, 4_000_000),   # (Phase 6: a lot from the Lot maker, as it keeps them)
)
_NAMES = [(re.compile(p), n) for p, n in NAMES]
# what each kind may hold (Export all: everything above)
KIND_NAMES = {
    "photo": ("photosims.json", "pictures/", "shapes/"),
    "scene": ("photosims.json", "pictures/", "shapes/", "scenes/", "sounds.json", "sounds/", "videos/", "made/recipes.json"),
    "made": ("made/recipes.json",),
    "lot": ("lotplans/",),
    "video": ("photosims.json", "pictures/", "shapes/", "scenes/", "sounds.json", "sounds/", "edits/", "made/recipes.json"),
}
# packed or not: pictures, sounds and video are already packed, so they're stored as they are
_STORED = re.compile(r".*\.(?:jpg|png|mp4|webm|mp3|ogg|m4a)")
PRIVATE_HINT = "Only send someone's photo or video if they're happy for you to."


class ShareError(ValueError):
    """Why a shared file can't be made or read (shown after "Couldn't ...: ")."""


def limit_of(name):
    """The largest size an entry of this name may have, or None if the name isn't one a shared file holds."""
    if not isinstance(name, str) or len(name) > 200:
        return None
    for rx, n in _NAMES:
        if rx.fullmatch(name):
            return n
    return None


def allowed_in(kind, name):
    if kind == "all":
        return limit_of(name) is not None
    return limit_of(name) is not None and any(name == p or (p.endswith("/") and name.startswith(p)) for p in KIND_NAMES.get(kind, ()))


def file_name(title):
    """A plain file name for the share: the title's letters, digits and spaces, and the ending (never a name Windows
    keeps for a device, such as a scene called "Con": readiness review)."""
    t = file_words(title, 60) or "Studio share"
    return ("Studio share " + t if safefile.reserved_name(t) else t) + EXT


# ---------------------------------------------------------------- writing
def needs_version(data):
    """The oldest version of this layout a tracker must know to open these photo Sims or this scene (see VERSION)."""
    found = 2 if re.search(rb'"bottom":\s*"[^"]', data) else 1
    todo = []
    try:
        todo.append(json.loads(data.decode("utf-8")))
    except (ValueError, RecursionError):
        return found
    while todo:
        x = todo.pop()
        if isinstance(x, dict):
            if isinstance(x.get("shape"), str) and x["shape"] and isinstance(x.get("fit"), dict) or isinstance(x.get("wears"), dict) and x["wears"]:
                return VERSION
            for key, most in (("fit", 1.5), ("face", 1)):
                amounts = x.get(key)
                if isinstance(amounts, dict) and any(isinstance(v, (int, float)) and abs(v) > most for v in amounts.values()):
                    return VERSION
            todo.extend(x.values())
        elif isinstance(x, list):
            todo.extend(x)
    return found


def write(path, kind, title, made_with, entries, needs=(), left_out=(), counts=None, now=None):
    """Write a shared file at `path` (through a temporary name, so a half-written file never has it). entries:
    [(name, bytes) or (name, ("file", source path))]; each name must be one this kind may hold. Returns
    {"size", "files"}; ShareError if an entry isn't allowed or too big."""
    if kind not in KINDS:
        raise ShareError("that isn't something Studio shares")
    seen, files = set(), {}
    tmp = "%s.%s.part" % (path, secrets.token_hex(4))
    total = 0
    level = 1
    try:
        with zipfile.ZipFile(tmp, "x", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            for name, data in entries:
                if name in seen or name == "manifest.json" or not allowed_in(kind, name):
                    raise ShareError("“%s” can't go in a shared file" % name)
                seen.add(name)
                lim = limit_of(name)
                info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED if _STORED.fullmatch(name) else zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                h, n = hashlib.sha256(), 0
                if isinstance(data, tuple) and data[0] == "file":
                    with open(data[1], "rb") as src, z.open(info, "w", force_zip64=True) as out:
                        while True:
                            b = src.read(CHUNK)
                            if not b:
                                break
                            n += len(b)
                            if n > lim:
                                raise ShareError("“%s” is bigger than a shared file allows" % name)
                            h.update(b)
                            out.write(b)
                else:
                    data = bytes(data)
                    n = len(data)
                    if n > lim:
                        raise ShareError("“%s” is bigger than a shared file allows" % name)
                    h.update(data)
                    z.writestr(info, data)
                    if re.fullmatch(r"photosims\.json|scenes/.*", name):
                        level = max(level, needs_version(data))
                files[name] = [n, h.hexdigest()]
                total += n
                if len(files) >= MAX_ENTRIES or total > MAX_TOTAL:
                    raise ShareError("there's more than a shared file can hold")
            man = {"format": FORMAT, "version": level, "kind": kind, "title": str(title or "")[:120],
                   "made_with": str(made_with or "")[:40], "made": time.strftime("%Y-%m-%d", time.localtime(now)),
                   "files": files, "counts": counts or {}, "needs": list(needs)[:500], "left_out": list(left_out)[:500]}
            raw = json.dumps(man, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(raw) > MAX_MANIFEST:
                raise ShareError("there's more than a shared file can hold")
            info = zipfile.ZipInfo("manifest.json", date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, raw)
        size = os.path.getsize(tmp)
        if size > MAX_FILE:
            raise ShareError("the file would be bigger than a shared file allows")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return {"size": size, "files": len(files)}


# ---------------------------------------------------------------- reading
def _text(v, n):
    return re.sub(r"[\x00-\x1f\x7f]+", " ", v).strip()[:n] if isinstance(v, str) else ""


class Shared:
    """A shared file, opened and checked (open_shared). Read its entries with json(), data() or copy_to(): each is
    checked against the manifest again as it's read."""

    def __init__(self, path, zf, manifest):
        self.path, self.z, self.manifest = path, zf, manifest
        self.kind, self.files = manifest["kind"], manifest["files"]

    def close(self):
        try:
            self.z.close()
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def names(self, prefix=""):
        return sorted(n for n in self.files if n.startswith(prefix))

    def _stream(self, name):
        """Yields the entry's bytes in chunks, raising ShareError if it's longer, shorter or other than the manifest
        says (the zip's own size and CRC aren't trusted)."""
        if name not in self.files:
            raise ShareError("the file is damaged (something it lists is missing)")
        size, want = self.files[name]
        h, n = hashlib.sha256(), 0
        try:
            with self.z.open(name) as f:
                while True:
                    b = f.read(min(CHUNK, size - n + 1))
                    if not b:
                        break
                    n += len(b)
                    if n > size:
                        raise ShareError("the file is damaged (a part of it is longer than it says)")
                    h.update(b)
                    yield b
        except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, EOFError, RuntimeError, ValueError, NotImplementedError) as e:
            if isinstance(e, ShareError):
                raise
            raise ShareError("the file is damaged") from None
        except Exception as e:  # noqa: BLE001 - zlib errors and the like: damage, whatever the library calls it
            if isinstance(e, ShareError):
                raise
            raise ShareError("the file is damaged") from None
        if n != size or h.hexdigest() != want:
            raise ShareError("the file is damaged (a part of it isn't what it says)")

    def data(self, name):
        """An entry's bytes (only for entries up to 50 MB; bigger ones go through copy_to)."""
        if self.files.get(name, [0])[0] > 50_000_000:
            raise ShareError("that part of the file is too big to read at once")
        return b"".join(self._stream(name))

    def json(self, name, default=None):
        if name not in self.files:
            return default
        try:
            return json.loads(self.data(name).decode("utf-8"), parse_constant=_no_constant)
        except (ValueError, UnicodeError, RecursionError):
            raise ShareError("the file is damaged (a list in it can't be read)") from None

    def copy_to(self, name, dest):
        """The entry written to `dest` through a temporary name, checked as it's written; nothing left on failure."""
        tmp = "%s.%s.part" % (dest, secrets.token_hex(4))
        try:
            with open(tmp, "xb") as out:
                for b in self._stream(name):
                    out.write(b)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp, dest)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def check_all(self):
        """Every entry read through once (sizes and SHA-256 against the manifest)."""
        for name in self.files:
            for _ in self._stream(name):
                pass


def _no_constant(c):
    raise ValueError("not JSON: " + c)


def open_shared(path, check=True):
    """The shared file at `path`, checked as the module's notes say; ShareError with a plain reason otherwise. check:
    read every entry through once now (the default), so a damaged file is refused before anything is added."""
    try:
        size = os.path.getsize(path)
    except OSError:
        raise ShareError("the file couldn't be read") from None
    if size > MAX_FILE:
        raise ShareError("the file is bigger than a shared file can be")
    if size < 22:
        raise ShareError("it isn't a file shared from Sims 2 Tracker")
    try:
        with open(path, "rb") as f:
            head = f.read(4)
    except OSError:
        raise ShareError("the file couldn't be read") from None
    if head != b"PK\x03\x04":
        raise ShareError("it isn't a file shared from Sims 2 Tracker")
    try:   # (audit of 8.47, item 35) its list of parts is read whole on opening: a million of them took 400 MB to refuse
        with open(path, "rb") as f:
            end = zipfile._EndRecData(f)
        if end and (end[zipfile._ECD_ENTRIES_TOTAL] > MAX_ENTRIES or end[zipfile._ECD_SIZE] > MAX_ENTRIES * 1024):
            raise ShareError("the file holds more parts than a shared file can")
        z = zipfile.ZipFile(path)
    except ShareError:
        raise
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError, NotImplementedError, OverflowError):
        raise ShareError("the file is damaged") from None
    except Exception:  # noqa: BLE001 - whatever an odd zip makes the library raise
        raise ShareError("the file is damaged") from None
    ok = False
    try:
        infos = z.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ShareError("the file holds more parts than a shared file can")
        names, total = set(), 0
        for i in infos:
            n = i.filename
            if n in names:
                raise ShareError("the file is damaged (a part of it is there twice)")
            names.add(n)
            if i.flag_bits & 0x1:
                raise ShareError("the file is locked with a password, which shared files never are")
            if i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ShareError("the file is packed in a way Sims 2 Tracker doesn't use")
            lim = MAX_MANIFEST if n == "manifest.json" else limit_of(n)
            if lim is None or any(safefile.reserved_name(p) for p in n.split("/")):   # (LPT1.mp4: readiness review)
                raise ShareError("the file holds something that isn't Studio's (“%s”)" % _text(n, 60))
            if i.file_size > lim:
                raise ShareError("a part of the file is bigger than a shared file allows")
            ratio = MEDIA_RATIO if _STORED.fullmatch(n) else MAX_RATIO
            if i.file_size > 1_000_000 and i.file_size > ratio * max(1, i.compress_size):
                raise ShareError("the file is damaged (a part of it unpacks far too big)")
            total += i.file_size
        if total > MAX_TOTAL:
            raise ShareError("the file unpacks bigger than a shared file can")
        if "manifest.json" not in names:
            raise ShareError("it isn't a file shared from Sims 2 Tracker (it has no list of what's in it)")
        try:
            with z.open("manifest.json") as f:
                raw = f.read(MAX_MANIFEST + 1)
        except Exception:  # noqa: BLE001
            raise ShareError("the file is damaged") from None
        if len(raw) > MAX_MANIFEST:
            raise ShareError("the file is damaged (its list is too long)")
        try:
            man = json.loads(raw.decode("utf-8"), parse_constant=_no_constant)
        except (ValueError, UnicodeError, RecursionError):
            raise ShareError("the file is damaged (its list can't be read)") from None
        man = check_manifest(man)
        listed = set(man["files"])
        if listed != names - {"manifest.json"}:
            raise ShareError("the file is damaged (its list doesn't match what's in it)")
        for n in listed:
            if not allowed_in(man["kind"], n):
                raise ShareError("the file holds something %s doesn't" % ("a share of " + KIND_WORDS[man["kind"]]))
            if man["files"][n][0] != z.getinfo(n).file_size:
                raise ShareError("the file is damaged (a part of it isn't the size its list says)")
        s = Shared(path, z, man)
        if check:
            s.check_all()
        ok = True
        return s
    finally:
        if not ok:
            z.close()


def check_manifest(man):
    """The manifest's fixed layout, checked; ShareError otherwise."""
    if not isinstance(man, dict) or man.get("format") != FORMAT:
        raise ShareError("it isn't a file shared from Sims 2 Tracker")
    v = man.get("version")
    if type(v) is not int:
        raise ShareError("the file is damaged (its list has no version)")
    if v > VERSION:
        raise ShareError("it was shared from a newer Sims 2 Tracker. Update the tracker, then open it again")
    if v < 1:
        raise ShareError("the file is damaged (its list has no version)")
    if man.get("kind") not in KINDS:
        raise ShareError("it holds something this tracker doesn't know how to open")
    files = man.get("files")
    if not isinstance(files, dict) or len(files) > MAX_ENTRIES:
        raise ShareError("the file is damaged (its list can't be read)")
    out = {}
    for n, x in files.items():
        if not (isinstance(x, list) and len(x) == 2 and type(x[0]) is int and 0 <= x[0] <= MAX_TOTAL
                and isinstance(x[1], str) and re.fullmatch(r"[0-9a-f]{64}", x[1])):
            raise ShareError("the file is damaged (its list can't be read)")
        if limit_of(n) is None:
            raise ShareError("the file holds something that isn't Studio's (“%s”)" % _text(n, 60))
        out[n] = [x[0], x[1]]

    def strs(v, n, each):
        return [_text(x, each) for x in v[:n] if isinstance(x, str)] if isinstance(v, list) else []

    needs = []
    for x in (man.get("needs") or [])[:500] if isinstance(man.get("needs"), list) else []:
        if isinstance(x, dict):
            needs.append({"what": _text(x.get("what"), 60), "name": _text(x.get("name"), 160)})
    counts = man.get("counts") if isinstance(man.get("counts"), dict) else {}
    return {"format": FORMAT, "version": v, "kind": man["kind"], "title": _text(man.get("title"), 120),
            "made_with": _text(man.get("made_with"), 40), "made": _text(man.get("made"), 10), "files": out,
            "counts": {k: c for k, c in counts.items() if isinstance(k, str) and re.fullmatch(r"[a-z_]{1,20}", k)
                       and type(c) is int and 0 <= c <= 100000},
            "needs": needs, "left_out": strs(man.get("left_out"), 500, 200)}


# ---------------------------------------------------------------- pieces of a file the page sends
class Incoming:
    """A shared file the page sends in pieces (it can't hand over a path), kept as <studio>/incoming/<token>.part
    until it's read; pieces only in order, never past MAX_FILE; anything older than a day is cleared."""
    PIECE = 2_600_000

    def __init__(self, studio_root):
        self.root = os.path.join(studio_root, "incoming")

    def _path(self, token):
        if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{32}", token):
            raise ShareError("that file isn't one being opened")
        return os.path.join(self.root, token + ".part")

    def tidy(self, older=86400):
        try:
            names = os.listdir(self.root)
        except OSError:
            return
        now = time.time()
        for f in names:
            p = os.path.join(self.root, f)
            try:
                if re.fullmatch(r"[0-9a-f]{32}\.part", f) and now - os.path.getmtime(p) > older:
                    os.remove(p)
            except OSError:
                pass

    def start(self, size):
        if type(size) is not int or not 0 < size <= MAX_FILE:
            raise ShareError("the file is bigger than a shared file can be")
        self.tidy()
        os.makedirs(self.root, exist_ok=True)
        import savebackup   # (readiness review: up to 6 GB came in with no check of the space for it)
        try:
            savebackup.check_space(self.root, size, "the shared file")
        except ValueError as e:
            raise ShareError(str(e)[:1].lower() + str(e)[1:].rstrip(".")) from None
        token = secrets.token_hex(16)
        with open(self._path(token), "xb"):
            pass
        return token

    def add(self, token, at, raw):
        p = self._path(token)
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > self.PIECE:
            raise ShareError("that piece of the file is too big")
        try:
            have = os.path.getsize(p)
        except OSError:
            raise ShareError("that file isn't one being opened") from None
        if type(at) is not int or at != have:
            raise ShareError("a piece of the file arrived out of order")
        if have + len(raw) > MAX_FILE:
            raise ShareError("the file is bigger than a shared file can be")
        with open(p, "ab") as f:
            f.write(raw)
        return have + len(raw)

    def path(self, token):
        p = self._path(token)
        if not os.path.isfile(p):
            raise ShareError("that file isn't one being opened")
        return p

    def drop(self, token):
        try:
            os.remove(self._path(token))
        except (OSError, ShareError):
            pass
