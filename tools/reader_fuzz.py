r"""Damaged game files can't hang or crash the tracker (3D plan, Part 6 item 4). Every reader of the game's files is
given damaged copies of real-looking files: each must read it or say plainly that it can't (with the errors its
callers catch), within a time limit. Seeded, so a failure repeats. Read only: the damaged copies are written to a
temporary folder of its own, which is removed afterwards.

    py tools\reader_fuzz.py <folder> [--cases 400] [--seed 1]

<folder> is a copy of a game's user folder (for example a backup of it): its Neighborhoods, Downloads and
TS2Tracker folders give the starting files. tests\test_reader_fuzz.py runs the same checks on made-up files.

The readers, and what each may raise (what its callers catch):
- packages: dbpf.read_index and dbpf.Package (ValueError), face3d._package_index (nothing), ccscan.read_package
  (nothing), studio.cc_deep.problems (nothing);
- character files: sims2data._read_character (nothing), face3d.character_info (what ccdeps catches);
- neighbourhoods: sims2data.load_neighborhood and hoodmap.read_map (ValueError, OSError), health.check_neighborhood
  (nothing);
- backups: savebackup.read_backup (ValueError, zipfile.BadZipFile), hoodversions.extract_backup (the same);
- the Live link's files: live.read, bridge.read_live, read_sessions, read_events, read_notes (nothing);
- the game's logs and program file (game stability): stability.read_config_log, graphics_memory, read_crash,
  read_dump and large_address_aware, and objecterrors.explain (nothing).
- (end plan 1.1) Studio's files: the video editor's saved plans and clip scenes (videoedit.Edits._read, list and
  scene: EditError), its pictures and clips (add_picture, media_out's end: EditError), paint.png_read (PaintError),
  video.keep (VideoError), gamemusic.check_song (SongError) and the own-sound sniffers (sound.OWN_TYPES: nothing);
- (phase 4.3) shared Studio files: share.open_shared, sharing.check_contents and sharing.add_to_studio into a scratch
  Studio (ShareError, studio_server.Bad), with nothing written outside that Studio's folder;
- downloads: Mod The Sims archives (ccsources.unpack: ValueError, OSError, zipfile.BadZipFile) and the TS2 Extender
  zip (modinstall.unpack: ValueError, OSError, what the installer's route catches).
"""
import argparse
import io
import os
import random
import shutil
import struct
import sys
import tempfile
import threading
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

CPU_LIMIT = 2.0      # processor seconds for one reader on one damaged file
BACKUP_SLACK = 2.0   # a damaged backup may take this many times its clean read and unpack together
HANG_LIMIT = 30.0    # clock seconds: only to catch a hang (a busy PC can be slow, so this is loose)
EXTREMES = (0, 1, 0x60, 0x7FFFFFF, 0x7FFFFFFF, 0x80000000, 0xFFFFFFF0, 0xFFFFFFFF)


# ---------------------------------------------------------------- damage

def mutate(data, rnd):
    """`data` damaged in one to three of the ways files really get damaged: bytes changed, cut short, junk on the
    end, a number made huge or zero, a stretch zeroed, a stretch repeated."""
    b = bytearray(data)
    for _ in range(rnd.randint(1, 3)):
        how = rnd.randrange(6)
        if not b:
            b = bytearray(rnd.getrandbits(8) for _ in range(rnd.choice((1, 16, 96))))
            continue
        if how == 0:
            for _ in range(rnd.randint(1, 8)):
                b[rnd.randrange(len(b))] = rnd.randrange(256)
        elif how == 1:
            b = b[:rnd.randrange(len(b))]
        elif how == 2:
            b += bytes(rnd.getrandbits(8) for _ in range(rnd.choice((1, 7, 100, 3000))))
        elif how == 3 and len(b) >= 4:
            at = rnd.randrange(0, len(b) - 3) & ~3 if rnd.random() < 0.7 else rnd.randrange(len(b) - 3)
            struct.pack_into("<I", b, at, rnd.choice(EXTREMES + (len(b), rnd.getrandbits(32))))
        elif how == 4:
            at = rnd.randrange(len(b))
            n = rnd.randint(1, 256)
            b[at:at + n] = bytes(len(b[at:at + n]))
        else:
            at = rnd.randrange(len(b))
            b[at:at] = b[at:at + rnd.randint(1, 512)]
    return bytes(b)


