"""Hair made from a photo (29 Dec 2026): the package part. studio/hair_helper/ makes the hair itself, in a Python of its own, and leaves hair.json and its pictures;
this turns them into a hairstyle the game can list.

At each age it's a copy of one of the game's own styles (base_for): the model, the mesh nodes and the Create-a-Sim entry are the game's, renamed, as
studio/hairstyles.py copies them, and only the meshes, their groups and their pictures are the made hair's. Every age is in one family, so a Sim keeps the hair as they
grow up. An elder's is the same hair gone grey, as the game does it. The mesh drawn from far away is the hair without its loose strands.
Nothing is written here: build() gives the resources, and MadeFolder.save checks and writes them."""
import json
import math
import os
import re
import struct
import uuid
import zlib

from studio import cc_check
from studio import dbpf_write as w
from studio import hairstyles as hs
from studio import paint
from studio import recolour as rc
from studio import reshape

T = cc_check.T
SEXES = {1: "f", 2: "m"}
AGES = {1: {"af": 72, "ef": 16, "tf": 4, "cu": 2, "pu": 1}, 2: {"am": 72, "em": 16, "tm": 4, "cu": 2, "pu": 1}}   # the head each age wears, and the game's number for the age
LETTER = {72: "a", 16: "e", 4: "t", 2: "c", 1: "p"}
# the game's style each age is copied from, the first the player's game has; any other of that age with a solid cap and see-through strands does as well
FIRST = {1: ("longpart", "bowltwist", "braidsup", "mob", "simple"), 2: ("frontalwave", "short", "simple")}
SOLID = 0xFFFFFFFF
BONES = 65
NEAR_TRIANGLES, FAR_GROUPS = 8000, 2
SIZES = (128, 256, 512, 1024)


class HairError(ValueError):
    """Why the hair couldn't be put together, as a plain phrase."""


# ---------------------------------------------------------------- what the hair maker left

def read_made(folder):
    """hair.json and its pictures, checked: {"groups", "ages", "pictures": [(width, height, rgba bytes)], ...}."""
    odd = HairError("what the hair maker made can't be read")

    def number(x, most):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and abs(x) <= most
    try:
        with open(os.path.join(folder, "hair.json"), encoding="utf-8") as f:
            made = json.load(f)
        pictures = []
        for n, p in enumerate(made["pictures"]):
            if p["file"] != "picture%d.rgba" % n or p["w"] not in SIZES or p["h"] not in SIZES:
                raise odd
            with open(os.path.join(folder, p["file"]), "rb") as f:
                raw = f.read(4*p["w"]*p["h"] + 1)
            if len(raw) != 4*p["w"]*p["h"]:
                raise odd
            pictures.append((p["w"], p["h"], raw))
        groups, ages = made["groups"], made["ages"]
        names = [g["name"] for g in groups]
        if made["v"] != 1 or not FAR_GROUPS <= len(groups) <= 8 or names[0] != "hair" or len(set(names)) != len(names) or not all(re.fullmatch(r"hairalpha\d", x) for x in names[1:]) or not ages:
            raise odd
        for g in groups:
            n = len(g["uv"])
            if not 3 <= n <= 0xFFFF or len(g["bones"]) != n or len(g["f"]) % 3 or not all(type(k) is int and 0 <= k < n for k in g["f"]) or type(g["tex"]) is not int \
                    or not 0 <= g["tex"] < len(pictures) or not all(len(p) == 2 and all(number(x, 8) for x in p) for p in g["uv"]) \
                    or not all(1 <= len(b) <= 3 and all(type(q) is int and 0 <= q < BONES and number(x, 1) and x > 0 for q, x in b) and abs(sum(x for _, x in b) - 1) < .01 for b in g["bones"]):
                raise odd
        for held in ages.values():
            if len(held) != len(groups) or not all(len(h["v"]) == len(h["n"]) == len(g["uv"]) and all(len(p) == 3 and all(number(x, 3) for x in p) for p in h["v"] + h["n"]) for h, g in zip(held, groups)):
                raise odd
        if sum(len(g["f"]) for g in groups) > 3*NEAR_TRIANGLES:
            raise odd
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        raise odd from e
    return dict(made, pictures=pictures)


