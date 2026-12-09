r"""Before-and-after checks for the 3D faces (face3d.py), on a scratch copy of your saves. Read only.

    py tools\face_regress.py hashes <scratch> <out.json> [--code <folder>]
    py tools\face_regress.py sims <scratch> <out.json> [--code <folder>] [--workers N] [--limit N]
    py tools\face_regress.py compare <before.json> <after.json> [--expect <pattern> ...]

<scratch> is a folder made by tools\scratch_server.py --copy-saves (its data\tracker.db scanned, its game\ the copy).
--code runs another copy of the tracker's code instead of this one (for example an older version unpacked with
git archive), so the "before" file comes from the code as it was.

hashes: the quick set. Eight Sims of Belladonna Cove in four views (face, whole body, Studio's whole body, a formal
outfit), the babies of three couples (three seeds, face and whole body) and four pets in five views.

sims: every Sim in every neighbourhood: their face, their whole body, and each part of it hashed on its own, so a
change shows exactly which Sims and which parts moved.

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


def compare(before, after, expect):
    a, b = json.load(open(before)), json.load(open(after))
    pats = [re.compile(x) for x in expect or []]
    changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    gone, new = sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())
    exp = [k for k in changed if any(p.search(k) for p in pats)]
    other = [k for k in changed if k not in exp]
    sims_moved = sorted({k.split(" face")[0].split(" whole")[0] for k in other})
    print(f"{len(a)} before, {len(b)} after: {len(changed)} changed ({len(exp)} expected), {len(gone)} missing, {len(new)} new")
    for title, keys in (("Unexpected changes", other), ("Expected changes", exp), ("Missing", gone), ("New", new)):
        if keys:
            print(f"\n{title} ({len(keys)}):")
            for k in keys[:200]:
                print("  " + k)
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
    ap.add_argument("mode", choices=("hashes", "sims", "compare"))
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
    out = hashes(x.a, x.code) if x.mode == "hashes" else sims(x.a, x.code, x.workers, x.limit)
    with open(x.b, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print(len(out), "outputs hashed;", sum(1 for v in out.values() if str(v).startswith("error")), "errors")


if __name__ == "__main__":
    main()
