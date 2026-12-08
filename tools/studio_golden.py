"""Studio's golden run scorer (0.57): the numbers the page can't work out itself, for StudioBench.golden's results.

Run it with the capture helper's Python (it has numpy, OpenCV and Ultralytics), after the bench page has run:

    <helper>/venv/Scripts/python.exe tools/studio_golden.py <scratch data folder> <out folder> <run name>=<video file> ...

For each run (data/studio/bench/<name>.json, written by StudioBench.golden):
- The photo Sim: how alike the Sim's face is to the photo to a face recogniser (OpenCV's SFace on faces YuNet
  found and lined up; cosine similarity, 1 is the same face), beside the page's own face-shape gap.
- The movement, checked against a second body finder that isn't the one Studio uses (YOLOv8x-pose): in every frame,
  the Sim's twelve limb joints, drawn from in front as the copy faces the camera and laid on that finder's joints
  (turned, moved and sized to fit best, never mirrored), and the distance left, in torso lengths; the same for the
  pose model's own points (how far the finding itself was off, apart from the Sim). PCK: the share of joints within a
  fifth of a torso. Joints the second finder isn't sure of (under 0.5) or that are out of the picture aren't counted.
- The worst frames, so each version knows where to look.
Writes <out>/golden-<time>.md and .json, and copies each run's filmstrip there. Read only otherwise.
Models: --models (default Desktop/Claude/downloads/golden-models): yolov8x-pose.pt, face_recognition_sface_2021dec.onnx,
face_detection_yunet_2023mar.onnx. Never part of the app: a measuring tool for the scratch tracker.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np

COCO = [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]   # (YOLO pose's l/r shoulder, elbow, wrist, hip, knee, ankle: the same order as the bench's JOINTS)
HERE = os.path.dirname(os.path.abspath(__file__))


def ffmpeg():
    for p in (os.path.join(os.path.expanduser("~"), "Desktop", "Claude", "downloads", "capture-helper", "tools", "ffmpeg", "bin", "ffmpeg.exe"), shutil.which("ffmpeg")):
        if p and os.path.isfile(p):
            return p
    raise SystemExit("ffmpeg not found")


def frames_of(video, start, n, fps, folder):
    """The part's frames as the page reads them: from `start`, one every 1/fps seconds, the nearest source frame (checked:
    on Vroom Vroom the Sim lines up better with the nearest, 0.160 torso lengths, than with the one before, 0.170)."""
    subprocess.run([ffmpeg(), "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-i", video, "-t", f"{n / fps + 0.5:.3f}", "-vf", f"fps={fps}:round=near",
                    "-frames:v", str(n), os.path.join(folder, "f%05d.jpg")], check=True)
    return [os.path.join(folder, f"f{k + 1:05d}.jpg") for k in range(n)]


def fit_similarity(src, dst):
    """Turn, size and move src (k x 2) onto dst (k x 2), least squares, no mirroring. The fitted src."""
    ms, md = src.mean(0), dst.mean(0)
    a, b = src - ms, dst - md
    sxx = (a * b).sum()
    sxy = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()
    nb = (a * a).sum() or 1e-9
    th = np.arctan2(sxy, sxx)
    s = np.hypot(sxx, sxy) / nb
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]) * s
    return a @ R.T + md


def torso(k):
    """Torso length in pixels from YOLO's shoulders (5, 6) and hips (11, 12), or None."""
    if min(k[5, 2], k[6, 2], k[11, 2], k[12, 2]) < 0.5:
        return None
    return float((np.linalg.norm(k[5, :2] - k[11, :2]) + np.linalg.norm(k[6, :2] - k[12, :2])) / 2) or None