# ---------------------------------------------------------------- the game's styles it's copied from

def bases_for(db, sex, age):
    """The keys of the game's own hair parts one age can be copied from, the likeliest first ([[each colour's part]])."""
    found = {}
    for p in db["parts"]:
        if p["sex"] in (SEXES[sex], "u") and p["ages"] == age and not p.get("clone") and not p.get("cc") and not p["name"].startswith("casie_"):
            found.setdefault((p["stem"], p["fam"]), {}).setdefault(p["colour"], p["key"])
    first = FIRST[sex]
    return [found[k] for k in sorted(found, key=lambda k: (first.index(k[0]) if k[0] in first else len(first), k))]


def base_for(src, db, sex, age, tone):
    """(the game's part's key, hairstyles.chain of it) for one age in one hair colour. HairError if the game has none that will do."""
    for parts in bases_for(db, sex, age):
        key = parts.get(tone)
        if not key or src.catalogue(key) is None:
            continue
        try:
            ch = hs.chain(src, key)
            subs = rc._subsets(*ch["part"])
            joints = [len(cc_check.read_rcol(d, T["GMDC"])["block"]["bones_at"]) for d in ch["meshes"]]
        except (hs.HairstyleError, rc.RecolourError, cc_check.Bad):
            continue
        if "hair" in subs and _strands(subs) and len(ch["meshes"]) == 2 and set(joints) == {BONES} and sum("lod15" in hs._rcol_name(d).lower() for d in ch["meshes"]) == 1:
            return key, ch
    raise HairError("the game has no hairstyle of that age to start from")


def _strands(subs):
    """The see-through group whose material the made strands wear."""
    return next((s for s in ("hairalpha5", "hair_alpha5", "hairalpha3", "hair_alpha3", "hair_alpha") if s in subs), None)


# ---------------------------------------------------------------- the pieces

def made_mesh(name, groups, places, game):
    """The groups as a mesh on the game's own bones (as they stand in the game's mesh `game`), each point with the bones and shares it was given."""
    block = cc_check.read_rcol(game, T["GMDC"])["block"]
    out = []
    for g, at in zip(groups, places):
        used = sorted({b for x in g["bones"] for b, _ in x})
        assign, weights = [], []
        for x in g["bones"]:
            total = sum(q for _, q in x)
            assign.append(tuple([used.index(b) for b, _ in x] + [0xFF]*(4 - len(x))))
            weights.append(tuple([q/total for _, q in x] + [0.0]*(3 - len(x))))
        layer = g["name"].replace("hairalpha", "")
        out.append({"name": g["name"], "pos": at["v"], "norm": [_unit(q) for q in at["n"]], "uv": g["uv"], "faces": g["f"], "bones": used, "assign": assign, "weights": weights,
                    "opacity": int(layer) if layer.isdigit() else SOLID})
    joints = [(tuple(q[:4]), tuple(q[4:])) for q in block["bones_at"]]
    made = w.mesh(name, out, joints)
    # (the made mesh ends with an empty shape a bone: the game's hair's own go there, as Sims are clicked by them)
    ends = b"".join(struct.pack("<I", 0) if not s else struct.pack("<2I", 3*len(s), 3*len(s)) + b"".join(struct.pack("<3f", *p) for t in s for p in t)
                    + struct.pack("<%dH" % (3*len(s)), *range(3*len(s))) for s in block["bone_shapes"])
    return made[:4] + (made[4][:-4*len(joints)] + ends,)


def _unit(q):
    size = math.sqrt(sum(x*x for x in q))
    return tuple(x/size for x in q) if size > 1e-6 else (0.0, 0.0, 1.0)


