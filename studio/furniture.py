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
import math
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


# (Phase 6) the game's paintings a photo can go in, by model, with the part that is the picture and a name for the
# list. Of the 41 painting objects with object recolours (an OBJD named painting, picture, portrait, poster or photo;
# tools/build_mode_survey.py on the Legacy copy, 16 Dec 2026), these are the 29 whose picture is one flat surface
# (28 models: the bulletin board and the Will Wright poster share one), each looked at with a photo in it. Left out:
# the masks, fish reliefs, growth chart and China mask (shaped, their pictures cut into pieces), the table photo
# collection (several small frames on one texture), the hanging sign (it stands out from the wall, a picture on each
# side), the shadow box (a box of things) and the neon flamingo (its glowing parts change with the light). Of the
# base game's three only the Central Asian wall tapestry is here; the rest come with packs, and as the list is read
# from the player's own install, a pack they don't have adds nothing to it.
PAINTINGS = {
    "paintingcentralasianwalltapes_cres": ("tapestry", "Central Asian wall tapestry"),
    "paintingbulletinboard_cres": ("surface", "Bulletin board and Will Wright poster"),
    "paintingfantasytapestry_cres": ("painting", "Fantasy tapestry"),
    "paintingwoodcarving_cres": ("surface", "Woodcarving"),
    "paintingpostertech_cres": ("poster", "Tech poster"),
    "paintinglargemetro_cres": ("painting", "Large metro painting"),
    "paintingjerseysporty_cres": ("painting", "Sports jersey"),
    "posterplumbob_cres": ("poster", "Plumbob poster"),
    "paintingsims3_cres": ("surface", "Sims 3 painting"),
    "paintinglargecomic_cres": ("painting", "Large comic painting"),
    "paintingcartooncat_cres": ("body", "Cartoon cat"),
    "sculpturetokonoma_cres": ("painting", "Tokonoma"),
    "paintingsunset_cres": ("painting", "Sunset painting"),
    "paintingposter_cres": ("poster", "Travel poster"),
    "paintingsophisticatedmetro_cres": ("painting", "Sophisticated metro painting"),
    "paintingatomicagekids_cres": ("painting", "Atomic Age kids"),
    "paintinggearhead_cres": ("canvas", "Gearhead painting"),
    "paintingtech_cres": ("canvas", "Tech painting"),
    "paintingpetcartoon_cres": ("body", "Pet cartoon"),
    "posterpetfood_cres": ("poster", "Pet food poster"),
    "paintingseasonalhome_cres": ("canvas", "Seasonal home painting"),
    "paintinglandscapemysims_cres": ("surface", "MySims landscape"),
    "paintingatomicage_cres": ("painting", "Atomic Age painting"),
    "paintingpetbird_cres": ("birdpainting", "Pet bird painting"),
    "paintingcanvasbohemian_cres": ("painting", "Bohemian canvas"),
    "postermovies_cres": ("poster", "Movie poster"),
    "paintinghomesweethome_cres": ("needlepoint", "Home sweet home needlepoint"),
    "paintingneedlework_cres": ("needlepoint", "Needlework"),
}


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
                md = self.planner._obj_res("gmdc", node[:-5].lower() + "_gmdc")   # (the index is lower case; some shapes name theirs "paintingLargeComic_...")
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


