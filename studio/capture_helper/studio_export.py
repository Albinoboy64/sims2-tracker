"""Sims 2 Tracker Studio: the capture helper's run for Studio's Copy movement (0.32).

    python studio_export.py <video> <start seconds> <length seconds> <still 0|1> <out.json> [<picks.json>]

(0.53) picks.json, when the player picked who to follow: {"picks": [{"t": seconds into the part, "x", "y": 0 to 1, "who": 0 to 5}],
"cuts": [seconds into the part]}. Then the person is found shot by shot before GVHMR runs (YOLOv8, the same model
GVHMR uses, at a lower confidence, with its own tracker), the one under each click kept, and their boxes written as
GVHMR's preprocess/bbx.pt, which its demo then uses instead of its own choice (the one seen most).

1. Cuts the part out of the video (ffmpeg, from tools\\ffmpeg).
2. Fits the body with GVHMR's models by studio_body.py, or if that stops, by GVHMR's own demo, unchanged
   (tools/demo/demo.py, -s when the camera stood still): --old-way goes straight to it.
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
import math
import os
import re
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


def cut_frames(cuts, L, fps=30.0):
    """(2206) The frame each new shot begins on, once the part is cut out at `fps`: ffmpeg gives a picture to the nearest frame, a half upwards. A
    frame out, and the shot's last picture was the next shot's, so its camera's turn was lost."""
    return sorted({f for c in cuts if 0 < (f := math.floor(c * fps + 0.52)) < L})


def choose_boxes(tracks, W, H, picks, cuts, fps=30.0):
    """picked_boxes' choice for one person, from the person-finder's tracks ([{id: [x0, y0, x1, y1]}] a frame)."""
    return choose_people(tracks, W, H, [picks], cuts, fps)[0]


