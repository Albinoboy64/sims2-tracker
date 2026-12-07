"""Sims 2 Tracker Studio: the capture helper's run for Studio's Copy movement (0.32).

    python studio_export.py <video> <start seconds> <length seconds> <still 0|1> <out.json>

1. Cuts the part out of the video (ffmpeg, from tools\\ffmpeg).
2. Runs GVHMR's own demo on it, unchanged (tools/demo/demo.py, -s when the camera stood still).
3. Rebuilds the body in the camera's frame (SMPL-X, as GVHMR builds it: "supermotion", neutral, 12 hand PCA values,
   flat_hand_mean False; smplx 0.1.28 joints: 0-21 body, 25-54 hands, 55 nose, 56/57 eyes, 58/59 ears, 60-65 toes and
   heels, 66-75 fingertips) and writes, for each frame, MediaPipe Pose's 33 points from it (the same numbering Studio
   reads), centred on the hips, in metres, in the camera's frame (x right, y down, z away: OpenCV, as MediaPipe's world
   points are); each point's place in the picture (0 to 1, through GVHMR's camera); and where the hips are from the
   camera ([across, away], metres).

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


def main():
    if len(sys.argv) != 6:
        print("error usage: studio_export.py <video> <start> <length> <still 0|1> <out.json>", flush=True)
        return 2
    video, start, length, still, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4] == "1", sys.argv[5]
    if not os.path.isfile(video) or not (0 <= start <= 7200) or not (0.2 <= length <= 60):
        print("error the video or the part asked for isn't usable", flush=True)
        return 2
    work = tempfile.mkdtemp(prefix="studio-gvhmr-")
    try:
        return run(video, start, length, still, out, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)   # (the cut part and GVHMR's working files: hundreds of MB a run)


def run(video, start, length, still, out, work):
    clip = os.path.join(work, "part.mp4")
    say(2, "cutting the part out")
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", video, "-t", f"{length:.3f}", "-an",
                        # (30 frames a second, evenly: a phone's varying rate would drift)
                        "-vf", "fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", clip], capture_output=True, text=True, env=env())
    if r.returncode or not os.path.isfile(clip):
        print("error the part couldn't be cut out of the video: " + (r.stderr or "").strip()[-200:], flush=True)
        return 3
    say(8, "finding the person on the graphics card")
    outdir = os.path.join(work, "out")
    cmd = [os.path.join(ROOT, "venv", "Scripts", "python.exe"), "tools/demo/demo.py", f"--video={clip}", f"--output_root={outdir}"] + (["-s"] if still else [])
    p = subprocess.Popen(cmd, cwd=GVHMR, env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    pct, tail = 8, []
    for line in p.stdout:
        tail = (tail + [line.rstrip()])[-12:]
        low = line.lower()
        for key, at in (("yolo", 20), ("vitpose", 40), ("vit", 45), ("hmr2", 60), ("feature", 60), ("slam", 70), ("simplevo", 70), ("gvhmr", 80), ("render", 85)):
            if key in low and at > pct:
                pct = at
                say(pct, "fitting a body")
    p.wait()
    res = os.path.join(outdir, "part", "hmr4d_results.pt")
    if not os.path.isfile(res):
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
