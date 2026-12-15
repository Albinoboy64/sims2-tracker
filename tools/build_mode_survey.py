"""Read-only survey of the game's build and buy mode files, for docs/research/build-mode-formats.md (brief 8).

    py -B tools\\build_mode_survey.py "<game folder>" [--out survey.json]

Reads, never writes, each pack's catalogue packages (TSData\\Res\\Catalog), object packages (TSData\\Res\\Objects)
and 3D object packages (TSData\\Res\\Sims3D\\Objects*.package), one at a time. Run it with the game closed. Prints a
short summary and, with --out, writes everything it counted as JSON (outside the repo).

What it counts:
- wall and floor coverings: the catalogue entries (property sets 0xCCA8E925) by kind, their keys and values, and the
  material and texture each names (texture sides and formats);
- objects (OBJD): the 16-bit words after the 64-byte name, which of them hold another object's GUID, the pack
  flags of the objects each pack adds (every pack's objects.package repeats the earlier packs' objects, so an object
  counts for the first pack that has it), and the function and room sort words by kind of object;
- paintings: their object recolours (MMAT), the parts (subsets) recoloured and the textures' sides;
- SLOT and GLOB (semi-global group) resources in the object packages."""
import argparse
import collections
import json
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import ccscan  # noqa: E402
import dbpf  # noqa: E402

T = dict(ccscan.T, SLOT=0x534C4F54, CTSS=0x43545353)
CATALOGUE = 0xCCA8E925          # a wall or floor covering's catalogue entry (SimPE and ccscan call the type XOBJ)
OTHER_CATALOGUE = 0x4DCADB7E    # another catalogue property set in the same bundles (counted by its "type")
WORDS = 0x6C                    # OBJD words read after the name (the game's objects have 0x6A to 0x6C)
PACK_ORDER = ["Base", "EP1", "EP2", "EP3", "EP4", "EP5", "EP6", "EP7", "EP8", "EP9", "SP1", "SP2", "SP4", "SP5",
              "SP6", "SP7"]
TEX_FORMAT = {1: "raw ARGB", 2: "raw RGB", 3: "alpha 8", 4: "DXT1", 5: "DXT3", 6: "grey 8", 7: "raw ARGB 2",
              8: "DXT5", 9: "raw RGB 2"}
KINDS = {   # an object's kind by its OBJD name, for the sort words (names are the game's own, lower case)
    "painting": r"painting|picture|portrait|poster|photo",
    "seat": r"chair|sofa|couch|loveseat|stool|bench|recliner",
    "table": r"table|desk|counter",
    "bed": r"\bbed|crib",
    "lamp": r"lamp|light|sconce|chandelier",
    "plumbing": r"toilet|shower|tub|sink",
}


def packs(game):
    have = [p for p in os.listdir(game) if os.path.isdir(os.path.join(game, p, "TSData"))]
    return sorted(have, key=lambda p: (PACK_ORDER.index(p) if p in PACK_ORDER else 99, p))


def files(game, pack, *sub):
    folder = os.path.join(game, pack, "TSData", "Res", *sub)
    out = []
    for dp, _, names in os.walk(folder):
        if "locale" in dp.lower().split(os.sep):
            continue
        out += [os.path.join(dp, n) for n in names if n.lower().endswith(".package")]
    return sorted(out)


def props(d):
    """{key: value} of a property set, binary or XML, every value kind (ccscan.property_set reads only the text
    values of an XML one)."""
    if d[:4] == b"\xe0\x50\xe7\xcb":
        return ccscan.property_set(d)
    t = d.decode("utf-8", "replace")
    return dict(re.findall(r'<Any\w+ key="([^"]+)"[^>]*>([^<]*)<', t))


def sgname(d):
    """A scene-graph resource's own name (after cSGResource), or None."""
    k = d.find(b"cSGResource")
    if k < 0:
        return None
    try:
        name, _ = ccscan._s7(d, k + 11 + 8)
    except (IndexError, struct.error, ValueError):
        return None
    return name.lower() or None


def texture_info(d):
    """(width, height, format, levels) of a texture (TXTR), or None."""
    k = d.find(b"cSGResource")
    if k < 0:
        return None
    try:
        _, o = ccscan._s7(d, k + 11 + 8)
        w, h, fmt, levels = struct.unpack_from("<4I", d, o)
    except (IndexError, struct.error, ValueError):
        return None
    return (w, h, fmt, levels) if 0 < w <= 16384 and 0 < h <= 16384 else None


