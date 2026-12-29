"""Sims 2 Tracker Studio: the capture helper's body fit, quicker than GVHMR's own demo and for several people at once.

    python studio_body.py <part.mp4> <job.json> <out folder> [--plain]        (run from the helper's GVHMR folder)

studio_export.py runs it on the part it cut out. job.json: {"picks": [each person's clicks] or null (then "cuts" too),
"most": how many people when none was picked, "fit": the extra fitting step (nudge), "looks": the folder of the models that tell people
apart (studio_who.py), or null}. It uses GVHMR's
own models and code, only put together another way: people found in batches, the pictures of a
person cut out once for both of the big models, those two run in half precision with PyTorch's own fast attention (bf16;
fp16 stopped with a graphics card error in 6 of 9 runs), and no preview films drawn. The body moves 0.1 mm for it
(28 Dec 2026). --plain: ordinary precision throughout, for a graphics card that stops on the other.

A dark video is brightened before anything is looked for in it (only here: the film shown stays as it is).

Writes body.pt: {"people": [{"smpl_params_incam", "K_fullimg", "there": whether they're in the picture, a frame each, "who": which
person picked, or None}, ...], "turn": the camera's turn since the shot began, a frame each, "bright":
how much it was brightened, "cuts": the frame each new shot begins on, "doubts": [[which of the people, the frame, "check" or "lost"]], where it
wasn't plain who was who}, largest person first, or in the order they were picked. Exit code 5: a click was on no one; 6: no one was found.
"""
import json
import os
import sys

BATCH, HALF_BATCH = 16, 32
MOST_PIXELS = 1920 * 1080    # a frame bigger than this is made this size to find people in
CUT_PIXELS = 960 * 540       # and this size to cut their pictures from: GVHMR halves every video, however small
SMALL = 480                  # the width of the small copies kept, for how the camera turned
DARK = 60                    # a video whose light parts (its brightest tenth) average less than this of 255 is brightened
MOST_BRIGHT = 6.0
TURN_STEP = 6                # frames between looks at how the camera had turned
GROUND_NEAR = 1.5            # how far to either side of someone the ground is followed for their feet, in their own heights
DOWN = 0.8                   # how sure GVHMR must be that a foot is down for it to be held to the ground


def say(pct, what):
    print(f"progress {int(pct)} {what}", flush=True)


def brighten_by(light):
    """How many times brighter a video is made, from how bright its brightest tenth is (0 to 255): 1 when it's light enough."""
    return 1.0 if light >= DARK else round(min(MOST_BRIGHT, 1.6 * DARK / max(light, 1.0)), 2)


def biggest(tracks):
    """The people to follow when none was picked, largest in the picture first, as GVHMR chooses its one: the sum of a track's boxes."""
    area = {}
    for t in tracks:
        for i, b in t.items():
            area[i] = area.get(i, 0) + (b[2] - b[0]) * (b[3] - b[1])
    return sorted(area, key=area.get, reverse=True)


def there_enough(boxes, tracks, starts, at, share=0.25, least=0.1):
    """Whether someone followed is really there: seen for half a second or a tenth of the part, whichever is less (2243), and for more than a quarter
    and more than a second of the shot they were found in (at: the frame), or over half of one under two seconds (2261: a chair taken for a person
    for a moment, which had the real person's time in the other shots). Whatever numbers they had count together (2263)."""
    seen = [any(b == boxes[f] for b in t.values()) for f, t in enumerate(tracks)]
    a, b = max([0, *(s for s in starts if s <= at)]), min([len(tracks), *(s for s in starts if s > at)])
    return sum(seen) >= min(15, least * len(tracks)) and sum(seen[a:b]) > max(share * (b - a), min(30, 0.5 * (b - a)))


def carried_on(boxes, tracks):
    """Whether the one followed is there under more numbers than the largest's own."""
    own = biggest(tracks)[0]
    return any(boxes[f] != t.get(own) and any(boxes[f] == b for b in t.values()) for f, t in enumerate(tracks))