def choose_people(tracks, W, H, people, cuts, fps=30.0, back=0, starts=None, looks=None, doubts=None, walks=None, plainly=False):
    """[a box a frame, or None for a click on no one, ...]: each of `people` (their own clicks) followed through the shots. In a shot where someone
    wasn't clicked, they're whoever is nearest to where they were, but never someone another of them is (2205: two Sims copied one person). back
    (2204; how many Sims there are): nobody clicked, so also into the shots before, and only ever a shot's that many largest. starts: the frame each new shot begins on, where the pictures have said.
    looks (29 Dec; studio_who.py): how everyone looks, so who's who goes by that first, and a person who isn't in a shot isn't taken for someone else who is. doubts:
    a list given (which person, the frame, "check": may be someone else, or "lost": not found from there), so the player can be told. walks: a dict kept from one call to the next with the
    same tracks and looks, so what's been worked out isn't again. plainly: how someone looks isn't
    learnt from a shot they were only guessed in."""
    L = len(tracks)
    if not L:
        return [None] * len(people)
    centre = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)   # noqa: E731
    apart = lambda x, y: (centre(x)[0] - centre(y)[0]) ** 2 + (centre(x)[1] - centre(y)[1]) ** 2   # noqa: E731
    starts = cut_frames(cuts, L, fps) if starts is None else list(starts)
    times = sorted(c for c in cuts if starts and cut_frames([c], L, fps))
    shots = list(zip([0] + starts, starts + [L]))
    # (2244: clicks go into shots by the cuts' own times; a click on a shot's last or first frame stays in it)
    shot_of_t = lambda t: sum(1 for c in times if c <= t)   # noqa: E731
    first_of = [sum(1 for c in times if min(starts, key=lambda x: abs(x - c * fps)) <= a) for a, _ in shots]
    outs = [[None] * L for _ in people]
    known, at_frame, sw = [[] for _ in people], {}, None   # (the middle of each person's looks, a pair a shot: theirs, and that of each one seen beside them)
    if looks:
        import studio_who as sw
        at_frame = {(t, x[0]): x for t, v in looks.items() for x in v}
    seen_as = lambda got: [at_frame[t, f] for f, (t, _) in got.items() if (t, f) in at_frame]   # noqa: E731
    used = [{} for _ in shots]   # (in each shot, {a track's number: whose it is})
    walks = {} if walks is None else walks
    told = {}   # ({(person, the frame a shot begins on): "check" or "lost"}: the last word on them there, as the way back may find someone the way on didn't)

    def under(f, x, y):
        best, bd = None, 1e9
        for tid, b in tracks[f].items():
            if b[0] - 0.05 * (b[2] - b[0]) <= x <= b[2] + 0.05 * (b[2] - b[0]) and b[1] <= y <= b[3]:
                d = abs(centre(b)[0] - x)
                if d < bd:
                    bd, best = d, tid
        return best

    def clicked(s, picks):
        """[([from, to), track number)] from the clicks in this shot."""
        a, b = shots[s]
        here = sorted(((min(b - 1, max(a, int(round(p["t"] * fps)))), p) for p in picks if shot_of_t(p["t"]) == first_of[s]), key=lambda x: x[0])
        plan = []
        for j, (f, p) in enumerate(here):
            tid = None
            for g in [f] + [f + d for d in (1, -1, 2, -2, 3, -3)]:   # (the click's own frame, else one either side)
                if a <= g < b:
                    tid = under(g, p["x"] * W, p["y"] * H)
                    if tid is not None:
                        break
            if tid is not None:
                plan.append((a if not plan else f, here[j + 1][0] if j + 1 < len(here) else b, tid))
        return plan

    def walk(tid, f0, f1, free):
        """{frame: (number, box)}: this number from f0 on, and the new ones that carry on from it: once it's been gone five frames, one that
        began near where it was last seen, after it, is them found again, unless their own number is back within a second (2262: a passer-by was
        taken for them). free: whether a number is no one else's. With looks, only someone who looks like them, and then the likest."""
        got, last, began, gap = {}, None, {}, (None, [], {})   # (gap: the last frame they were seen in, their looks till then, and how like them each number since is)
        for f in range(f0, f1):
            if last is not None and f - last >= 5 and tid not in tracks[f] and not any(tid in tracks[g] for g in range(f, min(f1, last + 32))):
                at, near = got[last][1], []
                if looks and gap[0] != last:
                    gap = last, sw.middle(seen_as(got)), {}
                for t in tracks[f]:
                    if (t not in tracks[last] or looks and sw.shared(tracks[last][t], at) > 0.5) and free(t):   # (or a second number on them for a moment)
                        g = began.setdefault(t, f)
                        while g - 1 > last and t in tracks[g - 1]:
                            g -= 1
                        began[t] = g
                        d = abs(centre(tracks[g][t])[0] - centre(at)[0])
                        if looks and (t, g) not in gap[2]:
                            if (t, g, f1) not in walks:
                                walks[t, g, f1] = sw.middle([x for x in looks.get(t, ()) if g <= x[0] < f1][:8])
                            gap[2][t, g] = sw.near(gap[1], walks[t, g, f1])
                        like = gap[2][t, g] if looks else None
                        if like is None and d < 0.6 * max(1.0, at[2] - at[0]) or like is not None and (
                                like >= sw.SAME and d < 0.6 * max(1.0, at[2] - at[0]) or like >= sw.SAME + sw.FAR and d < 2 * max(1.0, at[2] - at[0])):
                            near.append((-like if like is not None else -sw.SAME if looks else 0, d, t, g))
                if near:
                    _, _, tid, g = min(near)
                    got.update({x: (tid, tracks[x][tid]) for x in range(g, f)})
            if tid in tracks[f]:
                got[f] = (tid, tracks[f][tid])
                if last != f - 1:
                    began = {}
                last = f
        return got

    def follow(s, k, plan):
        (a, b), out, mine = shots[s], outs[k], used[s]
        for f0, f1, tid in plan:
            went = walk(tid, f0, f1, lambda t: mine.get(t, k) == k)
            theirs = seen_as(went)
            if theirs and not (plainly and (k, a) in told):
                own = {t for t, _ in went.values()}
                beside = [[x for x in looks.get(t, ()) if x[0] in went] for t in {t for f in went for t in tracks[f]} - own]
                known[k].append((sw.middle(theirs), [sw.middle(v) for v in beside if len(v) > 1]))
            for f, (t, box) in went.items():
                mine[t] = k
                out[f] = box
        seen = [f for f in range(a, b) if out[f] is not None]
        for f0, f1 in zip(seen, seen[1:]):   # (gaps inside the shot: straight between)
            for f in range(f0 + 1, f1):
                w = (f - f0) / (f1 - f0)
                out[f] = [out[f0][i] * (1 - w) + out[f1][i] * w for i in range(4)]

    def nearest(s, whose):
        """Those not clicked in this shot ({person: where they were}): the closest pairs first, each track once. Not someone seen for under half
        a second, when anyone else is there (a chair taken for a person for a moment was one); a number counts together with those that carry on
        from it (2241: someone whose number changed early in a shot was passed over for whoever stayed). With nobody clicked, only its largest, as many
        as there are Sims, and anyone at least 60% as large (2254: people of like size changed over from shot to shot)."""
        a, b = shots[s]
        size, there, after, face = {}, {}, {}, {}
        for t in {t: 1 for f in range(a, b) for t in tracks[f] if t not in used[s]}:
            key = t, a, frozenset(used[s])
            if key not in walks:
                got = walk(t, a, b, lambda x: x not in used[s])
                walks[key] = got, sw.middle(seen_as(got)) if looks else None
            got, face[t] = walks[key]
            there[t], after[t] = len(got), {x for x, _ in got.values()} - {t}
            size[t] = sum((x[2] - x[0]) * (x[3] - x[1]) for _, x in got.values())
        them = {t for t in there if there[t] >= min(15, (b - a) / 3)} or set(there)
        if back:
            some, them, most = them, set(), max(len(whose), back - len(set(used[s].values())))
            for t in sorted(some, key=size.get, reverse=True):
                if len(them) < most and not any(t in after[x] for x in them):   # (not one person's two numbers)
                    them.add(t)
            them |= {t for t in some if size[t] >= 0.6 * min(size[x] for x in them)} if them else set()
        if looks:
            took, left = sw.settled({k: known[k] for k in whose}, {t: face[t] for t in them if face[t] is not None})
            for k, tid, plain in took:
                if tid not in used[s]:
                    used[s][tid] = k
                    del whose[k]
                    if plain:
                        told.pop((k, a), None)
                    else:
                        told[k, a] = "check"
                    follow(s, k, [(a, b, tid)])
            free = [t for t in them if t not in used[s]]
            maybe = {k for k in whose if k not in left or any(left[k].get(t, True) for t in free)}   # (who could be one of them)
            for k in [k for k in whose if free]:   # (no one plainly them: whoever is nearest, as without looks, only where there's no choice to make and they aren't more like someone else)
                gone = k in left and (len(free) > len(maybe) or k not in maybe)
                told[k, a] = "lost" if gone else "check"
                if gone:
                    del whose[k]
        begin = next((f for f in range(a, b) if them & tracks[f].keys()), b)
        for f in range(begin, min(b, begin + 16)):   # (someone may be found a moment later than the rest)
            free = [t for t in tracks[f] if t in them and t not in used[s]]
            got = []
            for _, k, tid in sorted((apart(tracks[f][t], box), k, t) for k, box in whose.items() for t in free):
                if k in whose and tid not in used[s]:
                    used[s][tid] = k
                    del whose[k]
                    got.append((k, tid))
            for k, tid in got:
                follow(s, k, [(a, b, tid)])
            if not whose:
                return
        told.update({(k, a): "lost" for k in whose if (k, a) in told})   # (no one was left for them after all)
    plans = [[clicked(s, picks) for picks in people] for s in range(len(shots))]
    for s, theirs in enumerate(plans):
        for k, plan in enumerate(theirs):
            used[s].update({tid: k for _, _, tid in plan})
    where = {}   # (each person's last box so far)
    for s, (a, b) in enumerate(shots):
        for k, plan in enumerate(plans[s]):
            follow(s, k, plan)
        nearest(s, {k: box for k, box in where.items() if not plans[s][k]})
        for k, out in enumerate(outs):
            where.update({k: out[f] for f in range(a, b) if out[f] is not None})
    if back:
        where = {}
        for s, (a, b) in reversed(list(enumerate(shots))):
            nearest(s, {k: box for k, box in where.items() if all(outs[k][f] is None for f in range(a, b))})
            for k, out in enumerate(outs):
                where.update({k: out[f] for f in range(b - 1, a - 1, -1) if out[f] is not None})
    for k, out in enumerate(outs):
        have = [f for f in range(L) if out[f] is not None]
        if not have:
            outs[k] = None
            continue
        filled = list(out)
        for f in range(L):   # (a shot with no one: the nearest box, so GVHMR has one every frame)
            if out[f] is None:
                filled[f] = out[min(have, key=lambda g: abs(g - f))]
        outs[k] = filled
    if doubts is not None:
        doubts += [(k, a, sort) for (k, a), sort in sorted(told.items(), key=lambda x: (x[0][1], x[0][0]))]
    return outs


