"""Sims 2 Tracker Studio: the capture helper's run for Studio's Copy movement (0.32).

    python studio_export.py <video> <start seconds> <length seconds> <still 0|1> <out.json> [<picks.json>]

(0.53) picks.json, when the player picked who to follow: {"picks": [{"t": seconds into the part, "x", "y": 0 to 1}],
"cuts": [seconds into the part]}. Then the person is found shot by shot before GVHMR runs (YOLOv8, the same model
GVHMR uses, at a lower confidence, with its own tracker), the one under each click kept, and their boxes written as
GVHMR's preprocess/bbx.pt, which its demo then uses instead of its own choice (the one seen most).

1. Cuts the part out of the video (ffmpeg, from tools\\ffmpeg).
2. Runs GVHMR's own demo on it, unchanged (tools/demo/demo.py, -s when the camera stood still).
3. Rebuilds the body in the camera's frame (SMPL-X, as GVHMR builds it: "supermotion", neutral, 12 hand PCA values,
   flat_hand_mean False; smplx 0.1.28 joints: 0-21 body, 25-54 hands, 55 nose, 56/57 eyes, 58/59 ears, 60-65 toes and
   heels, 66-75 fingertips) and writes, for each frame, MediaPipe Pose's 33 points from it (the same numbering Studio
   reads), centred on the hips, in metres, in the camera's frame (x right, y down, z away: OpenCV, as MediaPipe's world
   points are); each point's place in the picture (0 to 1, through GVHMR's camera); and where the hips are from the
   camera ([across, away], metres).
4. (670) Reads the hands with WiLoR where that's set up beside GVHMR (studio_hands.py): "hands" on the frames where one was found. Without
   it, or if it stops, the rest is handed over as it is and Studio reads the hands itself.

Prints "progress <percent> <what>" lines for Studio to show. Exit code 0 on success; anything else is a failure,
with "error <message>" printed last. Everything stays on this PC.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GVHMR = os.path.join(ROOT, "GVHMR")
WILOR = os.path.join(ROOT, "WiLoR")
FFMPEG = os.path.join(ROOT, "tools", "ffmpeg", "bin", "ffmpeg.exe")

# MediaPipe Pose's 33 points from SMPL-X joints (index into output.joints)
MP_FROM_SMPLX = [55,            # 0 nose
                 57, 57, 57,    # 1-3 left eye (inner, middle, outer)
                 56, 56, 56,    # 4-6 right eye
                 59, 58,        # 7 left ear, 8 right ear
                 55, 55,        # 9, 10 mouth (the nose stands in; Studio doesn't use them)
                 16, 17,        # 11, 12 shoulders
                 18, 19,        # 13, 14 elbows
                 20, 21,        # 15, 16 wrists
                 31, 46,        # 17, 18 little-finger knuckles
                 25, 40,        # 19, 20 index knuckles
                 66, 71,        # 21, 22 thumb tips
                 1, 2,          # 23, 24 hips
                 4, 5,          # 25, 26 knees
                 7, 8,          # 27, 28 ankles
                 62, 65,        # 29, 30 heels
                 60, 63]        # 31, 32 big toes


def say(pct, what):
    print(f"progress {int(pct)} {what}", flush=True)


def env():
    e = dict(os.environ)
    cache = os.path.join(ROOT, "cache")
    e.update({"UV_CACHE_DIR": os.path.join(cache, "uv"), "PIP_CACHE_DIR": os.path.join(cache, "pip"), "TORCH_HOME": os.path.join(cache, "torch"),
              "HF_HOME": os.path.join(cache, "hf"), "YOLO_CONFIG_DIR": os.path.join(cache, "ultralytics"), "YOLO_AUTOINSTALL": "False",
              "YOLO_OFFLINE": "True", "HF_HUB_DISABLE_TELEMETRY": "1", "MPLCONFIGDIR": os.path.join(cache, "matplotlib"),
              "XDG_CACHE_HOME": os.path.join(cache, "xdg"), "PYTHONUTF8": "1", "VIRTUAL_ENV": os.path.join(ROOT, "venv")})
    e["PATH"] = os.pathsep.join([os.path.join(ROOT, "venv", "Scripts"), os.path.join(ROOT, "tools"), os.path.dirname(FFMPEG), e.get("PATH", "")])
    return e


def picked_boxes(clip, picks, cuts, fps=30.0):
    """(0.53) The picked person's box (x0, y0, x1, y1 in pixels) in every frame of the part, or None if none of the
    clicks lands on anyone. Shot by shot (cuts in seconds): from each click, the track under it (the person-finder's own
    numbering, which holds within a shot) until the next click or the shot's end, and back to the shot's start; a shot
    without a click keeps the person nearest where the last one was; gaps inside a shot are filled straight between
    the boxes either side, and a frame with no box at all takes the nearest one."""
    from ultralytics import YOLO
    model = YOLO(os.path.join(GVHMR, "inputs", "checkpoints", "yolo", "yolov8x.pt"))
    tracks = []   # (per frame: {id: box})
    for r in model.track(clip, device="cuda", conf=0.25, classes=0, stream=True, verbose=False, persist=True):
        boxes = {}
        if r.boxes is not None and r.boxes.id is not None:
            for tid, b in zip(r.boxes.id.int().cpu().tolist(), r.boxes.xyxy.cpu().numpy().tolist()):
                boxes[tid] = b
        tracks.append(boxes)
        if len(tracks) % 30 == 0:
            say(8 + min(10, len(tracks) / 60), "finding the person you picked")
    del model
    try:
        import torch
        torch.cuda.empty_cache()   # (its memory on the graphics card given back for GVHMR)
    except Exception:  # noqa: BLE001 - only tidying
        pass
    if not tracks:
        return None
    import cv2
    cap = cv2.VideoCapture(clip)
    W, H = cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1, cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1
    cap.release()
    return choose_boxes(tracks, W, H, picks, cuts, fps)


def choose_boxes(tracks, W, H, picks, cuts, fps=30.0):
    """picked_boxes' choice, from the person-finder's tracks ([{id: [x0, y0, x1, y1]}] a frame)."""
    L = len(tracks)
    if not L:
        return None
    cs = sorted(c for c in cuts if 0 < c * fps < L)
    bounds = sorted({0, L} | {int(round(c * fps)) for c in cs})
    shots = list(zip(bounds, bounds[1:]))
    shot_of_t = lambda t: sum(1 for c in cs if c <= t)   # (by time: a click on a shot's last frame stays in it)
    bound_shot = {a: sum(1 for c in cs if int(round(c * fps)) <= a) for a, _ in shots}
    centre = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)

    def under(f, x, y):
        best, bd = None, 1e9
        for tid, b in tracks[f].items():
            if b[0] - 0.05 * (b[2] - b[0]) <= x <= b[2] + 0.05 * (b[2] - b[0]) and b[1] <= y <= b[3]:
                d = abs(centre(b)[0] - x)
                if d < bd:
                    bd, best = d, tid
        return best
    out, any_pick, last = [None] * L, False, None
    for a, b in shots:
        here = sorted((min(b - 1, max(a, int(round(p["t"] * fps)))), p) for p in picks if shot_of_t(p["t"]) == bound_shot[a])
        plan = []   # ([from, to), track id)
        for j, (f, p) in enumerate(here):
            tid = None
            for g in [f] + [f + d for d in (1, -1, 2, -2, 3, -3)]:   # (the click's own frame, else one either side)
                if a <= g < b:
                    tid = under(g, p["x"] * W, p["y"] * H)
                    if tid is not None:
                        break
            if tid is None:
                continue
            any_pick = True
            plan.append((a if not plan else f, here[j + 1][0] if j + 1 < len(here) else b, tid))
        if not plan and last is not None:   # (no click here: whoever is nearest where they were)
            for f in range(a, b):
                if tracks[f]:
                    tid = min(tracks[f], key=lambda t: (centre(tracks[f][t])[0] - centre(last)[0]) ** 2 + (centre(tracks[f][t])[1] - centre(last)[1]) ** 2)
                    plan.append((a, b, tid))
                    break
        for f0, f1, tid in plan:
            lastbox, lost = None, 0
            for f in range(f0, f1):
                if tid not in tracks[f] and lastbox is not None:
                    lost += 1
                    if lost >= 5 and tracks[f]:   # (gone a while: a new number near where they were is them, found again)
                        w = max(1.0, lastbox[2] - lastbox[0])
                        near = [t for t, bx in tracks[f].items() if abs(centre(bx)[0] - centre(lastbox)[0]) < 0.6 * w and not any(t in tracks[g] for g in range(max(f0, f - lost), f))]
                        if near:
                            tid = min(near, key=lambda t: abs(centre(tracks[f][t])[0] - centre(lastbox)[0]))
                if tid in tracks[f]:
                    out[f] = tracks[f][tid]; lastbox = out[f]; lost = 0
        seen = [f for f in range(a, b) if out[f] is not None]
        for i in range(len(seen) - 1):   # (gaps inside the shot: straight between)
            f0, f1 = seen[i], seen[i + 1]
            for f in range(f0 + 1, f1):
                w = (f - f0) / (f1 - f0)
                out[f] = [out[f0][k] * (1 - w) + out[f1][k] * w for k in range(4)]
        if seen:
            last = out[seen[-1]]
    if not any_pick:
        return None
    have = [f for f in range(L) if out[f] is not None]
    if not have:
        return None
    for f in range(L):   # (a shot with no one: the nearest box, so GVHMR has one every frame)
        if out[f] is None:
            out[f] = out[min(have, key=lambda g: abs(g - f))]
    return out


def main():
    hands = "--no-hands" not in sys.argv   # (985: "Their hands" is unticked)
    sys.argv = [a for a in sys.argv if a != "--no-hands"]
    if len(sys.argv) not in (6, 7):
        print("error usage: studio_export.py <video> <start> <length> <still 0|1> <out.json> [<picks.json>] [--no-hands]", flush=True)
        return 2
    video, start, length, still, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4] == "1", sys.argv[5]
    picks = None
    if len(sys.argv) == 7:
        with open(sys.argv[6], encoding="utf-8") as fh:
            picks = json.load(fh)
    if not os.path.isfile(video) or not (0 <= start <= 7200) or not (0.2 <= length <= 60):
        print("error the video or the part asked for isn't usable", flush=True)
        return 2
    work = tempfile.mkdtemp(prefix="studio-gvhmr-")
    try:
        return run(video, start, length, still, out, work, picks, hands)
    finally:
        shutil.rmtree(work, ignore_errors=True)   # (the cut part and GVHMR's working files: hundreds of MB a run)


CAMERA_STEP = ("flann", "knnmatch", "simplevo", "relpose", "cv2_matcher", "dpvo")


def camera_step_failed(tail):
    """True when GVHMR's last words are from its camera-following step (feature matching or visual odometry)."""
    low = " ".join(tail).lower()
    return any(k in low for k in CAMERA_STEP)