def material_info(d):
    """(material type, {property: value}) of a TXMT."""
    _, o = ccscan.rcol_links(d)
    nblocks = struct.unpack_from("<I", d, o)[0]
    o += 4 + 4 * nblocks
    _, o = ccscan._s7(d, o)
    o += 8
    _, o = ccscan._s7(d, o)
    o += 8
    _, o = ccscan._s7(d, o)
    _, o = ccscan._s7(d, o)
    mtype, o = ccscan._s7(d, o)
    values = {}
    n = struct.unpack_from("<I", d, o)[0]
    o += 4
    for _ in range(min(n, 500)):
        k, o = ccscan._s7(d, o)
        v, o = ccscan._s7(d, o)
        values[k] = v
    return mtype, values


class Scene:
    """The game's materials and textures by name, from every pack's 3D object and catalogue packages (later packs
    over earlier, as the game loads them)."""

    def __init__(self, paths):
        self.txmt, self.txtr = {}, {}
        for path in paths:
            try:
                pk = dbpf.Package(path)
            except (OSError, dbpf.Damaged):
                continue
            for e in pk.entries:
                if e[0] not in (T["TXMT"], T["TXTR"]):
                    continue
                try:
                    d = pk.data(e)
                except (dbpf.Damaged, ValueError, IndexError):
                    continue
                name = sgname(d[:600])
                if not name:
                    continue
                if e[0] == T["TXMT"]:
                    try:
                        self.txmt[re.sub(r"^##0x[0-9a-f]{8}!", "", name)] = material_info(d)
                    except (IndexError, struct.error, ValueError):
                        pass
                else:
                    info = texture_info(d[:800])
                    if info:
                        self.txtr[re.sub(r"^##0x[0-9a-f]{8}!", "", name)] = info

    def texture_of(self, material):
        """(texture name, (w, h, format, levels)) of a material's base texture, or (None, None)."""
        m = self.txmt.get(material.lower() + "_txmt") or self.txmt.get(material.lower())
        if not m:
            return None, None
        tex = (m[1].get("stdMatBaseTextureName") or "").lower()
        tex = re.sub(r"^##0x[0-9a-f]{8}!", "", tex)
        info = self.txtr.get(tex + "_txtr") or self.txtr.get(tex)
        return tex or None, info


def size_tally(infos):
    sides = collections.Counter(f"{i[0]}x{i[1]}" for i in infos if i)
    fmts = collections.Counter(TEX_FORMAT.get(i[2], str(i[2])) for i in infos if i)
    levels = collections.Counter(i[3] for i in infos if i)
    return {"sides": sides.most_common(12), "formats": fmts.most_common(), "levels": levels.most_common(6)}


