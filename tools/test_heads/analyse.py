"""(Studio 0.67, B13) The photo reading's exam on MakeHuman heads with a known shape.
  1. Where each MediaPipe face point sits on a MakeHuman head: from the average heads' front renders, the body point
     nearest it in the picture among those within 4 mm of the front-most, the one that fits all eight average heads
     (sex x age band) best.
  2. The reading's error: each render's MediaPipe points laid (turn, size, shift) on the head's true points, mm per
     point by region; split into what every head shares (the reader's habit) and the rest.
  3. The mapping: today's route (MediaPipe on the photo against MediaPipe on the plain Sim head, the page's movesOf)
     against the true route (the head's true points against the plain Sim head's true points) and a middle route (the
     true points against MediaPipe's reading of the plain Sim head), all through the server's own photo fit; their
     means per sex compared with the shared push measured on real portraits, then what's left of each head once its
     sex's average is taken off (does the reading still find what makes the head itself), and the game's ceiling (the
     sliders' best for a head's own difference from its sex's and age's average head, with perfect points).
Reads bench/heads-read.json (read.js), or the file B13_READS names, and the scratch Studio's photo routes on 127.0.0.1:<port> (8801 by default).
Usage: python analyse.py <heads out folder> <bench folder> <people_inject.js> <report.json> [port]"""
import base64, json, os, sys, urllib.parse, urllib.request
import numpy as np

OUT, BENCH, INJECT, REPORT = sys.argv[1:5]
PORT = int(sys.argv[5]) if len(sys.argv) > 5 else 8801
heads = {os.path.basename(f)[:-5]: json.load(open(os.path.join(OUT, f))) for f in os.listdir(OUT) if f.endswith(".json") and f != "topology.json"}
pts = {n: np.fromfile(os.path.join(OUT, n + ".f32"), dtype=np.float32).reshape(-1, 3).astype(np.float64) for n in heads}
rd = json.load(open(os.environ.get("B13_READS") or os.path.join(BENCH, "heads-read.json"), encoding="utf-8"))   # (B13_READS: another reader's points in the same layout)
reads, maps = rd["reads"], rd["maps"]
pp = open(INJECT, encoding="utf-8").read()
PUSH = json.loads(pp[len("window.__pp="):].rstrip().rstrip(";"))
K = len(rd["classes"]) if "classes" in rd else 468   # (MediaPipe: its 468 face points, not the 10 iris points after them)
REGIONS = {
    "outline": [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109],
    "lips": [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 185, 40, 39, 37, 0, 267, 269, 270, 409, 78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 191, 80, 81, 82, 13, 312, 311, 310, 415],
    "eyes": [263, 249, 390, 373, 374, 380, 381, 382, 362, 466, 388, 387, 386, 385, 384, 398, 33, 7, 163, 144, 145, 153, 154, 155, 133, 246, 161, 160, 159, 158, 157, 173],
    "brows": [276, 283, 282, 295, 285, 300, 293, 334, 296, 336, 46, 53, 52, 65, 55, 70, 63, 105, 66, 107],
    "nose": [1, 2, 98, 327, 4, 5, 195, 197, 6, 168, 19, 94, 64, 294, 48, 278, 115, 344, 220, 440, 45, 275, 44, 274],
}
if "classes" in rd:   # (another reader: its own point kinds stand in for the regions)
    REGIONS = {c: [k for k, x in enumerate(rd["classes"]) if x == c] for c in sorted(set(rd["classes"]))}


def cam(h, v):
    c = heads[h]["cams"][v]
    return np.array(c["world_to_cam"]), c


# 1. correspondences, from the average heads' front renders: for each face point, the body point nearest to it in
# the picture among those closest to the camera (as the page's headMap finds the plain Sim head's points)
avg = [n for n in heads if n.endswith("avg")]
spots = {k: [] for k in range(K)}
used_avg = 0