def main():
    hands = "--no-hands" not in sys.argv   # (985: "Their hands" is unticked)
    old_way, fit = "--old-way" in sys.argv, "--no-fit" not in sys.argv   # (GVHMR's own demo; the extra fitting step, for comparing with and without)
    most = max([1] + [int(a[7:]) for a in sys.argv if re.fullmatch(r"--most=[1-6]", a)])   # (how many people to follow when none was picked)
    sys.argv = [a for a in sys.argv if a not in ("--no-hands", "--old-way", "--no-fit") and not a.startswith("--most=")]
    if len(sys.argv) not in (6, 7):
        print("error usage: studio_export.py <video> <start> <length> <still 0|1> <out.json> [<picks.json>] [--no-hands] [--old-way] [--no-fit] [--most=N]", flush=True)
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
        return run(video, start, length, still, out, work, picks, hands, old_way, fit, most)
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


def quick_fit(clip, outdir, work, job):
    """The body by studio_body.py (GVHMR's own models, put together to run in half the time): ({"people", "turn", "bright"}, 0),
    or (None, 5) for a click on no one, (None, 6) for nobody found, or (None, 1) when it stopped both ways, so GVHMR's demo has to do."""
    script, given = os.path.join(HERE, "studio_body.py"), os.path.join(work, "job.json")
    if not os.path.isfile(script):
        return None, 1
    with open(given, "w", encoding="utf-8") as fh:
        json.dump(job, fh)
    for more in ([], ["--plain"]):
        if more:
            say(8, "fitting a body again, in ordinary precision")
        p = subprocess.Popen([os.path.join(ROOT, "venv", "Scripts", "python.exe"), script, clip, given, outdir] + more, cwd=GVHMR, env=env(),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        tail = []
        for line in p.stdout:
            if line.startswith(("progress ", "note ")):
                print(line.rstrip(), flush=True)
            else:
                tail = (tail + [line.rstrip()])[-40:]
        p.wait()
        if p.returncode in (5, 6):
            return None, p.returncode
        res = os.path.join(outdir, "body.pt")
        if p.returncode == 0 and os.path.isfile(res):
            import torch
            return torch.load(res, map_location="cpu"), 0
        print("note the quicker way stopped: " + " | ".join(tail[-2:])[-300:], flush=True)
    return None, 1


def add_hands(clip, sets, work):
    """(670) Each frame's hands from WiLoR, put on each person's frames as "hands". Never stops the run: Studio looks for the hands itself without them."""
    script = os.path.join(HERE, "studio_hands.py")
    need = [script] + [os.path.join(WILOR, *p) for p in (("pretrained_models", "wilor_final.ckpt"), ("pretrained_models", "detector.pt"), ("mano_data", "MANO_RIGHT.pkl"))]
    if not all(os.path.isfile(p) for p in need):
        return False
    say(92, "reading the hands")
    given, got = os.path.join(work, "body.json"), os.path.join(work, "hands.json")
    try:
        with open(given, "w", encoding="utf-8") as fh:
            json.dump([[f and f["img"] for f in frames] for frames in sets], fh)
        with open(os.path.join(work, "hands.txt"), "w", encoding="utf-8") as words:
            subprocess.run([os.path.join(ROOT, "venv", "Scripts", "python.exe"), script, clip, given, got], cwd=WILOR, env=env(), stdout=words, stderr=words, timeout=60 + len(sets[0]) * (1 + len(sets)) / 4, check=True)
        with open(got, encoding="utf-8") as fh:
            rows = json.load(fh)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"the hands couldn't be read: {e.__class__.__name__}", flush=True)
        return False
    for frames, theirs in zip(sets, rows):
        for f, row in zip(frames, theirs):
            if f and row:
                f["hands"] = row
    return True