def no_one_found(tail):
    """True when GVHMR stopped because its finder saw nobody in the part."""
    said = " ".join(tail)
    return "get_one_track" in said and "IndexError" in said


def demo(clip, outdir, still, pct=8):
    """Runs GVHMR's own demo, passing its progress on (never below `pct`); returns its last lines."""
    cmd = [os.path.join(ROOT, "venv", "Scripts", "python.exe"), "tools/demo/demo.py", f"--video={clip}", f"--output_root={outdir}"] + (["-s"] if still else [])
    p = subprocess.Popen(cmd, cwd=GVHMR, env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    tail = []
    for line in p.stdout:
        tail = (tail + [line.rstrip()])[-40:]
        low = line.lower()
        for key, at in (("yolo", 20), ("vitpose", 40), ("vit", 45), ("hmr2", 60), ("feature", 60), ("slam", 70), ("simplevo", 70), ("gvhmr", 80), ("render", 85)):
            if key in low and at > pct:
                pct = at
                say(pct, "fitting a body")
    p.wait()
    return tail


def add_hands(clip, frames, work):
    """(670) Each frame's hands from WiLoR, put on `frames` as "hands". Never stops the run: Studio looks for the hands itself without them."""
    script = os.path.join(HERE, "studio_hands.py")
    need = [script] + [os.path.join(WILOR, *p) for p in (("pretrained_models", "wilor_final.ckpt"), ("pretrained_models", "detector.pt"), ("mano_data", "MANO_RIGHT.pkl"))]
    if not all(os.path.isfile(p) for p in need):
        return False
    say(92, "reading the hands")
    given, got = os.path.join(work, "body.json"), os.path.join(work, "hands.json")
    try:
        with open(given, "w", encoding="utf-8") as fh:
            json.dump([f["img"] for f in frames], fh)
        with open(os.path.join(work, "hands.txt"), "w", encoding="utf-8") as words:
            subprocess.run([os.path.join(ROOT, "venv", "Scripts", "python.exe"), script, clip, given, got], cwd=WILOR, env=env(), stdout=words, stderr=words, timeout=60 + len(frames) / 2, check=True)
        with open(got, encoding="utf-8") as fh:
            rows = json.load(fh)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"the hands couldn't be read: {e.__class__.__name__}", flush=True)
        return False
    for f, row in zip(frames, rows):
        if row:
            f["hands"] = row
    return True