def project(n, v, P):
    M, c = cam(n, v)
    Pc = (M[:3, :3] @ P.T).T + M[:3, 3]
    z = -Pc[:, 2]
    return np.stack([c["cx"] + c["fx"] * Pc[:, 0] / z, c["cy"] - c["fy"] * Pc[:, 1] / z], 1), z, Pc


proj = {}
for n in avg:
    L = reads.get(f"{n}_front")
    if not L:
        continue
    used_avg += 1
    P = pts[n]
    near = np.where(P[:, 2] > P[:, 2].max() - 0.32)[0]   # (the head and neck)
    uv, z, Pc = project(n, "front", P[near])
    c = heads[n]["cams"]["front"]
    q = np.array([[L[k][0] * c["w"], L[k][1] * c["h"]] for k in range(K)])
    full = np.full((len(P), 2), 1e9); full[near] = uv
    mpp = float(np.median(-Pc[:, 2])) / c["fx"]   # (metres per pixel at the head)
    proj[n] = (full, q, mpp)
    for k in range(K):
        d2 = ((uv - q[k]) ** 2).sum(1)
        for r in (3.0, 5.0, 8.0):
            cand = np.where(d2 < r * r)[0]
            if len(cand):
                break
        if not len(cand):
            continue
        front = cand[z[cand] < z[cand].min() + 0.004]   # (the front surface there: within 4 mm of the nearest)
        spots[k].extend(int(near[i]) for i in front)
corr, spread = {}, []
for k, s in spots.items():   # (the one mesh point that sits closest to the reading on every average head)
    C = sorted(set(s))
    if not C or used_avg < 1:
        continue
    cost = np.mean([np.linalg.norm(full[C] - q[k], axis=1) * mpp for full, q, mpp in proj.values()], axis=0)
    best = C[int(np.argmin(cost))]
    spread.append(float(cost.min()))
    corr[k] = (np.array([best]), np.array([1.0]))
KS = sorted(corr)


def true_points(n):
    return np.array([(pts[n][corr[k][0]] * corr[k][1][:, None]).sum(0) for k in KS])


def umeyama(Q, R):
    """Q laid on R: turn, size and shift (least squares), as the page's lay()."""
    mq, mr = Q.mean(0), R.mean(0)
    A, B = Q - mq, R - mr
    U, S, Vt = np.linalg.svd(B.T @ A)
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    Rot = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / (A ** 2).sum()
    return (s * (Rot @ A.T)).T + mr


# 2. the reading's error, in three parts (mm at the head):
#    picture: MediaPipe's points against the true points as the camera sees them (2D, laid by turn, size and shift);
#    depth: MediaPipe's depth against the true depth (a size and shift fitted), and the size against the picture's;
#    lens: the true points as the camera sees them against a distant camera's view (what perspective alone moves).
def lay2(Q, R):
    """2D Umeyama: Q laid on R by turn, size and shift; also the size."""
    mq, mr = Q.mean(0), R.mean(0)
    A, B = Q - mq, R - mr
    U, S, Vt = np.linalg.svd(B.T @ A)
    D = np.diag([1, np.sign(np.linalg.det(U @ Vt))])
    Rot = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / (A ** 2).sum()
    return (s * (Rot @ A.T)).T + mr, s


errs = {}
for n in heads:
    T = true_points(n)
    for v in heads[n]["cams"]:
        L = reads.get(f"{n}_{v}")
        if not L:
            continue
        c = heads[n]["cams"][v]
        uv, z, Pc = project(n, v, T)
        ortho = np.stack([Pc[:, 0], -Pc[:, 1]], 1)   # (metres; a camera far away sees this, up to size)
        read = np.array([[L[k][0] * c["w"], L[k][1] * c["h"]] for k in KS])
        _, mpp = lay2(uv, ortho)   # (metres per pixel at the head)
        laid, _ = lay2(read, uv)
        pic = (laid - uv) * mpp
        lens, _ = lay2(uv, ortho)
        lens = lens - ortho
        zr = np.array([L[k][2] * c["w"] for k in KS]) * mpp   # (MediaPipe's depth, at the picture's size)
        zt = z - z.mean()
        A = np.stack([zr - zr.mean(), np.ones_like(zr)], 1)
        gain = float(np.linalg.lstsq(A[:, :1], zt, rcond=None)[0][0])
        dep = zt - gain * (zr - zr.mean())
        errs[(n, v)] = {"pic": pic, "lens": lens, "dep": dep, "gain": gain}