def run(video, start, length, still, out, work, picks=None, hands=True, old_way=False, fit=True, most=1):
    clip = os.path.join(work, "part.mp4")
    say(2, "cutting the part out")
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", video, "-t", f"{length:.3f}", "-an",
                        # (30 frames a second, evenly, from the very start: a phone's varying rate would drift)
                        "-vf", "fps=fps=30:start_time=0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", clip], capture_output=True, text=True, env=env())
    if r.returncode or not os.path.isfile(clip):
        print("error the part couldn't be cut out of the video: " + (r.stderr or "").strip()[-200:], flush=True)
        return 3
    outdir = os.path.join(work, "out")
    os.makedirs(outdir, exist_ok=True)
    clicks = (picks or {}).get("picks") or []
    who = sorted({p.get("who", 0) for p in clicks})
    say(8, "finding who you picked" if clicks else "finding the people")
    job = {"picks": [[p for p in clicks if p.get("who", 0) == k] for k in who] or None, "cuts": (picks or {}).get("cuts") or [], "most": most, "fit": fit, "looks": os.environ.get("STUDIO_LOOKS") or None}
    quick, why = (None, 1) if old_way else quick_fit(clip, outdir, work, job)
    if why == 5:
        print(NOT_ON_ANYONE, flush=True)
        return 5
    if why == 6:
        print("error no one was found", flush=True)
        return 6
    if quick:
        people = quick["people"]
        for p in people:
            p["who"] = who[p["who"]] if p["who"] is not None else None
        return hand_over(people, clip, start, length, still, out, work, hands, quick["turn"], quick["cuts"], doubts=quick.get("doubts") or ())
    alone = False   # (2219: told, so the page doesn't say the others couldn't be found)
    if len(who) > 1 or most > 1:
        print("note one person only: the quicker way stopped", flush=True)
        alone = True
        picks = dict(picks, picks=[p for p in clicks if p.get("who", 0) == who[0]]) if clicks else picks
    return demo_way(clip, start, length, still, out, work, picks, hands, outdir, alone)


