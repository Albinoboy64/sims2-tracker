"""Sims 2 Tracker Studio: the hands in a part of a video, for the capture helper's run (670).

    python studio_hands.py <part.mp4> <frames.json> <out.json>        (run from the helper's WiLoR folder)

studio_export.py runs it on the part it cut out, once the body is done. frames.json: each frame's 33 points in the
picture (0 to 1), which say where the hands should be. WiLoR's detector looks round the body in every second frame
(Studio copies 15 frames a second of 30), the find nearest each wrist and of the right side is that hand, and WiLoR
reads it. out.json: [{"l", "r"}], one row per frame, each hand its 21 points (MediaPipe's order, from the wrist) in
metres in the camera's frame, x right, y down, z away; a hand that wasn't found is left out, and Studio looks for it itself.

The hands' WiLoR models can't be passed on, so nothing of them is in Studio: this only uses a copy set up by hand.
"""
import json
import os
import sys

EVERY = 2         # frames between looks: 15 a second
BATCH = 16
SURE = 0.25       # the detector's lowest confidence: a find must also sit by the wrist


def box_round(pts, reach, w, h):
    """The part of the picture round the body, a bit more than a forearm out: a small hand is seen larger there."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = max(0, int(min(xs) - reach)), max(0, int(min(ys) - reach))
    x1, y1 = min(w, int(max(xs) + reach)), min(h, int(max(ys) + reach))
    return (x0, y0, x1, y1) if x1 - x0 >= 16 and y1 - y0 >= 16 else None


def hands_of(pts, boxes, sides, reach):
    """Which of the detector's boxes is each hand: of its side (0 left, 1 right) and nearest the hand, which lies a little past
    the wrist along the forearm. {"l": box number, "r": box number}, a hand left out when none is within 0.6 of a forearm."""
    out = {}
    for key, elbow, wrist, side in (("l", 13, 15, 0), ("r", 14, 16, 1)):
        at = [pts[wrist][k] + 0.3 * (pts[wrist][k] - pts[elbow][k]) for k in (0, 1)]
        far = [((b[0] + b[2]) / 2 - at[0], (b[1] + b[3]) / 2 - at[1]) for b in boxes]
        near = sorted(((dx * dx + dy * dy) ** 0.5, j) for j, (dx, dy) in enumerate(far) if int(sides[j]) == side)
        if near and near[0][0] < 0.6 * reach:
            out[key] = near[0][1]
    return out


def arm_length(pts):
    """The longest of the four halves of the arms in the picture: the ruler the rest is measured by."""
    return max(((pts[a][0] - pts[b][0]) ** 2 + (pts[a][1] - pts[b][1]) ** 2) ** 0.5 for a, b in ((11, 13), (12, 14), (13, 15), (14, 16)))


def main():
    import cv2
    import numpy as np
    import torch
    sys.path.insert(0, os.getcwd())
    from ultralytics import YOLO
    from wilor.datasets.vitdet_dataset import ViTDetDataset
    from wilor.models import load_wilor
    from wilor.utils import recursive_to
    with open(sys.argv[2], encoding="utf-8") as fh:
        body = json.load(fh)
    model, cfg = load_wilor("./pretrained_models/wilor_final.ckpt", "./pretrained_models/model_config.yaml")
    model = model.cuda().eval()
    find = YOLO("./pretrained_models/detector.pt").to("cuda")
    cap, rows = cv2.VideoCapture(sys.argv[1]), [{} for _ in body]
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def read(batch):   # [(frame number, picture, points in it, arm length, the part looked at)]
        found = find([im[y0:y1, x0:x1] for _, im, _, _, (x0, y0, x1, y1) in batch], conf=SURE, imgsz=960, verbose=False)
        sets, whose = [], []
        for (f, im, pts, arm, (x0, y0, _, _)), r in zip(batch, found):
            boxes = r.boxes.xyxy.cpu().numpy() + np.array([x0, y0, x0, y0]) if len(r.boxes) else []
            got = hands_of(pts, boxes, r.boxes.cls.cpu().numpy() if len(r.boxes) else [], arm)
            if got:
                sets.append(ViTDetDataset(cfg, im, np.array([boxes[j] for j in got.values()]), np.array([float(k == "r") for k in got], dtype=np.float32), rescale_factor=2.0))
                whose += [(f, k) for k in got]
        if not sets:
            return
        done = []
        for part in torch.utils.data.DataLoader(torch.utils.data.ConcatDataset(sets), batch_size=32, shuffle=False, num_workers=0):
            with torch.no_grad():
                done.append(model(recursive_to(part, "cuda"))["pred_keypoints_3d"].float().cpu().numpy())
        for (f, k), pts3 in zip(whose, np.concatenate(done)):
            if k == "l":   # (WiLoR reads a left hand as a right one in a mirror)
                pts3 = pts3 * np.array([-1, 1, 1])
            rows[f][k] = pts3.round(4).tolist()

    batch = []
    for f, img01 in enumerate(body):
        if not cap.grab():
            break
        if f % EVERY:
            continue
        ok, im = cap.retrieve()
        pts = [(p[0] * w, p[1] * h) for p in img01]
        arm = arm_length(pts)
        part = box_round(pts, 0.8 * arm, w, h) if ok and arm > 4 else None
        if part:
            batch.append((f, im, pts, arm, part))
        if len(batch) == BATCH:
            read(batch)
            batch = []
            print(f"hands {f + 1} {len(body)}", flush=True)
    if batch:
        read(batch)
    cap.release()
    with open(sys.argv[3], "w", encoding="utf-8") as fh:
        json.dump(rows, fh)
    return 0


if __name__ == "__main__":
    sys.exit(main())
