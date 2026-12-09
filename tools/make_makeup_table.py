"""Studio's make-up table (0.70, B7): the game's own make-up a photo Sim can wear, from the anthropometry session's
make-up catalogue (TS2Anthropometry\\data\\makeup_catalogue.json, read from every installed pack's Skins and
CASFace packages). Writes studio/web/makeup.json: per kind (blush, eyeshadow, eyeliner, lipstick) the game's
Create-a-Sim items, each with its face texture, a plain name, and its mean colour and cover over the region it's for
(sRGB 0-255 as stored, alpha 0-1). Items the game applies itself (flags bit 1: bad make-up, burns, occult skins),
costumes, face paint and the full-face bases are left out.

With --seen, the lipstick suggestion's figures are added: how each lipstick changes the lips' colour against the
skin (L*a*b*, per skin tone 1-4) as Studio draws it, from a StudioBench.makeupSeen run, and the line bare lips
follow against skin lightness in real photos, from a run of makeupColours over bare portraits (37 in 0.70).

With --beards, the facial hair suggestion's figures are added: how each of the photo dialog's facial hair choices
changes the moustache's place, the chin and the jaw (colour against the skin, and speckle) per skin tone and hair
colour as Studio draws it (StudioBench.beardSeen), and the median of clean-shaven men's photos as the bare reference
(makeupColours over hand-labelled portraits).

Usage: py tools/make_makeup_table.py <makeup_catalogue.json> [<out.json>] [--seen <makeup-seen.json> <makeup-real.json>]
       [--beards <beard-seen.json> <beard-real.json> <beard-labels.json>]
"""
import json
import os
import sys

KINDS = {"blush": ("cheeks", 20), "eyeshadow": ("eye_area", 30), "eyeliner": ("eye_area", 40), "lipstick": ("lips", 90)}
WORDS = {"dk": "dark ", "lt": "light ", "brightpink": "bright pink", "classicred": "classic red", "dullred": "dull red",
         "faintred": "faint red", "hintofred": "hint of red", "palepink": "pale pink", "purpleblack": "purple black",
         "redbrown": "red brown", "sparklingwine": "sparkling wine", "twotone": "two tone", "alwaysamber": "amber",
         "drenchedp": "drenched pink", "greenice": "green ice", "heathermoon": "heather moon", "orangeice": "orange ice",
         "dkmaroon": "dark maroon", "dkpink": "dark pink", "graylight": "light grey", "coldgraylight": "light cool grey",
         "gothswirls": "goth swirls", "mintlight": "light mint", "purpleglitterlight": "light purple glitter",
         "silverglitter": "silver glitter", "pinkfade": "pink fade", "silverfade": "silver fade", "nburgundy": "soft burgundy",
         "ngreen": "soft green", "npink": "soft pink", "npurple": "soft purple", "nsilver": "soft silver",
         "eyeliner": "dark", "eyelinerlight": "light", "makeup": "rose", "makeup2": "rose, stronger",
         "makeupcheeksbrown": "brown", "makeupfaintblush": "faint pink", "makeupsioux": "soft peach", "sioux": None}
SIOUX = {"lipstick": "brick", "eyeshadow": "smoky grey"}   # (the game's "sioux" items, named by their colour)


def plain(item, kind):
    """A short plain name from the item's own name: uuface_lip_brightpink -> Bright pink."""
    n = item["name"].lower()
    for p in ("uuface_eyeshadow", "uuface_eyeshade", "uuface_lip", "uuface_"):
        if n.startswith(p):
            n = n[len(p):]
            break
    n = n.lstrip("_")
    text = WORDS.get(n, n) or SIOUX.get(kind, n)
    return (text[:1].upper() + text[1:]).strip()


def fit_line(rows):
    """Bare lips' colour offset from the skin against skin L*: per channel (a, b, sd) for offset = a + b * L."""
    xs = [r["skin"][0] for r in rows]
    mx = sum(xs) / len(xs)
    sxx = sum((x - mx) ** 2 for x in xs) or 1
    out = []
    for i in range(3):
        ys = [r["lips"][i] for r in rows]
        my = sum(ys) / len(ys)
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        a = my - b * mx
        sd = (sum((y - a - b * x) ** 2 for x, y in zip(xs, ys)) / max(1, len(xs) - 2)) ** 0.5
        out.append([round(a, 3), round(b, 4), round(sd, 3)])
    return out