NOT_ON_ANYONE = "error none of your clicks was on someone the helper could find: click the person again, nearer their middle"


def demo_way(clip, start, length, still, out, work, picks, hands, outdir, alone=False):
    """The body by GVHMR's own demo, as until 8.97: for when the quicker way stops, or --old-way. alone: more people were asked for."""
    if picks and picks.get("picks"):   # (0.53: the person picked, written where GVHMR's demo looks first)
        say(8, "finding the person you picked")
        boxes = picked_boxes(clip, picks["picks"], picks.get("cuts") or [])
        if boxes is None:
            print(NOT_ON_ANYONE, flush=True)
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
    import torch
    return hand_over([torch.load(res, map_location="cpu")], clip, start, length, still, out, work, hands, alone=alone)


TURNED = 4.0   # degrees the camera must turn, first to last or anywhere between, before its turn is taken out


def camera_back(turn, cuts):
    """(cuts: the frame each new shot begins on.) What takes the camera's turn since the shot began back out, a frame each (3 rows of 3: `back @ point`), or None when it hardly
    turned in any shot: following a still camera gives a degree or two of its own. A shot where it seems to whirl round
    (over 150 degrees a second) was followed wrongly, and is left alone."""
    if turn is None:
        return None
    far = lambda A, B: math.degrees(math.acos(max(-1, min(1, (sum(A[r][c] * B[r][c] for r in range(3) for c in range(3)) - 1) / 2))))   # (between two turns)
    none = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    back, some = [none] * len(turn), False
    ends = [0] + [c for c in cuts if 0 < c < len(turn)] + [len(turn)]
    for a, b in zip(ends, ends[1:]):
        shot = turn[a:b]
        if max(far(R, none) for R in shot) >= TURNED and all(far(A, B) * 30 < 150 for A, B in zip(shot, shot[1:])):
            back[a:b] = [[[R[c][r] for c in range(3)] for r in range(3)] for R in shot]
            some = True
    return back if some else None