def score_body(run, video, model):
    n, fps, start = run["frames"], run["fps"], float(run["opts"]["from"])
    tmp = tempfile.mkdtemp(prefix="golden-")
    try:
        files = frames_of(video, start, n, fps, tmp)
        # (where the pose model lost them, the Sim is filled in: those frames are scored too, the second finder's person
        # matched by where ours was just before and after)
        seen = [f for f in range(n) if run["ours"][f]]
        if not seen:
            return []
        guess = []
        for f in range(n):
            if run["ours"][f]:
                guess.append(np.array(run["ours"][f]))
                continue
            lo = max([g for g in seen if g < f], default=None)
            hi = min([g for g in seen if g > f], default=None)
            if lo is None or hi is None:
                guess.append(np.array(run["ours"][lo if hi is None else hi]))
            else:
                w = (f - lo) / (hi - lo)
                guess.append(np.array(run["ours"][lo]) * (1 - w) + np.array(run["ours"][hi]) * w)
        rows = []
        for f, path in enumerate(files):
            if not os.path.isfile(path) or not run["sim"][f] or any(j is None for j in run["sim"][f]):
                continue
            filled = not run["ours"][f]
            img = cv2.imread(path)
            H, W = img.shape[:2]
            res = model(img, verbose=False, conf=0.25)[0]
            if res.keypoints is None or not len(res.keypoints) or res.keypoints.conf is None:
                rows.append({"f": f, "found": False})
                continue
            K = np.concatenate([res.keypoints.xy.cpu().numpy(), res.keypoints.conf.cpu().numpy()[..., None]], axis=2)   # (people x 17 x 3)
            ours = guess[f] * [W, H]
            # (the second finder's person: the one whose shoulders and hips are nearest the pose model's)
            pick = min(range(len(K)), key=lambda p: np.linalg.norm(K[p][[5, 6, 11, 12], :2] - ours[[0, 1, 6, 7]], axis=1).mean())
            k = K[pick]
            T = torso(k)
            near = np.linalg.norm(k[[5, 6, 11, 12], :2] - ours[[0, 1, 6, 7]], axis=1).mean()
            if T is None or near > (1.5 if filled else 1.0) * T:   # (not the same person, or not sure of their body)
                rows.append({"f": f, "found": False, "filled": filled})
                continue
            ref = k[COCO]
            ok = (ref[:, 2] >= 0.5) & (ref[:, 0] > 0) & (ref[:, 0] < W) & (ref[:, 1] > 0) & (ref[:, 1] < H)
            if ok.sum() < 6:
                rows.append({"f": f, "found": False, "filled": filled})
                continue
            sim = np.array(run["sim"][f])
            front = np.stack([-sim[:, 0], -sim[:, 2]], 1)   # (seen from in front: the Sim's right on the picture's left, up is up)
            fs = fit_similarity(front[ok], ref[ok, :2])
            fo = fit_similarity(ours[ok], ref[ok, :2])   # (the pose model's own points, laid the same way: its finding alone)
            ds, do = np.linalg.norm(fs - ref[ok, :2], axis=1) / T, np.linalg.norm(fo - ref[ok, :2], axis=1) / T
            rows.append({"f": f, "found": True, "filled": filled, "sim": float(ds.mean()), "ours": None if filled else float(do.mean()), "pck": float((ds < 0.2).mean()),
                         "joints": int(ok.sum()), "worst": int(np.array(COCO)[ok][int(ds.argmax())])})
        return rows
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def score_face(run, pictures, models):
    det = cv2.FaceDetectorYN.create(os.path.join(models, "face_detection_yunet_2023mar.onnx"), "", (320, 320), 0.6)
    rec = cv2.FaceRecognizerSF.create(os.path.join(models, "face_recognition_sface_2021dec.onnx"), "")
    feats = []
    for key in ("photoPic", "simPic"):
        img = cv2.imread(os.path.join(pictures, run["photo"][key] + ".jpg"))
        if img is None:
            return None
        det.setInputSize((img.shape[1], img.shape[0]))
        _, faces = det.detect(img)
        if faces is None or not len(faces):
            return None
        face = max(faces, key=lambda r: r[2] * r[3])
        feats.append(rec.feature(rec.alignCrop(img, face)))
    return float(rec.match(feats[0], feats[1], cv2.FaceRecognizerSF_FR_COSINE))


def impossible_lean(run):
    """(0.59) Frames where the picture shows the torso at nearly its full length (90% of its usual longest), so it can't
    be leaning far towards or away from the camera, yet the Sim's torso leans more than 35 degrees that way. The
    second body finder can't see this (it compares from in front), so it's counted from the pose model's own points
    and the Sim's joints. [count, frames checked, the worst lean in degrees]"""
    ours, sim = run["ours"], run["sim"]
    lens = [float(np.linalg.norm((np.array(o[0]) + np.array(o[1])) / 2 - (np.array(o[6]) + np.array(o[7])) / 2)) for o in ours if o]
    if not lens:
        return [0, 0, 0]
    full = float(np.percentile(lens, 90))
    bad = checked = 0
    worst = 0.0
    for o, j in zip(ours, sim):
        if not o or not j or any(x is None for x in j):
            continue
        l = float(np.linalg.norm((np.array(o[0]) + np.array(o[1])) / 2 - (np.array(o[6]) + np.array(o[7])) / 2))
        if l < 0.9 * full:
            continue
        sh, hp = (np.array(j[0]) + np.array(j[1])) / 2, (np.array(j[6]) + np.array(j[7])) / 2
        t = sh - hp
        lean = float(np.degrees(np.arctan2(abs(t[1]), max(1e-6, t[2]))))   # (towards or away from the camera, in front of the Sim: y)
        checked += 1
        worst = max(worst, lean)
        bad += lean > 35
    return [bad, checked, round(worst)]


