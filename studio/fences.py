"""(8.47, OUTSTANDING 19) Make for the game: the game's own fences in new colours, beside coverings.py's walls and floors, which passes them
here by their kind.

A fence (0x2CB230B8) is a catalogue entry naming three models: its rail, its rail laid cornerwise and its post (193 fences, 22 Dec 2026; a
few have no post). Every model has one shape, and that names one mesh node and one to four materials. A new colour is:
- the entry with its own name, description, GUID and keys, naming its own three models; its price, height, posts and whether Sims
  step over it stay the game's;
- each model (CRES) and shape (SHPE) byte for byte, but for its own name, the model's link to its shape and the shape's materials. The
  mesh node it names is the game's own, so no mesh is copied;
- a material and texture for each picture painted, the material the game's in every way but the texture it names.
A shape is named after its model with "_fence" on the end: the game draws a fence on a lot from its shape, looked up by that name
(FUN_00747b30: the model's name twice, else its name and "fence"), so under any other it's listed, charged for and never seen.
Shadows and kept pictures stay the game's materials. Half walls and greenhouse walls aren't offered: they stand in for walls.
cc_outdoors.check_fence reads the package back against the game's own models."""
import re
import struct

from studio import dbpf_write as w
from studio import outdoors, paint, recolour

FENCE = 0x2CB230B8
MODELS = ("rail", "diagrail", "post")
KEYS = outdoors.COMMON + ("rail", "diagrail", "post", "height", "maywalkover", "posttilespacing", "ishalfwall", "bearsload", "noshadow", "isgreenhouse")
FLAGS = {"maywalkover": 0, "posttilespacing": 1, "ishalfwall": 0, "bearsload": 0, "noshadow": 0, "isgreenhouse": 0}   # (as the game takes one that's missing)
NAME = re.compile(r"[a-z0-9_-]{1,80}")
SHAPE = "_fence_shpe"
MARK = b"\x0bcSGResource"
MOST_COST = 1000


def _error(why):
    from studio.coverings import CoveringError
    return CoveringError(why)


def entry_props(d):
    """{key: value} of a fence the tracker can colour, "type" "fence", or None."""
    from studio import cc_check
    try:
        props = {k.lower(): v for k, v in cc_check.read_cpf(d, "catalogue entry").items()}
    except cc_check.Bad:
        return None
    if str(props.get("type", "")).lower() != "fence" or not isinstance(props.get("guid"), int) or any(props.get(k) for k in ("ishalfwall", "isgreenhouse")) \
            or not all(NAME.fullmatch(str(props.get(k) or ("x" if k == "post" else "")).lower()) for k in MODELS):
        return None
    return dict(props, type="fence")


def renamed(d, name, link=None):
    """A model or shape record with another name (and, for a model, another key for its one link), or None if it isn't laid out as the
    game's fences' are."""
    at = d.find(MARK) + len(MARK) + 8
    if at < len(MARK) + 8 or d.count(MARK) != 1 or at >= len(d) or d[at] > 127:
        return None
    out = d[:at] + w.s7(name) + d[at + 1 + d[at]:]
    if link is not None:
        if struct.unpack_from("<2I", d) != (0xFFFF0001, 1):
            return None
        t, g, i, i2 = link
        out = out[:8] + struct.pack("<4I", g, i, i2, t) + out[24:]
    return out


def _models(src, props):
    """{"rail"...: {"cres", "shpe" (bytes), "parts": [(subset, material)]}} of the entry's models."""
    from studio import cc_check
    T, out = cc_check.T, {}
    for k in MODELS:
        name = str(props.get(k) or "").lower()
        if not name:
            continue
        cres = src.model(name)
        try:
            g, i, i2, t = struct.unpack_from("<4I", cres or b"", 8)
            shpe = src.linked("shpe", (t, g, i, i2)) if t == T["SHPE"] else None
            block = cc_check.read_rcol(shpe or b"", T["SHPE"])["block"]
        except (cc_check.Bad, struct.error):
            raise _error("one of its models isn't one the tracker can colour") from None
        if [str(x).lower() for x in block["items"]] != [name + "_tslocator_gmnd"] or renamed(cres, "x", (0, 0, 0, 0)) is None or renamed(shpe, "x") is None:
            raise _error("one of its models isn't one the tracker can colour")
        out[k] = {"cres": cres, "shpe": shpe, "parts": list(block["parts"])}
    return out