idx = {k: j for j, k in enumerate(KS)}
rms = lambda E: round(1000 * float(np.sqrt((np.asarray(E) ** 2).reshape(len(E), len(KS), -1).sum(2).mean())), 2)
report = {"heads": len(heads), "renders_read": len(errs), "renders": sum(len(h["cams"]) for h in heads.values()),
          "points": len(KS), "corr_spread_mm": round(1000 * float(np.median(spread)), 2), "reading": {}}
for v in ("front", "turn15", "turn30", "selfie"):
    sel = [e for (n, vv), e in errs.items() if vv == v]
    if not sel:
        continue
    P = np.array([e["pic"] for e in sel]); habit = P.mean(0)
    row = {"n": len(sel), "picture_mm": rms(P), "picture_habit_mm": rms(habit[None]), "picture_rest_mm": rms(P - habit),
           "depth_mm": rms(np.array([e["dep"] for e in sel])[..., None]), "depth_gain": round(float(np.median([e["gain"] for e in sel])), 3),
           "lens_mm": rms(np.array([e["lens"] for e in sel]))}
    for r, ks in REGIONS.items():
        j = [idx[k] for k in ks if k in idx]
        if j:
            row[r] = [round(1000 * float(np.sqrt((P[:, j] ** 2).sum(2).mean())), 2), round(1000 * float(np.sqrt((habit[j] ** 2).sum(1).mean())), 2), len(j)]
    report["reading"][v] = row
for band in ("child", "teen", "adult", "elder"):
    P = [e["pic"] for (n, v), e in errs.items() if v == "front" and band in n]
    if P:
        report["reading"]["front_" + band + "_picture_mm"] = rms(P)


# 3. the mapping, through the server's own fit
def http(path, body=None):
    url = f"http://127.0.0.1:{PORT}{path}"
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


simhead = {}
for sx in "mf":
    spec = {"name": "", "sex": sx, "fit": {}, "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown"}
    g = http(f"/api/studio/photo/face.json?view=face&hood={urllib.parse.quote('1~N002')}&spec={urllib.parse.quote(json.dumps(spec))}")
    simhead[sx] = np.frombuffer(base64.b64decode(g["face"]["face"]["pos"]), dtype=np.float32).reshape(-1, 3).astype(np.float64)


def moves_read(sx, L, w, h):
    """The page's movesOf: MediaPipe's points on the photo laid on MediaPipe's points on the plain Sim head."""
    m = maps[sx]
    pairs = [k for k in range(K) if m["vert"][k] >= 0]
    Q = np.array([[L[k][0] * w, L[k][1] * h, L[k][2] * w] for k in pairs])
    R = np.array([m["L"][k] for k in pairs])
    laid = umeyama(Q, R)
    by = {}
    for j, k in enumerate(pairs):
        d = laid[j] - R[j]
        mv = [d[0] / m["S"] * m["flip"], -d[2] / m["S"] * m["flip"], -d[1] / m["S"]]
        by.setdefault(m["vert"][k], []).append(mv)
    return by


