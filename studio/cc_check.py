"""The checker for custom content the tracker makes (Studio 0.66). Read only: it never changes a file.

Every package Studio makes is checked here twice: in memory before it's written, and again from the disk once it's
there (dbpf_write.save). It only passes what it can read to the last byte:
- the header and the index: exactly the layout dbpf_write writes (version 1.1, index type 2, no holes, no gaps,
  no overlaps, every size inside the file);
- every resource read by a strict reader that must end exactly at the resource's last byte; a kind the checker
  can't read that way is refused, never waved through;
- every name, group and instance agreeing with each other (the "##0x1c050000!" prefix, CRC-24 and CRC-32 of the
  name, as ccscan.name_key works them out);
- every link resolving: in the package itself, in the game or in Downloads;
- nothing the game or Downloads already has: no default replacements, no clashes, no group the game uses;
- textures (formats, power-of-two sizes, every level's exact size), meshes (indices in range, bones that exist,
  weights that add up, triangle limits) and animations (every count, string, key and value in the ranges the
  game's own writer uses, since its loader checks nothing).

check(raw, world) gives a Report; a problem is a plain sentence. Nothing in here may raise on a bad file: the fuzz
tests feed it thousands of broken ones.
"""
import copy
import math
import os
import re
import struct
import xml.etree.ElementTree as ElementTree
import zlib

import ccscan
import dbpf
import safefile
from studio.plaintext import GAME_LETTERS
from winwords import why

GROUP = 0x1C050000            # the group Body Shop and SimPE give custom content; the game's own files never use it
PREFIX = "##0x1c050000!"      # the same group as a name prefix, which the game reads when one resource names another

T = {"TXTR": 0x1C4A276C, "TXMT": 0x49596978, "GMDC": 0xAC4F8687, "SHPE": 0xFC6EB1F7, "ANIM": 0xFB00791E,
     "GZPS": 0xEBCF3E27, "MMAT": 0x4C697E5A, "BINX": 0x0C560F39, "3IDR": 0xAC506764, "STR#": 0x53545223,
     "CTSS": 0x43545353, "GMND": 0x7BA3838C, "CRES": 0xE519C933, "LIFO": 0xED534136, "DIR": 0xE86B1EEF,
     "OBJD": 0x4F424A44, "FACE": 0x8C93E35C, "COLL": 0x6C4F359D, "XTOL": 0x2C1FD8A1, "IMG": 0x856DDBAC,
     "XMOL": 0x0C1FE246, "SKIN": 0x4C158081, "COVER": 0xCCA8E925, "ROOF": 0xACA8EA06, "GROUND": 0x4DCADB7E, "FENCE": 0x2CB230B8}
NAMES = {v: k for k, v in T.items()}
WHAT = {T["TXTR"]: "texture", T["TXMT"]: "material", T["GMDC"]: "mesh", T["SHPE"]: "shape", T["ANIM"]: "animation",
        T["GZPS"]: "Create-a-Sim part", T["MMAT"]: "object recolour", T["BINX"]: "catalogue entry",
        T["3IDR"]: "list of parts", T["STR#"]: "text list", T["CTSS"]: "catalogue text", T["GMND"]: "mesh node",
        T["CRES"]: "model", T["LIFO"]: "large texture", T["FACE"]: "face template", T["COLL"]: "catalogue collection",
        T["XTOL"]: "make-up", T["IMG"]: "picture", T["XMOL"]: "glasses or jewellery", T["SKIN"]: "skin tone",
        T["COVER"]: "wall or floor entry", T["ROOF"]: "roof covering", T["GROUND"]: "ground paint", T["FENCE"]: "fence"}
RCOL_TYPES = {T["TXTR"]: ("cImageData", "_txtr"), T["TXMT"]: ("cMaterialDefinition", "_txmt"),
              T["GMDC"]: ("cGeometryDataContainer", "_gmdc"), T["SHPE"]: ("cShape", "_shpe"),
              T["ANIM"]: ("cAnimResourceConst", "_anim"), T["GMND"]: ("cGeometryNode", "_gmnd"),
              T["CRES"]: ("cResourceNode", "_cres")}
MADE = set(RCOL_TYPES) | {T["GZPS"], T["MMAT"], T["BINX"], T["3IDR"], T["STR#"], T["CTSS"], T["FACE"], T["XTOL"], T["XMOL"],
                          T["SKIN"], T["IMG"], T["COVER"], T["ROOF"], T["GROUND"], T["FENCE"]}
NOT_YET = {T["LIFO"]}   # (mesh nodes and models are made only in the one layout the game's face templates use)
# kinds the checker reads strictly but MadeFolder.save still refuses, until their in-game test (plan 0.73, gate b)
# (make-up, XTOL, passed its game test in the Legacy copy's Create-a-Sim on 12 Dec 2026 and is made since)
# (Phase 4b: glasses and jewellery, XMOL, passed theirs on 16 Dec 2026: listed in Create-a-Sim and worn right)
# (Phase 4b group 3: skin tones, SKIN, wait for theirs: listed in Create-a-Sim at every age, a baby inheriting one)
# (Phase 6: walls and floors, COVER, wait for theirs: listed in Build mode, priced, drawn, picture made, Legacy copy)
AWAITING_GAME_TEST = {T["FACE"]}
#   (OBJD out in 8.23: made tables passed the 19 Dec night sitting; made decor
#   followed in 8.24 by its own switch, studio_server.DECOR_IN_GAME. SKIN out in 8.11: made skin tones passed the 17-18 Dec sittings; COVER out in 8.04: walls and floors
#   passed Phase 6's Sitting 1; XMOL out in 8.06: glasses and jewellery passed Sitting A and the short sitting;
#   GMND and CRES out in 8.07: made hairstyles passed Sitting B. Face templates stay held by FACE, which each has)
WAITING_WHAT = {T["XMOL"]: "a colour of glasses or jewellery", T["SKIN"]: "a skin tone", T["COVER"]: "a wall or floor",
                T["ROOF"]: "a roof covering", T["GROUND"]: "a ground paint", T["FENCE"]: "a fence",
                T["OBJD"]: "a made table or decor"}   # (Phase 6 stage 5: a copy of one of the game's tables, studio/measured.py)   # (what the refusal calls a kind, for a kind held back like make-up was; otherwise face templates' pieces)
# overlay kinds (MAKEUP_KINDS' "what", to the refusal's reason) the checker reads strictly but MadeFolder.save still
# refuses (eye colours, genes passed on to children, were held here until their game test and the owner's yes to
# rule C, both on 12 Dec 2026)
AWAITING_OVERLAYS = {}   # (8.47: pet coats came out after the 22 Dec 2026 sitting)
BEHAVIOUR = set(ccscan.BEHAVIOUR) - {T["STR#"]}
WATCHED = MADE | NOT_YET | {T["OBJD"], T["DIR"], T["COLL"], T["IMG"]}   # kinds whose keys a World keeps (0.77: the game's
# catalogue collections, which a catalogue entry names but the tracker never makes; stage 2: the game's catalogue
# pictures, which a make-up's catalogue entry names as its icon)
BINX_KEYS = {"binidx", "creatorid", "iconidx", "objectidx", "sortindex", "stringindex", "stringsetidx"}
# (stage 1) every one of the game's 9,494 object recolours (MMAT) has exactly these values, flags 0, no creator and
# type "modelMaterial" (measured on the Legacy copy, 12 Dec 2026)
MMAT_KEYS = {"creator", "defaultMaterial", "family", "flags", "materialStateFlags", "modelName", "name", "objectGUID",
             "objectStateIndex", "subsetName", "type"}
MMAT_TEXT = ("creator", "family", "modelName", "name", "subsetName", "type")
MMAT_NUMBERS = ("flags", "materialStateFlags", "objectGUID", "objectStateIndex")
NO_ONE = "00000000-0000-0000-0000-000000000000"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

# Limits for what the tracker makes (the game's own items stay well inside them)
from pkgwrite import MAX_PACKAGE, MAX_RESOURCES, MAX_RESOURCE  # noqa: E402  (phase 4c: one place for them)
MAX_LINKS = 64
MAX_TEXT = 1024               # characters in one name or value
MAX_TEXTURE = 1024            # pixels a side: 2048 is the usual cause of pink flashing (ccscan.BIG_TEXTURE)
TEXTURE_FORMATS = {1: ("32-bit", 4), 2: ("24-bit", 3), 3: ("8-bit alpha", 1), 4: ("DXT1", 8), 5: ("DXT3", 16), 8: ("DXT5", 16)}   # (3: the game's ground shadows, and a made decor's own, 17 Dec)
MAX_TRIANGLES = 20000         # a whole mesh: ccscan flags 20,000 or more as very detailed
MAX_VERTICES = 32767          # 16-bit corner numbers, which SimPE reads as signed
MAX_BONES = 255               # bones one mesh group may use
MAX_KEYS = 65535
ANIM_LIMITS = {0: 255.0, 1: 31.0, 3: 7.0}   # largest value each fixed-point kind holds (the game's own encoders clamp)
TIMED_LIMITS = {0: 511.0, 1: 31.0, 3: 7.0}  # the same for timed keys (9.7, 5.11 and 3.13 fixed point)
IK_AND_EVENTS = False   # the tracker writes neither; only the research run over the game's own files reads them
MAX_PROPS = 400
# The game's own animations are data version 6; its writer (FUN_00e13490) writes 7, and its loader takes both
# (it remaps 6's flag bits 12-23). Which the tracker writes is settled by the in-game gate (plan 0.67).
ANIM_VERSIONS = (6, 7)


class Bad(ValueError):
    """Why a file can't be passed, as a plain sentence."""


class Report:
    def __init__(self):
        self.problems = []        # plain sentences; empty means the package passed
        self.resources = []       # {"type", "group", "instance", "instance2", "name", "kind"}
        self.needs_downloads = [] # links that only Downloads can give (the item breaks if that file goes)
        # (Phase 5, P6) links to the game's own resources that a Downloads file replaces (a default replacement), as
        # (type, group, instance, file): only said to the player, never a reason to refuse
        self.replaced = []

    @property
    def ok(self):
        return not self.problems

    def refuse(self, why):
        if why not in self.problems:
            self.problems.append(why)

    def __repr__(self):
        return "Report(ok)" if self.ok else "Report(%s)" % "; ".join(self.problems)


# ---------------------------------------------------------------- what's installed

def _k4(t, g, i, i2):
    return (t << 96) | (g << 64) | (i << 32) | i2


def _k2(t, i):
    return (t << 32) | i


def _read_package(path, on_entry, failed, guids, covers, more=None):
    """One package for a World: on_entry(type, group, instance, second instance) for each part, objects' GUIDs into guids
    and catalogue entries' into covers, and more(type, instance, size, whole) for what else is wanted (whole() reads the
    part). True when it was read; one that can't be opened goes in failed, a damaged one is only left out."""
    import face3d
    try:
        entries = face3d._package_index(path)
        if not entries:
            return False
        with safefile.open_shared(path) as f:
            total = os.fstat(f.fileno()).st_size
            for t, g, i, i2, off, size, comp in entries:
                on_entry(t, g, i, i2)

                def whole(off=off, size=size, comp=comp):
                    return face3d._read_from(f, off, size, comp, None, total)
                try:
                    if t == T["OBJD"] and size >= 0x60:
                        d = face3d._read_from(f, off, size, comp, 0x80, total)
                        guids.add(struct.unpack_from("<I", d, 0x5C)[0])
                    elif t in (T["COVER"], T["ROOF"], T["GROUND"], T["FENCE"]) and size <= 1 << 16:
                        # (Phase 6: catalogue entries' GUIDs, so a made wall or floor takes a GUID no one has)
                        g_ = covering_guid(whole())
                        if g_ is not None:
                            covers.add(g_)
                    elif more:
                        more(t, i, size, whole)
                except (ValueError, struct.error, Bad):
                    pass
        return True
    except OSError:
        failed.append(path)
        return False


class World:
    """What the checker compares against: the resource keys the game and Downloads have (for the kinds the tracker
    makes and the kinds those link to), every group the game uses, object GUIDs, and skeletons' bone names. Built
    once from the files (from_install) or by hand in tests. `game` and `downloads` are None when they weren't read:
    the checker then refuses, as a clash could no longer be ruled out. Keys are kept as packed numbers (about
    750,000 for the whole game)."""

    def __init__(self, game=None, game_groups=(), downloads=None, object_guids=(), skeletons=None, premade_parts=(),
                 object_materials=(), material_families=(), covering_guids=()):
        self.game_read = game is not None
        self._added = [0]   # (in a list, so it's one count with for_one_check's)
        # (0.73b) SHA-256 of each game premade's face mesh nodes, model and shape as a saved Sim carries them
        # (premade_part): a saved Sim's pieces of those kinds must be one of these exactly
        self.premade_parts = set(premade_parts)
        # (656) for a photo Sim's glasses and jewellery (studio/worn.py): the game's own items it may wear, as read from
        # the game's files for that Sim, and the models its premades' own have
        self.worn, self.worn_models = [], set()
        self.wrote = []   # (audit of 8.47, item 34) (path, size, time) of each package MadeFolder.save put in Downloads since
        self.downloads_read = downloads is not None
        # (Part 9) files from_install found but couldn't open (OSError: online-only in OneDrive, held by another
        # program, a folder it couldn't list): a clash with them can't be ruled out, so the checker refuses
        self.game_unreadable, self.downloads_unreadable = [], []
        self._game, self._game_ti, groups = set(), set(), set()
        for k in game or ():
            t, g, i, i2 = tuple(k) + (0,) * (4 - len(k))
            self._game.add(_k4(t, g, i, i2))
            self._game_ti.add(_k2(t, i))
            groups.add(g)
        self.game_groups = set(game_groups) | groups
        self._dl, self._dl_ti = {}, {}
        for k, f in (downloads or {}).items():
            self.add_download(k, f)
        self.object_guids = set(object_guids)
        # (Phase 6) the GUIDs of every wall, floor and other catalogue entry (0xCCA8E925) in the game and Downloads: a
        # made covering's GUID must be none of these, nor an object's (r11 Q1, the owner's rule for new GUIDs)
        self.covering_guids = set(covering_guids)
        # (stage 1) the parts of objects the game itself recolours, each (object GUID, model name, subset name,
        # object state, state flags) in lower case, and the colour families its recolours use (from its MMATs)
        self.object_materials = set(object_materials)
        self.material_families = set(material_families)
        self.skeletons = dict(skeletons or {})        # skeleton tag ("auskel") -> set of bone names
        # (Phase 4b group 4) copied_digest of the game's own models and mesh nodes a made hairstyle was copied from:
        # a model or mesh node in another layout than the face templates' must be one of these exactly
        self.copied = set()
        self.made_objects = None   # (Phase 6 stage 5: allow_objects)
        self.made_fences = None    # (8.47: coverings.GameSource, the game's own fences to check a made one against: cc_outdoors.check_fence)

    @property
    def added(self):
        return self._added[0]

    def for_one_check(self):
        """This world for one check or save, from the one kept for later: what's in the game and Downloads is shared (what
        a save adds there too), but not what this check allows on top (add_copied, allow_objects, made_fences, add_worn), which
        would make every later one looser."""
        w = copy.copy(self)
        w.copied, w.worn, w.made_objects, w.made_fences = set(), [], None, None
        return w

    def allow_objects(self, objects, scene):
        """(Phase 6 stage 5) Let a made table through: the base game's objects package parts and its 3D files by name
        (studio/measured.py's `objects` and `scene`), which the check compares its copied files with. Without this,
        any package with an object in it is refused as game behaviour."""
        self.made_objects = (objects, scene)

    def add_copied(self, datas):
        """(Phase 4b group 4) Note the game's own models and mesh nodes (their bytes, read from the game's files) that
        a made package may hold copies of, renamed."""
        for d in datas:
            self.copied.add(copied_digest(d))

    def add_worn(self, notes):
        """(656) The game's glasses and jewellery the next saved Sim wears (worn.note of each, read from the game's files)."""
        self.worn = list(notes)

    def add_premades(self, path):
        """(0.73b) Note the face mesh nodes, models and shapes of the premade Sims in a catalogue bins package (the
        game's own globalcatbin.bundle.package in Catalog, Bins), as a saved Sim made from one carries them."""
        try:
            pkg = dbpf.Package(path)
            groups = {e[1] for e in pkg.entries if e[0] == SAVED["AGED"] and e[2] == 1}
            for e in pkg.entries:
                if e[1] in groups and e[0] in PREMADE_KINDS:
                    d = pkg.data(e)
                    self.premade_parts.add(premade_part(d, e[1]))
                    if e[0] == T["CRES"] and re.search(rb"!age[1-4]_1_cres", d[:1200]):
                        from studio import worn
                        self.worn_models.add(worn.bare_model(d))
        except (OSError, ValueError, struct.error):
            pass

    def add_download(self, k, file):
        """Note a resource in Downloads (from_install, and each package the tracker saves there)."""
        t, g, i, i2 = tuple(k) + (0,) * (4 - len(k))
        self.downloads_read = True
        self._added[0] += 1   # (Part 9: a world kept for later knows it was added to since)
        self._dl.setdefault(_k4(t, g, i, i2), file)
        self._dl_ti.setdefault(_k2(t, i), file)

    def add_files(self, paths, downloads_folder):
        """(audit of 8.47, item 34) Packages added to Downloads since this world was made, read as from_install reads them,
        their GUIDs too. False when one couldn't be opened (the world must then be made again)."""
        for path in paths:
            rel, failed = os.path.relpath(path, downloads_folder), []
            _read_package(path, lambda t, g, i, i2: self.add_download((t, g, i, i2), rel), failed, self.object_guids, self.covering_guids)
            if failed:
                return False
        return True

    def has(self, t, g, i, i2=0):
        """Where a linked resource is: "game", a Downloads file name, or None. A link without a group (g None, from
        a name without a prefix) matches any group and second instance, as the game matches such a name; one with
        a group must match all four numbers."""
        if g is None:
            return "game" if _k2(t, i) in self._game_ti else self._dl_ti.get(_k2(t, i))
        k = _k4(t, g, i, i2 or 0)
        return "game" if k in self._game else self._dl.get(k)

    def group_in_downloads(self, g):
        """(Phase 6 stage 5) Whether any file in Downloads uses group g (a made object's group must be its own)."""
        return any((k >> 64) & 0xFFFFFFFF == g for k in self._dl)

    def replaced(self, t, g, i, i2=0):
        """(Phase 5, P6) The Downloads file holding one of the game's own resources too (a default replacement: the
        game reads Downloads after its own files, so that copy is the one drawn), or None. Matched as has() matches."""
        if g is None:
            k = _k2(t, i)
            return self._dl_ti.get(k) if k in self._game_ti else None
        k = _k4(t, g, i, i2 or 0)
        return self._dl.get(k) if k in self._game else None

    def clash(self, t, i):
        """Where a resource with this type and instance already is, in any group and whatever its second instance
        ("game", a Downloads file name, or None): the game ignores the group when one resource names another."""
        if _k2(t, i) in self._game_ti:
            return "game"
        return self._dl_ti.get(_k2(t, i))

    @classmethod
    def from_install(cls, game_packages, downloads_folder=None, skeleton_tags=("auskel", "tuskel", "cuskel", "puskel")):
        """The world from the installed game's packages (a list of paths) and a Downloads folder: their indexes,
        the object GUIDs of every object (OBJD) in both, and the skeletons the animations name. With no readable
        game package, or no Downloads folder, that part stays unread and the checker refuses. (Part 9) So does it
        when any one package, or a folder of Downloads, can't be opened: a clash with it couldn't be seen. A package
        that opens but is damaged is left out, as the game's own loader leaves it out."""
        import face3d
        skel_keys = {ccscan.name_key(s + "_cres", T["CRES"])[1]: s for s in skeleton_tags}
        game, groups, guids, skel_res, mats, fams, covers = set(), set(), set(), {}, set(), set(), set()
        # (a saved Sim's description and baked face aren't in WATCHED: their group, 0xFFFFFFFF, is each saved Sim
        # file's own, and the game never looks for them by number outside that file, so no clash is possible)

        def read(path, on_entry, failed):
            def more(t, i, size, whole):
                if t == T["MMAT"] and on_entry is in_game and size <= 1 << 16:
                    # (stage 1: the game's own recolours, so one the tracker makes matches a part it colours)
                    m = mmat_entry(read_cpf(whole(), WHAT[T["MMAT"]]))
                    if m:
                        mats.add(m[0])
                        fams.add(m[1])
                elif t == T["CRES"] and i in skel_keys and skel_keys[i] not in skel_res:
                    skel_res[skel_keys[i]] = whole()
            return _read_package(path, on_entry, failed, guids, covers, more)

        def in_game(t, g, i, i2):
            groups.add(g)
            if t in WATCHED:
                game.add((t, g, i, i2))
        read_any, game_failed = False, []
        for path in game_packages:
            read_any = read(path, in_game, game_failed) or read_any
        skeletons = {}
        for tag, d in skel_res.items():
            try:
                skeletons[tag] = set(face3d.read_skeleton(d))
            except ValueError:
                pass
        wld = cls(game if read_any else None, groups, None, guids, skeletons, object_materials=mats, material_families=fams,
                  covering_guids=covers)
        wld.game_unreadable = game_failed
        for path in game_packages:
            if os.path.basename(path).lower() == "globalcatbin.bundle.package":
                wld.add_premades(path)
        if downloads_folder == "":   # (0.73b: a game with no Downloads folder: nothing there, so nothing to clash with)
            wld.downloads_read = True
        elif downloads_folder and os.path.isdir(downloads_folder):
            wld.downloads_read = True
            failed = []
            import ccfolder   # (phase 5.5: the shared reading of the folder, read again now, as this guards against clashes)
            for dp, _, files in ccfolder.reading(downloads_folder, fresh=True).walk(onerror=lambda e: failed.append(e.filename or downloads_folder)):
                for fn in files:
                    if fn.lower().endswith(".package"):
                        path = os.path.join(dp, fn)
                        rel = os.path.relpath(path, downloads_folder)
                        read(path, lambda t, g, i, i2: wld.add_download((t, g, i, i2), rel), failed)
            wld.downloads_unreadable = [os.path.relpath(f, downloads_folder) for f in failed]
            wld.object_guids |= guids
            wld.covering_guids |= covers
        return wld