def turned_frames(back):
    """The frames in shots whose camera's turn camera_back takes out: with it found, holding feet to the ground beside them as well was no better."""
    return {f for f, R in enumerate(back or []) if R != [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}


def hand_over(people, clip, start, length, still, out, work, hands, turn=None, cuts=(), alone=False, doubts=()):
    """The fitted bodies as Studio reads them, written to `out`: one person as {"frames"}, as ever; several, or one who isn't in every shot, as {"people":
    [{"who", "frames"}]}, a frame None where they aren't there. A camera that turned (turn: its turn a frame) has that taken
    back out, so a Sim faces the way the person did, not the way they looked to it. cuts: the frame each new shot begins on. doubts: [which of
    them, the frame, "check" or "lost"] where it wasn't plain who was who."""
    say(90, "building the body's joints")
    import numpy as np
    import torch
    import smplx
    model = smplx.create(os.path.join(GVHMR, "inputs", "checkpoints", "body_models"), model_type="smplx", gender="neutral",
                         num_pca_comps=12, flat_hand_mean=False)
    import cv2
    cap = cv2.VideoCapture(clip)
    W, H = cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1, cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1
    fps = 30.0   # (the part was cut at an even 30 frames a second; GVHMR keeps every frame: one row each)
    cap.release()
    back = camera_back(None if turn is None else np.asarray(turn).tolist(), cuts)
    if back is not None:
        back = np.array(back)
        print("note the camera turned, and its turn was taken back out", flush=True)
    sets = []
    for pred in people:
        frames = body_frames(pred, model, W, H, back, np, torch)
        there = pred.get("there")
        sets.append([f if not there or there[k] else None for k, f in enumerate(frames)])
    if hands:
        add_hands(clip, sets, work)
        if back is not None:   # (the hands are read as the camera sees them too)
            for frames in sets:
                for f, fr in enumerate(frames):
                    if fr and "hands" in fr:
                        fr["hands"] = {k: (np.array(h) @ back[f].T).round(4).tolist() for k, h in fr["hands"].items()}
    doc = {"v": 1, "fps": round(float(fps), 3), "start": start, "length": length, "still": still and back is None}
    if alone:
        doc["alone"] = True
    if back is not None:   # (2207: "Turn them round" is about the way the camera looked, so Studio has to know it)
        doc["back"] = back.round(5).tolist()
    if doubts:
        doc["doubts"] = [[k, round(f / fps, 3), sort] for k, f, sort in doubts]
    if len(sets) == 1 and all(sets[0]):
        doc["frames"] = sets[0]
    else:
        doc.update(v=2, people=[{"who": p.get("who"), "frames": s} for p, s in zip(people, sets)])
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    say(100, "done")
    return 0


def body_frames(pred, model, W, H, back, np, torch):
    """One person's frames: [{"w", "img", "root"}], the camera's turn taken out of all but "img"."""
    prm = pred["smpl_params_incam"]
    F = prm["body_pose"].shape[0]
    with torch.no_grad():
        o = model(global_orient=prm["global_orient"].float(), body_pose=prm["body_pose"].float(), betas=prm["betas"].float(),
                  transl=prm["transl"].float(), left_hand_pose=torch.zeros(F, 12), right_hand_pose=torch.zeros(F, 12),
                  expression=torch.zeros(F, 10), jaw_pose=torch.zeros(F, 3), leye_pose=torch.zeros(F, 3), reye_pose=torch.zeros(F, 3))
    J = o.joints.numpy()[:, MP_FROM_SMPLX, :]                       # (F, 33, 3), camera frame, metres
    hips = (J[:, 23] + J[:, 24]) / 2
    K = pred["K_fullimg"].numpy() if "K_fullimg" in pred else None
    frames = []
    for f in range(F):
        pts, hip = J[f] - hips[f], hips[f]
        if back is not None:
            pts, hip = pts @ back[min(f, len(back) - 1)].T, back[min(f, len(back) - 1)] @ hip
        pts = pts.round(4).tolist()
        if K is not None:
            k = K[min(f, len(K) - 1)]
            z = np.maximum(J[f, :, 2], 1e-3)
            img = np.clip(np.stack([(k[0, 0] * J[f, :, 0] / z + k[0, 2]) / W, (k[1, 1] * J[f, :, 1] / z + k[1, 2]) / H], 1), -19, 19).round(4).tolist()
        else:   # (no camera from GVHMR: a plain one, about 55 degrees up and down)
            fl = H / 1.04
            img = np.clip(np.stack([(fl * J[f, :, 0] / np.maximum(J[f, :, 2], 1e-3) + W / 2) / W, (fl * J[f, :, 1] / np.maximum(J[f, :, 2], 1e-3) + H / 2) / H], 1), -19, 19).round(4).tolist()
        frames.append({"w": [p + [1.0] for p in pts], "img": img, "root": [round(float(hip[0]), 4), round(float(hip[2]), 4)]})
    return frames


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - reported to Studio as a plain line
        print("error " + (str(e) or e.__class__.__name__)[:300], flush=True)
        sys.exit(1)