def picture_box(src, model):
    """(Phase 6) For one of PAINTINGS: {"part": its picture part's place in parts(), "box": [u0, v0, u1, v1] the
    part's triangles cover in its texture (0 to 1 from the top left, each triangle taken into one tile as
    paint.uv_maps does), "turn": 0, 90, 180 or 270 (degrees clockwise a photo is turned to stand upright in it),
    "mirror": whether it's also flipped left to right}, for the page to fit a photo to. None for anything else, or
    when its meshes aren't found or cover almost nothing.

    A piece hangs on a wall behind it at -y. Its picture faces the side (+y, or +x or -x for a sign standing out from
    the wall) whose triangles cover the most; a canvas's back and edges are mapped too, Gearhead's back the other way
    up, so only that side's triangles are read. From them comes which way u and v run across the picture, and from
    that which way in the texture is up and which is the viewer's right: a texture laid on sideways (Atomic Age kids)
    gets a turn, one laid on back to front (Sunset) a mirror, and a sheared one (Sophisticated Metro) still its
    right way up."""
    got = PAINTINGS.get(str(model).lower())
    if not got or not hasattr(src, "pieces"):
        return None
    subs = [p["subset"] for p in parts(src, model)]
    if got[0] not in subs:
        return None
    k, us, vs = subs.index(got[0]), [], []
    sides = {}   # (+y, +x or -x: [area, ways u runs, ways v runs], the ways summed by size)
    for pos, uv, tris, at in src.pieces(model[:-len("_cres")], subs):
        if at != k:
            continue
        for tri in tris:
            if max(tri) >= len(uv) or max(tri) >= len(pos):
                continue
            tu, tv = [uv[j][0] for j in tri], [uv[j][1] for j in tri]
            fu, fv = math.floor(sum(tu) / 3), math.floor(sum(tv) / 3)
            us += [u - fu for u in tu]
            vs += [v - fv for v in tv]
            a, b, c = (pos[j] for j in tri)
            e1, e2 = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            ax = max(range(3), key=lambda i: abs(n[i]))
            side = ("x", 1 if n[0] > 0 else -1) if ax == 0 else ("y", 1) if ax == 1 and n[1] > 0 else None
            du1, dv1, du2, dv2 = tu[1] - tu[0], tv[1] - tv[0], tu[2] - tu[0], tv[2] - tv[0]
            det = du1 * dv2 - du2 * dv1
            if side is None or abs(det) < 1e-12:
                continue
            w = 1.0 if det > 0 else -1.0   # (dP/du and dP/dv times |det|)
            got_s = sides.setdefault(side, [0.0, [0.0] * 3, [0.0] * 3])
            got_s[0] += math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
            for i in range(3):
                got_s[1][i] += (e1[i] * dv2 - e2[i] * dv1) * w
                got_s[2][i] += (e2[i] * du1 - e1[i] * du2) * w
    if not us:
        return None
    box = [max(0.0, min(us)), max(0.0, min(vs)), min(1.0, max(us)), min(1.0, max(vs))]
    if box[2] - box[0] < 0.05 or box[3] - box[1] < 0.05:
        return None
    turn, mirror = 0, False
    if sides:
        side = max(sides, key=lambda q: sides[q][0])
        _, tan, bit = sides[side]
        right = (-1.0, 0.0, 0.0) if side[0] == "y" else (0.0, float(side[1]), 0.0)   # (the viewer's right: looking at it, up +z)
        a11, a12 = sum(tan[i] * right[i] for i in range(3)), sum(bit[i] * right[i] for i in range(3))
        a21, a22 = tan[2], bit[2]
        det = a11 * a22 - a12 * a21
        if abs(det) > 1e-12:
            up = (-a12 / det, a11 / det)       # (the texture's way that is up on the piece, in u and v)
            rt = (a22 / det, -a21 / det)       # (and the viewer's right)
            if abs(up[1]) >= abs(up[0]):
                turn = 0 if up[1] < 0 else 180
            else:
                turn = 90 if up[0] > 0 else 270
            ahead = {0: (1, 0), 180: (-1, 0), 90: (0, 1), 270: (0, -1)}[turn]   # (where the turned photo's right lies)
            mirror = rt[0] * ahead[0] + rt[1] * ahead[1] < 0
    return {"part": k, "box": [round(x, 4) for x in box], "turn": turn, "mirror": mirror}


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


def make(src, model, target, label, starts=None, small=False, moving=None):
    """The resources of a new colour for the game's piece `model` ("sofaclub_cres"): target a colour or a recipe with
    one entry per part (plan's order; "keep" leaves a part as it is), named after `label`. {"resources", "parts",
    "name", "objects"}; FurnitureError if it can't be made. moving (8.47): {"part", "across", "down", "fps", "pixels"}
    (movingpicture.checked's, and which part), a video's frames on one of PAINTINGS."""
    ps, froms = _plan(src, model, starts)
    try:
        recipes = paint.recipe_from(target, len(ps))
    except paint.PaintError as e:
        raise FurnitureError(str(e)) from None
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
    froms_key = "%06x" % (zlib.crc32("|".join(f[0] for f in froms).encode()) & 0xFFFFFF)
    base = "s2t_%s_%s_%s%s%s" % (recolour.slug(label), recolour.slug(model[:-len("_cres")]), tag, froms_key, "_s" if small else "")
    if moving is not None:
        if model not in PAINTINGS or not 0 <= moving["part"] < len(ps) or recipes[moving["part"]] == "keep":
            raise FurnitureError("only a painting's picture can be a video")
        base += "_v%08x" % zlib.crc32(b"%d %d %.2f" % (moving["across"], moving["down"], moving["fps"]) + moving["pixels"])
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
        plays = moving is not None and k == moving["part"]
        if plays:
            from studio import movingpicture
            px = movingpicture.sheet(tw, th, px, moving)
            tw = th = movingpicture.SIDE
        levels = recolour.mip_levels(tw, th, px if plays else recolour.painted(tw, th, px, recipe, maps.get(k)))
        if small or plays:
            fmt, levels = paint.dxt_levels(tw, th, levels)
            res.append(w.texture(tname, tw, th, fmt, levels))
        else:
            res.append(w.texture(tname, tw, th, 1, levels))
        props = [(key, w.PREFIX + tname if key.startswith("stdMatBase") and key.endswith("TextureName") and v.lower() == tex else v)
                 for key, v in mat["props"].items()]
        if plays:
            props = movingpicture.moving_props(props, moving)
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