def moves_true(sx, n):
    """The head's true points laid on the plain Sim head's true points (head axes: x across, y front, z up)."""
    m, T = maps[sx], true_points(n)
    pairs = [k for k in KS if m["vert"][k] >= 0]
    Q = np.array([T[idx[k]] for k in pairs])
    Q = np.stack([Q[:, 0], -Q[:, 1], Q[:, 2]], 1)   # (MakeHuman faces -Y, the Sim head +Y with the same x: only y flips; a turn instead would mirror the face)
    R = np.array([simhead[sx][m["vert"][k]] for k in pairs])
    laid = umeyama(Q, R)
    by = {}
    for j, k in enumerate(pairs):
        by.setdefault(m["vert"][k], []).append(list(laid[j] - R[j]))
    return by


def sim_read_axes(m, pairs):
    """MediaPipe's reading of the plain Sim head, in head axes (metres; the offset doesn't matter to a lay)."""
    L = np.array([m["L"][k] for k in pairs])
    return np.stack([L[:, 0] / m["S"] * m["flip"], -L[:, 2] / m["S"] * m["flip"], -L[:, 1] / m["S"]], 1)


def moves_half(sx, n):
    """The head's true points laid on MediaPipe's reading of the plain Sim head: a perfect photo reading, the Sim side as today."""
    m, T = maps[sx], true_points(n)
    pairs = [k for k in KS if m["vert"][k] >= 0]
    Q = np.array([T[idx[k]] for k in pairs])
    Q = np.stack([Q[:, 0], -Q[:, 1], Q[:, 2]], 1)
    R = sim_read_axes(m, pairs)
    laid = umeyama(Q, R)
    by = {}
    for j, k in enumerate(pairs):
        by.setdefault(m["vert"][k], []).append(list(laid[j] - R[j]))
    return by


def moves_read_ks(sx, L, w, h):
    """moves_read on the same points as the true routes, so the three compare like with like."""
    m = maps[sx]
    pairs = [k for k in KS if m["vert"][k] >= 0]
    Q = np.array([[L[k][0] * w, L[k][1] * h, L[k][2] * w] for k in pairs])
    Q = np.stack([Q[:, 0] / m["S"] * m["flip"], -Q[:, 2] / m["S"] * m["flip"], -Q[:, 1] / m["S"]], 1)
    R = sim_read_axes(m, pairs)
    laid = umeyama(Q, R)
    by = {}
    for j, k in enumerate(pairs):
        by.setdefault(m["vert"][k], []).append(list(laid[j] - R[j]))
    return by


def fit_of(sx, by, wz):
    rows = sorted(by)
    d = [[max(-0.99, min(0.99, x)) for x in np.mean(by[v], 0)] for v in rows]
    got = http("/api/studio/photo/fit", {"sex": sx, "rows": [int(v) for v in rows], "d": d, "wz": wz, "strength": 1.5, "limit": 1, "templates": 0})
    return got["fit"], got.get("resid")


keys = PUSH["K"]
fits = {}
for n, h in heads.items():
    sx = h["spec"]["sex"] if "sex" in h["spec"] else ("m" if n.startswith("m") else "f")
    L = reads.get(f"{n}_front")
    if not L:
        continue
    c = h["cams"]["front"]
    fr, rr = fit_of(sx, moves_read(sx, L, c["w"], c["h"]), 0.3)
    ft, rt = fit_of(sx, moves_true(sx, n), 0.3)
    ft1, rt1 = fit_of(sx, moves_true(sx, n), 1.0)
    fk, rk = fit_of(sx, moves_read_ks(sx, L, c["w"], c["h"]), 0.3)
    fh, rh = fit_of(sx, moves_half(sx, n), 0.3)
    flat = lambda by: {v: [[a[0], 0.0, a[2]] for a in arr] for v, arr in by.items()}
    f2t, r2t = fit_of(sx, flat(moves_true(sx, n)), 0.3)
    f2r, r2r = fit_of(sx, flat(moves_read(sx, L, c["w"], c["h"])), 0.3)
    fits[n] = {"sex": sx, "band": h["spec"].get("band"), "true2d": f2t, "read2d": f2r, "resid2d": [r2r, r2t],
               "read": fr, "read_ks": fk, "half": fh, "true": ft, "true_wz1": ft1,
               "resid": [rr, rt, rt1], "resid_ks": rk, "resid_half": rh}
