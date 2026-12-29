"""Sims 2 Tracker Studio: who is who, by how they look (29 Dec 2026), for the capture helper's choice of people.

The person-finder gives each person a number, but its numbers change hands: at a cut, and when two people pass. Two small models that
describe how someone looks (OSNet-AIN and OSNet, the ones the music video maker uses: vendor/onnx/LICENSE-osnet.txt) look at everyone
every EVERY frames, and studio_export's choose_people goes by that as well as by place. Run by OpenCV on the processor, so the graphics card is left alone.

The bars were set on eight stretches of Wikimedia Commons clips with everyone marked by hand, and checked on two stretches they weren't set on
(studio/README.md, "Who is who"). looks here: {number: [(frame, their look, 1,024 numbers), ...]}.
"""
import os

EVERY = 9        # frames between looks
SWAP = 0.82      # a number whose looks before and after are less alike than this changed hands
SAME = 0.77      # someone is taken for the same person from here on (1: the same)
FAR = 0.1        # how much more alike they have to be to be found again further away than their own width
CLEAR = 0.06     # how much more like them than anyone seen beside them, to be sure of it
HIDDEN = 0.35    # someone covered by more than this isn't looked at: the look would be partly someone else's
MODELS = ("osnet_ain_x1_0.onnx", "osnet_x1_0_market.onnx")


def _dot(x, y):
    return float(x.dot(y)) if hasattr(x, "dot") else sum(a * b for a, b in zip(x, y))


def middle(looks):
    """The middle of someone's looks, made 1 long; None where they were never looked at."""
    if not looks:
        return None
    x = sum(v for _, v in looks) if hasattr(looks[0][1], "dot") else [sum(c) for c in zip(*(v for _, v in looks))]
    n = max(1e-9, _dot(x, x) ** 0.5)
    return x / n if hasattr(x, "dot") else [c / n for c in x]


def near(x, y):
    """How alike two people look, 1 the same, by the middle of each one's looks. None where either was never looked at."""
    return None if x is None or y is None else _dot(x, y)


def alike(a, b):
    return near(middle(a), middle(b))


def parted(tracks, looks, reach=5):
    """The tracks and looks, with a new number from where a number went from one person to another: where the looks before and after aren't alike."""
    looks, new = {t: sorted(v, key=lambda x: x[0]) for t, v in looks.items()}, max((t for f in tracks for t in f), default=0) + 1
    todo = list(looks)
    while todo:
        t = todo.pop()
        s = looks[t]
        low, j = min(((alike(s[max(0, j - reach):j], s[j:j + reach]), j) for j in range(2, len(s) - 1)), default=(1, 0))
        if low >= SWAP:
            continue
        at = (s[j - 1][0] + s[j][0] + 1) // 2
        tracks = [{(new if k == t and f >= at else k): b for k, b in x.items()} for f, x in enumerate(tracks)]
        looks[t], looks[new] = s[:j], s[j:]
        todo += [t, new]
        new += 1
    return tracks, looks


def shared(x, y):
    """How much of two boxes is both of theirs, 0 to 1."""
    both = max(0, min(x[2], y[2]) - max(x[0], y[0])) * max(0, min(x[3], y[3]) - max(x[1], y[1]))
    return both / max(1e-9, (x[2] - x[0]) * (x[3] - x[1]) + (y[2] - y[0]) * (y[3] - y[1]) - both)


def settled(known, faces):
    """Who is who after a cut. known: {person: [(their looks' middle, [that of each one seen beside them]) a shot]}; faces: {number: that} of those there now.
    ([(person, number, whether it's plain)], the ones to be taken, {person: {number: more like them than anyone beside them}} for those who had looks to go by)."""
    best = lambda t, those: max((v for x in those if (v := near(x, faces[t])) is not None), default=0)   # noqa: E731
    like = {}
    for k, shots in known.items():
        for t in faces:
            v = best(t, [x for x, _ in shots])
            if v:
                like[k, t] = (v, v - best(t, [y for _, beside in shots for y in beside]))
    took, left, free = [], {k for k, _ in like}, set(faces)
    for (k, t), (v, more) in sorted(like.items(), key=lambda x: -x[1][0]):
        if k in left and t in free and v >= SAME and more >= 0:
            took.append((k, t, more >= CLEAR))
            left.discard(k)
            free.discard(t)
    return took, {k: {t: like[k, t][1] >= 0 for t in free if (k, t) in like} for k in left}


def look_at(crops, nets, np):
    """Each picture's look (128 by 256, BGR): both models' numbers, each half of the whole."""
    x = np.stack(crops)[..., ::-1].astype(np.float32) / 255
    plain = x.transpose(0, 3, 1, 2)
    normal = ((x - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225])).transpose(0, 3, 1, 2)   # (the Market model has this inside it: given it twice, everyone looks the same)
    out = []
    for net, given in zip(nets, (normal, plain)):
        net.setInput(np.ascontiguousarray(given))
        y = net.forward().copy()
        out.append(y / np.maximum(1e-9, np.linalg.norm(y, axis=1, keepdims=True)) * 0.5 ** 0.5)
    return np.concatenate(out, 1)


def looks_of(frames, scale, tracks, folder, np, cv2, most=12, batch=16):
    """Everyone's looks, from the frames (made `scale` of their size). folder: where the models are. In a crowd, only the `most` largest."""
    nets = [cv2.dnn.readNetFromONNX(np.frombuffer(open(os.path.join(folder, n), "rb").read(), np.uint8)) for n in MODELS]
    looks, todo = {}, []

    def look():
        if todo:
            for (t, f, _), v in zip(todo, look_at([c for _, _, c in todo], nets, np)):
                looks.setdefault(t, []).append((f, v))
            todo.clear()
    for f, im in enumerate(frames):
        if f % EVERY or f >= len(tracks):
            continue
        size = lambda b: (b[2] - b[0]) * (b[3] - b[1])   # noqa: E731
        for t, b in sorted(tracks[f].items(), key=lambda x: -size(x[1]))[:most]:
            x0, y0, x1, y1 = (max(0, int(c * scale)) for c in b)
            if x1 - x0 < 20 * min(1, scale) or y1 - y0 < 60 * min(1, scale) or any(
                    max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1])) > HIDDEN * size(b) for k, o in tracks[f].items() if k != t):
                continue
            crop = im[y0:y1, x0:x1]
            if crop.size:
                todo.append((t, f, cv2.resize(crop, (128, 256), interpolation=cv2.INTER_AREA)))
                if len(todo) == batch:
                    look()
    look()
    return looks