# ---------------------------------------------------------------- a strict reader

class R:
    """Reads a resource front to back; anything out of range raises Bad, and end() insists on the last byte."""

    def __init__(self, d, what):
        self.d, self.o, self.what = d, 0, what

    def need(self, n):
        if n < 0 or self.o + n > len(self.d):
            raise Bad(f"The {self.what} is cut short.")

    def take(self, fmt):
        n = struct.calcsize("<" + fmt)
        self.need(n)
        v = struct.unpack_from("<" + fmt, self.d, self.o)
        self.o += n
        return v if len(v) > 1 else v[0]

    def u8(self):
        return self.take("B")

    def u16(self):
        return self.take("H")

    def u32(self):
        return self.take("I")

    def f32(self):
        v = self.take("f")
        if not math.isfinite(v):
            raise Bad(f"The {self.what} holds a number that isn't a real number.")
        return v

    def floats(self, n):
        self.need(4 * n)
        v = struct.unpack_from("<%df" % n, self.d, self.o)
        self.o += 4 * n
        if not all(math.isfinite(x) for x in v):
            raise Bad(f"The {self.what} holds a number that isn't a real number.")
        return v

    def raw(self, n):
        self.need(n)
        v = self.d[self.o:self.o + n]
        self.o += n
        return v

    def count(self, limit, what):
        n = self.u32()
        if n > limit:
            raise Bad(f"The {self.what} says it has {n:,} {what}, more than the {limit:,} allowed.")
        return n

    def s7(self, limit=MAX_TEXT):
        """A name with a 7-bits-a-byte length in front (at most two length bytes here)."""
        n = shift = 0
        for _ in range(3):
            b = self.u8()
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        else:
            raise Bad(f"The {self.what} has a name with a damaged length.")
        if n > limit:
            raise Bad(f"The {self.what} has a name {n:,} letters long.")
        return self.raw(n).decode("latin1")

    def cstr(self, limit=MAX_TEXT):
        e = self.d.find(b"\0", self.o, self.o + limit + 1)
        if e < 0:
            raise Bad(f"The {self.what} has a name that never ends.")
        s = self.d[self.o:e].decode("latin1")
        self.o = e + 1
        return s

    def expect(self, value, what):
        if value != what:
            raise Bad(f"The {self.what} isn't laid out the way the game writes it.")

    def end(self):
        if self.o != len(self.d):
            raise Bad(f"The {self.what} has {len(self.d) - self.o:,} bytes left over after its end.")


def printable(s, what, empty=False):
    if not s and not empty:
        raise Bad(f"The {what} has an empty name.")
    if any(not 32 <= ord(c) < 127 for c in s):
        raise Bad(f"The {what} has a name with characters the game may not read.")
    return s


def shown_text(s, what, empty=False):
    """A name or description the player reads in the game: plain letters, or the others its own text has (seen on the Legacy copy, 25 Dec 2026)."""
    if not s and not empty:
        raise Bad(f"The {what} has an empty name.")
    if any(not 32 <= ord(c) < 127 and c not in GAME_LETTERS for c in s):
        raise Bad(f"The {what} has a name or description with letters the game doesn't show.")
    return s


# ---------------------------------------------------------------- RCOL resources (scene graph)

def read_rcol(d, t, world=None):
    """{"links": [(type, group, instance, instance2)], "name", "block": {...}} of a scene-graph resource with one
    block, read to its last byte. world (Phase 4b group 4): a model or mesh node not in the face templates' layout is
    read as a renamed copy of one of the game's own (World.add_copied), or refused."""
    if t in NODE_READERS:
        try:
            return NODE_READERS[t](d)
        except Bad:
            if world is None or not world.copied or copied_digest(d) not in world.copied:
                raise
            return read_copied(d, t)
    block_name, _ = RCOL_TYPES[t]
    r = R(d, WHAT[t])
    n = r.u32()
    r.expect(n, 0xFFFF0001)                    # the versioned link list, as the game writes it
    n = r.count(MAX_LINKS, "links")
    links = []
    for _ in range(n):
        g, i, i2, lt = r.take("4I")
        links.append((lt, g, i, i2))
    nb = r.u32()
    r.expect(nb, 1)                            # one block: everything the tracker makes is a single block
    r.expect(r.u32(), t)
    r.expect(r.s7(64), block_name)
    r.expect(r.u32(), t)
    ver = r.u32()
    name = sg_resource(r)
    block = BLOCKS[t](r, ver)
    r.end()
    return {"links": links, "name": name, "version": ver, "block": block}


# ---- mesh nodes (GMND) and models (CRES), in the one layout the game's face templates use
# (CASFace.package: 682 of 685 mesh nodes and 647 of 686 models have exactly this layout, apart from names and
# links). The tracker makes nothing else of these kinds, so the reader takes the names and links out and insists
# that the bytes are exactly what the builder makes from them.

def s7_bytes(text):
    b = text.encode("latin1")
    if len(b) > MAX_TEXT:
        raise ValueError("a name is too long")
    n, out = len(b), bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out) + b


def node_bytes(name, mesh):
    """A mesh node (cGeometryNode version 12) called `name`, drawing the mesh `mesh` (group, instance, instance2)."""
    t, s = T["GMND"], s7_bytes
    out = struct.pack("<2I", 0xFFFF0001, 1) + struct.pack("<4I", mesh[0], mesh[1], mesh[2], T["GMDC"])
    out += struct.pack("<2I", 1, t) + s("cGeometryNode") + struct.pack("<2I", t, 12)
    out += s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + s(name)
    out += s("cSGResource") + struct.pack("<2I", 0, 2) + s(name)
    return out + bytes.fromhex("00010100000000")


MODEL_LIST, MODEL_REF = 0x6A836D56, 0x65245517     # cDataListExtension, cShapeRefNode
MODEL_TAIL = bytes.fromhex("0100010000000950726163746963616c000000000101000000010100000000000000000000000000000000ffffffff")


def model_bytes(name, short, shape):
    """A model (cResourceNode version 7 with an empty "thumbnailExtension" list and one cShapeRefNode, standing
    still at the origin) called `name`, its node called `short`, using the shape `shape` (group, instance,
    instance2)."""
    t, s = T["CRES"], s7_bytes
    out = struct.pack("<2I", 0xFFFF0001, 1) + struct.pack("<4I", shape[0], shape[1], shape[2], T["SHPE"])
    out += struct.pack("<4I", 3, t, MODEL_LIST, MODEL_REF)
    out += s("cResourceNode") + struct.pack("<2I", t, 7) + b"\x01"
    out += s("cSGResource") + struct.pack("<2I", 0, 2) + s(name)
    out += s("cCompositionTreeNode") + struct.pack("<2I", 0, 11)
    out += s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 1) + bytes([1, 0]) + struct.pack("<I", 1) + s(name)
    out += struct.pack("<I", 1) + bytes([1, 0]) + struct.pack("<I", 2) + b"\x00" + struct.pack("<I", 9)
    out += s("cDataListExtension") + struct.pack("<2I", MODEL_LIST, 1) + s("cExtension") + struct.pack("<2I", 0, 3)
    out += b"\x07" + s("thumbnailExtension") + struct.pack("<I", 0)
    out += s("cShapeRefNode") + struct.pack("<2I", MODEL_REF, 0x14)
    out += s("cRenderableNode") + struct.pack("<2I", 0, 5) + s("cBoundedNode") + struct.pack("<2I", 0, 5)
    out += s("cTransformNode") + struct.pack("<2I", 0x65246462, 7)
    out += s("cCompositionTreeNode") + struct.pack("<2I", 0, 11)
    out += s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + s(short) + struct.pack("<I", 0)
    out += struct.pack("<7f", 0, 0, 0, 0, 0, 0, 1) + struct.pack("<I", 0x7FFFFFFF)
    return out + MODEL_TAIL


def _after(d, marker, what):
    k = d.find(marker)
    if k < 0:
        raise Bad(f"The {what} isn't laid out the way the tracker makes it.")
    r = R(d, what)
    r.o = k + len(marker)
    return r.s7()


def read_node(d):
    what = WHAT[T["GMND"]]
    if len(d) < 24:
        raise Bad(f"The {what} is cut short.")
    g, i, i2, lt = struct.unpack_from("<4I", d, 8)
    name = _after(d, s7_bytes("cSGResource") + struct.pack("<2I", 0, 2), what)
    if d != node_bytes(name, (g, i, i2)) or lt != T["GMDC"]:
        raise Bad(f"The {what} isn't laid out the way the tracker makes it.")
    return {"links": [(lt, g, i, i2)], "name": name, "version": 12, "block": {}}