def shape_with(d, parts):
    """The shape d (already renamed) with this list of (mesh group, material) at its end."""
    block = cc_check.read_rcol(d, T["SHPE"])["block"]
    old = struct.pack("<I", len(block["parts"])) + b"".join(cc_check.s7_bytes(g) + cc_check.s7_bytes(m) for g, m in block["parts"][:1])
    at = d.rfind(old)
    if at < 0:
        raise HairError("the game's hairstyle isn't laid out as expected")
    return d[:at] + struct.pack("<I", len(parts)) + b"".join(cc_check.s7_bytes(g) + cc_check.s7_bytes(m) + bytes(9) for g, m in parts)


def base_name(label, tag, again=1):
    return re.sub(r"lod(\d)", r"l0d\1", "s2t_%s_ph%s" % (rc.slug(label) or "hair", tag[:10]))[:80] + ("x%d" % again if again > 1 else "")


def free_name(src, db, sex, tone, groups, pictures, ages, label, tag, clash):
    """The first of base_name's names none of whose parts has the number of something of the game's (about one name in a few hundred has: the game's numbers
    are short). clash(type, group, instance, second instance): whether something else has it. Up to 8 are tried."""
    chains = {}
    for age in ages:
        try:
            chains[age] = base_for(src, db, sex, age, "grey" if age == 16 else tone)[1]
        except HairError:
            continue
    for again in range(1, 9):
        base = base_name(label, tag, again)
        keys = [(t, w.GROUP) + cc_check.name_key(w.PREFIX + "%s%s_%s%d_%s" % (base, grey, m, n, end), t)[1:] for grey in ("", "_grey")
                for t, m, end, many in ((T["TXMT"], "m", "txmt", len(groups)), (T["TXTR"], "", "txtr", len(pictures))) for n in range(many)]
        for age, ch in chains.items():
            keys += [r[:4] for r in hs.copies(src, ch, None, "%s_%s" % (base, LETTER[age]))[0]]
        if not any(clash(*k) for k in keys):
            break
    return base


GREY = (62.0, 1.3, -1.0)     # the game's own elders' hair, the middle of its 32 grown styles (L*a*b*, 29 Dec 2026): soft, and with next to no colour in it
GREY_SPREAD, GREY_MOST = 8.5, 24.0   # how far its light and dark places are from that, usually and at most


def gone_grey(pictures):
    """The hair's pictures gone grey as the game's own does: a silver with gentle light and shade, whatever colour it was. Hair that's white or grey already is
    left as it is. (Scaled up to grey as a recolour is, dark hair came out hard black and white, and red hair blue: seen in the game, 29 Dec 2026.)"""
    counts = {}
    for _w, _h, d in pictures:
        for k in range(0, len(d), 4*7):                                       # (one dot in seven is plenty)
            if d[k + 3] >= rc.SOLID:
                c = d[k:k + 3]
                counts[c] = counts.get(c, 0) + 1
    many = sum(counts.values())
    if not many:
        return pictures
    seen = [(rc.lab(c), n) for c, n in counts.items()]
    mean = [sum(q[k]*n for q, n in seen)/many for k in range(3)]
    if mean[0] > 52 and math.hypot(*mean[1:]) < 9:
        return pictures
    spread = math.sqrt(sum((q[0] - mean[0])**2*n for q, n in seen)/many)
    middle, much = min(max(GREY[0], mean[0]), 74.0), min(2.2, GREY_SPREAD/max(spread, 1e-6))
    out, memo = [], {}
    for x, y, d in pictures:
        new = bytearray(d)
        for k in range(0, len(d), 4):
            c = d[k:k + 3]
            got = memo.get(c)
            if got is None:
                got = memo[c] = bytes(rc.rgb((middle + GREY_MOST*math.tanh((rc.lab(c)[0] - mean[0])*much/GREY_MOST), GREY[1], GREY[2])))
            new[k:k + 3] = got
        out.append((x, y, bytes(new)))
    return out


