r"""The other-age test (M1): how well a face fitted at one age predicts the faces the game stored for the others.

    py tools\face_other_age.py <Neighborhoods folder> [<more>...] [--out report.json] [--workers N] [--limit N]

Read only. Every Sim's character file keeps the game's own face for every age and both sexes (resource
0xCCCEF852). For each human Sim the stored adult face of their own sex is fitted, then the other nine keys
(toddler, child, teen, elder for both sexes, and the adult of the other sex; babies are left out, as the game's
baby faces are plain apart from leftovers) are predicted two ways and compared with what the game stored:

  old: the tracker's FaceModel (settings, then project with its size-scaled columns and neck fade), what a Sim
       without stored shapes gets today. An elder woman gets no made face from it (her head has other points),
       so her old error is that of the plain head.
  new: GameFaces, the game's own formula (STUDIO_DATA.md section 7).

Errors are root mean square per point in millimetres over the whole head. Results are grouped: Sims whose adult
face the game's templates and sliders make (adult R^2 >= 0.999 with the new model), Sims they make only partly
(premade and born Sims mostly), and Sims whose other ages are all plain (the game built only their adult face).
The game-exact check (A7) is the first group's count within 0.1 mm on all nine keys.
"""
import argparse
import glob
import json
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

KEYS = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1), (4, 0), (4, 1)]
_P = {}


CACHES = ("face3d_bases.bin", "face3d_index.json", "face3d_packages.json", "face_rig.json")


def _planner(data):
    if "p" not in _P:
        import face3d
        import shutil
        import tempfile
        mine = tempfile.mkdtemp(prefix="w", dir=os.environ.get("FACE_OTHER_AGE_TMP") or None)   # (0.72c: each worker its own cache folder, so two never write one file)
        for n in CACHES:
            if os.path.exists(os.path.join(data, n)):
                shutil.copy2(os.path.join(data, n), mine)
        p = face3d.Planner(mine, lambda: False)
        p.install.ready()
        _P["p"], _P["f3"] = p, face3d
        _P["gf"], (_P["rig"], _) = p.game_faces(), p.rig()
    return _P["p"], _P["f3"], _P["gf"], _P["rig"]


def _rms(a, b):
    return 1000 * math.sqrt(sum(math.dist(u, v) ** 2 for u, v in zip(a, b)) / len(a))


def _one_folder(job):
    folder, data, limit = job
    from ts2gen import genetics as G
    p, f3, gf, rig = _planner(data)
    out = []
    files = sorted(glob.glob(os.path.join(folder, "Characters", "*.package")))
    for f in files[:limit] if limit else files:
        try:
            faces = None
            for t, g, i, i2, off, size, comp in f3._package_index(f):
                if t == f3.T_LXNR:
                    faces = G.parent_faces(f3.read_res(f, off, size, comp), rig)
                    break
            if not faces:
                continue
            info = f3.character_info(f)
            if not info["sex"]:
                continue
            s01 = 1 if info["sex"] == "f" else 0
            base = lambda a, s: rig["vertexBase"]["%d|%d|0|0" % (a, s)]
            offs = {k: [[x - y for x, y in zip(v, b)] for v, b in zip(faces[k], base(*k))] for k in faces}
            y = offs.get((3, s01))
            if not y:
                continue
            yy = math.fsum(c * c for v in y for c in v)
            if yy < 1e-10:
                continue
            w_new = gf.fit(y, 3, s01)
            fit_new = gf.project(w_new, 3, s01)
            r2 = 1 - sum(math.dist(u, v) ** 2 for u, v in zip(fit_new, y)) / yy
            sex = info["sex"]
            w_old = p.model.settings(sex, y, 3)
            plain_others = all(math.fsum(c * c for v in offs[k] for c in v) < 1e-10 for k in KEYS
                               if k != (3, s01) and k in offs)
            row = {"file": os.path.relpath(f, os.path.dirname(folder)), "sex": sex, "r2": round(r2, 5),
                   "plain_others": plain_others, "keys": {}}
            for k in KEYS:
                if k == (3, s01) or k not in offs:
                    continue
                st = offs[k]
                new = gf.project(w_new, *k)
                ksex = "f" if k[1] else "m"
                href = p.model.head(k[0], ksex)
                old_off = p.model.project(w_old, k[0], ksex)
                if href and len(old_off) == len(st):
                    old = [[o * c for o in oo] for oo, c in zip(old_off, f3.neck_weights(href))]
                    made = True
                else:
                    old, made = [[0.0, 0.0, 0.0]] * len(st), False
                row["keys"]["%d|%d" % k] = [round(_rms(old, st), 4), round(_rms(new, st), 4), made]
            out.append(row)
        except Exception as e:   # a damaged or odd file: listed, never fatal
            out.append({"file": f, "error": "%s: %s" % (type(e).__name__, e)})
    return out