def read_model(d):
    what = WHAT[T["CRES"]]
    if len(d) < 24:
        raise Bad(f"The {what} is cut short.")
    g, i, i2, lt = struct.unpack_from("<4I", d, 8)
    name = _after(d, s7_bytes("cSGResource") + struct.pack("<2I", 0, 2), what)
    short = _after(d, s7_bytes("cTransformNode") + struct.pack("<2I", 0x65246462, 7) + s7_bytes("cCompositionTreeNode")
                   + struct.pack("<2I", 0, 11) + s7_bytes("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0), what)
    printable(short, what)
    if d != model_bytes(name, short, (g, i, i2)) or lt != T["SHPE"]:
        raise Bad(f"The {what} isn't laid out the way the tracker makes it.")
    return {"links": [(lt, g, i, i2)], "name": name, "version": 7, "block": {"short": short}}


NODE_READERS = {T["GMND"]: read_node, T["CRES"]: read_model}


# ---- (Phase 4b group 4) models and mesh nodes copied from the game's own, renamed
# A made hairstyle keeps its game hairstyle's model (the skeleton, bone adjustments and level-of-detail list) and mesh
# nodes byte for byte; only the names of the scene-graph resources inside them (each ending as the game ends them:
# "_cres", "_untagged0_shpe", "_tslocator_gmnd", "_tslocator_gmdc", maybe after "LOD15") and the link list change.
# copied_digest takes exactly those out, so a copy has the same digest as its original, and anything else changed
# doesn't.
SG_NAME_END = re.compile(rb"(?i)(lod\d+)?_(cres|untagged\d+_shpe|tslocator_gmnd|tslocator_gmdc)")


def scene_names(d):
    """[(start, end, text)]: every name of a scene-graph resource inside d, read by the length byte in front of it."""
    out = []
    for m in SG_NAME_END.finditer(d):
        e = m.end()
        for start in range(max(1, e - 127), m.start() + 1):   # (the longest whose length byte fits)
            if d[start - 1] == e - start and all(32 <= c < 127 for c in d[start:e]):
                out.append((start, e, d[start:e].decode("latin1")))
                break
    return out


def copied_digest(d):
    """SHA-256 of a model or mesh node with its link list's keys zeroed and each scene-graph name inside it cut down to
    its ending (as scene_names finds them), in lower case."""
    import hashlib
    d = bytes(d)
    if len(d) < 8 or struct.unpack_from("<I", d)[0] != 0xFFFF0001:
        return ""
    n = struct.unpack_from("<I", d, 4)[0]
    if n > MAX_LINKS or 8 + 16 * n > len(d):
        return ""
    out, at = bytearray(d[:8]) + bytes(16 * n), 8 + 16 * n
    for start, end, text in scene_names(d):
        if start - 1 < at:
            return ""
        tail = "@" + SG_NAME_END.search(text.encode("latin1")).group(0).decode("latin1").lower()
        out += d[at:start - 1] + bytes([len(tail)]) + tail.encode("latin1")
        at = end
    return hashlib.sha256(bytes(out + d[at:])).hexdigest()


def read_copied(d, t):
    """A model or mesh node copied from the game's own (the caller has checked its digest): its links, its own name
    (its cSGResource's) and the other scene-graph names it gives, as "names"."""
    what = WHAT[t]
    n = struct.unpack_from("<I", d, 4)[0]
    links = []
    for k in range(n):
        g, i, i2, lt = struct.unpack_from("<4I", d, 8 + 16 * k)
        links.append((lt, g, i, i2))
    name = _after(d, s7_bytes("cSGResource") + struct.pack("<2I", 0, 2), what)
    names = list(dict.fromkeys(x[2] for x in scene_names(d) if x[2] != name))
    return {"links": links, "name": name, "version": 0, "block": {"names": names}}


# ---- face templates (property sets of type 0x8C93E35C, as Catalog\Skins\Skins.package holds 214 of them)
FACE_FIELDS = {"type", "name", "age", "gender", "family", "flags", "genetic", "shapekeyidx", "species", "creator"}
FACE_AGES = {1, 2, 4, 8, 16}           # toddler, child, teen, adult, elder (babies have only the alien's)
FACE_GENDERS = {1, 2, 255}             # female, male, both (the game's toddler templates)
GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def check_binx(props, raw, entries, g, i, mine):
    """(0.77) A catalogue entry, as the game's own for its Create-a-Sim parts (globalcatbin): exactly its seven
    values, and its list of parts (the same ID) naming one of this package's own Create-a-Sim parts at objectidx, a
    text list at stringsetidx, a catalogue collection at binidx and nothing (or a texture) at iconidx."""
    if set(props) != BINX_KEYS:
        raise Bad("A catalogue entry hasn't the values the game's own have.")
    if any(not isinstance(props[k], int) or isinstance(props[k], bool) for k in BINX_KEYS - {"creatorid"}):
        raise Bad("A catalogue entry has a value that isn't a number.")
    idr = [e for e in entries if e[:3] == (T["3IDR"], g, i)]
    if not idr:
        raise Bad("A catalogue entry has no list of parts with the same ID.")
    refs = read_idr(raw[idr[0][4]:idr[0][4] + idr[0][5]])
    # (stage 2) a make-up's entry names it at objectidx and the game's own picture of it at iconidx, as the game's do
    obj = refs[props["objectidx"]][0] if refs and 0 <= props["objectidx"] < len(refs) else None
    want = {"objectidx": (T["GZPS"], T["XTOL"], T["XMOL"], T["SKIN"]), "stringsetidx": (T["STR#"],), "binidx": (T["COLL"],),
            "iconidx": (0, T["TXTR"]) + ((T["IMG"],) if obj in (T["XTOL"], T["XMOL"], T["SKIN"]) else ())}
    for k, kinds in want.items():
        n = props[k]
        if not 0 <= n < len(refs) or refs[n][0] not in kinds:
            raise Bad("A catalogue entry's list of parts doesn't hold what its values say.")
    if tuple(refs[props["objectidx"]]) not in mine:
        raise Bad("A catalogue entry is for a Create-a-Sim part or make-up that isn't in the package.")
    if refs[props["objectidx"]][0] == T["XTOL"] and tuple(refs[props["binidx"]][1:3]) == HIDDEN_COLLECTION:
        raise Bad("A catalogue entry puts the make-up in the game's list of things Create-a-Sim hides.")
    # (Phase 4b group 3) a skin tone's is Body Shop's: in the built-in skin tones collection, with its own picture
    if (obj == T["SKIN"]) != (tuple(refs[props["binidx"]]) == SKIN_BIN):
        raise Bad("A catalogue entry for a skin tone isn't in the skin tones' collection, or another is.")
    if obj == T["SKIN"] and (refs[props["iconidx"]][0] != T["IMG"] or tuple(refs[props["iconidx"]]) not in mine):
        raise Bad("A skin tone's catalogue entry hasn't its own picture.")
    if refs[props["iconidx"]][0] == T["IMG"] and tuple(refs[props["iconidx"]]) in mine and obj != T["SKIN"]:
        raise Bad("Only a skin tone's catalogue entry brings its own picture.")


SKIN_BIN = (0x6C4F359D, 0x0FFEFEFE, 0x0FFE0008, 0)   # (the built-in skin tones collection Body Shop files a tone in: no file)
# (Sitting B, research r22: a tone record with no creator reads as one of the game's own tones (its product number stays
# 0xFFFF), and Create-a-Sim's custom skins list leaves those out. Body Shop's records carry product 0, version 6 and the
# maker's creator ID; the tracker's tones carry the same with this ID of its own, made up once, never a real creator's)
TRACKER_CREATOR = "47637589-4806-4c6a-bbdf-2c6b1c5259a5"
SKIN_FIELDS_MADE = {"age": 63, "creator": TRACKER_CREATOR, "flags": 0, "gender": 3, "preview": "", "product": 0,
                    "species": 1, "type": "skintone", "version": 6}
SKIN_FACE_AGES = {1, 2, 4, 8, 16, 32}   # (toddler, child, teen, adult, elder, baby)
GAME_TONE = re.compile(r"0000000[0-9a-f]-0000-0000-0000-000000000000")
ICON_SIDE = 64


def check_skintone(props, raw, entries, parsed):
    """(Phase 4b group 3) A skin tone record, in Body Shop's form (r22): exactly its twelve values, a
    family of its own, a genetic value of 0 (not genetic) or on the game's scale (0.1 to 0.9), and in the package a
    skin part of that tone with a face for every age. Returns the family."""
    if set(props) != set(SKIN_FIELDS_MADE) | {"family", "genetic", "name"}:
        raise Bad("A skin tone hasn't the values the game's own have.")
    if any(props[k] != v or type(props[k]) is not type(v) for k, v in SKIN_FIELDS_MADE.items()):
        raise Bad("A skin tone has values the game's own don't have.")
    fam = props["family"]
    if not isinstance(fam, str) or not UUID.fullmatch(fam) or fam == NO_ONE or GAME_TONE.fullmatch(fam):
        raise Bad("A skin tone's family isn't one of its own.")
    g = props["genetic"]
    if not isinstance(g, float) or not (g == 0.0 or 0.1 - 1e-6 <= g <= 0.9 + 1e-6):
        raise Bad("A skin tone's genetic value isn't one the game uses.")
    printable(props["name"], "skin tone")
    if not props["name"].strip() or len(props["name"]) > 64:
        raise Bad("A skin tone hasn't a name Create-a-Sim can show.")
    faces = set()
    for t, g2, i, i2, off, size in entries:
        if t == T["GZPS"]:
            p = read_cpf(raw[off:off + size], WHAT[t])
            if p.get("type") == "skin" and p.get("skintone") == fam and p.get("outfit") == 2:
                faces.add(p.get("age"))
    if not SKIN_FACE_AGES <= faces:
        raise Bad("A skin tone hasn't a face for every age, so Sims of some ages would have none.")
    return fam


def check_skin_part(props, tones):
    """(Phase 4b group 3) A Create-a-Sim part in a package that holds a skin tone (the game's clothes and hair are of
    type "skin" too, so it's the package that says): one of that tone's, not genetic itself (the record is), a Sim's
    and one of the kinds a tone has (bald head, face, top, body or bottom)."""
    if props.get("type") != "skin" or props.get("skintone") not in tones:
        raise Bad("A skin part isn't for a skin tone in the package.")
    if props.get("genetic") != 0.0 or props.get("species") != 1 or props.get("outfit") not in (1, 2, 4, 8, 16):
        raise Bad("A skin part has values the game's own don't have.")


def check_icon(d):
    """(Phase 4b group 3) A skin tone's picture: a 64 x 64 8-bit RGB PNG, every chunk whole, its pixels all there."""
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise Bad("A picture in the package isn't a PNG.")
    o, data, head = 8, b"", None
    while o < len(d):
        if o + 12 > len(d):
            raise Bad("A picture in the package is cut short.")
        n, kind = struct.unpack_from(">I4s", d, o)
        body = d[o + 8:o + 8 + n]
        if len(body) != n or o + 12 + n > len(d) or struct.unpack_from(">I", d, o + 8 + n)[0] != zlib.crc32(kind + body) & 0xFFFFFFFF:
            raise Bad("A picture in the package is damaged.")
        o += 12 + n
        if head is None and kind != b"IHDR":
            raise Bad("A picture in the package isn't a PNG the tracker makes.")
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body) if n == 13 else None
            if head != (ICON_SIDE, ICON_SIDE, 8, 2, 0, 0, 0):
                raise Bad("A picture in the package isn't a PNG the tracker makes.")
        elif kind == b"IDAT":
            data += body
        elif kind == b"IEND":
            break
        else:
            raise Bad("A picture in the package isn't a PNG the tracker makes.")
    try:
        px = zlib.decompressobj().decompress(data, (ICON_SIDE * 3 + 1) * ICON_SIDE + 1)
    except zlib.error:
        raise Bad("A picture in the package is damaged.") from None
    if o != len(d) or len(px) != (ICON_SIDE * 3 + 1) * ICON_SIDE or any(px[r * (ICON_SIDE * 3 + 1)] != 0 for r in range(ICON_SIDE)):
        raise Bad("A picture in the package isn't a PNG the tracker makes.")


HIDDEN_COLLECTION = (0x7F9F46ED, 0x6DC12DAB)   # (the game's collection of things Create-a-Sim hides: its text list
#   starts "hidden in cas"; the alien eyes' entry is in it, so a made eye colour that borrowed it wasn't listed)


def check_face(props):
    """A face template's fields, exactly as the game's own have them: shown in Create-a-Sim (flags 0), for Sims
    (species 1), one shape (shapekeyidx 0), no creator."""
    what = WHAT[T["FACE"]]
    if set(props) != FACE_FIELDS:
        raise Bad(f"The {what} doesn't have the fields the game's own have.")
    p = props
    kinds = {"type": str, "name": str, "family": str, "creator": str, "genetic": float,
             "age": int, "gender": int, "flags": int, "shapekeyidx": int, "species": int}
    if any(type(p[k]) is not kind for k, kind in kinds.items()):   # (exactly: a yes/no isn't a number here)
        raise Bad(f"The {what} holds a value of a kind the game's own don't use.")
    if p["type"] != "facearchetype":
        raise Bad(f"The {what} isn't marked as one.")
    printable(p["name"], what)
    if not p["name"].lower().startswith("s2t_"):
        raise Bad(f"The {what} “{p['name']}” isn't named the way the tracker names things.")
    if p["age"] not in FACE_AGES or p["gender"] not in FACE_GENDERS or isinstance(p["age"], bool) or isinstance(p["gender"], bool):
        raise Bad(f"The {what} is for an age or sex the game's templates don't use.")
    if not isinstance(p["family"], str) or not GUID.fullmatch(p["family"]):
        raise Bad(f"The {what} has no family ID.")
    if (p["flags"], p["shapekeyidx"], p["species"]) != (0, 0, 1) or p["genetic"] != 0.0 \
            or p["creator"] != "00000000-0000-0000-0000-000000000000":
        raise Bad(f"The {what} has settings the tracker doesn't make.")


ZERO_GUID = "00000000-0000-0000-0000-000000000000"
HAIR_GUIDS = {"%08x-0000-0000-0000-000000000000" % n for n in range(1, 6)}   # (black, brown, blond, red, grey)
XTOL_FIELDS = {"age", "bin", "category", "creator", "family", "flags", "gender", "genetic", "hairtone", "layer",
               "materialkeyidx", "name", "outfit", "skintone", "species", "subtype", "type"}
# (stage 2) the make-up and facial hair the tracker makes, by (subtype, bin), with every value the game's own shown
# items of that kind use (measured on the Legacy copy's 1,476 texture overlays, 12 Dec 2026). Flags 8 is "shown"
# for make-up (12 marks the hidden ones), 0 for brows (4 hidden). Eye colours (subtype 3) are passed on to children,
# so they wait for their own rule.
MAKEUP_KINDS = {
    (2, 10): {"what": "lipstick", "layer": {0, 5, 90}, "age": {94, 222}, "gender": {3}, "category": {895, 4991},
              "flags": {8}, "hairtone": {ZERO_GUID}, "skintone": {ZERO_GUID}},
    (6, 8): {"what": "blush", "layer": {20}, "age": {222}, "gender": {3}, "category": {895}, "flags": {8},
             "hairtone": {ZERO_GUID}, "skintone": {ZERO_GUID} | {"%08x-0000-0000-0000-000000000000" % n for n in range(1, 5)}},
    (7, 7): {"what": "eyeshadow", "layer": {30}, "age": {94, 222}, "gender": {3}, "category": {895}, "flags": {8},
             "hairtone": {ZERO_GUID}, "skintone": {ZERO_GUID}},
    (7, 6): {"what": "eyeliner", "layer": {40}, "age": {222}, "gender": {3}, "category": {895}, "flags": {8},
             "hairtone": {ZERO_GUID}, "skintone": {ZERO_GUID}},
    (1, 3): {"what": "eyebrows", "layer": {80}, "age": {208, 239}, "gender": {255}, "category": {65407}, "flags": {0},
             "hairtone": HAIR_GUIDS, "skintone": {ZERO_GUID}},
    (0, 2): {"what": "facial hair", "layer": {70}, "age": {204, 208}, "gender": {2}, "category": {895}, "flags": {8},
             "hairtone": HAIR_GUIDS, "skintone": {ZERO_GUID}},
    (0, 1): {"what": "stubble", "layer": {60}, "age": {204, 208}, "gender": {2}, "category": {895}, "flags": {8},
             "hairtone": HAIR_GUIDS, "skintone": {ZERO_GUID}},
    # eye colours: the base game's five shown ones (every age and sex, layer 0), with their "genetic" strength, which
    # decides which of a Sim's two eye genes shows (the lower; 1 dark blue and dark brown, 2 grey, light blue, green)
    (3, 11): {"what": "eye colour", "layer": {0}, "age": {255}, "gender": {255}, "category": {65535}, "flags": {0},
              "hairtone": {ZERO_GUID}, "skintone": {ZERO_GUID}, "genetic": {1.0, 2.0}},
}
for _kind in MAKEUP_KINDS.values():
    _kind.setdefault("genetic", {0.0})   # (make-up, brows and facial hair aren't genes)
MAX_XTOL_REFS = 8        # (the game's make-up lists 1 to 4, each the same material)
# (Phase 4b) The game's shown glasses and jewellery (mesh overlays, flags 8, a Sim's), by subtype, with every value
# its own items use and their two field sets (overrides aside), read on the Legacy copy, 15 Dec 2026: 116 of subtype
# 5 (the base game's glasses and earrings) and 1,196 of subtype 8 (the packs' jewellery), lists of 4 to 11 parts.
XMOL_SUBTYPES = {5: {"bin": {15}, "age": {2, 4, 24, 72, 88}, "gender": {1, 2, 3}, "category": {7, 15, 295, 551, 807, 4903},
                     "outfit": {0, 32, None}, "parts": {0, 32, None}, "priority": {0, None}},
                 8: {"bin": set(range(50, 65)), "age": {1, 2, 4, 88}, "gender": {1, 2, 3}, "category": {7, 4927, 4991},
                     "outfit": {0, 32}, "parts": {0, 32}, "priority": {0}}}
_XMOL_BASE = {"age", "bin", "category", "creator", "family", "flags", "gender", "genetic", "hairtone", "maskresourcekeyidx",
              "maskshapekeyidx", "name", "numoverrides", "resourcekeyidx", "shapekeyidx", "skintone", "species", "subtype", "type"}
XMOL_FIELDS = {frozenset(_XMOL_BASE), frozenset(_XMOL_BASE | {"outfit", "parts", "priority"})}
MAX_XMOL_REFS = 12


def check_xmol(props, raw, entries, g, i, mine):
    """(Phase 4b) Glasses or jewellery, as the game's own shown ones: exactly their fields, each value one the game's
    items of that subtype use, no creator, 1 to 3 overrides each naming a material, and a list of parts (the same ID)
    whose model and shape slots name a model and a shape and whose every recoloured material is the package's own."""
    what = WHAT[T["XMOL"]]
    n = props.get("numoverrides")
    if type(n) is not int or not 1 <= n <= 3:
        raise Bad(f"The {what} has a number of parts the game's own don't.")
    over = {"override%d%s" % (k, s) for k in range(n) for s in ("subset", "shape", "resourcekeyidx")}
    if not over <= set(props) or frozenset(set(props) - over) not in XMOL_FIELDS:
        raise Bad(f"The {what} doesn't have the fields the game's own have.")
    p = props
    for k in _XMOL_BASE:
        want = float if k == "genetic" else str if k in ("type", "name", "family", "creator", "hairtone", "skintone") else int
        if type(p[k]) is not want:
            raise Bad(f"The {what} holds a value of a kind the game's own don't use.")
    if p["type"] != "meshoverlay" or p["species"] != 1:
        raise Bad(f"The {what} isn't marked as one.")
    printable(p["name"], what)
    if not p["name"].lower().startswith("s2t_"):
        raise Bad(f"The {what} “{p['name']}” isn't named the way the tracker names things.")
    kind = XMOL_SUBTYPES.get(p["subtype"])
    if kind is None:
        raise Bad(f"The {what} is a kind the tracker doesn't make.")
    if any(p.get(k) not in kind[k] for k in kind) or (p["flags"], p["genetic"], p["creator"], p["hairtone"], p["skintone"]) != (8, 0.0, ZERO_GUID, ZERO_GUID, ZERO_GUID):
        raise Bad(f"The {what} has a setting the game's own never use.")
    if not GUID.fullmatch(p["family"]):
        raise Bad(f"The {what} has no family ID.")
    idr = [e for e in entries if e[:3] == (T["3IDR"], g, i)]
    if not idr:
        raise Bad(f"The {what} has no list of parts with the same ID, so the game can't find its pieces.")
    refs = [tuple(r) for r in read_idr(raw[idr[0][4]:idr[0][4] + idr[0][5]])]
    if not 1 <= len(refs) <= MAX_XMOL_REFS:
        raise Bad(f"The {what}'s list of parts isn't one the game's own have.")
    for slot, typ in (("resourcekeyidx", "CRES"), ("shapekeyidx", "SHPE")):
        if not 0 <= p[slot] < len(refs) or refs[p[slot]][0] != T[typ]:
            raise Bad(f"The {what}'s list of parts doesn't name its model where it says.")
    own = 0
    for k in range(n):
        x = p["override%dresourcekeyidx" % k]
        if type(x) is not int or not 0 <= x < len(refs) or refs[x][0] != T["TXMT"] or p["override%dshape" % k] != 0 \
                or not isinstance(p["override%dsubset" % k], str):
            raise Bad(f"The {what}'s parts don't each name a material.")
        own += refs[x] in mine
    if not own and not (refs[p["resourcekeyidx"]] in mine and refs[p["shapekeyidx"]] in mine):   # (8.47: or a shape of its own, reshape.py)
        raise Bad(f"The {what} has no material of its own: it would be the game's item again.")
    return "glasses or jewellery"


COVER_KEYS = {"type": str, "name": str, "description": str, "guid": int, "cost": int, "deprecated": int,
              "showincatalog": int, "version": int, "nicenessmultiplier": float, "crapscore": float,
              "resourcerestypeid": int, "resourcegroupid": int, "resourceid": int, "stringsetrestypeid": int,
              "stringsetgroupid": int, "stringsetid": int, "material": str, "subsort": str, "surfacetype": str,
              "routingcost": float, "brightness": int, "filename": str}
COVER_FIXED = {"deprecated": 0, "showincatalog": 1, "version": 2, "nicenessmultiplier": 1.0, "crapscore": 0.0,
               "brightness": 5}
COVER_SIZES = {"wall": {(256, 512), (512, 1024)}, "floor": {(256, 256), (512, 512), (1024, 1024)}}
COVER_MATERIALS = {"wall": {"Wallpaper", "StandardMaterial", "WallpaperBump", "BaseTextureMaterial"}, "floor": {"Floor"}}
COVER_SUBSORTS = {"wall": {"wallpaper", "paint", "paneling", "poured", "siding", "brick", "tile", "masonry", "other"},
                  "floor": {"carpet", "tile", "stone", "lino", "brick", "wood", "other", "poured"}}
COVER_SURFACES = {"wall": {""}, "floor": {"cpet", "marble", "cment", "lino", "wood", "grass", "gravel", "wdeck"}}
COVER_ROUTING = {"wall": {0.0}, "floor": {0.5, 1.0, 4.0}}
COVER_COST = (1, 500)


def covering_guid(d):
    """The GUID of a catalogue entry (0xCCA8E925: walls, floors, fences, terrain paints...), or None."""
    try:
        v = {k.lower(): v for k, v in read_cpf(d, "catalogue entry").items()}.get("guid")
    except (Bad, ValueError, struct.error):
        return None
    return v if type(v) is int else None


def check_covering(props, raw, entries, g, i, world):
    """(Phase 6, studio/coverings.py) A made wall or floor's catalogue entry: exactly the game's version-2 keys, each
    of the kind the game's own have, naming itself and its own text list, a material and texture in the package of
    the kind and size the game's walls or floors use (DXT1, every smaller size), and a GUID no covering or object in
    the game or Downloads has. Returns its kind ("wall" or "floor")."""
    if set(props) != set(COVER_KEYS):
        raise Bad("A wall or floor entry doesn't have exactly the values the game's own have.")
    for k, kind in COVER_KEYS.items():
        v = props[k]
        if type(v) is not kind and not (kind is float and type(v) is int):
            raise Bad(f"A wall or floor entry's “{k}” isn't the kind the game's own have.")
    kind = props["type"]
    if kind not in COVER_SIZES:
        raise Bad("A wall or floor entry is of a kind the tracker doesn't make.")
    for k, v in COVER_FIXED.items():
        if props[k] != v:
            raise Bad(f"A wall or floor entry's “{k}” isn't the game's usual value.")
    if (props["resourcerestypeid"], props["resourcegroupid"], props["resourceid"]) != (T["COVER"], g, i):
        raise Bad("A wall or floor entry doesn't name itself.")
    if (props["stringsetrestypeid"], props["stringsetgroupid"]) != (T["STR#"], g):
        raise Bad("A wall or floor entry's text list isn't in the package.")
    strs = [e for e in entries if e[:3] == (T["STR#"], g, props["stringsetid"])]
    if len(strs) != 1:
        raise Bad("A wall or floor entry's text list isn't in the package.")
    lines = read_str(raw[strs[0][4]:strs[0][4] + strs[0][5]], WHAT[T["STR#"]])
    if [(x[0], x[1]) for x in lines] != [(1, props["name"]), (1, props["description"]), (1, str(props["cost"]))]:
        raise Bad("A wall or floor's text list doesn't say its name, description and price.")
    for k in ("name", "description", "filename"):
        (printable if k == "filename" else shown_text)(props[k], "wall or floor", empty=(k == "description"))
        if len(props[k]) > 200:
            raise Bad("A wall or floor's name or description is too long.")
    if not COVER_COST[0] <= props["cost"] <= COVER_COST[1]:
        raise Bad(f"A wall or floor's price must be from §{COVER_COST[0]} to §{COVER_COST[1]}.")
    if props["subsort"] not in COVER_SUBSORTS[kind] or props["surfacetype"] not in COVER_SURFACES[kind] \
            or float(props["routingcost"]) not in COVER_ROUTING[kind]:
        raise Bad("A wall or floor's sort, footsteps or walking cost isn't one the game's own use.")
    guid = props["guid"]
    if guid in (0, 0xFFFFFFFF) or guid in world.covering_guids or guid in world.object_guids:
        raise Bad("A wall or floor's GUID is already used in the game or Downloads.")
    mname = props["material"]
    if not mname.lower().startswith(PREFIX + "s2t_"):
        raise Bad("A wall or floor names a material that isn't the tracker's own.")
    mg, mi, mi2 = name_key(mname + "_txmt", T["TXMT"])
    me = [e for e in entries if e[:4] == (T["TXMT"], mg, mi, mi2)]
    if len(me) != 1:
        raise Bad("A wall or floor's material isn't in the package.")
    mat = read_rcol(raw[me[0][4]:me[0][4] + me[0][5]], T["TXMT"])["block"]
    if mat["kind"] not in COVER_MATERIALS[kind]:
        raise Bad(f"A {kind}'s material is a kind the game's own {kind}s don't use.")
    tname = mat["props"].get("stdMatBaseTextureName", "")
    tg, ti, ti2 = name_key(tname + "_txtr", T["TXTR"])
    te = [e for e in entries if e[:4] == (T["TXTR"], tg, ti, ti2)]
    if len(te) != 1:
        raise Bad("A wall or floor's texture isn't in the package.")
    tex = read_rcol(raw[te[0][4]:te[0][4] + te[0][5]], T["TXTR"])["block"]
    if (tex["width"], tex["height"]) not in COVER_SIZES[kind] or tex["format"] != 4 \
            or tex["levels"] != max(tex["width"], tex["height"]).bit_length():
        raise Bad(f"A {kind}'s texture isn't a size and format the game's own {kind}s use (DXT1, every smaller size).")
    return kind


def check_xtol(props, raw, entries, g, i, mine):
    """(stage 2) A make-up, as the game's own shown make-up, facial hair and brows have it: exactly their fields,
    each value one the game's items of that kind use, no creator, and a list of parts (the same ID) naming only one
    material of this package's own, as often as the game's do, with materialkeyidx inside it."""
    what = WHAT[T["XTOL"]]
    if props.get("species") in (6, 8):   # (8.47: a dog's or cat's)
        from studio import cc_pets
        return cc_pets.check_overlay(props, raw, entries, g, i, mine)
    if set(props) != XTOL_FIELDS:
        raise Bad(f"The {what} doesn't have the fields the game's own have.")
    p = props
    for k in XTOL_FIELDS:
        want = float if k == "genetic" else str if k in ("type", "name", "family", "creator", "hairtone", "skintone") else int
        if type(p[k]) is not want:
            raise Bad(f"The {what} holds a value of a kind the game's own don't use.")
    if p["type"] != "textureoverlay":
        raise Bad(f"The {what} isn't marked as one.")
    printable(p["name"], what)
    if not p["name"].lower().startswith("s2t_"):
        raise Bad(f"The {what} “{p['name']}” isn't named the way the tracker names things.")
    kind = MAKEUP_KINDS.get((p["subtype"], p["bin"]))
    if kind is None:
        raise Bad(f"The {what} is a kind the tracker doesn't make.")
    if any(p[k] not in kind[k] for k in ("layer", "age", "gender", "category", "flags", "hairtone", "skintone", "genetic")):
        raise Bad(f"The {kind['what']} has a setting the game's own {kind['what']}s never use."
                  if kind["what"] == "eye colour" else f"The {kind['what']} has a setting the game's own {kind['what']} never use.")
    if (p["outfit"], p["species"], p["creator"]) != (2, 1, ZERO_GUID):
        raise Bad(f"The {kind['what']} has settings the tracker doesn't make.")
    if not GUID.fullmatch(p["family"]):
        raise Bad(f"The {kind['what']} has no family ID.")
    idr = [e for e in entries if e[:3] == (T["3IDR"], g, i)]
    if not idr:
        raise Bad(f"The {kind['what']} has no list of parts with the same ID, so the game can't find its material.")
    refs = [tuple(r) for r in read_idr(raw[idr[0][4]:idr[0][4] + idr[0][5]])]
    if not 1 <= len(refs) <= MAX_XTOL_REFS or len(set(refs)) != 1 or refs[0][0] != T["TXMT"] \
            or not 0 <= p["materialkeyidx"] < len(refs):
        raise Bad(f"The {kind['what']}'s list of parts isn't just its material.")
    if refs[0] not in mine:
        raise Bad(f"The {kind['what']}'s material isn't in the package.")
    return kind["what"]


def sg_resource(r):
    r.expect(r.s7(64), "cSGResource")
    r.expect(r.u32(), 0)
    r.expect(r.u32(), 2)
    return r.s7()


def read_image(r, ver):
    """cImageData: a texture with every level inside it, smallest first."""
    if ver not in (7, 8, 9):
        raise Bad("The texture is a version the tracker doesn't make.")
    w, h, fmt, mips = r.take("4I")
    if fmt not in TEXTURE_FORMATS:
        raise Bad(f"The texture uses picture format {fmt}, which the tracker doesn't make.")
    for side in (w, h):
        if not 1 <= side <= MAX_TEXTURE or side & (side - 1):
            raise Bad(f"The texture is {w} by {h}: each side must be a power of two from 1 to {MAX_TEXTURE}.")
    full = max(w, h).bit_length()
    if not 1 <= mips <= full:
        raise Bad(f"The texture says it has {mips} sizes, but a {w} by {h} picture has at most {full}.")
    r.f32()                                    # its purpose (1.0)
    outer = r.u32()
    r.expect(outer, 1)
    r.u32()
    if ver == 9:
        r.s7()                                 # a file name, empty in the game's own
    inner = r.u32()
    if inner != mips:
        raise Bad("The texture's list of sizes doesn't match its header.")
    kind, unit = TEXTURE_FORMATS[fmt]
    for k in range(mips):
        lw, lh = max(1, w >> (mips - 1 - k)), max(1, h >> (mips - 1 - k))
        want = ((lw + 3) // 4) * ((lh + 3) // 4) * unit if fmt in (4, 5, 8) else lw * lh * unit
        if r.u8() != 0:
            raise Bad("The texture keeps a picture in another file (a large texture), which the tracker never does.")
        size = r.u32()
        if size != want:
            raise Bad(f"A {lw} by {lh} {kind} picture in the texture is {size:,} bytes, not {want:,}.")
        r.raw(size)
    if ver in (8, 9):
        r.u32()                                # the creator's ID
        if r.u32() != 0x41200000:              # (10.0, in every one of the game's own)
            raise Bad("The texture doesn't end the way the game's own textures end.")
    return {"width": w, "height": h, "format": fmt, "levels": mips}


def read_material(r, ver):
    """cMaterialDefinition: a description, a material type, its properties, and (version 9 and later) its textures."""
    if ver not in (8, 9, 10, 11):
        raise Bad("The material is a version the tracker doesn't make.")
    desc = r.s7()
    kind = r.s7(64)
    props = {}
    for _ in range(r.count(MAX_PROPS, "properties")):
        k = printable(r.s7(128), "material")
        v = r.s7()
        if k in props:
            raise Bad(f"The material sets “{k}” twice.")
        props[k] = v
    textures = []
    if ver > 8:
        textures = [r.s7() for _ in range(r.count(64, "textures"))]
    return {"description": desc, "kind": kind, "props": props, "textures": textures}


def read_shape(r, ver):
    """cShape: which mesh nodes it draws at each level of detail and the material each mesh group uses."""
    if ver not in (6, 7, 8):
        raise Bad("The shape is a version the tracker doesn't make.")
    r.expect(r.s7(64), "cReferentNode")
    r.take("2I")
    r.expect(r.s7(64), "cObjectGraphNode")
    r.u32()
    graph_ver = r.u32()
    n = r.count(64, "extensions")
    r.raw(6 * n)
    if graph_ver > 3:
        r.s7()
    if ver != 6:
        r.raw(4 * r.count(64, "levels of detail"))
    items = []
    for _ in range(r.count(100, "mesh nodes")):
        if ver >= 8:
            r.raw(5)
            items.append(r.s7())
        else:
            r.raw(10)
    parts = []
    for _ in range(r.count(500, "parts")):
        group = r.s7()
        material = r.s7()
        r.raw(9)
        parts.append((group, material))
    return {"items": items, "parts": parts}


def read_mesh(r, ver):
    """cGeometryDataContainer (GMDC version 4): every element, linkage, group, bone and bounding shape, each
    checked against the vertex counts it indexes."""
    if ver != 4:
        raise Bad("The mesh is a version the tracker doesn't make.")
    els = []
    for _ in range(r.count(128, "vertex elements")):
        number, ident, rep, block_fmt, set_fmt, size = r.take("6I")
        if size > MAX_RESOURCE:
            raise Bad("A vertex element in the mesh is too big.")
        data = r.raw(size)
        items = [r.u16() for _ in range(r.count(MAX_VERTICES, "changed vertices"))]
        unit = ELEMENT_SIZES.get(block_fmt)
        if unit is None:
            raise Bad(f"A vertex element in the mesh uses data format {block_fmt}, which the tracker doesn't make.")
        if size != unit * len(items) if items else size not in (0, unit * number):
            raise Bad("A vertex element's size in the mesh doesn't match its count.")
        if any(k >= number for k in items):
            raise Bad("A vertex element in the mesh changes a vertex the mesh hasn't got.")
        if block_fmt != 4 and size and not all(math.isfinite(x) for x in struct.unpack("<%df" % (size // 4), data)):
            raise Bad("A vertex element in the mesh holds a number that isn't a real number.")
        els.append({"ident": ident, "rep": rep, "fmt": block_fmt, "set": set_fmt, "n": number, "data": data, "items": items})
    links = []
    for _ in range(r.count(64, "linkages")):
        idx = [r.u16() for _ in range(r.count(64, "linkage elements"))]
        verts = r.u32()
        r.u32()
        alias = [[r.u16() for _ in range(r.count(MAX_VERTICES, "vertex aliases"))] for _ in range(3)]
        for k in idx:
            if k >= len(els):
                raise Bad("A linkage in the mesh points at a vertex element it hasn't got.")
            if els[k]["n"] != verts and els[k]["data"] and not els[k]["items"]:   # (blend-shape elements list their own vertices)
                raise Bad("A vertex element in the mesh has a different number of vertices from its linkage.")
        if verts > MAX_VERTICES:
            raise Bad(f"A part of the mesh has {verts:,} vertices; at most {MAX_VERTICES:,} can be used.")
        for ident, fmt, what in NEEDED_ELEMENTS:       # a part is drawn from these: each must be there, full size
            e = next((els[k] for k in idx if els[k]["ident"] == ident and els[k]["rep"] == 0), None)
            if not verts or e is None or e["fmt"] != fmt or e["items"] or len(e["data"]) != ELEMENT_SIZES[fmt] * verts:
                raise Bad(f"A part of the mesh has no {what} for its vertices.")
        if any(alias):
            raise Bad("The mesh uses vertex aliases, which the tracker doesn't make.")
        links.append({"idx": idx, "verts": verts})
    groups = []
    for _ in range(r.count(64, "groups")):
        prim, li = r.take("2I")
        name = r.s7()
        faces = [r.u16() for _ in range(r.count(3 * MAX_TRIANGLES, "corners"))]
        opacity = r.u32()
        bones = [r.u16() for _ in range(r.count(MAX_BONES, "bones"))]
        if prim != 2:
            raise Bad(f"The mesh group “{name}” isn't made of triangles.")
        if li >= len(links):
            raise Bad(f"The mesh group “{name}” points at a linkage the mesh hasn't got.")
        if len(faces) % 3:
            raise Bad(f"The mesh group “{name}” has a triangle with a corner missing.")
        if any(f >= links[li]["verts"] for f in faces):
            raise Bad(f"A triangle in the mesh group “{name}” uses a vertex the group hasn't got.")
        groups.append({"name": name, "link": li, "faces": faces, "bones": bones, "opacity": opacity})
    joints = [r.floats(7) for _ in range(r.count(MAX_BONES, "bones"))]
    morphs = [(r.s7(), r.s7()) for _ in range(r.count(64, "blend shapes"))]
    shape = hull(r, "The mesh's bounding shape")
    if r.count(MAX_BONES, "bone shapes") != len(joints):
        raise Bad("The mesh doesn't have one shape for each of its bones.")
    bone_shapes = [hull(r, "A bone's shape in the mesh") for _ in joints]
    tris = sum(len(g["faces"]) // 3 for g in groups)
    if tris > MAX_TRIANGLES:
        raise Bad(f"The mesh has {tris:,} triangles; the tracker makes {MAX_TRIANGLES:,} at most.")
    for g in groups:
        if any(b >= len(joints) for b in g["bones"]):
            raise Bad(f"The mesh group “{g['name']}” uses a bone the mesh hasn't got.")
        check_weights(els, links[g["link"]], g)
    for q in joints:
        if not 0.98 < q[0] ** 2 + q[1] ** 2 + q[2] ** 2 + q[3] ** 2 < 1.02:
            raise Bad("A bone's turn in the mesh isn't a proper rotation.")
    return {"groups": groups, "joints": len(joints), "morphs": morphs, "triangles": tris, "shape": shape, "bones_at": joints, "bone_shapes": bone_shapes}


def hull(r, what):
    """A bounding shape: a point count, and only if there are points, a corner count, the points, the corners. Its triangles, as
    [(point, point, point)]."""
    n = r.count(MAX_VERTICES, "bounding points")
    if not n:
        return []
    nf = r.count(3 * MAX_TRIANGLES, "bounding corners")
    at = r.floats(3 * n)
    fs = [r.u16() for _ in range(nf)]
    if nf % 3 or any(f >= n for f in fs):
        raise Bad(f"{what} points at corners it hasn't got.")
    pt = [tuple(at[3 * k:3 * k + 3]) for k in range(n)]
    return [(pt[fs[k]], pt[fs[k + 1]], pt[fs[k + 2]]) for k in range(0, nf, 3)]


E_BONES, E_WEIGHTS = 0xFBD70111, 0x3BD70105    # which bones move each vertex (4 bytes), and how much (floats)
ELEMENT_SIZES = {0: 4, 1: 8, 2: 12, 4: 4}       # one float, two, three, or four bytes (bone numbers)
NEEDED_ELEMENTS = ((0x5B830781, 2, "positions"), (0x3B83078B, 2, "normals"), (0xBB8307AB, 1, "texture places"))


def check_weights(els, link, group):
    """Each vertex's bones are among the group's, and its weights are 0 to 1 and add up to 1 (the last one is
    left out when it's 1 minus the rest, as the game stores them)."""
    mine = [els[k] for k in link["idx"]]
    bones = next((e for e in mine if e["ident"] == E_BONES), None)
    weights = next((e for e in mine if e["ident"] == E_WEIGHTS), None)
    if bones is None and weights is None:
        return
    if bones is None or weights is None:
        raise Bad(f"The mesh group “{group['name']}” has bones without weights, or weights without bones.")
    nb = len(group["bones"])
    per = {0: 1, 1: 2, 2: 3}.get(weights["fmt"])
    if per is None:
        raise Bad("The mesh's bone weights aren't stored the way the game stores them.")
    w = struct.unpack("<%df" % (len(weights["data"]) // 4), weights["data"])
    for v in range(link["verts"]):
        used = bones["data"][4 * v:4 * v + 4]
        ws = w[per * v:per * v + per]
        total = 0.0
        for k, x in enumerate(ws):
            if not math.isfinite(x) or not -0.001 <= x <= 1.001:
                raise Bad(f"A vertex in the mesh group “{group['name']}” has a bone weight outside 0 to 1.")
            total += x
            if x > 0.0005 and used[k] != 0xFF and used[k] >= nb:
                raise Bad(f"A vertex in the mesh group “{group['name']}” is moved by a bone the group hasn't got.")
        if total > 1.002:
            raise Bad(f"A vertex in the mesh group “{group['name']}” has bone weights adding up to more than 1.")
        if per < 4 and total < 0.998 and used[per] != 0xFF and used[per] >= nb:
            raise Bad(f"A vertex in the mesh group “{group['name']}” is moved by a bone the group hasn't got.")


# ---------------------------------------------------------------- animations

CHANNELS = {0: 1, 3: 3, 4: 3, 5: 2}   # channel kind -> parts, the only ones in the game's 7,238 animations
CHANNEL_PLACES = {(True, 0), (True, 3), (True, 4), (False, 0), (False, 5)}   # (on the skeleton?, kind), as there
KEY_BYTES = {(0, 0): 2, (0, 1): 2, (0, 3): 2, (0, 4): 4, (1, 0): 6, (1, 1): 6, (1, 3): 6, (1, 4): 8,
             (2, 0): 8, (2, 1): 8, (2, 3): 8, (2, 4): 10}


def read_anim_block(r, ver):
    """cAnimResourceConst, every byte: header, skeleton and name, targets, channels, components, keys, IK chains,
    IK targets and events, with every count and value checked, because the game's loader checks none of them."""
    if ver not in (6, 7):
        raise Bad("The animation is a version the tracker doesn't make.")
    size = r.u32()
    start = r.o
    if size != len(r.d) - start:
        raise Bad("The animation's own size doesn't match the room it takes.")
    ticks, ntargets, nevents = r.take("3H")
    if nevents and not IK_AND_EVENTS:
        raise Bad("The animation has events, which the tracker never writes.")
    name_len, version = r.take("2B")
    flags = r.u32()
    if version not in ANIM_VERSIONS:
        raise Bad(f"The animation's data is version {version}; the tracker writes {' or '.join(map(str, ANIM_VERSIONS))}.")
    slots(r, 4)                                # places the game fills in once it's loaded
    f9 = r.floats(9)
    if not 0.5 <= f9[7] <= 2.0:                # (1.04) the stretch the clip was made at: the game divides by it
        raise Bad("The animation's size it was made at is missing or out of range.")
    skel_len = flags >> 24
    sec = r.o
    skeleton = r.cstr(255)
    name = r.cstr(255)
    if len(skeleton) != skel_len or len(name) != name_len:
        raise Bad("The animation's names don't match the lengths in its header.")
    printable(skeleton, "animation's skeleton")
    printable(name, "animation", empty=True)
    pad(r, sec)
    if not 1 <= ntargets <= 16:
        raise Bad("The animation has no parts to move, or too many.")
    targets = []
    for _ in range(ntargets):
        slots(r, 2)
        _, nch = r.take("2H")
        nik, _ = r.take("2B")
        tag_len = r.u16()
        slots(r, 3)
        if nik and not IK_AND_EVENTS:
            raise Bad("The animation has IK chains, which the tracker never writes.")
        targets.append({"channels": nch, "ik": nik, "tag_len": tag_len, "chan": []})
    sec = r.o
    for tg in targets:
        tg["tag"] = r.cstr(255)
        if len(tg["tag"]) != tg["tag_len"]:
            raise Bad("A part of the animation has a name that doesn't match its length.")
    pad(r, sec)
    for tg in targets:
        for _ in range(tg["channels"]):
            slots(r, 2)
            r.u32()
            slots(r, 1)
            cflags = r.u32()
            slots(r, 1)
            tg["chan"].append({"flags": cflags})
    sec = r.o
    for tg in targets:
        for c in tg["chan"]:
            c["name"] = printable(r.cstr(255), "animation channel")
    pad(r, sec)
    for tg in targets:
        for c in tg["chan"]:
            ncomp, ckind = (c["flags"] >> 29) & 7, (c["flags"] >> 22) & 7
            if CHANNELS.get(ckind) != ncomp or (tg["tag"].lower() == skeleton.lower(), ckind) not in CHANNEL_PLACES:
                raise Bad(f"The animation channel “{c['name']}” isn't a kind of channel the game's own animations use.")
            c["comp"] = []
            for _ in range(ncomp):
                nk, packed, zero = r.take("HBB")
                slots(r, 1)
                if zero != 0 or packed & 0xC0:
                    raise Bad(f"The animation channel “{c['name']}” isn't laid out the way the game writes it.")
                kind, comp = packed & 3, (packed >> 2) & 7
                if (kind, comp) not in KEY_BYTES:
                    raise Bad(f"The animation channel “{c['name']}” uses a kind of key the game can't read.")
                c["comp"].append((nk, kind, comp))
    for tg in targets:
        for c in tg["chan"]:
            dur = (c["flags"] & 0x7FFF) or ticks
            for nk, kind, comp in c["comp"]:
                anim_keys(r, nk, kind, comp, dur, c["name"])
    for tg in targets:
        tg["chains"] = []
        for _ in range(tg["ik"]):
            tg["chains"].append(struct.unpack_from("<H", r.raw(0x46), 0xA)[0])   # its IK target count
    for tg in targets:
        for n in tg["chains"]:
            r.raw(0x2B * n)
    events = []
    for _ in range(nevents):
        slots(r, 1)
        r.raw(4)
        events.append(r.u16())
        slots(r, 1)
    for n in events:
        if len(r.cstr(255)) != n:
            raise Bad("An event in the animation has a name that doesn't match its length.")
    return {"ticks": ticks, "skeleton": skeleton.lower(), "name": name,
            "targets": [(tg["tag"].lower(), [c["name"].lower() for c in tg["chan"]]) for tg in targets]}


SLOT = 0x11BA05F0      # what the game's writer puts wherever a pointer lives in memory


def slots(r, n):
    for _ in range(n):
        if r.u32() != SLOT:
            raise Bad("The animation isn't laid out the way the game writes it.")


def pad(r, start):
    """After a section of names come (its length mod 4) bytes 0, 1, 2 (face3d's reader, checked on the game's files)."""
    n = (r.o - start) % 4
    if r.raw(n) != bytes(range(n)):
        raise Bad("The animation isn't padded the way the game writes it.")


def slope_value(u):
    """A stored curve slope (as face3d._slope; R11)."""
    v = math.ldexp((u & 0x3FF) / 1024, ((u >> 10) & 31) - 21)
    return -v if u & 0x8000 else v


def anim_keys(r, count, kind, comp, dur, name):
    if count > MAX_KEYS or count == 0:
        raise Bad(f"The animation channel “{name}” has no keys, or too many.")
    last = -1
    limit = ANIM_LIMITS.get(comp)
    timed = []
    for _ in range(count):
        if kind == 0:
            if comp == 4:
                v = r.f32()
                if abs(v) > 1e5:
                    raise Bad(f"The animation channel “{name}” has a value far outside the game's range.")
            else:
                v = r.take("h") / {0: 128, 1: 1024, 3: 4096}[comp]
                if abs(v) > limit:
                    raise Bad(f"The animation channel “{name}” has a value past what the game's own writer allows.")
            continue
        t = r.u16()
        if comp == 4:
            v = r.f32()
            if abs(v) > 1e5:
                raise Bad(f"The animation channel “{name}” has a value far outside the game's range.")
        else:
            raw = (r.u16() << 1) | (t >> 15)         # 17 bits: the time's top bit is the value's lowest
            v = (raw - 0x20000 if raw & 0x10000 else raw) / {0: 128, 1: 2048, 3: 8192}[comp]
            if abs(v) > TIMED_LIMITS[comp]:
                raise Bad(f"The animation channel “{name}” has a value past what the game's own writer allows.")
            t &= 0x7FFF
        sl = r.take("H") if kind == 1 else r.take("2H")
        sl = (slope_value(sl), slope_value(sl)) if kind == 1 else (slope_value(sl[0]), slope_value(sl[1]))
        if t < last or t > dur:      # (the game's own sometimes give two keys the same time)
            raise Bad(f"The animation channel “{name}” has keys out of order or after its end.")
        last = t
        timed.append((t, v, sl))
    curve_ok(timed, name)


def curve_ok(keys, name):
    """(1.04; per segment from 1.06) Each key's out slope no steeper than 3 times the segment after it, and its in
    slope no more than 3 times the segment before (with room for the stored slopes' rounding), so the game's curve
    between keys can't swing far past them (a quick move's slope carried into a long hold); a slope at an end with
    no segment that side must be flat. The writer's slopes (dbpf_write.bounded_slopes) always are."""
    for i, (t, v, (a, b)) in enumerate(keys):
        j = i - 1
        while j >= 0 and keys[j][0] == t:      # the nearest keys at another time (as dbpf_write._neighbours)
            j -= 1
        k = i + 1
        while k < len(keys) and keys[k][0] == t:
            k += 1
        for slope, x in ((a, j), (b, k)):
            seg = abs(keys[x][1] - v) / abs(keys[x][0] - t) if 0 <= x < len(keys) else 0.0
            if abs(slope) > 3 * seg * 1.01 + 1e-9:
                raise Bad(f"The animation channel “{name}” has a curve steeper than its keys.")


# ---------------------------------------------------------------- other resources

def read_cpf(d, what):
    """A property set, binary (as Body Shop writes) or XML (as some of the game's own are): {key: value}."""
    if d[:4] == b"\xe0\x50\xe7\xcb":
        r = R(d, what)
        r.raw(4)
        if r.u16() != 2:
            raise Bad(f"The {what} is a version the tracker doesn't make.")
        out = {}
        for _ in range(r.count(MAX_PROPS, "values")):
            typ = r.u32()
            key = r.raw(r.count(128, "letters in a key")).decode("latin1")
            printable(key, what)
            if typ == 0x0B8BEA18:
                v = r.raw(r.count(MAX_TEXT, "letters in a value")).decode("latin1")
            elif typ == 0xCBA908E1:
                v = r.u8()
                if v > 1:
                    raise Bad(f"The {what} has a yes-or-no value that's neither.")
                v = bool(v)
            elif typ in (0xEB61E4F7, 0x0C264712):
                v = r.u32()
            elif typ == 0xABC78708:
                v = r.f32()
            else:
                raise Bad(f"The {what} has a value of a kind the game doesn't use.")
            if key in out:
                raise Bad(f"The {what} sets “{key}” twice.")
            out[key] = v
        r.end()
        return out
    if d[:5] != b"<?xml":
        raise Bad(f"The {what} isn't a property set.")
    if len(d) > 1 << 20 or b"<!" in d:
        raise Bad(f"The {what} has XML the game's own files never use.")
    try:
        root = ElementTree.fromstring(d.decode("utf-8"))
    except (ElementTree.ParseError, UnicodeDecodeError, ValueError):
        raise Bad(f"The {what} has damaged XML.") from None
    if root.tag != "cGZPropertySetString" or len(root) > MAX_PROPS:
        raise Bad(f"The {what} isn't a property set.")
    out = {}
    for el in root:
        key = el.get("key") or ""
        printable(key, what)
        if el.tag not in ("AnyString", "AnyUint32", "AnySint32", "AnyBoolean", "AnyFloat32") or key in out or len(el):
            raise Bad(f"The {what} has a value the game doesn't read.")
        out[key] = xml_value(el.tag, (el.text or "").strip(), what)
    return out


def xml_value(tag, text, what):
    """An XML property-set value as the number, yes/no or text its tag says, or Bad."""
    if tag == "AnyString":
        return text
    try:
        if tag == "AnyBoolean":
            v = {"true": True, "false": False, "1": True, "0": False}[text.lower()]
        elif tag == "AnyFloat32":
            v = float(text)
            if not math.isfinite(v):
                raise ValueError
        else:
            v = int(text, 0)
            lo, hi = (0, 0xFFFFFFFF) if tag == "AnyUint32" else (-0x80000000, 0x7FFFFFFF)
            if not lo <= v <= hi:
                raise ValueError
    except (KeyError, ValueError):
        raise Bad(f"The {what} has a value that isn't the kind its label says.") from None
    return v


def read_idr(d):
    r = R(d, "list of parts")
    r.expect(r.u32(), 0xDEADBEEF)
    ver = r.u32()
    if ver != 2:
        raise Bad("The list of parts is a version the tracker doesn't make.")
    refs = [r.take("4I") for _ in range(r.count(2000, "parts"))]
    r.end()
    return [(t, g, i, i2) for t, g, i, i2 in refs]


def read_str(d, what):
    """A text list (STR#, CTSS): a 64-byte name, format 0xFFFD, then per line a language, the text and a note (UTF-8, as
    the game's own; bytes that aren't are kept as marks no name may have)."""
    r = R(d, what)
    text = lambda: r.cstr(1 << 16).encode("latin1").decode("utf-8", "surrogateescape")   # noqa: E731
    printable(r.raw(64).split(b"\0", 1)[0].decode("latin1"), what, empty=True)
    r.expect(r.u16(), 0xFFFD)
    lines = []
    for _ in range(r.u16()):
        lang = r.u8()
        if not 1 <= lang <= 44:
            raise Bad(f"The {what} has a line in a language the game doesn't have.")
        lines.append((lang, text(), text()))
    r.end()
    return lines


BLOCKS = {T["TXTR"]: read_image, T["TXMT"]: read_material, T["GMDC"]: read_mesh, T["SHPE"]: read_shape,
          T["ANIM"]: read_anim_block}


# ---------------------------------------------------------------- the whole package

def read_header(raw):
    """The index of a package as dbpf_write lays it out, every header field checked: [(t, g, i, i2, off, size)]."""
    if len(raw) < 96 + 24:
        raise Bad("The file is too short to be a package.")
    if len(raw) > MAX_PACKAGE:
        raise Bad("The file is bigger than anything the tracker makes.")
    h = raw[:96]
    if h[:4] != b"DBPF":
        raise Bad("The file isn't a Sims 2 package.")
    major, minor, umaj, umin, flags, created, modified, imaj = struct.unpack_from("<8I", h, 4)
    count, off, size, hcount, hoff, hsize, itype = struct.unpack_from("<7I", h, 0x24)
    if (major, minor) != (1, 1):
        raise Bad(f"The package is version {major}.{minor}; the tracker writes 1.1, as the game does.")
    if imaj != 7 or itype != 2:
        raise Bad("The package's index isn't the kind the game's own files use (7, type 2).")
    if (umaj, umin, flags, created, modified) != (0, 0, 0, 0, 0) or any(h[0x40:96]):
        raise Bad("The package's header has values the tracker never writes.")
    if (hcount, hoff, hsize) != (0, 0, 0):
        raise Bad("The package has a list of holes, which the tracker never writes.")
    if not 1 <= count <= MAX_RESOURCES:
        raise Bad("The package says it holds no resources, or too many.")
    if size != 24 * count or off + size != len(raw) or off < 96:
        raise Bad("The package's index isn't where its header says, or doesn't end the file.")
    entries = [struct.unpack_from("<6I", raw, off + 24 * k) for k in range(count)]
    at = 96
    for t, g, i, i2, o, s in sorted(entries, key=lambda e: e[4]):
        if o != at:
            raise Bad("The package has a gap or an overlap between its resources.")
        if not 1 <= s <= MAX_RESOURCE:
            raise Bad("A resource in the package is empty or too big.")
        at = o + s
    if at != off:
        raise Bad("The package has room between its last resource and its index.")
    keys = [e[:4] for e in entries]
    if len(set(keys)) != len(keys):
        raise Bad("The package holds the same resource twice.")
    if keys != sorted(keys) or [e[4] for e in entries] != sorted(e[4] for e in entries):
        raise Bad("The package's resources aren't in the order the tracker writes them.")
    return entries


def label(t, name=None):
    what = WHAT.get(t, "resource")
    return f"the {what} “{name}”" if name else f"a {what}"


def check(raw, world):
    """Report on a whole package (bytes) against `world`. Never raises for a bad file."""
    rep = Report()
    try:
        _check(raw, world, rep)
    except Bad as e:
        rep.refuse(str(e))
    except (struct.error, ValueError, IndexError, KeyError, TypeError, OverflowError, MemoryError, RecursionError) as e:
        rep.refuse(f"The package couldn't be read ({type(e).__name__}).")   # a reader fault: the tests make sure there are none
    return rep


def check_file(path, world):
    """check() on a file as it is on disk (read whole, with a size limit, and only once)."""
    rep = Report()
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_PACKAGE + 1)
    except OSError as e:
        rep.refuse(f"The file couldn't be read: {why(e)}.")
        return rep
    return check(raw, world)


def _unreadable(world, then):
    """(Part 9) Bad when from_install found a package or folder it couldn't open, naming the first one."""
    for files, where in ((getattr(world, "game_unreadable", ()), "the game's own files"),
                         (getattr(world, "downloads_unreadable", ()), "Downloads")):
        if files:
            more = f" (and {len(files) - 1:,} more)" if len(files) > 1 else ""
            raise Bad(f"“{os.path.basename(files[0]) or files[0]}” in {where}{more} couldn't be read (it may be online-only "
                      f"in OneDrive, or open in another program), so the tracker can't {then}.")


def _check(raw, world, rep):
    if not isinstance(raw, (bytes, bytearray)):
        raise Bad("That isn't a file's contents.")
    raw = bytes(raw)
    entries = read_header(raw)
    if not world.game_read:
        raise Bad("The game's own files couldn't be read, so the tracker can't rule out replacing one of them.")
    if not world.downloads_read:
        raise Bad("The Downloads folder couldn't be read, so the tracker can't rule out a clash with something in it.")
    _unreadable(world, "rule out a clash with it")
    if GROUP in world.game_groups:
        raise Bad("The game itself uses the tracker's group, so nothing can be added safely.")
    if any(e[0] == T["OBJD"] for e in entries) and getattr(world, "made_objects", None):
        _check_made_object(raw, world, entries, rep)   # (Phase 6 stage 5: a made table, read on its own terms)
        return
    if any(e[0] == T["FENCE"] for e in entries):
        from studio import cc_outdoors
        return cc_outdoors.check_fence(raw, entries, world, rep)
    mine = {e[:4]: e for e in entries}
    mine3 = {(t, g, i) for t, g, i, i2 in mine}
    if len({(t, i) for t, g, i, i2 in mine}) != len(mine):
        raise Bad("The package holds two resources of the same kind with the same instance number.")
    needs = []          # (type, group or None, instance, instance2 or None, what needs it)
    parsed = {}
    tones = set()       # (Phase 4b group 3: the skin tone record's family, at most one)
    covers = []         # (Phase 6: walls and floors, one a package)
    for t, g, i, i2, off, size in entries:
        d = raw[off:off + size]
        if t in BEHAVIOUR or t == T["OBJD"]:
            raise Bad("The package holds game behaviour (BHAV or another code resource), which the tracker never makes.")
        if t == T["DIR"]:
            raise Bad("The package has compressed resources; the tracker writes them uncompressed.")
        if t in NOT_YET:
            raise Bad(f"The package holds {label(t)}, which the tracker can't check yet.")
        if t not in MADE:
            raise Bad(f"The package holds a kind of resource (type {t:08X}) the tracker doesn't make.")
        if g != GROUP:
            raise Bad(f"{label(t).capitalize()} isn't in the tracker's own group.")
        where = world.clash(t, i)       # (any group: the game ignores it when one resource names another)
        if where == "game":
            raise Bad(f"{label(t).capitalize()} has the same ID as one of the game's own: it would replace it.")
        if where:
            raise Bad(f"{label(t).capitalize()} has the same ID as one in “{where}” in Downloads.")
        name = None
        if t in RCOL_TYPES:
            res = read_rcol(d, t, world)
            name = res["name"]
            printable(name, WHAT[t])
            if not name.lower().startswith(PREFIX + "s2t_") or not name.lower().endswith(RCOL_TYPES[t][1]):
                raise Bad(f"The {WHAT[t]} “{name}” isn't named the way the tracker names things.")
            want = name_key(name, t)
            if (g, i, i2) != want:
                raise Bad(f"The {WHAT[t]} “{name}” has an ID that doesn't match its name.")
            for lt, lg, li, li2 in res["links"]:
                needs.append((lt, lg, li, li2, label(t, name)))
            parsed[(t, g, i, i2)] = res
            _links_of(t, res, name, needs, world, rep)
        elif t in (T["GZPS"], T["MMAT"], T["BINX"], T["FACE"], T["XTOL"], T["XMOL"], T["SKIN"]):
            props = read_cpf(d, WHAT[t])
            parsed[(t, g, i, i2)] = props
            if i2 != 0:
                raise Bad(f"{label(t).capitalize()} has a second instance number; the game's own have none.")
            if t == T["MMAT"]:
                _mmat_links(props, needs, world)
                if i != mmat_instance(props["name"], props["objectGUID"]):
                    raise Bad("An object recolour's ID doesn't match its material and object.")
            elif t == T["GZPS"] and (T["3IDR"], g, i) not in mine3:
                raise Bad("A Create-a-Sim part has no list of parts with the same ID, so the game can't find its pieces.")
            elif t == T["SKIN"]:
                if i2 != 0 or tones:
                    raise Bad("The package holds more than one skin tone.")
                tones.add(check_skintone(props, raw, entries, parsed))
            elif t == T["BINX"]:
                check_binx(props, raw, entries, g, i, mine)
            elif t == T["XTOL"]:
                overlay = check_xtol(props, raw, entries, g, i, mine)
            elif t == T["XMOL"]:
                check_xmol(props, raw, entries, g, i, mine)
            elif t == T["FACE"]:
                check_face(props)
                idr = [e for e in entries if e[:3] == (T["3IDR"], g, i)]
                if not idr:
                    raise Bad("A face template has no list of parts with the same ID, so the game can't find its shape.")
                parts = read_idr(raw[idr[0][4]:idr[0][4] + idr[0][5]])
                shape = [k for k in mine if k[0] == T["SHPE"] and k[2] == i]
                if len(parts) != 1 or parts[0][0] != T["SHPE"] or [tuple(parts[0])] != shape:
                    raise Bad("A face template's list of parts isn't just its own shape.")
        elif t == T["3IDR"]:
            if i2 != 0:
                raise Bad("A list of parts has a second instance number; the game's own have none.")
            empty = set()     # (an empty slot only where a catalogue entry with this ID keeps "no icon")
            binx = next((e for e in entries if e[:3] == (T["BINX"], g, i)), None)
            if binx is not None:
                icon = read_cpf(raw[binx[4]:binx[4] + binx[5]], WHAT[T["BINX"]]).get("iconidx")
                if isinstance(icon, int) and not isinstance(icon, bool):
                    empty.add(icon)
            xmol = next((e for e in entries if e[:3] == (T["XMOL"], g, i)), None)
            if xmol is not None:   # (Phase 4b: or a slot glasses or jewellery name nothing in, as the game's own keep one)
                xp = read_cpf(raw[xmol[4]:xmol[4] + xmol[5]], WHAT[T["XMOL"]])
                n = xp.get("numoverrides") if type(xp.get("numoverrides")) is int else 0
                used = {xp.get(k) for k in ("resourcekeyidx", "shapekeyidx")} | {xp.get("override%dresourcekeyidx" % k) for k in range(n)}
                empty |= set(range(len(read_idr(d)))) - used
            for n, (lt, lg, li, li2) in enumerate(read_idr(d)):
                if (lt, lg, li, li2) == (0, 0, 0, 0) and n in empty:
                    continue
                needs.append((lt, lg, li, li2, "a list of parts"))
        elif t == T["COVER"]:
            if i2 != 0:
                raise Bad(f"{label(t).capitalize()} has a second instance number; the game's own have none.")
            covers.append(check_covering(read_cpf(d, WHAT[t]), raw, entries, g, i, world))
        elif t in (T["ROOF"], T["GROUND"]):   # (8.47)
            from studio import cc_outdoors
            if i2 != 0:
                raise Bad(f"{label(t).capitalize()} has a second instance number; the game's own have none.")
            cc_outdoors.check(t, read_cpf(d, WHAT[t]), raw, entries, g, i, world)
        elif t == T["IMG"]:
            if i2 != 0:
                raise Bad(f"{label(t).capitalize()} has a second instance number; the game's own have none.")
            check_icon(d)
        else:
            if i2 != 0:
                raise Bad(f"{label(t).capitalize()} has a second instance number; the game's own have none.")
            read_str(d, WHAT[t])
        rep.resources.append({"type": t, "group": g, "instance": i, "instance2": i2, "name": name, "kind": NAMES[t]})
        if t == T["XTOL"]:
            rep.resources[-1]["what"] = overlay     # (which overlay kind: MadeFolder.save holds some back)
    # (Phase 4b group 3) a skin tone's package holds only its parts; every picture is its catalogue entry's
    for k, props in parsed.items():
        if k[0] == T["GZPS"] and tones:
            check_skin_part(props, tones)
    if any(k[0] == T["XTOL"] and p.get("species") != 1 for k, p in parsed.items()):
        from studio import cc_pets
        cc_pets.check_package(parsed, mine)
    if covers and (len(covers) > 1 or len(mine) != 4):
        raise Bad("A wall or floor's package holds something more than its entry, text list, material and texture.")
    if any(k[0] == T["IMG"] for k in mine) and not tones:
        raise Bad("A picture in the package isn't for anything the tracker makes.")
    # cross-check with the tracker's own reader: what it sees must be exactly this
    seen, comp, has2 = dbpf.read_index(lambda o, n: raw[o:o + n], len(raw))
    if comp or not has2 or sorted(seen) != sorted(entries):
        raise Bad("The tracker's own package reader sees this file differently.")
    for lt, lg, li, li2, who in needs:
        if lg is not None and (lt, lg, li, li2 or 0) in mine:
            continue
        if tones and (lt, lg, li, li2 or 0) == SKIN_BIN:
            continue   # (the built-in skin tones collection: no file holds it)
        if lg is None and any((t, x) == (lt, li) for t, _, x in mine3):
            continue
        where = world.has(lt, lg, li, li2 or 0)
        if where is None:
            rep.refuse(f"{who.capitalize()} needs {label(lt)} (ID {li:08X}) that isn't in the package, the game or Downloads.")
        elif where != "game":
            rep.needs_downloads.append((lt, lg, li, where))
        else:
            other = world.replaced(lt, lg, li, li2 or 0)
            if other:
                rep.replaced.append((lt, lg, li, other))


def name_key(name, t):
    """(group, instance, second instance) the game gives a resource called `name` (ccscan's rule; animations end
    in "_anim")."""
    if t == T["ANIM"]:
        m = re.match(r"##0x([0-9a-fA-F]{8})!(.*)$", name.strip())
        group, base = (int(m.group(1), 16), m.group(2)) if m else (None, name)
        data = base.strip().lower().encode("latin1", "replace")
        return group, ccscan.crc24(data) | 0xFF000000, ccscan.crc32_mpeg2(data)
    return ccscan.name_key(name, t)


def _links_of(t, res, name, needs, world, rep):
    """What a material, shape, animation or copied model or mesh node names inside itself."""
    b = res["block"]
    for other in b.get("names", ()) if t in NODE_READERS else ():   # (Phase 4b group 4: a copy's other names)
        kind = next(T[k] for k, end in (("CRES", "_cres"), ("SHPE", "_shpe"), ("GMND", "_gmnd"), ("GMDC", "_gmdc")) if other.lower().endswith(end))
        if not other.lower().startswith(PREFIX + "s2t_"):
            raise Bad(f"The {WHAT[t]} “{name}” names “{other}”, which isn't one of the tracker's own.")
        g, i, i2 = ccscan.name_key(other, kind)
        needs.append((kind, g, i, i2 if g is not None else None, f"the {WHAT[t]} “{name}”"))
    if t == T["TXMT"]:
        tex = [v for k, v in b["props"].items() if k.startswith("stdMatBase") and k.endswith("TextureName")]
        for v in dict.fromkeys(tex + b["textures"]):
            if v and v.lower() not in ("null", "none"):
                g, i, i2 = ccscan.name_key(v, T["TXTR"])
                needs.append((T["TXTR"], g, i, i2 if g is not None else None, f"the material “{name}”"))
    elif t == T["SHPE"]:
        for node in b["items"]:
            g, i, i2 = ccscan.name_key(node, T["GMND"])
            needs.append((T["GMND"], g, i, i2 if g is not None else None, f"the shape “{name}”"))
        for group, mat in b["parts"]:
            if mat and not ccscan.RUNTIME_MATERIAL.search(mat):
                g, i, i2 = ccscan.name_key(mat, T["TXMT"])
                needs.append((T["TXMT"], g, i, i2 if g is not None else None, f"the shape “{name}”"))
    elif t == T["ANIM"]:
        bones = world.skeletons.get(b["skeleton"])
        if bones is None:
            raise Bad(f"The animation “{name}” is for the skeleton “{b['skeleton']}”, which the game hasn't got.")
        for tag, chans in b["targets"]:
            if tag == b["skeleton"]:
                stray = [c for c in chans if c not in bones and c.rsplit("_", 1)[0] not in bones]
                if stray:
                    raise Bad(f"The animation “{name}” moves “{stray[0]}”, a bone the skeleton hasn't got.")


def _signed(v):
    """A property set's whole number as signed (a binary set's "sint" is read as unsigned)."""
    return v - (1 << 32) if v >= 1 << 31 else v


def mmat_entry(props):
    """((object GUID, model name, subset name, object state, state flags), family) of one of the game's object
    recolours, names in lower case, or None if it isn't one in the game's own form."""
    if set(props) != MMAT_KEYS or any(not isinstance(props[k], str) for k in MMAT_TEXT):
        return None
    if any(type(props[k]) is not int for k in MMAT_NUMBERS):
        return None
    return ((props["objectGUID"], props["modelName"].lower(), props["subsetName"].lower(), _signed(props["objectStateIndex"]),
             props["materialStateFlags"]), props["family"].lower())


def mmat_instance(name, guid):
    """(stage 1) The ID an object recolour the tracker makes has: from its material's name and its object, so each is
    tied to them as a part is to its list (and two can never share one)."""
    bare = name[len(PREFIX):] if name.lower().startswith(PREFIX) else name
    return zlib.crc32(("%s_%08x_mmat" % (bare, guid)).encode("latin1", "replace")) | 0x80000000


def _mmat_links(props, needs, world):
    """(stage 1) An object recolour (MMAT) the tracker makes: in the game's own form, for a part of an installed
    object the game itself recolours (the same model, subset and state), never the object's default colour, with a
    colour family of its own and its own material, which must be in the package."""
    model, mat, guid = props.get("modelName"), props.get("name"), props.get("objectGUID")
    if not isinstance(model, str) or not model or not isinstance(mat, str) or not mat:
        raise Bad("An object recolour doesn't say which object and material it's for.")
    if not isinstance(guid, int) or isinstance(guid, bool) or guid not in world.object_guids:
        raise Bad("An object recolour is for an object (GUID) that isn't installed.")
    got = mmat_entry(props)
    if got is None:
        raise Bad("An object recolour has values the game's own don't have.")
    if props["type"] != "modelMaterial" or props["flags"] != 0 or props["creator"] != NO_ONE:
        raise Bad("An object recolour has values the game's own don't have.")
    if props["defaultMaterial"] is not False:
        raise Bad("An object recolour may never be the object's default colour.")
    if not UUID.fullmatch(props["family"]) or props["family"] == NO_ONE:
        raise Bad("An object recolour's colour family isn't one the game reads.")
    if got[1] in world.material_families:
        raise Bad("An object recolour uses one of the game's own colour families.")
    if got[0] not in world.object_materials:
        raise Bad("An object recolour is for a part of the object the game doesn't colour.")
    if not mat.lower().startswith(PREFIX + "s2t_"):
        raise Bad("An object recolour must use its own material.")
    g, i, i2 = ccscan.name_key(model, T["CRES"])
    needs.append((T["CRES"], g, i, i2 if g is not None else None, f"the object recolour for “{model}”"))
    g, i, i2 = ccscan.name_key(mat, T["TXMT"])
    needs.append((T["TXMT"], g, i, i2 if g is not None else None, f"the object recolour for “{model}”"))


# ---------------------------------------------------------------- saved Sims (Studio 0.73b)
# A photo Sim as a saved Sim for the game's SavedSims folder (studio/savedsim.py; rules in studio/README.md, Saved
# Sims). Only check_saved_sim passes one: exactly the 14 records a game premade has, in the file's own group
# 0xFFFFFFFF as every Body Shop saved Sim's are (or, r78, the Sim's own records in a group of its own and the face set
# still 0xFFFFFFFF), each read strictly. The face mesh nodes, model and shape are the
# premade's own, unchanged (their digests come from the game's file, World.add_premades); everything else is checked
# field by field against what every one of the game's premades has (measured on the Legacy copy's 367, 10 Dec).
SAVED = {"AGED": 0xAC598EAC, "FACE_RECORD": 0xCCCEF852}
SAVED_GROUP = 0xFFFFFFFF
OWN_SAVED_GROUPS = (0x7F000000, 0x7FFFFFFF)   # (research r74: a saved Sim written in a group of its own, savedsim.own_group)
PREMADE_KINDS = (T["GMND"], T["CRES"], T["SHPE"])
FACE_SET = (T["CRES"], T["SHPE"], T["GMND"], T["GMDC"], T["TXMT"])   # (r78) always in 0xFFFFFFFF, names and links too
SAVED_KINDS = sorted([SAVED["FACE_RECORD"], SAVED["AGED"], T["3IDR"], T["3IDR"], T["3IDR"], T["GZPS"], T["GMDC"], T["GMDC"],
                      T["GMND"], T["GMND"], T["CRES"], T["SHPE"], T["BINX"], T["TXMT"]])
SAVED_BIN = (0x6C4F359D, 0x0FFEFEFE, 0x0FFE0001, 0)       # the "saved Sims" collection Body Shop files one in
SAVED_STAGES = {2: 1, 4: 2, 8: 3, 16: 4}                   # AGED age flag -> face stage (child, teen, adult, elder)
SAVED_PARTS = {0x10001: "hair", 0x10002: "face", 0x10004: "top", 0x10008: "body", 0x10010: "bottom",
               0x800001: "naked", 0x800002: "naked", 0x800004: "naked", 0x800008: "naked", 0x800010: "naked"}
# (1096) clothes that aren't for every day are under their own kind of wear (the key's high half: swimwear, pyjamas, formal, athletic, outerwear), as the
# game lists its own Sims': a whole set for each such kind (one at most before N3), with hair, face and jewellery the everyday ones, by the same places in the list of parts
SAVED_WEAR = (8, 16, 32, 64, 512, 4096)   # (64, underwear: N3, 2 Jan 2027)
AGED_FIELDS = {"activecat", "age", "creatorid", "eyecolor", "fitness", "gender", "haircolor", "listcnt", "skeletonkeyidx",
               "skincolor", "species", "stretch", "validparts"}
SKIN_FIELDS = {"age": 0, "category": 0, "creator": "00000000-0000-0000-0000-000000000000",
               "family": "00000000-0000-0000-0000-000000000000", "fitness": 0, "flags": 1, "gender": 0, "genetic": 0.0,
               "hairtone": "", "name": "", "numoverrides": 0, "outfit": 2, "resourcekeyidx": 0, "shapekeyidx": 1, "shoe": 0,
               "skintone": "", "species": 1, "type": "skin"}
BINX_FIELDS = {"binidx": 1, "creatorid": "00000000-0000-0000-0000-000000000000", "iconidx": 0, "objectidx": 2,
               "sortindex": None, "stringindex": 0, "stringsetidx": 0}
# every premade's face material has exactly these besides its layers, tones, stage and sex
FACE_MATERIAL = {
    "deprecatedStdMatInvDiffuseCoeffMultiplier": "1", "eyeGizmoEnable": "true", "reflectivity": "0", "stdMatAlphaBlendMode": "none",
    "stdMatAlphaMultiplier": "1.000000", "stdMatAlphaRefValue": "127", "stdMatAlphaTestEnabled": "0",
    "stdMatBaseTextureAddressingU": "tile", "stdMatBaseTextureAddressingV": "tile", "stdMatBaseTextureAlphaReplicate": "0",
    "stdMatBaseTextureEnabled": "true", "stdMatCullMode": "cullClockwise", "stdMatDiffCoef": "1,1,1,1",
    "stdMatEmissiveCoef": "0,0,0", "stdMatEnvCubeBlurFactor": "0.000000", "stdMatEnvCubeCoef": "0,0,0",
    "stdMatEnvCubeLockedToCamera": "0", "stdMatEnvCubeMode": "none", "stdMatFillMode": "solid", "stdMatLayer": "0",
    "stdMatLightingEnabled": "1", "stdMatMinLightRangeHint": "4", "stdMatSpecCoef": "0.099,0.099,0.099", "stdMatSpecPower": "2",
    "stdMatTextureCoordAnimMode": "none", "stdMatTextureCoordAnimNumTiles": "1.000000,1.000000",
    "stdMatTextureCoordTfAnimOrigin": "0.500000,0.500000", "stdMatTextureCoordTfAnimRotSpeed": "0.000000",
    "stdMatTextureCoordTfAnimRotStartEnd": "0.000000,1.000000", "stdMatTextureCoordTfAnimRotWaveform": "triangular",
    "stdMatTextureCoordTfAnimScaleSpeed": "0.000000", "stdMatTextureCoordTfAnimScaleStartEnd": "0.000000,1.000000",
    "stdMatTextureCoordTfAnimScaleWaveform": "triangular", "stdMatTextureCoordTfAnimTransEnd": "0.000000,0.000000",
    "stdMatTextureCoordTfAnimTransSpeed": "0.000000", "stdMatTextureCoordTfAnimTransStart": "0.000000,0.000000",
    "stdMatTextureCoordTfAnimTransWaveform": "triangular", "stdMatTextureCoordTileAnimSpeed": "0.000000",
    "stdMatUntexturedDiffAlpha": "1"}
# the corners each key of the baked face holds (the same in all 367 premades): ages 0-4 and babies (5), LOD 0 and 15
FACE_CORNERS = {**{a | s << 8: 2211 for a in range(5) for s in (0, 1)}, **{5 | s << 8: 2052 for s in (0, 1)},
                **{0xF0000 | a | s << 8: 1335 for a in range(5) for s in (0, 1)}, **{0xF0005 | s << 8: 1176 for s in (0, 1)}}
EMPTY_LIST = 0x43464B4B    # every premade has an empty part list with this number
MAX_FACE_OFFSET = 0.1      # metres a face point may move from the plain head (the game's own stay well inside)
TONE = re.compile(r"0000000([1-5])-0000-0000-0000-000000000000")
# (2428: the twelve lipsticks and eyeshadows that came with Open for Business have a longer name: only those, by name)
LAYER = re.compile(r"[a-z]{2}face-s[1-4]|uuface-[a-z0-9\-]{1,60}|uufaceonlynewmakeup-(?:lip-(?:alwaysamber|drenchedp|greenice|heathermoon|orangeice)"
                   r"|eyeshadow-(?:pinkfade|silverfade|nburgundy|ngreen|npink|npurple|nsilver))")
# (short sitting, 16 Dec) the face details layer the tracker made for a photo Sim (Make for the game's make-up,
# "##0x<group>!s2t_..."): allowed after the skin layer only when its texture is in a file in the tracker's own
# made folder in Downloads (dbpf_write.FOLDER), never any other custom content
MADE_LAYER = re.compile(r"##0x[0-9a-f]{8}!s2t_[a-z0-9_\-]{1,80}")
MADE_DIR = "Sims 2 Tracker made"
# (8.44, the owner's OUTSTANDING item 25) a photo Sim's custom looks in the game: eye colour, brows, facial hair,
# make-up and skin tone from Downloads or made in Studio, by their own texture layers and families. Off,
# only the two kinds above get through. On, a custom layer must name its group, and that very texture (type, group and
# both IDs) must be in Downloads. Each is counted in what the Sim needs from Downloads. On since 8.44, after the Legacy copy's
# sitting on 22 Dec 2026 (into_the_game._custom_looks). CUSTOM_HAIR is the same for a custom hair colour (its own hairtone), with hair from Downloads in it; elders
# stay grey. Its own switch, on since the Legacy copy's sitting on 28 Dec 2026 (caramel hair from Downloads, moved in, saved and loaded).
CUSTOM_LOOKS = True
CUSTOM_HAIR = True
CUSTOM_LAYER = re.compile(r"##0x(?!ffffffff!)[0-9a-f]{8}![!#-;=?-{}~]{1,120}")   # (printable, no spaces, quotes, < > or |)


def premade_part(d, group):
    """The digest a premade's mesh node, model or shape has once moved to a saved Sim's own group (its name carries
    the group as text: savedsim.make makes the same change)."""
    import hashlib
    return hashlib.sha256(bytes(d).replace(("0x%08x" % group).encode(), b"0xffffffff")).hexdigest()


def check_saved_sim(raw, world):
    """Report on a saved Sim package (bytes) against `world`. Never raises for a bad file."""
    rep = Report()
    try:
        _check_saved_sim(raw, world, rep)
    except Bad as e:
        rep.refuse(str(e))
    except (struct.error, ValueError, IndexError, KeyError, TypeError, OverflowError, MemoryError, RecursionError, AttributeError) as e:
        rep.refuse(f"The package couldn't be read ({type(e).__name__}).")
    return rep


def check_saved_sim_file(path, world):
    rep = Report()
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_PACKAGE + 1)
    except OSError as e:
        rep.refuse(f"The file couldn't be read: {why(e)}.")
        return rep
    return check_saved_sim(raw, world)


def _binary_props(d, what, keys):
    """A binary property set (as Body Shop writes saved Sims) with exactly these keys, each value of one kind."""
    if d[:4] != b"\xe0\x50\xe7\xcb":
        raise Bad(f"The {what} isn't a property set as Body Shop writes one.")
    p = read_cpf(d, what)
    if set(p) != set(keys):
        raise Bad(f"The {what} doesn't have the fields the game's own have.")
    return p


def _guid(v, what):
    if not isinstance(v, str) or not GUID.fullmatch(v) or v == "00000000-0000-0000-0000-000000000000":
        raise Bad(f"The {what} has no proper ID.")
    return v


def _sg_name(name, t, pattern, i, i2, what, own=0xFFFFFFFF):
    """A saved Sim's scene-graph name: "#0xffffffff!" (r78: never the Sim's own group, which drew no face) then the
    premades' own name; the IDs as the game works them out."""
    printable(name, what)
    if not name.startswith("#0x%08x!" % own) or not re.fullmatch(pattern, name[12:]):
        raise Bad(f"The {what} “{name}” isn't named the way the game's own saved Sims are.")
    if ccscan.name_key(name[12:], t)[1:] != (i, i2):
        raise Bad(f"The {what} “{name}” has an ID that doesn't match its name.")
    return name[12:]


def _check_saved_sim(raw, world, rep):
    if not isinstance(raw, (bytes, bytearray)):
        raise Bad("That isn't a file's contents.")
    raw = bytes(raw)
    entries = read_header(raw)
    if not world.game_read:
        raise Bad("The game's own files couldn't be read, so the tracker can't check what this Sim wears.")
    if not world.downloads_read:
        raise Bad("The Downloads folder couldn't be read, so the tracker can't check what this Sim wears.")
    _unreadable(world, "check what this Sim wears")
    if not world.premade_parts:
        raise Bad("The game's own Sims couldn't be read, so the tracker can't check this Sim's face pieces.")
    from studio import worn
    # (656) six more records for each piece of glasses or jewellery, checked apart (worn.check); none allowed otherwise
    pieces = (len(entries) - len(SAVED_KINDS)) // len(worn.RECORDS)
    jewel = pieces + any(x.get("necklace") for x in world.worn)   # (P7: a necklace has no records; worn.necklace_worn checks it)
    if not 0 <= pieces <= worn.MAX_PIECES or sorted(e[0] for e in entries) != sorted(SAVED_KINDS + list(worn.RECORDS) * pieces):
        raise Bad("The package doesn't hold exactly the records a saved Sim has.")
    # (r74, r78) FFFFFFFF as Body Shop's, or the Sim's own records in a group of its own, its description's
    own = next((e[1] for e in entries if e[0] == SAVED["AGED"]), SAVED_GROUP)
    if own != SAVED_GROUP and not OWN_SAVED_GROUPS[0] <= own <= OWN_SAVED_GROUPS[1]:
        raise Bad("The saved Sim isn't in a group of its own.")
    for t, g, i, i2, _, _ in entries:
        if g != (SAVED_GROUP if t in FACE_SET else own):
            raise Bad(f"{label(t).capitalize()} isn't in the saved Sim's own group.")
        if i2 and t not in RCOL_TYPES:
            raise Bad(f"{label(t).capitalize()} has a second instance number; the game's own have none.")
        if world.has(t, g, i, i2) == "game":
            raise Bad(f"{label(t).capitalize()} has the same ID as one of the game's own: it would replace it.")
    seen, comp, has2 = dbpf.read_index(lambda o, n: raw[o:o + n], len(raw))
    if comp or not has2 or sorted(seen) != sorted(entries):
        raise Bad("The tracker's own package reader sees this file differently.")
    data = {}
    for t, g, i, i2, off, size in entries:
        data.setdefault(t, []).append(((i, i2), raw[off:off + size]))
    keys = {e[:4] for e in entries}

    def only(t, i, what):
        got = [d for (ii, jj), d in data[t] if (ii, jj) == (i, 0)]
        if not got:
            raise Bad(f"The saved Sim has no {what} where the game looks for it.")
        return got[0]

    # the Sim: age, sex, tones, eyes and the parts they wear
    aged = only(SAVED["AGED"], 1, "description (AGED)")
    said = read_cpf(aged, "Sim's description") if aged[:4] == b"\xe0\x50\xe7\xcb" else {}
    n = said.get("listcnt")
    kinds = {int(x) >> 16 for k in range(min(n, 12 + 5 * len(SAVED_WEAR)) if type(n) is int else 0) if isinstance(x := said.get(f"lk{k}"), str) and re.fullmatch(r"[1-9]\d{0,9}", x)}
    special = kinds & set(SAVED_WEAR)   # (N3: one whole set of clothes for each)
    if type(n) is not int or not 3 <= n <= 12 + 5 * len(special):
        raise Bad("The Sim's description doesn't say what they wear.")
    both = {str(x | kind << 16): x | 0x10000 for kind in (1, *special) for x in (2, worn.K_JEWEL & 0xFFFF)}   # (face and jewellery, everyday and special)
    # (656) one part a place, but the face, which has one more for each piece they wear, and jewellery's own place
    many = {k: 1 + pieces if both[said.get(f"lk{k}")] == 0x10002 else jewel for k in range(n)
            if jewel and said.get(f"lk{k}") in both and said.get(f"ls{k}") != "1"}
    many = {k: int(said[f"ls{k}"]) if str(said.get(f"ls{k}")) in [str(x) for x in range(2, most + 1)] else 1 for k, most in many.items()}
    listed = {f"{x}{k}" for k in range(n) for x in ("lk", "ls")} | {f"le{k}_{j}" for k in range(n) for j in range(many.get(k, 1))}
    a = _binary_props(aged, "Sim's description", AGED_FIELDS | listed)
    stage = SAVED_STAGES.get(a["age"]) if type(a["age"]) is int else None
    if stage is None or a["gender"] not in (1, 2) or type(a["gender"]) is not int:
        raise Bad("The Sim's description is for an age or sex Studio doesn't make.")
    if (a["species"], a["activecat"], a["fitness"], a["validparts"], a["skeletonkeyidx"], a["creatorid"]) != \
            (1, 1, 0, 65535, 2, "00000000-0000-0000-0000-000000000000") or any(type(a[k]) is not int for k in ("species", "activecat", "fitness", "validparts", "skeletonkeyidx")):
        raise Bad("The Sim's description has settings the game's own Sims don't.")
    if type(a["stretch"]) is not float or abs(a["stretch"] - (0.94 if stage == 2 else 1.0)) > 1e-6:
        raise Bad("The Sim's description has a height the game doesn't give that age.")
    hair_tone, skin_tone = TONE.fullmatch(str(a["haircolor"])), TONE.fullmatch(str(a["skincolor"]))
    # (17 Dec 2026) a skin tone made in Studio: its family, allowed only with its face layer in a file the tracker made
    made_skin = skin_tone is None and GUID.fullmatch(str(a["skincolor"])) is not None
    own_hair = CUSTOM_LOOKS and CUSTOM_HAIR and hair_tone is None and a["age"] != 16 and GUID.fullmatch(str(a["haircolor"])) is not None
    if not (hair_tone or own_hair) or not (skin_tone or made_skin) or (skin_tone and skin_tone.group(1) == "5"):
        raise Bad("The Sim's description has a hair or skin colour the game doesn't have.")
    if not own_hair and (a["age"] == 16) != (hair_tone.group(1) == "5"):   # (r82: every game elder's hair is grey, and only theirs)
        raise Bad("The Sim's description gives them a hair colour the game doesn't give their age.")
    eye = _guid(a["eyecolor"], "Sim's eye colour")
    aside = {}   # (656: {(type, instance, instance2): bytes} of their glasses and jewellery; the rest is read as if there were none)
    for k in range(1, pieces + 1):
        for t, i, i2 in [(t, *worn._key(x, t)) for t, x in worn.piece_names(stage, k).items()] + [(T["GZPS"], k + 1, 0), (T["3IDR"], k + 1, 0)]:
            aside.update({(t, i, i2): d for at, d in data[t] if at == (i, i2)})
            data[t] = [x for x in data[t] if x[0] != (i, i2)]
    if sorted(t for t, v in data.items() for _ in v) != SAVED_KINDS:
        raise Bad("The Sim's glasses or jewellery don't have the pieces the game's own have.")
    wear, where_at, again, dressed = [], {}, {k: set() for k in special}, {k: [] for k in special}
    for k in range(n):
        lk, ls, first = a[f"lk{k}"], a[f"ls{k}"], 3 + len(wear)
        le = [a[f"le{k}_{j}"] for j in range(many.get(k, 1))]
        if not isinstance(lk, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", lk):
            raise Bad("The Sim's description lists what they wear in a way the game's own don't.")
        if (kind := int(lk) >> 16) in special:
            part = int(lk) & 0xFFFF
            if part in (1, 2, worn.K_JEWEL & 0xFFFF):   # (their everyday hair, face and jewellery once more)
                same = 0x10000 | part
                if part in again[kind] or same not in where_at or [type(x) for x in le] != [int] * len(le) or ls != str(len(le)) \
                        or le != list(range(where_at[same], where_at[same] + wear.count(same))):
                    raise Bad("The Sim's description doesn't give them the same hair, face and jewellery in all they wear.")
                again[kind].add(part)
                continue
            if part not in (4, 8, 16) or part in dressed[kind] or le != [first] or type(le[0]) is not int or ls != "1":
                raise Bad("The Sim's description lists what they wear in a way the game's own don't.")
            dressed[kind].append(part)
            wear.append(int(lk))
            continue
        if any(type(x) is not int for x in le) or le != list(range(first, first + len(le))) \
                or int(lk) not in SAVED_PARTS and not (jewel and int(lk) == worn.K_JEWEL) or int(lk) in where_at or ls != str(len(le)):
            raise Bad("The Sim's description lists what they wear in a way the game's own don't.")
        where_at[int(lk)] = first
        wear += [int(lk)] * len(le)
    if wear.count(0x10002) != 1 + pieces:
        raise Bad("The Sim's description doesn't list their glasses and jewellery beside their face.")
    if any(sorted(dressed[k]) not in ([8], [4, 16]) or again[k] != {1, 2} | ({worn.K_JEWEL & 0xFFFF} if worn.K_JEWEL in where_at else set()) for k in special):
        raise Bad("The Sim's description doesn't give them one whole set of clothes of another kind.")
    kinds = [SAVED_PARTS[x] for x in where_at if x != worn.K_JEWEL]
    if kinds.count("hair") != 1 or kinds.count("face") != 1 or \
            not (kinds.count("body") == 1 and "top" not in kinds and "bottom" not in kinds or
                 kinds.count("body") == 0 and kinds.count("top") == 1 and kinds.count("bottom") == 1):
        raise Bad("The Sim's description doesn't give them hair, a face and one set of clothes.")
    refs = read_idr(only(T["3IDR"], 1, "list of parts"))
    if len(refs) != 3 + len(wear):
        raise Bad("The Sim's list of parts doesn't match their description.")
    cres = (T["CRES"], SAVED_GROUP) + data[T["CRES"]][0][0]
    if tuple(refs[0]) != cres or tuple(refs[1]) != (0, 0, 0, 0) or refs[2][0] != T["CRES"] or refs[2][1] in (SAVED_GROUP, own):
        raise Bad("The Sim's list of parts doesn't start as the game's own Sims' do.")
    mine = [(T["GZPS"], own, k + 1, 0) for k in range(1 + pieces)]
    jewels = [tuple(r) for x, r in zip(wear, refs[3:]) if x == worn.K_JEWEL]
    if [tuple(r) for x, r in zip(wear, refs[3:]) if x == 0x10002] != mine:
        raise Bad("The Sim's face isn't their own skin part.")
    for x, r in zip(wear, refs[3:]):
        if x in (0x10002, worn.K_JEWEL):   # (their own just now; jewellery below, with its pieces)
            continue
        elif r[0] != T["GZPS"] or r[1] in (SAVED_GROUP, own) or r[3] != 0:
            raise Bad("The Sim wears a part that isn't one of the game's or Downloads' own.")
    if own_hair and world.has(*refs[where_at[0x10001]]) in (None, "game"):
        raise Bad("The Sim's description has a hair colour of its own, but their hair isn't from Downloads.")
    for r in refs[2:]:
        if tuple(r) not in mine:
            where = world.has(*r)
            if where is None:
                rep.refuse(f"The Sim wears {label(r[0])} (ID {r[2]:08X}) that isn't in the game or Downloads.")
            elif where != "game":
                rep.needs_downloads.append((r[0], r[1], r[2], where))
    # their skin part
    skin = _binary_props(only(T["GZPS"], 1, "skin part"), "skin part", SKIN_FIELDS)
    for k, v in SKIN_FIELDS.items():
        if k in ("age", "gender", "hairtone", "skintone"):
            continue
        if skin[k] != v or type(skin[k]) is not type(v):
            raise Bad("The Sim's skin part has settings the game's own Sims' don't.")
    if (skin["age"], skin["gender"], skin["hairtone"], skin["skintone"]) != (a["age"], a["gender"], a["haircolor"], a["skincolor"]):
        raise Bad("The Sim's skin part doesn't match their description.")
    on = [worn.check(aside, k, stage, world, skin) for k in range(1, pieces + 1)]
    for m in {m for x in on for m in x.get("made") or ()}:   # (P3: a colour made in Make for the game, whose material is in a file the tracker made)
        key = ccscan.name_key(m, T["TXMT"])
        where = world.has(T["TXMT"], *key) if key[0] == GROUP else None
        if not where or where == "game" or os.path.dirname(where.replace("/", "\\")).lower() != MADE_DIR.lower():
            raise Bad("The Sim's glasses or jewellery are in a colour that isn't in a file the tracker made.")
        rep.needs_downloads.append((T["TXMT"], GROUP, key[1], where))
    own_jewels = [x["key"] for x in on if x["jewellery"]]
    neck = worn.necklace_worn(jewels[len(own_jewels):], a, world)
    if own_jewels != jewels[:len(own_jewels)]:
        raise Bad("The Sim's description doesn't list the jewellery they wear.")
    # the face meshes, their nodes, the model and the shape
    names = {}
    for t, pattern in ((T["GMDC"], r"age[0-4]_0(LOD15)?_gmdc"), (T["GMND"], r"age[0-4]_0(LOD15)?_gmnd"),
                       (T["CRES"], r"age[0-4]_0_cres"), (T["SHPE"], r"age[0-4]_00_shpe")):
        for (i, i2), d in data[t]:
            if t in PREMADE_KINDS:
                if premade_part(d, SAVED_GROUP) not in world.premade_parts:
                    raise Bad(f"The saved Sim's {WHAT[t]} isn't one of the game's own Sims', unchanged.")
                name = sg_name_of(d, t)
            else:
                res = read_rcol(d, t)
                name = res["name"]
                if res["links"]:
                    raise Bad(f"The saved Sim's {WHAT[t]} links to something the game's own don't.")
            base = _sg_name(name, t, pattern, i, i2, WHAT[t])
            if int(base[3]) != stage:
                raise Bad(f"The saved Sim's {WHAT[t]} is for another age.")
            names[(t, base)] = (i, i2)
    if len(names) != 6:
        raise Bad("The saved Sim has two face pieces of one name.")
    shape = read_rcol(data[T["SHPE"]][0][1], T["SHPE"])["block"]
    if sorted(shape["items"]) != sorted(f"#0xffffffff!age{stage}_0{x}_gmnd" for x in ("", "LOD15")) or len(shape["parts"]) != 1:
        raise Bad("The saved Sim's face shape doesn't draw its own face pieces.")
    for (i, i2), d in data[T["GMND"]] + data[T["CRES"]]:
        g, li, li2, lt = struct.unpack_from("<4I", d, 8)
        if g != SAVED_GROUP or (lt, SAVED_GROUP, li, li2) not in keys:   # (r78: own-group links crashed the Sim Bin)
            raise Bad("A saved Sim's face piece links to something outside the file.")
    # the face's material
    (mi, mi2), md = data[T["TXMT"]][0]
    mat = read_rcol(md, T["TXMT"])
    mname = _sg_name(mat["name"], T["TXMT"], r"ss_customFace_0x[0-9a-f]{8}_[0-5]_[01]_cmpm_txmt", mi, mi2, "material")
    if shape["parts"][0] != ("face", mname[:-5].lower()) or mat["links"]:
        raise Bad("The saved Sim's face shape doesn't use its own material.")
    m, p = mat["block"], mat["block"]["props"]
    if m["kind"] != "SimSkin" or any(p.get(k) != v for k, v in FACE_MATERIAL.items()):
        raise Bad("The saved Sim's face material has settings the game's own Sims' don't.")
    try:
        layers_n, over_n = int(p.get("numTexturesToComposite", "")), int(p.get("cafNumOverlays", ""))
    except ValueError:
        raise Bad("The saved Sim's face material doesn't say how many layers it has.") from None
    if not 2 <= layers_n <= 12 or not 1 <= over_n < layers_n + pieces + bool(neck):
        raise Bad("The saved Sim's face material has too many or too few layers.")
    layers = [p.get(f"baseTexture{k}", "") for k in range(layers_n)]
    overlays = [p.get(f"cafOverlay{k}", "") for k in range(over_n)]
    want = set(FACE_MATERIAL) | {"numTexturesToComposite", "cafNumOverlays", "cafSkinTone", "cafHairTone", "compositeBaseTextureName",
                                 "paramAge", "paramGender", "stdMatBaseTextureName"} | {f"baseTexture{k}" for k in range(layers_n)} | \
        {f"cafOverlay{k}" for k in range(over_n)}
    if set(p) != want:
        raise Bad("The saved Sim's face material doesn't have the fields the game's own have.")
    custom = lambda x: CUSTOM_LOOKS and CUSTOM_LAYER.fullmatch(x)   # noqa: E731
    if not (MADE_LAYER.fullmatch(layers[0]) or custom(layers[0]) if made_skin else LAYER.fullmatch(layers[0])) \
            or not all(LAYER.fullmatch(x) or MADE_LAYER.fullmatch(x) or custom(x) for x in layers[1:]) \
            or not made_skin and (not layers[0].endswith("-s" + skin_tone.group(1)) or LAYER.fullmatch(layers[0]).group(0).startswith("uu")):
        raise Bad("The saved Sim's face material has a layer the game's own faces don't use.")
    if not all(x.endswith(",") and GUID.fullmatch(x[:-1]) for x in overlays) or overlays != sorted(set(overlays)) or eye + "," not in overlays:
        raise Bad("The saved Sim's face material lists its layers' families in a way the game's own don't.")
    if any(x["family"] + "," not in overlays for x in on + ([neck] if neck else [])):
        raise Bad("The saved Sim's face material doesn't name the glasses or jewellery they wear.")
    if (p["stdMatBaseTextureName"], p["compositeBaseTextureName"], p["cafSkinTone"], p["cafHairTone"], p["paramAge"], p["paramGender"]) != \
            (layers[0], "_".join(x.replace("-", "_") for x in layers) + "-diffuse", a["skincolor"], a["haircolor"], str(stage), "1" if a["gender"] == 1 else "0") \
            or m["textures"] != [layers[0], p["compositeBaseTextureName"]]:
        raise Bad("The saved Sim's face material doesn't match their description.")
    for x in layers:
        g, i, i2 = ccscan.name_key(x, T["TXTR"])
        where = world.has(T["TXTR"], None, i)
        if custom(x):   # (the very texture its name says, so no other file's of the same name can stand in for it)
            exact = world.has(T["TXTR"], g, i, i2)
            if exact in (None, "game"):
                rep.refuse(f"The saved Sim's face uses the texture “{x}”, which isn't in Downloads.")
            elif not MADE_LAYER.fullmatch(x):
                rep.needs_downloads.append((T["TXTR"], g, i, exact))
        elif MADE_LAYER.fullmatch(x):
            if not where or where == "game" or os.path.dirname(where.replace("/", "\\")).lower() != MADE_DIR.lower():
                rep.refuse(f"The saved Sim's face uses the texture “{x}”, which isn't in a file the tracker made.")
        elif where != "game":
            rep.refuse(f"The saved Sim's face uses the texture “{x}”, which isn't one of the game's own.")
    # filed as Body Shop files a saved Sim
    (bi, bi2), bd = data[T["BINX"]][0]
    bx = _binary_props(bd, "catalogue entry", BINX_FIELDS)
    if bi2 or any(v is not None and (bx[k] != v or type(bx[k]) is not type(v)) for k, v in BINX_FIELDS.items()) \
            or type(bx["sortindex"]) is not int or bx["sortindex"] > 1000:
        raise Bad("The saved Sim's catalogue entry isn't filed as Body Shop files a saved Sim.")
    if [tuple(r) for r in read_idr(only(T["3IDR"], bi, "catalogue entry's list"))] != [(0, 0, 0, 0), SAVED_BIN, (SAVED["AGED"], own, 1, 0)]:
        raise Bad("The saved Sim's catalogue entry isn't filed as Body Shop files a saved Sim.")
    other = [(i, d) for (i, i2), d in data[T["3IDR"]] if i not in (1, bi)]
    if len(other) != 1 or other[0][0] != EMPTY_LIST or read_idr(other[0][1]):
        raise Bad("The saved Sim has a list of parts the game's own Sims don't.")
    # the baked face (last: the biggest): the game's own layout, every key, every corner, nothing far off
    _check_face_record(only(SAVED["FACE_RECORD"], 1, "face record"))
    for k in keys:
        rep.resources.append({"type": k[0], "group": k[1], "instance": k[2], "instance2": k[3], "name": None, "kind": NAMES.get(k[0], "%08X" % k[0])})


def sg_name_of(d, t):
    """The name of a premade's mesh node or model (after its cSGResource)."""
    k = d.find(s7_bytes("cSGResource") + struct.pack("<2I", 0, 2))
    if k < 0:
        raise Bad(f"The saved Sim's {WHAT[t]} has no name.")
    r = R(d, WHAT[t])
    r.o = k + 12 + 8
    return r.s7()


def _check_face_record(face):
    """A saved Sim's baked face (0xCCCEF852): every key the game writes with each face's own number of corners,
    every offset a real number within MAX_FACE_OFFSET, every texture place in range, and the vectors pooled the way
    the game's writer pools them (ts2gen.lxnr.build: in order of first use, no two within 1e-4 on every axis), so
    the bytes are the ones the game itself would write for that face."""
    from ts2gen import lxnr
    import collections
    r = R(face, "face record")
    ver, n = r.take("2I")
    if ver not in (4, 5) or n != len(FACE_CORNERS):
        raise Bad("The Sim's face record isn't laid out as the game's own are.")
    keys = [r.u32() for _ in range(n)]
    if set(keys) != set(FACE_CORNERS) or r.u32() != lxnr.TAG_KEYE:
        raise Bad("The Sim's face record isn't laid out as the game's own are.")
    k = r.u16()
    pool = [r.floats(3) for _ in range(k)]
    if r.u32() != lxnr.TAG_MSTR:
        raise Bad("The Sim's face record isn't laid out as the game's own are.")
    first, offset_at, uv_at = 0, set(), set()
    for key in keys:
        c = r.u16()
        if c != 2 * FACE_CORNERS[key]:
            raise Bad("The Sim's face record has a face with the wrong number of corners.")
        idx = r.take("%dH" % c) if c > 1 else (r.u16(),)
        for j, x in enumerate(idx):
            if x > first:
                raise Bad("The Sim's face record isn't written the way the game writes one.")
            if x == first:
                first += 1
            (uv_at if j & 1 else offset_at).add(x)
    if r.u32() != lxnr.TAG_DATA:
        raise Bad("The Sim's face record isn't laid out as the game's own are.")
    r.end()
    if first != k:
        raise Bad("The Sim's face record isn't written the way the game writes one.")
    for x in offset_at:
        if any(abs(v) > MAX_FACE_OFFSET for v in pool[x]):
            raise Bad("The Sim's face record moves a point further than the game's own faces do.")
    for x in uv_at:
        u, v, z = pool[x]
        if z != 0 or not (-1 <= u <= 2 and -1 <= v <= 2):
            raise Bad("The Sim's face record has a texture place the game's own faces don't.")
    tol, grid = 1e-4, collections.defaultdict(list)
    for x, p in enumerate(pool):
        cell = tuple(int(round(v / tol)) for v in p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for y in grid.get((cell[0] + dx, cell[1] + dy, cell[2] + dz), ()):
                        q = pool[y]
                        if all(abs(q[a] - p[a]) < tol for a in range(3)):
                            raise Bad("The Sim's face record isn't written the way the game writes one.")
        grid[cell].append(x)


# ---------------------------------------------------------------- (Phase 6) lots for the game's lot bin
# A made lot (studio/lots.py) goes into the game's LotCatalog folder, so it isn't checked against the game's index as
# Downloads files are: it's checked against the game's own lot template it was made from. Every part the template has
# must be there with the same bytes (nothing of the game's is changed or left out), and the only parts of its own are
# the ones every bin lot has (lots.py): its lot definition (the template's, with the bin's flag, a name and a
# description), the empty token list, 0xCD8B6498 and its five plan pictures.
MAX_LOT_PICTURE = 256 << 10


def _jpeg_ok(d, w, h):
    """A plain baseline JPEG of w x h, as jpegflat writes: start and end markers, one frame, every segment whole."""
    if d[:2] != b"\xff\xd8" or d[-2:] != b"\xff\xd9" or len(d) > MAX_LOT_PICTURE:
        return False
    o, frame, scan = 2, None, False
    while o + 4 <= len(d):
        if d[o] != 0xFF:
            return False
        m, n = d[o + 1], struct.unpack_from(">H", d, o + 2)[0]
        if n < 2 or o + 2 + n > len(d) or m not in (0xE0, 0xDB, 0xC0, 0xC4, 0xDA):
            return False
        if m == 0xC0:
            if frame is not None or n != 17:
                return False
            frame = struct.unpack_from(">BHHB", d, o + 4)
        if m == 0xDA:
            scan = True
            break
        o += 2 + n
    return scan and frame == (8, h, w, 3)


def _check_made_object(raw, world, entries, rep):
    """(Phase 6 stage 5) A made table: studio/measured.check against the game's own files the server gave the world
    (World.allow_objects), each of its files then also a clash-free key of its own."""
    from studio import measured
    objects, scene = world.made_objects
    try:
        measured.check(raw, world, objects, scene)
    except measured.MeasuredError as e:
        raise Bad("The made table isn't as the tracker makes it: %s." % e) from None
    for t, g, i, i2, _o, _n in entries:
        # (audit 20 Dec) its model, mesh, materials and textures in the tracker's group are found by name, in any group,
        # so they're checked as every made resource is (World.clash); its object files keep their own group's numbers
        where = world.clash(t, i) if g == GROUP else world.has(t, g, i, i2)
        if where:
            raise Bad(f"{label(t).capitalize()} has the same ID as " + ("one of the game's own." if where == "game" else f"one in “{where}” in Downloads."))
        rep.resources.append({"type": t, "group": g, "instance": i, "instance2": i2, "kind": label(t)})


def check_lot(raw, source):
    """Report on a made lot (bytes) against `source`, the parts of the game's lot template it was made from
    ([(type, group, instance, instance2, bytes)], lots.template_parts). Never raises for a bad file."""
    rep = Report()
    try:
        _check_lot(raw, source, rep)
    except Bad as e:
        rep.refuse(str(e))
    except (struct.error, ValueError, IndexError, KeyError, TypeError, OverflowError, MemoryError, RecursionError, AttributeError) as e:
        rep.refuse(f"The lot couldn't be read ({type(e).__name__}).")
    return rep


def check_lot_file(path, source):
    rep = Report()
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_PACKAGE + 1)
    except OSError as e:
        rep.refuse(f"The file couldn't be read: {why(e)}.")
        return rep
    return check_lot(raw, source)


def names_in(parts):
    """Whether a set of lot part keys has a bin lot's name list."""
    from studio import lots
    return any(k[:3] == (lots.T_STRINGS, lots.GROUP, lots.NAME_LIST) for k in parts)


def _check_lot(raw, source, rep):
    from studio import lots
    if not isinstance(raw, (bytes, bytearray)):
        raise Bad("That isn't a file's contents.")
    raw = bytes(raw)
    entries = read_header(raw)
    src = {p[:4]: p[4] for p in source or ()}
    src_defs = [k for k in src if k[0] == lots.T_LOTDEF]
    if len(src_defs) != 1 or names_in(src) or any(k[0] in (lots.T_CLST, lots.T_TOKENS, lots.T_BINMARK, lots.T_PICTURE) for k in src):
        raise Bad("The game's lot template it was made from couldn't be read.")
    own = {(lots.T_TOKENS, lots.GROUP, 1, 0): lots.TOKENS, (lots.T_BINMARK, lots.GROUP, 0, 0): lots.BINMARK}
    names = (lots.T_STRINGS, lots.GROUP, lots.NAME_LIST, 0)   # (the name list: checked against the definition's name)
    pictures = {(lots.T_PICTURE, lots.GROUP, k, 0) for k in lots.PICTURES}
    from studio import lottotals, lotwalls
    built_keys = {(t, lots.GROUP, i) for t, i in lotwalls.CHANGED}
    built = False
    from studio import lotthings
    whole = {(t, g, i, i2): raw[off:off + size] for t, g, i, i2, off, size in entries}
    before = dict(whole)
    try:   # (Phase 6 stage 4: things copied from the game's bin lots, checked on their own and then set aside)
        from studio import lotflights, lotsteps, lotversion
        same_version, src = src, lotversion.source_for(whole, src)   # (8.46: a lot brought up to the game's newest version)
        whole, flights = lotflights.strip(whole, src)   # (8.47: stairs built step by step, put on last of all)
        whole, steps = lotsteps.strip(whole, src)   # (8.45: a foundation's porch steps, put on after the things)
        whole, things = lotthings.strip_things(whole, src)
        things = things + steps + flights
        if src is not same_version and not things:
            raise lotthings.Bad("it's been brought up to a newer version for nothing on it")
    except (lotthings.Bad, lots.LotError) as e:
        raise Bad(f"What's on the lot isn't as the tracker puts it there: {e}.")
    from studio import lotmodel
    try:   # (8.44: how it looks from the neighbourhood, worked out again from its walls and roofs, then set aside)
        whole, model = lotmodel.strip(whole, src)
    except lotmodel.Untried as e:   # (1291: one made before such houses were refused isn't damaged)
        raise Bad(f"This lot can't go in the game: {e.why}.")
    except lots.LotError as e:
        raise Bad(f"What the lot looks like from the neighbourhood isn't as the tracker makes it: {e}.")
    for k in sorted(things) + sorted(model):
        rep.resources.append({"type": k[0], "group": k[1], "instance": k[2], "instance2": k[3], "name": None, "kind": "THING" if k in things else "MODEL"})
    got = {}
    for t, g, i, i2, off, size in entries:
        k = (t, g, i, i2)
        if k in things or k in model and k not in src:
            continue
        d = whole[k]
        got[k] = d
        if g != lots.GROUP:
            raise Bad("A part of the lot isn't in the group the game's lots use.")
        if k in src and k[0] != lots.T_LOTDEF:
            if d == src[k]:
                kind = "PART"
            elif k == lottotals.KEY:
                kind = "VALUE"            # (8.45: what the lot is worth, checked below with lottotals.check)
            elif k[:3] in built_keys:
                kind = "BUILT"            # (stage 2b: walls, floors and rooms, checked below with lotwalls.check_built)
                built = True
            else:
                raise Bad("A part copied from the game's lot template isn't the same as the game's.")
        elif k in own:
            if d != own[k]:
                raise Bad("The lot's bin records aren't the ones the game's own bin lots have.")
            kind = "BIN"
        elif k == names:
            kind = "BIN"
        elif k in pictures:
            if not _jpeg_ok(d, lots.PICTURE_SIDE, lots.PICTURE_SIDE):
                raise Bad("A picture of the lot isn't a %d by %d JPEG as the lot bin's own are." % (lots.PICTURE_SIDE, lots.PICTURE_SIDE))
            kind = "PICTURE"
        elif k == src_defs[0]:
            kind = "LOT"
        else:
            raise Bad("The lot has a part the game's lot template doesn't, which the tracker never adds.")
        rep.resources.append({"type": t, "group": g, "instance": i, "instance2": i2, "name": None, "kind": kind})
    missing = (set(src) | set(own) | pictures | {names}) - set(got)
    if missing:
        raise Bad("The lot is missing a part the game's lots have.")
    try:
        mine, theirs = lots.read_def(got[src_defs[0]]), lots.read_def(src[src_defs[0]])
        lots.check_words(mine["name"].decode("ascii"), mine["description"].decode("ascii"))
    except (lots.LotError, UnicodeDecodeError) as e:
        raise Bad(f"The lot's definition isn't one the tracker writes ({why(e)}).")
    if lots.def_bytes(mine) != got[src_defs[0]]:
        raise Bad("The lot's definition has bytes after its last field.")
    same = {k: v for k, v in theirs.items() if k not in ("name", "description", "flags")}
    if {k: mine[k] for k in same} != same or mine["flags"] != theirs["flags"] | (lots.FLAG_HOUSE if built else 0):
        raise Bad("The lot's definition changes more than its name, description and whether it has a house.")
    if built:
        try:
            built_on = lotwalls.check_built(got, src)
        except lots.LotError as e:
            raise Bad(f"What's built on the lot isn't as the tracker builds it: {e}.")
        if not built_on:
            raise Bad("The lot has a level added but nothing built on it.")
    if lottotals.KEY in src and got[lottotals.KEY] != src[lottotals.KEY]:
        try:
            version = lotthings.read_objm(before[(lotthings.T_OBJM, lots.GROUP, 1, 0)])["version"]
            values = [lotthings.field(before[k], lotthings.read_state(before[k], version), lotthings.F_VALUE) for k in things if k[0] in lotthings.STATES]
            floor = lotwalls.read_array(got[(lotwalls.T_ARRAY, lots.GROUP, 0, 0)])["cells"]
            walls = len(lotwalls.read_layer(got[(lotwalls.T_LAYER, lots.GROUP, lotwalls.LAYER, 0)])["rows"])
            lottotals.check(got[lottotals.KEY], src[lottotals.KEY], values,
                            sum(r[1] == lotwalls.WALL_TYPE for r in lotwalls.read_layer(got[(lotwalls.T_LAYER, lots.GROUP, lotwalls.LAYER, 0)])["rows"]),
                            sum(c != bytes(8) for c in floor) + walls)
        except (lots.LotError, lotthings.Bad, KeyError, struct.error) as e:
            raise Bad(f"The lot's value isn't as the tracker works it out: {why(e)}.")
    if got[names] != lots.name_list(mine["name"]):
        raise Bad("The lot's name list isn't its name in the form the game's own bin lots have.")
