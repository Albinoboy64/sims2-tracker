"""Studio's colour exam (0.69, B10): how often the photo dialog's colour reader picks the right skin tone, hair
colour and eye colour.

The exam (StudioBench.colours in the page) draws photo Sims of known colours under changed light and reads them back;
a labelled run reads real portraits whose colours were labelled by hand (a JSON file of {name: {"tone": [1],
"hair": ["brown"], "eye": [...]}}, lists allowing either answer where a photo sits between two).

Phase 4b adds two more: "set" scores StudioBench.colourSet on a labelled photo set with Monk skin tones (Google's Monk
Skin Tone Examples), each variant on each half of the people (even and odd subject numbers: tune on one, judge on the
other), well-lit and poorly lit apart; "variants" scores StudioBench.coloursVariants (the drawn exam, per variant).

Usage:
  py tools/studio_colours.py exam <bench folder> <exam name> [<exam name>...]
  py tools/studio_colours.py real <bench folder> <labels.json> <run name> [<run name>...]
  py tools/studio_colours.py set <bench folder> <run name>
  py tools/studio_colours.py variants <bench folder> <run name>

(1295) The labelled photos (studio/tests/photo_colour_labels.json; the photos themselves aren't in the project), read by
the pixels alone and with the whole face's say. "photos" writes page scripts to run in a scratch tracker started with
S2T_STUDIO_BENCH=1, one per browser; "labelled" scores what they leave in the bench folder. fairface was used to fit the rule, so
its score there is only a check that nothing broke; portraits were never fitted.
  py tools/studio_colours.py photos <fairface or portraits> <out folder> <parts> <photo folder> [<photo folder>...]
  py tools/studio_colours.py labelled <bench folder> <fairface or portraits> <parts>
"""
import base64
import json
import os
import sys

KINDS = ("tone", "hair", "eye")


