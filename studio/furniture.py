"""Make for the game (stage 1): new colours for the game's own furniture (object recolours).

The game lists a piece's colours in Buy mode from its object recolours (MMAT, in its Catalog\\Materials packages):
each names the object (its GUID), its model, one part of it (the "subset": fabric, frame...) and the material that
part is drawn with. Every one of the game's 9,494 has the same eleven values; each colour covers one part (2,472
colours, one part each), with extra records only for an object's states (a lamp on or off). Measured on the Legacy
copy, 12 Dec 2026.

A furniture colour made here, per part that changes (parts left "keep" stay as they are):
- a material (TXMT): the game's material for the colour it starts from (the part's default one unless another is
  picked), the same in every way but the base texture;
- a texture (TXTR): that colour's texture painted by the recipe (paint.py), 32-bit or the smaller format;
- an object recolour (MMAT) per object the game gives that part's colours to (a model can serve several catalogue
  items): the game's own record for that part with the new material's name, a colour family of its own (one per part,
  as the game's), never the default colour, no creator. cc_check refuses any other form, and any part the game
  doesn't recolour itself.

Only parts with no states (object state -1, state flags 0: most furniture; lamps' lit parts and the like wait) are
offered. No object, GUID or behaviour is ever made: the game's piece gains a colour, as Body Shop's and SimPE's
recolours give it."""
import glob
import os
import re
import struct
import uuid
import zlib

from studio import cc_check
from studio import dbpf_write as w
from studio import paint
from studio import recolour

T = cc_check.T
FAMILY_NS = uuid.UUID("6b1e0f3a-8c2d-4e5f-a1b0-9d8c7e6f5a4b")   # (a made colour's family, from its name and part)
MAX_PARTS = 8            # parts one colour changes (the game's pieces have at most a handful)


class FurnitureError(Exception):
    """Why a furniture colour couldn't be made, in the player's words."""


def materials_files(install):
    """The packages of an install that hold the game's object recolours: each pack's Catalog folder (Materials and
    Bins), in the game's order."""
    out = []
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        cat = os.path.join(install, pack, "TSData", "Res", "Catalog")
        for sub in ("Materials", "Bins"):
            out += sorted(glob.glob(os.path.join(glob.escape(cat), sub, "*.package")))
    return out


class GameSource:
    """The game's furniture colours, materials, textures and meshes: object recolours from its Catalog packages, the
    rest from 3D faces' furniture index (face3d.Planner._objects)."""

    def __init__(self, planner, files):
        self.planner = planner
        self._files = list(files)
        self._by_model = None

    def records(self, model):
        """[(property items, props)] of the game's object recolours for a model (its scene graph's name, such as
        "sofaclub_cres"), in the order the game's files hold them."""
        if self._by_model is None:
            import dbpf
            by = {}
            for path in self._files:
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                for e in pk.entries:
                    if e[0] != T["MMAT"]:
                        continue
                    try:
                        items = recolour.cpf_items(pk.data(e))
                    except (recolour.RecolourError, struct.error, ValueError, UnicodeDecodeError):
                        continue
                    props = recolour.props_of(items)
                    if cc_check.mmat_entry(props) is None:
                        continue
                    by.setdefault(props["modelName"].lower(), []).append((items, props))
            self._by_model = by
        return self._by_model.get(model.lower(), [])

    def models(self):
        """Every model the game has object recolours for (each by its scene graph's name), sorted."""
        self.records("")
        return sorted(self._by_model)

    def material(self, name):
        return self.planner._obj_res("txmt", name.lower() + "_txmt")

    def texture(self, name, want=1024):
        got = self.planner.tex._load(name, want, decode=True, get=lambda key: self.planner._obj_res("txtr", key))
        return got if got and got[0] * got[1] * 4 == len(got[2]) else None

    def pieces(self, base, subsets):
        """[(positions, uvs, triangles, part index)] of a model's meshes (by the name its shapes start with), each
        group drawn by one of `subsets` (their names, lower case), for paint.uv_maps."""
        import face3d
        objs = self.planner._objects()
        out = []
        for sname in sorted(n for n in objs["shpe"] if n.startswith(base + "_") and not re.search(r"thumbnail|lod\d|shadow", n)):
            sd = self.planner._obj_res("shpe", sname)
            try:
                shape = cc_check.read_rcol(sd, T["SHPE"])["block"] if sd else None
            except cc_check.Bad:
                shape = None
            for node in (shape or {}).get("items", []):
                node = node.split("!")[-1]
                if not node.lower().endswith("_gmnd") or re.search(r"lod\d", node.lower()):
                    continue
                md = self.planner._obj_res("gmdc", node[:-5] + "_gmdc")
                try:
                    mesh = face3d.Mesh(md) if md else None
                except (ValueError, struct.error, IndexError):
                    mesh = None
                if mesh is None or not mesh.v or not mesh.uv:
                    continue
                at = 0
                for gname, n in zip(mesh.groups, mesh.group_sizes):
                    tris = mesh.t[at:at + n]
                    at += n
                    if str(gname).lower() in subsets and tris:
                        out.append((mesh.v, mesh.uv, tris, subsets.index(str(gname).lower())))
        return out


