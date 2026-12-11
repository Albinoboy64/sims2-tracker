r"""Before-and-after checks for the 3D faces (face3d.py), on a scratch copy of your saves. Read only.

    py tools\face_regress.py hashes <scratch> <out.json> [--code <folder>]
    py tools\face_regress.py sims <scratch> <out.json> [--code <folder>] [--workers N] [--limit N]
    py tools\face_regress.py anims <scratch> <out.json> [--code <folder>] [--workers N]
    py tools\face_regress.py offers <scratch> <out.json> [--code <folder>]
    py tools\face_regress.py compare <before.json> <after.json> [--expect <pattern> ...]

<scratch> is a folder made by tools\scratch_server.py --copy-saves (its data\tracker.db scanned, its game\ the copy).
--code runs another copy of the tracker's code instead of this one (for example an older version unpacked with
git archive), so the "before" file comes from the code as it was.

hashes: the quick set. Eight Sims of Belladonna Cove in four views (face, whole body, Studio's whole body, a formal
outfit), the babies of three couples (three seeds, face and whole body) and four pets in five views.

sims: every Sim in every neighbourhood: their face, their whole body, and each part of it hashed on its own, so a
change shows exactly which Sims and which parts moved.

anims (Studio 1.04): how the game's animations are played, which the other modes barely see. For toddlers,
children, teens, adults and elders of both sexes: every animation the tracker offers (anim_frames), every body pose,
couple pose and furniture pose, Studio's uses, a fixed sample of its moves (every 8th) and its dance library; then
the two-Sim interactions (two pairs of ages), Studio's kid, baby and pet pairs, the face animations, the still
expressions, the pets' expressions and four pets' own animations. Each output is hashed, and a thinned copy of its
frames (every 5th frame, every bone, rounded to 0.1 mm and 0.0001 of a quaternion) goes beside it in
<out.json>.frames.json.gz, so compare can say how far each change moved things.

offers: the lists a player is offered (body poses, animations, couple and furniture poses, Studio's uses, moves and
dances, pets' expressions; two-Sim interactions for two pairs of ages, and Studio's kid, baby and pet pairs) for each
age and sex, each Sim drawn at their own age. compare lists any name gained or
lost, so a change can be proved to take nothing away.

compare: lists every key whose hash differs, new or missing. Keys matching an --expect pattern (a regular
expression) are expected to change and are listed apart; the exit code is 1 if anything else changed.
"""
import argparse
import hashlib
import json
import os
import re
import sys


def _load(code):
    root = os.path.abspath(code) if code else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    import db  # noqa: E402
    import face3d  # noqa: E402
    return db, face3d


STAGE = {"Baby": 5, "Toddler": 0, "Child": 1, "Teen": 2, "Young Adult": 3, "Adult": 3, "Elder": 4}   # (server.FACE3D_STAGE)


def _age(s):
    """The age the tracker's 3D faces pass for this Sim (server.py: their stage, None for adults and elders). Before
    0.72c the tool passed none, so children, toddlers and teens were drawn on the adult head, which the tracker never does."""
    st = STAGE.get(s.get("age"))
    return {} if st in (3, 4, None) else {"age": st}


def _genes(s):
    """A Sim's genes as server.py passes them to face3d (0.72: with their Body Flags, so fat, pregnant and fit Sims are
    drawn as the tracker draws them; older code ignores the extra key)."""
    import face3d
    return dict(s.get("genes") or {}, body=face3d.body_flags(s) if hasattr(face3d, "body_flags") else s.get("body", 0))