def summary(rows):
    got = [r for r in rows if r.get("found")]
    if not got:
        return {"frames": len(rows), "checked": 0}
    s, p = np.array([r["sim"] for r in got]), np.array([r["pck"] for r in got])
    o = np.array([r["ours"] for r in got if r["ours"] is not None] or [np.nan])
    fill = np.array([r["sim"] for r in got if r["filled"]] or [np.nan])
    return {"frames": len(rows), "checked": len(got), "filled_checked": int(sum(r["filled"] for r in got)), "sim_mean": round(float(s.mean()), 4),
            "sim_median": round(float(np.median(s)), 4), "sim_p90": round(float(np.percentile(s, 90)), 4), "ours_mean": round(float(np.nanmean(o)), 4),
            "filled_mean": None if np.isnan(fill).all() else round(float(np.nanmean(fill)), 4), "pck": round(float(p.mean()), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("out")
    ap.add_argument("runs", nargs="+", help="name=video file")
    ap.add_argument("--models", default=os.path.join(os.path.expanduser("~"), "Desktop", "Claude", "downloads", "golden-models"))
    a = ap.parse_args()
    from ultralytics import YOLO
    model = YOLO(os.path.join(a.models, "yolov8x-pose.pt"))
    os.makedirs(a.out, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    pictures, report = os.path.join(a.data, "studio", "pictures"), {}
    lines = [f"# Studio golden run, {time.strftime('%d %b %Y %H:%M')}", "",
             "Body: distance from a second body finder's joints, in torso lengths (lower is better); PCK: joints within a fifth of a torso (higher is better).",
             "Face: SFace cosine between the photo and the Sim (higher is better); face gap: the page's shape gap in eye spans (lower is better).", ""]
    for spec in a.runs:
        name, video = spec.split("=", 1)
        with open(os.path.join(a.data, "studio", "bench", name + ".json"), encoding="utf-8") as fh:
            run = json.load(fh)
        rows = score_body(run, video, model)
        face = score_face(run, pictures, a.models)
        body = summary(rows)
        worst = sorted([r for r in rows if r.get("found")], key=lambda r: -r["sim"])[:10]
        facing = [x for x in run["facing"] if x is not None]
        rep = run.get("report") or {}
        lean = impossible_lean(run)
        res = {"lean": lean, "body": body, "face_cosine": None if face is None else round(face, 4), "face_gap": run["photo"]["faceGap"], "photo": run["photo"],
               "facing_mean": round(float(np.mean(facing)), 4) if facing else None, "report": rep, "fix": run["fix"], "wobble": run["wobble"],
               "times": run["times"], "worst": [{"t": round(float(run["opts"]["from"]) + r["f"] / run["fps"], 2), "sim": round(r["sim"], 3), "ours": None if r["ours"] is None else round(r["ours"], 3), "filled": r["filled"]} for r in worst],
               # (0.60: every frame's result, so two routes on the same clip can be compared frame by frame)
               "rows": [{"f": r["f"], "sim": round(r["sim"], 4), "pck": round(r["pck"], 3), "filled": r.get("filled", False)} if r.get("found") else {"f": r["f"]} for r in rows]}
        report[name] = res
        if run.get("sheet"):
            src = os.path.join(pictures, run["sheet"] + ".jpg")
            if os.path.isfile(src):
                shutil.copy(src, os.path.join(a.out, f"{name}-sheet.jpg"))
        lines += [f"## {name}", "",
                  f"- Photo: tone {run['photo']['tone']}, eyes {run['photo']['eye']}, hair {run['photo']['hair']}; style {run['photo']['style']}; clothes {run['photo']['outfit']}",
                  f"- Face: SFace {res['face_cosine']}, face gap {res['face_gap']}",
                  f"- Body: {body.get('checked', 0)} of {body['frames']} frames checked ({body.get('filled_checked', 0)} where the pose model had lost them, filled in: {body.get('filled_mean')}); Sim {body.get('sim_mean')} (median {body.get('sim_median')}, worst tenth {body.get('sim_p90')}); pose model alone {body.get('ours_mean')}; PCK {body.get('pck')}; person seen by the pose model in {round(100 * run.get('seen', 0))}% of frames",
                  f"- Leaning where the picture shows them upright: {lean[0]} of {lean[1]} frames (worst {lean[2]} degrees)",
                  f"- Facing check: {run.get('facingCheck') or 'none'}",
                  f"- Second look: {({k: v for k, v in (run.get('second') or {}).items() if k != 'frames'}) or 'none'}",
                  f"- Travel: across {run.get('travel', {}).get('x')} mm, nearer or further {run.get('travel', {}).get('y')} mm, turned {run.get('travel', {}).get('turn')} mrad",
                  f"- Facing against the person: {res['facing_mean']} rad; planted feet {run['fix'].get('slide', 0):.1f} cm/s; jitter {run['fix'].get('jitter', 0):.1f} mm; under the floor {run['fix'].get('under')} frames; tip {run['wobble'].get('tipMax')} deg; jerks {run['wobble'].get('jerksPerSec')}/s",
                  f"- Page report: joints {rep.get('err3')}, across the picture {rep.get('err2')}, slide {rep.get('slide')}, jitter {rep.get('jitter')}, through the body {rep.get('hits')}",
                  f"- Times (ms): {run['times']}",
                  "- Worst frames: " + ", ".join(f"{w['t']} s ({w['sim']}{', filled' if w['filled'] else ''})" for w in res["worst"]), ""]
        print(name, json.dumps({k: res[k] for k in ("body", "face_cosine", "face_gap", "facing_mean", "lean")}), flush=True)
    with open(os.path.join(a.out, f"golden-{stamp}.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    with open(os.path.join(a.out, f"golden-{stamp}.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("written", os.path.join(a.out, f"golden-{stamp}.md"))


if __name__ == "__main__":
    sys.exit(main())