def parts(src, model):
    """The parts of a model a colour can be made for: [{"subset", "default", "colours": [material names], "guids"}],
    in name order. Parts the game colours only by state (a lamp's lit shade) are left out."""
    by = {}
    for items, props in src.records(model):
        key = props["subsetName"].lower()
        plain = cc_check._signed(props["objectStateIndex"]) == -1 and props["materialStateFlags"] == 0
        p = by.setdefault(key, {"subset": key, "default": None, "colours": [], "guids": [], "plain": True, "records": {}})
        p["plain"] = p["plain"] and plain
        name = props["name"].lower()
        if name not in p["colours"]:
            p["colours"].append(name)
        if props["objectGUID"] not in p["guids"]:
            p["guids"].append(props["objectGUID"])
        if props["defaultMaterial"] and p["default"] is None:
            p["default"] = name
        p["records"].setdefault((props["objectGUID"], name), items)
    out = []
    for key in sorted(by):
        p = by[key]
        if p["plain"] and p["colours"]:
            p["default"] = p["default"] or p["colours"][0]
            out.append(p)
    return out


def _texture_of(src, name):
    d = src.material(name)
    if not d:
        raise FurnitureError("one of its colours' materials isn't in the game")
    try:
        mat = cc_check.read_rcol(d, T["TXMT"])["block"]
    except cc_check.Bad:
        raise FurnitureError("one of its materials is a kind the tracker doesn't recolour") from None
    tex = mat["props"].get("stdMatBaseTextureName", "")
    if not tex or tex.lower() in ("null", "none"):
        raise FurnitureError("one of its parts has no texture to colour")
    return mat, tex.lower()


def _plan(src, model, starts):
    """(parts, [(material, texture name)] each part starts from). starts: {subset: material name} (a part not named
    starts from its default colour); a name the game doesn't give that part is refused."""
    if not isinstance(model, str) or not re.fullmatch(r"[a-z0-9_]{1,80}_cres", model.lower()):
        raise FurnitureError("the tracker can't find that piece in the game")
    ps = parts(src, model)
    if not ps:
        raise FurnitureError("the game gives that piece no colours the tracker can add to")
    if len(ps) > MAX_PARTS:
        raise FurnitureError("that piece has more parts than the tracker colours at once")
    starts = starts or {}
    if not isinstance(starts, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in starts.items()):
        raise FurnitureError("the colours to start from aren't ones the tracker reads")
    known = {p["subset"] for p in ps}
    if set(k.lower() for k in starts) - known:
        raise FurnitureError("one of the parts to start from isn't one of the piece's")
    froms = []
    for p in ps:
        name = starts.get(p["subset"], p["default"]).lower()
        if name not in p["colours"]:
            raise FurnitureError("one of the colours to start from isn't one the game gives that part")
        froms.append((name,) + _texture_of(src, name))
    return ps, froms


def plan(src, model, starts=None):
    """{"parts": [{"subset", "default", "colours", "texture"}]} for the page: each part with the game's colours for it
    and the texture the colour starts from."""
    ps, froms = _plan(src, model, starts)
    return {"parts": [{"subset": p["subset"], "default": p["default"], "colours": list(p["colours"]), "texture": f[2]}
                      for p, f in zip(ps, froms)]}