def add_seen(table, seen, real):
    """Each lipstick's drawn change from bare lips per skin tone, and the bare-lips line from real photos."""
    bare = {x["tone"]: x["seen"]["lips"] for x in seen["items"] if not x["kind"] and x.get("seen") and x["seen"].get("lips")}
    for it in table["kinds"]["lipstick"]["items"]:
        got = {str(x["tone"]): [round(a - b, 2) for a, b in zip(x["seen"]["lips"], bare[x["tone"]])]
               for x in seen["items"] if x["kind"] == "lipstick" and x["tex"] == it["tex"] and x.get("seen") and x["seen"].get("lips") and x["tone"] in bare}
        if len(got) == 4:
            it["seen"] = got
    rows = [v for v in real["items"].values() if v and v.get("lips")]
    table["kinds"]["lipstick"]["bare"] = {"line": fit_line(rows), "photos": len(rows)}
    return table


BEARD_AREAS = ("upper", "chin", "jaw")


def add_beards(table, seen, real, labels):
    """Each facial hair choice's drawn change from a bare face (12 numbers: L*, a*, b* and speckle for the moustache's
    place, the chin and the jaw), per "tone|hair", and the bare reference from clean-shaven men's photos."""
    row = lambda m: [v for r in BEARD_AREAS for v in m[r]]
    bare = {(x["tone"], x["hair"]): row(x["seen"]) for x in seen["items"]
            if not x["beard"] and x.get("seen") and all(x["seen"].get(r) for r in BEARD_AREAS)}
    out = {}
    for x in seen["items"]:
        k = (x["tone"], x["hair"])
        if x["beard"] and k in bare and x.get("seen") and all(x["seen"].get(r) for r in BEARD_AREAS):
            out.setdefault(x["beard"], {})["%d|%s" % k] = [round(a - b, 2) for a, b in zip(row(x["seen"]), bare[k])]
    rows = [row(v) for k, v in real["items"].items() if v and labels.get(k) == "none" and all(v.get(r) for r in BEARD_AREAS)]
    ref = []
    for i in range(12):
        col = sorted(r[i] for r in rows)
        n = len(col)
        ref.append(round(col[n // 2] if n % 2 else (col[n // 2 - 1] + col[n // 2]) / 2, 2))
    table["beards"] = {"areas": list(BEARD_AREAS), "bare": ref, "photos": len(rows), "seen": out}
    return table


def build(cat):
    out = {"source": "TS2Anthropometry data/makeup_catalogue.json (" + cat["meta"].get("description", "")[:80] + ")", "kinds": {}}
    for kind, (region, layer) in KINDS.items():
        items = []
        for it in cat["items"]:
            if it.get("category") != kind or it.get("flags", 0) & 1 or not it.get("texture"):
                continue
            reg = (it.get("regions") or {}).get(region)
            if not reg:
                continue
            items.append({"tex": it["texture"], "name": plain(it, kind), "rgb": [round(x, 1) for x in reg["mean_rgb"]],
                          "alpha": round(reg["mean_alpha"], 3), "ages": it["ages"], "sexes": it["sexes"], "layer": int(it.get("layer") or layer)})
        items.sort(key=lambda x: x["name"])
        out["kinds"][kind] = {"region": region, "items": items}
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    extra = beards = None
    if "--beards" in args:
        i = args.index("--beards")
        beards, args = args[i + 1:i + 4], args[:i] + args[i + 4:]
    if "--seen" in args:
        i = args.index("--seen")
        extra, args = args[i + 1:i + 3], args[:i] + args[i + 3:]
    if not args or (extra is not None and len(extra) != 2) or (beards is not None and len(beards) != 3):
        sys.exit(__doc__)
    with open(args[0], encoding="utf-8") as fh:
        table = build(json.load(fh))
    if extra:
        with open(extra[0], encoding="utf-8") as a, open(extra[1], encoding="utf-8") as b:
            table = add_seen(table, json.load(a), json.load(b))
    if beards:
        with open(beards[0], encoding="utf-8") as a, open(beards[1], encoding="utf-8") as b, open(beards[2], encoding="utf-8") as c:
            table = add_beards(table, json.load(a), json.load(b), json.load(c))
    dest = args[1] if len(args) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web", "makeup.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(table, fh, indent=1)
    print(dest, {k: len(v["items"]) for k, v in table["kinds"].items()})
