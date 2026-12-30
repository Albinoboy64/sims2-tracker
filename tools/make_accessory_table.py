"""Studio's glasses and jewellery table (0.70c, B8): the game's own glasses, sunglasses, earrings and nose jewellery a
photo Sim can wear, from the anthropometry session's accessory catalogue and mask survey
(TS2Anthropometry\\data\\accessories_catalogue.json and followup_masks_flags_morphs.json, read from every installed
pack's Skins and 3D packages). Writes studio/web/accessories.json:

- "looks": per menu (glasses, earrings, nose) each look the player can pick, with a plain name and, per life stage
  and sex ("3m": adult man; 1 child, 2 teen, 3 adult, 4 elder), the game's own items that make it (both earrings of
  a pair, one item otherwise). The same look at another age is the game's own item for that age, where it has one.
  "day": the stages and sexes whose glasses the game shows with everyday clothes only.
- "items": per item, its mesh, the mask mesh that says which of its points hold on to the face (None: it stays as
  it is on the head), and each mesh group's material: [texture or None, blended 0/1, alpha 0-1, [r, g, b] 0-1], the
  untextured lens's colour and see-through amount as the game's material gives them.

Items the game hides from Create-a-Sim (flags bit 1), items skinned over more than the head bone and costume pieces
(goggles, fangs, masks) are left out.

Necklaces come from make_necklace_table.py, run after this.

Usage: py tools/make_accessory_table.py <accessories_catalogue.json> <followup_masks_flags_morphs.json> [<out.json>]
"""
import json
import os
import re
import sys

AGES = {"child": 1, "teen": 2, "young adult": 3, "adult": 3, "elder": 4}
MENU = {"eyeglasses": "glasses", "sunglasses": "glasses", "earring": "earrings", "nose ring": "nose", "nose stud": "nose",
        "nose ring (centre / septum)": "nose"}
GLASSES = {"aviatorframe": "Aviator", "noframe": "Rimless", "thickrims": "Thick rims", "thinframe": "Thin frame",
           "thinrims": "Thin rims", "designer": "Designer", "retro": "Retro", "hip": "Hip", "morehip": "More hip",
           "evenmorehip": "Even more hip"}
EARRINGS = {"ballstud": "Ball studs", "gemstud": "Gem studs", "chandelier": "Chandeliers", "fan": "Fans",
            "hooplarge": "Large hoops", "hoopsmall": "Small hoops", "shell": "Shells"}
COLOURS = {"dksilver": "dark silver", "ltsilver": "light silver", "creamsalmon": "cream and salmon", "tanbrown": "tan",
           "tortoise": "tortoiseshell", "water": "clear blue", "clear": "clear", "topaz": "topaz"}


def colour(w):
    return COLOURS.get(w, w)


def look_of(item):
    """(menu, look key, plain name) for an item, or None if it isn't one Studio offers."""
    menu = MENU.get(item["kind"])
    n = item["name"].lower()[2:]
    if not menu:
        return None
    if menu == "glasses":
        m = re.match(r"accessory(eyeglasses|sunglasses)([a-z]+?)(?:_(.*))?$", n)
        if not m or m.group(2) not in GLASSES:
            return None
        sun = m.group(1) == "sunglasses"
        words = [w for w in (m.group(3) or "").split("_") if w]
        frame = next((w[5:] for w in words if w.startswith("frame") and len(w) > 5), None) or \
            next((w for w in words if w not in ("frame",) and not w.startswith("lens")), None)
        lens = next((w[4:] for w in words if w.startswith("lens")), None)
        name = ("Sunglasses: " if sun else "Glasses: ") + GLASSES[m.group(2)].lower()
        style = GLASSES[m.group(2)]
        bits = ([colour(frame) + ("" if style.endswith("frame") else " frame")] if frame else []) + ([colour(lens) + " lenses"] if lens else [])
        name = name[0] + name[1:] + (", " + ", ".join(bits) if bits else "")
        return menu, n.replace("accessory", ""), name
    if menu == "earrings":
        m = re.match(r"acc[lr]earring([a-z]+?)(?:_earring)?_(.*)$", n)
        if not m or m.group(1) not in EARRINGS:
            return None
        return menu, "earring" + m.group(1) + "_" + m.group(2), EARRINGS[m.group(1)] + ", " + ", ".join(colour(w) for w in m.group(2).split("_"))
    m = re.match(r"acc([lrc])nose(ring|pin)_(.*)$", n)
    if not m:
        return None
    side = {"l": "left", "r": "right", "c": "centre"}[m.group(1)]
    return menu, "nose%s%s_%s" % (m.group(2), m.group(1), m.group(3)), "%s, %s, %s" % ("Ring" if m.group(2) == "ring" else "Stud", side, colour(m.group(3)))


