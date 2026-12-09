"""Studio's colour exam (0.69, B10): how often the photo dialog's colour reader picks the right skin tone, hair
colour and eye colour.

The exam (StudioBench.colours in the page) draws photo Sims of known colours under changed light and reads them back;
a labelled run reads real portraits whose colours were labelled by hand (a JSON file of {name: {"tone": [1],
"hair": ["brown"], "eye": [...]}}, lists allowing either answer where a photo sits between two).

Usage:
  py tools/studio_colours.py exam <bench folder> <exam name> [<exam name>...]
  py tools/studio_colours.py real <bench folder> <labels.json> <run name> [<run name>...]
"""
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


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("exam", "real"):
        sys.exit(__doc__)
    if sys.argv[1] == "exam":
        exam(sys.argv[2], sys.argv[3:])
    else:
        real(sys.argv[2], sys.argv[3], sys.argv[4:])
