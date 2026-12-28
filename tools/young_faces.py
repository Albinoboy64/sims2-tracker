"""Makes studio/web/photo_young.json: how a child's face differs from a grown-up's, point by point (646, 28 Dec 2026).

    python -B tools/young_faces.py <points.json> <human_face_norms.json> [out.json]

points.json: {"m": {"P": [...], "L": [...]}, "f": ...}, StudioScene.photoGrownPoints for a man's and a woman's photo fitted as a child's on
a scratch tracker: the average grown-up as MediaPipe's 468 face points on the game's plain head (P, null where the averages have none; L, the
plain head's own). human_face_norms.json: the published means by age and sex (3D Facial Norms, Weinberg and others 2016), from the
anthropometry notes. No photo of a child is used to make it. The same photos were used to choose how smooth it is (`smooth`, of four tried):
it agrees with the change they show by 0.76 for boys and 0.74 for girls, and leaves about a third less difference than a grown-up's face does.

The child is the grown-up moved as little and as smoothly as gives the published child's measurements (5 to 11), each as a share of the
grown-up's of the same sex. Needs numpy and scipy, which the tracker doesn't: run it with a Python that has them."""
import json, sys
import numpy as np
from scipy.optimize import least_squares

# the published measurements that show from the front, as MediaPipe's points, and how far each is to be trusted. The nose's and ears' depths are
# left out: the face model reads a child's face as deep as a grown-up's. Checked, not fitted, on 167 photos of children and 155 of grown-ups
# (FairFace, ages 3 to 9 and 20 to 39): their widths and heights differ much as published (0.03 apart on average), their depths hardly at all.
PAIRS = {"ex-ex": (33, 263, 1), "en-en": (133, 362, 1), "en-ex_r": (133, 33, 1), "en-ex_l": (362, 263, 1), "al-al": (64, 294, 1), "ch-ch": (61, 291, 1), "cph-cph": (37, 267, 1),
         "n-sn": (168, 2, 1), "n-gn": (168, 152, 1), "sn-gn": (2, 152, 1), "n-sto": (168, 13, 1), "sn-ls": (2, 0, 1), "sn-sto": (2, 13, 1), "ls-sto": (0, 13, 0.5), "sto-li": (14, 17, 0.5),
         "li-sl": (17, 18, 0.5), "sto-sl": (14, 18, 1), "zy-zy": (234, 454, 1), "go-go": (172, 397, 1)}
CHILD, GROWN = "child_5-11.9y", "adult_18-29.9y"


def whole(P, L):
    """Every point of the average grown-up: where the averages have none, the plain head's own, moved as the points round it are."""
    have = [k for k in range(468) if P[k]]
    move = np.array([np.subtract(P[k], L[k]) for k in have]); out = np.array(L, float)
    for k in range(468):
        if P[k]:
            out[k] = P[k]; continue
        d = np.linalg.norm(np.array([L[j] for j in have]) - L[k], axis=1); near = np.argsort(d)[:6]; w = 1 / (d[near] + 2)
        out[k] += (w[:, None] * move[near]).sum(0) / w.sum()
    return out


def child(A, norms, smooth=30.0, small=1.0):
    r = np.array([norms[CHILD][m][0] / norms[GROWN][m][0] for m in PAIRS])
    wide = np.linalg.norm(A[454] - A[234]); X = A[:, :2] / wide   # (across and down)
    d = np.linalg.norm(X[:, None] - X[None], axis=2); near = np.argsort(d, axis=1)[:, 1:9]
    rows = np.eye(468)
    for k in range(468):
        rows[k, near[k]] -= 1 / 8   # (each point's shift against its neighbours')
    i, j, w = (np.array(v) for v in zip(*PAIRS.values())); far = np.linalg.norm(X[i] - X[j], axis=1)

    def off(v):   # (the last number: how much smaller a child's face is all over, left out of the answer, as only its shape is wanted)
        D = v[:-1].reshape(468, 2); Y = X + D
        return np.concatenate([30 * w * (np.linalg.norm(Y[i] - Y[j], axis=1) / far - r * v[-1]) * np.sqrt(far), smooth * (rows @ D).ravel(), small * D.ravel()])
    s = least_squares(off, np.r_[np.zeros(468 * 2), 1.0], method="trf", tr_solver="lsmr", max_nfev=60)
    D = s.x[:-1].reshape(468, 2); Y = X + D
    return D, {m: (round(float(r[n] * s.x[-1]), 3), round(float(np.linalg.norm(Y[a] - Y[b]) / np.linalg.norm(X[a] - X[b])), 3)) for n, (m, (a, b, _)) in enumerate(PAIRS.items())}


if __name__ == "__main__":
    pts, norms = json.load(open(sys.argv[1], encoding="utf-8")), json.load(open(sys.argv[2], encoding="utf-8"))["weinberg2016_3dfn_pooled_DERIVED"]["US_White_European"]
    out = {"about": "How a child's face (5 to 11) differs from a grown-up's of the same sex: each of MediaPipe's 468 face points' shift, in face widths (across, down). Made by tools/young_faces.py "
                    "from the 3D Facial Norms' published means (Weinberg and others 2016, doi 10.1597/15-199). No photo of a child was used to make it."}
    for s, sex in (("m", "male"), ("f", "female")):
        D, got = child(whole(pts[s]["P"], pts[s]["L"]), norms[sex])
        print(s, "largest shift", round(float(np.linalg.norm(D, axis=1).max()), 3), got)
        out[s] = [[round(float(x), 4) for x in d] for d in D]
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, separators=(",", ":")); f.write("\n")