def survey(game):
    out = {"game": game, "packs": packs(game)}
    scene_paths, cat_paths, obj_paths = [], [], []
    for p in out["packs"]:
        scene_paths += [f for f in files(game, p, "Sims3D") if os.path.basename(f).lower().startswith("objects")]
        scene_paths += files(game, p, "3D")   # (wall and floor materials and textures)
        cat_paths += files(game, p, "Catalog")
        obj_paths += [(p, f) for f in files(game, p, "Objects")]
    print(f"{len(scene_paths)} 3D packages, {len(cat_paths)} catalogue, {len(obj_paths)} object", flush=True)
    scene = Scene(scene_paths + cat_paths)
    print(f"{len(scene.txmt)} materials, {len(scene.txtr)} textures", flush=True)

    # ---- Catalogue entries (coverings and other build items)
    by_type, keysets, samples, values, coverings = collections.Counter(), {}, {}, collections.defaultdict(collections.Counter), collections.defaultdict(list)
    for path in cat_paths:
        try:
            pk = dbpf.Package(path)
        except (OSError, dbpf.Damaged):
            continue
        for e in pk.entries:
            if e[0] not in (CATALOGUE, OTHER_CATALOGUE):
                continue
            try:
                ps = props(pk.data(e))
            except (dbpf.Damaged, ValueError, IndexError, struct.error):
                continue
            kind = ("%08X " % e[0]) + str(ps.get("type", "?"))
            by_type[kind] += 1
            keysets.setdefault(kind, collections.Counter())[tuple(sorted(ps))] += 1
            samples.setdefault(kind, {"file": os.path.relpath(path, game), "group": "%08X" % e[1],
                                      "instance": "%08X" % e[2], "values": {k: str(v) for k, v in ps.items()}})
            for k in ("subsort", "cost", "version", "surfacetype", "routingcost", "brightness", "showincatalog",
                      "deprecated", "nicenessmultiplier", "crapscore", "stringsetid", "resourcerestypeid"):
                if k in ps:
                    values[f"{kind}.{k}"][str(ps[k])] += 1
            if e[0] == CATALOGUE and ps.get("type") in ("wall", "floor") and ps.get("material"):
                coverings[ps["type"]].append((ps["material"], ps.get("guid"), os.path.relpath(path, game)))
    out["catalogue_types"] = by_type.most_common()
    out["catalogue_keys"] = {k: [[list(ks), n] for ks, n in v.most_common(3)] for k, v in keysets.items()}
    out["catalogue_samples"] = samples
    out["catalogue_values"] = {k: v.most_common(15) for k, v in values.items()}
    out["coverings"] = {}
    for kind, items in coverings.items():
        infos, missing, shaders = [], 0, collections.Counter()
        for material, _, _ in items:
            tex, info = scene.texture_of(material)
            m = scene.txmt.get(material.lower() + "_txmt")
            if m:
                shaders[m[0]] += 1
            if info:
                infos.append(info)
            else:
                missing += 1
        out["coverings"][kind] = {"entries": len(items), "texture_found": len(infos), "texture_missing": missing,
                                  "material_types": shaders.most_common(6), **size_tally(infos),
                                  "examples": items[:3]}
        if items:
            m = scene.txmt.get(items[0][0].lower() + "_txmt")
            out["coverings"][kind]["example_material"] = {"name": items[0][0], "type": m[0] if m else None,
                                                          "properties": m[1] if m else None}

    # ---- Objects (OBJD), SLOT, GLOB
    objds, slots, globs, groups_per_pkg = [], collections.Counter(), collections.Counter(), {}
    for pack, path in obj_paths:
        try:
            pk = dbpf.Package(path)
        except (OSError, dbpf.Damaged):
            continue
        groups = set()
        for e in pk.entries:
            if e[0] == T["OBJD"]:
                try:
                    d = pk.data(e)
                except (dbpf.Damaged, ValueError, IndexError):
                    continue
                if len(d) < 64 + 2 * 0x42:
                    continue
                n = (len(d) - 64) // 2
                words = list(struct.unpack_from(f"<{min(n, WORDS)}H", d, 64))
                objds.append({"pack": pack, "name": ccscan._resource_name(d), "group": e[1], "instance": e[2],
                              "len": len(d), "words": words, "guid": struct.unpack_from("<I", d, 0x5C)[0]})
                groups.add(e[1])
            elif e[0] == T["SLOT"]:
                slots[pack] += 1
            elif e[0] == T["GLOB"]:
                try:
                    d = pk.data(e)
                    k = 64
                    ln = d[k]
                    globs[d[k + 1:k + 1 + ln].decode("latin1")] += 1
                except (dbpf.Damaged, ValueError, IndexError):
                    continue
        groups_per_pkg[os.path.relpath(path, game)] = len(groups)
    out["objd_count"] = len(objds)
    out["objd_lengths"] = collections.Counter(o["len"] for o in objds).most_common(6)
    out["slot_resources"] = dict(slots)
    out["glob_groups"] = globs.most_common(25)
    out["object_groups"] = groups_per_pkg

    guids = {o["guid"] for o in objds}
    pair_hits = collections.Counter()
    for o in objds:
        w = o["words"]
        for k in range(len(w) - 1):
            v = w[k] | (w[k + 1] << 16)
            if v and v != o["guid"] and v in guids and k != 14:
                pair_hits[k] += 1
    out["words_holding_other_guids"] = ["0x%02X: %d" % (k, n) for k, n in pair_hits.most_common(10)]

    # Pack flags (words 0x40, 0x41) of the objects each pack adds.
    first, flags_by_pack = {}, {}
    for o in objds:
        first.setdefault(o["guid"], o)
    for o in first.values():
        if len(o["words"]) > 0x41:
            flags_by_pack.setdefault(o["pack"], collections.Counter())["%04X %04X" % (o["words"][0x40], o["words"][0x41])] += 1
    out["objects_new_in_pack"] = {p: sum(c.values()) for p, c in flags_by_pack.items()}
    out["pack_flags_by_pack"] = {p: c.most_common(5) for p, c in flags_by_pack.items()}

    # Words holding a GUID: the object's own, another object's, nothing, or something else.
    names = {o["guid"]: o["name"] for o in first.values()}
    pairs = {}
    for k in (0x15, 0x17, 0x1D, 0x34, 0x46):
        c = collections.Counter()
        for o in objds:
            w = o["words"]
            v = w[k] | (w[k + 1] << 16) if k + 1 < len(w) else None
            c["zero" if not v else "own" if v == o["guid"] else "another object's" if v in names else "other"] += 1
        pairs["0x%02X" % k] = dict(c)
    out["guid_words"] = pairs

    # Sort words by kind of object, and price (word 0x12) against the catalogue string resource (0x29).
    kinds = {}
    for kind, pattern in KINDS.items():
        sel = [o for o in objds if re.search(pattern, o["name"].lower()) and len(o["words"]) > 0x46
               and o["words"][0x0B] in (0xFFFF, 0)]
        kinds[kind] = {"count": len(sel), **{
            name: collections.Counter("%04X" % o["words"][k] for o in sel).most_common(6)
            for name, k in (("type_0x09", 0x09), ("price_0x12", 0x12), ("room_0x27", 0x27), ("function_0x28", 0x28),
                            ("subsort_0x46", 0x46), ("catalog_strings_0x29", 0x29))}}
    out["sort_words_by_kind"] = kinds
    out["objd_examples"] = {}
    for want in ("Painting - Vertical - Bella", "Chair - Dining - Club", "Chair - Dining - Art Nouveau"):
        hit = next((o for o in objds if o["name"] == want), None)
        if hit:
            w = hit["words"]
            out["objd_examples"][want] = {"pack": hit["pack"], "guid": "%08X" % hit["guid"],
                                          "0x46 names": names.get(w[0x46] | (w[0x47] << 16)),
                                          "words": " ".join("%04X" % x for x in w)}

    # ---- Paintings: object recolours (MMAT) of painting objects.
    painting_guids = {o["guid"] for o in objds if re.search(KINDS["painting"], o["name"].lower())}
    subsets, tex_infos, per_object = collections.Counter(), [], collections.Counter()
    for path in cat_paths:
        try:
            pk = dbpf.Package(path)
        except (OSError, dbpf.Damaged):
            continue
        for e in pk.of_type(T["MMAT"]):
            try:
                ps = props(pk.data(e))
            except (dbpf.Damaged, ValueError, IndexError, struct.error):
                continue
            g = ps.get("objectGUID")
            g = int(g, 0) if isinstance(g, str) and re.fullmatch(r"(0x)?[0-9a-fA-F]+", g) else g
            if g not in painting_guids:
                continue
            subsets[str(ps.get("subsetName"))] += 1
            per_object[g] += 1
            _, info = scene.texture_of(str(ps.get("name", "")))
            if info:
                tex_infos.append(info)
    out["paintings"] = {"objects": len(painting_guids), "objects_with_recolours": len(per_object),
                        "recolours": sum(per_object.values()), "subsets": subsets.most_common(12),
                        **size_tally(tex_infos)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("game", help="the game folder (the one holding Base, EP1 and so on)")
    ap.add_argument("--out", help="write everything counted here as JSON")
    a = ap.parse_args(argv)
    if not os.path.isdir(os.path.join(a.game, "Base")) and not os.path.isdir(os.path.join(a.game, "TSData")):
        ap.error("that isn't a game folder")
    result = survey(a.game)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=1, default=str)
    for k in ("catalogue_types", "coverings", "guid_words", "objects_new_in_pack", "pack_flags_by_pack", "paintings",
              "slot_resources", "glob_groups"):
        print(f"\n{k}: {json.dumps(result[k], default=str)[:1500]}")


if __name__ == "__main__":
    main()