def run(video, start, length, still, out, work, picks=None, hands=True):
    clip = os.path.join(work, "part.mp4")
    say(2, "cutting the part out")
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", video, "-t", f"{length:.3f}", "-an",
                        # (30 frames a second, evenly: a phone's varying rate would drift)
                        "-vf", "fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", clip], capture_output=True, text=True, env=env())
    if r.returncode or not os.path.isfile(clip):
        print("error the part couldn't be cut out of the video: " + (r.stderr or "").strip()[-200:], flush=True)
        return 3
    outdir = os.path.join(work, "out")
    if picks and picks.get("picks"):   # (0.53: the person picked, written where GVHMR's demo looks first)
        say(8, "finding the person you picked")
        boxes = picked_boxes(clip, picks["picks"], picks.get("cuts") or [])
        if boxes is None:
            print("error none of your clicks was on someone the helper could find: click the person again, nearer their middle", flush=True)
            return 5
        sys.path.insert(0, GVHMR)
        import torch
        from hmr4d.utils.geo.hmr_cam import get_bbx_xys_from_xyxy
        xyxy = torch.tensor(boxes, dtype=torch.float32)
        pre = os.path.join(outdir, "part", "preprocess")
        os.makedirs(pre, exist_ok=True)
        torch.save({"bbx_xyxy": xyxy, "bbx_xys": get_bbx_xys_from_xyxy(xyxy, base_enlarge=1.2).float()}, os.path.join(pre, "bbx.pt"))
    say(18 if picks else 8, "fitting a body on the graphics card")
    res = os.path.join(outdir, "part", "hmr4d_results.pt")
    tail = demo(clip, outdir, still)
    if not os.path.isfile(res) and not still and camera_step_failed(tail):
        # (0.60: GVHMR follows the camera by matching picture features between frames; a near-black stretch has none
        # and OpenCV stops. Studio only uses the body in the camera's own view, so a still-camera run gives the same
        # body. GVHMR keeps its earlier steps on disk, so this second run is quick.)
        say(70, "fitting a body (the video is too dark to follow the camera, so treating it as still)")
        still = True
        tail = demo(clip, outdir, True, 70)
    if not os.path.isfile(res):
        if no_one_found(tail):   # (1091: its own words for it are a line of its code)
            print("error no one was found", flush=True)
            return 6
        print("error GVHMR stopped: " + " | ".join(tail[-3:])[-300:], flush=True)
        return 4
    say(90, "building the body's joints")
    import numpy as np
    import torch
    import smplx
    pred = torch.load(res, map_location="cpu")
    prm = pred["smpl_params_incam"]
    model = smplx.create(os.path.join(GVHMR, "inputs", "checkpoints", "body_models"), model_type="smplx", gender="neutral",
                         num_pca_comps=12, flat_hand_mean=False)
    F = prm["body_pose"].shape[0]
    with torch.no_grad():
        o = model(global_orient=prm["global_orient"].float(), body_pose=prm["body_pose"].float(), betas=prm["betas"].float(),
                  transl=prm["transl"].float(), left_hand_pose=torch.zeros(F, 12), right_hand_pose=torch.zeros(F, 12),
                  expression=torch.zeros(F, 10), jaw_pose=torch.zeros(F, 3), leye_pose=torch.zeros(F, 3), reye_pose=torch.zeros(F, 3))
    J = o.joints.numpy()[:, MP_FROM_SMPLX, :]                       # (F, 33, 3), camera frame, metres
    hips = (J[:, 23] + J[:, 24]) / 2
    K = pred["K_fullimg"].numpy() if "K_fullimg" in pred else None
    import cv2
    cap = cv2.VideoCapture(clip)
    W, H = cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1, cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1
    fps = 30.0   # (the part was cut at an even 30 frames a second; GVHMR keeps every frame: one row each)
    cap.release()
    frames = []
    for f in range(F):
        pts = (J[f] - hips[f]).round(4).tolist()
        if K is not None:
            k = K[min(f, len(K) - 1)]
            z = np.maximum(J[f, :, 2], 1e-3)
            img = np.clip(np.stack([(k[0, 0] * J[f, :, 0] / z + k[0, 2]) / W, (k[1, 1] * J[f, :, 1] / z + k[1, 2]) / H], 1), -19, 19).round(4).tolist()
        else:   # (no camera from GVHMR: a plain one, about 55 degrees up and down)
            fl = H / 1.04
            img = np.clip(np.stack([(fl * J[f, :, 0] / np.maximum(J[f, :, 2], 1e-3) + W / 2) / W, (fl * J[f, :, 1] / np.maximum(J[f, :, 2], 1e-3) + H / 2) / H], 1), -19, 19).round(4).tolist()
        frames.append({"w": [p + [1.0] for p in pts], "img": img, "root": [round(float(hips[f, 0]), 4), round(float(hips[f, 2]), 4)]})
    if hands:
        add_hands(clip, frames, work)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"v": 1, "fps": round(float(fps), 3), "start": start, "length": length, "still": still, "frames": frames}, fh)
    say(100, "done")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - reported to Studio as a plain line
        print("error " + (str(e) or e.__class__.__name__)[:300], flush=True)
        sys.exit(1)