def _load(folder, name):
    with open(os.path.join(folder, name + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def exam(folder, names):
    for name in names:
        items = [x for x in _load(folder, name)["items"] if x.get("pick")]
        print(f"{name}: {len(items)} read")
        for k in KINDS:
            right = sum(x["pick"][k] == x["spec"][k] for x in items)
            by = {}
            for x in items:
                b = by.setdefault(str(x["spec"][k]), [0, 0])
                b[0] += 1
                b[1] += x["pick"][k] == x["spec"][k]
            print(f"  {k:5s} {right / max(1, len(items)):.2f}  " + "  ".join(f"{v}: {r}/{n}" for v, (n, r) in sorted(by.items())))


def real(folder, labels_path, names):
    with open(labels_path, encoding="utf-8") as fh:
        labels = json.load(fh)
    for name in names:
        items = _load(folder, name)["items"]   # ({portrait: {"pick": {...}, "raw": {...}}}, as the page's reader gives them)
        print(f"{name}:")
        for k in KINDS:
            n = right = 0
            for key, x in items.items():
                want = labels.get(key, {}).get(k)
                if not want or "pick" not in x:
                    continue
                n += 1
                right += x["pick"][k] in want
            print(f"  {k:5s} {right}/{n}")


def monk_band(mst):
    """The game's four tones against Monk's ten (as measured on 13 Dec 2026): 1-3 Light, 4-5, 6-7, 8-10 Dark."""
    return 1 if mst <= 3 else 2 if mst <= 5 else 3 if mst <= 7 else 4


def _lab(hexcode):
    import math
    if not hexcode:
        return None
    c = [int(hexcode[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]
    f = lambda t: math.cbrt(t) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    X = f((0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047)
    Y = f(0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2])
    Z = f((0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883)
    return [116 * Y - 16, 500 * (X - Y), 200 * (Y - Z)]


def _corr(xs, ys):
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else 0.0


def _set_rows(items, variant, pick=None):
    rows = [x for x in items if x.get("v", {}).get(variant)]
    return [x for x in rows if pick is None or pick(x)]


def score_set(items, variant, pick=None):
    """Tone right, within one, the correlation of Monk tone with the tone, each person's spread of skin colour (mean
    CIE76 distance from their own mean), and the hair colour's steadiness (each person's share in their most common
    reading)."""
    rows = _set_rows(items, variant, pick)
    if not rows:
        return None
    tone = [x["v"][variant]["tone"] for x in rows]
    band = [monk_band(x["mst"]) for x in rows]
    right = sum(t == b for t, b in zip(tone, band))
    near = sum(abs(t - b) <= 1 for t, b in zip(tone, band))
    by = {}
    for x in rows:
        by.setdefault(x["who"], []).append(x)
    spreads, steady = [], []
    for who, xs in by.items():
        labs = [lab for lab in (_lab((x["v"][variant].get("codes") or {}).get("skin")) for x in xs) if lab]
        if len(labs) >= 2:
            m = [sum(c[i] for c in labs) / len(labs) for i in range(3)]
            spreads.append(sum(sum((c[i] - m[i]) ** 2 for i in range(3)) ** 0.5 for c in labs) / len(labs))
        hs = [x["v"][variant]["hair"] for x in xs]
        if len(hs) >= 2:
            steady.append(max(hs.count(h) for h in set(hs)) / len(hs))
    return {"n": len(rows), "right": right / len(rows), "near": near / len(rows),
            "corr": _corr([x["mst"] for x in rows], tone),
            "spread": sum(spreads) / max(1, len(spreads)), "hair_steady": sum(steady) / max(1, len(steady)),
            "white_seen": sum(1 for x in rows if x["v"][variant].get("white")) / len(rows)}


def scored_set(folder, name):
    items = [x for x in _load(folder, name)["items"] if "v" in x]
    variants = sorted({k for x in items for k in x["v"]})
    print(f"{name}: {len(items)} photos read")
    for half, test in (("even", lambda x: int(x["who"]) % 2 == 0), ("odd", lambda x: int(x["who"]) % 2 == 1)):
        for lit in ("w", "p"):
            for v in variants:
                r = score_set(items, v, lambda x: test(x) and x["lit"] == lit)
                if r:
                    print(f"  {half:4s} {'well lit' if lit == 'w' else 'poorly lit':10s} {v:10s} n {r['n']:3d}  right {r['right']:.2f}  within one {r['near']:.2f}"
                          f"  corr {r['corr']:+.2f}  spread {r['spread']:5.1f}  hair steady {r['hair_steady']:.2f}  whites {r['white_seen']:.2f}")


LABELS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "tests", "photo_colour_labels.json")
HAIR = {"black": "k", "brown": "n", "blond": "b", "red": "r", "grey": "g"}
PAGE = """(async () => {
  if (!window.StudioBench) await new Promise((yes, no) => document.head.append(Object.assign(document.createElement("script"), {src: "/studio/bench.js", onload: yes, onerror: no})));
  const P = %s, blob = p => new Blob([Uint8Array.from(atob(P[p.pid]), c => c.charCodeAt(0))], {type: "image/jpeg"});
  return await StudioBench.colourSet({name: %s, list: Object.keys(P).map(pid => ({pid})), blob, variants: {pixels: {ph: {photoLook: false}}, whole: {}}});
})()
"""


def photos(part, out, parts, folders):
    """Page scripts that read a part's labelled photos, `parts` of them, for as many browsers side by side."""
    with open(LABELS, encoding="utf-8") as fh:
        want = json.load(fh)[part]
    where = {n: os.path.join(d, n) for d in reversed(folders) for n in os.listdir(d) if n in want}
    print(f"{len(where)} of {len(want)} labelled photos found")
    os.makedirs(out, exist_ok=True)
    for k in range(parts):
        pics = {}
        for n in sorted(where)[k::parts]:
            with open(where[n], "rb") as fh:
                pics[n] = base64.b64encode(fh.read()).decode()
        with open(os.path.join(out, f"{part}-{k + 1}.js"), "w", encoding="utf-8") as fh:
            fh.write(PAGE % (json.dumps(pics), json.dumps(f"{part}-{k + 1}")))


def score_labelled(items, labels, variant):
    """{"tones": photos with a tone label read, "right", "two out" (or more), "three out", "hair": with a hair label, "hair right"}."""
    got = dict.fromkeys(("tones", "right", "two out", "three out", "hair", "hair right"), 0)
    for x in items:
        if x["pid"] not in labels or variant not in x.get("v", {}):
            continue
        (tones, hair), v = labels[x["pid"]].split(), x["v"][variant]
        if tones != "-":
            off = min(abs(v["tone"] - int(t)) for t in tones)
            got["tones"] += 1
            got["right"] += off == 0
            got["two out"] += off >= 2
            got["three out"] += off >= 3
        if hair != "-":
            got["hair"] += 1
            got["hair right"] += HAIR[v["hair"]] in hair
    return got


def labelled(folder, part, parts):
    with open(LABELS, encoding="utf-8") as fh:
        labels = json.load(fh)[part]
    items = [x for k in range(parts) for x in _load(folder, f"{part}-{k + 1}")["items"]]
    failed = [x for x in items if x.get("error")]
    if failed:
        print(f"{len(failed)} couldn't be read: {failed[0]['error']}")
    for name, variant in (("the pixels alone", "pixels"), ("with the whole face", "whole")):
        print(f"{part}, {name}: {score_labelled(items, labels, variant)}")


def scored_variants(folder, name):
    items = [x for x in _load(folder, name)["items"] if "v" in x]
    variants = sorted({k for x in items for k in x["v"]})
    print(f"{name}: {len(items)} drawn Sims")
    for v in variants:
        print(f"  {v:12s} " + "  ".join(f"{k} {sum(x['v'][v][k] == x['spec'][k] for x in items) / len(items):.3f}" for k in KINDS))


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("exam", "real", "set", "variants", "photos", "labelled"):
        sys.exit(__doc__)
    if sys.argv[1] == "photos":
        photos(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5:])
    elif sys.argv[1] == "labelled":
        labelled(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif sys.argv[1] == "exam":
        exam(sys.argv[2], sys.argv[3:])
    elif sys.argv[1] == "set":
        scored_set(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "variants":
        scored_variants(sys.argv[2], sys.argv[3])
    else:
        real(sys.argv[2], sys.argv[3], sys.argv[4:])