def _looks(src, ch, groups, pictures, base):
    """(materials and textures, [each group's material]) in one colour."""
    res, keys = [], []
    subs = rc._subsets(*ch["part"])
    for n, g in enumerate(groups):
        lk = rc._material(src.ref(*subs["hair" if g["name"] == "hair" else _strands(subs)]))
        tex, name = w.PREFIX + "%s_%d" % (base, g["tex"]), "%s_m%d" % (base, n)
        res.append(w.material(name, lk["kind"], [(k, tex if k == "stdMatBaseTextureName" else v) for k, v in lk["props"].items()], [tex], description=w.PREFIX + name))
        keys.append(res[-1][:4])
    for n, (a, b, d) in enumerate(pictures):
        fmt, levels = paint.dxt_levels(a, b, rc.mip_levels(a, b, d))
        res.append(w.texture("%s_%d" % (base, n), a, b, fmt, levels))
    return res, keys


def _part(src, key, ch, name, family, refs, groups):
    """The Create-a-Sim part and its catalogue entry, from the game's of `key`."""
    inst = zlib.crc32(name.encode()) | 0x80000000
    new = []
    for typ, k, v in ch["part"][0]:
        if k == "product" or k.startswith("override"):
            continue
        new.append((typ, k, name if k == "name" else family if k == "family" else cc_check.NO_ONE if k == "creator" else v & ~1 if k == "flags"
                    else 0 if k == "resourcekeyidx" else 1 if k == "shapekeyidx" else len(groups) if k == "numoverrides" else v))
        if k == "numoverrides":
            for n, g in enumerate(groups):
                new += [(typ, "override%dshape" % n, 0), (rc.CPF_TYPES["AnyString"], "override%dsubset" % n, g["name"]), (typ, "override%dresourcekeyidx" % n, 2 + n)]
    bitems, brefs = rc.catalogue_parts(src.catalogue(key), (T["GZPS"], w.GROUP, inst, 0))
    binst = zlib.crc32((name + "_binx").encode()) | 0x80000000
    return [(T["GZPS"], w.GROUP, inst, 0, rc.cpf_bytes(new)), (T["3IDR"], w.GROUP, inst, 0, w.part_list(refs)),
            (T["BINX"], w.GROUP, binst, 0, rc.cpf_bytes(bitems)), (T["3IDR"], w.GROUP, binst, 0, w.part_list(brefs))]