def _group(r):
    if r.get("error"):
        return "unreadable"
    if r["plain_others"]:
        return "adult keys only"
    return "made by templates and sliders" if r["r2"] >= 0.999 else "made only partly (premade or born)"


def report(rows):
    groups = {}
    for r in rows:
        groups.setdefault(_group(r), []).append(r)
    res = {}
    for g, rs in sorted(groups.items()):
        if g == "unreadable":
            res[g] = {"n": len(rs)}
            continue
        per = {}
        for k in ["%d|%d" % k for k in KEYS]:
            vals = [r["keys"][k] for r in rs if k in r["keys"]]
            if not vals:
                continue
            o, n = [v[0] for v in vals], [v[1] for v in vals]
            per[k] = {"n": len(vals), "old_median_mm": round(statistics.median(o), 4),
                      "new_median_mm": round(statistics.median(n), 4),
                      "old_within_0.1": sum(x <= 0.1 for x in o), "new_within_0.1": sum(x <= 0.1 for x in n),
                      "new_worse_by_over_0.1": sum(b - a > 0.1 for a, b in zip(o, n)),
                      "old_not_made": sum(not v[2] for v in vals)}
        full = [r for r in rs if len(r["keys"]) == len(per)]   # (0.72c: only Sims with every key the group has count as all within)
        all9 = sum(all(v[1] <= 0.1 for v in r["keys"].values()) for r in full)
        res[g] = {"n": len(rs), "all_keys_within_0.1_new": all9, "with_every_key": len(full),
                  "all_keys_within_0.1_old": sum(all(v[0] <= 0.1 for v in r["keys"].values()) for r in full),
                  "keys": per}
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folders", nargs="+", help="Neighborhoods folders (read only)")
    ap.add_argument("--data", required=True, help="a scratch data folder for the face caches")
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--limit", type=int, default=0)
    x = ap.parse_args()
    hoods = [h for f in x.folders for h in sorted(glob.glob(os.path.join(f, "*")))
             if os.path.isdir(os.path.join(h, "Characters"))]
    jobs = [(h, x.data, x.limit) for h in hoods]
    import shutil
    import tempfile
    os.environ["FACE_OTHER_AGE_TMP"] = tmp = tempfile.mkdtemp(prefix="face_other_age_")   # (the workers' cache copies, removed at the end)
    rows = []
    if x.workers <= 1:
        for j in jobs:
            rows += _one_folder(j)
    else:
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(min(x.workers, len(jobs))) as pool:
            for part in pool.imap_unordered(_one_folder, jobs):
                rows += part
    shutil.rmtree(tmp, ignore_errors=True)
    res = report(rows)
    for g, v in res.items():
        print("%s: %d Sims" % (g, v["n"]), "" if "keys" not in v else
              "(all nine keys within 0.1 mm: new %d, old %d)" % (v["all_keys_within_0.1_new"], v["all_keys_within_0.1_old"]))
        for k, s in v.get("keys", {}).items():
            print("   %s n=%d  old %.3f mm  new %.3f mm  within 0.1: old %d new %d  new worse >0.1: %d  old not made: %d" % (
                k, s["n"], s["old_median_mm"], s["new_median_mm"], s["old_within_0.1"], s["new_within_0.1"],
                s["new_worse_by_over_0.1"], s["old_not_made"]))
    if x.out:
        with open(x.out, "w") as f:
            json.dump({"report": res, "rows": rows}, f, indent=1)


if __name__ == "__main__":
    main()