def mutate_package(raw, rnd):
    """A package damaged where readers look first: its header, its index, or anywhere."""
    import dbpf
    b = bytearray(raw)
    pick = rnd.random()
    if pick < 0.25 and len(b) >= 96:
        struct.pack_into("<I", b, rnd.choice(range(4, 0x44, 4)), rnd.choice(EXTREMES + (len(b), rnd.getrandbits(32))))
        return bytes(b)
    if pick < 0.5 and len(b) >= 96:
        try:
            hd = dbpf.header(b[:96], len(b))
            esz = 24 if hd["type"] == 2 else 20
            if hd["count"]:
                at = hd["offset"] + rnd.randrange(hd["count"]) * esz + rnd.randrange(esz // 4) * 4
                if at + 4 <= len(b):
                    struct.pack_into("<I", b, at, rnd.choice(EXTREMES + (len(b), rnd.getrandbits(32))))
                    return bytes(b)
        except (ValueError, struct.error):
            pass
    return mutate(raw, rnd)


def explode(raw):
    """Every part of a package, unpacked: [(t, g, i, i2, data)] (parts that can't be read are left out)."""
    import dbpf
    pkg = dbpf.Package("", raw=raw)
    out = []
    for e in pkg.entries:
        if e[0] == dbpf.T_DIR:
            continue
        try:
            out.append((*e[:4], pkg.data(e)))
        except ValueError:
            continue
    return out


def rebuild(parts):
    """A package of `parts` [(t, g, i, i2, data)], stored uncompressed, laid out as the game's own (version 1.1)."""
    wide = any(p[3] for p in parts)
    body, index = bytearray(), bytearray()
    for t, g, i, i2, data in parts:
        o = 96 + len(body)
        index += struct.pack("<6I", t, g, i, i2, o, len(data)) if wide else struct.pack("<5I", t, g, i, o, len(data))
        body += data
    h = bytearray(96)
    h[:4] = b"DBPF"
    struct.pack_into("<2I", h, 4, 1, 1)
    struct.pack_into("<I", h, 0x20, 7)
    struct.pack_into("<3I", h, 0x24, len(parts), 96 + len(body), len(index))
    struct.pack_into("<I", h, 0x3C, 2 if wide else 1)
    return bytes(h) + bytes(body) + bytes(index)


def mutate_record(raw, rnd, types=None):
    """The package with one part's unpacked bytes damaged (of `types`, if given), so the readers of each kind of
    record are tested, not only the unpacking."""
    try:
        parts = explode(raw)
    except ValueError:
        return mutate(raw, rnd)
    pool = [k for k, p in enumerate(parts) if types is None or p[0] in types] or list(range(len(parts)))
    if not pool:
        return mutate(raw, rnd)
    k = rnd.choice(pool)
    t, g, i, i2, d = parts[k]
    parts[k] = (t, g, i, i2, mutate(d, rnd))
    return rebuild(parts)


# ---------------------------------------------------------------- the readers, each with what it may raise

class Finding(Exception):
    pass


def timed(what, fn, allowed=(), cpu_limit=None):
    """Run fn() on its own thread: a Finding if it raises something its callers don't catch, takes more than
    CPU_LIMIT processor seconds (or `cpu_limit`), or doesn't finish (a hang)."""
    got = {}

    def go():
        t0 = time.thread_time()
        try:
            got["value"] = fn()
        except allowed:
            got["value"] = None
        except BaseException as e:  # noqa: BLE001 - this is what's looked for
            got["error"] = e
        got["cpu"] = time.thread_time() - t0
    th = threading.Thread(target=go, daemon=True)
    th.start()
    th.join(HANG_LIMIT)
    if th.is_alive():
        raise Finding(f"{what}: still running after {HANG_LIMIT:g} s (a hang)")
    if "error" in got:
        e = got["error"]
        import traceback
        where = traceback.extract_tb(e.__traceback__)
        mine = [f for f in where if os.path.abspath(f.filename).startswith(ROOT)] or where
        at = f" (at {os.path.relpath(mine[-1].filename, ROOT)}:{mine[-1].lineno})" if mine else ""
        raise Finding(f"{what}: {type(e).__name__}: {str(e)[:200]}{at}")
    if got["cpu"] > (cpu_limit or CPU_LIMIT):
        raise Finding(f"{what}: took {got['cpu']:.1f} processor seconds")
    return got.get("value")


def check_package(path):
    import ccscan
    import dbpf
    import face3d
    with open(path, "rb") as f:
        raw = f.read()
    for mode in ("raise", "skip", "keep"):
        timed(f"read_index {mode}", lambda: dbpf.read_index(lambda o, n: raw[o:o + n], len(raw), bad_entry=mode), ValueError)

    def whole():
        pkg = dbpf.Package(path)
        for e in pkg.entries:
            try:
                pkg.data(e)
            except ValueError:
                pass
    timed("Package", whole, ValueError)
    timed("face3d._package_index", lambda: face3d._package_index(path))
    rec = timed("ccscan.read_package", lambda: ccscan.read_package(path))
    if rec["state"] not in ccscan.STATES:
        raise Finding(f"ccscan.read_package: unknown state {rec['state']!r}")
    ccscan._record(rec)        # the record it keeps must read back
    import gamegate            # (phase 4c) the one gate's reader and the texture shrinker's survey
    import texshrink
    facts = timed("gamegate.inspect_file", lambda: gamegate.inspect_file(path), (dbpf.Damaged, OSError))
    if facts is not None:
        if not all(isinstance(facts.get(k), list) for k in ("textures", "meshes")) or not isinstance(facts.get("parts"), int):
            raise Finding(f"gamegate.inspect_file gave {facts!r}"[:300])
        timed("gamegate.check", lambda: gamegate.check("install", [facts], peak={"mb": 1000, "limit_mb": 4096}))
        timed("gamegate.written_problems", lambda: gamegate.written_problems(facts))
    plan = timed("texshrink.plan", lambda: texshrink.plan(path, odd=True), (dbpf.Damaged, texshrink.CantShrink, OSError))
    if plan is not None and not isinstance(plan.get("textures"), list):
        raise Finding(f"texshrink.plan gave {plan!r}"[:300])
    try:
        from studio import cc_deep
    except ImportError:
        return
    got = timed("cc_deep.problems", lambda: cc_deep.problems(path))
    if not isinstance(got, list) or not all(isinstance(x, str) and x for x in got):
        raise Finding(f"cc_deep.problems gave {got!r}")


def check_character(path):
    import face3d
    import sims2data
    import struct as _struct
    sims2data.CHARACTERS.forget(os.path.dirname(path))
    timed("sims2data._read_character", lambda: sims2data._read_character(path))
    timed("face3d.character_info", lambda: face3d.character_info(path), (OSError, ValueError, IndexError, KeyError, _struct.error))


def check_hood(folder):
    import health
    import hoodmap
    import sims2data
    try:
        timed("hoodmap.read_map", lambda: hoodmap.read_map(sims2data.hood_file(folder)), (ValueError, OSError))
        timed("sims2data.load_neighborhood", lambda: sims2data.load_neighborhood(folder, with_faces=True), (ValueError, OSError))
        got = timed("health.check_neighborhood", lambda: health.check_neighborhood(folder))
        if not isinstance(got, list):
            raise Finding(f"health.check_neighborhood gave {got!r}")
    finally:
        sims2data.CHARACTERS.forget(folder)


def check_backup(zip_path, work, code, cpu_limit=None):
    """cpu_limit: a big neighbourhood's backup takes seconds to read even undamaged, so its limit is set from its
    clean read (Run.backups); a damaged copy taking much longer than that is still a finding."""
    import hoodversions
    import savebackup
    timed("savebackup.read_backup", lambda: savebackup.read_backup(zip_path, work), (ValueError, zipfile.BadZipFile), cpu_limit)
    dst = os.path.join(work, "out", code)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        timed("hoodversions.extract_backup", lambda: hoodversions.extract_backup(zip_path, dst), (ValueError, zipfile.BadZipFile), cpu_limit)
    finally:
        shutil.rmtree(os.path.dirname(dst), ignore_errors=True)


def check_live(user_dir):
    import bridge
    import live
    live._LAST.clear()
    got = timed("live.read", lambda: live.read(user_dir))
    if got is not None and not isinstance(got, dict):
        raise Finding(f"live.read gave {got!r}")
    for name in ("read_live", "read_sessions", "read_events", "read_notes"):
        timed(f"bridge.{name}", lambda: getattr(bridge, name)(user_dir))


def check_logs(user_dir, exe=None):
    import stability
    for p, _ in timed("stability.config_logs", lambda: stability.config_logs(user_dir)):
        cfg = timed("stability.read_config_log", lambda: stability.read_config_log(p))
        if cfg is not None and not isinstance(cfg, dict):
            raise Finding(f"stability.read_config_log gave {cfg!r}")
        timed("stability.graphics_memory", lambda: stability.graphics_memory(cfg))
    for p, _ in timed("stability.crash_reports", lambda: stability.crash_reports(user_dir)):
        r = timed("stability.read_crash", lambda: stability.read_crash(p))
        if r is not None and not isinstance(r, dict):
            raise Finding(f"stability.read_crash gave {r!r}")
    import objecterrors
    got = timed("objecterrors.explain", lambda: objecterrors.explain(user_dir, 0, {}, user_dir))
    if not isinstance(got, list) or any(not isinstance(o.get("lines"), list) or not o.get("verdict") for o in got):
        raise Finding(f"objecterrors.explain gave {got!r}")
    for n in sorted(os.listdir(logs_dir)) if os.path.isdir(logs_dir := os.path.join(user_dir, "Logs")) else ():
        if n.lower().endswith(".dmp"):
            r = timed("stability.read_dump", lambda: stability.read_dump(os.path.join(logs_dir, n)))
            if r is not None and not isinstance(r, dict):
                raise Finding(f"stability.read_dump gave {r!r}")
    import gamegate
    got = timed("gamegate.material_detail", lambda: gamegate.material_detail(user_dir))
    if got not in (None, 0, 1, 2):
        raise Finding(f"gamegate.material_detail gave {got!r}")
    if exe:
        got = timed("stability.large_address_aware", lambda: stability.large_address_aware(exe))
        if got not in (True, False, None):
            raise Finding(f"stability.large_address_aware gave {got!r}")


# ---------------------------------------------------------------- runs

def check_studio_file(kind, path):
    """(end plan 1.1) One of Studio's readers on a damaged file at `path`."""
    from studio import gamemusic, paint, sound, video, videoedit
    with open(path, "rb") as f:
        raw = f.read()
    if kind == "edit_project":   # <root>/edits/<id>/project.json
        d = os.path.dirname(path)
        edits = videoedit.Edits(os.path.dirname(os.path.dirname(d)))
        timed("videoedit._read", lambda: edits._read(d), (videoedit.EditError,))
        timed("videoedit.list", edits.list)
    elif kind == "edit_scene":   # <root>/edits/<id>/media/<m>.json
        media = os.path.dirname(path)
        d = os.path.dirname(media)
        edits = videoedit.Edits(os.path.dirname(os.path.dirname(d)))
        m = os.path.basename(path)[:-5] + ".mp4"
        timed("videoedit.scene", lambda: edits.scene(os.path.basename(d), m), (videoedit.EditError,))
    elif kind == "edit_media":   # a picture, or a clip's first bytes, sent to the video editor
        import base64
        d = os.path.dirname(path)
        edits = videoedit.Edits(os.path.dirname(os.path.dirname(d)))
        vid = os.path.basename(d)
        timed("videoedit.add_picture", lambda: edits.add_picture(vid, base64.b64encode(raw[:videoedit.MAX_PIECE]).decode()),
              (videoedit.EditError,))

        def clip():
            m = edits.media_out(vid, {"op": "start", "data": base64.b64encode(raw[:videoedit.MAX_PIECE]).decode()})["m"]
            return edits.media_out(vid, {"op": "end", "m": m})
        timed("videoedit.media_out", clip, (videoedit.EditError,))
    elif kind == "png":
        timed("paint.png_read", lambda: paint.png_read(raw), (paint.PaintError,))
    elif kind == "video":
        timed("video.keep", lambda: video.keep(raw, os.path.join(os.path.dirname(path), "kept")), (video.VideoError,))
    elif kind == "song":
        timed("gamemusic.check_song", lambda: gamemusic.check_song(raw), (gamemusic.SongError,))
    elif kind == "sound":
        timed("sound.OWN_TYPES", lambda: [test(raw) for _, _, test in sound.OWN_TYPES] if len(raw) >= 16 else None)
    else:
        raise ValueError(kind)


def check_archive(kind, path):
    """(end plan 1.1) A damaged download unpacked as the tracker unpacks it, into a folder beside it."""
    import ccsources
    import modinstall
    dest = os.path.join(os.path.dirname(path), "out")
    if kind == "mts":
        timed("ccsources.unpack", lambda: ccsources.unpack(path, dest), (ValueError, OSError, zipfile.BadZipFile))
    else:
        timed("modinstall.unpack", lambda: modinstall.unpack(path, dest), (ValueError, OSError))
    for dp, _, fn in os.walk(dest):   # nothing may land outside its folder
        for n in fn:
            if not os.path.abspath(os.path.join(dp, n)).startswith(os.path.abspath(dest) + os.sep):
                raise Finding(f"{kind}: a file landed outside the folder: {n}")


def check_share(path):
    """(phase 4.3) A damaged shared file opened, checked and added to a scratch Studio beside it, as Open a shared file
    does: refused with ShareError (or Studio's Bad), or added with nothing landing outside that Studio's folder."""
    from studio import share, sharing, studio_server
    data = os.path.dirname(path)
    sc = studio_server.Scenes(data)

    def go():
        with share.open_shared(path) as s:
            sharing.check_contents(s)
            sharing.add_to_studio(s, sc, data, "1~N001")
    timed("share.open_shared", go, (share.ShareError, studio_server.Bad))
    for dp, _, fn in os.walk(data):
        for n in fn:
            full = os.path.abspath(os.path.join(dp, n))
            if full != os.path.abspath(path) and not full.startswith(os.path.abspath(sc.root) + os.sep):
                raise Finding(f"share: a file landed outside Studio's folder: {n}")


def sample_share(folder):
    """(phase 4.3) A small shared file's bytes, made the way Studio makes one: a photo Sim, a scene using it, a
    picture, a sound and a made item's recipe (written in `folder`, which is left for the caller to remove)."""
    import json as _json
    from studio import share
    jpeg = b"\xff\xd8\xff\xe0" + b"picture" * 40 + b"\xff\xd9"
    sim = {"id": "00000000000000a1", "name": "Dolma", "sex": "f", "fit": {}, "tone": 3, "eye": "dkbrown", "brow": "combed",
           "hair": "black", "photo": "1111111111111111", "v": 2, "wears": {"formal": ["0000000a:0000000b", ""]}}
    import zlib
    from studio import studio_server
    from ts2gen import lxnr
    face = lxnr.build(5, [3], {3: [(0.01, 0.0, 0.0), (0.1, 0.2, 0.0), (0.0, 0.002, 0.0), (0.3, 0.4, 0.0)]})   # (a copied Sim's own face shape)
    sim["shape"] = studio_server.shape_id(face)
    scene = {"v": 1, "name": "Two of them", "hood": "", "sims": [
        {"guid": "00000000000000a1", "name": "Dolma", "photo": "00000000000000a1", "place": {"x": 0, "y": 0, "turn": 0}},
        {"guid": "0000a001", "name": "Ann Roselands", "place": {"x": 1, "y": 0, "turn": 0}}], "items": [], "camera": {}}
    recipe = {"kind": "hair", "key": "0000000a:0000000b", "recipe": "#aa3300", "name": "Red", "small": True, "what": "the hair recolour"}
    sound = b"OggS" + b"\0" * 40
    path = os.path.join(folder, "seed.s2tshare")
    share.write(path, "scene", "Two of them", "test", [
        ("photosims.json", _json.dumps([sim]).encode()), ("pictures/1111111111111111.jpg", jpeg), ("shapes/%s.face" % sim["shape"], zlib.compress(face)),
        ("scenes/0123456789abcdef.json", _json.dumps({"saved": 1, "scene": scene}).encode()),
        ("sounds.json", _json.dumps([{"id": "2222222222222222", "name": "Song", "ext": "ogg", "made": 1}]).encode()),
        ("sounds/2222222222222222.ogg", sound), ("made/recipes.json", _json.dumps([recipe]).encode())])
    with open(path, "rb") as f:
        return f.read()


def mutate_share(raw, rnd):
    """A shared file damaged as a whole, or one entry damaged inside a zip that's otherwise sound (its manifest left as
    it was, or changed too), so the reader's own checks are reached rather than only the zip library's."""
    if rnd.random() < 0.4:
        return mutate(raw, rnd)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            parts = [(i.filename, z.read(i.filename)) for i in z.infolist()]
    except Exception:  # noqa: BLE001
        return mutate(raw, rnd)
    k = rnd.randrange(len(parts))
    name, data = parts[k]
    how = rnd.randrange(6)
    if how in (0, 4, 5):
        parts[k] = (name, mutate(data, rnd))
        if how != 0 and name != "manifest.json":   # (the manifest made to match, so Studio's own checks of the contents run)
            import hashlib
            import json as _json
            for j, (n, d) in enumerate(parts):
                if n == "manifest.json":
                    try:
                        man = _json.loads(d)
                        man["files"][name] = [len(parts[k][1]), hashlib.sha256(parts[k][1]).hexdigest()]
                        parts[j] = (n, _json.dumps(man).encode())
                    except Exception:  # noqa: BLE001
                        pass
    elif how == 1:
        parts[k] = (rnd.choice(["../evil.txt", "C:/evil.txt", "scenes/../../x.json", "pictures/x.jpg", name + "/"]), data)
    elif how == 2:
        parts.append((name, data))
    else:
        parts[k] = (name, data * rnd.choice((2, 1000)))
    import warnings
    buf = io.BytesIO()
    with warnings.catch_warnings(), zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        warnings.simplefilter("ignore")   # (a name twice is one of the damages)
        for n, d in parts:
            try:
                z.writestr(n, d)
            except Exception:  # noqa: BLE001 - a name the zip library itself won't write
                pass
    return buf.getvalue()


def zip_hood(folder, code):
    """A neighbourhood backup as the tracker makes one: the folder's files under `code/`."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fn in os.walk(folder):
            for f in fn:
                p = os.path.join(dp, f)
                z.write(p, code + "/" + os.path.relpath(p, folder).replace("\\", "/"))
    return buf.getvalue()


class Run:
    """One fuzz run in its own temporary folder: counts what was tried and what was found."""

    def __init__(self, seed=1):
        self.rnd = random.Random(seed)
        self.tmp = tempfile.mkdtemp(prefix="s2t-fuzz-")
        self.n = 0
        self.tried = {}
        self.found = []

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _case(self, kind, fn):
        self.n += 1
        self.tried[kind] = self.tried.get(kind, 0) + 1
        try:
            fn()
        except Finding as e:
            self.found.append(f"{kind} #{self.n}: {e}")

    def _write(self, rel, data):
        p = os.path.join(self.tmp, f"c{self.n}", rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def packages(self, seeds, cases):
        """`seeds`: package bytes. Half the cases damage the file, half one unpacked part."""
        for k in range(cases):
            raw = seeds[k % len(seeds)]
            bad = mutate_package(raw, self.rnd) if k % 2 == 0 else mutate_record(raw, self.rnd)
            self._case("package", lambda: check_package(self._write("x.package", bad)))
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def characters(self, seeds, cases):
        for k in range(cases):
            raw = seeds[k % len(seeds)]
            bad = mutate_package(raw, self.rnd) if k % 2 == 0 else mutate_record(raw, self.rnd)
            self._case("character", lambda: check_character(self._write("N001/Characters/N001_User00001.package", bad)))
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def hoods(self, seeds, cases, record_types=None):
        """`seeds`: [(code, neighbourhood package bytes, {character file name: bytes})]."""
        for k in range(cases):
            code, raw, chars = seeds[k % len(seeds)]
            bad = mutate_package(raw, self.rnd) if k % 2 == 0 else mutate_record(raw, self.rnd, record_types)

            def go():
                folder = os.path.dirname(self._write(f"{code}/{code}_Neighborhood.package", bad))
                for name, data in chars.items():
                    self._write(f"{code}/Characters/{name}", data)
                check_hood(folder)
            self._case("neighbourhood", go)
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def backups(self, seeds, cases):
        """`seeds`: [(code, zip bytes)]. Each seed's limit is BACKUP_SLACK times its clean read and unpack (at least
        CPU_LIMIT), measured once here."""
        limits = [self._clean_backup_time(code, raw) for code, raw in seeds]
        for k in range(cases):
            code, raw = seeds[k % len(seeds)]
            bad = mutate(raw, self.rnd)
            limit = limits[k % len(seeds)]

            def go():
                p = self._write("backup.zip", bad)
                check_backup(p, os.path.dirname(p), code, limit)
            self._case("backup", go)
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def _clean_backup_time(self, code, raw):
        import hoodversions
        import savebackup
        p = self._write("clean.zip", raw)
        work = os.path.dirname(p)
        t0 = time.thread_time()
        try:
            savebackup.read_backup(p, work)
            hoodversions.extract_backup(p, os.path.join(work, "out", code))
        except Exception:  # noqa: BLE001 - a seed that doesn't read cleanly gets the plain limit
            return CPU_LIMIT
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return max(CPU_LIMIT, BACKUP_SLACK * (time.thread_time() - t0))

    def live(self, seeds, cases):
        """`seeds`: {file name in TS2Tracker: bytes}; each case damages one of them."""
        names = sorted(seeds)
        for k in range(cases):
            files = dict(seeds)
            name = names[k % len(names)]
            files[name] = mutate(files[name], self.rnd)

            def go():
                for n, data in files.items():
                    p = self._write(f"user/TS2Tracker/{n}", data)
                check_live(os.path.dirname(os.path.dirname(p)))
            self._case("live", go)
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def logs(self, seeds, cases):
        """`seeds`: {file name in Logs (or "program.exe" for the game's program header): bytes}; each case damages one."""
        names = sorted(seeds)
        for k in range(cases):
            files = dict(seeds)
            name = names[k % len(names)]
            files[name] = mutate(files[name], self.rnd)

            def go():
                exe = None
                for n, data in files.items():
                    p = self._write(f"user/Logs/{n}" if n != "program.exe" else "program.exe", data)
                    if n == "program.exe":
                        exe = p
                check_logs(os.path.join(self.tmp, f"c{self.n}", "user"), exe)
            self._case("logs", go)
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)


    def studio_files(self, kind, seeds, cases, rel):
        """(end plan 1.1) `seeds`: bytes of one of Studio's files; written at `rel` (inside the case's folder), damaged."""
        for k in range(cases):
            bad = mutate(seeds[k % len(seeds)], self.rnd)
            self._case(kind, lambda: check_studio_file(kind, self._write(rel, bad)))
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def shares(self, seeds, cases):
        """(phase 4.3) `seeds`: bytes of shared Studio files."""
        for k in range(cases):
            bad = mutate_share(seeds[k % len(seeds)], self.rnd)
            self._case("share", lambda: check_share(self._write("data/share.s2tshare", bad)))
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)

    def archives(self, kind, seeds, cases):
        """(end plan 1.1) `seeds`: zip (or .rar/.7z, by `kind`'s file name) bytes of a download."""
        name = {"mts": "download.zip", "extender": "TS2Extender.zip"}[kind]
        for k in range(cases):
            bad = mutate(seeds[k % len(seeds)], self.rnd)
            self._case(kind, lambda: check_archive(kind, self._write(name, bad)))
            shutil.rmtree(os.path.join(self.tmp, f"c{self.n}"), ignore_errors=True)


