r"""Makes studio\web\face_points_model.json: the photo fit's learned mapping from MediaPipe's face points to
Create-a-Sim's sliders (0.67a).

    <python with numpy> -B tools\make_face_points_model.py <scratch folder> [--name pts] [--lam 3000] [--use photo,game]

Why: the ground-truth test (studio\STAGE_LEDGER.md, 0.67a) showed the face points follow a Sim's face shape only
weakly and not additively, so fitting them as head-point moves recovers almost nothing. A mapping learned from drawn
faces, where the right answer is known, does better.

Input: the training drawings `StudioBench.pointsData({name, photo, hoods})` saved in the scratch tracker's bench
folder (<scratch>\data\studio\bench): `<name>-ref-<sex>` (the plain head's points), `<name>-photo-*` (photo Sims with
known sliders and templates) and `<name>-game-*` (game Sims of other neighbourhoods; their stored faces are read
from the scratch copy of the saves, <scratch>\game). Strangetown's Sims are the ground-truth test's, so they should
not be among the game drawings.

Each drawing's answer is the closest face the photo fit's sliders alone can make (each -1..1, its own scale on each
side, as the game draws them), worked out from the game's face model. Features: the face points laid on the plain
head's (turn, size and place taken out; the page's `lay`), their moves in its pixels. A ridge regression per sex;
the page computes the same (scene.js `pointsFeatures`, `pointsApply`). Written as float32, base64.

Measuring only (the photo judges didn't confirm it on real photos), so the file isn't kept in the repo: make it here
when the bench's `lmReg` or `lmAim` options are wanted. The settings measured best on game Sims: `--lam 30
--game-weight 30`.

Needs numpy, so it runs with a Python that has it (any 3.12+ with numpy; the tracker's own Python has none). It reads
only the scratch copy and writes only the model file.
"""
import argparse
import base64
import glob
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))


def lay(Q, R):
    """Q laid on R: the turn, size and shift that fit best (as the page's lay, by least squares)."""
    mq, mr = Q.mean(0), R.mean(0)
    a, b = Q - mq, R - mr
    U, S, Vt = np.linalg.svd(a.T @ b)
    d = np.sign(np.linalg.det(U @ Vt))
    D = np.diag([1.0, 1.0, d])
    R3 = U @ D @ Vt
    s = (S * np.diag(D)).sum() / (a * a).sum()
    return s * a @ R3 + mr


def features(L, ref):
    return (lay(np.asarray(L, dtype=float)[:len(ref)], ref) - ref).ravel()