def read(src, key):
    """{"props", "models", "materials": {name: its block}, "textures": [the pictures to paint, in order]} of the game's fence."""
    from studio import cc_check
    props = src.items().get(key)
    if props is None or props.get("type") != "fence":
        raise _error("the tracker can't find that fence in the game")
    models = _models(src, props)
    mats, textures = {}, []
    for m in models.values():
        for part, mat in m["parts"]:
            n = str(mat).lower()
            if n in mats or "shadow" in n or "shadow" in str(part).lower():
                continue
            try:
                block = cc_check.read_rcol(src.material(n) or b"", cc_check.T["TXMT"])["block"]
            except (cc_check.Bad, struct.error):
                raise _error("one of its materials is a kind the tracker doesn't make") from None
            tex = str(block["props"].get("stdMatBaseTextureName", "")).lower()
            if block["kind"] != "StandardMaterial" or not NAME.fullmatch(tex):
                continue   # (nothing drawn on it: left as the game's)
            mats[n] = block
            if tex not in textures:
                textures.append(tex)
    if not textures:
        raise _error("it has no picture to paint")
    return {"props": props, "models": models, "materials": mats, "textures": textures}


def _label(tex, props):
    """A picture's name in plain words: what its file's name has past the fence's own."""
    same = 0
    for a, b in zip(tex, str(props.get("rail", "")).lower()):
        if a != b:
            break
        same += 1
    rest = tex[same:].strip("_-")
    words = re.sub(r"[_-]+", " ", rest).strip()
    return words if len(words) > 2 else "fence"


def plan(src, key):
    f = read(src, key)
    p = f["props"]
    labels = [_label(t, p) for t in f["textures"]]
    return {"what": "fence", "label": str(p.get("name", "")), "cost": p.get("cost", 0), "subsort": "", "surface": "", "sizes": [], "size": None,
            "texture": f["textures"][0], "textures": [{"label": n if labels.count(n) == 1 else "%s %d" % (n, k + 1), "texture": t}
                                                      for k, (n, t) in enumerate(zip(labels, f["textures"]))]}


def _recipes(target, n):
    try:
        return paint.recipe_from(target, n)
    except paint.PaintError as e:
        raise _error(str(e)) from None


def previews(src, key, target, most=256):
    """[(index, (width, height, RGBA))] of its pictures painted by `target`."""
    f = read(src, key)
    out = []
    for k, (tex, r) in enumerate(zip(f["textures"], _recipes(target, len(f["textures"])))):
        got = src.texture(tex, most)
        if got:
            tw, th, px = got
            out.append((k, (tw, th, px if r == "keep" else recolour.painted(tw, th, px, r, None))))
    return out