def _maps(src, model, ps, recipes):
    if all(r == "keep" or r["style"] == "even" for r in recipes) or not hasattr(src, "pieces"):
        return {}
    return paint.uv_maps(src.pieces(model[:-len("_cres")], [p["subset"] for p in ps]), len(ps))


def make(src, model, target, label, starts=None, small=False):
    """The resources of a new colour for the game's piece `model` ("sofaclub_cres"): target a colour or a recipe with
    one entry per part (plan's order; "keep" leaves a part as it is), named after `label`. {"resources", "parts",
    "name", "objects"}; FurnitureError if it can't be made."""
    ps, froms = _plan(src, model, starts)
    try:
        recipes = paint.recipe_from(target, len(ps))
    except paint.PaintError as e:
        raise FurnitureError(str(e)) from None
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
    froms_key = "%06x" % (zlib.crc32("|".join(f[0] for f in froms).encode()) & 0xFFFFFF)
    base = "s2t_%s_%s_%s%s%s" % (recolour.slug(label), recolour.slug(model[:-len("_cres")]), tag, froms_key, "_s" if small else "")
    maps = _maps(src, model, ps, recipes)
    res, guids = [], set()
    for k, (p, (start, mat, tex), recipe) in enumerate(zip(ps, froms, recipes)):
        if recipe == "keep":
            continue
        got = src.texture(tex)
        if got is None:
            raise FurnitureError("one of its textures can't be read from the game")
        tw, th, px = got
        if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
            raise FurnitureError("one of its textures is a size the tracker doesn't make")
        tname, mname = "%s_%d" % (base, k), "%s_m%d" % (base, k)
        levels = recolour.mip_levels(tw, th, recolour.painted(tw, th, px, recipe, maps.get(k)))
        if small:
            fmt, levels = paint.dxt_levels(tw, th, levels)
            res.append(w.texture(tname, tw, th, fmt, levels))
        else:
            res.append(w.texture(tname, tw, th, 1, levels))
        props = [(key, w.PREFIX + tname if key.startswith("stdMatBase") and key.endswith("TextureName") and v.lower() == tex else v)
                 for key, v in mat["props"].items()]
        texs = [w.PREFIX + tname if x.lower() == tex else x for x in mat["textures"]]
        res.append(w.material(mname, mat["kind"], props, texs, description=w.PREFIX + mname))
        family = str(uuid.uuid5(FAMILY_NS, base + "/" + p["subset"]))
        for guid in p["guids"]:
            items = p["records"].get((guid, start)) or next(it for (g, _), it in p["records"].items() if g == guid)
            new = []
            for typ, key, v in items:
                if key == "name":
                    v = w.PREFIX + mname
                elif key == "family":
                    v = family
                elif key == "defaultMaterial":
                    v = False
                elif key == "creator":
                    v = cc_check.NO_ONE
                new.append((typ, key, v))
            inst = cc_check.mmat_instance(mname, guid)
            res.append((T["MMAT"], w.GROUP, inst, 0, recolour.cpf_bytes(new)))
            guids.add(guid)
    return {"resources": res, "parts": sum(r != "keep" for r in recipes), "name": base, "objects": len(guids)}


def previews(src, model, target, starts=None, size=256):
    """[(part index, texture name it starts from, (width, height, RGBA))] of each part painted by `target`, at most
    `size` wide; a kept part is the game's own."""
    ps, froms = _plan(src, model, starts)
    try:
        recipes = paint.recipe_from(target, len(ps))
    except paint.PaintError as e:
        raise FurnitureError(str(e)) from None
    maps = _maps(src, model, ps, recipes)
    out = []
    for k, ((start, mat, tex), recipe) in enumerate(zip(froms, recipes)):
        got = src.texture(tex, size)
        if got:
            tw, th, px = got
            out.append((k, tex, (tw, th, px if recipe == "keep" else recolour.painted(tw, th, px, recipe, maps.get(k)))))
    return out