def build(src, db, made, sex, label, tag, accept=None, clash=None):
    """{"resources", "copied" (the game's models and mesh nodes, for World.add_copied), "from" [the parts copied], "part" (the grown Sim's, "group:instance"),
    "family", "tone", "ages", "kind", "name"} of the hair read_made gave. An age the game has nothing to copy for, or accept(resources, copied) turns down, is left
    out, but never the grown Sim's. clash: free_name's."""
    groups, (a, b, px) = made["groups"], made["pictures"][0]
    tone = rc.nearest_hair(rc.mean_lab(a, b, px))
    base = free_name(src, db, sex, tone, groups, made["pictures"], AGES[sex].values(), label, tag, clash) if clash else base_name(label, tag)
    family = str(uuid.uuid5(hs.FAMILY_NS, base))
    res, copied, froms, ages, part, looks = [], [], [], [], "", {}
    for head, age in AGES[sex].items():
        places = made["ages"].get(head)
        colour = "grey" if age == 16 else tone
        try:
            if places is None:
                raise HairError("that age wasn't made")
            key, ch = base_for(src, db, sex, age, colour)
            more = []
            if colour not in looks:   # (one set of pictures a colour, for every age)
                pictures = made["pictures"] if colour == tone else gone_grey(made["pictures"])
                more, keys = _looks(src, ch, groups, pictures, base if colour == tone else base + "_" + colour)
                looks[colour] = keys
            mine = "%s_%s" % (base, LETTER[age])
            files, cres, shape, taken = hs.copies(src, ch, None, mine)
            mats = [(g["name"], w.PREFIX + "%s_m%d" % (base if colour == tone else base + "_" + colour, n)) for n, g in enumerate(groups)]
            new = [r for r in files if r[0] in (T["CRES"], T["GMND"])] + [r[:4] + (shape_with(r[4], mats),) for r in files if r[0] == T["SHPE"]]
            near = next(d for d in ch["meshes"] if "lod15" not in hs._rcol_name(d).lower())
            for r in files:
                if r[0] == T["GMDC"]:
                    n = hs._rcol_name(r[4])
                    k = FAR_GROUPS if "lod15" in n.lower() else len(groups)
                    new.append(made_mesh(n[len(w.PREFIX):-len("_gmdc")], groups[:k], places[:k], near))
            new += more + _part(src, key, ch, mine + "_part", family, [cres, shape] + looks[colour], groups)
        except (HairError, hs.HairstyleError, rc.RecolourError) as e:
            looks.pop(colour, None) if colour != tone else None
            if age == 72:
                raise HairError(str(e)) from e
            continue
        if age != 72 and accept is not None and not accept(res + new, copied + taken):
            if more:
                looks.pop(colour, None)
            continue
        res, copied, froms = res + new, copied + taken, froms + [key]
        ages.append(age)
        if age == 72:
            part = "%08x:%08x" % (w.GROUP, zlib.crc32((mine + "_part").encode()) | 0x80000000)
    return {"resources": res, "copied": copied, "from": froms, "part": part, "family": family, "tone": tone, "ages": ages, "kind": "hairstyle", "name": base,
            "triangles": sum(len(g["f"]) for g in groups)//3}


# ---------------------------------------------------------------- what the hair maker needs of the game's

HEADS = ("af", "am", "ef", "em", "tf", "tm", "cu", "pu")
MOST_HAIR = 60               # (styles are enough to tell how far a skull may stand from its face)


def game_files(src, db):
    """{"heads": {head: {"v", "f", "n", "uv"}}, "hair": {"af", "am": [{"v", "f"}]}}: the faces of every age and the solid part of the game's own grown styles, which
    say where a head is under its hair. HairError if a grown Sim's can't be read."""
    heads, hair = {}, {"af": [], "am": []}
    for code in HEADS:
        _g, i, _i2 = cc_check.name_key("%sface_tslocator_gmdc" % code, T["GMDC"])
        d = src.scene(T["GMDC"], i)
        got = _solid(d, None) if d else None
        if got:
            heads[code] = {"v": got["v"], "f": got["f"], "n": got["n"], "uv": got["uv"]}
    if "af" not in heads or "am" not in heads:
        raise HairError("the game's own heads can't be read")
    for sex, code in ((1, "af"), (2, "am")):
        seen = set()
        for parts in bases_for(db, sex, 72):
            if len(seen) >= MOST_HAIR:
                break
            try:
                ch = hs.chain(src, next(iter(parts.values())))
            except hs.HairstyleError:
                continue
            if ch["base"].lower() in seen:
                continue
            seen.add(ch["base"].lower())
            got = _solid(next((d for d in ch["meshes"] if "lod15" not in hs._rcol_name(d).lower()), None), "hair")
            if got:
                hair[code].append({"v": got["v"], "f": got["f"]})
        if len(hair[code]) < 5:
            raise HairError("the game's own hairstyles can't be read")
    return {"heads": heads, "hair": hair}


def _solid(d, group):
    """One group of a mesh (the first, with None): {"v", "f", "n", "uv"} as plain lists, or None."""
    from studio import reshape
    if not d:
        return None
    try:
        m = reshape.read(d)
    except (reshape.ShapeError, cc_check.Bad, struct.error, IndexError):
        return None
    for name, k, corners in m["groups"]:
        if group is None or name.lower() == group:
            q = m["parts"][k]
            return {"v": [list(p) for p in q["v"]], "f": [int(c) for c in corners], "n": [list(p) for p in q["n"]], "uv": [list(p) for p in q["uv"]]}
    return None


def keep_game_files(src, db, path):
    """game_files kept in one file, made again when it isn't there."""
    if not os.path.isfile(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        part = "%s.%d.part" % (path, os.getpid())
        with open(part, "w", encoding="utf-8") as f:
            json.dump(game_files(src, db), f, separators=(",", ":"))
        os.replace(part, path)
    return path