vec = lambda f: np.array([f.get(k, 0.0) for k in keys])


def distinct(sel):
    """What's left of each head once its sex's average is taken off (the read and the true routes each lose their own mean):
    does the reading still point the way the head really differs?  Leave-one-out means, so a head isn't in its own average."""
    out = {}
    for a, b in (("read", "true"), ("read2d", "true2d"), ("read", "half")):
        A = np.array([vec(f[a]) for f in sel]); B = np.array([vec(f[b]) for f in sel]); n = len(sel)
        cs, gain = [], []
        for i in range(n):
            ma = (A.sum(0) - A[i]) / (n - 1); mb = (B.sum(0) - B[i]) / (n - 1)
            x, y = A[i] - ma, B[i] - mb
            cs.append(float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-12))); gain.append(float(np.linalg.norm(x) / (np.linalg.norm(y) + 1e-12)))
        out[f"distinct_{a}_vs_{b}_cos"] = round(float(np.mean(cs)), 3)
        out[f"distinct_{a}_vs_{b}_size_ratio"] = round(float(np.median(gain)), 3)
    return out
report["mapping"] = {}
for sx in "mf":
    for band in ("adult", "all"):
        sel = [f for f in fits.values() if f["sex"] == sx and (band == "all" or f["band"] == band)]
        if not sel:
            continue
        R_ = np.array([vec(f["read"]) for f in sel]); T_ = np.array([vec(f["true"]) for f in sel])
        K_ = np.array([vec(f["read_ks"]) for f in sel]); H_ = np.array([vec(f["half"]) for f in sel])
        push = np.array(PUSH["push"][sx])
        cos = lambda a, b: float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))
        mr, mt = R_.mean(0), T_.mean(0)
        report["mapping"][f"{sx}_{band}"] = {
            "n": len(sel), "push_size": round(float(np.linalg.norm(push)), 3),
            "read_mean_size": round(float(np.linalg.norm(mr)), 3), "true_mean_size": round(float(np.linalg.norm(mt)), 3),
            "read_mean_vs_push_cos": round(cos(mr, push), 3), "true_mean_vs_push_cos": round(cos(mt, push), 3),
            "read_vs_true_mean_cos": round(cos(mr, mt), 3),
            "read_minus_true_size": round(float(np.linalg.norm(mr - mt)), 3),
            "per_head_read_true_gap": round(float(np.mean(np.linalg.norm(R_ - T_, axis=1))), 3),
            "at_limit_read": round(float((np.abs(R_) > 0.98).mean()), 3), "at_limit_true": round(float((np.abs(T_) > 0.98).mean()), 3),
            "resid_read": round(float(np.mean([f["resid"][0] or 0 for f in sel])), 3), "resid_true": round(float(np.mean([f["resid"][1] or 0 for f in sel])), 3),
            "read_ks_mean_vs_push_cos": round(cos(K_.mean(0), np.array(PUSH["push"][sx])), 3),
            "half_mean_vs_push_cos": round(cos(H_.mean(0), np.array(PUSH["push"][sx])), 3),
            "read_ks_mean_size": round(float(np.linalg.norm(K_.mean(0))), 3), "half_mean_size": round(float(np.linalg.norm(H_.mean(0))), 3),
            "photo_misread_size": round(float(np.linalg.norm(K_.mean(0) - H_.mean(0))), 3),
            "photo_misread_vs_push_cos": round(cos(K_.mean(0) - H_.mean(0), np.array(PUSH["push"][sx])), 3),
            "sim_misread_size": round(float(np.linalg.norm(H_.mean(0) - T_.mean(0))), 3),
            "sim_misread_vs_push_cos": round(cos(H_.mean(0) - T_.mean(0), np.array(PUSH["push"][sx])), 3),
            "flat_read_vs_true_cos": round(cos(np.array([vec(f["read2d"]) for f in sel]).mean(0), np.array([vec(f["true2d"]) for f in sel]).mean(0)), 3),
            "flat_true_vs_push_cos": round(cos(np.array([vec(f["true2d"]) for f in sel]).mean(0), np.array(PUSH["push"][sx])), 3),
            "flat_read_vs_push_cos": round(cos(np.array([vec(f["read2d"]) for f in sel]).mean(0), np.array(PUSH["push"][sx])), 3),
            "flat_true_size": round(float(np.linalg.norm(np.array([vec(f["true2d"]) for f in sel]).mean(0))), 3),
            "flat_read_size": round(float(np.linalg.norm(np.array([vec(f["read2d"]) for f in sel]).mean(0))), 3),
            "flat_per_head_cos": round(float(np.mean([cos(vec(f["read2d"]), vec(f["true2d"])) for f in sel])), 3),
            "flat_at_limit_true": round(float((np.abs(np.array([vec(f["true2d"]) for f in sel])) > 0.98).mean()), 3),
            "flat_resid": [round(float(np.mean([f["resid2d"][i] or 0 for f in sel])), 3) for i in (0, 1)],
            **distinct(sel),
            "at_limit_half": round(float((np.abs(H_) > 0.98).mean()), 3),
            "resid_ks": round(float(np.mean([f["resid_ks"] or 0 for f in sel])), 3), "resid_half": round(float(np.mean([f["resid_half"] or 0 for f in sel])), 3),
            "top_half": sorted(((k[5:], round(float(x), 2)) for k, x in zip(keys, H_.mean(0))), key=lambda t: -abs(t[1]))[:8],
            "top_read": sorted(((k[5:], round(float(x), 2)) for k, x in zip(keys, mr)), key=lambda t: -abs(t[1]))[:8],
            "top_true": sorted(((k[5:], round(float(x), 2)) for k, x in zip(keys, mt)), key=lambda t: -abs(t[1]))[:8],
            "top_push": sorted(((k[5:], round(float(x), 2)) for k, x in zip(keys, push)), key=lambda t: -abs(t[1]))[:8]}
