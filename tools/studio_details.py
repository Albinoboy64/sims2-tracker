"""Studio 0.61: the hands and face found with each set of looks (StudioBench.details), compared.

    py tools/studio_details.py <data folder> <run name> [<run name> ...]

For each set of looks: how often each hand and the face were found, and how steady what was found is. Steadiness is
how far a frame's finger bends (or face movements) sit from the average of the frames either side that were also
found, in radians (or face units 0-1). Frames that only the extra looks found are scored on their own, so a look that
finds more but finds wrong things (someone else's hand, a guess) shows up as jumpier than today's.
"""
import json
import os
import sys

FINGERS = [("thumb", 3), ("index", 2), ("mid", 2), ("pinky", 2)]


def flat_hand(h):
    return [v for name, n in FINGERS for v in (h.get(name) or [0] * n)[:n]]


def flat_face(f):
    return [f.get(k, 0) for k in ("l_brow", "r_brow", "l_eye", "r_eye", "l_ycorner", "r_ycorner", "zb_mouth", "zt_mouth")]


def jump(rows, get, frames):
    """Mean distance of each frame in `frames` from the average of its found neighbours (f-1 and f+1)."""
    out = []
    for f in frames:
        a, b, me = get(rows, f - 1), get(rows, f + 1), get(rows, f)
        if me is None or a is None or b is None:
            continue
        out.append(sum(abs(m - (x + y) / 2) for m, x, y in zip(me, a, b)) / len(me))
    return (sum(out) / len(out), len(out)) if out else (None, 0)


def main():
    data, names = sys.argv[1], sys.argv[2:]
    for name in names:
        with open(os.path.join(data, "studio", "bench", name + ".json"), encoding="utf-8") as fh:
            run = json.load(fh)
        n = run["frames"]
        print(f"## {name} ({n} frames, person seen in {run['seen']:.0%})")
        base = run["variants"][0]["raw"]
        for v in run["variants"]:
            raw = v["raw"]
            line = [f"{v['name']:8s} {v['secs']:5.0f} s"]
            for sd in ("l", "r"):
                got = [f for f in range(n) if raw[f].get(sd)]
                extra = [f for f in got if not base[f].get(sd)]
                g = lambda rows, f, sd=sd: flat_hand(rows[f][sd]) if 0 <= f < n and rows[f].get(sd) else None
                jb, _ = jump(raw, g, [f for f in got if base[f].get(sd)])
                je, ne = jump(raw, g, extra)
                line.append(f"{sd} {len(got) / n:4.0%} (+{len(extra)}) jump {jb if jb is None else round(jb, 3)} / new {je if je is None else round(je, 3)} [{ne}]")
            got = [f for f in range(n) if raw[f].get("face")]
            extra = [f for f in got if not base[f].get("face")]
            g = lambda rows, f: flat_face(rows[f]["face"]) if 0 <= f < n and rows[f].get("face") else None
            jb, _ = jump(raw, g, [f for f in got if base[f].get("face")])
            je, ne = jump(raw, g, extra)
            line.append(f"face {len(got) / n:4.0%} (+{len(extra)}) jump {jb if jb is None else round(jb, 3)} / new {je if je is None else round(je, 3)} [{ne}]")
            print("  " + " | ".join(line))


if __name__ == "__main__":
    sys.exit(main())