def closest(C_pos, C_neg, Y, iters=3000):
    """Each row of Y (offsets, flattened) as the closest sum of the sliders' columns, each slider -1..1 (its plus and
    minus sides are separate columns, as the game scales them separately). Projected FISTA on all rows at once."""
    C = np.hstack([C_pos, C_neg])
    G = C.T @ C
    G = G + 1e-6 * np.trace(G) / G.shape[0] * np.eye(G.shape[0])
    B = Y @ C
    step = 1.0 / np.linalg.eigvalsh(G).max()
    x = np.zeros((len(Y), C.shape[1]))
    z, t = x.copy(), 1.0
    for _ in range(iters):
        xn = np.clip(z - (z @ G - B) * step, 0.0, 1.0)
        tn = (1 + np.sqrt(1 + 4 * t * t)) / 2
        z, x, t = xn + (t - 1) / tn * (xn - x), xn, tn
    n = C_pos.shape[1]
    return x[:, :n] - x[:, n:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scratch")
    ap.add_argument("--name", default="pts")
    ap.add_argument("--lam", type=float, default=3000.0)
    ap.add_argument("--use", default="photo,game")
    ap.add_argument("--game-weight", type=float, default=1.0, help="how much each game Sim drawing counts against a photo Sim's")
    ap.add_argument("--out", default=os.path.join(HERE, "studio", "web", "face_points_model.json"))
    a = ap.parse_args()
    use = set(a.use.split(","))
    bench = os.path.join(a.scratch, "data", "studio", "bench")
    import face_regress
    import studio.studio_server as ss
    _db, f3, _store, planner = face_regress._setup(a.scratch, None, own=True)
    try:
        from ts2gen import genetics as G
        gf = planner.game_faces()
        rig, _ = planner.rig()
        sliders = sorted(k for k in gf.names_sliders if re.fullmatch(ss.SLIDER, k) and k not in ss.NOT_FITTED)
        load = lambda pat: [it for fn in sorted(glob.glob(os.path.join(bench, pat))) for it in json.load(open(fn, encoding="utf-8"))["items"]]
        b64 = lambda v: base64.b64encode(np.asarray(v, dtype="<f4").tobytes()).decode()
        out = {"made": "tools/make_face_points_model.py from drawn faces (photo Sims with known sliders and templates; "
                       "game Sims of other neighbourhoods)", "lam": a.lam, "sexes": {}}
        for sex in ("m", "f"):
            ref = np.array(json.load(open(os.path.join(bench, f"{a.name}-ref-{sex}.json"), encoding="utf-8"))["L"], dtype=float)
            flat = lambda w: np.array([x for d in gf.project(w, 3, sex) for x in d])
            Cp = np.array([flat({n: 1.0}) for n in sliders]).T
            Cn = np.array([flat({n: -1.0}) for n in sliders]).T
            X, Y, count, wt = [], [], {}, []
            if "photo" in use:
                its = [it for it in load(f"{a.name}-photo-{sex}-*.json") if len(it["L"]) >= len(ref)]
                if its:
                    X += [features(it["L"], ref) for it in its]
                    Y += list(closest(Cp, Cn, np.array([flat(it["fit"]) for it in its])))
                    count["photo"] = len(its)
                    wt += [1.0] * len(its)
            if "game" in use:
                s01 = 1 if sex == "f" else 0
                base = np.array(rig["vertexBase"]["3|%d|0|0" % s01]).ravel()
                stored, its = {}, []
                for it in load(f"{a.name}-game-*.json"):
                    if it.get("sex") != sex or len(it["L"]) < len(ref):
                        continue
                    key = (it["hood"], it["guid"])
                    if key not in stored:
                        stored[key] = None
                        f = f3.character_file(os.path.join(a.scratch, "game", "Neighborhoods", it["hood"].split("~")[-1]), it["guid"])
                        try:
                            for t, g, i, i2, off, size, comp in f3._package_index(f):
                                if t == f3.T_LXNR:
                                    faces = G.parent_faces(f3.read_res(f, off, size, comp), rig)
                                    if (3, s01) in faces:
                                        stored[key] = np.array(faces[(3, s01)]).ravel() - base
                                    break
                        except (OSError, ValueError, TypeError):
                            pass
                    if stored[key] is not None:
                        its.append(it)
                if its:
                    X += [features(it["L"], ref) for it in its]
                    Y += list(closest(Cp, Cn, np.array([stored[(it["hood"], it["guid"])] for it in its])))
                    count["game"] = len(its)
                    wt += [a.game_weight] * len(its)
            X, Y, wt = np.array(X), np.array(Y), np.array(wt)[:, None]
            mx, sx, my = X.mean(0), X.std(0) + 1e-9, (wt * Y).sum(0) / wt.sum()
            A = (X - mx) / sx
            W = np.linalg.solve((wt * A).T @ A + a.lam * np.eye(A.shape[1]), (wt * A).T @ (Y - my))
            out["sexes"][sex] = {"names": sliders, "drawings": count, "ref": b64(ref.ravel()), "mx": b64(mx), "sx": b64(sx), "my": b64(my), "W": b64(W)}
            print(sex, count, flush=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, separators=(",", ":"))
            f.write("\n")
        print("wrote", a.out, os.path.getsize(a.out) // 1024, "KB")
    finally:
        import shutil
        shutil.rmtree(planner.regress_tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