def material(m):
    if not m:
        return None
    try:
        rgb = [round(float(x), 3) for x in (m.get("stdMatDiffCoef") or "1,1,1").split(",")][:3]
    except ValueError:
        rgb = [1.0, 1.0, 1.0]
    try:
        alpha = round(float(m.get("stdMatUntexturedDiffAlpha") or 1), 3)
    except ValueError:
        alpha = 1.0
    blend = 1 if m.get("stdMatAlphaBlendMode") == "blend" else 0
    return [m.get("texture"), blend, alpha if not m.get("texture") else 1.0, rgb]


def build(cat, masks):
    mask_of = {r["accessory_gmdc"].lower(): (r.get("mask_gmdc") if r.get("mask_vertices_alpha_over_half") else "")
               for r in masks["rows"] if r.get("accessory_gmdc")}
    looks, items = {"glasses": {}, "earrings": {}, "nose": {}}, {}
    for it in cat["items"]:
        got = look_of(it)
        if not got or it["flags"] & 1 or not it["attachment"]["method"].startswith("rigid") or set(it["attachment"]["bones"]) != {"head"}:
            continue
        menu, key, name = got
        mats = {g: material(m) for g, m in it["materials"].items()}
        if not mats or any(v is None for v in mats.values()):
            continue
        gmdc = it["mesh"]["gmdc"]
        mask = mask_of.get(gmdc.lower())
        items[it["name"].lower()] = {"mesh": gmdc[:-len("_tslocator_gmdc")],
                                     "mask": mask[:-len("_tslocator_gmdc")] if mask else None, "mats": mats}
        look = looks[menu].setdefault(key, {"name": name, "at": {}})
        for a in (a for a in it["ages"] if a in AGES):
            for s in it["sexes"]:
                at = look["at"].setdefault("%d%s" % (AGES[a], s[0]), [])
                side = it["name"].lower()[2:6]   # (earrings: one for each ear, "accl" and "accr")
                if it["name"].lower() not in at and (not at if menu != "earrings" else all(n[2:6] != side for n in at)):
                    at.append(it["name"].lower())
                    if menu == "glasses" and it["category_bits"] == 7:   # (1003: everyday only, as the game files these; jewellery all is, as Studio writes it)
                        look.setdefault("day", []).append("%d%s" % (AGES[a], s[0]))
    for menu in looks:   # (an earring look needs both ears)
        for key in list(looks[menu]):
            at = looks[menu][key]["at"]
            if menu == "earrings":
                for k in list(at):
                    if {n[2:6] for n in at[k]} != {"accl", "accr"}:
                        del at[k]
            if not at:
                del looks[menu][key]
        looks[menu] = dict(sorted(looks[menu].items(), key=lambda kv: kv[1]["name"]))
    used = {n for m in looks.values() for v in m.values() for at in v["at"].values() for n in at}
    return {"source": "TS2Anthropometry accessories_catalogue.json and followup_masks_flags_morphs.json (Legacy Collection, read only)",
            "looks": looks, "items": {k: v for k, v in sorted(items.items()) if k in used}}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cat = json.load(open(argv[0], encoding="utf-8"))
    masks = json.load(open(argv[1], encoding="utf-8"))
    out = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "web", "accessories.json")
    table = build(cat, masks)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, separators=(",", ":"), sort_keys=False)
        f.write("\n")
    print("%s: %s looks, %d items" % (out, {k: len(v) for k, v in table["looks"].items()}, len(table["items"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