# the game's ceiling for what makes a head itself: its true points' difference from its own sex's and age's average head
ceil = {}
for n, h in heads.items():
    if n.endswith("avg") or not reads.get(f"{n}_front"):
        continue
    sx = "m" if n.startswith("m") else "f"; band = h["spec"].get("band")
    a, b = moves_true(sx, n), moves_true(sx, f"{sx}{band}avg")
    dd = {v: [list(np.mean(a[v], 0) - np.mean(b[v], 0))] for v in a if v in b}
    mm = float(1000 * np.sqrt(np.mean([np.sum(np.square(x[0])) for x in dd.values()])))
    f1, r1 = fit_of(sx, dd, 1.0)
    f2, r2 = fit_of(sx, {v: [[x[0][0], 0.0, x[0][2]]] for v, x in dd.items()}, 0.3)
    ceil[n] = {"rms_mm": round(mm, 2), "resid": r1, "resid_flat": r2, "at_limit": round(float(np.mean([abs(x) > 0.98 for x in f1.values()])), 3)}
report["ceiling_distinct"] = {"heads": len(ceil), "rms_mm_median": round(float(np.median([c["rms_mm"] for c in ceil.values()])), 2),
                              "resid_median": round(float(np.median([c["resid"] for c in ceil.values()])), 3),
                              "resid_flat_median": round(float(np.median([c["resid_flat"] for c in ceil.values()])), 3),
                              "at_limit_mean": round(float(np.mean([c["at_limit"] for c in ceil.values()])), 3)}
json.dump({"report": report, "fits": fits, "ceiling": ceil}, open(REPORT, "w"), indent=1)
print(json.dumps(report, indent=1))