def make(src, key, target, label, taken, description="", clash=None):
    """The resources of the game's fence `key` in new colours, as coverings.make gives them."""
    from studio import cc_check, coverings
    T = cc_check.T
    f = read(src, key)
    props = f["props"]
    label, description = coverings._text(label, "name"), coverings._text(description or "", "description", empty=True)
    recipes = _recipes(target, len(f["textures"]))
    if all(r == "keep" for r in recipes):
        raise _error("there's nothing new to make")
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
    ends = [("TXTR", "_%d_txtr" % k) for k, r in enumerate(recipes) if r != "keep"] + [("TXMT", "_m%d_txmt" % k) for k in range(len(f["materials"]))] \
        + [(t, "_%s%s" % (k, end)) for k in f["models"] for t, end in (("CRES", "_cres"), ("SHPE", SHAPE))]
    base = _free(("s2t_%s_fence_%s_%s" % (recolour.slug(label), key, tag)), ends, clash)
    res, made = [], {}
    for k, (tex, r) in enumerate(zip(f["textures"], recipes)):
        if r == "keep":
            continue
        got = src.texture(tex)
        if got is None:
            raise _error("one of its pictures can't be read from the game")
        tw, th, px = got
        if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
            raise _error("one of its pictures is a size the tracker doesn't make")
        fmt, levels = paint.dxt_levels(tw, th, recolour.mip_levels(tw, th, recolour.painted(tw, th, px, r, None)))
        made[tex] = "%s_%d" % (base, k)
        res.append(w.texture(made[tex], tw, th, fmt, levels))
    swap = {}
    for k, (name, block) in enumerate(f["materials"].items()):
        tex = str(block["props"]["stdMatBaseTextureName"]).lower()
        if tex not in made:
            continue
        new = w.PREFIX + made[tex]
        mname = swap[name] = "%s_m%d" % (base, k)
        res.append(w.material(mname, block["kind"], [(a, new if a.startswith("stdMatBase") and a.endswith("TextureName") and str(v).lower() == tex else v)
                                                     for a, v in block["props"].items()],
                              [new if str(x).lower() == tex else x for x in block["textures"]], description=w.PREFIX + mname))
    names = {}
    for k, m in f["models"].items():
        names[k] = "%s_%s" % (base, k)
        shpe = w.key(names[k] + SHAPE, T["SHPE"])
        cres = w.key(names[k] + "_cres", T["CRES"])
        res.append((T["CRES"], cres[1], cres[2], cres[3], renamed(m["cres"], w.PREFIX + names[k] + "_cres", (T["SHPE"],) + tuple(shpe[1:4]))))
        body = shape_with(m["shpe"], w.PREFIX + names[k] + SHAPE, [(p, w.PREFIX + swap[str(x).lower()] if str(x).lower() in swap else x) for p, x in m["parts"]])
        res.append((T["SHPE"], shpe[1], shpe[2], shpe[3], body))
    guid, inst = coverings.free_guid(base, taken), coverings.entry_instance(base)
    cost = props.get("cost", 0)
    cost = cost if type(cost) is int and 0 <= cost <= MOST_COST else 1
    values = {"type": "fence", "name": label, "description": description, "guid": guid, "cost": cost, "deprecated": 0, "showincatalog": 1, "version": 2,
              "nicenessmultiplier": 1.0, "crapscore": 0.0, "resourcerestypeid": FENCE, "resourcegroupid": w.GROUP, "resourceid": inst,
              "stringsetrestypeid": coverings.STRINGSET, "stringsetgroupid": w.GROUP, "stringsetid": inst, "height": float(props.get("height") or 0.0),
              **{k: int(props.get(k, v)) for k, v in FLAGS.items()}, **{k: w.PREFIX + names[k] if k in names else "" for k in MODELS}}
    res.append((FENCE, w.GROUP, inst, 0, outdoors.entry_xml(KEYS, values)))
    res.append((coverings.STRINGSET, w.GROUP, inst, 0, w.text_list([(1, label, ""), (1, description, ""), (1, str(cost), "")])))
    return {"resources": res, "name": base, "guid": guid, "what": "fence"}


def shape_with(d, name, parts):
    """A shape record with another name and other materials on its parts, each part's own settings kept."""
    from studio import cc_check, measured
    at = measured._shape_parts_at(d)
    r, body = cc_check.R(d, "shape"), b""
    r.o = at
    if r.u32() != len(parts):
        raise _error("one of its models isn't one the tracker can colour")
    for part, mat in parts:
        if r.s7() != part:
            raise _error("one of its models isn't one the tracker can colour")
        r.s7()
        body += w.s7(part) + w.s7(mat) + r.raw(9)
    out = renamed(d[:at + 4] + body + d[r.o:], name)
    if out is None:
        raise _error("one of its models isn't one the tracker can colour")
    return out


def _free(base, ends, clash):
    from studio import cc_check, coverings
    for n in range(1, coverings.NAME_TRIES + 1):
        b = base if n == 1 else "%s_%d" % (base, n)
        if clash is None or not any(clash(cc_check.T[t], w.key(b + e, cc_check.T[t])[2]) for t, e in ends) and not coverings.entry_taken(b, FENCE, clash):
            return b
    raise _error("its names clash with things already in your game or Downloads folder")