def several(tracks, most, choose, starts=(), unsure=None):
    """(None was picked) Up to `most` people, largest first, each followed as if clicked in the middle of their time in the picture, so
    someone lost for a moment and found under a new number stays one person, and into every shot (2204: they were followed only from the shot
    they're largest in): [their boxes, a frame each]. choose: studio_export's choose_people, given each one's click (its frame and place), and whether
    to go only by where they're plainly them.
    unsure ({how many were clicked: choose's doubts}, where people are told apart by their looks): after a cut, largest by all the shots they're
    plainly in, so someone large in one shot doesn't come before someone there in most."""
    def click(i):
        at = [f for f, t in enumerate(tracks) if i in t]
        b = tracks[at[len(at) // 2]][i]
        return at, (at[len(at) // 2], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    clicks, out, order, ends, alone = [], [], biggest(tracks), [*starts, len(tracks)], {}   # (alone: {a number: {frame: their box}, where they're plainly them})
    if unsure is not None and starts:
        order = order[:most * len(ends)]
        for i in order:
            got = choose([click(i)[1]], True)[0] or [None] * len(tracks)
            for a, e in zip([0, *starts], ends):
                if not any(a == x[1] for x in unsure[1]):
                    alone.setdefault(i, {}).update({f: b for f in range(a, e) for b in tracks[f].values() if b == got[f]})
        order.sort(key=lambda i: -sum((b[2] - b[0]) * (b[3] - b[1]) for b in alone.get(i, {}).values()))
    for i in order[:4 * most * len(ends)]:
        at, here = click(i)
        mine = alone.get(i) or {f: tracks[f][i] for f in at}
        if any(sum(o[f] == b for f, b in mine.items()) >= 0.3 * len(mine) or sum(o[f] == tracks[f][i] for f in at) >= 0.3 * len(at) for o in out):   # (someone followed already)
            continue
        got = choose([*clicks, here])
        if all(got) and (not out or there_enough(got[-1], tracks, starts, here[0])):
            clicks.append(here)
            out = got
        if len(out) == most:
            break
    return out


def sharpest(small, starts, np, reach=1):
    """(2206) The cuts put on the very frame the picture changes most, one either side of where they were worked out to be.
    (2318) Never beside another it was further from, as two put in by hand close together were (looks.js's sharpestCuts, alike)."""
    change = lambda f: float(np.abs(small[f].astype(np.int16) - small[f - 1].astype(np.int16)).mean())   # noqa: E731
    own = sorted(starts)
    out = [max((f for f in range(s - reach, s + reach + 1) if 0 < f < len(small)), key=lambda f: (change(f), -abs(f - s))) for s in own]
    once = lambda k, j: change(out[k]) >= 2 * max(change(f) if 0 < f < len(small) else 0 for f in (own[k], own[j]))   # noqa: E731 - (one plain change, marked twice)
    crowded = lambda k: out[k] != own[k] and any(0 <= j < len(own) and abs(own[j] - own[k]) > 1 and (abs(out[j] - out[k]) == 1 or out[j] == out[k] and not once(k, j)) for j in (k - 1, k + 1))   # noqa: E731
    while (k := next(filter(crowded, range(len(own))), None)) is not None:   # (each put back may crowd the one before)
        out[k] = own[k]
    return sorted(set(out))


def camera_turns(small, people, cuts, K, np, cv2):
    """How the camera had turned since each shot began, a frame each ((frames, 3, 3): a point's way from the camera then is this times
    its way from the first), from the background: what's found round the people (`people`: their boxes a frame, 0 to 1) in the
    small copies, matched with the shot's first picture, or with a later one once too little of that is left in view. Only a turn is looked for,
    so a shot where the camera travels, or that shows too little background, is left as not turning. GVHMR's own follower adds
    each step's slip to the last: it had a camera that stood still turning over 4 degrees in two clips of five."""
    L, (h, w) = len(small), small[0].shape[:2]
    out, sift, bf = np.repeat(np.eye(3)[None], L, 0), cv2.SIFT_create(800), cv2.BFMatcher()
    inv, rng, near = np.linalg.inv(K), np.random.default_rng(0), np.radians(0.35)

    def look(f):
        mask = np.full((h, w), 255, np.uint8)
        for x0, y0, x1, y1 in people[f]:
            m = 0.06 * (x1 - x0)
            mask[max(0, int((y0 - m) * h)):max(0, int((y1 + m) * h)), max(0, int((x0 - m) * w)):max(0, int((x1 + m) * w))] = 0
        k, d = sift.detectAndCompute(small[f], mask)
        if d is None or len(k) < 12:
            return None
        p = np.c_[np.array([q.pt for q in k]), np.ones(len(k))] @ inv.T
        return p / np.linalg.norm(p, axis=1, keepdims=True), d

    def fit(a, b):   # (the turn that takes ways `a` to ways `b`)
        u, _, vt = np.linalg.svd(np.swapaxes(b, -1, -2) @ a)
        s = np.ones(u.shape[:-1])
        s[..., 2] = np.sign(np.linalg.det(u @ vt))
        return (u * s[..., None, :]) @ vt

    def between(A, B):
        if A is None or B is None:
            return None
        good = [m[0] for m in bf.knnMatch(A[1], B[1], k=2) if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
        if len(good) < 12:
            return None
        a, b = A[0][[m.queryIdx for m in good]], B[0][[m.trainIdx for m in good]]
        two = rng.integers(0, len(a), (300, 2))
        two = two[two[:, 0] != two[:, 1]]
        x = lambda p: np.concatenate([p[two], np.cross(p[two[:, 0]], p[two[:, 1]])[:, None]], 1)   # (two ways and the one square to both fix a turn)
        Rs = fit(x(a), x(b))
        fits = np.linalg.norm(np.einsum("rij,nj->rni", Rs, a) - b[None], axis=-1) < near
        best = fits[fits.sum(1).argmax()]
        if best.sum() < 12 or best.mean() < 0.4:
            return None
        return fit(a[best], b[best])

    ends = [0] + [c for c in cuts if 0 < c < L] + [L]
    for a, b in zip(ends, ends[1:]):
        if b - a < 2 * TURN_STEP:
            continue
        at = list(range(a, b - 1, TURN_STEP)) + [b - 1]
        key, base, last, turns = look(a), np.eye(3), None, [np.eye(3)]
        for f in at[1:]:
            now = look(f)
            R = between(key, now)
            if R is None and last is not None:   # (the first picture has left the view: on from the one before this)
                key, base = last, turns[-1]
                R = between(key, now)
            if R is None:
                break
            turns.append(R @ base)
            last = now
        if len(turns) < len(at):
            continue
        for (f, R), (g, S) in zip(zip(at, turns), zip(at[1:], turns[1:])):   # (evenly between two looks)
            step = cv2.Rodrigues(S @ R.T)[0]
            for k in range(f, g + 1):
                out[k] = cv2.Rodrigues(step * (k - f) / (g - f))[0] @ R
    return out


def ground_by(small, people, boxes, cuts, np, cv2, leave=()):
    """How the ground beside each person's feet crossed the picture since the frame before, a person and a frame each (2 rows of 3, in the
    small copies' pixels; None where too little of it could be followed). It needs no turn of the camera, so it's there where
    camera_turns finds none. people: everyone's boxes a frame (0 to 1), left out; boxes: the ones the bodies are fitted to; leave:
    frames that don't need it."""
    L, (h, w) = len(small), small[0].shape[:2]
    out = [[None] * L for _ in boxes]
    look = {"winSize": (21, 21)}
    for f in range(1, L):
        if f in cuts or f in leave:
            continue
        clear = np.full((h, w), 255, np.uint8)
        for x0, y0, x1, y1 in people[f - 1] + people[f]:
            m = 0.04 * (x1 - x0)
            clear[max(0, int((y0 - m) * h)):max(0, int((y1 + 0.2 * m) * h)), max(0, int((x0 - m) * w)):max(0, int((x1 + m) * w))] = 0
        for k, of in enumerate(boxes):
            x0, y0, x1, y1 = of[f - 1]
            mask, far = clear.copy(), GROUND_NEAR * (y1 - y0) * h
            mask[:max(0, int((y1 - 0.45 * (y1 - y0)) * h))] = 0   # (the ground, and what stands on it)
            mask[:, :max(0, int(x0 * w - far))] = 0
            mask[:, max(0, int(x1 * w + far)):] = 0
            p = cv2.goodFeaturesToTrack(small[f - 1], 250, 0.005, 5, mask=mask)
            if p is None or len(p) < 10:
                continue
            q, s, _ = cv2.calcOpticalFlowPyrLK(small[f - 1], small[f], p, None, **look)
            r, t, _ = cv2.calcOpticalFlowPyrLK(small[f], small[f - 1], q, None, **look)
            ok = (s.ravel() > 0) & (t.ravel() > 0) & (np.linalg.norm((r - p)[:, 0], axis=1) < 0.5)   # (there and back again to the same spot)
            if ok.sum() < 10:
                continue
            M, fits = cv2.estimateAffine2D(p[ok], q[ok], ransacReprojThreshold=0.7)
            if M is not None and fits.sum() >= 8 and fits.mean() > 0.4:
                out[k][f] = M
    return out


def seen_at(found, gap=15):
    """Whether they're there, a frame each: lost for under half a second counts as there (someone passing in front of them)."""
    out, k = list(found), 0
    while k < len(out):
        if out[k]:
            k += 1
            continue
        end = next((j for j in range(k, len(out)) if out[j]), len(out))
        if end - k < gap:
            out[k:end] = [True] * (end - k)
        k = end
    return out


def size_of(clip, cv2):
    """The part's width and height, and how much smaller it's read."""
    cap = cv2.VideoCapture(clip)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return w, h, min(1.0, (MOST_PIXELS / max(1, w * h)) ** 0.5)


def frames_of(clip, scale, table, cv2):
    """The part's frames (BGR), one after another; table: each brightness made what, or None."""
    cap = cv2.VideoCapture(clip)
    while True:
        ok, im = cap.read()
        if not ok:
            break
        if scale < 1:
            im = cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        yield im if table is None else table[im]
    cap.release()


def light_of(clip, np, cv2, looks=16):
    """How bright the part's light parts are (0 to 255): the middle of a few looks, so one flash doesn't count for the whole."""
    cap = cv2.VideoCapture(clip)
    n, got = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1, []
    for k in range(looks):
        cap.set(cv2.CAP_PROP_POS_FRAMES, k * n // looks)
        ok, im = cap.read()
        if ok:
            x = np.sort(im[::8, ::8].max(-1).ravel())
            got.append(x[-max(1, x.size // 10):].mean())
    cap.release()
    return float(np.median(got)) if got else 255.0


def find_people(clip, scale, table, sure, np, cv2):
    """([{person's number: box in the video's own pixels}, ...], a frame each, by GVHMR's own YOLOv8 with BoT-SORT; small grey copies of
    the frames). sure: how sure of someone it must be: 0.5 as GVHMR has it, 0.25 when the player clicked them."""
    from types import SimpleNamespace
    from ultralytics import YOLO
    from ultralytics.trackers.bot_sort import BOTSORT
    from ultralytics.utils import checks, yaml_load
    model = YOLO("inputs/checkpoints/yolo/yolov8x.pt")
    follow = BOTSORT(SimpleNamespace(**dict(yaml_load(checks.check_yaml("botsort.yaml")), gmc_method="none")), frame_rate=30)
    cap = cv2.VideoCapture(clip)
    total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    cap.release()
    out, small, some = [], [], []

    def take():
        for im, r in zip(some, model.predict(some, device="cuda", conf=sure, classes=0, verbose=False)):
            got = follow.update(r.boxes.cpu().numpy(), im)
            out.append({int(x[4]): [float(c) / scale for c in x[:4]] for x in got})
            grey = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
            small.append(cv2.resize(grey, (SMALL, max(2, round(SMALL * im.shape[0] / im.shape[1]))), interpolation=cv2.INTER_AREA))
        some.clear()
        say(8 + 14 * min(1, len(out) / total), "finding the people")
    for im in frames_of(clip, scale, table, cv2):
        some.append(im)
        if len(some) == BATCH:
            take()
    if some:
        take()
    return out, small


def fast_attention(module, F):
    """PyTorch's own attention in place of the models' written-out one: the same sums, much sooner."""
    for m in module.modules():
        if type(m).__name__ == "Attention" and hasattr(m, "qkv") and hasattr(m, "scale"):
            def forward(x, m=m):
                b, n, c = x.shape
                q, k, val = m.qkv(x).reshape(b, n, 3, m.num_heads, -1).permute(2, 0, 3, 1, 4)
                return m.proj(F.scaled_dot_product_attention(q, k, val).transpose(1, 2).reshape(b, n, -1))
            m.forward = forward


def main():
    clip, job_file, outdir, plain = sys.argv[1], sys.argv[2], sys.argv[3], "--plain" in sys.argv[4:]
    with open(job_file, encoding="utf-8") as fh:
        job = json.load(fh)
    sys.path.insert(0, os.getcwd())
    import cv2
    import numpy as np
    import torch
    import torch.nn.functional as F
    torch.backends.cuda.enable_flash_sdp(False)
    half = not plain and torch.cuda.is_bf16_supported()
    W, H, scale = size_of(clip, cv2)
    bright, table = brighten_by(light_of(clip, np, cv2)), None
    if bright > 1:
        table = np.clip(np.arange(256) * bright, 0, 255).astype(np.uint8)
        print(f"note a dark video: brightened {bright} times", flush=True)
    from hmr4d.utils.net_utils import moving_average_smooth
    tracks, small = find_people(clip, scale, table, 0.25 if job.get("picks") else 0.5, np, cv2)
    L = len(tracks)
    from studio_export import camera_back, choose_people, cut_frames, turned_frames
    starts, most = sharpest(small, cut_frames(job.get("cuts") or [], L), np), int(job.get("most") or 1)   # (the frame each new shot begins on)
    looks, unsure, walks = {}, {}, {}   # (unsure: {how many were followed: where it wasn't plain who was who})
    if job.get("looks") and len({i for t in tracks for i in t}) > 1:
        try:
            import studio_who
            say(21, "telling people apart")
            tracks, looks = studio_who.parted(tracks, studio_who.looks_of(frames_of(clip, scale, table, cv2), scale, tracks, job["looks"], np, cv2))
        except Exception as e:   # noqa: BLE001 - without it they're told apart by place, as before
            looks = {}
            print(f"note people told apart by place only: {e.__class__.__name__}: {e}"[:300], flush=True)

    def clearest(clicks, plainly=False):
        unsure[len(clicks)] = []
        return choose_people(tracks, W, H, [[{"t": f / 30, "x": x / W, "y": y / H}] for f, x, y in clicks], [c / 30 for c in starts], back=most, looks=looks, doubts=unsure[len(clicks)], walks=walks, plainly=plainly)
    # (who the player picked, by studio_export's own choice from the tracks; or the clearest few, or one through its cuts (2242) and its numbers (2263))
    if job.get("picks"):
        got = choose_people(tracks, W, H, job["picks"], job.get("cuts") or [], starts=starts, looks=looks, doubts=unsure.setdefault(len(job["picks"]), []))
    else:
        got = several(tracks, most, clearest, starts, unsure if looks else None)
    doubts, ends = [], [*starts, L]
    if job.get("picks") or most > 1 or starts or got and carried_on(got[0], tracks):
        if job.get("picks") and all(b is None for b in got):
            return 5
        who = [k for k, b in enumerate(got) if b is not None]
        there = [seen_at([any(t == got[k][f] for t in tracks[f].values()) for f in range(L)]) for k in who]
        xyxy = [torch.tensor(got[k], dtype=torch.float32) for k in who]
        doubts = sorted({(who.index(k), f, sort) for k, f, sort in unsure.get(len(got), []) if k in who}, key=lambda x: (x[1], x[0]))
        if len(who) == 1:   # (one person is there throughout, someone passing in front of them or not, but for a whole shot they weren't found in)
            real = [any(t == got[who[0]][f] for t in tracks[f].values()) for f in range(L)]
            gone = {f for a, e in zip([0, *starts], ends) if not any(real[a:e]) for f in range(a, e)}
            there = [[f not in gone for f in range(L)] if gone else None]
        who = who if job.get("picks") else [None] * len(who)
    else:   # (one person, the largest, as GVHMR chooses)
        who, there, xyxy = [None], [None], []
        for i in biggest(tracks)[:1]:
            at = [f for f in range(L) if i in tracks[f]]
            b = np.array([tracks[f][i] for f in at])
            x = torch.tensor(np.stack([np.interp(np.arange(L), at, b[:, k]) for k in range(4)], 1)).float()
            for _ in range(2):   # (as GVHMR smooths its own)
                x = moving_average_smooth(x, window_size=5, dim=0)
            xyxy.append(x)
    torch.cuda.empty_cache()
    if not xyxy:
        return 6
    from hmr4d.utils.preproc.vitfeat_extractor import IMAGE_MEAN, IMAGE_STD, crop_and_resize
    from hmr4d.utils.geo.hmr_cam import estimate_K, get_bbx_xys_from_xyxy
    from hmr4d.utils.geo_transform import compute_cam_angvel
    from hmr4d.utils.kpts.kp2d_utils import keypoints_from_heatmaps
    from hmr4d.utils.geo.flip_utils import flip_heatmap_coco17

    P, bs = len(xyxy), HALF_BATCH if half else BATCH
    say(23, "fitting a body" if P == 1 else f"fitting {P} bodies")
    # (GVHMR's own pictures of a person, 256 pixels, cut out for all of them at once)
    scale = min(1.0, (CUT_PIXELS / max(1, W * H)) ** 0.5)
    boxes, cuts, places = [get_bbx_xys_from_xyxy(b, base_enlarge=1.2).float() for b in xyxy], [[] for _ in xyxy], [[] for _ in xyxy]
    for f, whole in enumerate(frames_of(clip, scale, table, cv2)):
        for k, xys in enumerate(boxes):
            d, im = float(xys[f, 2]) * scale / 512, whole
            if d > 1.1:
                im = cv2.GaussianBlur(im, (5, 5), (d - 1) / 2)
            im, b = crop_and_resize(im, xys[f, :2] * scale, xys[f, 2] * scale, 256, enlarge_ratio=1.0)
            cuts[k].append(im[..., ::-1].copy()); places[k].append(b)
    cuts, places = [torch.from_numpy(np.stack(c)) for c in cuts], [(torch.from_numpy(np.stack(b)) / scale).float() for b in places]

    def ready(t):   # (kept as plain pictures, a quarter of the size, and made ready a batch at a time)
        return ((t.cuda().float() / 255 - torch.as_tensor(IMAGE_MEAN).cuda().float()) / torch.as_tensor(IMAGE_STD).cuda().float()).permute(0, 3, 1, 2)

    use = lambda: torch.autocast("cuda", torch.bfloat16, enabled=half)
    pts, fts = [], []
    say(24, "fitting a body" if P == 1 else f"fitting {P} bodies")
    from hmr4d.utils.preproc.vitpose_pytorch import build_model
    model = build_model("ViTPose_huge_coco_256x192", "inputs/checkpoints/vitpose/vitpose-h-multi-coco.pth").cuda().eval()
    fast_attention(model, F)
    for k in range(P):
        rows = []
        for j in range(0, L, bs):
            with torch.no_grad(), use():
                x = ready(cuts[k][j:j + bs])[:, :, :, 32:224]
                a, b = model(torch.cat([x, x.flip(3)])).float().chunk(2)
            hm, at = (a + flip_heatmap_coco17(b)) / 2, places[k][j:j + bs]
            size = (torch.cat((at[:, [2]] * 24 / 32, at[:, [2]]), 1) / 200).numpy()
            p, c = keypoints_from_heatmaps(heatmaps=hm.cpu().numpy(), center=at[:, :2].numpy(), scale=size, use_udp=True)
            rows.append(np.concatenate((p, c), -1))
        pts.append(torch.from_numpy(np.concatenate(rows)).float())
        say(28 + 20 * (k + 1) / P, "fitting a body" if P == 1 else f"fitting {P} bodies")
    del model
    torch.cuda.empty_cache()
    from hmr4d.network.hmr2 import load_hmr2
    model = load_hmr2().cuda().eval()
    fast_attention(model, F)
    for k in range(P):
        with torch.no_grad(), use():
            fts.append(torch.cat([model({"img": ready(cuts[k][j:j + bs])}).float().cpu() for j in range(0, L, bs)]))
        say(50 + 20 * (k + 1) / P, "fitting a body" if P == 1 else f"fitting {P} bodies")
    del model
    torch.cuda.empty_cache()
    if not all(torch.isfinite(x).all() for x in pts + fts):
        raise RuntimeError("half precision gave numbers that aren't")
    say(71, "following the camera")
    f = float((SMALL ** 2 + small[0].shape[0] ** 2) ** 0.5)   # (the lens the body is fitted with)
    lens = np.array([[f, 0, SMALL / 2], [0, f, small[0].shape[0] / 2], [0, 0, 1.0]])
    them = [[(b[0] / W, b[1] / H, b[2] / W, b[3] / H) for b in t.values()] for t in tracks]
    turn = torch.eye(3).repeat(L, 1, 1)   # (1594: as with a still camera, where it can't be followed)
    try:
        turn = torch.from_numpy(camera_turns(small, them, starts, lens, np, cv2)).float()
    except (cv2.error, np.linalg.LinAlgError) as e:   # (the body is fitted all the same)
        print(f"note the camera couldn't be followed: {e.__class__.__name__}", flush=True)
    import hydra
    import hmr4d.model.gvhmr.gvhmr_pl_demo  # noqa: F401 - registers the model
    from hydra import compose, initialize_config_module
    from hmr4d.configs import register_store_gvhmr
    with initialize_config_module(version_base="1.3", config_module="hmr4d.configs"):
        register_store_gvhmr()
        cfg = compose(config_name="demo", overrides=["video_name=part", "static_cam=True"])
        model = hydra.utils.instantiate(cfg.model, _recursive_=False)
    model.load_pretrained_model(cfg.ckpt_path)
    model = model.eval().cuda()
    K, still, people, down = estimate_K(W, H).repeat(L, 1, 1), torch.eye(3).repeat(L, 1, 1), [], []
    for k in range(P):   # (as with a still camera: following it moves the body 1 to 7 mm, and Studio wants it as the camera sees it)
        with torch.no_grad():
            got = model.predict({"length": torch.tensor(L), "bbx_xys": places[k], "kp2d": pts[k], "K_fullimg": K, "cam_angvel": compute_cam_angvel(still), "f_imgseq": fts[k]}, static_cam=True)
        people.append({"smpl_params_incam": {a: b.detach().float().cpu() for a, b in got["smpl_params_incam"].items()}, "K_fullimg": K, "there": there[k], "who": who[k]})
        down.append(got["net_outputs"]["static_conf_logits"][0, :, :4].sigmoid().float().cpu())   # (left ankle and foot, right ankle and foot)
    del model
    torch.cuda.empty_cache()
    say(76, "fitting a body" if P == 1 else f"fitting {P} bodies")
    if job.get("fit"):
        say(84, "bringing the body onto the picture" if P == 1 else "bringing the bodies onto the picture")
        try:
            back = camera_back(turn.tolist(), starts)
            ground = None
            try:
                by = ground_by(small, them, [[(b[0] / W, b[1] / H, b[2] / W, b[3] / H) for b in x.tolist()] for x in xyxy], starts, np, cv2, turned_frames(back))
                ground = (by, down, W / SMALL)
            except (cv2.error, ValueError) as e:   # (the step does without it)
                print(f"note the ground by their feet couldn't be followed: {e.__class__.__name__}", flush=True)
            nudge(people, pts, places, K[0], torch, back=back, ground=ground)
        except Exception as e:  # noqa: BLE001 - an extra: GVHMR's own body does without it (nudge changes it only at its end)
            print(f"note the body couldn't be brought onto the picture: {e.__class__.__name__}: {e}"[:300], flush=True)
    torch.save({"people": people, "turn": turn, "bright": bright, "cuts": starts, "doubts": [list(d) for d in doubts]}, os.path.join(outdir, "body.pt"))
    return 0


COCO, SMPL = list(range(5, 17)), [16, 17, 18, 19, 20, 21, 1, 2, 4, 5, 7, 8]   # (shoulders to ankles, in ViTPose's order and SMPL-X's)
FEET = [7, 8, 10, 11]   # (ankles and the balls of the feet, in SMPL-X's)


def nudge(people, pts, places, K, torch, steps=80, still=2000, back=None, ground=None, hold=6000):
    """(the extra fitting step, 28 Dec 2026) GVHMR's body often sits a little off the points found in the picture. Each
    joint is turned a little onto them, kept near GVHMR's own answer and as steady as it. A foot standing still is left still
    (`still`): without that, planted feet slid three times as far. Where the camera turned, `back` (camera_back's, a frame each)
    takes its turn out before the feet are measured (1596): a planted foot crosses the picture then. Only the joints are worked
    out, not the skin, as a minute of six people would need more memory than a graphics card has. Changes `people` in place,
    only at its end. The clips its numbers were picked on: README (1595).
    `ground` (29 Dec 2026): ground_by's answer, GVHMR's own say of when a foot is down, and the small copies' scale. Those feet are held
    to the ground beside them in the picture (`hold`), which works whether or not the camera's turn was found."""
    import smplx
    from pytorch3d.transforms import axis_angle_to_matrix, matrix_to_axis_angle, matrix_to_rotation_6d, rotation_6d_to_matrix
    B, L = len(people), len(pts[0])
    was = {a: torch.cat([p["smpl_params_incam"][a] for p in people]).cuda() for a in ("global_orient", "body_pose", "betas", "transl")}
    n, K, kp = B * L, K.cuda(), torch.cat(pts).cuda()
    body = smplx.create("inputs/checkpoints/body_models", model_type="smplx", gender="neutral", num_pca_comps=12, flat_hand_mean=False)
    with torch.no_grad():   # (where each joint is on a body of this build standing straight, from the joint it hangs on)
        at_rest = lambda x: torch.einsum("jv,v...->j...", body.J_regressor[:25], x)
        rest = at_rest(body.v_template).cuda() + torch.einsum("jck,nk->njc", at_rest(body.shapedirs[..., :10]).cuda(), was["betas"])
        parent = body.parents[:25].tolist()
        bone = torch.cat([rest[:, :1], rest[:, 1:] - rest[:, parent[1:]]], 1)
    del body

    def joints(R, at):   # (the first 25 of SMPL-X's own joints)
        way, spot = [R[:, 0]], [bone[:, 0]]
        for k in range(1, 25):
            q = parent[k]
            spot.append(spot[q] + (way[q] @ bone[:, k, :, None])[..., 0])
            way.append(way[q] @ R[:, k] if k < 22 else way[q])   # (the jaw and eyes are held still)
        return torch.stack(spot, 1) + at[:, None]
    want, size = kp[:, COCO, :2], torch.cat(places)[:, 2].cuda()[:, None, None]
    sure = (kp[:, COCO, 2].clamp(0, 1) - 0.3).clamp(min=0) / 0.7
    turns = lambda d: rotation_6d_to_matrix(first + d)
    shake = lambda x: ((lambda y: y[:, 2:] - 2 * y[:, 1:-1] + y[:, :-2])(x.view(B, L, *x.shape[1:])) ** 2).flatten(2).sum(2).mean()
    hips = lambda j: j - j[:, [1, 2]].mean(1, keepdim=True)
    first = matrix_to_rotation_6d(axis_angle_to_matrix(torch.cat([was["global_orient"], was["body_pose"]], 1).view(n, 22, 3)))
    with torch.no_grad():
        own = joints(turns(0), was["transl"])
        out = None if back is None else torch.tensor(back, dtype=own.dtype, device=own.device)
        there = lambda x: x if out is None else torch.einsum("lrc,blkc->blkr", out, x)
        moved = lambda j: (lambda x: x[:, 1:] - x[:, :-1])(there(j[:, FEET].view(B, L, 4, 3)))
        planted = (1 - moved(own).norm(dim=-1) * 30 / 0.5).clamp(min=0)   # (1 for a foot standing still, 0 from half a metre a second)
        if ground is not None:
            by, sure_down, scale = ground
            none = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
            by_ok = torch.tensor([[M is not None for M in one[1:]] for one in by]).cuda()
            M = torch.tensor([[none if M is None else [[*r[:2], r[2] * scale] for r in M.tolist()] for M in one[1:]] for one in by]).float().cuda()
            c = torch.stack(sure_down).cuda()[:, :, [0, 2, 1, 3]] > DOWN   # (in FEET's order)
            shown = (kp[:, [15, 16, 15, 16], 2] > 0.5).view(B, L, 4)   # (its ankle found in the picture: with the feet out of it, what's beside them is something else)
            held = (c[:, 1:] & c[:, :-1] & shown[:, 1:] & shown[:, :-1] & by_ok[..., None]).float()
    on = lambda j: torch.stack([K[0, 0] * j[..., 0] / j[..., 2] + K[0, 2], K[1, 1] * j[..., 1] / j[..., 2] + K[1, 2]], -1)   # noqa: E731 (where it is in the picture)

    def slipped(j):   # (how far each foot went over the ground since the frame before, in boxes)
        u = on(j[:, FEET]).view(B, L, 4, 2)
        return (u[:, 1:] - torch.einsum("blrc,blkc->blkr", M[..., :2], u[:, :-1]) - M[:, :, None, :, 2]) / size.view(B, L, 1, 1)[:, 1:]
    d, at = torch.zeros_like(first, requires_grad=True), torch.zeros_like(was["transl"], requires_grad=True)
    opt = torch.optim.Adam([d, at], lr=0.02)
    for _ in range(steps):
        j = joints(turns(d), was["transl"] + at)
        uv = on(j[:, SMPL])
        e = ((uv - want) / size).norm(dim=-1) * 20
        loss = (sure * torch.where(e < 1, 0.5 * e * e, e - 0.5)).sum(1).mean() + 4 * (d ** 2).flatten(1).sum(1).mean()
        if L > 2:
            loss = loss + 6 * (4 * shake(d) + 40 * shake(hips(j) - hips(own))) + 2 * shake(at)
            loss = loss + still * (planted * ((moved(j) - moved(own)) ** 2).sum(-1)).sum(2).mean()
            if ground is not None:
                loss = loss + hold * (held * (slipped(j) ** 2).sum(-1)).sum(2).mean()
        opt.zero_grad(); loss.backward(); opt.step()
    if not torch.isfinite(d).all() or not torch.isfinite(at).all():
        print("note the body couldn't be brought onto the picture: its numbers weren't usable", flush=True)
        return   # (GVHMR's own answer stays)
    with torch.no_grad():
        aa, tr = matrix_to_axis_angle(turns(d)).cpu(), (was["transl"] + at).cpu()
    for k, p in enumerate(people):
        p["smpl_params_incam"].update(global_orient=aa[k * L:k * L + L, 0], body_pose=aa[k * L:k * L + L, 1:].reshape(L, 63), transl=tr[k * L:k * L + L])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - studio_export.py tries again in ordinary precision, then GVHMR's own way
        print(f"error {e.__class__.__name__}: {e}"[:300], flush=True)
        sys.exit(1)