def H(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _split(got, out):
    """A drawn result's hash without its expression list, which is the same for every Sim and kept once under its
    own key, so a change to the expressions shows as one line rather than every Sim."""
    if isinstance(got, dict) and "expressions" in got:
        if got["expressions"]:   # (pets have none)
            out["expressions"] = H(got["expressions"])
        got = {k: v for k, v in got.items() if k != "expressions"}
    return H(got)


CACHES = ("face3d_bases.bin", "face3d_index.json", "face3d_packages.json", "face_rig.json", "genetics_catalog.json")


def _setup(scratch, code, own=False):
    """own: the 3D faces' caches in a folder of this process's own (copied from the scratch data folder), so
    workers running side by side never write the same file (one would fail now and then). With --fresh nothing
    is copied: every cache is made again by the code being measured, so a change to what's cached that forgot to
    raise its version still shows."""
    db, face3d = _load(code)
    store = db.Store(os.path.join(scratch, "data", "tracker.db"))
    data = os.path.join(scratch, "data")
    if own:
        import shutil
        import tempfile
        mine = tempfile.mkdtemp(prefix="face_regress_")
        for n in () if os.environ.get("FACE_REGRESS_FRESH") == "1" else CACHES:
            if os.path.exists(os.path.join(data, n)):
                shutil.copy2(os.path.join(data, n), mine)
        data = mine
    p = face3d.Planner(data, lambda: False)
    p.install.ready()
    p.regress_tmp = data if own else None
    return db, face3d, store, p


def _hood_dir(scratch, hood):
    return os.path.join(scratch, "game", "Neighborhoods", hood["id"].split("~")[-1])


def _human(s):
    return not s.get("species") and not s.get("dead")


def _key(out, key):
    """key, or key #2, #3... if two Sims or pets share a name (each is then still checked)."""
    n, k = 1, key
    while k in out:
        n += 1
        k = f"{key} #{n}"
    return k


def hashes(scratch, code):
    db, face3d, store, p = _setup(scratch, code, own=os.environ.get("FACE_REGRESS_FRESH") == "1")
    hood = next(h for h in store.hoods() if "Belladonna" in (h.get("name") or ""))
    sims = store.hood(hood["id"])["sims"]
    hood_dir = _hood_dir(scratch, hood)
    out = {}
    pick = [s for s in sims if s.get("age") in ("Adult", "Elder", "Teen", "Child", "Toddler") and _human(s)][:8]
    for s in pick:
        f = face3d.character_file(hood_dir, s["guid"])
        if not f:
            continue
        for args in [dict(), dict(whole=True), dict(whole=True, studio=True), dict(outfit="formal", oseed=5, whole=True)]:
            key = _key(out, f"{s['first']} {s['last']} {sorted(args.items())}")
            try:
                out[key] = _split(p.sim_face(f, _genes(s), **args, **_age(s)), out)
            except Exception as e:
                out[key] = "error " + type(e).__name__
    couples, seen = [], set()
    for s in sims:
        if not _human(s) or s.get("age") not in ("Adult", "Young Adult") or s["guid"] in seen:
            continue
        pt = next((x for x in sims if x is not s and x.get("family_id") == s.get("family_id") and s.get("family_id")
                   and x.get("age") in ("Adult", "Young Adult") and _human(x) and x.get("gender") != s.get("gender")
                   and x["guid"] not in seen), None)
        if pt:
            seen |= {s["guid"], pt["guid"]}
            couples.append((s, pt) if s.get("gender") == "Female" else (pt, s))
    for a, b in couples[:3]:
        fa, fb = face3d.character_file(hood_dir, a["guid"]), face3d.character_file(hood_dir, b["guid"])
        if not fa or not fb:
            continue
        for seed in (1, 77, 12345):
            for whole in (False, True):
                key = _key(out, f"baby {a['first']}+{b['first']} {seed} {whole}")
                try:
                    out[key] = _split(p.children(fa, fb, _genes(a), _genes(b), seed, whole=whole), out)
                except Exception as e:
                    out[key] = "error " + type(e).__name__
    for s in [x for x in sims if x.get("species") and not x.get("dead")][:4]:
        f = face3d.character_file(hood_dir, s["guid"])
        if not f:
            continue
        for args in [dict(), dict(whole=True), dict(whole=True, stance="sit"), dict(whole=True, stance="down"),
                     dict(whole=True, anim=(face3d.PET_ANIM_KEYS or [""])[0])]:
            key = _key(out, f"pet {s['first']} {sorted(args.items())}")
            try:
                out[key] = _split(p.pet_face(f, **args), out)
            except Exception as e:
                out[key] = "error " + type(e).__name__
    return out


def _parts(prefix, face, out):
    """Each part of a drawn Sim hashed on its own: the head's points, normals and textures, and every body part."""
    if not isinstance(face, dict):
        out[prefix] = H(face)
        return
    for k, v in face.items():
        if k in ("parts", "body") and isinstance(v, list):
            for i, part in enumerate(v):
                name = part.get("name") or part.get("mesh") or str(i) if isinstance(part, dict) else str(i)
                out[f"{prefix} {k}:{name}#{i}"] = H(part)
        else:
            out[f"{prefix} {k}"] = H(v)


def _one_hood(job):
    scratch, code, hood_id, limit = job
    db, face3d, store, p = _setup(scratch, code, own=True)
    try:
        return _hood_sims(scratch, face3d, store, p, hood_id, limit)
    finally:
        import shutil
        shutil.rmtree(p.regress_tmp, ignore_errors=True)


def _hood_sims(scratch, face3d, store, p, hood_id, limit):
    hood = next(h for h in store.hoods() if h["id"] == hood_id)
    hood_dir = _hood_dir(scratch, hood)
    out = {}
    sims = [s for s in store.hood(hood_id)["sims"] if _human(s)]
    for s in sims[:limit] if limit else sims:
        f = face3d.character_file(hood_dir, s["guid"])
        if not f:
            continue
        tag = f"{hood.get('name') or hood_id} | {s['first']} {s['last']} ({s.get('age')}) {s['guid']}"
        for view, args in (("face", {}), ("whole", {"whole": True})):
            try:
                face = p.sim_face(f, _genes(s), **args, **_age(s))["face"]
                _parts(f"{tag} {view}", face, out)
            except Exception as e:
                out[f"{tag} {view}"] = "error " + type(e).__name__
    return out


def sims(scratch, code, workers, limit):
    db, _ = _load(code)
    store = db.Store(os.path.join(scratch, "data", "tracker.db"))
    jobs = [(scratch, code, h["id"], limit) for h in store.hoods()]
    out = {}
    if workers <= 1:
        for j in jobs:
            out.update(_one_hood(j))
    else:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(min(workers, len(jobs))) as pool:
            for part in pool.imap_unordered(_one_hood, jobs):
                out.update(part)
    return out


AGES = ((0, "toddler"), (1, "child"), (2, "teen"), (3, "adult"), (4, "elder"))
MOVE_SAMPLE = 8   # (anims) every 8th of Studio's moves, sorted by name: a fixed sample, about 60 per age and sex


def _studio(code):
    """Studio's server module, or None where the Studio folder isn't there (its parts are then left out)."""
    try:
        from studio import studio_server
        return studio_server
    except ImportError:
        return None


def _thin(o):
    """A compact copy of an output's movement for compare --size: every anim_frames-style record ({"frames", "bones",
    "data"}) cut to every 5th frame, and every pose ({bone: (q, t)}) kept, numbers rounded to 0.0001."""
    import base64
    import struct
    if isinstance(o, dict):
        if {"frames", "bones", "data"} <= o.keys() and isinstance(o.get("data"), str):
            raw = base64.b64decode(o["data"])
            v = struct.unpack("<%df" % (len(raw) // 4), raw)
            nb, per = len(o["bones"]), 7
            if o["frames"] and len(v) == o["frames"] * nb * per:
                rows = []
                for f in range(0, o["frames"], 5):
                    base = f * nb * per
                    rows.append([round(x, 4) for x in v[base:base + nb * per]])
                return {"bones": o["bones"], "every5": rows}
        if o and all(isinstance(k, int) for k in o) and all(isinstance(x, (list, tuple)) and len(x) == 2 for x in o.values()):
            return {"pose": {str(k): [round(c, 4) for part in x for c in part] for k, x in sorted(o.items())}}
        return {k: _thin(x) for k, x in o.items() if not (isinstance(x, (int, float, str)) or x is None)}
    if isinstance(o, (list, tuple)):
        return [_thin(x) for x in o]
    return None


def _rec(out, frames, key, fn):
    key = _key(out, key)
    try:
        got = fn()
    except Exception as e:   # noqa: BLE001 - every failure is recorded and listed by compare
        out[key] = "error " + type(e).__name__
        return
    if got is None:
        out[key] = "none"
        return
    if hasattr(got, "key") and isinstance(got, dict):   # (a BodyPose: its bones, not its cache name)
        got = dict(got)
    out[key] = H(got)
    t = _thin(got)
    if t:
        frames[key] = t


def _one_age(job):
    scratch, code, age, sex = job
    db, face3d, store, p = _setup(scratch, code, own=True)
    ss = _studio(code)
    out, frames = {}, {}
    tag = "%d%s" % (age, sex)
    for k in face3d.ANIM_KEYS:
        _rec(out, frames, f"anim {tag} {k}", lambda k=k: (lambda r: face3d.anim_frames(*r) if r else None)(p._anim(age, sex, k)))
    for k in face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS:
        _rec(out, frames, f"pose {tag} {k}", lambda k=k: p._stance(age, sex, k))
    if age in (2, 3, 4):
        for k in face3d.COUPLE_STANCE_KEYS:
            _rec(out, frames, f"couple {tag} {k}", lambda k=k: p._stance(age, sex, k))
            other = 2 if age != 2 else 3
            _rec(out, frames, f"couple {tag} {k} with {other}", lambda k=k: p._stance(age, sex, k, partner=other))
    if ss:
        for k, _, _ in ss.uses_for(p, age, sex):
            _rec(out, frames, f"use {tag} {k}", lambda k=k: ss.use_pose(p, age, sex, k))
        for row in sorted(ss.moves_for(p, age, sex))[::MOVE_SAMPLE]:
            _rec(out, frames, f"move {tag} {row[0]}", lambda n=row[0]: ss.move_anim(p, age, sex, n))
        try:
            lib = ss.dance_library(p, age, sex)
        except Exception as e:   # noqa: BLE001
            out[f"dances {tag}"] = "error " + type(e).__name__
            lib = None
        for c in (lib or {}).get("clips", []):
            out[_key(out, f"dance {tag} {c.get('key')}")] = H(c)
    return out, frames


def _the_rest(job):
    """The two-Sim interactions, Studio's kid, baby and pet pairs, the face animations and the expressions."""
    scratch, code = job
    db, face3d, store, p = _setup(scratch, code, own=True)
    ss = _studio(code)
    out, frames = {}, {}
    for entry in face3d.PAIRS:
        k = entry[0]
        for a, b in (((3, "f"), (3, "m")), ((2, "f"), (4, "m"))):
            _rec(out, frames, f"pair {k} {a[0]}{a[1]}+{b[0]}{b[1]}", lambda k=k, a=a, b=b: p.pair(a[0], a[1], b[0], b[1], k))
    for entry in face3d.FACE_ANIMS:
        _rec(out, frames, f"faceanim {entry[0]}", lambda k=entry[0]: p.face_anim(k))
    for name, shape in sorted((p.expressions() or {}).items()):
        out[f"expression {name}"] = H(shape)
    # the pets' own poses and animations (four pets of Belladonna Cove, as hashes picks them)
    hood = next((h for h in store.hoods() if "Belladonna" in (h.get("name") or "")), None)
    if hood:
        hood_dir = _hood_dir(scratch, hood)
        for s in [x for x in store.hood(hood["id"])["sims"] if x.get("species") and not x.get("dead")][:4]:
            f = face3d.character_file(hood_dir, s["guid"])
            if not f:
                continue
            for k in face3d.PET_ANIM_KEYS:
                _rec(out, frames, f"petanim {s['first']} {k}", lambda f=f, k=k: (lambda r: r.get("face", r) if isinstance(r, dict) else r)(p.pet_face(f, whole=True, anim=k)))
    if ss:
        for entry in ss.KID_PAIRS:
            k, kind = entry[0], entry[2]
            ages = ss.KID_KINDS.get(kind)
            if not ages:
                continue
            a, b = ages[0][-1] if 3 in ages[0] else ages[0][0], ages[1][0]
            _rec(out, frames, f"kidpair {k} {a}+{b}", lambda k=k, a=a, b=b: ss.kid_pair(p, k, a, "f", b, "m"))
        for entry in ss.PET_PAIRS:
            for letter in entry[2]:
                _rec(out, frames, f"petpair {entry[0]} {letter}", lambda k=entry[0], l=letter: ss.pet_pair(p, k, 3, "f", l))
        try:
            pe = ss.pet_expressions(p)
        except Exception as e:   # noqa: BLE001
            pe, out["pet expressions"] = {}, "error " + type(e).__name__
        for letter, rows in sorted(pe.items()):
            for row in rows:
                out[_key(out, f"petface {letter} {row[0]}")] = H(row)
    return out, frames


def anims(scratch, code, workers):
    jobs = [(scratch, code, a, s) for a, _ in AGES for s in "fm"]
    out, frames = {}, {}
    parts = []
    if workers <= 1:
        parts = [_one_age(j) for j in jobs] + [_the_rest((scratch, code))]
    else:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(min(workers, len(jobs) + 1)) as pool:
            rest = pool.apply_async(_the_rest, ((scratch, code),))
            parts = list(pool.imap_unordered(_one_age, jobs)) + [rest.get()]
    for o, f in parts:
        out.update(o)
        frames.update(f)
    return out, frames


def offers(scratch, code):
    db, face3d, store, p = _setup(scratch, code)
    ss = _studio(code)
    out = {}
    for age, name in AGES:
        for sex in "fm":
            tag = f"{name} {sex}"
            out[f"poses {tag}"] = sorted(p.stances(age, sex))
            out[f"animations {tag}"] = sorted(p.animations(age, sex))
            out[f"furniture {tag}"] = sorted(k for k in face3d.OBJECT_POSE_KEYS if p._stance(age, sex, k))
            if age in (2, 3, 4):
                out[f"couple poses {tag}"] = sorted(k for k in face3d.COUPLE_STANCE_KEYS if p._stance(age, sex, k))
            if ss:
                out[f"uses {tag}"] = sorted(k for k, _, _ in ss.uses_for(p, age, sex))
                out[f"moves {tag}"] = sorted(r[0] for r in ss.moves_for(p, age, sex))
                out[f"dances {tag}"] = sorted(c.get("key") for c in (ss.dance_library(p, age, sex) or {}).get("clips", []))
    for a, b in (((3, "f"), (3, "m")), ((2, "f"), (4, "m"))):
        out[f"two-Sim interactions {a[0]}{a[1]}+{b[0]}{b[1]}"] = sorted(e[0] for e in face3d.PAIRS if p.pair(a[0], a[1], b[0], b[1], e[0]))
    if ss:
        out["pet expressions"] = sorted(f"{l} {r[0]}" for l, rows in ss.pet_expressions(p).items() for r in rows)
        kids = []
        for e in ss.KID_PAIRS:
            ages = ss.KID_KINDS.get(e[2])
            if ages:
                x, y = ages[0][-1] if 3 in ages[0] else ages[0][0], ages[1][0]
                kids += [f"{e[0]} {x}+{y}"] if ss.kid_pair(p, e[0], x, "f", y, "m") else []
        out["kid and baby pairs"] = sorted(kids)
        out["pet pairs"] = sorted(f"{e[0]} {l}" for e in ss.PET_PAIRS for l in e[2] if ss.pet_pair(p, e[0], 3, "f", l))
    return out


def _sizes(before, after, keys):
    """{key: (largest move in mm, largest turn in degrees)} between two thinned frame files, for changed keys."""
    import gzip
    import math

    def load(path):
        try:
            with gzip.open(path + ".frames.json.gz", "rt") as f:
                return json.load(f)
        except OSError:
            return None
    a, b = load(before), load(after)
    if a is None or b is None:
        return {}

    def walk(x, y, acc):
        if isinstance(x, dict) and isinstance(y, dict):
            if "every5" in x and "every5" in y and x.get("bones") == y.get("bones"):
                for ra, rb in zip(x["every5"], y["every5"]):
                    for i in range(0, min(len(ra), len(rb)), 7):
                        _pair(ra[i:i + 7], rb[i:i + 7], acc)
            elif "pose" in x and "pose" in y:
                for n in x["pose"].keys() & y["pose"].keys():
                    _pair(x["pose"][n], y["pose"][n], acc)
            else:
                for k in x.keys() & y.keys():
                    walk(x[k], y[k], acc)
        elif isinstance(x, list) and isinstance(y, list):
            for u, v in zip(x, y):
                walk(u, v, acc)

    def _pair(u, v, acc):
        acc[0] = max(acc[0], 1000 * math.dist(u[4:7], v[4:7]))
        dot = min(1.0, abs(sum(p * q for p, q in zip(u[:4], v[:4]))))
        acc[1] = max(acc[1], math.degrees(2 * math.acos(dot)))
    out = {}
    for k in keys:
        if k in a and k in b:
            acc = [0.0, 0.0]
            walk(a[k], b[k], acc)
            out[k] = acc
    return out


def compare(before, after, expect):
    a, b = json.load(open(before)), json.load(open(after))
    pats = [re.compile(x) for x in expect or []]
    changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    gone, new = sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())
    exp = [k for k in changed if any(p.search(k) for p in pats)]
    other = [k for k in changed if k not in exp]
    sims_moved = sorted({k.split(" face")[0].split(" whole")[0] for k in other})
    print(f"{len(a)} before, {len(b)} after: {len(changed)} changed ({len(exp)} expected), {len(gone)} missing, {len(new)} new")
    size = _sizes(before, after, changed)
    for title, keys in (("Unexpected changes", other), ("Expected changes", exp), ("Missing", gone), ("New", new)):
        if keys:
            print(f"\n{title} ({len(keys)}):")
            for k in keys[:200]:
                extra = ""
                if k in size:
                    extra = "  (moved up to %.1f mm, turned up to %.2f degrees)" % tuple(size[k])
                if isinstance(a.get(k), list) and isinstance(b.get(k), list):   # (offers: what was gained or lost)
                    lost, got = sorted(set(a[k]) - set(b[k])), sorted(set(b[k]) - set(a[k]))
                    extra = "  lost: %s; gained: %s" % (", ".join(map(str, lost)) or "none", ", ".join(map(str, got)) or "none")
                print("  " + k + extra)
            if len(keys) > 200:
                print(f"  ... and {len(keys) - 200} more")
    # (0.72c) an output that failed in both runs compares as unchanged: listed, so a failure can't pass unseen
    errs = sorted(k for k in a.keys() & b.keys() if str(a[k]).startswith("error") or str(b[k]).startswith("error"))
    if errs:
        print(f"\nFailed to draw ({len(errs)}; before -> after):")
        for k in errs[:200]:
            print(f"  {k}: {a[k] if str(a[k]).startswith('error') else 'drawn'} -> {b[k] if str(b[k]).startswith('error') else 'drawn'}")
    if other:
        print(f"\n{len(sims_moved)} Sims or outputs changed unexpectedly.")
    return 1 if other or gone else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("hashes", "sims", "anims", "offers", "compare"))
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--code")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--expect", action="append")
    ap.add_argument("--fresh", action="store_true", help="make every 3D cache again (see _setup)")
    x = ap.parse_args()
    if x.fresh:
        os.environ["FACE_REGRESS_FRESH"] = "1"   # (spawned workers see it too)
    if x.mode == "compare":
        sys.exit(compare(x.a, x.b, x.expect))
    frames = None
    if x.mode == "anims":
        out, frames = anims(x.a, x.code, x.workers)
    elif x.mode == "offers":
        out = offers(x.a, x.code)
    else:
        out = hashes(x.a, x.code) if x.mode == "hashes" else sims(x.a, x.code, x.workers, x.limit)
    with open(x.b, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    if frames is not None:
        import gzip
        with gzip.open(x.b + ".frames.json.gz", "wt") as f:
            json.dump(frames, f, separators=(",", ":"), sort_keys=True)
    print(len(out), "outputs hashed;", sum(1 for v in out.values() if str(v).startswith("error")), "errors;",
          sum(1 for v in out.values() if v == "none"), "not available")


if __name__ == "__main__":
    main()