def _read(p, limit=64 << 20):
    with open(p, "rb") as f:
        return f.read(limit)


def stability_dumps(folder):
    import stability
    return stability.dump_reports(folder)


def from_folder(folder, cases, seed, exe=None, dumps=None):
    """Seeds from a copy of a game's user folder (and the first 4 KB of the game's program, if given); returns the
    Run (closed)."""
    exe_head = _read(exe, 4096) if exe else None
    rnd = random.Random(seed)
    run = Run(seed)
    try:
        hoods_dir = os.path.join(folder, "Neighborhoods")
        codes = sorted(d for d in os.listdir(hoods_dir) if os.path.isfile(os.path.join(hoods_dir, d, f"{d}_Neighborhood.package")))
        hood_seeds, char_seeds, lot_seeds = [], [], []
        for code in codes:
            hd = os.path.join(hoods_dir, code)
            chars_dir = os.path.join(hd, "Characters")
            names = sorted(os.listdir(chars_dir)) if os.path.isdir(chars_dir) else []
            chars = {n: _read(os.path.join(chars_dir, n)) for n in names if n.lower().endswith(".package")}
            if os.path.getsize(os.path.join(hd, f"{code}_Neighborhood.package")) < 24 << 20:
                hood_seeds.append((code, _read(os.path.join(hd, f"{code}_Neighborhood.package")), chars))
            char_seeds += list(chars.values())
            lots = os.path.join(hd, "Lots")
            if os.path.isdir(lots):
                lot_seeds += [os.path.join(lots, n) for n in sorted(os.listdir(lots)) if n.lower().endswith(".package")]
        rnd.shuffle(char_seeds)
        rnd.shuffle(lot_seeds)
        downloads = []
        for dp, _, fn in os.walk(os.path.join(folder, "Downloads")):
            downloads += [os.path.join(dp, n) for n in fn if n.lower().endswith(".package")]
        pkg_seeds = [_read(p) for p in (lot_seeds[:20] + sorted(downloads)[:20])] + char_seeds[:10]
        print(f"seeds: {len(hood_seeds)} neighbourhoods, {len(char_seeds)} character files, {len(pkg_seeds)} packages", flush=True)
        t = time.monotonic()
        run.packages(pkg_seeds, cases)
        run.characters(char_seeds[:40], cases)
        small = sorted(hood_seeds, key=lambda s: len(s[1]))[:6]   # (small ones: each case reads the whole neighbourhood)
        run.hoods(small, cases)
        run.backups([(c, zip_hood(os.path.join(hoods_dir, c), c)) for c, _, _ in small[:2]], cases)
        live_dir = os.path.join(folder, "TS2Tracker")
        live_files = {n: _read(os.path.join(live_dir, n)) for n in ("live.json", "session.jsonl", "events.jsonl", "notes.jsonl")
                      if os.path.isfile(os.path.join(live_dir, n))}
        if live_files:
            run.live(live_files, cases)
        logs_dir = os.path.join(folder, "Logs")
        try:
            log_files = {n: _read(os.path.join(logs_dir, n), 1 << 20) for n in sorted(os.listdir(logs_dir))
                         if n.lower().endswith("-config-log.txt") or (n.startswith(("Sims2Exception", "ObjectError_")) and n.endswith(".txt"))}
        except OSError:
            log_files = {}
        if exe_head:
            log_files["program.exe"] = exe_head
        if dumps:   # the Legacy Collection's crash dumps (they live in %TEMP%; damaged copies go in the case's Logs)
            for p, _ in stability_dumps(dumps)[:4]:
                log_files[os.path.basename(p)] = _read(p, 4 << 20)
        if log_files:
            run.logs(log_files, cases)
        seed_dir = os.path.join(run.tmp, "share-seed")
        os.makedirs(seed_dir, exist_ok=True)
        run.shares([sample_share(seed_dir)], cases)
        print(f"{run.n} damaged files in {time.monotonic() - t:.0f} s: {run.tried}", flush=True)
    finally:
        run.close()
    return run


def main():
    ap = argparse.ArgumentParser(description="Damaged copies of real game files through every reader.")
    ap.add_argument("folder")
    ap.add_argument("--cases", type=int, default=400)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--exe", help="the game's program (only its first 4 KB are read)")
    ap.add_argument("--dumps", help="the folder holding TS2Legacy/reports (normally %%TEMP%%): crash dumps to damage")
    a = ap.parse_args()
    run = from_folder(a.folder, a.cases, a.seed, a.exe, a.dumps)
    for f in run.found:
        print("FOUND", f)
    print(f"{len(run.found)} found")
    sys.exit(1 if run.found else 0)


if __name__ == "__main__":
    main()
