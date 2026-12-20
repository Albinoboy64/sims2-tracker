"""Sims 2 Tracker Studio: the server side (part of releases, switched on, since 7.83).

The tracker's server (server.py) hands every request under /studio/ and /api/studio/ to this module, but only when
the studio folder is present and Studio is switched on: in a released copy (the build writes ON_FILE), or a copy
started with --studio (or S2T_STUDIO=1); see enabled(). Copies run from these source files stay classic.

What it does:
- serves the Studio's own page scripts and styles from studio/web (a fixed list of names, nothing else);
- keeps saved scenes and the autosave as JSON files in the tracker's data folder (<data>/studio), each checked
  against a fixed layout before it's written or sent back (check_scene), so a damaged or hand-edited file can't put
  anything unexpected into the page.

It never reads or writes saves or game files.
"""
import base64
import functools
import hashlib
import json
import logging
import math
import os
import re
import secrets
import shutil
import struct
import threading
import time

import discovery
import safefile

VERSION = "1.07"
HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
# The page files the Studio serves, and their types. Anything else under /studio/ is "not found".
FILES = {"shell.js": "text/javascript; charset=utf-8", "scene.js": "text/javascript; charset=utf-8",
         "s3math.js": "text/javascript; charset=utf-8", "s3view.js": "text/javascript; charset=utf-8", "studio.css": "text/css; charset=utf-8",
         "bench.js": "text/javascript; charset=utf-8", "mpworker.js": "text/javascript; charset=utf-8", "musicvideo.js": "text/javascript; charset=utf-8",
         "gamedance.js": "text/javascript; charset=utf-8", "mp4write.js": "text/javascript; charset=utf-8", "videoedit.js": "text/javascript; charset=utf-8", "videomake.js": "text/javascript; charset=utf-8",
         "maker.js": "text/javascript; charset=utf-8", "lotmaker.js": "text/javascript; charset=utf-8",
         "face_points_model.json": "application/json", "photo_average_moves.json": "application/json", "makeup.json": "application/json", "accessories.json": "application/json",
         "online_means.json": "application/json"}   # (bench.js: loaded by hand on a scratch tracker only; mpworker.js: 0.35, the pose model in workers)

# MediaPipe (step 10: body points from a video, in the page): Google's tasks-vision 1.2.3 from npm (checked against
# npm's SHA-512) and its pose model, Apache 2.0, in vendor/mediapipe; served from /studio/mp/ by this fixed list only
MP = os.path.join(HERE, "vendor", "mediapipe")
MP_FILES = {"vision_bundle.mjs": "text/javascript; charset=utf-8", "vision_wasm_internal.js": "text/javascript; charset=utf-8",
            "vision_wasm_internal.wasm": "application/wasm", "pose_landmarker_full.task": "application/octet-stream",
            "face_landmarker.task": "application/octet-stream", "hand_landmarker.task": "application/octet-stream",
            "pose_landmarker_heavy.task": "application/octet-stream", "selfie_multiclass_256x256.tflite": "application/octet-stream",
            "mp4box.all.min.js": "text/javascript; charset=utf-8",
            "ort.wasm.min.mjs": "text/javascript; charset=utf-8", "ort-wasm-simd-threaded.mjs": "text/javascript; charset=utf-8",
            "ort-wasm-simd-threaded.wasm": "application/wasm", "face_recognition_sface_2021dec_int8.onnx": "application/octet-stream",
            "osnet_ain_x1_0.onnx": "application/octet-stream", "osnet_x1_0_market.onnx": "application/octet-stream"}
WORKER_POLICY = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'none'; base-uri 'none'"
# (0.25) each file's SHA-256 as it was checked when added: a changed file is never served (as sound.py's SPEEX_SHA256)
MP_SHA256 = {"vision_bundle.mjs": "fb0c02c296f44ce0cc324ba16bd646d8773eb4a7847db4019cc4d0430db7a9b5",
             "vision_wasm_internal.js": "2aa5fd3fdd3d8208cd7587df0bb19fb6925c4ea16a76dd025aedc1f64d6a6309",
             "vision_wasm_internal.wasm": "225bc06c0f51a9cf31fea0e9e0b0243e9e01fb5ef332cc1a7fa6656dbdfdaabf",
             "pose_landmarker_full.task": "5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1",
             "face_landmarker.task": "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
             "hand_landmarker.task": "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",   # (0.26, float16)
             "pose_landmarker_heavy.task": "64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b",   # (0.26, float16; MD5 matched Google's)
             "selfie_multiclass_256x256.tflite": "c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0",   # (0.48: hair, skin and clothes in a photo; float32)
             "mp4box.all.min.js": "07ccf31d127803dd1cca1208bbfd0983b21f795cb0d2b80687a7ec6bdb391219",   # (0.51: GPAC mp4box.js 0.5.2, BSD-3-Clause, in vendor/mp4box)
             # (0.62, in vendor/onnx: ONNX Runtime Web 1.31.1, MIT, from npm (its SHA-512 checked), the WebAssembly build
             # only; OpenCV zoo's SFace face recogniser, 8-bit, Apache 2.0, matching the repository's own SHA-256)
             "ort.wasm.min.mjs": "c21d9c326d453a4a61398270c804d5979e118540597cb0c07f7b3d64e6098234",
             "ort-wasm-simd-threaded.mjs": "30ed0b5cd1182ede931fea448afb567d4dc705ec957af09f108a2be5f770dac3",
             "ort-wasm-simd-threaded.wasm": "4b884c203b0fa48d057be3332c65513ff85aa3c5bddd6946acc0fab7ecda001d",
             "face_recognition_sface_2021dec_int8.onnx": "2b0e941e6f16cc048c20aee0c8e31f569118f65d702914540f7bfdc14048d78a",
             # (0.75, in vendor/onnx: the two person re-identification models for the music video's cast; see LICENSE-osnet.txt)
             "osnet_ain_x1_0.onnx": "0770473ae337eacc8fd8922e112c6eff63e78f299f065be5d2436ef05485ba01",
             "osnet_x1_0_market.onnx": "603f2e2b16ce3f401c8804faebd0797d1548f8fd774f36adf9382efd4972f1c5"}
log = logging.getLogger("tracker")   # (0.48: the tracker's own log)
_mp_ok = {}   # (name: (size, mtime) last found to match, so a file is hashed once, not on every request)


MP_HOME = {"mp4box.all.min.js": os.path.join(HERE, "vendor", "mp4box"),
           **{n: os.path.join(HERE, "vendor", "onnx") for n in ("ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm", "face_recognition_sface_2021dec_int8.onnx", "osnet_ain_x1_0.onnx", "osnet_x1_0_market.onnx")}}   # (a vendored file kept apart from MediaPipe's)


def mp_file(name):
    """A vendored page file's bytes (MediaPipe's, and mp4box.js) if it's still the one checked when it was added, else None."""
    path = os.path.join(MP_HOME.get(name, MP), name)
    try:
        with open(path, "rb") as f:
            data = f.read()
            st = os.fstat(f.fileno())   # (the file as read, not as it was a moment before)
    except OSError:
        return None
    sig = (st.st_size, st.st_mtime_ns)
    if _mp_ok.get(name) != sig:
        if hashlib.sha256(data).hexdigest() != MP_SHA256.get(name):
            return None
        _mp_ok[name] = sig
    return data


def page_policy(csp):
    """The tracker page's Content-Security-Policy with what Studio needs added: WebAssembly (the pose model) and video
    or sound from the page's own memory (a chosen file). Connections stay to the tracker only ('self'), so nothing the
    page loads can send anything elsewhere (MediaPipe's own usage logging is refused by the browser)."""
    csp = csp.replace("script-src 'self'", "script-src 'self' 'wasm-unsafe-eval'", 1)
    return csp.replace("default-src 'self';", "default-src 'self'; media-src 'self' blob:;", 1)


MAX_BODY = 4_000_000        # a scene with 64 posed Sims is about 1.5 MB; the tracker's own limit (200 kB) is for forms
MAX_SCENES = 500
MAX_SIMS = 64
MAX_ITEMS = 64
MAX_BONES = 256
NAME_LEN = 80
_lock = threading.Lock()


ON_FILE = os.path.join(HERE, "switched-on.txt")   # (7.83) written by the release build (tools/build_portable.py)


def enabled(argv=None, environ=None):
    """Studio is on when its folder is here and it's switched on: a released copy (ON_FILE, since 7.83), or a copy
    started with --studio or S2T_STUDIO=1. Copies run from source, and every test that doesn't ask, keep the classic
    page."""
    argv = list(argv if argv is not None else [])
    environ = environ if environ is not None else os.environ
    return os.path.isfile(os.path.join(WEB, "shell.js")) and ("--studio" in argv or environ.get("S2T_STUDIO") == "1"
                                                             or os.path.isfile(ON_FILE))


# ---------------------------------------------------------------- the photo booth backdrop (0.2)
# Nightlife's photo booth photographs Sims against a backdrop panel (photoboothbackdrop_cres) whose material has no
# texture, only a colour (stdMatDiffCoef 0.56,0.64,0.61 in the Legacy game's Objects packages). Scene offers that
# colour as a background, read from the player's own game, and only when the game has it.
BOOTH_MATERIAL = "photoboothbackdrop_backdrop_txmt"


def extras(planner):
    """The game's extra backgrounds: [{key, label, colour}], or None while its 3D files aren't read yet."""
    if planner.status() != "ready":
        return None
    out = []
    md = planner._obj_res("txmt", BOOTH_MATERIAL)
    if md:
        import face3d
        try:
            rgb = [float(c) for c in face3d._txmt_value(md, "stdMatDiffCoef").split(",")[:3]]
            if len(rgb) == 3 and all(0 <= c <= 1 for c in rgb):
                out.append({"key": "photobooth", "label": "Photo booth backdrop", "colour": "#" + "".join(f"{round(c * 255):02x}" for c in rgb)})
        except ValueError:
            pass
    return out


# ---------------------------------------------------------------- furniture styles and rooms (step 4b)
# Each kind of piece the photo studio offers (face3d.OBJECTS, one of each) in every style the game's Objects packages
# have: the pieces whose shapes' names start the same way ("sofa...", "beddouble..."), lower-detail copies ("...lod18")
# left out. The game's own names run words together ("sofasectionalluxuryendleft"), so they're split here from a list
# of the words they use; a word not on it stays whole.
OBJ_FAMILY = {"sofa": "sofa", "loveseat": "loveseat", "armchair": "chairliving", "diningchair": "chairdining",
              "diningtable": "tabledining", "coffeetable": "tablecoffee", "doublebed": "beddouble", "singlebed": "bedsingle",
              "plant": "plant", "lamp": "lightingfloor", "bookcase": "bookcase", "fireplace": "fireplace", "stereo": "stereo",
              "rug": "rug", "crib": "crib"}
WORDS = sorted(set("""wall mounted shelves shelf sculpture bowling trophy accessory teacup trash can mailbox counter
fridge cheap stove oven sink toilet shower bath tub mirror painting picture computer television phone alarm smoke
detector fire light lighting ceiling window door table end coffee desk dresser lamp hanging plant bush tree flower
bed chair sofa bench toy box crib aquarium stair staircase railing fence gate hedge pool ladder grill barbecue tub hot
art nouveau atomic age colonial country club worn expensive camel back modern steel frame sectional diner jock
luxury concave convex connector end left right single no arm value plain striped loft lounge quaint mission medieval
moroccan tiki hotel groovy egg socialite surfer sporty teddy bear comfy designer folding gearhead bohemian bench arbor
bone park klippan ektorp karlstad poang skruvsta wine glass diamond cutout goth heart basic canopy murphy oriental malm
hemnes kids cheap classic elite fantasy moderate racecar under water dining patio plastic party balloons wedding bow
bride groom outdoor sash outside wood office standard nightclub nominell burke bistro jules fork community lot danish
tech upscale adirondack benno round square small large big long short high low tall glass metal iron oak pine cherry
walnut maple bamboo wicker leather velvet fabric floral flower flowers stripe stripes check checker checked plaid tile
tiles tiled carpet rug fuzzy shag beige brown black white grey gray red green blue yellow orange pink purple gold silver
cream ivory tan rose peach mint olive navy teal lime light dark pale deep soft warm cool paint painted brick stone marble
granite slate concrete stucco siding vinyl clapboard panel panels paneling wainscoting wallpaper paper damask pattern
deco victorian tudor craftsman cottage rustic retro vintage antique old new fancy simple pretty grand royal regal
herringbone parquet plank planks board boards linoleum diamond mosaic hex hexagon octagon circle star starburst swirl
wave waves dots dotted polka grid lines line screen bead beads crown trim neutral jewel pastel snow flake snowflake
sand shell atlantic oyster mist morning coral midas touch celery snap delft powder lavender blush mahogany mahogony
dk lt md wh lamp torch floor table stand chair living coffee bed double tree ficus palm fern cactus bush potted pot plant ceramic
shelf book case mantle hearth stereo boom box speaker cabinet chest end night sofa love seat double queen king twin
bunk crib cot sleigh four poster platform""".split()), key=len, reverse=True)


@functools.lru_cache(maxsize=4096)
def _words(name):
    """'expensivecamelback' -> 'Expensive camel back': the longest known word at each point, digits kept apart."""
    out, i = [], 0
    while i < len(name):
        if name[i].isdigit():
            j = i
            while j < len(name) and name[i:j + 1].isdigit():
                j += 1
            out.append(name[i:j]); i = j
            continue
        w = next((w for w in WORDS if name.startswith(w, i)), None)
        if w:
            out.append(w); i += len(w)
            continue
        j = i + 1   # (an unknown stretch: up to the next known word or digit)
        while j < len(name) and not name[j].isdigit() and not any(name.startswith(w, j) for w in WORDS if len(w) > 3):
            j += 1
        out.append(name[i:j]); i = j
    short = {"dk": "dark", "lt": "light", "md": "medium", "wh": "white"}
    text = " ".join(short.get(x, x) for x in out if x).strip()
    return text[:1].upper() + text[1:]


def _cache(planner):
    """The lists below, kept with the planner (made again when it is: a changed install or Objects package)."""
    return planner.__dict__.setdefault("_studio_lists", {})


def object_models(planner, key):
    """[[name, label], ...] of the game's pieces of this kind (OBJ_FAMILY), the photo studio's own first."""
    if key not in OBJ_FAMILY or planner.status() != "ready":
        return []
    import face3d
    _models = _cache(planner)
    if key not in _models:
        fam, own = OBJ_FAMILY[key], next(o[2] for o in face3d.OBJECTS if o[0] == key)
        bases = sorted({n.split("_", 1)[0] for n in planner._objects()["shpe"] if n.startswith(fam) and "_" in n})
        bases = [b for b in bases if re.fullmatch(r"[a-z0-9_]+", b) and not re.search(r"lod\d+$|texinfo$", b)]
        label = lambda b: _words(b[len(fam):]) or "Plain"
        if bases:   # (an empty read isn't kept)
            _models[key] = [[own, label(own)]] + [[b, label(b)] for b in bases if b != own]
        return _models.get(key, [])
    return _models[key]



# (0.46) Things a Sim holds: the game's own hand props from its Objects packages, drawn by face3d's object_stage (as
# a piece with no seats) and moved with the hand bone on the page. key, label, the piece's name in the game's files,
# the hand it's held in by default, and the grip: where the piece sits in the right hand's own space (x, y, z in
# metres, then turns about x, y and z in degrees; scene.js mirrors it for the left hand). Worked out by eye in Scene
# on a closed fist: the hand bone runs from the wrist down the fingers (+y), its +x out of the back of the hand and +z
# out past the thumb, so a closed fist's hole is about (-0.01, 0.065, 0) and runs along z. The game moves these props
# with their own animations rather than a fixed grip, so these are ours.
HELD = [("phone", "Mobile phone", "accessorycellphone", "r", (-0.03, 0.06, 0, 180, 0, 0)),
        ("rose", "Rose", "accessoryrose", "r", (-0.01, 0.065, 0, 0, 0, 0)),
        ("bouquet", "Bouquet", "daterewardbouquet", "r", (-0.01, 0.185, 0, 90, 0, 0)),
        ("mic", "Microphone", "accessorymicrophone", "r", (-0.01, 0.065, 0.03, 90, 0, 0)),
        ("guitar", "Guitar", "accessoryguitar", "l", (-0.01, 0.715, 0, 180, 0, 0)),
        ("violin", "Violin", "accessoryviolin", "l", (-0.01, 0.665, 0, 180, 0, 0)),
        ("wand", "Magic wand", "accessorywandgood", "r", (-0.01, 0.065, 0.06, 90, 0, 0)),
        ("bubbles", "Bubble wand", "accessorybubblewand", "r", (-0.01, 0.065, -0.03, 0, 0, 0)),
        ("game", "Handheld game", "accessoryhandheldgame", "r", (-0.035, 0.165, 0, 0, 0, 90)),
        ("bag", "Shopping bag", "accessoryshoppingbag", "r", (-0.01, 0.065, 0, 90, 0, 0)),
        ("book", "Book", "bookromance", "r", (-0.02, 0.125, 0, 90, 0, 0)),
        ("juice", "Juice", "foodjuicedrink", "r", (-0.05, 0.149, 0, 90, 0, 0)),
        ("mug", "Tiki mug", "tikimug", "r", (-0.06, 0.205, 0, 90, 0, 0)),
        ("remote", "TV remote", "tvaccessoryremote", "r", (-0.01, 0.065, 0.05, 90, 0, 0)),
        ("bottle", "Baby bottle", "babybottle", "r", (-0.04, 0.207, 0, 90, 0, 0))]
HELD_KEYS = [k for k, *_ in HELD]


def held_list(planner):
    """[[key, label, hand], ...] of HELD the game has (an expansion pack's prop may be missing)."""
    try:
        if planner.status() != "ready":
            return []
        shapes = planner._objects()["shpe"]
    except Exception:  # noqa: BLE001 - an odd game file shouldn't break the Studio: nothing to hold for now
        return []
    return [[k, label, hand] for k, label, base, hand, _ in HELD if any(n.startswith(base + "_") for n in shapes)]


def held_stage(planner, key):
    """One of HELD as the page draws it: object_stage's answer (a copy) with "label", "hand" and "grip"; None if the
    game hasn't got it or it can't be read."""
    entry = next((h for h in HELD if h[0] == key), None)
    if not entry or planner.status() != "ready":
        return None
    _, label, base, hand, grip = entry
    if not any(n.startswith(base + "_") for n in planner._objects()["shpe"]):
        return None
    got = planner.object_stage("plant", base)   # (a piece Sims don't use: no seats, nothing moved)
    if not got:
        return None
    return dict(got, label=label, item=key, use="", slots=[], hand=hand, grip=list(grip), held=True)

# (0.94) A posed pet's expressions, from the game's own pet clips. A pet's head has its own face shapes by kind
# (dogs 15: lids, angry, sad and raised brows, sniff, smile, snarl, growl, howl; cats 11 with "pullcorner" and
# raised brows; puppies and kittens 3: sad, smile, closelids), keyed in its animations, not in face poses as a Sim's
# are. Each expression is the face of one of the game's own idle loops for that kind (the first of the clips named
# that the game has: {l} is the pet's letter, pet_letter): its strongest moment for the brows and mouth, and the
# lids as they mostly are over the clip (a blink in the middle of a loop isn't the look). A kind gets an expression
# only where its clip moves the face (asleep and calm by their lids or smile alone).
PET_EXPRESSIONS = [
    ("calm", "Calm", ["{l}-idle-stand-breathe", "{l}-idle-down-breathe", "{l}-uipose-pose1"]),
    ("happy", "Happy", ["{l}-idle-sit-breathe-pant-loop", "{l}-idle-down-breathe-pant-loop", "{l}-idle-stand-listen-loop"]),
    ("sad", "Sad", ["{l}-idle-stand-breathe-sad-loop", "{l}-idle-sit-breathe-sad-loop", "{l}-idle-down-whine"]),
    ("whine", "Whining", ["{l}-idle-stand-whine-loop", "{l}-idle-down-whine-loop", "{l}-idle-sit-whine"]),
    ("growl", "Growling", ["{l}-idle-stand-growl-loop", "{l}-idle-sit-growl-loop"]),
    ("hiss", "Hissing", ["{l}-cap-agressive-hiss"]),
    ("howl", "Howling", ["{l}-idle-stand-howl", "{l}-idle-sit-howl"]),
    ("yawn", "Yawning", ["{l}-idle-sit-yawn", "{l}-idle-down-yawn"]),
    ("asleep", "Asleep", ["{l}-floor-sleep-loop2", "{l}-floor-sleep-loop1", "{l}-floor-sleep-pose", "{l}-idle-floor-sleep-pose", "{l}-floor-sleep-dream1"]),
]
PET_LETTERS = "dlfwk"
PET_EXPR_FORMAT = 1
_PET_LIDS = re.compile(r"lid")


def _pet_face_of(an):
    """{face shape: weight} for one pet clip (PET_EXPRESSIONS): the brows and mouth at the moment they move most,
    the lids at their middle value over the clip. None without face keys."""
    import face3d
    pm = an.get("petmorphs") or {}
    if not pm:
        return None
    n = 40
    ts = [an["ticks"] * k / n for k in range(n)]
    at = {c: [face3d._key_at(keys, t) for t in ts] for c, keys in pm.items()}
    face = [c for c in at if not _PET_LIDS.search(c)]
    peak = max(range(n), key=lambda k: sum(abs(at[c][k]) for c in face)) if face else 0
    out = {}
    for c, v in at.items():
        w = sorted(v)[n // 2] if _PET_LIDS.search(c) else v[peak]
        if abs(w) >= 0.02:
            out[c] = round(max(-1.5, min(1.5, w)), 3)
    return out


def pet_expressions(planner):
    """(0.94) {pet letter: [[key, label, {face shape: weight}], ...]} for PET_EXPRESSIONS, worked out once per
    planner; a kind's list is empty when the game hasn't got its clips."""
    cache = _cache(planner)
    if "_pet_expr" in cache:
        return cache["_pet_expr"]
    import face3d
    files = _anim_index(planner, re.compile("|".join(re.escape(pat).replace(re.escape("{l}"), "[%s]" % PET_LETTERS)
                                                     for _, _, pats in PET_EXPRESSIONS for pat in pats)), "_pet_expr_files", "petfaces.json", PET_EXPR_FORMAT)
    out = {}
    for letter in PET_LETTERS:
        rows = []
        for key, label, pats in PET_EXPRESSIONS:
            for pat in pats:
                loc = files.get(pat.format(l=letter) + "_anim")
                try:
                    an = face3d.read_anim(face3d.read_res(*loc)) if loc else None
                except (OSError, ValueError, KeyError):
                    an = None
                face = _pet_face_of(an) if an else None
                if not face:
                    continue
                moved = max((abs(w) for c, w in face.items() if not _PET_LIDS.search(c) and c != "smile"), default=0)
                if key in ("calm", "asleep", "happy") or moved >= 0.25:
                    rows.append([key, label, face])
                break
        out[letter] = rows
    cache["_pet_expr"] = out
    return out


# (0.44) Furniture from the game's Downloads folder (read only, as Try on reads custom content): a piece is offered
# when its scene graph (CRES) has the game's own seat or bed spots ("slot_0"...), so a Sim can use it. It's drawn by
# face3d's own object_stage, looking in Downloads' packages first and the game's second (a custom piece often borrows
# the game's meshes or textures). What it's for is guessed from its name ("bed", "dining") and its spots; it's labelled
# by its package's file name, as players know their downloads.
CC_FURNITURE_MAX = 300
_CC_OBJ_LOCK = threading.Lock()


class _CCObjects:
    """face3d's Planner, its furniture index Downloads' packages (then the game's), for object_stage. Names are looked
    up without their "##0x1c050000!" group prefix (the index keeps them bare; SimPE-made custom content writes its
    references with it), textures likewise, and a custom piece's pictures get ids of their own, so one that shares a
    texture name with a game piece isn't drawn with the game's."""

    class _Tex:
        def __init__(self, tex):
            self._tex = tex

        def __getattr__(self, name):
            return getattr(self._tex, name)

        def _load(self, name, *a, **k):
            import face3d
            return self._tex._load(face3d.bare(name), *a, **k)

    def __init__(self, planner, idx):
        self._planner, self._idx = planner, idx
        self.tex = _CCObjects._Tex(planner.tex) if hasattr(planner, "tex") else None

    def __getattr__(self, name):
        return getattr(self._planner, name)

    def _objects(self):
        return self._idx

    def _tid(self, kind, name, *a):
        return self._planner._tid("c" + kind, name, *a)

    def _obj_res(self, kind, name):
        import face3d
        name = face3d.bare(name)
        loc = self._idx.get(kind, {}).get(name)
        if loc:
            try:
                return face3d.read_res(*loc)
            except (OSError, ValueError):
                return None
        return self._planner._obj_res(kind, name)


def _cc_label_name(base):
    return _cc_label(re.sub(r"^0x[0-9a-f]+!", "", base))


def cc_furniture(planner):
    """[{"id", "base", "label", "use", "key", "spots"}] of Downloads' pieces with seat or bed spots, and their parts'
    index ({kind: {name: place}}); worked out once per reading of the install."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner)
    got = cache.get("_cc_furniture")
    if got and got[0] is idx:
        return got[1], got[2]
    with _CC_OBJ_LOCK:
        got = cache.get("_cc_furniture")
        if got and got[0] is idx:
            return got[1], got[2]
        kinds = {face3d.T_CRES: "cres", face3d.T_SHPE: "shpe", face3d.T_GMND: "gmnd", face3d.T_GMDC: "gmdc", face3d.T_TXMT: "txmt", face3d.T_TXTR: "txtr"}
        parts, owner, spots_of = {v: {} for v in kinds.values()}, {}, {}

        def bed_or_dining(low):   # (the game's own beds and dining chairs have no spots: object_stage gives them theirs)
            return "bed" if re.search(r"bed(?!side|spread|ding|room)", low) else "dine" if re.search(r"chairdining|diningchair|dining_?chair", low) else ""
        # (first only each package's scene graphs, so a folder of clothes and hair isn't read whole: then every part
        # of the packages that hold a piece Sims can use, kept only while they're needed)
        for p in idx["pkgs"][idx.get("cc_from", len(idx["pkgs"])):]:
            try:
                with safefile.open_shared(p) as fh:
                    total, here = os.fstat(fh.fileno()).st_size, []
                    entries = list(face3d._package_index(p))
                    for t, g, i, i2, off, size, comp in entries:
                        if t != face3d.T_CRES or size > 32 << 20:
                            continue
                        d = face3d._read_from(fh, off, size, comp, total=total)
                        name = face3d.bare(face3d._sgname(d) or "")   # (1.05: whole, as a bed's name comes after 500 bytes)
                        if not name.endswith("_cres"):
                            continue
                        sp = face3d.object_slots(d)
                        if sp or bed_or_dining(name.lower()):
                            here.append((name, sp))
                    if not here:
                        continue
                    for name, sp in here:
                        owner.setdefault(name, p); spots_of.setdefault(name, sp)
                    for t, g, i, i2, off, size, comp in entries:
                        kind = kinds.get(t)
                        if not kind or size > 32 << 20:
                            continue
                        name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=2400 if kind == "cres" else 300, total=total))
                        if name:
                            parts[kind].setdefault(face3d.bare(name), (p, off, size, comp))
            except (OSError, ValueError, struct.error):
                continue
        found, seen = [], {}
        for cname in sorted(spots_of):
            if len(found) >= CC_FURNITURE_MAX:
                break
            spots, base = spots_of[cname], cname[:-5]
            if not any(n.startswith(base + "_") for n in parts["shpe"]):
                base = base.split("_", 1)[0]   # (a bed's only scene graph is its thumbnail's: "<name>_thumbnail_..._cres")
                if base in (f["base"] for f in found) or not any(n.startswith(base + "_") for n in parts["shpe"]):
                    continue
            low, n = base.lower(), len(spots)
            kind = bed_or_dining(low)
            if kind == "bed":
                use, key = "bed", "doublebed" if n >= 2 or re.search(r"double|dbl|queen|king", low) else "singlebed"
            elif kind == "dine":
                use, key = "dine", "diningchair"
            elif spots:
                use, key = "sit", "sofa" if n >= 3 else "loveseat" if n == 2 else "armchair"
            else:
                continue
            label = os.path.splitext(os.path.basename(owner.get(cname, "")))[0] or _cc_label_name(base)
            seen[label] = seen.get(label, 0) + 1
            found.append({"id": "cc" + hashlib.sha256(base.encode("utf-8", "replace")).hexdigest()[:16], "base": base,
                          "label": (label if seen[label] == 1 else "%s %d" % (label, seen[label]))[:60], "use": use, "key": key, "spots": n})
        cache["_cc_furniture"] = (idx, found, parts)
        return found, parts


def cc_object(planner, cid):
    """One of cc_furniture's pieces as the page draws it (face3d's object_stage, labelled as it's listed);
    {"error": reason} if it can't be had."""
    import face3d
    found, parts = cc_furniture(planner)
    piece = next((f for f in found if f["id"] == cid), None)
    if not piece:
        return {"error": "it isn't in your Downloads any more"}
    # (only its own shapes and scene graphs: a set's other pieces named after it, "mysofa_loveseat_...", left out)
    base = piece["base"]
    longer = [f["base"] for f in found if f["base"] != base and f["base"].startswith(base + "_")]
    own = lambda n: not any(n.startswith(b + "_") for b in longer)   # noqa: E731
    view = _CCObjects(planner, {**parts, "shpe": {n: v for n, v in parts["shpe"].items() if own(n)}, "cres": {n: v for n, v in parts["cres"].items() if own(n)}})
    got = face3d.Planner.object_stage(view, piece["key"], base)
    if not got:
        return {"error": "the tracker couldn't read it"}
    return dict(got, label=piece["label"], model=cid, use=piece["use"])


# Rooms: a floor 8 by 6 tiles and three walls 3 m high (the back and both sides, open to the camera), each tile and
# wall segment drawn with one of the game's own floor or wall coverings. Floors and walls are listed from the
# Objects packages' materials ("floor_..._txmt", "wall_..._txmt"); a wall's trims and test pieces are left out.
ROOM_W, ROOM_D, ROOM_H = 8, 6, 3.0


def room_materials(planner):
    """{"floors": [[name, label]], "walls": [[name, label]]} or None while the game's 3D files aren't read."""
    if planner.status() != "ready":
        return None
    _models = _cache(planner)
    if "_room" not in _models:
        txmt = planner._objects()["txmt"]
        def pick(prefix):
            out = []
            for n in txmt:
                if not n.startswith(prefix) or not n.endswith("_txmt") or not re.fullmatch(r"[a-z0-9_]+", n):
                    continue
                core = n[len(prefix):-5]
                if re.search(r"test|road|terrain|pool|roof|swatch|dummy|shadow|mask|_(cut|top|bottom|trim|lt|md|dk|wh|t\d)$", core):
                    continue
                if core.endswith("_base"):
                    core = core[:-5]
                if "_" in core:
                    continue
                out.append([n[:-5], _words(core)])
            out = [x for x in out if _cover_texture(planner, x[0])]   # (a covering made of others has no picture of its own)
            return sorted({x[1]: x for x in sorted(out, reverse=True)}.values(), key=lambda x: x[1].lower())   # (one of each name)
        got = {"floors": pick("floor_"), "walls": pick("wall_")}
        if not got["floors"] or not got["walls"]:
            return got
        _models["_room"] = got
    return _models["_room"]


def _cover_texture(planner, name):
    """The texture's name for one of the game's floor or wall coverings (its TXMT's; a wall's is kept as
    "<name>-base"), or None if the Objects packages haven't got it."""
    import face3d
    md = planner._obj_res("txmt", name + "_txmt")
    tex = face3d._txmt_texture(md) if md else None
    if tex and tex.startswith("##"):   # (1.05: a custom covering's, named with its group as custom content tools do)
        tex = face3d.bare(tex)
    have = planner._objects()["txtr"]
    return next((t for t in (tex, tex and tex + "-base") if t and t + "_txtr" in have), None)


def _material_tex(planner, name):
    """A picture id for one of the game's floor or wall coverings, or None."""
    import face3d
    tex = _cover_texture(planner, name)
    if not tex:
        return None
    tid = planner._tid("ob", tex)
    ok = planner._png(tid, lambda: planner.tex._load(tex, face3d.TEXTURE_SIZE, decode=False, get=lambda k: planner._obj_res("txtr", k)))
    return tid if ok else None


def room_stage(planner, floor, wall):
    """A room as the page draws a piece of furniture: {"body": {"parts": [...]}, "room": True, ...}, or None."""
    import face3d
    mats = room_materials(planner) or {}
    if floor not in {f for f, _ in mats.get("floors", [])} or wall not in {w for w, _ in mats.get("walls", [])}:
        return None
    ft, wt = _material_tex(planner, floor), _material_tex(planner, wall)
    if not ft or not wt:
        return None
    def quads(list_, normal, wall=False):
        V, uv, tris, nor = [], [], [], []
        for corners in list_:   # four corners each, from the bottom one at the viewer's right (+x is to the left as you look)
            k = len(V)
            V += corners; nor += [normal] * 4
            uv += [(1, 1), (0, 1), (0, 0), (1, 0)] if wall else [(0, 1), (1, 1), (1, 0), (0, 0)]   # (a wall's picture the right way round)
            tris += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        return face3d.mesh_json(V, uv, tris, nor)
    x0, y0, h = -ROOM_W / 2, -ROOM_D / 2, ROOM_H
    z = -0.02   # (just under the floor shadows, which lie at 0: any closer and the depth can't tell them apart)
    floor_q = [[(x, y, z), (x + 1, y, z), (x + 1, y + 1, z), (x, y + 1, z)] for x in range(int(x0), int(-x0)) for y in range(int(y0), int(-y0))]
    back = [[(x, y0, 0), (x + 1, y0, 0), (x + 1, y0, h), (x, y0, h)] for x in range(int(x0), int(-x0))]
    left = [[(x0, y + 1, 0), (x0, y, 0), (x0, y, h), (x0, y + 1, h)] for y in range(int(y0), int(-y0))]
    right = [[(-x0, y, 0), (-x0, y + 1, 0), (-x0, y + 1, h), (-x0, y, h)] for y in range(int(y0), int(-y0))]
    walls = [dict(quads(q, n, True), oneside=True) for q, n in ((back, (0, 1, 0)), (left, (1, 0, 0)), (right, (-1, 0, 0)))]
    return {"body": {"parts": [{"mesh": quads(floor_q, (0, 0, 1)), "tex": ft}] + [{"mesh": w, "tex": wt} for w in walls]},
            "hair": None, "room": True, "noshadow": True, "noframe": True, "label": "Room", "slots": [], "use": ""}


# ---------------------------------------------------------------- a lot as the scene's backdrop (step 13b)
# The game keeps a low-detail model of each lot in its lot file (the "imposter" the neighbourhood view draws: its
# ground, every wall section with a texture of its own, the roofs), as the tracker's map pictures already read it
# (hoodmap.lot_from_above). Studio draws that model around the scene, the chosen spot at the scene's middle and the
# ground there at the floor. Lot files are only ever read (shared, as the game may be saving).
LOT_WHERE = ("front", "inside", "middle")
LOT_WALLS = ("cut", "down")   # (13d: walls cut away in front of the camera, or down; up when neither)
LOT_GONE_MAX = 2000           # (at most this many things taken off one lot)
LOT_REACH = 1000.0          # (metres from the lot's corner: any corner further out, or not a number, means a damaged file)
LOT_GRASS = (86, 112, 48)   # (ours: a lawn green under the lot's ground paint, where the game shows the neighbourhood's grass)


def _lot_files(hood_dir):
    """{lot id: path} of the lot files in a neighbourhood's Lots folder."""
    prefix = os.path.basename(os.path.normpath(hood_dir))
    folder = os.path.join(hood_dir, "Lots")
    out = {}
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for n in names:
        m = re.fullmatch(re.escape(prefix) + r"_Lot(\d{1,5})\.package", n, re.I)
        if m:
            out[int(m.group(1))] = os.path.join(folder, n)
    return out


def lot_list(hood_dir):
    """[{id, name, kind, size}] of a neighbourhood's lots that have a lot file, by name."""
    import hoodmap
    from dbpf import Package
    prefix = os.path.basename(os.path.normpath(hood_dir))
    files = _lot_files(hood_dir)
    try:
        info = hoodmap.lots(Package(os.path.join(hood_dir, prefix + "_Neighborhood.package")))
    except (OSError, ValueError):
        info = []
    named = {x["id"]: x for x in info}
    out = [{"id": k, "name": (named.get(k) or {}).get("name") or "Lot %d" % k, "kind": (named.get(k) or {}).get("kind") or "Lot",
            "size": (named.get(k) or {}).get("size") or ""} for k in files]
    return sorted(out, key=lambda x: (x["name"].lower(), x["id"]))


def _height_at(tris, x, y):
    """The ground's height at (x, y), from the terrain's triangles (the nearest one's middle if none holds it)."""
    best, bd = None, 1e18
    for (a, _), (b, _), (c, _) in tris:
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) > 1e-12:
            l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
            l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
            if l1 >= -1e-6 and l2 >= -1e-6 and 1 - l1 - l2 >= -1e-6:
                return l1 * a[2] + l2 * b[2] + (1 - l1 - l2) * c[2]
        mx, my = (a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3
        d = (mx - x) ** 2 + (my - y) ** 2
        if d < bd:
            bd, best = d, (a[2] + b[2] + c[2]) / 3
    return best or 0.0


# (13d) each floor's height: the lot's c3DArray 0x2A51171B, instance 1 (OpenTS2's notes; checked on the Legacy copy's
# lots, 10 Dec 2026): width, height and levels (u32 each, after the block's name), then a float per grid corner per
# level, the corner at (x, y) at x * height + y. Level 0 is a basement's floor, level 1 the ground floor (the ground
# itself where nothing's built), each level above 3 m higher. Floors are drawn from the scene's floor up to the one
# chosen; Sims stand on the floor chosen.
LOT_LEVELS_MAX = 16
LOT_FOUNDATION = 1.5   # (a floor less than this above the ground is a foundation's: the game's are 0.75 m, on the Legacy copy)
# (13d) A lot's floor coverings: the imposter model has none (the house shows its lawn inside, and upper floors are
# open air), so they're laid from the lot's own tiles. c3DArray 0x2A51171B instance 0 holds four u16 numbers a tile
# (its quarters) for w x h tiles on each level, in the same order and on the same levels as the heights (instance 1,
# a corner more each way); 0 is no floor. The numbers are a cStringMap's (0xCAC4FC40, instance 14): the game's own
# floors by their catalogue GUID in hex, a few by material name. The catalogue (0xCCA8E925 property sets in the
# Catalog packages) gives each GUID's material. Read on the Legacy copy's Belladonna Cove and N001 lots, 10 Dec 2026.
LOT_FLOOR_MAP = 0xE
LOT_TILES_MAX = 40000   # (at most this many floor tiles on one lot)


def _lowest_level(pkg):
    """(0.88) The lowest level a lot's level tables start from: -1 where it has a pool's level under the ground, 0
    where it hasn't (the wall graph's header says which, its third number; read on the Legacy copy's 264 lots against
    the game's own stand-in models). -1, as the tables were first read, if it doesn't say."""
    for e in pkg.of_type(LOT_WALL_GRAPH):
        d = pkg.data(e)
        k = d.find(b"\x0acWallGraph")
        try:
            low = struct.unpack_from("<9i", d, k + 11)[2] if k >= 0 else None
        except struct.error:
            low = None
        if low in (-1, 0):
            return low
    return -1


def _from_level_minus_one(pkg, w, h, dep, vals, per, empty):
    """A level table laid as the Studio reads them, its first level -1 (a wall on level g on its g + 1 and g + 2, the
    ground floor its second): one that starts at level 0 gets the level under it added, as empty (floor tiles) or
    as level 0's own heights."""
    if _lowest_level(pkg) == 0 and dep < LOT_LEVELS_MAX:
        first = (0,) * (w * h * per) if empty else vals[:w * h * per]
        return w, h, dep + 1, tuple(first) + tuple(vals)
    return w, h, dep, vals


def lot_levels(pkg):
    """(width, height, levels, heights) of a lot's floor heights, or None if its file hasn't any the Studio can read;
    its first level is -1 whichever the lot starts from (_from_level_minus_one)."""
    for e in pkg.of_type(0x2A51171B):
        if e[2] != 1:
            continue
        d = pkg.data(e)
        k = d.find(b"\x08c3DArray")
        if k < 0:
            return None
        try:
            w, h, dep = struct.unpack_from("<3I", d, k + 9)
            if not (2 <= w <= 300 and 2 <= h <= 300 and 1 <= dep <= LOT_LEVELS_MAX):
                return None
            vals = struct.unpack_from("<%df" % (w * h * dep), d, k + 21)
        except struct.error:
            return None
        if not all(math.isfinite(v) and abs(v) <= LOT_REACH for v in vals):
            return None
        return _from_level_minus_one(pkg, w, h, dep, vals, 1, False)
    return None


def _string_map(d):
    """A cStringMap's {number: name}, or {} if it doesn't read."""
    k = d.find(b"cStringMap")
    out = {}
    if k < 0:
        return out
    try:
        k += 10
        n, = struct.unpack_from("<I", d, k)
        k += 4
        for _ in range(min(n, 4096)):
            ln = d[k]
            name = d[k + 1:k + 1 + ln].decode("latin1").lower()
            k += 1 + ln
            num, _cnt = struct.unpack_from("<HI", d, k)
            k += 6
            out[num] = name
    except (struct.error, IndexError):
        return {}
    return out


def lot_tiles(pkg):
    """A lot's floor tiles: (w, h, levels, numbers: four a tile), or None if it has none or they don't read."""
    for e in pkg.of_type(0x2A51171B):
        if e[2] != 0:
            continue
        d = pkg.data(e)
        k = d.find(b"\x08c3DArray")
        if k < 0:
            return None
        try:
            w, h, dep = struct.unpack_from("<3I", d, k + 9)
            if not (1 <= w <= 300 and 1 <= h <= 300 and 1 <= dep <= LOT_LEVELS_MAX):
                return None
            return _from_level_minus_one(pkg, w, h, dep, struct.unpack_from("<%dH" % (w * h * dep * 4), d, k + 21), 4, True)
        except struct.error:
            return None
    return None


def _game_catalogue_files(planner):
    """(catalogue packages, catalogue scripts) of the game's own folders, sorted: one walk through them, kept (1.05:
    the floors, roofs, fences and wall patterns each walked the whole game, about a second each)."""
    _models = _cache(planner)
    if "_catfiles" not in _models:
        import discovery
        pkgs, scripts = [], []
        for root in discovery.game_folders(discovery.game_installs()):
            for dp, dn, fn in os.walk(root):
                low = [x.lower() for x in dp.split(os.sep)]
                if "tsdata" in low and "catalog" in low and "locale" not in low:
                    pkgs += [os.path.join(dp, f) for f in fn if f.lower().endswith(".package")]
                if low[-4:] == ["tsdata", "res", "catalog", "scripts"]:
                    scripts += [os.path.join(dp, f) for f in fn if f.lower() in ("wallpatterns.txt", "roofpatterns.txt")]
        _models["_catfiles"] = (sorted(pkgs), sorted(scripts))
    return _models["_catfiles"]


LOT_TABLES_FORMAT = 1   # (raise when what lot_tables keeps changes: the saved copy is then made again)


def lot_tables(planner):
    """(1.05) The tables every lot needs, read from the game once: ground textures, floors, roofs, fences and wall
    patterns. Saved in the data folder beside the furniture index (studio_lot_tables.json) with each file's size and
    time, so the first lot after a start is as quick as the ones after it (4.6 s measured first, 1-2 s later); made
    again when any of those files changes, or the game folders' contents do."""
    import discovery
    _models = _cache(planner)
    keys = ("_groundtex", "_floormats", "_roofs", "_fences", "_scripts")
    if all(k in _models for k in keys):
        return
    folder = os.path.dirname(getattr(planner, "objects_file", "") or "")
    path = os.path.join(folder, "studio_lot_tables.json") if folder else None
    try:
        roots = [[r, sorted(os.listdir(r))] for r in discovery.game_folders(discovery.game_installs())]
    except OSError:
        roots = None

    def sig(files):
        import face3d
        return [LOT_TABLES_FORMAT, roots, face3d.Install._sig(files)]
    if path and roots is not None:
        try:
            with open(path, encoding="utf-8") as f:
                saved = json.load(f)
            files = saved["files"]
            if isinstance(files, list) and all(isinstance(x, str) for x in files) and saved["sig"] == json.loads(json.dumps(sig(files))):
                ground = {n: (files[v[0]],) + tuple(v[1:]) for n, v in saved["ground"].items() if type(v[0]) is int and 0 <= v[0] < len(files) and len(v) == 4}
                got = {"_groundtex": ground, "_floormats": {str(k): str(v) for k, v in saved["floormats"].items()},
                       "_roofs": {int(k): str(v) for k, v in saved["roofs"].items()},
                       "_fences": {int(k): tuple(str(x) for x in v) for k, v in saved["fences"].items()},
                       "_scripts": {"walls": {str(k): str(v) for k, v in saved["scripts"]["walls"].items()},
                                    "roofs": {int(k): str(v) for k, v in saved["scripts"]["roofs"].items()}}}
                for k, v in got.items():
                    _models.setdefault(k, v)
                return
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
            pass   # (none yet, or damaged: read again)
    ground, mats, cat, scripts = lot_ground_textures(planner), floor_materials(planner), _lot_catalogue(planner), _catalog_scripts(planner)
    if not path or roots is None or _models.get("_lot_partial"):
        return   # (a file that couldn't be read: used for now, not saved, so it's read again next time)
    tex_pkgs = sorted({v[0] for v in ground.values()})
    pkgs, script_files = _game_catalogue_files(planner)
    files = tex_pkgs + list(pkgs) + list(script_files)
    at = {p: k for k, p in enumerate(files)}
    try:
        safefile.write_json(path, {"sig": sig(files), "files": files,
                                   "ground": {n: [at[v[0]]] + list(v[1:]) for n, v in ground.items()},
                                   "floormats": mats, "roofs": cat["_roofs"], "fences": cat["_fences"], "scripts": scripts})
    except OSError as e:
        log.info("Studio: the lot tables couldn't be saved: %s", e)


def floor_materials(planner):
    """{catalogue GUID in hex: floor material name} for the game's own floors (read once)."""
    _models = _cache(planner)
    if "_floormats" not in _models:
        from dbpf import Package
        out, paths = {}, _game_catalogue_files(planner)[0]   # (the Catalog folders: the 3D index leaves them out)
        for path in paths:
            try:
                pk = Package(path)
                for e in pk.of_type(0xCCA8E925):
                    t = pk.data(e)[:4096].decode("utf-8", "replace")
                    g = re.search(r'key="guid"[^>]*>(\d+)<', t)
                    m = re.search(r'key="material"[^>]*>([a-z0-9_]{1,80})<', t, re.I)
                    if g and m:
                        out["%x" % int(g.group(1))] = m.group(1).lower()
            except (OSError, ValueError, struct.error):
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
        _models["_floormats"] = out
    return _models["_floormats"]


def lot_floor_parts(planner, pkg, lv, bounds, place):
    """(13d) The floor coverings laid on a lot, as page parts [{mesh, tex}] (one per covering), each tile at its own
    level's corner heights; bounds (x0, x1, y0, y1): the lot's ground (the street round it is left out); place(X, Y,
    Z): the lot's space to the scene's. Coverings the game's files don't have (custom floors) are left out."""
    import face3d
    tiles = lot_tiles(pkg)
    if not tiles or not lv:
        return []
    w, h, dep, vals = tiles
    names = {}
    for e in pkg.of_type(0xCAC4FC40):
        if e[2] == LOT_FLOOR_MAP:
            names = _string_map(pkg.data(e))
    if not names:
        return []
    mats, texs, groups, count = {**floor_materials(planner), **_cc_cat(planner)["floormats"]}, {}, {}, 0
    W, H, LD, hv = lv
    x0, x1, y0, y1 = bounds

    def tex_of(num):   # (a covering's picture, or None: none laid there, or one the game's files haven't got)
        if not num:
            return None
        if num not in texs:
            nm = names.get(num, "")
            nm = mats.get(nm, nm)
            texs[num] = next((t for t in (_material_tex(planner, c) for c in (nm, "floor_" + nm) if re.fullmatch(r"[a-z0-9_]+", c)) if t), None) if nm else None
        return texs[num]
    for L in range(min(dep, LD)):
        for x in range(max(0, int(math.ceil(x0))), min(w, int(x1), W - 1)):
            for y in range(max(0, int(math.ceil(y0))), min(h, int(y1), H - 1)):
                k = ((L * w + x) * h + y) * 4
                four = vals[k:k + 4]
                if not any(four):
                    continue
                count += 1
                if count > LOT_TILES_MAX:
                    break
                lift = 0.01 if L <= 1 else 0.0   # (ground-level floors just over the lot's ground)
                at = lambda i, j: hv[(L * W + i) * H + j] + lift
                corner = {(x, y): (0, 1), (x + 1, y): (1, 1), (x + 1, y + 1): (1, 0), (x, y + 1): (0, 0)}
                if len(set(four)) == 1:   # (one covering: the tile whole, two triangles)
                    tid = tex_of(four[0])
                    if not tid:
                        continue
                    V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
                    b = len(V)
                    for (i, j), t in corner.items():
                        V.append(place(i, j, at(i, j)))
                        uv.append(t)
                        N.append((0.0, 0.0, 1.0))
                    T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
                    continue
                # (1.05) a tile's four values are its quarters, each a triangle from the tile's middle to one edge:
                # the x-1, y+1, x+1 and y-1 edges in that order (from 2,154 half-floored tiles beside diagonal walls on
                # the installed lots: the floored half always meets floored neighbours across exactly those edges).
                # A diagonal floor is two quarters of each covering.
                mid = (sum(at(i, j) for i, j in corner) / 4)
                for num, (p, q) in zip(four, (((x, y + 1), (x, y)), ((x + 1, y + 1), (x, y + 1)), ((x + 1, y), (x + 1, y + 1)), ((x, y), (x + 1, y)))):
                    tid = tex_of(num)
                    if not tid:
                        continue
                    V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
                    b = len(V)
                    for (i, j), t, z in ((p, corner[p], at(*p)), (q, corner[q], at(*q)), ((x + 0.5, y + 0.5), (0.5, 0.5), mid)):
                        V.append(place(i, j, z))
                        uv.append(t)
                        N.append((0.0, 0.0, 1.0))
                    T.append((b, b + 1, b + 2))
    return [{"mesh": dict(face3d.mesh_json(V, uv, T, N), floor=1), "tex": tid} for tid, (V, uv, T, N) in groups.items()]


# (0.87) A lot's ground, walls and roofs at the game's own full size. The lot file's model (above) is the game's
# stand-in for the neighbourhood view: one 128-pixel picture for all its ground and one for every few walls, with the
# windows painted in, so close up it's a blur. They're drawn instead from the lot's own records with the game's
# textures, laid as its shaders lay them (Materials.package: terrain.matShad, wall.matShad and the roof definitions;
# the records read on the Legacy copy's Belladonna Cove and N001 lots, 10 Dec 2026):
# - ground: the lot's 0x4B58975B names its base texture and its paint layers in order; 0x6B943B43 c2DArray instance
#   0x5CBC + k holds layer k's blend, a byte a quarter tile (4 w + 1 by 4 h + 1, x major). The base and each paint
#   repeat every 20 tiles and their "_detail" textures every 4, the detail laid over by its own see-through
#   (canvasBaseTextureScale, paintTextureScale, canvasDetailTextureScale, paintDetailTextureScale). The page blends
#   them (s3view's ground passes). The game's terrain shape is kept: it has the holes for pools and basements.
# - walls: the wall graph 0x0A284D0B (nodes: id, x, y, level; walls: id, node, room, node, room) and the wall layer
#   0x8A84D7B0 (each wall's type and its pattern on the left and on the right, looking from its first node to its
#   second; 65535 for none, as fences), patterns by cStringMap 13 (catalogue GUIDs in hex, or material names, or
#   (0.88) the catalogue scripts' own names, as "foundationbrick"). A wall on level g stands from floor level g + 1
#   to g + 2 of lot_levels, whose tables always start from level -1 (0.88: the lot's own tables start from 0 where
#   it has no pool, and are made to start from -1; before, every wall on those lots stood a storey too high). A
#   wallpaper is a tile across and a storey high; a deck's skirt has its pattern over its own height. Doors, windows
#   and arches cut openings their size. (0.88) A wall under a roof stops just under it, and an attic wall (the
#   game's gables) goes up to the roof over it. Walls with a side no texture is found for (custom wallpapers in
#   Downloads) keep the stand-in's pictures, see-through where the stand-in's are.
# - fences and railings: the wall layer gives a fence's catalogue GUID (0x2CB230B8) where a wall gives its kind; the
#   entry names its post, rail and diagonal rail models, the rail a tile long (the diagonal 1.41) along its +x.
# - roofs: 0xAB9406AA lists each roof's corners, level and pattern (a catalogue GUID); the catalogue's roof entry
#   (0xACA8EA06) names its top texture. That's a 5 x 5 atlas (roof-tile-key, roof-template: plain tiles, ridge caps,
#   hips, valleys) the game's roof mesh picks cells from, a cell to a floor tile seen from above (its hips run
#   corner to corner). The plain cell is laid that way, its rows of tiles along the eave. (0.88) Ridges and hips get
#   a strip of the ridge-cap cell down each side, valleys (where two roofs cut into each other) a strip of the
#   valley cell, each only where it shows (_roof_lines, _roof_seen).
LOT_PAINTS = 0x4B58975B
LOT_PAINT_MAP = 0x6B943B43
LOT_PAINT_FIRST = 0x5CBC
LOT_PAINT_LAYERS = 32
LOT_CANVAS_TILES = 20.0   # (tiles a ground or paint texture covers)
LOT_DETAIL_TILES = 4.0    # (tiles a detail texture covers)
LOT_WALL_GRAPH = 0x0A284D0B
LOT_WALL_LAYER = 0x8A84D7B0
LOT_WALL_MAP = 0xD
LOT_WALLS_MAX = 20000
LOT_WALL_HALF = 0.075     # (half a wall's thickness: ours, as the game's look; the stand-in's walls have none)
LOT_ATTIC = 3            # (the game's attic walls, walls.txt "verticalSpan floorToRoof": up to the roof over them)
LOT_ROOF_STEP = 0.25    # (how finely a wall's top follows the roof over it, in metres)
LOT_ROOF_GAP = 0.1      # (how far under a roof a wall cut to it stops: far enough that the two never flicker)
LOT_SKIRTS = (4, 23)      # (wall types with their pattern over their own height: a deck's skirt, a foundation's side)
LOT_OPENING = re.compile(r"^(door|window|arch)")
LOT_ROOFS = 0xAB9406AA
NO_PATTERN = 0xFFFF


def lot_ground_textures(planner):
    """{name: place} of the game's ground textures (Textures and CarryForward packages: the 3D index leaves them
    out), read once."""
    _models = _cache(planner)
    if "_groundtex" not in _models:
        import face3d
        out = {}
        idx = planner.install.idx or {}
        pkgs = idx.get("pkgs") or []
        for p in pkgs[:idx.get("cc_from", len(pkgs))]:
            if os.path.basename(p).lower() not in ("textures.package", "carryforward.sgfiles.package"):
                continue
            try:
                with safefile.open_shared(p) as fh:
                    total = os.fstat(fh.fileno()).st_size
                    for t, g, i, i2, off, size, comp in face3d._package_index(p):
                        if t not in (face3d.T_TXTR, face3d.T_LIFO) or size > 32 << 20:
                            continue
                        name = face3d.bare((face3d._sgname(face3d._read_from(fh, off, size, comp, limit=300, total=total)) or "").split("!")[-1])
                        if re.match(r"(terrain|lottexture)", name):
                            out.setdefault(name, (p, off, size, comp))
            except (OSError, ValueError, struct.error):
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
        _models["_groundtex"] = out
    return _models["_groundtex"]


def _ground_tex(planner, name):
    """A picture id for one of the game's ground textures at full size, or None if the game hasn't got it."""
    import face3d
    have = lot_ground_textures(planner)
    if not name or name + "_txtr" not in have:
        return None
    tid = planner._tid("g", name)
    get = lambda k: face3d.read_res(*have[face3d.bare(k)]) if face3d.bare(k) in have else None
    return tid if planner._png(tid, lambda: planner.tex._load(name, face3d.TEXTURE_SIZE, decode=False, get=get)) else None


ROOF_CELLS = 5         # (a roof texture is a 5 x 5 atlas: plain tiles, ridge caps, hips and valleys; roof-tile-key numbers them)
ROOF_PLAIN = (3, 0)    # (row and column of the plain field of tiles on every game roof, as roof-template shows)
ROOF_CAP = (3, 3)      # (a ridge cap along the cell's top edge: the cap over its top 0.36, its shadow to 0.40)
ROOF_CAP_W = 0.40      # (how far the cap reaches down each side of a ridge or hip, in floor tiles seen from above)
ROOF_VALLEY = (1, 1)   # (a valley's gutter along the cell's diagonal, top left to bottom right)
ROOF_VALLEY_W = 0.17   # (half the gutter's width across the diagonal, in tiles)
ROOF_VALLEY_RUN = 0.6  # (the part of the diagonal sampled, away from the cell's corners: 0.85 of a tile along it)
ROOF_SLOPED = 0.25     # (a roof face steeper than this, its normal's height, is a gable end or a wall: no caps or gutters)


def _roof_tex(planner, name, part="plain"):
    """A picture id for part of a roof's atlas, which the game lays a cell to a floor tile: "plain" its field of
    tiles, "cap" the strip of ridge cap down one side of a ridge or hip (u along the ridge, v down from it), "valley"
    the strip of gutter up one side of a valley (u along it, v out from its middle)."""
    import face3d
    if not name or name + "_txtr" not in planner._objects()["txtr"]:
        return None

    def make():
        w, h, px = planner.tex._load(name, face3d.TEXTURE_SIZE, get=lambda k: planner._obj_res("txtr", k))
        cw, ch = w / ROOF_CELLS, h / ROOF_CELLS
        if part == "valley":   # (the diagonal band turned to lie along u: the gutter's middle at v = 0)
            r, c = ROOF_VALLEY
            ow, oh = max(8, round(cw * ROOF_VALLEY_RUN * math.sqrt(2))), max(2, round(ch * ROOF_VALLEY_W))
            out = bytearray()
            for j in range(oh):
                off = (j + 0.5) / oh * ROOF_VALLEY_W / math.sqrt(2)
                for i in range(ow):
                    a = (1 - ROOF_VALLEY_RUN) / 2 + ROOF_VALLEY_RUN * (i + 0.5) / ow
                    x = min(w - 1, max(0, int((c + a + off) * cw)))
                    y = min(h - 1, max(0, int((r + a - off) * ch)))
                    out += px[4 * (y * w + x):4 * (y * w + x) + 4]
            return ow, oh, 0, bytes(out)
        r, c = ROOF_CAP if part == "cap" else ROOF_PLAIN
        x0, x1, y0 = round(c * cw), round((c + 1) * cw), round(r * ch)
        y1 = y0 + max(2, round(ch * ROOF_CAP_W)) if part == "cap" else round((r + 1) * ch)
        rows = b"".join(bytes(px[4 * (y * w + x0):4 * (y * w + x1)]) for y in range(y0, y1))
        return x1 - x0, y1 - y0, 0, rows

    tid = planner._tid("ob", name + "-" + part)
    return tid if planner._png(tid, make) else None


def _roof_lines(faces):
    """Where a lot's roofs need caps and gutters, from its stand-in roof triangles faces [(roof, corners, up normal)]:
    [("cap" | "valley", face index, (a, b), w)]: a strip on that face from the line a-b towards w (a unit direction in
    the face, across the line). A ridge or hip is an edge two faces of a roof share where they meet like a roof's top
    (each lies below the other's plane); a valley is where two roofs cut into each other (the game's own valleys: one
    roof's faces never meet that way), drawn on the part of each face that's above the other."""
    def sub(p, q):
        return (p[0] - q[0], p[1] - q[1], p[2] - q[2])

    def dot(p, q):
        return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]

    def across(n, a, b, toward):   # (the unit direction in a face, square to a-b, on toward's side)
        e = sub(b, a)
        w = (n[1] * e[2] - n[2] * e[1], n[2] * e[0] - n[0] * e[2], n[0] * e[1] - n[1] * e[0])
        ln = math.sqrt(dot(w, w)) or 1.0
        w = (w[0] / ln, w[1] / ln, w[2] / ln)
        return w if dot(w, sub(toward, a)) >= 0 else (-w[0], -w[1], -w[2])

    out, edges = [], {}
    key = lambda p: (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    for i, (_, P, n) in enumerate(faces):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges.setdefault(tuple(sorted((key(P[a]), key(P[b])))), []).append((i, 3 - a - b))
    for (a, b), share in edges.items():
        if len(share) != 2:
            continue
        (i, fi), (j, fj) = share
        if faces[i][0] != faces[j][0] or dot(faces[i][2], faces[j][2]) > 0.985 or min(faces[i][2][2], faces[j][2][2]) < ROOF_SLOPED:
            continue
        if dot(faces[i][2], sub(faces[j][1][fj], a)) < -0.01:   # (convex: the other face's far corner below this one)
            for f, far in ((i, fi), (j, fj)):
                out.append(("cap", f, (a, b), across(faces[f][2], a, b, faces[f][1][far])))
    for i in range(len(faces)):   # (two roofs cutting into each other: the line where their triangles meet)
        for j in range(i + 1, len(faces)):
            (ri, Pi, ni), (rj, Pj, nj) = faces[i], faces[j]
            if ri == rj or dot(ni, nj) > 0.985 or min(ni[2], nj[2]) < ROOF_SLOPED:
                continue
            if any(max(p[k] for p in Pi) < min(p[k] for p in Pj) - 0.01 or max(p[k] for p in Pj) < min(p[k] for p in Pi) - 0.01 for k in range(3)):
                continue
            seg = _tri_cut(Pi, ni, Pj, nj)
            if not seg or math.dist(*seg) < 0.1:
                continue
            a, b = seg
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
            for f, (n, other_n, other_p) in ((i, (ni, nj, Pj[0])), (j, (nj, ni, Pi[0]))):
                w = across(n, a, b, (mid[0] + n[0], mid[1] + n[1], mid[2] + n[2]))
                w = w if dot(other_n, sub((mid[0] + 0.1 * w[0], mid[1] + 0.1 * w[1], mid[2] + 0.1 * w[2]), other_p)) > 0 else (-w[0], -w[1], -w[2])
                out.append(("valley", f, (a, b), w))
    return _roof_seen(faces, out)


def _roof_seen(faces, lines):
    """The parts of the cap and valley lines that show on the roofs' top surface: roofs that overlap (the game builds
    one roof per piece, and pieces often run into each other) hide each other's hips and make crossings inside or along
    their ridges. A cap is kept where the surface falls away on both sides of it, a valley where it rises on both;
    the same strip twice (two overlapping pieces lying in one plane) is drawn once."""
    # (lines are faces' (roof, corners, normal) indices with their strips, as _roof_lines gives them)
    cells = {}
    for i, (_, P, n) in enumerate(faces):
        if n[2] < 0.05:
            continue
        for cx in range(int(math.floor(min(p[0] for p in P))), int(math.floor(max(p[0] for p in P))) + 1):
            for cy in range(int(math.floor(min(p[1] for p in P))), int(math.floor(max(p[1] for p in P))) + 1):
                cells.setdefault((cx, cy), []).append(i)

    def top(x, y, cap):   # (the highest roof over a point up to cap, or None: a roof well above is another layer, such
        # as a higher roof's eaves, which hides nothing from the side)
        best = None
        for i in cells.get((int(math.floor(x)), int(math.floor(y))), ()):
            (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = faces[i][1]
            d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
            if abs(d) < 1e-9:
                continue
            u = ((y2 - y3) * (x - x3) + (x3 - x2) * (y - y3)) / d
            v = ((y3 - y1) * (x - x3) + (x1 - x3) * (y - y3)) / d
            if min(u, v, 1 - u - v) < -1e-4:
                continue
            z = u * z1 + v * z2 + (1 - u - v) * z3
            if z <= cap:
                best = z if best is None or z > best else best
        return best

    out, seen = [], set()
    for kind, f, (a, b), w in lines:
        ln = math.dist(a, b)
        ex, ey = b[0] - a[0], b[1] - a[1]
        el = math.hypot(ex, ey)
        if el < 1e-6:
            continue
        px, py = -ey / el, ex / el   # (across the line, on the ground)
        steps = max(2, int(math.ceil(ln / 0.2)))
        ok = []
        for k in range(steps + 1):
            t = min(max(k / steps, 0.03), 0.97)
            x, y, z = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)
            up = 0.3 if kind == "cap" else 0.8
            h, s1, s2 = top(x, y, z + 0.3), top(x + px * 0.25, y + py * 0.25, z + up), top(x - px * 0.25, y - py * 0.25, z + up)
            good = h is not None and abs(h - z) < 0.04
            if good and kind == "cap":   # (the surface falls away on both sides, or ends there)
                good = all(s is None or s < z - 0.02 for s in (s1, s2))
            elif good:   # (a valley: the surface rises on both sides)
                good = s1 is not None and s2 is not None and s1 > z + 0.02 and s2 > z + 0.02
            ok.append(good)
        k = 0
        while k <= steps:   # (each run of seen samples becomes one strip)
            if not ok[k]:
                k += 1
                continue
            m = k
            while m + 1 <= steps and ok[m + 1]:
                m += 1
            if m > k:
                t0, t1 = (0.0 if k == 0 else k / steps), (1.0 if m == steps else m / steps)
                p0 = tuple(a[c] + (b[c] - a[c]) * t0 for c in range(3))
                p1 = tuple(a[c] + (b[c] - a[c]) * t1 for c in range(3))
                sig = (kind, tuple(sorted((tuple(round(c, 2) for c in p0), tuple(round(c, 2) for c in p1)))), tuple(round(c, 1) for c in w))
                if sig not in seen:
                    seen.add(sig)
                    out.append((kind, f, (p0, p1), w))
            k = m + 1
    return out


def _tri_cut(P, n, Q, m):
    """The segment where triangles P and Q (with their normals n and m) cross, or None."""
    def side(T, nn, o):
        return [nn[0] * (p[0] - o[0]) + nn[1] * (p[1] - o[1]) + nn[2] * (p[2] - o[2]) for p in T]

    def cuts(T, d):   # (where the triangle's edges cross the other's plane)
        out = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if (d[a] < 0) != (d[b] < 0) and abs(d[a] - d[b]) > 1e-9:
                t = d[a] / (d[a] - d[b])
                out.append(tuple(T[a][k] + t * (T[b][k] - T[a][k]) for k in range(3)))
        return out if len(out) == 2 else None

    sp, sq = cuts(P, side(P, m, Q[0])), cuts(Q, side(Q, n, P[0]))
    if not sp or not sq:
        return None
    line = (n[1] * m[2] - n[2] * m[1], n[2] * m[0] - n[0] * m[2], n[0] * m[1] - n[1] * m[0])
    at = lambda p: p[0] * line[0] + p[1] * line[1] + p[2] * line[2]
    sp.sort(key=at)
    sq.sort(key=at)
    lo = sp[0] if at(sp[0]) > at(sq[0]) else sq[0]
    hi = sp[1] if at(sp[1]) < at(sq[1]) else sq[1]
    return (lo, hi) if at(hi) - at(lo) > 1e-6 else None


def lot_paints(pkg):
    """(base texture, [paint layer textures]) of a lot's ground, or None."""
    for e in pkg.of_type(LOT_PAINTS):
        d = pkg.data(e)
        k = d.find(struct.pack("<I", LOT_PAINTS))
        if k < 0:
            return None
        try:
            k += 16   # (its type, version, width, height)
            n = d[k]
            base = d[k + 1:k + 1 + n].decode("latin1").lower()
            k += 1 + n
            cnt, = struct.unpack_from("<I", d, k)
            k += 4
            names = []
            for _ in range(min(cnt, LOT_PAINT_LAYERS)):
                n = d[k]
                names.append(d[k + 1:k + 1 + n].decode("latin1").lower())
                k += 1 + n
        except (struct.error, IndexError):
            return None
        if k > len(d):
            return None   # (cut short: a name runs past the end)
        return base, names
    return None


def lot_paint_map(pkg, k):
    """(w, h, blend bytes x major) of a lot's paint layer k, or None."""
    for e in pkg.of_type(LOT_PAINT_MAP):
        if e[2] != LOT_PAINT_FIRST + k:
            continue
        d = pkg.data(e)
        j = d.find(b"\x08c2DArray")
        if j < 0:
            return None
        try:
            w, h = struct.unpack_from("<2I", d, j + 9)
        except struct.error:
            return None
        body = d[j + 17:j + 17 + w * h]
        if not (2 <= w <= 1201 and 2 <= h <= 1201) or len(body) != w * h:
            return None
        return w, h, body
    return None


def lot_ground(planner, pkg, sig):
    """(base picture id, the page's ground layers {"detail", "paints": [[picture, detail, blend]], "map": [w, h],
    "rep": [...]}) of a lot's ground at full size, or None (then the stand-in's picture is drawn). sig: a name for
    this lot file as saved (its blend pictures are named from it)."""
    got = lot_paints(pkg)
    if not got:
        return None
    base, names = got
    btex = _ground_tex(planner, base)
    if not btex:
        return None
    out = {"detail": _ground_tex(planner, base + "_detail"), "paints": [], "rep": [1 / LOT_CANVAS_TILES, 1 / LOT_DETAIL_TILES]}
    for k, nm in enumerate(names):
        m = lot_paint_map(pkg, k)
        if not m or not any(m[2]):
            continue
        c = _ground_tex(planner, nm)
        if not c:
            continue
        w, h, body = m

        def make(w=w, h=h, body=body):   # (one row a y, x across, so the page reads it at (x, y))
            alpha = b"".join(body[y::h] for y in range(h))
            px = bytearray(b"\xff" * (4 * w * h))
            px[3::4] = alpha
            return w, h, 0, bytes(px)
        tid = "%s-p%d" % (sig, k)
        if not planner._png(tid, make):
            continue
        out["paints"].append([c, _ground_tex(planner, nm + "_detail"), tid])
        out["map"] = [w, h]
    return btex, out


def _wall_layer(pkg):
    """{wall id: (type, first pattern, second pattern)} from a lot's biggest wall layer, or {}: the first is on the side
    of a wall from A to B that its graph's first room is, (dy, -dx), the second the other (lotwalls.py; Phase 6)."""
    best = {}
    for e in pkg.of_type(LOT_WALL_LAYER):
        d = pkg.data(e)
        k = d.find(b"\x0acWallLayer")
        if k < 0:
            continue
        try:
            n, = struct.unpack_from("<i", d, k + 11)
            if not 0 <= n <= LOT_WALLS_MAX:
                continue
            got = {}
            for j in range(n):
                i, t, a, b = struct.unpack_from("<iiHH", d, k + 15 + 12 * j)
                got[i] = (t, a, b)
        except struct.error:
            continue
        if len(got) > len(best):
            best = got
    return best


def _wall_graph(pkg, ids):
    """[(id, (x1, y1), (x2, y2), level)] of a lot's walls in ids, from the wall graph holding most of them."""
    best = []
    for e in pkg.of_type(LOT_WALL_GRAPH):
        d = pkg.data(e)
        k = d.find(b"\x0acWallGraph")
        if k < 0:
            continue
        try:
            k += 11
            n = struct.unpack_from("<9i", d, k)[8]
            k += 36
            if not 0 <= n <= 4 * LOT_WALLS_MAX:
                continue
            nodes = {}
            for j in range(n):
                i, x, y, lv = struct.unpack_from("<iffi", d, k + 16 * j)
                nodes[i] = (x, y, lv)
            k += 16 * n
            m, = struct.unpack_from("<i", d, k)
            if not 0 <= m <= 4 * LOT_WALLS_MAX:
                continue
            k += 4 + 4 * m
            ne, = struct.unpack_from("<i", d, k)
            if not 0 <= ne <= LOT_WALLS_MAX:
                continue
            k += 4
            got = []
            for j in range(ne):
                wid, a, _, b, _ = struct.unpack_from("<5i", d, k + 20 * j)
                if wid in ids and a in nodes and b in nodes:
                    (x1, y1, lv), (x2, y2, _) = nodes[a], nodes[b]
                    if all(math.isfinite(v) and abs(v) <= LOT_REACH for v in (x1, y1, x2, y2)):
                        got.append((wid, (x1, y1), (x2, y2), lv))
        except struct.error:
            continue
        if len(got) > len(best):
            best = got
    return best


def lot_openings(planner, pkg, gone=()):
    """[[corner, ...]] of the doors, windows and arches on a lot: each one's box (its meshes' own, turned as it
    stands) in the lot's space, eight corners."""
    out, gone = [], set(gone)
    for n_rec, e in enumerate(pkg.of_type(0xFA1C39F7)):
        if n_rec in gone:
            continue
        rec = lot_object_record(pkg.data(e))
        if not rec or not LOT_OPENING.match(rec[0]):
            continue
        model, mats, pos, q = rec
        pts = [v for pc in _object_pieces(planner, model, mats) for v in pc[3]]
        if not pts:
            continue
        lo = [min(p[c] for p in pts) for c in range(3)]
        hi = [max(p[c] for p in pts) for c in range(3)]
        corners = []
        for cx in (lo[0], hi[0]):
            for cy in (lo[1], hi[1]):
                for cz in (lo[2], hi[2]):
                    w = _qturn(q, (cx, cy, cz))
                    corners.append((w[0] + pos[0], w[1] + pos[1], w[2] + pos[2]))
        out.append(corners)
    return out


def _roof_over(roofs):
    """roof_at(x, y, above): the height of the lowest roof over (x, y) that's higher than above (the lot's roof
    triangles [(p0, p1, p2)], seen from above), or None."""
    boxes = [(min(p[0] for p in T), max(p[0] for p in T), min(p[1] for p in T), max(p[1] for p in T), T) for T in roofs]

    def roof_at(x, y, above):
        best = None
        for x0, x1, y0, y1, ((ax, ay, az), (bx, by, bz), (cx, cy, cz)) in boxes:
            if not (x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6):
                continue
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(d) < 1e-9:
                continue
            l1 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
            l2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
            if l1 < -1e-6 or l2 < -1e-6 or l1 + l2 > 1 + 1e-6:
                continue
            z = l1 * az + l2 * bz + (1 - l1 - l2) * cz
            if z > above and (best is None or z < best):
                best = z
        return best
    return roof_at


def lot_wall_parts(planner, pkg, lv, place, turn, openings=(), roofs=()):
    """(parts, drawn): a lot's walls with their wallpapers at full size as page parts (one per wallpaper), and the
    walls drawn [(x1, y1, x2, y2, bottom, top)] in the lot's space, for leaving the stand-in's out there. roofs: the
    lot's roof triangles; a wall under a roof is cut to it, as the game cuts them (one beside a lower roof isn't)."""
    import face3d
    lay = _wall_layer(pkg)
    if not lay or not lv:
        return [], []
    walls = _wall_graph(pkg, lay)
    names = {}
    for e in pkg.of_type(0xCAC4FC40):
        if e[2] == LOT_WALL_MAP:
            names = _string_map(pkg.data(e))
    mats, texs, groups, drawn = {**floor_materials(planner), **_cc_cat(planner)["floormats"]}, {}, {}, []
    W, H, LD, hv = lv

    def tex_of(num):
        if num == NO_PATTERN:
            return None
        if num not in texs:
            nm = names.get(num, "")
            nm = mats.get(nm) or _catalog_scripts(planner)["walls"].get(nm) or nm
            texs[num] = next((t for t in (_material_tex(planner, c) for c in (nm, "wall_" + nm) if re.fullmatch(r"[a-z0-9_]+", c)) if t), None) if nm else None
        return texs[num]

    def height(L, x, y):
        i, j = int(round(x)), int(round(y))
        return hv[(L * W + i) * H + j] if 0 <= L < LD and 0 <= i < W and 0 <= j < H else None

    roof_at = _roof_over(roofs) if roofs else None
    for wid, (x1, y1), (x2, y2), g in walls:
        kind, a, b = lay[wid]
        ta, tb = tex_of(a), tex_of(b)
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy)
        if not (ta or tb) or (a != NO_PATTERN and not ta) or (b != NO_PATTERN and not tb) or not 0.5 <= ln <= 2.0:
            continue   # (a side the game's files haven't got, as a foundation's brick, which its own models draw: the stand-in's kept)
        z1, z2 = height(g + 1, x1, y1), height(g + 1, x2, y2)
        if z1 is None or z2 is None:
            continue
        t1, t2 = height(g + 2, x1, y1), height(g + 2, x2, y2)
        t1 = t1 if t1 is not None and t1 > z1 + 0.05 else z1 + 3.0
        t2 = t2 if t2 is not None and t2 > z2 + 0.05 else z2 + 3.0
        ux, uy = dx / ln, dy / ln
        # (the side its first pattern faces: (dy, -dx), where its graph's first room is. On the game's own 169 lots the
        # first room is on that side of all 29,451 whole-tile walls, and the first pattern is the outdoor one (siding,
        # brick, stucco) where that room is outdoors; 0.86 to 1.07 had the patterns the other way round (Phase 6))
        nx, ny = uy, -ux
        bot = lambda s: z1 + (z2 - z1) * s / ln
        rim = lambda s: t1 + (t2 - t1) * s / ln   # (its own top, which its wallpaper is laid from)
        under, attic = {}, kind == LOT_ATTIC
        if roof_at:   # (a roof over the wall, both sides of it, lower than its top: the wall stops at the roof; an attic
            # wall, the game's gables, goes from its floor up to the roof over it, however high)
            for k in range(int(math.ceil(ln / LOT_ROOF_STEP)) + 1):
                s = min(ln, k * LOT_ROOF_STEP)
                X, Y, above = x1 + ux * s, y1 + uy * s, bot(s) - 0.05   # (a roof from the wall's foot up: one whose eaves
                # sit on this floor covers the walls built on it, which the game hides under it)
                zs = [roof_at(X + nx * d, Y + ny * d, above) for d in (-0.2, 0.0, 0.2)]
                if attic:   # (the lowest of the roof over its middle and its faces: on a slope neither face shows through)
                    near = [z for z in (*zs, *[roof_at(X + nx * d, Y + ny * d, above) for d in (-0.05, 0.05)]) if z is not None]
                    if near:
                        under[s] = min(near) - LOT_ROOF_GAP
                elif None not in zs and min(zs) < rim(s) - 0.01:
                    under[s] = min(zs) - LOT_ROOF_GAP
        cut_at = sorted(under)
        drawn.append((x1, y1, x2, y2, min(z1, z2), max(t1, t2, *under.values())))
        if under and len(under) == int(math.ceil(ln / LOT_ROOF_STEP)) + 1 and all(z < bot(s) + 0.05 for s, z in under.items()):
            continue   # (wholly under the roof)

        def top(s):
            if not under:
                return rim(s)
            r = math.inf if attic else rim(s)
            for sa, sb in zip(cut_at, cut_at[1:]):   # (between two cut points the roof's height is read off in proportion)
                if sa <= s <= sb and sb - sa <= LOT_ROOF_STEP + 1e-6:
                    f = (s - sa) / (sb - sa) if sb > sa else 0.0
                    return max(bot(s), min(r, under[sa] + (under[sb] - under[sa]) * f))
            return max(bot(s), min(r, under[s])) if s in under else rim(s)
        # (openings through this wall: their extent along it and their heights, where they cross its line)
        holes = []
        for corners in openings:
            ss = [(p[0] - x1) * ux + (p[1] - y1) * uy for p in corners]
            ds = [(p[0] - x1) * nx + (p[1] - y1) * ny for p in corners]
            zs = [p[2] for p in corners]
            if min(ds) < -0.02 and max(ds) > 0.02 and max(ds) - min(ds) < 2.0 and min(ss) < ln - 0.05 and max(ss) > 0.05 \
                    and min(zs) < max(t1, t2) and max(zs) > min(z1, z2):
                holes.append((max(0.0, min(ss)), min(ln, max(ss)), min(zs), max(zs)))
        cuts = sorted({0.0, ln, *[h[0] for h in holes], *[h[1] for h in holes], *cut_at})
        span = None if kind in LOT_SKIRTS else 3.0
        for side, tid in ((1, ta), (-1, tb)):
            if not tid:
                continue
            V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
            ox, oy = side * nx * LOT_WALL_HALF, side * ny * LOT_WALL_HALF
            normal = turn(side * nx, side * ny, 0.0)
            for sa, sb in zip(cuts, cuts[1:]):
                if sb - sa < 1e-3:
                    continue
                mid = (sa + sb) / 2
                over = sorted((h[2], h[3]) for h in holes if h[0] <= mid <= h[1])
                bands, lo_z = [], None
                for hz0, hz1 in over + [(None, None)]:   # (the wall between the openings above each other)
                    bands.append((lo_z, hz0))
                    lo_z = hz1 if lo_z is None or hz1 is None else max(lo_z, hz1)
                for za, zb in bands:
                    q = []
                    for s in (sa, sb):
                        b_, t_ = bot(s), top(s)
                        lo = b_ if za is None else min(max(za, b_), t_)
                        hi = t_ if zb is None else min(max(zb, b_), t_)
                        q.append((s, lo, hi))
                    if all(hi - lo < 1e-3 for _, lo, hi in q):
                        continue
                    k = len(V)
                    for s, z in ((q[0][0], q[0][1]), (q[1][0], q[1][1]), (q[1][0], q[1][2]), (q[0][0], q[0][2])):
                        V.append(place(x1 + ux * s + ox, y1 + uy * s + oy, z))
                        u = s / ln if side > 0 else 1.0 - s / ln   # (the picture the right way round from its side)
                        tall = span or max(rim(s) - bot(s), 0.05)
                        uv.append((u, (rim(s) - z) / tall))
                        N.append(normal)
                    T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        if under:
            continue   # (its top's under the roof)
        tid = ta or tb   # (the top: a strip of the wallpaper's top edge)
        V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
        k = len(V)
        for x, y, z in ((x1 + nx * LOT_WALL_HALF, y1 + ny * LOT_WALL_HALF, t1), (x2 + nx * LOT_WALL_HALF, y2 + ny * LOT_WALL_HALF, t2),
                        (x2 - nx * LOT_WALL_HALF, y2 - ny * LOT_WALL_HALF, t2), (x1 - nx * LOT_WALL_HALF, y1 - ny * LOT_WALL_HALF, t1)):
            V.append(place(x, y, z))
            uv.append((0.5, 0.01))
            N.append((0.0, 0.0, 1.0))
        T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    parts = [{"mesh": dict(face3d.mesh_json(V, uv, T, N), wall=1, repeat=1), "tex": tid} for tid, (V, uv, T, N) in groups.items()]
    return parts, drawn


def _on_drawn_wall(drawn, tri):
    """Whether a stand-in wall triangle lies on walls drawn at full size (each of its corners on one of them)."""
    def on(X, Y, Z):
        for x1, y1, x2, y2, lo, hi in drawn:
            ln = math.hypot(x2 - x1, y2 - y1)
            s = ((X - x1) * (x2 - x1) + (Y - y1) * (y2 - y1)) / ln
            d = abs((X - x1) * (y2 - y1) - (Y - y1) * (x2 - x1)) / ln
            if d <= 0.05 and -0.05 <= s <= ln + 0.05 and lo - 0.1 <= Z <= hi + 0.1:
                return True
        return False
    return all(on(*p) for p, _ in tri)


LOT_FENCES = 0x2CB230B8   # (a fence's catalogue entry: its GUID, post, rail and diagonal rail models)


def _prop_set(d):
    """{key: value} of a game property set (0xCCA8E925, 0x2CB230B8 and the like), binary or XML; {} if it can't be
    read. Most catalogue entries are XML, but some packs' (the base game's catpatterns bundle) are binary."""
    if d[:4] == b"\xe0\x50\xe7\xcb":
        out = {}
        try:
            o, n = 10, struct.unpack_from("<I", d, 6)[0]
            for _ in range(min(n, 512)):
                typ, kl = struct.unpack_from("<2I", d, o); o += 8
                key = d[o:o + kl].decode("latin1").lower(); o += kl
                if typ == 0x0B8BEA18:
                    vl = struct.unpack_from("<I", d, o)[0]; o += 4
                    out[key] = d[o:o + vl].decode("latin1"); o += vl
                elif typ == 0xCBA908E1:
                    out[key] = str(d[o]); o += 1
                elif typ in (0xEB61E4F7, 0x0C264712, 0xABC78708):
                    out[key] = str(struct.unpack_from({0xEB61E4F7: "<I", 0x0C264712: "<i", 0xABC78708: "<f"}[typ], d, o)[0]); o += 4
                else:
                    break   # (a kind not known: what came before is kept)
        except (struct.error, IndexError):
            pass
        return out
    t = d[:8192].decode("utf-8", "replace")
    return {k.lower(): v for k, v in re.findall(r'key="([A-Za-z0-9_]{1,40})"[^>]*>([^<]{0,200})<', t)}


def _catalog_scripts(planner):
    """The game's own catalogue scripts (TSData/Res/Catalog/Scripts), read once: {"walls": {pattern name: material},
    "roofs": {pattern id: top texture}}. Lots name a few things by these rather than by catalogue GUID: a foundation's
    sides ("foundationbrick", the material wall_brick_base), a bare wall ("blank", wall_wallBoard), deck skirts and pool
    lips; and a roof with no pattern chosen is roofPattern 0 (roof-manor)."""
    _models = _cache(planner)
    if "_scripts" not in _models:
        walls, roofs = {}, {}
        for path in _game_catalogue_files(planner)[1]:
            try:
                with open(path, encoding="latin1") as f:
                    s = f.read()
            except OSError:
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
            if os.path.basename(path).lower().startswith("wall"):
                for m in re.finditer(r'^\s*wallPattern\s+"([^"]{1,80})"\s*\n\s*material\s+"([^"]{1,80})"', s, re.M):
                    walls.setdefault(m.group(1).lower(), m.group(2).lower())
            else:
                for m in re.finditer(r'^\s*roofPattern\s+(\d+)\s*\n\s*rooftop\s+"([^"]{1,80})"', s, re.M):
                    roofs.setdefault(int(m.group(1)), m.group(2).lower())
        _models["_scripts"] = {"walls": walls, "roofs": roofs}
    return _models["_scripts"]


def _lot_catalogue(planner):
    """Read the game's catalogue once for what lots name by GUID: roofs' top textures and fences' models."""
    _models = _cache(planner)
    if "_roofs" not in _models or "_fences" not in _models:
        from dbpf import Package
        roofs, fences = {}, {}
        for path in _game_catalogue_files(planner)[0]:
            try:
                pk = Package(path)
                for e in pk.of_type(0xACA8EA06):
                    kv = _prop_set(pk.data(e))
                    g, top = kv.get("guid", ""), kv.get("texturetop", "")
                    if g.isdigit() and kv.get("type", "").lower() == "roof" and re.fullmatch(r"[A-Za-z0-9_\-]{1,80}", top):
                        roofs[int(g)] = top.lower()
                for e in pk.of_type(LOT_FENCES):
                    kv = _prop_set(pk.data(e))   # (the base game's own fences are binary sets)
                    if kv.get("guid", "").isdigit() and re.fullmatch(r"[A-Za-z0-9_]+", kv.get("rail", "")):
                        fences[int(kv["guid"])] = tuple(kv.get(k, "").lower() for k in ("post", "rail", "diagrail"))
            except (OSError, ValueError, struct.error):
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
        _models["_roofs"], _models["_fences"] = roofs, fences
    return _models


def walk_over_fences(planner):
    """The catalogue GUIDs of the game's fences Sims step over (maywalkover 1: flowerbed edges, short brick walls, the
    Great Divide room dividers; 24 of the Legacy Collection's 188, 17 Dec 2026), read once. Research r63: the game
    gives a fence's walls "blocks" = maywalkover != 1 from this entry alone (the lot file keeps no copy), for its own
    fences and Downloads' alike; lot_health adds Downloads' (_cc_cat's "walkover"), theirs first."""
    _models = _cache(planner)
    if "_walkover" not in _models:
        from dbpf import Package
        got = set()
        for path in _game_catalogue_files(planner)[0]:
            try:
                pk = Package(path)
                for e in pk.of_type(LOT_FENCES):
                    kv = _prop_set(pk.data(e))
                    if kv.get("guid", "").isdigit() and kv.get("maywalkover", "") == "1":
                        got.add(int(kv["guid"]))
            except (OSError, ValueError, struct.error):
                continue
        _models["_walkover"] = got
    return _models["_walkover"]


def _walk_over_with_downloads(planner, view):
    """The fences Sims step over, the game's (walk_over_fences, where the planner has the game) and Downloads' (a
    lot_planner view's): a GUID in both goes by Downloads' entry, as the game loads Downloads last (r63)."""
    got = set(walk_over_fences(planner)) if getattr(planner, "install", None) is not None else set()
    cc = _cc_cat(view).get("walkover", {})
    return (got - set(cc)) | {g for g, w in cc.items() if w}


def fence_models(planner):
    """{catalogue GUID: (post, rail, diagonal rail)} model names for the game's fences and railings (read once). A
    lot's wall layer gives a fence's GUID where a wall gives its kind. (1.05) Downloads' own too."""
    return {**_lot_catalogue(planner)["_fences"], **_cc_cat(planner)["fences"]}


def lot_fence_parts(planner, pkg, lv, place, turn):
    """(parts, more, drawn): a lot's fences and railings as the game's own models (a rail along each tile edge, the
    diagonal rail across a tile, sloped where its ends differ in height as on stairs, and a post at each corner),
    solid parts and see-through ones (more) as lot_objects gives them, and where they stand as lot_wall_parts'
    drawn, for leaving the stand-in's pictures out there."""
    import face3d
    lay = _wall_layer(pkg)
    if not lay or not lv:
        return [], [], []
    fences = fence_models(planner)
    W, H, LD, hv = lv

    def height(L, x, y):
        i, j = int(round(x)), int(round(y))
        return hv[(L * W + i) * H + j] if 0 <= L < LD and 0 <= i < W and 0 <= j < H else None

    merged, drawn, posts = {}, [], {}

    def lay_piece(pieces, x1, y1, z1, x2, y2, z2, reach):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        c, s = dx / ln, dy / ln
        top = 0.0
        for tid, blended, alpha, V, uv, T, N in pieces:
            m = merged.setdefault((tid, blended, alpha), ([], [], [], []))
            base = len(m[0])
            for vx, vy, vz in V:
                f = min(1.0, max(0.0, vx / reach)) if reach else 0.0
                m[0].append(place(x1 + vx * c * ln / (reach or ln) - vy * s, y1 + vx * s * ln / (reach or ln) + vy * c, z1 + (z2 - z1) * f + vz))
                top = max(top, vz)
            m[1].extend(uv)
            m[2].extend((a + base, b + base, cc + base) for a, b, cc in T)
            m[3].extend(turn(nx * c - ny * s, nx * s + ny * c, nz) for nx, ny, nz in N)
        return top

    for wid, (x1, y1), (x2, y2), g in _wall_graph(pkg, lay):
        models = fences.get(lay[wid][0] & 0xFFFFFFFF)
        if not models:
            continue
        z1, z2 = height(g + 1, x1, y1), height(g + 1, x2, y2)
        ln = math.hypot(x2 - x1, y2 - y1)
        if z1 is None or z2 is None or not 0.5 <= ln <= 2.0:
            continue
        diag = abs(x2 - x1) > 0.01 and abs(y2 - y1) > 0.01
        rail = models[2] if diag and models[2] else models[1]
        pieces = _object_pieces(planner, rail, {})
        if not pieces:
            continue
        reach = math.sqrt(2.0) if diag else 1.0   # (the length the game's rail models are made to)
        top = lay_piece(pieces, x1, y1, z1, x2, y2, z2, reach)
        for x, y, z in ((x1, y1, z1), (x2, y2, z2)):
            posts.setdefault((round(x, 2), round(y, 2), round(z, 2)), models[0])
        drawn.append((x1, y1, x2, y2, min(z1, z2), max(z1, z2) + max(top, 0.3) + 0.05))
    for (x, y, z), post in posts.items():
        pieces = _object_pieces(planner, post, {}) if post else []
        if pieces:
            lay_piece(pieces, x, y, z, x + 1.0, y, z, 0.0)
    parts, more = [], []
    for (tid, blended, alpha), (V, uv, T, N) in merged.items():
        piece = face3d.mesh_json(V, uv, T, N)
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": dict(piece, **({"cut": alpha / 255} if alpha else {})), "tex": tid})
    return parts, more, drawn


def roof_patterns(planner):
    """{catalogue GUID: roof top texture name} for the game's roofs (read once), and (1.05) Downloads' own."""
    return {**_lot_catalogue(planner)["_roofs"], **_cc_cat(planner)["roofs"]}


# (Studio 1.05, part C) Custom content on lots. A lot names its things by model and its floors, wallpapers, fences
# and roofs by catalogue GUID; any of them may be in the game's Downloads folder rather than the game. lot_planner
# gives lot_stage and lot_thing the furniture index with Downloads' object parts over the game's (as the game loads
# Downloads after its own packages) and Downloads' catalogue entries for floors, walls, fences and roofs. Only
# packages holding an object (OBJD), a recolour (MMAT) or one of those catalogue entries are read, so a folder of
# clothes and hair costs only its index. Where Downloads has none of them, lots are drawn as before, unchanged.
LOT_CC_CATALOGUE = (0xCCA8E925, 0xACA8EA06, LOT_FENCES)


class _LotView(_CCObjects):
    """_CCObjects for a lot: the game's index and Downloads' together, Downloads' first; a texture of Downloads'
    gets a picture id of its own (a game texture keeps its usual one); the Studio's lists are the planner's."""

    def __init__(self, planner, idx, cat):
        super().__init__(planner, idx)
        self.cc_cat = cat
        self.__dict__["_studio_lists"] = _cache(planner)
        self._merged = None

    def _objects(self):
        game = self._planner._objects()
        if self._merged is None or self._merged[0] is not game:
            self._merged = (game, {k: {**game.get(k, {}), **self._idx.get(k, {})} for k in set(game) | set(self._idx)})
        return self._merged[1]

    def _tid(self, kind, name, *a):
        import face3d
        cc = face3d.bare(name) + "_txtr" in self._idx.get("txtr", {})
        return self._planner._tid(("c" if cc else "") + kind, name, *a)

    def object_nodes(self, base):
        import face3d
        return face3d.Planner.object_nodes(self, base)


def _hood_downloads(hood_dir):
    """The Downloads folder of the game a neighbourhood folder is in (beside its Neighborhoods folder)."""
    return discovery.downloads_of(discovery.user_dir_of(os.path.abspath(hood_dir)))


def _cc_cat(planner):
    """Downloads' floors and walls ({GUID in hex: material}), roofs and fences (as the game's tables), and whether
    Sims may step over each fence ({GUID: True or False}), for a lot_planner view; empty ones for the planner itself."""
    return getattr(planner, "cc_cat", None) or {"floormats": {}, "roofs": {}, "fences": {}, "walkover": {}}


def lot_planner(planner, downloads=None):
    """(1.05) The planner to draw a lot with: a _LotView when Downloads has objects, recolours or lot coverings,
    else the planner itself. Worked out once per reading of the install."""
    import face3d
    install = getattr(planner, "install", None)
    if downloads and install is not None:
        try:
            # (Part 9) under the planner's own lock, as every other reading of the index is: a new index swapped in
            # part-way through a face would give it package numbers from the old one
            with planner.__dict__.setdefault("_work", threading.Lock()):
                install.ready(downloads)
        except Exception as e:  # noqa: BLE001 - the game's own things are still drawn
            log.info("Studio: Downloads couldn't be read for a lot: %s", e)
    idx = getattr(install, "idx", None)
    if not idx:
        return planner
    cache = _cache(planner)
    got = cache.get("_cc_lot")
    if got and got[0] is idx:
        return got[1] or planner
    with _CC_OBJ_LOCK:
        got = cache.get("_cc_lot")
        if got and got[0] is idx:
            return got[1] or planner
        kinds = {face3d.T_CRES: "cres", face3d.T_SHPE: "shpe", face3d.T_GMND: "gmnd", face3d.T_GMDC: "gmdc", face3d.T_TXMT: "txmt",
                 face3d.T_TXTR: "txtr", face3d.T_LIFO: "txtr"}
        parts, cat, found = {v: {} for v in kinds.values()}, {"floormats": {}, "roofs": {}, "fences": {}, "walkover": {}}, 0
        wanted = {face3d.T_OBJD, face3d.T_MMAT, *LOT_CC_CATALOGUE}
        for p in idx["pkgs"][idx.get("cc_from", len(idx["pkgs"])):]:
            try:
                entries = list(face3d._package_index(p))
                if not any(e[0] in wanted for e in entries):
                    continue
                found += 1
                with safefile.open_shared(p) as fh:
                    total = os.fstat(fh.fileno()).st_size
                    for t, g, i, i2, off, size, comp in entries:
                        if size > 32 << 20:
                            continue
                        kind = kinds.get(t)
                        if kind:
                            name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=2400 if kind == "cres" else 300, total=total))
                            if name:
                                parts[kind].setdefault(face3d.bare(name), (p, off, size, comp))
                        elif t in LOT_CC_CATALOGUE and size <= 1 << 20:
                            kv = _prop_set(face3d._read_from(fh, off, size, comp, total=total))
                            gid = kv.get("guid", "")
                            if not gid.isdigit():
                                continue
                            if t == LOT_FENCES:
                                cat["walkover"].setdefault(int(gid), kv.get("maywalkover", "") == "1")   # (r63: missing is 0)
                                if re.fullmatch(r"[A-Za-z0-9_]+", face3d.bare(kv.get("rail", ""))):
                                    cat["fences"].setdefault(int(gid), tuple(face3d.bare(kv.get(k, "")) for k in ("post", "rail", "diagrail")))
                            elif kv.get("type", "").lower() == "roof":
                                top = face3d.bare(kv.get("texturetop", ""))
                                if re.fullmatch(r"[a-z0-9_\-]{1,80}", top):
                                    cat["roofs"].setdefault(int(gid), top)
                            else:
                                mat = face3d.bare(kv.get("material", ""))
                                if re.fullmatch(r"[a-z0-9_]{1,80}", mat):
                                    cat["floormats"].setdefault("%x" % int(gid), mat)
            except (OSError, ValueError, struct.error):
                continue
        view = _LotView(planner, parts, cat) if found and (any(parts.values()) or any(cat.values())) else None
        cache["_cc_lot"] = (idx, view)
        return view or planner


def lot_roofs(pkg):
    """[(x0, x1, y0, y1, pattern GUID)] of a lot's roofs, or []."""
    for e in pkg.of_type(LOT_ROOFS):
        d = pkg.data(e)
        k = d.find(struct.pack("<I", LOT_ROOFS))
        if k < 0:
            return []
        try:
            ver, n = struct.unpack_from("<2I", d, k + 4)
            size = {1: 36, 2: 40}.get(ver, 44)   # (2 adds the pitch, 3 one more number; the pattern stays at byte 32)
            if not 0 <= n <= 4096:
                return []
            out = []
            for j in range(n):
                _, xa, ya, _, xb, yb, _, _, guid = struct.unpack_from("<iffiffiiI", d, k + 12 + size * j)
                out.append((min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), guid))
            return out
        except struct.error:
            return []
    return []


def _level_at(lv, level, x, y):
    """A floor's height at (x, y) on the lot (between grid corners, in proportion), or None past its levels."""
    w, h, dep, vals = lv
    if not 0 <= level < dep:
        return None
    x, y = min(max(x, 0.0), w - 1.0), min(max(y, 0.0), h - 1.0)
    x0, y0 = min(int(x), w - 2), min(int(y), h - 2)
    fx, fy = x - x0, y - y0
    at = lambda i, j: vals[level * w * h + i * h + j]
    return (at(x0, y0) * (1 - fx) * (1 - fy) + at(x0 + 1, y0) * fx * (1 - fy)
            + at(x0, y0 + 1) * (1 - fx) * fy + at(x0 + 1, y0 + 1) * fx * fy)


def lot_stage(planner, hood_dir, lot_id, where="front", objects=False, at=None, level=None, gone=(), near=False, lit=False, downloads=None):
    """A lot as the page draws a room: {"body": {"parts": [...]}, "room": True, "lot": {...}}, or None if its file
    has no model. where: the spot at the scene's middle ("front": before the buildings on the lot's front side,
    "inside": the middle of the buildings, "middle": the middle of the lot); (13d) at: (x, y) on the lot instead,
    level: the floor the scene stands on (1 the ground; None: a house's floor where the spot is on its foundation,
    else the ground), gone: the things on the lot left out (their record numbers: taken into the scene or removed),
    near: a floor asked for with no tile at the spot goes to its nearest tile (else to the ground); lit (1.05): the
    lot's lights on, for an evening or night scene. downloads (Phase 6, Lot history): the Downloads folder to draw with,
    where hood_dir is a copy out of a backup."""
    import face3d
    import hoodmap
    from dbpf import Package
    path = _lot_files(hood_dir).get(lot_id)
    if not path:
        return None
    planner = lot_planner(planner, downloads or _hood_downloads(hood_dir))   # (1.05: with Downloads' things and coverings)
    try:
        lot_tables(planner)   # (1.05: from the data folder where they were read before)
    except Exception as e:  # noqa: BLE001 - each table is read on its own when it's wanted, as before
        log.info("Studio: the lot tables couldn't be had: %s", e)
    p = Package(path)
    gmdc = list(p.of_type(hoodmap.T_GMDC))
    if not gmdc:
        return None
    parts = hoodmap._gmdc_parts(p.data(gmdc[0]))
    terrain = parts.get("terrain") or []
    if not terrain:
        return None
    # (0.74: a damaged file's corners can be anything; the game's lots and the street round them stay well inside this)
    for tris in parts.values():
        for t in tris:
            for (X, Y, Z), _ in t:
                if not (-LOT_REACH <= X <= LOT_REACH and -LOT_REACH <= Y <= LOT_REACH and -LOT_REACH <= Z <= LOT_REACH):
                    return None
    tex = {}
    for e in p.of_type(hoodmap.T_TXTR):
        d = p.data(e)
        k = d.find(b"cSGResource")
        nm = d[k + 20:k + 20 + d[k + 19]].decode("latin1").lower() if k >= 0 else ""
        tex[nm.split("!")[-1].replace("_txtr", "")] = d
    xs = [v[0][0] for t in terrain for v in t]
    ys = [v[0][1] for t in terrain for v in t]
    walls = [v[0] for n, tris in parts.items() if n.startswith("walls") for t in tris for v in t]
    if where == "inside" and walls:
        sx, sy = (min(w[0] for w in walls) + max(w[0] for w in walls)) / 2, (min(w[1] for w in walls) + max(w[1] for w in walls)) / 2
    elif where == "front" and walls:   # (the lot's front is its y = 0 side, where the game puts the street: to check in game)
        sx, sy = (min(w[0] for w in walls) + max(w[0] for w in walls)) / 2, max(min(ys) + 1.0, min(w[1] for w in walls) - 3.0)
    else:
        sx, sy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    if at is not None:   # (13d: a spot the player picked, kept on the lot)
        sx, sy = min(max(at[0], min(xs)), max(xs)), min(max(at[1], min(ys)), max(ys))
    sz = _height_at(terrain, sx, sy)
    lv = lot_levels(p)
    tiles = lot_tiles(p)
    if level and level > 1 and tiles and lv:   # (a floor with no tile at the spot, as off the house: the ground instead)
        tw, th, tdep, tv = tiles
        i, j = int(sx), int(sy)
        on = lambda a, b: level < tdep and 0 <= a < tw and 0 <= b < th and any(tv[((level * tw + a) * th + b) * 4:((level * tw + a) * th + b) * 4 + 4])
        if not on(i, j):
            best = min(((a - i) ** 2 + (b - j) ** 2, a, b) for a in range(tw) for b in range(th) if on(a, b)) if near and level < tdep else None
            if best and min(xs) <= best[1] + 0.5 <= max(xs) and min(ys) <= best[2] + 0.5 <= max(ys):
                sx, sy = best[1] + 0.5, best[2] + 0.5
                sz = _height_at(terrain, sx, sy)
            else:
                level = None
    top = max((z for z in (v[0][2] for n, tris in parts.items() if n.startswith("walls") for t in tris for v in t)), default=sz)
    floors = [[1, 0.0]]
    if lv:
        ground = _level_at(lv, 1, sx, sy)
        for L in range(2, lv[2]):
            z = _level_at(lv, L, sx, sy)
            if z is None or z > top - 0.5:   # (a floor with nothing built on it: not offered)
                break
            floors.append([L, z - ground])
        if level is None and len(floors) > 1 and 0 < floors[1][1] < LOT_FOUNDATION:   # (on a foundation: its floor)
            level = 2
        if level and level > 1 and any(L == level for L, _ in floors):
            sz += dict(floors)[level]
    level = level if any(L == level for L, _ in floors) else 1
    floors = [[L, round(z - (sz - _height_at(terrain, sx, sy)), 3)] for L, z in floors]
    # (the ground's texture mapping, for the roofs, which have none: u = a x + c, v = b y + d, as the map's pictures)
    ground = [v for t in terrain for v in t if v[1]]
    su, sv = (1 / 64, 0.0), (-1 / 64, 1.0)
    if len(ground) >= 3:
        gx, gy = [v[0][0] for v in ground], [v[0][1] for v in ground]
        gu, gv = [v[1][0] for v in ground], [v[1][1] for v in ground]
        if max(gx) > min(gx) and max(gy) > min(gy):
            ia, ib, ja, jb = gx.index(max(gx)), gx.index(min(gx)), gy.index(max(gy)), gy.index(min(gy))
            a = (gu[ia] - gu[ib]) / (gx[ia] - gx[ib])
            b = (gv[ja] - gv[jb]) / (gy[ja] - gy[jb])
            su, sv = (a, gu[ib] - a * gx[ib]), (b, gv[jb] - b * gy[jb])
    prefix = os.path.basename(os.path.normpath(hood_dir)).lower()

    def on_grass(r):   # (the lot's own ground paint is see-through where the neighbourhood's grass shows: laid on a lawn green)
        w, h, px = r
        out = bytearray(px)
        for k in range(0, len(out), 4):
            al = out[k + 3] / 255.0
            for c, g in ((0, LOT_GRASS[0]), (1, LOT_GRASS[1]), (2, LOT_GRASS[2])):
                out[k + c] = int(out[k + c] * al + g * (1 - al))
            out[k + 3] = 255
        return w, h, bytes(out)

    def texture(name):
        d = tex.get(name)
        if d is None:
            return None
        # (named with the lot file's time and size: a lot saved again gets new names, never an old cached picture)
        st = os.stat(path)
        tid = "l2-%s-%d-%x-%x-%s" % (re.sub(r"[^a-z0-9_]", "", prefix)[:12], lot_id, st.st_mtime_ns, st.st_size, re.sub(r"[^a-z0-9_]", "", name)[:40])
        def make():
            r = hoodmap._texture(d)
            if r and name == "terrain":
                r = on_grass(r)
            return (r[0], r[1], 0, r[2]) if r else None
        got = planner._png(tid, make)
        return tid if got else None

    # (0.87) the ground, walls and roofs at the game's full size where the lot's records and the game's files allow
    st = os.stat(path)
    sig = "l3-%s-%d-%x-%x" % (re.sub(r"[^a-z0-9_]", "", prefix)[:12], lot_id, st.st_mtime_ns, st.st_size)
    place = lambda X, Y, Z: (sx - X, sy - Y, Z - sz)
    turn = lambda nx, ny, nz: (-nx, -ny, nz)
    try:
        ground = lot_ground(planner, p, sig)
    except Exception as e:  # noqa: BLE001 - the stand-in's ground picture instead
        log.info("Studio: a lot's ground couldn't be read: %s", e)
        ground = None
    try:
        roof_tris = [tuple(v[0] for v in tri) for n, tris in parts.items() if n.startswith("roo") for tri in tris]
        wall_parts, drawn = lot_wall_parts(planner, p, lv, place, turn, lot_openings(planner, p, gone), roof_tris)
    except Exception as e:  # noqa: BLE001 - the stand-in's walls instead
        log.info("Studio: a lot's walls couldn't be read: %s", e)
        wall_parts, drawn = [], []
    try:
        fence_parts, fence_more, fence_drawn = lot_fence_parts(planner, p, lv, place, turn)
    except Exception as e:  # noqa: BLE001 - the stand-in's fences instead
        log.info("Studio: a lot's fences couldn't be read: %s", e)
        fence_parts, fence_more, fence_drawn = [], [], []
    drawn = drawn + fence_drawn
    try:
        roofs, roof_tex = lot_roofs(p), roof_patterns(planner)
    except Exception as e:  # noqa: BLE001 - the stand-in's roof picture instead
        log.info("Studio: a lot's roofs couldn't be read: %s", e)
        roofs, roof_tex = [], {}

    def roof_of(tri):   # (the roof a triangle belongs to: the smallest whose corners, a tile out for the eaves, hold its middle)
        if not roofs:
            return None, None
        cx, cy = sum(v[0][0] for v in tri) / 3, sum(v[0][1] for v in tri) / 3
        hold = [r for r in roofs if r[0] - 1 <= cx <= r[1] + 1 and r[2] - 1 <= cy <= r[3] + 1]
        guid = min(hold, key=lambda r: (r[1] - r[0]) * (r[3] - r[2]))[4] if hold else max({r[4] for r in roofs}, key=[r[4] for r in roofs].count)
        name = roof_tex.get(guid) or _catalog_scripts(planner)["roofs"].get(guid)
        return name, _roof_tex(planner, name)

    out, groups, roof_faces = [], {}, []
    for name, tris in parts.items():
        kind = "terrain" if name == "terrain" else "walls" if name.startswith("walls") else "roofs" if name.startswith("roo") else ""
        if not kind:
            continue   # (the "slices": flat pictures of objects, left out for now)
        full = kind == "terrain" and ground
        tid = ground[0] if full else texture(name if kind == "walls" else kind)
        if not tid:
            continue
        for tri in tris:
            (p0, _), (p1, _), (p2, _) = tri
            ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            if kind != "walls" and nz < 0:
                nx, ny, nz = -nx, -ny, -nz
            if kind == "walls" and drawn and abs(nz) < 0.3 * ln and _on_drawn_wall(drawn, tri):
                continue   # (drawn at full size)
            atlas, rt = roof_of(tri) if kind == "roofs" else (None, None)
            if rt:
                roof_faces.append((name, atlas, [v[0] for v in tri], (nx / ln, ny / ln, nz / ln)))
            key = (kind, rt or tid)
            V, uv, T, N = groups.setdefault(key, ([], [], [], []))
            k = len(V)
            hx, hy = (nx / ln, ny / ln) if rt else (0.0, 0.0)
            down = math.hypot(hx, hy)
            for (X, Y, Z), t in tri:   # (half turned about the spot: the lot's front faces Scene's camera, the buildings behind the Sims)
                V.append((sx - X, sy - Y, Z - sz))
                if full:
                    uv.append((X, Y))   # (the lot's own metres: the page lays each texture at its own scale)
                elif rt and down > 0.05:   # (one cell to a floor tile seen from above, its rows of tiles along the eave, as the game lays them)
                    ex, ey = -hy / down, hx / down
                    uv.append((X * ex + Y * ey, (X * hx + Y * hy) / down))
                elif rt:
                    uv.append((X, Y))
                else:
                    uv.append(t if t and kind != "roofs" else (su[0] * X + su[1], sv[0] * Y + sv[1]))
                N.append((-nx / ln, -ny / ln, nz / ln))
            T.append((k, k + 1, k + 2))
    try:   # (ridge and hip caps, and the gutters where roofs meet, from the atlas as the game lays them)
        lines = _roof_lines([(f[0], f[2], f[3]) for f in roof_faces]) if len(roof_faces) < 800 else []
    except Exception as e:  # noqa: BLE001 - the roofs are still drawn, without them
        log.info("Studio: a lot's roof caps couldn't be worked out: %s", e)
        lines = []
    for what, f, (a, b), w in lines:
        tid = _roof_tex(planner, roof_faces[f][1], what)
        if not tid:
            continue
        n = roof_faces[f][3]
        flat = math.hypot(w[0], w[1])
        reach = (ROOF_CAP_W if what == "cap" else ROOF_VALLEY_W) / max(flat, 0.3)   # (so many tiles seen from above)
        lift = 0.02 if what == "cap" else 0.015
        ln = math.dist(a, b)
        run = 1.0 if what == "cap" else ROOF_VALLEY_RUN * math.sqrt(2)
        V, uv, T, N = groups.setdefault(("roofs", tid), ([], [], [], []))
        k = len(V)
        for (X, Y, Z), u, v in ((a, 0.0, 0.0), (b, ln / run, 0.0), (tuple(b[i] + reach * w[i] for i in range(3)), ln / run, 1.0),
                                (tuple(a[i] + reach * w[i] for i in range(3)), 0.0, 1.0)):
            X, Y, Z = X + lift * n[0], Y + lift * n[1], Z + lift * n[2]
            V.append((sx - X, sy - Y, Z - sz))
            uv.append((u, min(max(v, 0.002), 0.998)))
            N.append((-n[0], -n[1], n[2]))
        T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    for (kind, tid), (V, uv, T, N) in groups.items():
        if not T:
            continue
        # (13d) which kind each part is, for the page's walls up, cut away or down, and its floors shown
        extra = {"terrain": {"ground": 1}, "walls": {"wall": 1, "cut": 0.5}, "roofs": {"roof": 1}}[kind]   # (the stand-in's fences: see-through where the game's are)
        if kind == "terrain" and ground:
            extra = dict(extra, repeat=1, terr=ground[1])
        elif kind == "roofs" and tid != texture("roofs"):
            extra = dict(extra, repeat=1)
        out.append({"mesh": dict(face3d.mesh_json(V, uv, T, N), **extra), "tex": tid})
    out += wall_parts + fence_parts
    if not out:
        return None
    try:
        out += lot_floor_parts(planner, p, lv, (min(xs), max(xs), min(ys), max(ys)), lambda X, Y, Z: (sx - X, sy - Y, Z - sz))
    except Exception as e:  # noqa: BLE001 - the lot is still drawn without its floors
        log.info("Studio: a lot's floors couldn't be laid: %s", e)
    more, things, listed, moves, flicker = list(fence_more), None, None, None, None
    if objects:   # (0.83: the things on the lot, each the game's own model where it stands)
        try:
            got = lot_objects(planner, p, lambda X, Y, Z: (sx - X, sy - Y, Z - sz), lambda nx, ny, nz: (-nx, -ny, nz), gone, lit)
        except Exception as e:  # noqa: BLE001 - the lot shell is still drawn without them
            log.info("Studio: a lot's objects couldn't be drawn: %s", e)
            got = None
        if got:
            out += got["parts"]
            more += got["more"]
            things = got["counts"]
            listed = got["things"]
            moves = got.get("moves")
            flicker = got.get("flicker")
    info = {"w": round(max(xs) - min(xs)), "d": round(max(ys) - min(ys)), "spot": [round(sx, 3), round(sy, 3)], "level": level, "floors": floors}
    if lv and lv[2] > 2:   # (a house on a foundation anywhere on the lot: its floors are named from the foundation's)
        W, H, _, hv = lv
        if any(0 < hv[2 * W * H + k] - hv[W * H + k] < LOT_FOUNDATION for k in range(W * H)):
            info["found"] = 1
    if things:
        info["things"] = things
    return {"body": {"parts": out}, "hair": {"more": more} if more else None, "room": True, "noshadow": True, "noframe": True, "label": "Lot", "slots": [], "use": "",
            "lot": info, **({"things": listed} if listed else {}), **({"moves": moves} if moves else {}), **({"flicker": True} if flicker else {})}


# ---------------------------------------------------------------- the things on a lot (0.83, the plan's 13c)
# Each placed object has a record (0xFA1C39F7, "cObject": OpenTS2 and the step 13 notes) with its model's name, the
# materials it's dressed in (its recolour: material, then the mesh group it's for), and where it stands on the lot
# (x, y, z in metres from the lot's corner, the same space as the lot's own model, then a quaternion x, y, z, w).
# The model is the game's own piece by that name (the Objects packages' index, as furniture is drawn), its shadows
# and lower-detail copies left out. Custom objects aren't in that index yet, so they're counted and left out.
LOT_TRIS = 250000       # (at most this many triangles of objects on one lot: a big community lot stays drawable)
LOT_OBJ_SKIP = re.compile(r"^(|null|nomodel|nullmodel|.*marker|.*controller|.*portal.*|.*emitter.*|.*effectsholder|stepoverobject|groupconversation.*)$")   # (the game's invisible helpers)


def _s7(d, o):
    """A 7-bit-length string at o (WDB style): (text, the offset after it). ValueError past the end."""
    n = sh = 0
    while True:
        if o >= len(d) or sh > 28:
            raise ValueError("cut short")
        b = d[o]
        o += 1
        n |= (b & 0x7F) << sh
        sh += 7
        if b < 0x80:
            break
    if o + n > len(d):
        raise ValueError("cut short")
    return d[o:o + n].decode("latin1"), o + n


# (Phase 6 extra) Lot check: each lot in a neighbourhood, for things the player would want to know before playing it.
# - Custom content it needs that's missing: placed things whose model is in neither the game nor Downloads (the game
#   leaves them out, or shows an error box when the lot loads).
# - How busy it is: its placed things, and the busiest of the neighbourhood (three times the middle lot's count, and at
#   least LOT_BUSY), since every placed thing's model and textures stay in memory while the lot is open.
# - Crashes on it, from the game's own crash reports (stability.py), and which of those were near its memory limit.
# - Rooms Sims can't reach (lot_reach), with the things in them.
LOT_CHECK_GAME_MADE = re.compile(r"staircasemodular|(?:a[fmu]|c[fmu]|e[fmu]|p[fmu]|t[fmu]|y[fmu])?accessory")
LOT_BUSY = 800   # (16 Dec: at 400 and twice the middle, 6 to 11 lots of each shipped neighbourhood were called busy;
# 17 Dec, leftover records left out (lot_leftovers): the busiest shipped lot has 698 things, so none is called busy)
LOT_CHECK_CRASHES = 200   # (newest crash reports read)


# (Phase 6 extra) Can Sims reach every room? Research r21's recipe, on the lot's own records (nothing is saved per lot:
# the game links rooms as it loads them). Areas are (level, room) from the room map (c3DArray instance 9, four u16 room
# numbers a tile, one per quarter, laid as the floor tiles are); room 0 is outside on each level. Joined by:
# - doors, archways, gates and secret bookcases (models door*, arch*, *gate*, bookcasesecret*): the tile they stand on
#   and the ones before and behind it along their yaw (0: -y, 90: +x, 180: +y, 270: -x; 1,915 doors on the Legacy copy
#   face the room they open into; a secret bookcase faces its own);
# - "Connected Arch" markers: their tile and the four round it;
# - modular stairs: from each "Portal - A" piece (a step below the floor it reaches) down its line of steps, a quarter
#   tile and 0.1875 m apart, to the lowest (an End stands on the floor below), joining the tiles past each end;
# - straight object stairs (staircasestraight*, r66): the room under the Lo Pad to the room under the Hi Pad a storey up;
# - other one-piece stairs (spiral and the like; most parts without a record): the base's rooms to every room a storey
#   up within 5 tiles, which errs towards reachable.
# "Route - Step Over" helpers are left out: the engine puts one on a thing Sims may walk over (a garden spotlight),
# within its own tile, and it joins no rooms (r21, settled 16 Dec).
# The walk starts at the arrival point ("Portal - Pedestrian") and the ground floor's room 0. Elevators (no shipped
# lot has one) and a live portal with no step under it aren't followed, so a lot with them and a shut room isn't
# judged; with none shut it is, since a crossing not followed can only make rooms look shut. A pool's water is its own
# room on level -1 (r65), and level -1 is only ever a pool's: its rooms aren't said (a pool with no ladder traps Sims,
# which isn't this check's business), so ladders and diving boards needn't be followed. A lot file with no records at
# all is an empty lot (r65: F001 Lot 1, N002 Lot 32's "188 Road to Nowhere"): nothing shut. Only rooms with a floor laid
# in most of their tiles count (planters and fenced beds have none), and only things Sims use (LOT_REACH_NO_USE
# leaves out decor, plants, lights, chimneys, windows and doors, and sectional sofas and booths, which r21 leaves
# out), nor rooms under 2 tiles. On the Legacy copy's 142 shipped lots (16 Dec 2026), as written: none has a shut room
# said; 4 aren't judged (2 with pools, 1 with stairs this doesn't follow, 1 whose room map doesn't read). On all 278
# lots of its 8 neighbourhoods: 2 said, both in Belladonna Cove and both worth a look in the game (Lot 22's upstairs
# kitchen has no door or arch at its height; Lot 42's playground is fenced with no gate), so the page says "may not".
# In the game (17 Dec) Lot 22 had no upstairs kitchen: its fridge and counter were leftover records (lot_leftovers),
# now left out. Lot 42's sandpit is edged with Flowerbed "Malabar" Natural Bamboo Fence, which the catalogue says Sims
# may walk over (walk_over_fences): with those joined, none of the 276 lots has a shut room said.
# With pools judged and empty lots read as empty (r65), and E001 Lot 130's leftover stair top and wall masks left
# out, all 276 are judged and 2 have a room said, both true: no stairs reach the second floor of N001 Lot 82 (a tower
# room with one dining chair) or N002 Lot 31 (a trash can).
LOT_REACH_NO_USE = re.compile(r"staircase|stair|window|door|arch|chimney|plant|shrub|flower|tree|bush|hedge|lighting|lamp|light|"
                              r"fence|column|painting|picture|poster|mirror|sculpture|statue|rug|curtain|blind|deco|vase|clock|"
                              r"wall|roof|counterisland|sofasectional|booth|chinamask")
LOT_REACH_UNSURE = re.compile(r".*elevator")
LOT_OBJT_NAME = re.compile(rb"([ -~]{3,80})_objt")
LOT_STEP, LOT_RISE = 0.25, 0.1875


def _lot_rooms(pkg):
    """(w, h, levels, room numbers: four a tile) of a lot's room map, first level -1 as lot_tiles; None if unread."""
    for e in pkg.of_type(0x2A51171B):
        if e[2] != 9:
            continue
        d = pkg.data(e)
        k = d.find(b"\x08c3DArray")
        if k < 0:
            return None
        try:
            w, h, dep = struct.unpack_from("<3I", d, k + 9)
            if not (1 <= w <= 300 and 1 <= h <= 300 and 1 <= dep <= LOT_LEVELS_MAX):
                return None
            return _from_level_minus_one(pkg, w, h, dep, struct.unpack_from("<%dH" % (w * h * dep * 4), d, k + 21), 4, True)
        except struct.error:
            return None
    return None


def _floor_word(z):
    """Where a height is, as the page says it: "on the ground floor", "in the basement"."""
    n = round(z / 3.0)   # (a foundation's 0.75 m is still the ground floor)
    names = ("ground", "first", "second", "third", "fourth", "fifth")
    return "in the basement" if n < 0 else "on the %s floor" % names[n] if n < len(names) else "%d floors up" % n


def lot_leftovers(pkg, ids):
    """The object ids (an object record's instance, low 16 bits) among `ids` whose object records the game doesn't
    use: an id not in the lot's object list (ObjM), or one the list gives to a part of a set whose lead's record is
    another model. (17 Dec sitting, S14: Desprit Deals' Lot 22 keeps records of a fridge, a counter and a TV at
    upstairs height, but their ids now belong to parts of a breakdance mat at the back of the lot, and the game shows
    none of them.) lot_health leaves these out of its count, the missing custom content and the things named in shut
    rooms (research r60 found the same records), but doors and stairs still use every record: on the 276 Legacy lots
    (17 Dec) leaving leftovers out of the crossings too changed 9 other lots' answers. r60's own test (an id in the
    object list, within a tile of a tile the tile lists give it) keeps a few parts this drops, such as N002 Lot 59's
    "dining table" that is a curtain's part; with both, the answers are this one's."""
    from studio import lotthings
    by = {}
    for e in pkg.entries:
        if e[0] in lotthings.STATES:
            by.setdefault((e[0], e[2] & 0xFFFF), pkg.data(e))
    try:
        objm = next((pkg.data(e) for e in pkg.of_type(lotthings.T_OBJM) if e[2] == 1), None)
        if objm is None:
            return set()
        om = lotthings.read_objm(objm)
    except lotthings.Bad:
        return set()
    live = dict(om["pairs"])
    out = set()
    for i, m in ids.items():
        if i not in live:
            out.add(i)
            continue
        got = lotthings._state_of(by, i)
        if not got:
            continue
        t, d = got
        try:
            st = lotthings.read_state(d, om["version"])
        except lotthings.Bad:
            continue
        lead = (lotthings._h(d, len(d) - 2) if t == lotthings.T_XMTO else lotthings.field(d, st, lotthings.F_LEAD)) or i
        if lead != i and lead in ids and ids[lead] != m:
            out.add(i)
    return out


def _walk_over_edges(pkg, kinds):
    """[(level as lot_tiles counts them, (x0, y0), (x1, y1))] of the lot's fence pieces Sims step over: walls of the
    placement graph (instance 5, the one the room map is made from) whose kind in the wall layer is a GUID in kinds."""
    if not kinds:
        return []
    from studio import lotwalls
    try:
        g = next((lotwalls.read_graph(pkg.data(e)) for e in pkg.of_type(lotwalls.T_GRAPH) if e[2] == 5), None)
        lay = next((lotwalls.read_layer(pkg.data(e)) for e in pkg.of_type(lotwalls.T_LAYER) if e[2] == lotwalls.LAYER), None)
    except lotwalls.Bad:
        return []
    if not g or not lay:
        return []
    kind = {r[0]: r[1] for r in lay["rows"]}
    nodes = {n[0]: n for n in g["nodes"]}
    out = []
    for w in g["walls"]:
        a, b = nodes.get(w[1]), nodes.get(w[3])
        if a and b and kind.get(w[0]) in kinds:
            out.append((a[3] + 1, (a[1], a[2]), (b[1], b[2])))
    return out


def lot_reach(pkg, recs, named=None, walk_over=()):
    """{"judged": True, "shut": [[where ("on the first floor"), [up to 8 thing labels], how many]]} for the rooms with things Sims use that they can't walk
    to; {"judged": False, "why"} where the lot has crossings this doesn't follow or its maps don't read. recs: the
    lot's placed things as (model, objt name, (x, y, z), (qx, qy, qz, qw)); named: those of them a shut room's things
    are taken from (all of recs if None: lot_health leaves out lot_leftovers), and only their stair tops leave a lot
    unjudged; walk_over: the GUIDs of fences Sims step over (walk_over_fences), whose pieces join the rooms either side."""
    if not pkg.entries:   # (an empty lot: its file holds nothing, as the game's own empty templates)
        return {"judged": True, "shut": []}
    live = set(recs if named is None else named)
    R, L, T = _lot_rooms(pkg), lot_levels(pkg), lot_tiles(pkg)
    if not R or not L or not T:
        return {"judged": False, "why": "its room map doesn't read"}
    w, h, dep, rooms = R
    lw, lh, ldep, heights = L
    tw, th, tdep, tiles = T

    def tile_rooms(lv, x, y):
        if not (0 <= lv < dep and 0 <= x < w and 0 <= y < h):
            return set()
        i = (lv * w * h + x * h + y) * 4
        return set(rooms[i:i + 4])

    def level_at(x, y, z):   # (the highest level whose floor there is at or below z: a level added under the ground
        x, y = min(max(int(x), 0), lw - 2), min(max(int(y), 0), lh - 2)   # has the ground's own heights)
        best = 0
        for lv in range(min(dep, ldep)):
            b = lv * lw * lh
            if sum(heights[b + (x + a) * lh + y + c] for a in (0, 1) for c in (0, 1)) / 4 <= z + 0.1:
                best = lv
        return best
    link, starts, unsure = {}, {(1, 0)}, []   # (level 1 is the ground floor: the tables start at -1)

    def join(lv_a, ra, lv_b, rb):
        for a in ra:
            for b in rb:
                link.setdefault((lv_a, a), set()).add((lv_b, b))
                link.setdefault((lv_b, b), set()).add((lv_a, a))
    face = {0: (0, -1), 90: (1, 0), 180: (0, 1), 270: (-1, 0)}
    tile = lambda v: int(math.floor(v))
    for lv, (x0, y0), (x1, y1) in _walk_over_edges(pkg, walk_over):   # (a fence Sims step over joins its two sides)
        n = max(1, int(round(max(abs(x1 - x0), abs(y1 - y0)))))
        for k in range(n):
            mx, my = x0 + (x1 - x0) * (k + 0.5) / n, y0 + (y1 - y0) * (k + 0.5) / n
            if x0 == x1:
                sides = [(int(round(mx)) - 1, tile(my)), (int(round(mx)), tile(my))]
            elif y0 == y1:
                sides = [(tile(mx), int(round(my)) - 1), (tile(mx), int(round(my)))]
            else:   # (a diagonal piece runs through one tile, across its quarters)
                sides = [(tile(mx), tile(my))] * 2
            both = tile_rooms(lv, *sides[0]) | tile_rooms(lv, *sides[1])
            join(lv, both, lv, both)
    for model, objt, (x, y, z), q in recs:
        lv = level_at(x, y, z)
        tx, ty = tile(x), tile(y)
        if model.startswith(("door", "arch", "bookcasesecret")) or "gate" in model:   # (a secret bookcase is a door too)
            qx, qy, qz, qw = q
            yaw = int(round(math.degrees(math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))) / 90.0)) * 90 % 360
            dx, dy = face[yaw]
            for k in (1, -1):   # (both ways: a secret bookcase faces into its own room, with the way through behind it)
                join(lv, tile_rooms(lv, tx, ty), lv, tile_rooms(lv, tx + k * dx, ty + k * dy))
        elif "Connected Arch" in objt or "Connect Arch" in objt:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                join(lv, tile_rooms(lv, tx, ty), lv, tile_rooms(lv, tx + dx, ty + dy))
        elif objt.endswith("Portal - Pedestrian"):
            starts |= {(lv, r) for r in tile_rooms(lv, tx, ty)}
        elif model.startswith("staircasestraight") and "Lo 0,4" in objt:
            # (research r66) a straight object stair is 1 x 6, its "Lo" parts on this level and "Hi" parts one up, a
            # Pad at each end; only its lead, "Lo 0,4", has a place. Up the stairs is the way a door faces, reversed
            # (N003 Lot 45, yaw 0: lead (11.5, 21.5), Lo 0,5 Pad (11.5, 20.5) on the ground, Hi 0,0 Pad (11.5, 25.5)
            # a storey up), so the Lo Pad is a tile back and the Hi Pad four on.
            qx, qy, qz, qw = q
            yaw = int(round(math.degrees(math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))) / 90.0)) * 90 % 360
            ux, uy = -face[yaw][0], -face[yaw][1]
            join(lv, tile_rooms(lv, tile(x - ux), tile(y - uy)), lv + 1, tile_rooms(lv + 1, tile(x + 4 * ux), tile(y + 4 * uy)))
        elif model.startswith("stair") and not model.startswith("staircasemodular"):
            near = set().union(*(tile_rooms(lv, tx + a, ty + b) for a in (-1, 0, 1) for b in (-1, 0, 1)))
            up = set().union(*(tile_rooms(lv + 1, tx + a, ty + b) for a in range(-5, 6) for b in range(-5, 6)))
            join(lv, near, lv + 1, up)   # (room 0 too: stacked spiral stairs pass through an open floor, E001's Lot 147)
        elif LOT_REACH_UNSURE.match(model) and (model, objt, (x, y, z), q) in live:
            unsure.append(model)
    pieces = [(x, y, z, objt, r in live) for r in recs for model, objt, (x, y, z), q in [r] if model.startswith("staircasemodular")]
    steps = [(x, y, z, o.endswith("End")) for x, y, z, o, _ in pieces if not o.endswith("Portal - A") and "Stub" not in o and "Cutout" not in o]
    at = lambda s, x, y, z: abs(s[0] - x) < 0.05 and abs(s[1] - y) < 0.05 and abs(s[2] - z) < 0.05
    for x, y, z, o, used in pieces:
        if not o.endswith("Portal - A"):
            continue
        below = [s for s in steps if abs(s[2] - (z - LOT_RISE)) < 0.05 and abs(math.hypot(s[0] - x, s[1] - y) - LOT_STEP) < 0.05]
        if not below:   # (a leftover top with no steps, E001 Lot 130's, isn't stairs at all: r65)
            if used:
                unsure.append("stairs")
            continue
        cur = below[0]
        dx, dy = round((x - cur[0]) / LOT_STEP), round((y - cur[1]) / LOT_STEP)
        for _ in range(64):
            nxt = [s for s in steps if at(s, cur[0] - dx * LOT_STEP, cur[1] - dy * LOT_STEP, cur[2] - LOT_RISE)]
            if not nxt:
                break
            cur = nxt[0]
        top = (x + dx * 0.5, y + dy * 0.5, z + LOT_RISE)   # (Portal A: a step below the floor it reaches)
        bot = (cur[0] - dx * 0.5, cur[1] - dy * 0.5, cur[2] if cur[3] else cur[2] - LOT_RISE)   # (an End stands on the floor)
        lt, lb = level_at(*top), level_at(*bot)
        join(lt, tile_rooms(lt, tile(top[0]), tile(top[1])), lb, tile_rooms(lb, tile(bot[0]), tile(bot[1])))
    seen, todo = set(starts), list(starts)
    while todo:
        for b in link.get(todo.pop(), ()):
            if b not in seen:
                seen.add(b)
                todo.append(b)
    size, floored = {}, {}
    for lv in range(min(dep, tdep)):
        for x in range(min(w, tw)):
            for y in range(min(h, th)):
                i, j = (lv * w * h + x * h + y) * 4, (lv * tw * th + x * th + y) * 4
                for qn in range(4):
                    k = (lv, rooms[i + qn])
                    size[k] = size.get(k, 0) + 1
                    if tiles[j + qn]:
                        floored[k] = floored.get(k, 0) + 1
    shut = {}
    for model, objt, (x, y, z), q in recs if named is None else named:
        if LOT_OBJ_SKIP.match(model) or LOT_REACH_NO_USE.match(model) or x == 0 and y == 0:   # (0, 0: held, not placed)
            continue
        lv = level_at(x, y, z)
        if lv == 0:   # (level -1: a pool's water, r65)
            continue
        for r in tile_rooms(lv, tile(x), tile(y)):
            k = (lv, r)
            if r and k not in seen and floored.get(k, 0) * 2 > size.get(k, 1) and size.get(k, 0) >= 8:   # (2 tiles: a nook
                # walled in by diagonal windows holds a podium used from beside it, N002's Lot 61)
                shut.setdefault(k, [z, []])[1].append(_words(model)[:40] or model[:40])
    if shut and unsure:   # (a crossing not followed can only leave rooms looking shut: with none shut, it's still judged)
        return {"judged": False, "why": "it has %s the check doesn't follow yet" % ("a lift" if any(u != "stairs" for u in unsure) else "stairs")}
    out = {}
    for k, (z, names) in sorted(shut.items()):
        out.setdefault(_floor_word(z), []).extend(names)
    return {"judged": True, "shut": [[f, sorted(set(n))[:8], len(n)] for f, n in out.items()]}


def lot_health(planner, hood_dir, crash_paths=None, walk_over=None):
    """{"lots": [{"id", "name", "things", "missing": [[label, count]], "busy", "crashes", "near_limit", "reach"}],
    "middle"} (reach: lot_reach's answer) for a
    neighbourhood's lots (those with a lot file), as lot_list orders them. crash_paths: the crash reports to read
    (stability.crash_reports' paths, newest first); None reads the game's own. walk_over: the fences Sims step over;
    None reads the game's (walk_over_fences) where the planner has the game."""
    import stability
    from dbpf import Package
    prefix = os.path.basename(os.path.normpath(hood_dir))
    view = lot_planner(planner, _hood_downloads(hood_dir))
    if walk_over is None:
        walk_over = _walk_over_with_downloads(planner, view)
    known, mats_known = set(), set()   # (every model the game or Downloads has, by its resource names, and their materials)
    for kind in ("cres", "shpe"):
        for n in view._objects().get(kind, {}):
            n = n.lower()
            known |= {n, re.sub(r"_(?:cres|shpe)$", "", n), n.split("_", 1)[0]}
    for n in view._objects().get("txmt", {}):
        mats_known.add(re.sub(r"_txmt$", "", n.lower()))
    files = _lot_files(hood_dir)
    if crash_paths is None:
        crash_paths = [p for p, _ in stability.crash_reports(discovery.user_dir_of(os.path.abspath(hood_dir)))]
    crashes = {}
    for path in crash_paths[:LOT_CHECK_CRASHES]:
        r = stability.read_crash(path)
        if r and r.get("lot") and (r.get("prefix") or "").lower() == prefix.lower():
            near = stability.crash_words(r, None, None)["near_limit"]   # (judged as the stability check judges it)
            got = crashes.setdefault(r["lot"].strip().lower(), [0, 0])
            got[0] += 1
            got[1] += near
    rows = []
    for lot in lot_list(hood_dir):
        row = {"id": lot["id"], "name": lot["name"], "things": 0, "missing": [], "busy": False, "crashes": 0, "near_limit": 0}
        try:
            pkg = Package(files[lot["id"]])
            missing, recs, rec_ids, mats = {}, [], {}, []
            for e in pkg.of_type(0xFA1C39F7):
                d = pkg.data(e)
                rec = lot_object_record(d)
                if rec:
                    m = LOT_OBJT_NAME.search(d)
                    rec_ids.setdefault(e[2] & 0xFFFF, rec[0])
                    mats.append(rec[1])
                    recs.append((rec[0], m.group(1).decode("latin1").lstrip("".join(map(chr, range(0, 10))) + ":;<=>?@").strip() if m else "", rec[2], rec[3], e[2] & 0xFFFF))
            try:   # (records the game doesn't use: not counted, nor named as missing or in shut rooms; research r60)
                gone = lot_leftovers(pkg, rec_ids)
            except (ValueError, KeyError, IndexError, struct.error):
                gone = set()
            for (model, _, _, _, oid), mat in zip(recs, mats):
                if oid in gone or LOT_OBJ_SKIP.match(model):
                    continue
                row["things"] += 1
                # (a piece the game makes as it's placed, modular stairs, or a Sim's held accessory isn't a model of
                # its own; a piece wearing the game's own materials is one of its variants, as the tech windows are)
                if model not in known and not LOT_CHECK_GAME_MADE.match(model) and not any(
                        str(m).lower() in mats_known for m in mat.values()):
                    missing[model] = missing.get(model, 0) + 1
            row["missing"] = [[_words(m)[:60] or m[:60], n] for m, n in sorted(missing.items(), key=lambda x: (-x[1], x[0]))][:40]
            row["missing_kinds"] = len(missing)
            try:
                row["reach"] = lot_reach(pkg, [r[:4] for r in recs], [r[:4] for r in recs if r[4] not in gone], walk_over)
            except (ValueError, KeyError, IndexError, struct.error) as e:   # (one odd map: the rest of the check still said)
                log.info("Studio: a lot's rooms couldn't be followed: %s", e)
                row["reach"] = {"judged": False, "why": "its room map doesn't read"}
        except (OSError, ValueError, KeyError, struct.error) as e:
            row["error"] = "Couldn't read this lot's file: %s." % (getattr(e, "strerror", None) or e)
        row["crashes"], row["near_limit"] = crashes.get(lot["name"].strip().lower(), (0, 0))
        rows.append(row)
    counts = sorted(r["things"] for r in rows if "error" not in r)
    middle = counts[len(counts) // 2] if counts else 0
    for r in rows:
        r["busy"] = r["things"] >= max(LOT_BUSY, 3 * middle)
    return {"lots": rows, "middle": middle}


# (Phase 6 extra) Lot history: a lot as it was in each of the neighbourhood's backups (savebackup.py), what changed
# from one to the next (its placed things, by kind), and the lot as it was drawn in Studio's 3D view. Backups are
# only read: the lot file and the neighbourhood file of the one asked for are copied out into the Studio's own
# folder (lothistory), the last LOT_HISTORY_KEEP of them kept.
LOT_HISTORY_MOST = 30
LOT_HISTORY_KEEP = 12
LOT_HISTORY_BIG = 200_000_000   # (bytes: a lot or neighbourhood file bigger than this in a backup isn't copied out)


def _lot_things(raw):
    """{model: count} of a lot file's placed things (the game's helpers left out)."""
    from dbpf import Package
    p = Package("", raw)
    out = {}
    for e in p.of_type(0xFA1C39F7):
        rec = lot_object_record(p.data(e))
        if rec and not LOT_OBJ_SKIP.match(rec[0]):
            out[rec[0]] = out.get(rec[0], 0) + 1
    return out


def _lot_member(names, prefix, lot_id):
    """The lot file's name in a backup zip (<prefix>/Lots/<prefix>_Lot<id>.package), or None."""
    want = ("%s/lots/%s_lot%d.package" % (prefix, prefix, lot_id)).lower()
    return next((n for n in names if n.lower() == want), None)


def lot_history(data_dir, hood_key, hood_dir, lot_id):
    """{"versions": [{"from": "now" or a backup's name, "at", "things", "added": [[label, n]], "removed": [...]}]},
    newest first, each against the one before it (the oldest has no changes); only versions where the lot file was
    there. At most LOT_HISTORY_MOST backups are read."""
    import savebackup
    import zipfile
    prefix = os.path.basename(os.path.normpath(hood_dir))
    rows = []
    now = _lot_files(hood_dir).get(lot_id)
    if now:
        try:
            rows.append({"from": "now", "at": os.path.getmtime(now), "_things": _lot_things(safefile.read_shared(now))})
        except (OSError, ValueError, struct.error):
            pass
    for b in savebackup.list_backups(data_dir, hood_key)[:LOT_HISTORY_MOST]:
        try:
            with zipfile.ZipFile(savebackup.backup_path(data_dir, hood_key, b["name"])) as z:
                n = _lot_member(z.namelist(), prefix, lot_id)
                if not n or z.getinfo(n).file_size > LOT_HISTORY_BIG:
                    continue
                rows.append({"from": b["name"], "at": b["order"], "_things": _lot_things(z.read(n))})
        except (OSError, ValueError, struct.error, zipfile.BadZipFile, KeyError):
            continue
    words = lambda m: _words(m)[:60] or m[:60]
    things = [r.pop("_things") for r in rows]
    for i, r in enumerate(rows):
        now_t, before = things[i], things[i + 1] if i + 1 < len(rows) else None
        r["things"] = sum(now_t.values())
        r["added"] = r["removed"] = []
        if before is not None:
            r["added"] = sorted([[words(m), n - before.get(m, 0)] for m, n in now_t.items() if n > before.get(m, 0)], key=lambda x: (-x[1], x[0]))[:20]
            r["removed"] = sorted([[words(m), n - now_t.get(m, 0)] for m, n in before.items() if n > now_t.get(m, 0)], key=lambda x: (-x[1], x[0]))[:20]
    return {"versions": rows}


def lot_from_backup(data_dir, studio_root, hood_key, hood_dir, lot_id, name):
    """A folder like the neighbourhood's own, holding only the lot file and the neighbourhood file as they were in the
    backup `name` (one of the neighbourhood's listed backups), for lot_stage; Bad if it isn't there."""
    import hashlib as hl
    import savebackup
    import zipfile
    if not any(b["name"] == name for b in savebackup.list_backups(data_dir, hood_key)):
        raise Bad("that backup isn't there any more")
    prefix = os.path.basename(os.path.normpath(hood_dir))
    root = os.path.join(studio_root, "lothistory")
    dest = os.path.join(root, hl.sha1(("%s|%s|%d" % (hood_key, name, lot_id)).encode()).hexdigest()[:16], prefix)
    lot_file = os.path.join(dest, "Lots", "%s_Lot%d.package" % (prefix, lot_id))
    with _LOT_HISTORY_LOCK:   # (one at a time: two requests for one lot shared its ".part" folder, audit 20 Dec)
        return _lot_from_backup(data_dir, hood_key, name, prefix, root, dest, lot_file, lot_id)


_LOT_HISTORY_LOCK = threading.Lock()


def _lot_from_backup(data_dir, hood_key, name, prefix, root, dest, lot_file, lot_id):
    import savebackup
    import zipfile
    if os.path.isfile(lot_file):
        try:
            os.utime(os.path.dirname(dest))   # (used now: not the oldest when the last few are kept)
        except OSError:
            pass
    else:
        try:
            with zipfile.ZipFile(savebackup.backup_path(data_dir, hood_key, name)) as z:
                names = z.namelist()
                lot_n = _lot_member(names, prefix, lot_id)
                hood_n = next((n for n in names if n.lower() == ("%s/%s_neighborhood.package" % (prefix, prefix)).lower()), None)
                if not lot_n or not hood_n:
                    raise Bad("that lot isn't in that backup")
                if any(z.getinfo(n).file_size > LOT_HISTORY_BIG for n in (lot_n, hood_n)):
                    raise Bad("that backup's lot is too big to draw")
                tmp = dest + ".part"
                shutil.rmtree(tmp, ignore_errors=True)
                os.makedirs(os.path.join(tmp, "Lots"))
                for n, out in ((lot_n, os.path.join(tmp, "Lots", os.path.basename(lot_file))), (hood_n, os.path.join(tmp, prefix + "_Neighborhood.package"))):
                    with open(out, "wb") as f:
                        f.write(z.read(n))
                    when = time.mktime(z.getinfo(n).date_time + (0, 0, -1))
                    os.utime(out, (when, when))   # (the file's own time: Studio names a lot's pictures by it)
                shutil.rmtree(dest, ignore_errors=True)
                os.replace(tmp, dest)
        except (OSError, zipfile.BadZipFile) as e:
            raise Bad("that backup couldn't be read (%s)" % (getattr(e, "strerror", None) or e)) from None
        try:   # (only the last few kept)
            kept = sorted((os.path.getmtime(os.path.join(root, d)), d) for d in os.listdir(root) if re.fullmatch(r"[0-9a-f]{16}", d))
            for _, d in kept[:-LOT_HISTORY_KEEP]:
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)
        except OSError:
            pass
    return dest


def lot_object_record(d):
    """One placed object's record: (model name, {mesh group: material}, (x, y, z), (qx, qy, qz, qw)), or None if it
    can't be read. The record starts with its block's 64-byte name and sometimes a cAnimatable block before it."""
    k = d.find(b"\x07cObject")
    if k < 8 or struct.unpack_from("<I", d, k - 8)[0] != 0xFA1C39F7:
        return None
    try:
        ver = struct.unpack_from("<I", d, k - 4)[0]
        o = k + 8
        model, o = _s7(d, o)
        n, = struct.unpack_from("<I", d, o)
        o += 4
        if n > 64:
            return None
        mats = {}

        def pairs(o):
            ns, = struct.unpack_from("<I", d, o)
            o += 4
            if ns > 256:
                raise ValueError("too many")
            for _ in range(ns):
                mat, o = _s7(d, o)
                group, o = _s7(d, o)
                mats.setdefault(group.lower(), mat.lower())
            return o
        if ver >= 17:   # (the names, then one list of (material, mesh group) after a number of its own)
            for _ in range(n):
                _, o = _s7(d, o)
            o = pairs(o + 4)
        else:   # (1.05: blocks of version 15 and 16, saved by the base game: each name followed by its own list)
            for _ in range(n):
                _, o = _s7(d, o)
                o = pairs(o)
        vals = struct.unpack_from("<7f", d, o)
    except (struct.error, ValueError, UnicodeDecodeError):
        return None
    if not all(math.isfinite(v) and abs(v) <= LOT_REACH for v in vals):
        return None
    q = vals[3:]
    ln = math.sqrt(sum(c * c for c in q))
    if not 0.9 < ln < 1.1:
        return None
    return model.lower(), mats, vals[:3], tuple(c / ln for c in q)


LOT_STATE_TYPES = (0x584F424A, 0x584D544F)   # (XOBJ, XMTO: each placed object's SimAntics state, same instance)


def lot_state_slot(d, iid):
    """(Phase 3.5, research E5) (container id, slot number) from a placed object's state record (XOBJ or XMTO), or
    None. Its int16 data list starts at an offset that varies (140-156 bytes seen), so it's found by field 11 (the
    object's own id, the record's instance) with field 19 (its lead tile's id) above 0; field 2 is the id of the thing
    it stands on (0: none) and field 3 the slot it's in (-1: none)."""
    iid &= 0xFFFF
    for j in range(22, len(d) - 40, 2):
        if struct.unpack_from("<H", d, j)[0] == iid and struct.unpack_from("<h", d, j + 16)[0] > 0:
            return struct.unpack_from("<hh", d, j - 18)
    return None


def _lot_record_tail(d):
    """(Phase 3.5, E5) The lot-space place (x, y, z, qx, qy, qz, qw) some records keep after their node list (those
    with a cAnimatable block and no blend list), or None. The game can leave it stale when furniture moves, so it's
    only a fallback for a slotted thing whose slot node can't be named."""
    k = d.find(b"\x07cObject")
    if k < 8:
        return None
    try:
        ver = struct.unpack_from("<I", d, k - 4)[0]
        o = k + 8
        _, o = _s7(d, o)
        n, = struct.unpack_from("<I", d, o)
        o += 4
        if n > 64:
            return None
        if ver >= 17:
            for _ in range(n):
                _, o = _s7(d, o)
            o += 4
            ns, = struct.unpack_from("<I", d, o)
            o += 4
            if ns > 256:
                return None
            for _ in range(2 * ns):
                _, o = _s7(d, o)
        else:
            for _ in range(n):
                _, o = _s7(d, o)
                ns, = struct.unpack_from("<I", d, o)
                o += 4
                if ns > 256:
                    return None
                for _ in range(2 * ns):
                    _, o = _s7(d, o)
        o += 28
        nb, = struct.unpack_from("<I", d, o)
        o += 4
        if nb > 2000:
            return None
        for _ in range(nb):
            _, o = _s7(d, o)
            o += 28
        if struct.unpack_from("<I", d, o)[0] != 0 or struct.unpack_from("<I", d, o + 8)[0] != 1:
            return None
        vals = struct.unpack_from("<7f", d, o + 40)
    except (struct.error, ValueError, UnicodeDecodeError):
        return None
    if not all(math.isfinite(v) and abs(v) <= LOT_REACH for v in vals):
        return None
    ln = math.sqrt(sum(c * c for c in vals[3:]))
    return vals[:3] + tuple(c / ln for c in vals[3:]) if 0.9 < ln < 1.1 else None


def _slot_node(planner, model, slot):
    """(Phase 3.5) A container's node a thing in its slot stands on: {"at", "turn"} in the container's own space, or
    None. From what saved lots show (E5: 118 of 119 container and slot pairs always on the same node): slot 5 of a
    counter or island (4 of one without drawers) is its root (dishwashers and compactors under it), and slot n is
    the one "slot_..._<n>" node, a "_prp_" one first, then "_std_". The game's own table is the container's SLOT
    resource, not read here."""
    if model.startswith(("counter", "island")) and (slot == 5 or (slot == 4 and "nodrawer" in model)):
        return {"at": (0.0, 0.0, 0.0), "turn": (0.0, 0.0, 0.0, 1.0)}
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    end = "_%d" % slot
    names = sorted(n for n in nodes if n.startswith("slot_") and n.endswith(end) and "route" not in n)
    best = [n for n in names if "_prp_" in n] or [n for n in names if "_std_" in n] or names
    return nodes[best[0]] if len(best) == 1 else None


def lot_slotted(planner, pkg):
    """(Phase 3.5, research E5) {record number: ((x, y, z), (qx, qy, qz, qw))} for the things on a lot standing in
    another thing's slot (a lamp on an end table, a microwave on a counter). The game saves those at (0, 0, 0) with
    no turn and keeps the link in the state record (lot_state_slot), so each is placed from its container's place
    and the container's slot node, walking up when the container is in a slot itself. Without a node it takes the
    record's own lot-space place if that's within 1.5 m of the container, else it's None: left out, not drawn at the
    lot's corner."""
    recs = pkg.of_type(0xFA1C39F7)
    num = {}
    for n, e in enumerate(recs):
        num.setdefault(e[2] & 0xFFFF, n)
    links = {}
    for t in LOT_STATE_TYPES:
        for e in pkg.of_type(t):
            iid = e[2] & 0xFFFF
            if iid not in num or iid in links:
                continue
            try:
                got = lot_state_slot(pkg.data(e), iid)
            except (ValueError, IndexError, struct.error):
                continue
            if got and got[0] > 0 and got[1] >= 0 and got[0] != iid and got[0] in num:
                links[iid] = got
    if not links:
        return {}
    import face3d
    read, out, busy = {}, {}, set()

    def rec(i):
        if i not in read:
            try:
                d = pkg.data(recs[num[i]])
            except (ValueError, IndexError, struct.error):
                d = b""
            read[i] = (lot_object_record(d), d)
        return read[i]

    def where(i):
        r, d = rec(i)
        if not r:
            return None
        if i not in links or any(abs(v) > 1e-4 for v in r[2]):
            return r[2], r[3]
        if num[i] in out:
            return out[num[i]]
        if i in busy:
            return None   # (a loop of containers: a damaged lot)
        busy.add(i)
        cont, slot = links[i]
        cw, cr = where(cont), rec(cont)[0]
        busy.discard(i)
        if not cw or not cr:
            return None
        (cx, cy, cz), cq = cw
        node = _slot_node(planner, cr[0], slot)
        if node:
            at = _qturn(cq, node["at"])
            nq = node["turn"]
            yaw = math.atan2(2 * (nq[3] * nq[2] + nq[0] * nq[1]), 1 - 2 * (nq[1] * nq[1] + nq[2] * nq[2]))
            got = ((cx + at[0], cy + at[1], cz + at[2]), face3d._qmul(cq, (0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2))))
        else:
            tail = _lot_record_tail(d)
            if not tail or math.hypot(tail[0] - cx, tail[1] - cy) > 1.5:
                return None
            got = (tail[:3], tail[3:])
        out[num[i]] = got
        return got

    for i in links:
        if where(i) is None and num[i] not in out:
            out[num[i]] = None
    return out


def _qturn(q, v):
    x, y, z, w = q
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx)


def _object_pieces(planner, model, mats, lit=False):
    """A game piece's meshes in its own space, dressed in mats where given: [(tid, blended, alpha_test, V, uv, T, N)];
    cached per model and recolour. [] if the game hasn't got it. lit (1.05): lights switched on (_lit_material)."""
    import face3d
    cache = planner.__dict__.setdefault("_lotpieces", {})
    ck = (model, tuple(sorted(mats.items())), bool(lit))
    pngs = getattr(planner, "pngs", None)
    if ck in cache and (pngs is None or all(p[0] in pngs for p in cache[ck])):   # (Part 9: a dropped texture: made again)
        return cache[ck]
    out = []
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    for tid, blended, alpha, mesh, used, tris in _object_meshes(planner, model, mats, lit):
        # (1.05) a mesh with no joint list of its own drawn on its node, as the game does (a dining chair 0.30 m up,
        # where it was drawn into the floor); kept on the mesh, which each of its materials shares
        if getattr(mesh, "placed", None) is None:
            mesh.placed = face3d.on_joint(mesh, nodes, getattr(mesh, "joint", None))
        mv, mn = mesh.placed
        new = {j: i for i, j in enumerate(used)}
        N = [mn[j] for j in used] if len(mn) == len(mv) else [(0.0, 0.0, 1.0)] * len(used)
        out.append((tid, blended, alpha, [mv[j] for j in used], [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in tris], N))
    while len(cache) >= 400:
        cache.pop(next(iter(cache)))
    cache[ck] = out
    return out


def _shapes_of(planner, objs, model):
    """(1.05) A piece's own shapes ("<model>_..._shpe", but not its pictures, lower-detail copies or shadows),
    sorted, from an index of the shapes by the name before their first "_" kept with this index (every piece on a
    lot looked through all 9,800 names)."""
    cache = planner.__dict__.setdefault("_shapes_by", {})
    shpe = objs["shpe"]
    if cache.get("of") is not shpe:
        by = {}
        for n in shpe:
            if "_" in n:
                by.setdefault(n.split("_", 1)[0], []).append(n)
        cache.clear()
        cache.update(of=shpe, by=by)
    # (a model's own name may hold "_": then its shapes are under the part before it)
    near = cache["by"].get(model.split("_", 1)[0], ())
    return sorted(n for n in near if n.startswith(model + "_") and not re.search(r"thumbnail|lod\d|shadow", n))


# (1.05, C) Lights on a lot. A lamp's glowing parts have two materials, "<lamp>_<part>_unlit" and "_lit" (977 of the
# game's 982 unlit ones have a lit twin, and 698 of those a brighter picture of their own, as
# lightingfloorquaint-shade-yellow and -yellowlit), and the game swaps one for the other as the light goes on.
# With lit, a part drawn in its unlit material takes its lit one where the piece has it.
LIT_PART = re.compile(r"_unlit(?=_|$)")


def _lit_material(planner, mat):
    """mat's lit twin where it's an unlit one and the twin is there, else mat."""
    twin = LIT_PART.sub("_lit", mat)
    return twin if twin != mat and planner._obj_res("txmt", twin + "_txmt") else mat


# (1.05, C) Textures that move, as the game's materials say (stdMatTextureCoordAnimMode; 172 of its materials): "tile",
# a strip of NumTiles pictures shown TileAnimSpeed a second (candle and lamp flames, screens, the mesh's points
# spanning the whole strip), and "transform", slid from TfAnimTransStart to TfAnimTransEnd TfAnimTransSpeed times a
# second (conveyors, scrolling text). Their turning and growing (TfAnimRot, TfAnimScale) aren't drawn.
UV_WAVES = ("sawtooth", "triangular", "sine")


def _uv_anim(md):
    """How a material's texture moves: {"tile": [nx, ny, pictures a second]}, {"move": [x0, y0, x1, y1, speed, wave]},
    or None for one that keeps still (or can't be read)."""
    import face3d
    if not md or b"AnimMode" not in md:
        return None
    pr = face3d._txmt_props(md)
    mode = pr.get("stdMatTextureCoordAnimMode", "none").lower()

    def nums(key, n):
        try:
            v = [float(x) for x in pr.get(key, "").split(",")]
        except ValueError:
            return None
        return v if len(v) == n and all(math.isfinite(x) for x in v) else None
    if mode == "tile":
        t, sp = nums("stdMatTextureCoordAnimNumTiles", 2), nums("stdMatTextureCoordTileAnimSpeed", 1)
        if t and sp and all(1 <= c <= 64 and c == int(c) for c in t) and t[0] * t[1] > 1 and 0 < sp[0] <= 60:
            return {"tile": [int(t[0]), int(t[1]), round(sp[0], 3)]}
    elif mode == "transform":
        a = nums("stdMatTextureCoordTfAnimTransStart", 2) or [0.0, 0.0]
        b = nums("stdMatTextureCoordTfAnimTransEnd", 2) or [0.0, 0.0]
        sp = nums("stdMatTextureCoordTfAnimTransSpeed", 1)
        wave = pr.get("stdMatTextureCoordTfAnimTransWaveform", "").lower()
        if sp and 0 < abs(sp[0]) <= 20 and a != b and all(abs(c) <= 16 for c in a + b):
            return {"move": [round(c, 4) for c in a + b] + [round(sp[0], 4), wave if wave in UV_WAVES else "sawtooth"]}
    return None


def _object_meshes(planner, model, mats, lit=False):
    """(0.91) _object_pieces' meshes as read: (tid, blended, alpha_test, the whole face3d.Mesh, the corners this
    material uses in order, its triangles in the mesh's own numbering), for what needs the mesh's bone weights.
    lit (1.05): lights switched on, each unlit part in its lit material."""
    import face3d
    objs = planner._objects()
    for sname in _shapes_of(planner, objs, model):
        sd = planner._obj_res("shpe", sname)
        texts = face3d._sg_texts(sd or b"")
        node = next((x for x in texts if x.endswith("_gmnd") and "lod" not in x), None)
        md = planner._obj_res("gmdc", node.split("!")[-1][:-5] + "_gmdc") if node else None
        if not md:
            continue
        k = texts.index(node) + 1
        groups = {}
        while k + 1 < len(texts):
            groups[texts[k]] = texts[k + 1].split("!")[-1]
            k += 2
        try:
            mesh = face3d.Mesh(md)
        except (ValueError, struct.error, IndexError):
            continue
        if not mesh.v or not mesh.uv:
            continue
        mesh.joint = face3d.mesh_joint(model, node.split("!")[-1][:-5] + "_gmdc")   # (1.05: the node it hangs on, if any)
        at = 0
        for gname, n in zip(mesh.groups, mesh.group_sizes):
            tris = mesh.t[at:at + n]
            at += n
            g = gname.lower()
            mat = mats.get(g) or groups.get(g)
            if not mat or not tris or "shadow" in g or "shadow" in mat or "opacity" in mat:
                continue
            if lit:
                mat = _lit_material(planner, mat)
            md2 = planner._obj_res("txmt", mat + "_txmt")
            tex = face3d._txmt_texture(md2) if md2 else None
            if not tex:
                continue
            tid = planner._tid("ob", tex)
            if not planner._png(tid, lambda name=tex: planner.tex._load(name, face3d.TEXTURE_SIZE, decode=False, get=lambda key: planner._obj_res("txtr", key))):
                continue
            uva = _uv_anim(md2)
            if uva:   # (1.05: kept by texture for lot_objects, which merges by it)
                planner.__dict__.setdefault("_uvanim", {})[tid] = uva
            used = sorted({j for t in tris for j in t})
            if used[-1] >= min(len(mesh.v), len(mesh.uv)):
                continue   # (a mesh in pieces whose corners this reader can't match up)
            yield tid, face3d._txmt_blended(md2), face3d._txmt_alpha_test(md2), mesh, used, tris


# (1.05, C) Things on a lot that move, each played with the game's own clip on its own scene-graph nodes (the clip's
# channels are named for them: a ceiling fan's fan_rot, a door's r_door_rot). Each mesh hangs on its node (mesh_joint,
# as on_joint draws it), so a node the clip moves carries its meshes with it. LOT_LOOPS run all the time, as the game
# plays them on an idle lot; a door opens as a Sim stands in it and swings away from them (the game has two clips,
# o-door-open-cw and -ccw, one for each way), then closes again. A door with two leaves keeps still: those clips key
# only the right-hand one. Meshes with joint lists of their own (bone-weighted) are drawn still: the grandfather clock
# is one (its pendulum's points are weighted to a joint by number, and nothing found names which node that is).
LOT_LOOPS = ((re.compile(r"ceilingfan.*"), "o-ceilingfan-spinlow-loop"), (re.compile(r"windmill"), "o-windmillloopslow"))
LOT_DOORS = ("o-door-open-cw", "o-door-open-ccw")
LOT_MOVE_BONES = 255    # (moving nodes on one lot at most: the page's bone numbers are bytes; any more are drawn still)
LOT_MOVES_FORMAT = 1


def _lot_move_files(planner):
    """{animation name: where it is} of LOT_LOOPS' and LOT_DOORS' clips (_anim_index, kept in lotmoves.json)."""
    names = [c for _, c in LOT_LOOPS] + list(LOT_DOORS)
    return _anim_index(planner, re.compile("|".join(re.escape(n) for n in names)), "_lot_moves", "lotmoves.json", LOT_MOVES_FORMAT)


def lot_move_kind(model, nodes):
    """("loop", [clip]) for one of LOT_LOOPS, ("door", [clip, clip]) for a one-leaf door (its scene graph has r_door_rot
    and no l_door_rot), or None for a piece that keeps still."""
    for rx, clip in LOT_LOOPS:
        if rx.fullmatch(model):
            return "loop", [clip]
    if model.startswith("door") and "r_door_rot" in nodes and "l_door_rot" not in nodes:
        return "door", list(LOT_DOORS)
    return None


def _node_track(planner, model, clip):
    """How a clip moves a piece's nodes from where they're drawn at rest (their "turn" and "at"): (frames,
    {node: [(q, t) per frame]}) in the piece's own space, only the nodes it moves; None if it can't be had. Cached."""
    import face3d
    cache = planner.__dict__.setdefault("_lot_tracks", {})
    if (model, clip) in cache:
        return cache[model, clip]
    out = None
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    loc = _lot_move_files(planner).get(clip + "_anim") if nodes else None
    an = None
    if loc:
        try:
            an = face3d.read_anim(face3d.read_res(*loc))
        except (OSError, ValueError, struct.error, IndexError):
            an = None
    if an and any(b in nodes for b in an["bones"]):
        osk = face3d.node_skeleton(nodes)
        frames = max(1, face3d.anim_frame_count(an["ticks"]))
        moves = {n: [] for n in nodes}
        for f in range(frames):
            W = {}
            face3d.pose_skeleton(osk, an, f * 1000 / face3d.ANIM_FPS, world_out=W)
            for n, v in nodes.items():
                qf, tf = W.get(n, (v["turn"], v["at"]))
                qd = face3d._qmul(qf, face3d._qconj(tuple(v["turn"])))
                r = face3d._qrot(qd, v["at"])
                moves[n].append((tuple(qd), tuple(a - b for a, b in zip(tf, r))))
        kept = {n: ts for n, ts in moves.items()
                if any(abs(abs(q[3]) - 1) > 1e-5 or max(abs(c) for c in t) > 1e-4 for q, t in ts)}
        out = (frames, kept) if kept else None
    while len(cache) >= 200:
        cache.pop(next(iter(cache)))
    cache[model, clip] = out
    return out


def _object_node_pieces(planner, model, mats, lit=False):
    """_object_pieces' pieces kept apart by the node each mesh hangs on: {node or None: [(tid, blended, alpha, V, uv,
    T, N)]}, for the pieces that move (lot_move_kind)."""
    import face3d
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    out = {}
    for tid, blended, alpha, mesh, used, tris in _object_meshes(planner, model, mats, lit):
        if getattr(mesh, "placed", None) is None:
            mesh.placed = face3d.on_joint(mesh, nodes, getattr(mesh, "joint", None))
        mv, mn = mesh.placed
        joint = getattr(mesh, "joint", None)
        if joint not in nodes or (getattr(mesh, "_g", None) or {}).get("joints"):
            joint = None   # (in the piece's own space, or bone-weighted: kept still)
        new = {j: i for i, j in enumerate(used)}
        N = [mn[j] for j in used] if len(mn) == len(mv) else [(0.0, 0.0, 1.0)] * len(used)
        out.setdefault(joint, []).append((tid, blended, alpha, [mv[j] for j in used], [mesh.uv[j] for j in used],
                                          [(new[a], new[b], new[c]) for a, b, c in tris], N))
    return out


def _quat_of(m):
    """The unit quaternion (x, y, z, w) of a 3x3 rotation, rows m[0..2]."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = 2 * math.sqrt(tr + 1)
        q = ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, s / 4)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = 2 * math.sqrt(1 + m[0][0] - m[1][1] - m[2][2])
        q = (s / 4, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    elif m[1][1] > m[2][2]:
        s = 2 * math.sqrt(1 + m[1][1] - m[0][0] - m[2][2])
        q = ((m[0][1] + m[1][0]) / s, s / 4, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    else:
        s = 2 * math.sqrt(1 + m[2][2] - m[0][0] - m[1][1])
        q = ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, s / 4, (m[1][0] - m[0][1]) / s)
    ln = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / ln for c in q)


def _scene_track(ts, qL, o):
    """A node's frames (q, t) in a piece's own space as the page's bones in the scene: the piece placed by P(u) = L u +
    o (L the rotation qL), each frame D becomes P D P^-1 (base64 float32, per frame qx, qy, qz, qw, x, y, z)."""
    import face3d
    data = []
    cL = face3d._qconj(qL)
    for qd, td in ts:
        qs = face3d._qmul(face3d._qmul(qL, qd), cL)
        a = face3d._qrot(qL, td)
        b = face3d._qrot(qs, o)
        data += list(qs) + [a[i] + o[i] - b[i] for i in range(3)]
    return data


def lot_thing_key(model):
    """(13e) Which of the photo studio's kinds of furniture (OBJ_FAMILY) a game piece is, so Sims can sit or lie on
    it as on those, or "" for anything else."""
    return next((k for k, fam in sorted(OBJ_FAMILY.items(), key=lambda kv: -len(kv[1])) if model.startswith(fam)), "")


def _yaw(q):
    """The turn about up of a quaternion (x, y, z, w), in radians."""
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def lot_objects(planner, pkg, place, turn, gone=(), lit=False):
    """The things on a lot as page parts: {"parts": solid [{mesh, tex}], "more": see-through ones, "counts": {"drawn",
    "custom", "hidden"}, "things": [[record number, model, kind (lot_thing_key), label, x, y, z, turn]]}, merged by
    texture. place(X, Y, Z) and turn(nx, ny, nz): the lot's own space to the scene's (lot_stage's half turn about
    the spot), for points and for normals. gone: record numbers left out (13f: taken into the scene or removed).
    lit (1.05): the lights on (_lit_material). "moves" (1.05): the things that move (lot_move_kind), each {"n": its
    record number, "kind": "loop" or "door", "bones": the page's bone numbers of its moving nodes, "clips": [{"frames",
    "data": per frame per bone (qx, qy, qz, qw, x, y, z) in the scene, base64 float32}], "fps"}; a door also has "at"
    (where a Sim stands in it), "north" (which way is its first side) and "swing" (per clip, 1 if it opens towards
    north, else -1). Their moving meshes are in the parts with a "rig" binding each point to its node's bone."""
    import base64 as b64
    import face3d
    have = planner._objects()["shpe"]
    known = {n.split("_", 1)[0] for n in have}
    merged, counts, tris, listed = {}, {"drawn": 0, "custom": 0, "hidden": 0}, 0, []
    moving, moves, doorways = {}, [], set()
    gone = set(gone)
    slotted = lot_slotted(planner, pkg)
    for n_rec, e in enumerate(pkg.of_type(0xFA1C39F7)):
        if n_rec in gone:
            continue
        rec = lot_object_record(pkg.data(e))
        if not rec:
            continue
        model, mats, pos, q = rec
        if n_rec in slotted:   # (Phase 3.5: on its container's slot; one that can't be placed is left out)
            if slotted[n_rec] is None:
                continue
            pos, q = slotted[n_rec]
        if LOT_OBJ_SKIP.match(model):
            continue
        if model not in known:
            counts["custom"] += 1
            continue
        way = _doorway(planner, model, pos, q)
        if way in doorways:
            continue   # (1.05: a doorway's second record, drawn once: see _doorway)
        if way:
            doorways.add(way)
        pieces = _object_pieces(planner, model, mats, lit)
        if not pieces:
            counts["custom"] += 1
            continue
        size = sum(len(pc[5]) for pc in pieces)
        if tris + size > LOT_TRIS:
            counts["hidden"] += 1
            continue
        tris += size
        counts["drawn"] += 1
        sp = place(*pos)   # (where it stands, as the page places a piece: a half turn more, for lot_stage's)
        listed.append([n_rec, model, lot_thing_key(model), _words(model)[:60] or "A thing on the lot",
                       round(sp[0], 3), round(sp[1], 3), round(sp[2], 3), round(_yaw(q) + math.pi, 4)])
        bone_of, got = {}, _lot_moving(planner, model, mats, lit, pos, q, place, len(moves), 1 + max((b for m in moves for b in m["bones"]), default=-1))
        if got:
            pieces, bone_of, entry = got
            entry["n"] = n_rec
            moves.append(entry)
        for node, (tid, blended, alpha, V, uv, T, N) in ((pc[7] if len(pc) > 7 else None, pc[:7]) for pc in pieces):
            bone = bone_of.get(node)
            m = (merged if bone is None else moving).setdefault((tid, blended, alpha), ([], [], [], []) if bone is None else ([], [], [], [], []))
            if bone is not None:
                m[4].extend([bone] * len(V))
            base = len(m[0])
            for v in V:
                w = _qturn(q, v)
                m[0].append(place(w[0] + pos[0], w[1] + pos[1], w[2] + pos[2]))
            m[1].extend(uv)
            m[2].extend((a + base, b + base, c + base) for a, b, c in T)
            m[3].extend(turn(*_qturn(q, nv)) for nv in N)
    parts, more = [], []
    uvanim = planner.__dict__.get("_uvanim", {})
    for (tid, blended, alpha), (V, uv, T, N) in merged.items():
        piece = face3d.mesh_json(V, uv, T, N)
        if tid in uvanim:
            piece["uvanim"] = uvanim[tid]
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": piece, "tex": tid})
    for (tid, blended, alpha), (V, uv, T, N, B) in moving.items():
        top = max(B) + 1
        rig = {"idx": b64.b64encode(bytes(c for b in B for c in (b, 0, 0, 0))).decode(),
               "w": face3d._b64("f", [1.0, 0.0, 0.0, 0.0] * len(B)), "joints": face3d._b64("f", [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0] * top)}
        piece = dict(face3d.mesh_json(V, uv, T, N), rig=rig, **({"uvanim": uvanim[tid]} if tid in uvanim else {}))
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": piece, "tex": tid})
    if not counts["drawn"]:
        return None
    flicker = any("uvanim" in pt["mesh"] for pt in parts + more)
    return {"parts": parts, "more": more, "counts": counts, "things": listed, **({"moves": moves} if moves else {}), **({"flicker": True} if flicker else {})}


def _doorway(planner, model, pos, q):
    """(1.05, C) Where a door stands in its wall, to the centimetre ((x, y, z) of its slot_door_0 on the lot), or None
    for anything else. The game keeps two records of a door for each doorway (one on each side's tile, turned to face
    each other, or two the same), each the whole door: drawn shut they lay one on the other, but opened both would
    show two leaves hinged at opposite ends, so lot_objects draws the first."""
    if not model.startswith("door") or not hasattr(planner, "object_nodes"):
        return None
    slot = planner.object_nodes(model).get("slot_door_0")
    if not slot:
        return None
    w = _qturn(q, slot["at"])
    return tuple(round(pos[i] + w[i], 2) for i in range(3))


def _lot_moving(planner, model, mats, lit, pos, q, place, count, first_bone):
    """(1.05, C) A thing on a lot that moves (lot_move_kind), for lot_objects: (its pieces, each with the node it hangs on
    as an eighth value, {moving node: bone number}, its "moves" entry without "n"), or None if it keeps still (it
    doesn't move, its clips can't be read, or the lot has no bone numbers left)."""
    import face3d
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    kind = lot_move_kind(model, nodes) if nodes and count < LOT_MOVE_BONES else None
    if not kind:
        return None
    tracks = [_node_track(planner, model, c) for c in kind[1]]
    if not all(tracks):
        return None
    by_node = _object_node_pieces(planner, model, mats, lit)
    moved = sorted(n for n in by_node if n is not None and any(n in tr[1] for tr in tracks))
    if not moved or first_bone + len(moved) > LOT_MOVE_BONES:
        return None
    bone_of = {n: first_bone + i for i, n in enumerate(moved)}
    pieces = [pc + (n if n in bone_of else None,) for n, pcs in by_node.items() for pc in pcs]
    o = place(*pos)
    cols = []
    for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        w = _qturn(q, e)
        pt = place(pos[0] + w[0], pos[1] + w[1], pos[2] + w[2])
        cols.append([pt[i] - o[i] for i in range(3)])
    m = [[cols[c][r] for c in range(3)] for r in range(3)]
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
           + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    if not 0.99 < det < 1.01:
        return None   # (mirrored or scaled: not a turn the page's bones can carry)
    qL = _quat_of(m)
    ident = ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))
    clips = []
    for frames, kept in tracks:
        data = []
        per = [_scene_track(kept.get(n, [ident] * frames), qL, o) for n in moved]
        for f in range(frames):
            for d in per:
                data += d[7 * f:7 * f + 7]
        clips.append({"frames": frames, "data": face3d._b64("f", data)})
    entry = {"kind": kind[0], "bones": [bone_of[n] for n in moved], "clips": clips, "fps": face3d.ANIM_FPS}
    if kind[0] == "door":
        slot = nodes.get("slot_door_0") or nodes.get("root_trans") or {"at": (0.0, 0.0, 0.0)}
        at = place(*[pos[i] + _qturn(q, slot["at"])[i] for i in range(3)])
        # (its first side: from its south route spot to its north one, so a diagonal door's is diagonal too)
        rn, rs = (next((nodes[k] for k in sorted(nodes) if re.fullmatch(r"route_door_0_%s[ew]?" % d, k)), None) for d in "ns")   # (a diagonal door's: _nw and _se)
        side = [a - b for a, b in zip(rn["at"], rs["at"])] if rn and rs else [0.0, 1.0, 0.0]
        ln = math.sqrt(side[0] ** 2 + side[1] ** 2) or 1.0
        side = [side[0] / ln, side[1] / ln, 0.0]
        north = [sum(m[r][c] * side[c] for c in range(3)) for r in range(3)]
        swing = []
        for frames, kept in tracks:   # (which way each clip swings the leaf: its points' middle, rest to the last frame)
            dy = n_pts = 0
            for n in moved:
                qd, td = kept[n][-1] if n in kept else ident
                for pc in by_node[n]:
                    for v in pc[3]:
                        w = face3d._qrot(qd, v)
                        dy += (w[0] + td[0] - v[0]) * side[0] + (w[1] + td[1] - v[1]) * side[1]
                        n_pts += 1
            swing.append(1 if n_pts and dy > 0 else -1)
        entry.update(at=[round(c, 3) for c in at], north=[round(c, 4) for c in north], swing=swing)
    return pieces, bone_of, entry


def lot_thing(planner, hood_dir, lot_id, n, dz=0.0):
    """(13e, 13f) One thing on a lot as a piece of the scene's own: the page draws, moves and turns it like the
    furniture (in its own space, its recolour on the lot kept, any tilt it has on the lot kept too; dz: its height
    above the scene's floor), with the seat or bed spots of its kind (lot_thing_key) where it's one Sims can use.
    None if it can't be had."""
    import face3d
    from dbpf import Package
    path = _lot_files(hood_dir).get(lot_id)
    if not path:
        return None
    planner = lot_planner(planner, _hood_downloads(hood_dir))
    pkg = Package(path)
    recs = pkg.of_type(0xFA1C39F7)
    if not 0 <= n < len(recs):
        return None
    rec = lot_object_record(pkg.data(recs[n]))
    if not rec or LOT_OBJ_SKIP.match(rec[0]):
        return None
    model, mats, _, q = rec
    placed = lot_slotted(planner, pkg).get(n)   # (Phase 3.5: a thing in a slot turns with its container)
    if placed:
        q = placed[1]
    pieces = _object_pieces(planner, model, mats)
    if not pieces:
        return None
    a = -_yaw(q)
    back = (0.0, 0.0, math.sin(a / 2), math.cos(a / 2))   # (its turn about up taken off: the page's place turns it)
    parts, more = [], []
    for tid, blended, alpha, V, uv, T, N in pieces:
        P2 = [_qturn(back, _qturn(q, v)) for v in V]
        piece = face3d.mesh_json([(x, y, z + dz) for x, y, z in P2], uv, T, [_qturn(back, _qturn(q, nv)) for nv in N])
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": piece, "tex": tid})
    key = lot_thing_key(model)
    slots, use = [], ""
    if key and model in {b for b, _ in object_models(planner, key)}:
        try:
            st = planner.object_stage(key, model)
        except Exception:  # noqa: BLE001 - drawn without seats
            st = None
        if st:
            slots, use = [[x, y, z + dz, t] for x, y, z, t in st["slots"]], st["use"]
    return {"body": {"parts": parts}, "hair": {"more": more} if more else None, "slots": slots, "use": use,
            "label": _words(model)[:60] or "A thing on the lot", "item": key or "thing"}


# ---------------------------------------------------------------- Sims using furniture (step 4b)
# More things a Sim can do on a piece, from the game's own object animations ("a2o-...", adults; "c2o-..." where the
# game has a child's), posed at a moment of the loop as the photo studio's body poses are (face3d.pose_skeleton).
# Each says which pieces it's for (face3d.OBJECTS' uses: "sit" living-room seats, "dine" dining chairs, "bed", "tub"),
# or "" for a body pose anywhere. Things held (a bowl, knitting) are pieces the game hands over: USE_PROPS and
# USE_EATING (0.91).
# The game holds most of these hands by a second target ("l_handcontrol1", "r_handcontrol1", a few centimetres of
# offset in the animation) bound to a point; the arms have no keys of their own. (0.93) The clip names that point
# in its IK chains (by CRC-32 hash, the point and its mirror image before the target's channels: _hand_binds), and
# for every use here it's a point on the Sim's own skeleton: the front of each thigh on chairs and sofas, the belly
# in bed, the head and a hip lounging, the other wrist by the fire. Those hands go there as the game puts them. Ours,
# only where a hand's point isn't one of the Sim's (none of these today): it rests on a point on the Sim's own body
# (HOLD: "lap" on its thigh, "together" in front of the lap, "belly", "head" behind it), the arm bent to reach it
# (face3d._two_bone), the elbow out and back.
USES = [("u-crossleg", "Sitting, legs crossed", "sit", ["{a}2o-chairliving-idle-crossedlegs-breathe"], ("together", "together")),
        ("u-doze", "Dozing", "sit", ["{a}2o-chairliving-idle-snoozeloop"], ("lap", "lap")),
        ("u-knit", "Knitting", "sit", ["{a}-idle-knit-sittingliving-loop"], ("together", "together")),
        ("u-lounge", "Lounging along it", "sit", ["{a}2o-sofa-lounge-idle-loopbreathe"], ("head", "belly")),
        ("u-nap", "Napping on it", "sit", ["{a}2o-sofa-nap-loopbreathe"], ("belly", "belly")),
        ("u-dinecross", "At the table, legs crossed", "dine", ["{a}2o-chairdining-idle-crossedlegs-breathe"], ("together", "together")),
        ("u-dineknit", "Knitting at the table", "dine", ["{a}-idle-knit-sittingdining-loop"], ("together", "together")),
        ("u-eat", "Eating from a bowl", "dine", ["{a}2o-bowl-eat-loopnormal-table"], ("lap", "lap")),
        ("u-relax", "Relaxing in bed", "bed", ["{a}2o-bed-relax-loop-breathe"], ("belly", "head")),
        ("u-bedtv", "Watching TV in bed", "bed", ["{a}2o-bed-relax-tv-loopneutral"], ("belly", "belly")),
        ("u-bedmusic", "Listening to music in bed", "bed", ["{a}2o-bed-relax-listenmusic-headbob"], ("head", "belly")),
        ("u-sleepside", "Asleep on their side", "bed", ["{a}2o-bed-sleep-side-loop"], ("belly", "belly")),
        ("u-bounce", "Bouncing on it", "sit", ["{a}2o-sofa-playful-bounce-loop1"], ("lap", "lap")),
        ("u-remote", "Lounging with the remote", "sit", ["{a}2o-sofa-lounge-idle-loopremoteuse"], ("head", "belly")),
        ("u-bedlaugh", "Laughing at TV in bed", "bed", ["{a}2o-bed-relax-tv-looplaugh"], ("belly", "belly")),
        ("u-warmhands", "Warming hands by the fire", "", ["{a}2o-fireplace-warmhands"], ("together", "together")),
        # (1.04, part D, R5) a baby in a crib, the game's own crib loops (babies only: no other age has them)
        ("u-cribawake", "Lying awake in the crib", "crib", ["{a}2o-crib-idle-loopbreathe"], ("", "")),
        ("u-cribsleep", "Asleep in the crib", "crib", ["{a}2o-crib-sleep-loopbreathe"], ("", "")),
        ("u-cribcry", "Crying in the crib", "crib", ["{a}2o-crib-cry-loopfastsquall"], ("", "")),
        # (1.05) the hot tub's soaks, each played from a corner seat's slot (adults' clips only: children can't use
        # one, and teens and elders take the adults')
        ("u-tubsoak", "Soaking in the hot tub", "tub", ["{a}2o-hottub-soak-loop1"], ("lap", "lap")),
        ("u-tubtalk", "Chatting in the hot tub", "tub", ["{a}2o-hottub-soak-loop-talkidle"], ("lap", "lap")),
        ("u-tubback", "Leaning back in the hot tub", "tub", ["{a}2o-hottub-soak-loop2"], ("lap", "lap")),
        ("u-tubfloat", "Floating in the hot tub", "tub", ["{a}2o-hottub-soak-loop3"], ("lap", "lap")),
        # (1.05) sitting on the floor itself, as at a campfire or hanging out: the game's cross-legged idle, its hips
        # 0.083 m up with the Sim on the floor (research list D 1a; no seat object)
        ("u-floorsit", "Sitting on the floor, legs crossed", "", ["{a}-idle-crosslegged-breathe"], ("lap", "lap"))]
USE_KEYS = [k for k, *_ in USES]
# (1.04, part D, R5) The crib's slot is 0.5 m up in every crib (cribCheap and templateCrib: slot_crib_0 at z 0.500),
# and the baby's crib loops key the root from it (0.121 m along, 0.053 m up, lying down); the scene puts a Sim at a
# slot's place on the floor, so the baby is raised by the slot's height.
CRIB_SLOT_Z = 0.5
# Each use is placed where the game's plain pose for that piece puts the Sim (the photo studio's seat and bed spots
# are measured with these): its hips moved across the floor to where that pose has them. The game's own seated
# idles ("a-idle-knit-sittingliving...") start from another place on the seat (behind the sofa's back, unmoved).
USE_BASE = {"sit": "a-idle-outdoor-chairliving-deepbreath_anim", "dine": "a-idle-outdoor-chairdining-deepbreath_anim",
            "bed": "a2o-bed-relax-loop-breathe_anim"}
# (0.36) and a child's: the game's own child idles on the same pieces, so a child's poses land on the seat as an
# adult's do (found in _use_files' index, as they aren't among face3d's body poses)
USE_BASE_CHILD = {"sit": "c-idle-outdoor-chairliving-deepbreath_anim", "dine": "c-idle-outdoor-chairdining-deepbreath_anim",
                  "bed": "c2o-bed-relax-loopbreathe_anim"}


def _crc32_mpeg2(data):
    """CRC-32/MPEG-2 of some bytes (dbpf's, the tracker's one table)."""
    import dbpf
    return dbpf.crc32_mpeg2(data)


def _hand_binds(d, sk):
    """(0.93) {"l_handcontrol1" or "r_handcontrol1": the node of the Sim's skeleton sk it's bound to} from a clip's
    IK chains (d, the clip as stored). Each target there is the CRC-32/MPEG-2 hash of its point, of that point's
    mirror image (left and right swapped), then its channels, five bytes apart; a point that isn't one of the Sim's
    (on the piece) is left out."""
    names = {struct.pack("<I", _crc32_mpeg2(n.encode())): n for n in sk}
    flip = lambda n: n[0].translate(str.maketrans("lr", "rl")) + n[1:] if n[:2] in ("l_", "r_") else n
    out = {}
    for goal in ("l_handcontrol1", "r_handcontrol1"):
        h = struct.pack("<I", _crc32_mpeg2(goal.encode()))
        at = d.find(h)
        while at >= 0:
            a, b = names.get(d[at - 10:at - 6]), names.get(d[at - 5:at - 1])
            if a and b and flip(a) == b and "handcontrol" not in a:
                out[goal] = a
            at = d.find(h, at + 1)
    return out


def _bound_hands(sk, an, tick, local, binds):
    """(0.93) The Sim posed with each hand in binds on its point (pose_skeleton's attach), as the game holds it:
    the target's turn from its own channel, its place from its "_noxyzoffset" channel where the clip keys it there,
    both in the point's space. local is filled. Returns the sides done."""
    import face3d as F
    binds = {g: n for g, n in binds.items() if an["ik"].get(g + "_a") is not None and F._key_at(an["ik"][g + "_a"], tick) >= 0.5}
    if not binds:   # (none held by its point now)
        F.pose_skeleton(sk, an, tick, None, local)
        return set()
    bones = dict(an["bones"])
    for g in binds:
        off = bones.get(g + "_noxyzoffset", {}).get("pos")
        if off and "pos" not in bones.get(g, {}):
            bones[g] = dict(bones.get(g, {}), pos=off)
        if g[:-1] + "0" not in bones:   # (an arm goes to its second target only where the clip keys its first)
            bones[g[:-1] + "0"] = {}
    a2 = dict(an, bones=bones)
    W = {}
    F.pose_skeleton(sk, a2, tick, None, {}, world_out=W)   # (where the points are: the arms they're on don't move them)
    attach = {g: W[n] for g, n in binds.items() if n in W}
    F.pose_skeleton(sk, a2, tick, None, local, attach=attach)
    return {g[0] for g in attach}


def _rest_hands(sk, an, tick, local, holds, done=()):
    """Ours (see USES): each hand the game holds to the piece (its second target on, its arm unkeyed) bent to rest
    on a point on the Sim's own body instead. local: pose_skeleton's locals, changed in place. done: the sides
    already on the game's own points (0.93)."""
    import face3d as F
    W = F._skeleton_world(sk, local)
    need = [s for s in "lr" if (s not in done and an["ik"].get(s + "_handcontrol1_a") is not None and F._key_at(an["ik"][s + "_handcontrol1_a"], tick) >= 0.5
                                and "rot" not in an["bones"].get(s + "_upperarm", {}))]
    if not need or not all(n in W for n in ("l_thigh", "r_thigh", "l_calf", "r_calf", "spine0", "head")):
        return
    unit = lambda v: (lambda n: [c / n for c in v])(math.sqrt(sum(c * c for c in v)) or 1.0)
    # the body's own directions, from its bones (so lying down works too): its left (in these skeletons the Sim
    # faces +y with its left at -x), up its back, and the way its front faces
    lr = unit([a - b for a, b in zip(W["l_thigh"][1], W["r_thigh"][1])])
    back = unit([a - b for a, b in zip(W["spine2"][1] if "spine2" in W else W["head"][1], W["pelvis"][1] if "pelvis" in W else W["spine0"][1])])
    cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    fwd = unit(cross(lr, back))
    # "up" from the lap: the sky when sitting up, the way the front faces when lying down
    up = [0.0, 0.0, 1.0] if abs(back[2]) >= 0.5 else fwd
    at = lambda p, *moves: [p[k] + sum(m * d[k] for m, d in moves) for k in range(3)]
    knee = lambda s, f: [a + f * (b - a) for a, b in zip(W[s + "_thigh"][1], W[s + "_calf"][1])]
    for s, hold in zip("lr", holds):
        if s not in need:
            continue
        side = 1.0 if s == "l" else -1.0
        if hold == "lap":
            goal = at(knee(s, 0.6), (0.07, up), (0.03 * side, lr))
        elif hold == "together":
            mid = [(a + b) / 2 for a, b in zip(knee("l", 0.6), knee("r", 0.6))]
            goal = at(mid, (0.14, up), (0.05, fwd), (0.05 * side, lr))
        elif hold == "head":
            goal = at(W["head"][1], (-0.1, fwd), (0.02, back), (0.08 * side, lr))
        else:   # "belly"
            goal = at(W["spine0"][1], (0.16, fwd), (0.03, back), (0.07 * side, lr))
        sh = W[s + "_upperarm"][1]
        pole = at(sh, (0.35 * side, lr), (-0.3, fwd), (-0.25, back))
        F._two_bone(sk, local, W, s + "_upperarm", s + "_forearm", s + "_hand", goal, pole, W[s + "_hand"][0])
        local[s + "_hand"] = ((0.0, 0.0, 0.0, 1.0), local[s + "_hand"][1])   # (the wrist straight)
        W = F._skeleton_world(sk, local)
# (0.91) What the game hands a Sim for some of these: a piece with a skeleton of its own and its own clip, made to play
# beside the Sim's (the knitting needles and yarn, accessoryknitting, with "o-idle-knit-knitting-<seat>-loop" beside
# the Sim's "a-idle-knit-<seat>-loop"; the same length). The piece's root is the Sim clip's own origin: at the same
# moment its hand points (slot_left_ik, slot_right_ik, at the ends of its handleft and handright bones) are where the
# Sim's second hand targets are held (l_handcontrol1, r_handcontrol1, keyed a few centimetres off them, which the
# game attaches there while it plays). Checked on the living-room loop: the needles 23 cm in front of the chest at
# shoulder height, the yarn hanging to the lap. Each: the piece, its clip, which hand target goes to which point,
# and the bone it's drawn on (it moves with that hand if the pose is changed after).
USE_PROPS = {"u-knit": ("accessoryknitting", "o-idle-knit-knitting-sittingliving-loop",
                        {"l_handcontrol1": "slot_left_ik", "r_handcontrol1": "slot_right_ik"}, "l_hand", "Knitting"),
             "u-dineknit": ("accessoryknitting", "o-idle-knit-knitting-sittingdining-loop",
                            {"l_handcontrol1": "slot_left_ik", "r_handcontrol1": "slot_right_ik"}, "l_hand", "Knitting")}
_OBJ_BLOCKS = {0x65246462: b"cTransformNode", 0x65245517: b"cShapeRefNode", 0xE9075BC5: b"cBoneDataExtension",
               0x6A836D56: b"cDataListExtension", 0xE519C933: b"cResourceNode"}


def object_skeleton(d):
    """(0.91) A held piece's own skeleton from its scene graph (CRES), in face3d.read_skeleton's form ({name:
    {"parent", "t", "q", "bone", "orient": None}}): its transform nodes, and the transform inside each shape
    reference (where its mesh hangs). The bone numbers are the ones its mesh's weights use. ValueError if it can't be
    read whole (a block of another kind, a broken tree)."""
    tag = bytes([14]) + b"cTransformNode" + struct.pack("<I", 0x65246462)
    try:
        links = struct.unpack_from("<I", d, 4)[0] if struct.unpack_from("<I", d, 0)[0] == 0xFFFF0001 else None
        o = 8 + 16 * links if links is not None else 4 + 12 * struct.unpack_from("<I", d, 0)[0]
        nb = struct.unpack_from("<I", d, o)[0]
        if not 0 < nb <= 500:
            raise ValueError("block count")
        types = struct.unpack_from("<%dI" % nb, d, o + 4)
        o += 4 + 4 * nb
        info = {}
        for bi, t in enumerate(types):
            nm = _OBJ_BLOCKS.get(t)
            if nm is None:
                raise ValueError("block type %08x" % t)
            j = d.find(bytes([len(nm)]) + nm + struct.pack("<I", t), o)
            if j < 0:
                raise ValueError("block not found")
            o = j + 1
            if t not in (0x65246462, 0x65245517):
                continue
            k = d.find(tag, j)
            if k < 0 or (t == 0x65246462 and k != j):
                raise ValueError("no transform")
            o = k + 1 + 14 + 8
            for nm2 in (b"cCompositionTreeNode", b"cObjectGraphNode"):
                if d[o + 1:o + 1 + len(nm2)] != nm2:
                    raise ValueError("transform layout")
                o += 1 + len(nm2) + 8
            ne = struct.unpack_from("<I", d, o)[0]
            if ne > 50:
                raise ValueError("extension count")
            o += 4 + 6 * ne
            n = d[o]
            name = d[o + 1:o + 1 + n].decode("latin1").lower() or "shape%d" % bi
            o += 1 + n
            nk = struct.unpack_from("<I", d, o)[0]
            if nk > 200:
                raise ValueError("child count")
            kids = [struct.unpack_from("<I", d, o + 4 + 6 * c + 2)[0] for c in range(nk)]
            o += 4 + 6 * nk
            tx, q = struct.unpack_from("<3f", d, o), struct.unpack_from("<4f", d, o + 12)
            bone = struct.unpack_from("<I", d, o + 28)[0]
            o += 32
            if not all(math.isfinite(c) for c in tx + q) or name in {v["name"] for v in info.values()}:
                raise ValueError("bad transform")
            info[bi] = {"name": name, "kids": kids, "t": tx, "q": q, "bone": bone if bone < 1000 else None, "shape": t == 0x65245517}
    except (struct.error, IndexError, UnicodeDecodeError) as e:
        raise ValueError("unreadable scene graph: %s" % e)
    for v in info.values():
        for c in v["kids"]:
            if c in info:
                info[c]["parent"] = v["name"]
    out = {v["name"]: {"parent": v.get("parent"), "t": v["t"], "q": v["q"], "bone": v["bone"], "orient": None, "shape": v["shape"]}
           for v in info.values()}
    if sum(1 for v in out.values() if v["parent"] is None) != 1:
        raise ValueError("not one tree")
    return out


def _posed_prop(planner, model, osk, W, bone_frame):
    """(0.91) A held piece's meshes posed by its own skeleton W (pose_skeleton's world_out for osk), each point
    blended by its bone weights as the game skins it, then put in bone_frame's space ((q, t) in the same room: the
    Sim's bone it's drawn on). {"parts": [...], "more": [...] or None}, or None if the piece can't be had."""
    import face3d
    by_num = {b["bone"]: n for n, b in osk.items() if b["bone"] is not None}
    bq, bt = bone_frame
    back = face3d._qconj(bq)
    parts, more, seen = [], [], {}
    for tid, blended, alpha, mesh, used, tris in _object_meshes(planner, model, {}):
        if id(mesh) not in seen:
            sk = face3d.skin(mesh)
            g = mesh.__dict__.get("_g") or {}
            seen[id(mesh)] = (sk, g.get("joints") or [])
        sk, joints = seen[id(mesh)]
        V, N = [], []
        for j in used:
            v = mesh.v[j]
            nv = mesh.n[j] if len(mesh.n) == len(mesh.v) else (0.0, 0.0, 1.0)
            ws = sk[0][j] if sk else []
            p, nn, tot = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0
            for num, w in ws:
                name = by_num.get(num)
                if name is None or name not in W or num >= len(joints):
                    continue
                jq, jt = joints[num]
                wq, wt = W[name]
                inb = [a + b for a, b in zip(face3d._qrot(jq, v), jt)]   # (into the bone's space as bound, then out as posed)
                at = [a + b for a, b in zip(face3d._qrot(wq, inb), wt)]
                rn = face3d._qrot(wq, face3d._qrot(jq, nv))
                p = [a + w * b for a, b in zip(p, at)]
                nn = [a + w * b for a, b in zip(nn, rn)]
                tot += w
            if tot < 1e-6:   # (no weights: where its one shape hangs as posed, else the piece's root)
                shapes = [n for n, b in osk.items() if b.get("shape")]
                wq, wt = W[shapes[0] if len(shapes) == 1 else next(n for n, b in osk.items() if b["parent"] is None)]
                p, nn, tot = [a + b for a, b in zip(face3d._qrot(wq, v), wt)], face3d._qrot(wq, nv), 1.0
            p = [c / tot for c in p]
            V.append(tuple(face3d._qrot(back, [a - b for a, b in zip(p, bt)])))
            N.append(tuple(face3d._unit(face3d._qrot(back, nn))))
        new = {j: i for i, j in enumerate(used)}
        piece = face3d.mesh_json(V, [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in tris], N)
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(tris) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": piece, "tex": tid})
    return {"parts": parts, "more": more or None} if parts or more else None


def _held_targets(planner, files, entry, k, tick):
    """(0.91) For a use with a piece (USE_PROPS): (its skeleton, its pose's world_out, {hand target: its point's
    (q, t)}) at this moment of its clip, in the Sim clip's room, sized by k as the Sim's hand targets are
    (face3d.scaled_anim); None if the game hasn't got it."""
    import face3d
    model, clip, points = entry[0], entry[1], entry[2]
    loc = files.get(clip + "_anim")
    d = planner._obj_res("cres", model + "_cres")
    if not loc or not d:
        return None
    try:
        osk = object_skeleton(d)
        oan = face3d.read_anim(face3d.read_res(*loc))
    except (OSError, ValueError):
        return None
    if abs(k - 1.0) > 1e-9:   # (its root up and forward by the Sim's size, across as it is: as the hand targets are)
        ch = oan["bones"].get("root_trans")
        if ch and "pos" in ch:
            ch = dict(ch, pos=[ch["pos"][0], face3d.keys_mapped(ch["pos"][1], k), face3d.keys_resampled(ch["pos"][2], lambda v: v * k if v > 0 else v)])
            oan = dict(oan, bones=dict(oan["bones"], root_trans=ch))
    W = {}
    face3d.pose_skeleton(osk, oan, tick, world_out=W)
    if not all(p in W for p in points.values()):
        return None
    return osk, W, {goal: W[p] for goal, p in points.items()}


# (0.91) Eating from a bowl: the game snaps a spoon to the Sim's right hand grip, turned by a pose clip of its own
# (the clip's events: "show spoon", utensilSpoon on R_Hand_grip with o2a-bowl-eat-loopSlurp-table-spoon-in-LHand-pose),
# and sets the bowl (with its food on the bowl's slot_bowl_0) on the table's eating slot, which is 0.8 m up on every
# dining table the game has (slot_table_eat_*, checked on all of them, 10 Dec 2026). Studio doesn't know which table
# place is the Sim's, so the bowl goes at that height under where the spoon dips lowest in the clip's loop; (1.05) the
# page then moves it onto the nearest eating slot of the table in front of the Sim, when the table's file has them.
# Each: the spoon, its pose, the grip and the bone it's drawn on; the bowl's pieces and the bone it's drawn on; the
# label.
USE_EATING = {"u-eat": ("utensilspoon", "o2a-bowl-eat-loopslurp-table-spoon-in-lhand-pose", "r_hand_grip", "r_hand",
                        ("bowl", "foodeatbowl"), "pelvis", "Bowl and spoon")}
_TABLE_EAT_HEIGHT = 0.8   # (metres above the floor: the game's dining tables' eating slots)


def _rest_world(osk, at):
    """A piece's skeleton at rest, every node's (q, t) in the room with its root at the point at."""
    import face3d
    W = face3d._skeleton_world(osk, {n: (b["q"], list(b["t"])) for n, b in osk.items()})
    return {n: (q, [a + b for a, b in zip(t, at)]) for n, (q, t) in W.items()}


def _eat_props(planner, files, entry, sk, an, local):
    """(0.91) The spoon in the Sim's hand and the bowl in front of them for an eating use (USE_EATING), as
    {"pieces": [...], "label"}; None if the game hasn't got them. local: the Sim as posed."""
    import face3d
    spoon, clip, grip, hand, bowl, bowl_bone, label = entry
    d, loc = planner._obj_res("cres", spoon + "_cres"), files.get(clip + "_anim")
    world = face3d._skeleton_world(sk, local)
    if not d or not loc or grip not in world or hand not in world or bowl_bone not in world:
        return None
    try:
        ssk = object_skeleton(d)
        Wsp = {}
        face3d.pose_skeleton(ssk, face3d.read_anim(face3d.read_res(*loc)), 0.0, world_out=Wsp)
    except (OSError, ValueError, KeyError):
        return None

    def in_hand(W):   # (the spoon as posed, at the grip of the Sim posed as W)
        gq, gt = W[grip]
        return {n: (face3d._qmul(gq, q), [a + b for a, b in zip(face3d._qrot(gq, t), gt)]) for n, (q, t) in Wsp.items()}
    pieces = []
    got = _posed_prop(planner, spoon, ssk, in_hand(world), world[hand])
    if got:
        pieces.append(dict(got, bone=hand))
    # where the spoon's food dips lowest over the loop: its centre, carried by the node its mesh hangs on
    shapes = [n for n, b in ssk.items() if b.get("shape")]
    food = []
    for x in _object_meshes(planner, spoon, {}):
        m = x[3]
        at = 0
        for g, n in zip(m.groups, m.group_sizes):
            if g.lower() == "food":
                food = sorted({j for t in m.t[at:at + n] for j in t})
            at += n
        if food:
            break
    if len(shapes) != 1 or not food:
        return {"pieces": pieces, "label": label} if pieces else None
    fc = [sum(m.v[j][i] for j in food) / len(food) for i in range(3)]
    low = None
    steps = 40
    for s in range(steps):
        W = {}
        face3d.pose_skeleton(sk, an, an["ticks"] * s / steps, world_out=W)
        q, t = in_hand(W)[shapes[0]]
        p = [a + b for a, b in zip(face3d._qrot(q, fc), t)]
        if p[2] < (low[2] if low else 1e9):
            low = p
    # in the room of the Sim as posed now: the loop's Sim root (root_trans) to this pose's
    W = {}
    face3d.pose_skeleton(sk, an, 0.0, world_out=W)
    base = [low[0] - W["root_trans"][1][0] + world["root_trans"][1][0], low[1] - W["root_trans"][1][1] + world["root_trans"][1][1],
            _TABLE_EAT_HEIGHT]
    slot = None
    for model in bowl:
        bd = planner._obj_res("cres", model + "_cres")
        try:
            bsk = object_skeleton(bd) if bd else None
        except ValueError:
            bsk = None
        if not bsk:
            continue
        root = slot or base
        Wb = _rest_world(bsk, root)
        slot = slot or (Wb["slot_bowl_0"][1] if "slot_bowl_0" in Wb else None)
        got = _posed_prop(planner, model, bsk, Wb, world[bowl_bone])
        if got:
            # (1.05) where this piece stands, in its bone's space: the page moves it from there onto the eating slot
            # of the table in front of the Sim (slot_table_eat_*, object_stage's points)
            bq, bt = world[bowl_bone]
            at = face3d._qrot(face3d._qconj(bq), [a - b for a, b in zip(root, bt)])
            pieces.append(dict(got, bone=bowl_bone, table=True, at=[round(x, 5) for x in at]))   # (0.93: only at a table)
    return {"pieces": pieces, "label": label} if pieces else None


USES_FORMAT = 1   # (raise when what the saved index keeps changes)


_USE_LOCK = threading.Lock()   # (one Sim's pose worked out at a time: two requests at once never see a half-made one)


def _use_files(planner):
    """{animation name: (package, offset, size, compressed)} of USES' animations, found once in the same packages as
    face3d's body poses (about half a minute the first time), then kept in <data>/studio/anims.json with the
    packages' sizes and times, so it's read again only when they change."""
    cache = _cache(planner)
    if "_anims" in cache:
        return cache["_anims"]
    import face3d
    want = ({pat.format(a=a) + "_anim" for _, _, use, pats, _ in USES for pat in pats for a in ("b" if use == "crib" else "pctae")} | set(USE_BASE_CHILD.values())
            | {p[1] + "_anim" for p in USE_PROPS.values()} | {p[1] + "_anim" for p in USE_EATING.values()})
    idx = planner.install.idx
    pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"(sims0|objects\d)", os.path.basename(p).lower())]
    sig = [USES_FORMAT, hashlib.sha256(" ".join(sorted(want)).encode()).hexdigest()[:16], face3d.Install._sig(pkgs)]   # (a new pose in USES: read again)
    obj = getattr(planner, "objects_file", None)   # (the planner's data folder, as face3d keeps its furniture index there)
    path = os.path.join(os.path.dirname(obj), "studio", "anims.json") if obj else None
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict) and saved.get("sig") == sig and isinstance(saved.get("index"), dict):
            out = {}
            for n, v in saved["index"].items():
                if (n not in want or not isinstance(v, list) or len(v) != 4 or not all(type(x) is int for x in v[:3])
                        or not 0 <= v[0] < len(pkgs) or v[1] < 0 or not 0 < v[2] <= 1 << 21):
                    raise ValueError("bad entry")
                out[n] = (pkgs[v[0]], *v[1:])
            cache["_anims"] = out
            return out
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    out, whole = {}, True
    for p in pkgs:
        try:
            with safefile.open_shared(p) as fh:
                total = os.fstat(fh.fileno()).st_size
                for t, g, i, i2, off, size, comp in face3d._package_index(p):
                    if t != face3d.T_ANIM or size > 1 << 21:
                        continue
                    name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                    if name in want:
                        out.setdefault(name, (p, off, size, comp))
        except (OSError, ValueError, struct.error):
            whole = False   # (a package that couldn't be read now: the index isn't saved, so it's read again next time)
            continue
    cache["_anims"] = out
    if path and whole:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            at = {p: k for k, p in enumerate(pkgs)}
            safefile.write_json(path, {"sig": sig, "index": {n: [at[v[0]]] + list(v[1:]) for n, v in out.items()}})
        except OSError:
            pass
    return out


def use_pose(planner, age, sex, key, shape=(0.0, 0.0)):
    """{"studio": the Sim's skeleton in that use's pose (face3d.studio_json), "use": its kind} for an age (face3d's
    stage numbers) and sex ("f"/"m"), or None if the game has no animation for it that reads. shape (0.99): the
    Sim's fat and pregnancy weights (face3d.body_shape's first two), which move the body points hands rest on."""
    import face3d
    entry = next((u for u in USES if u[0] == key), None)
    if not entry or age not in face3d.SKELETONS or (age == 5) != (entry[2] == "crib") or sex not in ("f", "m"):
        return None   # (a baby only in the crib, and only a baby there)
    with _USE_LOCK:
        return _use_pose(planner, age, sex, key, entry, tuple(shape))


def _seat_lift(planner, use):
    """(1.05) How far above the floor a use's clips play from (metres), for pieces whose seat slots aren't on the
    floor: a hot tub's four corner seats, slot0-3_grip, which the game's soak clips play from (research list D 1b;
    the raised tub's at 0.911 m, its seat 0.457 m below each). 0 for every other piece: their clips play from the
    floor. The page puts the Sim on the slot's x, y and turn (seatPlace) but has no height of its own."""
    if use != "tub":
        return 0.0
    try:
        st = planner.object_stage("hottub")
    except Exception:  # noqa: BLE001 - an unreadable tub: its clips from the floor, as the page would have them
        return 0.0
    zs = {round(s[2], 3) for s in (st or {}).get("slots") or []}
    return zs.pop() if len(zs) == 1 else 0.0


def _shaped_points(sk, fat, preg):
    """(0.99) The skeleton with its body points moved for a fat or pregnant Sim, as the game does: it sets two body
    weights by name, "_fat" (Body Flags' fat bit, 0 or 1) and "_pregnant" (0, 0.5 or 1), from the same flags as
    the outfits' fat and pregnancy shapes (FUN_007ad9e0), and the skeleton has a twin of each point a hand can rest
    on, named with that ending, on the same bone (the belly 2.9 cm further forward fat, 8 cm pregnant; the hips
    3-4 cm further out fat). Each point moves towards its twin by its weight (both together: both moves added, as
    only the belly has two, ours). The skeleton itself when neither applies."""
    if not fat and not preg:
        return sk
    out = dict(sk)
    for n, b in sk.items():
        t = list(b["t"])
        for end, w in (("_fat", fat), ("_pregnant", preg)):
            twin = sk.get(n + end)
            if w and twin and twin.get("parent") == b.get("parent"):
                t = [a + w * (c - o) for a, c, o in zip(t, twin["t"], b["t"])]
        if t != list(b["t"]):
            out[n] = dict(b, t=t)
    return out


def _use_pose(planner, age, sex, key, entry, shape=(0.0, 0.0)):
    import face3d
    cache = _cache(planner).setdefault("_uses", {})
    ck = (age, sex, key) + ((shape,) if any(shape) else ())
    if ck in cache:
        return cache[ck]
    cache[ck] = None
    skn = face3d.SKELETONS[age]
    sk = planner._body_res(skn, face3d.read_skeleton)
    sk = sk and _shaped_points(sk, *shape)
    files = _use_files(planner)
    for name in face3d.anim_names(entry[3], age, sex) if sk else []:
        loc = files.get(name)
        if not loc:
            continue
        try:
            raw = face3d.read_res(*loc)
            an = face3d.read_anim(raw)
            k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            if not k:
                continue
            an = face3d.scaled_anim(an, k)
            if entry[2] == "crib":
                an = _lifted(an, CRIB_SLOT_Z, sk)
            tick = face3d._stance_moment(an)
            local, tick = {}, 0.0 if tick is None else tick
            base = planner._body_res(USE_BASE[entry[2]], face3d.read_anim) if entry[2] in USE_BASE and age in (2, 3, 4) else None
            if age == 1 and files.get(USE_BASE_CHILD.get(entry[2], "")):   # (0.36: a child, against a child's own idle there)
                try:
                    base = face3d.read_anim(face3d.read_res(*files[USE_BASE_CHILD[entry[2]]]))
                except (OSError, ValueError, KeyError, TypeError, struct.error):
                    base = None   # (unreadable: the pose as it comes, as before 0.36)
            kb = base and face3d.anim_scale(base, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            b0 = face3d.scaled_anim(base, kb) if kb else None
            if entry[2] in ("sit", "dine"):   # (1.04, part D: a child's chair clips key a half turn the game doesn't draw)
                an = face3d.faced_forward(sk, an, tick)
                b0 = b0 and face3d.faced_forward(sk, b0, face3d._stance_moment(b0) or 0.0)
            if b0 and "root_trans" not in an["bones"]:
                # (0.91) a clip that moves only the upper body (eating from a bowl, dozing: the game plays it over the
                # seat's own idle): the hips and legs from that idle, the clip's bones over them
                bl = {}
                face3d.pose_skeleton(sk, b0, face3d._stance_moment(b0) or 0.0, None, bl)
                psk = {n: dict(b, q=bl[n][0], t=bl[n][1]) for n, b in sk.items()}
            else:
                psk = sk
            held = _held_targets(planner, files, USE_PROPS[key], k, tick) if key in USE_PROPS else None
            if held:   # (0.91) the hands on the piece the game hands them, where its own clip has it now
                # (pose_skeleton bends an arm to its second target only where the clip keys its first: keyed here as
                # nothing, so the arm goes to the piece)
                firsts = {g[:-1] + "0": {} for g in held[2] if g[:-1] + "0" not in an["bones"]}
                face3d.pose_skeleton(psk, dict(an, bones=dict(an["bones"], **firsts)), tick, None, local, attach=held[2])
                world = face3d._skeleton_world(psk, local)
                bone = USE_PROPS[key][3]
                got = _posed_prop(planner, USE_PROPS[key][0], held[0], held[1], world[bone]) if bone in world else None
                prop = got and {"pieces": [dict(got, bone=bone)], "label": USE_PROPS[key][4]}
            else:
                binds = _hand_binds(raw, psk)
                done = _bound_hands(psk, an, tick, local, binds)
                _rest_hands(psk, an, tick, local, entry[4], done)
                prop = _eat_props(planner, files, USE_EATING[key], psk, an, local) if key in USE_EATING else None
            if b0 and "pelvis" in sk and "root_trans" in local:
                bl = {}
                face3d.pose_skeleton(psk, b0, face3d._stance_moment(b0) or 0.0, None, bl)
                want, got = face3d._skeleton_world(psk, bl)["pelvis"][1], face3d._skeleton_world(psk, local)["pelvis"][1]
                q, t = local["root_trans"]
                local["root_trans"] = (q, [t[0] + want[0] - got[0], t[1] + want[1] - got[1], t[2]])
            lift = _seat_lift(planner, entry[2])
            if lift and "root_trans" in local:   # (1.05) played from a seat slot above the floor: the Sim lifted to it
                q, t = local["root_trans"]
                local["root_trans"] = (q, [t[0], t[1], t[2] + lift])
        except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, IndexError, AttributeError, struct.error):
            continue   # (IndexError and AttributeError too: an odd pack's file is one use left out, never the list, audit 20 Dec)
        cache[ck] = {"studio": face3d.studio_json(psk, local), "use": entry[2], "key": key}
        if prop:   # (0.91) {"pieces": [{"bone", "parts", "more"}], "label", "key"}: each piece posed in its bone's space
            cache[ck]["prop"] = dict(prop, key=key)
        break
    return cache[ck]


def uses_for(planner, age, sex):
    """[[key, label, use], ...] of USES the game has an animation for at this age and sex."""
    with _USE_LOCK:
        files = _use_files(planner)
    import face3d
    return [[k, lab, use] for k, lab, use, pats, _ in USES
            if any(n in files for n in face3d.anim_names(pats, age, sex)) and use_pose(planner, age, sex, k)]


# ---------------------------------------------------------------- poses, dances and moves (step 7)
# The game's own animations, offered in three menus: each family a group, by the adults' names ("a-..."); a Sim of
# another age gets their own age's copy where the game has one (face3d.anim_names: teens and elders the adults').
# Loops and single poses only: the clips that start or stop one ("-start", "-stop", "-trans...") are left out.
MOVE_FAMILIES = [("poses", "Photo booth", r"a-photobooth-pose-(.+)"), ("poses", "Camera poses", r"a-camerapose-(.+)"),
                 ("poses", "Create-a-Sim", r"a-uipose-(.+)"), ("poses", "Dance practice", r"a-signatureidle-hobby-dance-practiceposes-?(.*)"),
                 ("dances", "On the spot", r"a-dance-(?:inplace-)?(.+)"), ("dances", "Goofy", r"a-solodance-goofy-(.+)"),
                 ("dances", "Rave", r"a-solodance-rave-(.+)"), ("dances", "Slap dance", r"a-slapdance-?(.*)"),
                 ("dances", "Fire dance", r"a-firedance-perform-sim-(.+)"),
                 ("moves", "Cheering", r"a-react-cheer-(.+)-standing"), ("moves", "Reactions", r"a-react-(?!cheer)(.+)-standing(?:fullbody)?")]
_SKIP_CLIP = re.compile(r"-(start|stop)\b|-trans|-(start|stop)\d|tile2tile|-turn-|learningsim|-teach")
MOVES_FORMAT = 1


def _move_files(planner):
    """{animation name: (package, offset, size, compressed)} of every animation in MOVE_FAMILIES, at any age letter,
    found once in the same packages as face3d's body poses and kept in <data>/studio/moves.json (as _use_files)."""
    rx = re.compile("|".join("(?:%s)" % f[2].replace("a-", "[pctae]-", 1) for f in MOVE_FAMILIES))
    return _anim_index(planner, rx, "_moves", "moves.json", MOVES_FORMAT)


def _anim_index(planner, rx, key, filename, fmt):
    """(0.36: _move_files' search for any set of names) {animation name: (package, offset, size, compressed)} of every
    animation whose name (without "_anim") fully matches rx, kept with the planner and in <data>/studio/<filename>."""
    cache = _cache(planner)
    if key in cache:
        return cache[key]
    import face3d
    idx = planner.install.idx
    pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"(sims0|objects\d)", os.path.basename(p).lower())]
    sig = [fmt, hashlib.sha256(rx.pattern.encode()).hexdigest()[:16], face3d.Install._sig(pkgs)]
    obj = getattr(planner, "objects_file", None)
    path = os.path.join(os.path.dirname(obj), "studio", filename) if obj else None
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict) and saved.get("sig") == sig and isinstance(saved.get("index"), dict):
            out = {}
            for n, v in saved["index"].items():
                if (not isinstance(n, str) or not rx.fullmatch(n[:-5]) or not isinstance(v, list) or len(v) != 4
                        or not all(type(x) is int for x in v[:3]) or not 0 <= v[0] < len(pkgs) or v[1] < 0 or not 0 < v[2] <= 1 << 22):
                    raise ValueError("bad entry")
                out[n] = (pkgs[v[0]], *v[1:])
            cache[key] = out
            return out
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    out, whole = {}, True
    for p in pkgs:
        try:
            with safefile.open_shared(p) as fh:
                total = os.fstat(fh.fileno()).st_size
                for t, g, i, i2, off, size, comp in face3d._package_index(p):
                    if t != face3d.T_ANIM or size > 1 << 22:
                        continue
                    name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                    if name and name.endswith("_anim") and rx.fullmatch(name[:-5]):
                        out.setdefault(name, (p, off, size, comp))
        except (OSError, ValueError, struct.error):
            whole = False
            continue
    cache[key] = out
    if path and whole:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            at = {p: k for k, p in enumerate(pkgs)}
            safefile.write_json(path, {"sig": sig, "index": {n: [at[v[0]]] + list(v[1:]) for n, v in out.items()}})
        except OSError:
            pass
    return out


# Movement names: whole tokens put in plain words, then the rest split from a list of movement words (longest
# first; a stretch not on it stays whole). The game's spelling slips ("breatehloop", "morrocan") are its own.
MOVE_TOKENS = {"loopbreathe": "", "breatheloop": "", "breatehloop": "", "breathe": "", "loop": "", "inplace": "", "standingfullbody": "",
               "fullbody": "", "beg": "easy", "med": "medium", "dif": "hard", "layonfloor": "lying on the floor",
               "sitcrossleg": "sitting cross-legged", "rawkon": "rock on", "mooseears": "moose ears", "crazyarms": "crazy arms",
               "normal": "normal", "goofy": "goofy", "romantic": "romantic", "vampire": "vampire", "werewolf": "werewolf",
               "transatob": "", "transbtoa": "", "trans": "", "armswingdance": "arm swing", "werewolf": "werewolf", "hipshift": "hip shift"}
MOVE_WORDS = sorted(set("""arm arms body bounce booty clap confused cross crazy double down ears fall fist floor flow foot hand hands
head hip hop kick lay lean leg legs moose muscle peace point pointy pump punch rock roll shake shift shoulder shoulders side
sit slide spin step sway swing touch turn twist up weight woohoo base bob high low medium catcall raspberry thumbs sob wail
admire annoyed sigh drop cry boo whistle wolf swoon languish hey you clear throat half above center dance hula slap
confusion embarrassed giggle laugh point scratch sniff stretch yawn angry happy sad shocked surprised hello wave wink
aspiration romance fist pump air guitar hips pose werewolf""".split()), key=len, reverse=True)


def _move_words(tok):
    out, i, odd = [], 0, ""
    while i < len(tok):
        w = next((w for w in MOVE_WORDS if tok.startswith(w, i)), None)
        if w:
            if odd:
                out.append(odd); odd = ""
            out.append(w); i += len(w)
        elif tok[i].isdigit():
            if odd:
                out.append(odd); odd = ""
            j = i
            while j < len(tok) and tok[j].isdigit():
                j += 1
            out.append(str(int(tok[i:j]))); i = j
        else:
            odd += tok[i]; i += 1
    if odd:
        out.append(odd)
    return " ".join(out)


def _move_label(rest, group):
    """'goofy-01' -> 'Goofy 1', 'dif-posabodyroll' -> 'Hard: body roll': the game's name in plain words."""
    out, where = [], ""
    for tok in re.split(r"[-_]+", rest or ""):
        tok = MOVE_TOKENS.get(tok, tok)
        if re.fullmatch(r"pos[abc].+", tok):   # (a rave move from one of its three starting positions: said after it)
            where, tok = tok[3], tok[4:]
        if tok.startswith("loop") and len(tok) > 4:
            tok = tok[4:]
        tok = re.sub(r"(?<=.)loop([a-d])$", r" \1", tok)   # ("confusedloopa": the slap dance's confused part A)
        tok = tok.replace("bdance", "breakdance ")
        tok = tok.replace("shouldershake", "shoulder shake").replace("switchplaces", "switch places")   # (1.00: not "shoulders hake")
        if tok:
            out.append(tok if " " in tok else _move_words(tok))
    text = " ".join(out).strip()
    if re.fullmatch(r"\d+", text):
        text = ("pose " if group == "Create-a-Sim" else "part ") + text
    if group == "Rave" and text.split(" ", 1)[0] in ("easy", "medium", "hard") and " " in text:
        text = text.replace(" ", ": ", 1)
    if where:
        text += " (" + where.upper() + ")"
    return text[:1].upper() + text[1:] if text else group


# (0.39) "Your pose packs": every animation in the game's Downloads folder (read only, as custom content is read for
# Try on), listed in the poses menu by its package's name. A name with an age letter ("a-...", "a2o-...") is offered
# at each age as the game's are; one without is tried on any Sim, and kept where it plays on their skeleton.
CC_ANIMS_MAX = 3000
CC_ANIMS_FORMAT = 1
CC_SKELETONS = {"auskel", "tuskel", "cuskel", "puskel"}   # (a Sim's: an object's or a pet's own animations aren't offered)
_CC_LOCK = threading.Lock()


def _cc_package(p, total_left):
    """One package's Sim animations: {name: [offset, size, compressed]} of those made for a Sim's skeleton."""
    import face3d
    out = {}
    with safefile.open_shared(p) as fh:
        total = os.fstat(fh.fileno()).st_size
        for t, g, i, i2, off, size, comp in face3d._package_index(p):
            if t != face3d.T_ANIM or size > 1 << 22 or len(out) >= total_left:
                continue
            try:
                an = face3d.read_anim(face3d._read_from(fh, off, size, comp, total=total))
            except (ValueError, IndexError, KeyError, struct.error):
                continue
            name = (an.get("name") or "") if isinstance(an, dict) else ""
            name = name or face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total)) or ""
            if an.get("skeleton") in CC_SKELETONS and name.endswith("_anim") and re.fullmatch(WORD[:-6] + "{1,120}", name):
                out.setdefault(name, [off, size, comp])
    return out


def _cc_anims(planner):
    """{animation name: (package, offset, size, compressed)} of the Sim animations in Downloads' packages (at most
    CC_ANIMS_MAX). Worked out once per reading of the install (face3d's Install checks Downloads every couple of
    minutes), and kept in <data>/studio/ccanims.json one package at a time by its size and time, so only a new or
    changed package is read again. Names the game's own move lists have (a replacement animation) are left to them."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner)
    got = cache.get("_cc_anims")
    if got and got[0] is idx:
        return got[1]
    with _CC_LOCK:
        got = cache.get("_cc_anims")
        if got and got[0] is idx:
            return got[1]
        pkgs = idx["pkgs"][idx.get("cc_from", len(idx["pkgs"])):]
        obj = getattr(planner, "objects_file", None)
        path = os.path.join(os.path.dirname(obj), "studio", "ccanims.json") if obj else None
        saved = {}
        try:
            with open(path, encoding="utf-8") as f:
                j = json.load(f)
            if isinstance(j, dict) and j.get("v") == CC_ANIMS_FORMAT and isinstance(j.get("pkgs"), dict):
                saved = j["pkgs"]
        except (OSError, TypeError, ValueError):
            pass
        keep, out, changed = {}, {}, False
        with _USE_LOCK:
            game = set(_move_files(planner))
        for p in pkgs:
            if len(out) >= CC_ANIMS_MAX:
                break
            try:
                st = os.stat(p)
            except OSError:
                continue
            was = saved.get(p)
            if isinstance(was, list) and len(was) == 3 and was[0] == st.st_size and was[1] == int(st.st_mtime) and isinstance(was[2], dict):
                found = was[2]
            else:
                try:
                    found = _cc_package(p, CC_ANIMS_MAX - len(out))
                except (OSError, ValueError, struct.error):
                    continue
                changed = True
            keep[p] = [st.st_size, int(st.st_mtime), found]
            for n, v in found.items():
                if (n not in game and isinstance(v, list) and len(v) == 3 and type(v[0]) is int and type(v[1]) is int and type(v[2]) in (bool, int)
                        and re.fullmatch(WORD[:-6] + "{1,120}", n)):
                    out.setdefault(n, (p, *v))
        if path and (changed or set(keep) != set(saved)):
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                safefile.write_json(path, {"v": CC_ANIMS_FORMAT, "pkgs": keep})
            except OSError:
                pass
        cache["_cc_anims"] = (idx, out)
        return out


def _cc_move_key(name):
    """'a-pose-wave_anim' -> 'cc:{a}-pose-wave' (offered by age, as the game's are); a name without an age letter
    keeps its own."""
    base = name[:-5]
    return "cc:{a}" + base[1:] if re.match(r"[pctae](2o)?-", base) else "cc:" + base


def _cc_label(rest):
    """A creator's animation name in plain words: 'pose_wave-02' -> 'Pose wave 2' (their own spelling kept: the game's
    word list is for its own names)."""
    words = [str(int(w)) if w.isdigit() else w for w in re.split(r"[-_. ]+", rest) if w]
    text = " ".join(words) or rest
    return text[:1].upper() + text[1:]


def _cc_names(key, age, sex):
    import face3d
    return face3d.anim_names([key[3:]], age, sex) if "{a}" in key else [key[3:] + "_anim"]


def moves_for(planner, age, sex):
    """[[name ("{a}-..."), menu, group, label], ...] of MOVE_FAMILIES this age and sex has an animation for."""
    import face3d
    with _USE_LOCK:
        files = _move_files(planner)
    out, seen = [], set()
    for n in sorted(files):
        base = n[:-5]
        if not n.startswith("a-") or _SKIP_CLIP.search(base):
            continue
        for menu, group, rx in MOVE_FAMILIES:
            m = re.fullmatch(rx, base)
            if not m:
                continue
            if group == "Create-a-Sim" and not re.match(r"[%s]" % sex, m.group(1) or ""):
                break   # (Create-a-Sim's poses are a man's or a woman's)
            key = "{a}" + base[1:]
            if key not in seen and any(x in files for x in face3d.anim_names([key], age, sex)):
                seen.add(key)
                out.append([key, menu, group, _move_label(m.group(1) if group != "Create-a-Sim" else m.group(1)[1:], group)])
            break
    cc = _cc_anims(planner)
    for n in sorted(cc):
        key = _cc_move_key(n)
        if key in seen or len(key) > 130 or not any(x in cc for x in _cc_names(key, age, sex)):
            continue
        seen.add(key)
        pack = os.path.splitext(os.path.basename(cc[n][0]))[0]
        rest = re.sub(r"^[pctae](2o)?-", "", n[:-5])
        out.append([key, "poses", "Your pose packs", ("%s: %s" % (pack, _cc_label(rest)))[:80]])
    return out


# (0.36) Two-Sim animations with children and toddlers: the game's own halves, the older Sim's first. kind says who
# plays them: "a2c" a teen or older with a child, "c2c" two children, "a2p" a teen or older with a toddler, "c2p" a
# child with a toddler, "p2p" two toddlers. dist as face3d's PAIRS (metres in front, facing; "shared": one space,
# both on the same spot), the adults' measures for the same social, scaled with the Sims as theirs are; those with a
# toddler, which the adults don't have, set by eye (each half is made standing on its own spot). "carried" (0.37):
# one space, the toddler held. Both halves of the game's carry key their hands only as second targets
# (l_/r_handcontrol1) on the other Sim, and the toddler's half stands on the floor, as the game lifts a carried
# toddler onto the carrier; so the toddler is lifted first (hips to the carrier's hips, CARRY_LIFT above), then
# pair_frames finds each hand's bone on the other within reach, as it does for a hug.
KID_PAIRS = [("joke", "Tell a joke", "a2c", 0.7, "a2c-insidejoke-accept-teller", "c2a-insidejoke-accept-listener"),
             ("cheerup", "Cheer up", "a2c", 0.7, "a2c-soc-cheerup-cheerer-accept", "c2a-soc-cheerup-cheeree-accept"),
             ("highfive", "High five", "a2c", 0.56, "a2c-greethighfive-greet", "c2a-greethighfive-greet"),
             ("hug", "Hug", "a2c", 0.42, "a2c-soc-hugfriendly-hugger-accept", "c2a-soc-hugfriendly-huggee-accept"),
             ("kissfamily", "Kiss goodnight", "a2c", 0.45, "a2c-soc-kissfamily-kisser-accept", "c2a-soc-kissfamily-kissee-accept"),
             ("tickle", "Tickle", "a2c", 0.58, "a2c-soc-play-tickle-tickler-accept", "c2a-soc-play-tickle-ticklee-accept"),
             ("danceonfeet", "Dance on their feet", "a2c", "shared", "a2c-soc-danceonfeet-dance-loop1", "c2a-soc-danceonfeet-dance-loop1"),
             ("rps", "Rock, paper, scissors", "a2c", 0.6, "a2c-soc-rps-player-rock-win", "c2a-soc-rps-playee-scissors-lose"),
             ("yell", "Yell at", "a2c", 0.7, "a2c-react-yellat-yeller", "c2a-react-yellat-yellee"),
             ("chat", "Chat", "c2c", 0.7, "c2c-soc-gossip-gossiper-accept", "c2c-soc-gossip-gossipee-accept"),
             ("joke", "Tell a joke", "c2c", 0.7, "c2c-insidejoke-accept-teller", "c2c-insidejoke-accept-listener"),
             ("cheerup", "Cheer up", "c2c", 0.7, "c2c-soc-cheerup-cheerer-accept", "c2c-soc-cheerup-cheeree-accept"),
             ("apologise", "Apologise", "c2c", 0.7, "c2c-soc-apologize-apologizer-standing", "c2c-soc-apologize-apologizee-standing"),
             ("highfive", "High five", "c2c", 0.56, "c2c-greethighfive-greet-greeter", "c2c-greethighfive-greet-greetee"),
             ("hug", "Hug", "c2c", 0.42, "c2c-soc-hugfriendly-hugger-accept", "c2c-soc-hugfriendly-huggee-accept"),
             ("tickle", "Tickle", "c2c", 0.58, "c2c-soc-play-tickle-tickler-accept", "c2c-soc-play-tickle-ticklee-accept"),
             ("marymack", "Clapping game", "c2c", 0.5, "c2c-soc-play-marymack-player-accept", "c2c-soc-play-marymack-playee-accept"),
             ("pillow", "Pillow fight", "c2c", 0.48, "c2c-pillowfight-fighter-loop1", "c2c-pillowfight-fightee-loop1"),
             ("slowdance", "Slow dance", "c2c", 0.52, "c2c-slowdance-sima-loop1", "c2c-slowdance-simb-loop1"),
             ("yell", "Yell at", "c2c", 0.7, "c2c-react-yellat-yeller", "c2c-react-yellat-yellee"),
             ("carry", "Carry them", "a2p", "carried", "a2p-carry", "p2a-carry"),
             ("snuggle", "Snuggle", "a2p", "carried", "a2p-soc-hugsnuggle-snuggler-accept", "p2a-soc-hugsnuggle-snugglee-accept"),
             ("tossup", "Toss in the air", "a2p", "carried", "a2p-soc-playhorseplay-player-looptosshigh", "p2a-soc-playhorseplay-playee-looptosshigh"),
             ("tickle", "Tickle", "a2p", 0.5, "a2p-soc-play-tickle-tickler-accept", "p2a-soc-play-tickle-ticklee-accept"),
             ("peekaboo", "Peekaboo", "a2p", 0.65, "a2p-peekaboo-loop1", "p2a-peekaboo-loop1"),
             ("peekaboo", "Peekaboo", "c2p", 0.7, "c2p-peekaboo-loop1", "p2c-peekaboo-loop1"),
             ("tickle", "Tickle", "c2p", 0.45, "c2p-soc-play-tickle-accept", "p2c-soc-play-tickle-ticklee-accept"),
             ("talk", "Talk", "c2p", 0.6, "c2p-soc-sit-talk", "p2c-soc-sit-talk"),
             # (0.38) two teens or older, beside face3d's own list: the photo booth's poses for two (made in one space,
             # as the booth's bench seats them side by side) and the playful bed cuddle, laid over relaxing in bed as
             # face3d lays its bed pairs
             ("boothn1", "Photo booth, normal 1", "a2a", "shared", "a2a-photobooth-pose-normal-01-sima", "a2a-photobooth-pose-normal-01-simb"),
             ("boothn2", "Photo booth, normal 2", "a2a", "shared", "a2a-photobooth-pose-normal-02-sima", "a2a-photobooth-pose-normal-02-simb"),
             ("boothn3", "Photo booth, normal 3", "a2a", "shared", "a2a-photobooth-pose-normal-03-sima", "a2a-photobooth-pose-normal-03-simb"),
             ("boothn4", "Photo booth, normal 4", "a2a", "shared", "a2a-photobooth-pose-normal-04-sima", "a2a-photobooth-pose-normal-04-simb"),
             ("boothg1", "Photo booth, goofy 1", "a2a", "shared", "a2a-photobooth-pose-goofy-01-sima", "a2a-photobooth-pose-goofy-01-simb"),
             ("boothg2", "Photo booth, goofy 2", "a2a", "shared", "a2a-photobooth-pose-goofy-02-sima", "a2a-photobooth-pose-goofy-02-simb"),
             ("boothg3", "Photo booth, goofy 3", "a2a", "shared", "a2a-photobooth-pose-goofy-03-sima", "a2a-photobooth-pose-goofy-03-simb"),
             ("boothg4", "Photo booth, goofy 4", "a2a", "shared", "a2a-photobooth-pose-goofy-04-sima", "a2a-photobooth-pose-goofy-04-simb"),
             ("boothr1", "Photo booth, romantic 1", "a2a", "shared", "a2a-photobooth-pose-romantic-01-sima", "a2a-photobooth-pose-romantic-01-simb"),
             ("boothr2", "Photo booth, romantic 2", "a2a", "shared", "a2a-photobooth-pose-romantic-02-sima", "a2a-photobooth-pose-romantic-02-simb"),
             ("boothr3", "Photo booth, romantic 3", "a2a", "shared", "a2a-photobooth-pose-romantic-03-sima", "a2a-photobooth-pose-romantic-03-simb"),
             ("boothr4", "Photo booth, romantic 4", "a2a", "shared", "a2a-photobooth-pose-romantic-04-sima", "a2a-photobooth-pose-romantic-04-simb"),
             ("bedplay", "Play in bed", "a2a", "bed", "a2a-bed-cuddler-playin-loop1", "a2a-bed-cuddlee-playin-loop1"),
             # (0.41) the fight's loops, made on the floor and partly under it (the game hides that in its dust cloud):
             # lifted frame by frame so no one goes below the floor (KID_FLOORED); the headlock, in place of face3d's,
             # with the other Sim 25 cm nearer (KID_SHIFT), where its arms reach round them all through
             ("grapple", "Grapple", "a2a", "shared", "a2a-soc-fightattack-fighter-loopgrapple", "a2a-soc-fightattack-fightee-loopgrapple"),
             ("tackle", "Tackle", "a2a", "shared", "a2a-soc-fightattack-fighter-looptackle", "a2a-soc-fightattack-fightee-loopdodge"),
             ("headlock", "Headlock", "a2a", "shared", "a2a-soc-fightattack-fighter-loopheadlock", "a2a-soc-fightattack-fightee-loopheadlock"),
             ("hug", "Hug", "p2p", 0.32, "p2p-toddlerhug-accepter", "p2p-toddlerhug-acceptee"),
             # (0.95) a teen or older with a baby: the game's own pairs (BABY_PLACE says where the baby is held)
             ("bcarry", "Carry them", "a2b", "baby", "a-idle-carrybaby-breathe", "b-idle-carrybaby-breathe"),
             ("bbounce", "Hold and bounce", "a2b", "baby", "a2b-soc-holdbaby-loopbounce", "b2a-soc-holdbaby-loopbounce"),
             ("bnuzzle", "Nuzzle", "a2b", "baby", "a2b-soc-holdbaby-loopnuzzle", "b2a-soc-holdbaby-loopnuzzle"),
             ("bpat", "Pat their back", "a2b", "baby", "a2b-soc-holdbaby-looppat", "b2a-soc-holdbaby-looppat"),
             ("bplay", "Bounce in the air", "a2b", "baby", "a2b-soc-playwithbaby-loopbounce", "b2a-soc-playwithbaby-loopbounce"),
             ("bportl", "Portrait, left arm", "a2b", "shared", "a2b-portraitpose-holdleftarm", "b2a-portraitpose-holdleftarm"),
             ("bportr", "Portrait, right arm", "a2b", "shared", "a2b-portraitpose-holdrightarm", "b2a-portraitpose-holdrightarm"),
             # (1.05, Part 5, R5) at a crib: the carrier stands at its route_crib_0_n and the baby's half is in parts
             # (CRIB_PARTS: the first named here)
             ("cribput", "Put in the crib", "a2b", "crib", "a2b-crib-put-putter", "b2a-crib-put-puttee-inhand"),
             ("cribget", "Lift out of the crib", "a2b", "crib", "a2b-crib-get-getter", "b2a-crib-get-gettee-incrib"),
             ("cribtuck", "Tuck in", "a2b", "crib", "a2b-crib-tuckin", "b2o-crib-sleep-loopbreathe")]
CARRY_LIFT = 0.05   # (a carried toddler's hips this far above the carrier's, in metres)
# Where each held hand hangs (pair_frames' attach_to): the game's own "...target_surface" bones, the places on a body
# its animations hold, chosen by trying every bone of the other Sim for the keyed target and keeping those in reach
# and touching (0.37: the carrier's left hand on the toddler's left hip, its right on their back; the toddler's
# hands on the carrier's right shoulder and back; a toss holds both hips)
_CARRY_HOLD = {"a": {"l": ("l_hiptarget_surface",), "r": ("backtarget_surface", "r_hiptarget_surface", "l_shouldertarget_surface")},
               "b": {"l": ("r_shouldertarget_surface",), "r": ("backtarget_surface", "r_shouldertarget_surface")}}
# (0.95) A baby in arms: the game puts the baby where its slot on the carrier says, which neither half keys, so the
# baby's half is moved (forward, up; metres at adult size) to where the carrier's hand targets are within an arm's
# reach (0.42-0.5 m from the shoulder) all through and the baby is as far from the carrier's spine as in the game's
# own portrait holds, which are made in one space (0.19-0.21 m): found by trying places on every frame. The hands
# hold the baby's bottom and back (the bones each half's hand targets name: bottomtarget_surface, spine_grip). The
# carry is the game's own carrying idle; the portrait poses need no moving.
BABY_PLACE = {"bcarry": (0.32, 1.14), "bplay": (0.0, 1.5)}
# (1.04, part D, R5) The standing holds hang from the carrier, as the game does: its containment slots hang a baby
# from one of the Sim's bones, and the baby's half keys its root as a small offset in that bone's frame (the holds
# start and end at "carry-root"; the crib hand-over lands within 2.4 cm this way, the research's check). Before, each
# was moved by a fixed amount found by trying. Carrying stays as measured: hung from the belly point ("carry-belly")
# it lay 1.23-1.36 m up, where the Legacy game shows the two-arm cradle at about 1.05-1.22 m, on the forearms at
# elbow height (4d screenshots, 11 Dec), and the measured place gives 1.09-1.28 m.
BABY_HUNG = {"bbounce": "root_grip", "bnuzzle": "root_grip", "bpat": "root_grip"}
_BABY_HOLD = {"a": {"l": ("bottomtarget_surface",), "r": ("spine_grip",)}}
KID_ATTACH = {"carry": _CARRY_HOLD, "snuggle": _CARRY_HOLD,
              "tossup": {"a": {"l": ("l_hiptarget_surface",), "r": ("r_hiptarget_surface",)}},
              "pillow": {"a": ("own:r_hand",), "b": ("own:r_hand",)},   # (0.38: the pillow in their own right hand, as face3d.PAIR_ATTACH)
              "bcarry": _BABY_HOLD, "bbounce": _BABY_HOLD, "bnuzzle": _BABY_HOLD, "bpat": _BABY_HOLD,   # (0.95)
              "bplay": {"a": {"l": ("spine_grip",), "r": ("spine_grip",)}}}
KID_BASES = {"bedplay": "a2o-bed-relax-loop-breathe"}   # (0.38: the pose a pair is laid over, as face3d.PAIR_BASES)
KID_FLOORED = {"grapple", "tackle", "headlock"}   # (0.41: kept above the floor, frame by frame)
# (0.41) the second Sim moved across the floor (metres, in the first's frame) before the hands are worked out: found by
# trying places for the headlock's other Sim until the first's hands reach a bone of theirs in every frame
KID_SHIFT = {"headlock": (0.0, -0.25)}
KID_KINDS = {"a2a": ((2, 3, 4), (2, 3, 4)), "a2c": ((2, 3, 4), (1,)), "c2c": ((1,), (1,)), "a2p": ((2, 3, 4), (0,)), "c2p": ((1,), (0,)), "p2p": ((0,), (0,)), "a2b": ((2, 3, 4), (5,))}
KID_PAIRS_FORMAT = 5   # (1.04, part D: 2, with the held pillow's own clips; 1.05: 3, the crib's; 4, the tosses' parts; 5, the carry)
# (1.05, Part 5, R5) The crib's hand-overs and tuck-in. Every crib is cribCheap_cres or templateCrib_cres, the same
# nodes: the carrier stands at route_crib_0_n facing the crib, and the baby lies at slot_crib_0. The baby's half is
# the game's own parts one after the other: "hand" hung from the carrier's belly point, as the game's containment slot
# hangs it, "crib" keyed in the crib slot's frame. The research's check: at the end of the put's "inhand" part the
# baby hung from the belly point lands within 2.4 cm of the "incrib" part's first frame. The put's parts run 342 ms
# past the carrier's half (3224 + 4342 against 7224 ms): the baby's last moment lying in the crib is left off, so
# neither half is stretched. The tuck-in's baby sleeps through it, its loop going round.
CRIB_PARTS = {"cribput": (("b2a-crib-put-puttee-inhand", "hand"), ("b2a-crib-put-puttee-incrib", "crib")),
              "cribget": (("b2a-crib-get-gettee-incrib", "crib"), ("b2a-crib-get-gettee-inhand", "hand")),
              "cribtuck": (("b2o-crib-sleep-loopbreathe", "crib"),)}
CRIB_MODEL = "cribcheap"
CRIB_HOLD = "bellytarget_surface"
_PAIR_OBJECTS = ("pillow",)   # (face3d.PAIR_OBJECTS' keys: face3d is imported late)


def face3d_held_clip(name):
    import face3d
    return face3d.held_clip(name)
# (0.37) A teen or older with a pet: the game's halves by the pet's skeleton letter (face3d.pet_letter: d large dog,
# l small dog, f cat, w puppy, k kitten), "{p}" in the names; the Sim leads. dist as KID_PAIRS, set by eye.
PET_PAIRS = [("praise", "Praise", "dlfwk", 0.8, "a2{p}-soc-praise-loop1", "{p}2a-soc-praise-loop1"),
             ("scold", "Scold", "dlfwk", 1.0, "a2{p}-soc-scold-accept", "{p}2a-soc-scold-accept"),
             ("yell", "Yell at", "dlf", 1.0, "a2{p}-soc-petyellat-accept", "{p}2a-soc-petyellat-accept"),
             ("rubbelly", "Rub their belly", "dl", 0.95, "a2{p}-soc-rubbelly-loop1", "{p}2a-soc-rubbelly-loop1"),
             ("razzle", "Play rough", "dl", 0.7, "a2{p}-soc-playrazzle-loop1", "{p}2a-soc-playrazzle-loop1"),
             ("playdead", "Play dead", "dl", 1.1, "a2{p}-soc-command-succeedplaydead", "{p}2a-soc-command-succeedplaydead"),
             # (1.05: a cat's is the short one, the only one the game has for the Sim's half; before, it was offered and
             # couldn't be read)
             ("playdead", "Play dead", "f", 1.1, "a2{p}-soc-command-succeedplaydead-short", "{p}2a-soc-command-succeedplaydead-short"),
             # (0.97) the pet held (PET_HOLDS): a cat facing the Sim, as the other socials (the hands meet it where
             # they take hold within 3 cm at 0.7 m, 25 cm or more any other way); a puppy or kitten in the palm ("held")
             ("hug", "Hug", "f", 0.7, "a2{p}-soc-hug-accept", "{p}2a-soc-hug-accept"),
             ("toss", "Toss in the air", "f", 0.7, "a2{p}-soc-play-tossinair-loop1", "{p}2a-soc-play-tossinair-loop1"),
             ("hold", "Hold them", "wk", "held", "a2{p}-soc-givelove-loophold", "{p}2a-soc-givelove-loophold"),
             ("snuggle", "Snuggle", "wk", "held", "a2{p}-soc-givelove-loopsnuggle", "{p}2a-soc-givelove-loopsnuggle"),
             ("tickle", "Tickle", "wk", "held", "a2{p}-soc-playwith-looptickle", "{p}2a-soc-playwith-looptickle"),
             ("tossup", "Toss in the air", "wk", "held", "a2{p}-soc-play-tossinair-loop1", "{p}2a-soc-play-tossinair-loop1"),
             # (0.98) more of the same: stroking and shaking in the palm, and picking up and putting down, whose pet
             # half lifts itself facing the Sim (the hands meet it within 5-6 cm at 0.7 m, 11 cm or more elsewhere)
             ("stroke", "Stroke them", "wk", "held", "a2{p}-soc-givelove-looppet", "{p}2a-soc-givelove-looppet"),
             ("shake", "Shake playfully", "wk", "held", "a2{p}-soc-playwith-loopshake", "{p}2a-soc-playwith-loopshake"),
             ("pickup", "Pick up", "wk", 0.7, "a2{p}-soc-givelove-start", "{p}2a-soc-givelove-start-onfloor"),
             ("putdown", "Put down", "wk", 0.7, "a2{p}-soc-givelove-stop", "{p}2a-soc-givelove-stop-onfloor"),
             # (1.05) the animal officer's carry: a still pose, the pet against the chest, the left hand's target on
             # the Sim's own spine2 (the hands meet the pet within 4-5 cm, as the palm holds)
             ("carry", "Carry them", "wk", "held", "a2{p}-npccop-carry", "{p}2a-npccop-carry-loopbreathe")]
# (0.97) the pairs that hold the pet: each hand on the pet's own point the clip names (_hand_binds), its arm worked
# whenever either target holds (since 1.04 face3d's own reach: each hand's targets blended by their weights)
PET_HOLDS = {"hug", "toss", "hold", "snuggle", "tickle", "tossup", "stroke", "shake", "pickup", "putdown", "carry"}
# (1.05, Part 5) The tosses as the game plays them: the start, both loops and the end one after another (each part the
# same length in both halves), in place of the first loop on its own. The name in PET_PAIRS is the first loop's.
PET_SEQUENCES = {"toss": ("start", "loop1", "loop2", "stop"), "tossup": ("start", "loop1", "loop2", "stop")}


def _pet_names(entry, letter, col):
    """(1.05) The animation, or the parts in order (PET_SEQUENCES), for one half of a PET_PAIRS entry and pet letter."""
    name = entry[4 + col].format(p=letter)
    parts = PET_SEQUENCES.get(entry[0])
    return tuple(re.sub(r"-loop1$", "-" + part, name) for part in parts) if parts else name
# Where a hand touches the pet, the distance is fine-tuned so it does (face3d.pair_distance, as for a kiss): the
# Sim's joints, the pet's, and the gap when touching
PET_TOUCH = {"praise": (("r_hand", "l_hand"), ("head",), 0.1), "razzle": (("r_hand", "l_hand"), ("head",), 0.1)}
PET_LETTERS = "dlfwk"
PET_EXPR_FORMAT = 1


def kid_kind(age_a, age_b):
    """The KID_PAIRS kind for two Sims of these ages (face3d's 0 toddler to 4 elder) in this order, or None."""
    return next((k for k, (x, y) in KID_KINDS.items() if age_a in x and age_b in y), None)


def kid_pair(planner, key, age_a, sex_a, age_b, sex_b):
    """(0.36) A KID_PAIRS animation for these two, worked out as face3d's Planner.pair does (both halves scaled by one
    amount, each on its own skeleton, pair_frames) from the game's own halves; None if it can't be had. The latest
    few are kept, as the adults' are."""
    import face3d
    kind = kid_kind(age_a, age_b)
    entry = next((p for p in KID_PAIRS if p[0] == key and p[2] == kind), None)
    if not entry:
        return None
    cache = _cache(planner).setdefault("_kid_pairs", {})
    ck = (key, age_a, sex_a, age_b, sex_b)
    with _KID_LOCK:   # (two quick clicks: worked out once, as face3d's Planner.pair does)
        if ck in cache:
            cache[ck] = cache.pop(ck)
            return cache[ck]
        got = _kid_pair(planner, entry, ck)
        while len(cache) >= 12:
            cache.pop(next(iter(cache)))
        cache[ck] = got
        return got


_KID_LOCK = threading.Lock()


def _pair_names():
    """Every animation KID_PAIRS and PET_PAIRS name (the pets' for each letter they're for)."""
    pets = [_pet_names(p, x, c) for p in PET_PAIRS for x in p[2] for c in (0, 1)]
    return ([n for p in KID_PAIRS for n in p[4:6]] + [n for got in pets for n in ((got,) if isinstance(got, str) else got)] + list(KID_BASES.values())
            + [face3d_held_clip(n) for p in KID_PAIRS if p[0] in _PAIR_OBJECTS for n in p[4:6]]   # (1.04: the pillow's own clips)
            + [n for parts in CRIB_PARTS.values() for n, _ in parts])   # (1.05: the baby's parts at the crib)


def _kid_pair(planner, entry, ck):
    key, age_a, sex_a, age_b, sex_b = ck
    return _pair_of(planner, key, [(age_a, entry[4]), (age_b, entry[5])], entry[3])


def _pair_of(planner, key, specs, dist, touch=None, files=None, loop=None):
    """(0.37) Two halves [(face3d age, or a pet's letter; animation name)] worked out together (see kid_pair).
    (Plan A) files: another index to find the halves in (game_dance_pair's); loop: False for a one-off whatever the
    names say (a dance chooser's move plays once)."""
    import face3d
    if files is None:
        with _USE_LOCK:
            files = _anim_index(planner, re.compile("|".join(re.escape(n) for n in _pair_names())), "_kid_pair_files", "kidpairs.json", KID_PAIRS_FORMAT)
    halves, raw, attach_to = [], [], None
    for age, name in specs:
        skn = age + "uskel_cres" if isinstance(age, str) else face3d.SKELETONS.get(age)
        sk = planner._body_res(skn, face3d.read_skeleton) if skn else None
        names = (name,) if isinstance(name, str) else name   # (1.05: a toss's parts, played one after another)
        locs = [files.get(n + "_anim") for n in names]
        if not sk or not all(locs):
            return None
        raws = [face3d.read_res(*loc) for loc in locs]
        raw.append(raws[0])
        parts = []
        for d in raws:
            an = face3d.read_anim(d)
            if an and isinstance(age, str) and an.get("petmorphs"):   # (0.82: a pet's half keeps its face, as the game moves it)
                an = dict(an, morphs={**an["morphs"], **an["petmorphs"]})
            parts.append(an)
        if not all(parts):
            an = None
        elif len(parts) > 1:
            starts = [sum(a["ticks"] for a in parts[:i]) for i in range(len(parts))]
            an = _joined_anim(list(zip(parts, starts)), starts[-1] + parts[-1]["ticks"])
        k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5]) if an else None
        if not k:
            return None
        halves.append([sk, an, k])
    if not halves[0][1]["ticks"] and halves[1][1]["ticks"]:   # (1.05: a still pose, the animal officer's carry, held
        halves[0][1] = dict(halves[0][1], ticks=halves[1][1]["ticks"])   # for the other half's loop)
    k = (halves[0][2] + halves[1][2]) / 2
    base = None
    if key in KID_BASES and isinstance(specs[0][0], int):   # (0.38: laid over its pose, the rest of the body from it)
        loc = files.get(KID_BASES[key] + "_anim")
        if not loc:
            return None
        base = face3d.read_anim(face3d.read_res(*loc))
    for h in halves:
        h[1] = face3d.over_base(face3d.scaled_pair_anim(h[1], k, h[2]), face3d.scaled_pair_anim(base, k, h[2]) if base else None)
    crib = None
    if dist == "crib":   # (1.05: the baby's parts, the carrier at the crib's route node)
        got = _crib_baby(planner, key, files, halves, k)
        if got is None:
            return None
        halves[1][1], crib = got
        dist, loop = "shared", False
    carried = dist == "carried"
    if key in KID_SHIFT and all(isinstance(a, int) for a, _ in specs):
        dx, dy = KID_SHIFT[key]
        halves[1][1] = _shifted(halves[1][1], dx * k, dy * k, 0.0, halves[1][0])
    dist = dist * k if isinstance(dist, (int, float)) else dist
    if touch and isinstance(dist, (int, float)):
        dist = face3d.pair_distance(halves[0][0], halves[0][1], halves[1][0], halves[1][1], dist, touch)
    if key in PET_HOLDS and isinstance(specs[1][0], str):   # (0.97: a pet in the Sim's arms)
        if dist == "held":
            halves[1][1] = _held_pet(halves[1][1], halves[1][0], halves[0][1], halves[0][0])
            dist = "shared"
        attach_to = {"a": {g[0]: (b,) for g, b in _hand_binds(raw[0], halves[1][0]).items()}}
    if dist == "baby" and key in BABY_HUNG:   # (1.04: hung from the carrier's bone, frame by frame)
        hung = _hung_baby(halves[1][1], halves[1][0], halves[0][1], halves[0][0], BABY_HUNG[key])
        if hung is None:
            return None
        halves[1][1] = hung
        dist = "shared"
    elif dist == "baby":   # (0.95: held where BABY_PLACE says)
        fwd, up = BABY_PLACE[key]
        halves[1][1] = _shifted(halves[1][1], 0.0, fwd * k, up * k, halves[1][0])
        dist = "shared"
    if dist == "carried":
        WA, WB = {}, {}
        face3d.pose_skeleton(halves[0][0], halves[0][1], 0.0, world_out=WA)
        face3d.pose_skeleton(halves[1][0], halves[1][1], 0.0, world_out=WB)
        if "pelvis" not in WA or "pelvis" not in WB:
            return None
        halves[1][1] = _lifted(halves[1][1], WA["pelvis"][1][2] - WB["pelvis"][1][2] + CARRY_LIFT, halves[1][0])
        dist = "shared"
    if key in KID_FLOORED and dist == "shared" and all(isinstance(a, int) for a, _ in specs):
        _floor_both(halves)
    objects = {}
    if key in face3d.PAIR_OBJECTS and all(isinstance(a, int) for a, _ in specs):   # (1.04, part D: the pillow, held as the game holds it)
        objects = planner.pair_objects(key, [name for _, name in specs],
                                       lambda n: face3d.read_anim(face3d.read_res(*files[n + "_anim"])) if n + "_anim" in files else None)
    out = face3d.pair_frames(halves[0][0], halves[0][1], halves[1][0], halves[1][1], dist, attach_to=attach_to or KID_ATTACH.get(key),
                             loop=any(face3d.clip_loops(name) for _, name in specs) if loop is None else loop, objects=objects)
    return dict(out, crib=crib[0], turned=crib[1]) if crib and out else out


def _crib_baby(planner, key, files, halves, k):
    """(1.05, Part 5, R5) The baby's half at a crib (CRIB_PARTS), as one animation the carrier's length, its root in
    the carrier's frame (the carrier standing at route_crib_0_n), and that route node's [x, y, z, turn] in the crib's
    frame, for the page to stand the carrier there, and how far the carrier has turned by the end (radians about the
    vertical, from the hips: the put and the lift-out end turned half round, to walk away); None if anything's
    missing."""
    import face3d as F
    (csk, carrier, _), (bsk, _, kb) = halves
    st = planner.object_stage("crib", CRIB_MODEL)
    pts = (st or {}).get("points") or {}
    route, slot = pts.get("route_crib_0_n"), pts.get("slot_crib_0")
    if not route or not slot or CRIB_HOLD not in csk:
        return None
    # (the slot's frame in the carrier's: turned by the slot's turn less the route's, about the vertical)
    a = slot[3] - route[3]
    c, s = math.cos(-route[3]), math.sin(-route[3])
    d = [slot[0] - route[0], slot[1] - route[1], slot[2] - route[2]]
    sq, sp = (0.0, 0.0, math.sin(a / 2), math.cos(a / 2)), [c * d[0] - s * d[1], s * d[0] + c * d[1], d[2]]
    T, at, parts = carrier["ticks"], 0.0, []
    for name, where in CRIB_PARTS[key]:
        loc = files.get(name + "_anim")
        an = F.read_anim(F.read_res(*loc)) if loc else None
        if not an or not an.get("ticks"):
            return None
        an = F.scaled_pair_anim(an, k, kb)
        if where == "hand":   # (hung from the carrier's belly point over the carrier's same stretch of time)
            if abs(min(T, at + an["ticks"]) - at - an["ticks"]) > 1000 / F.ANIM_FPS:   # (the carrier's stretch must be
                return None   # the part's own length, or the baby would lag or be left in the air; the game's fit exactly)
            an = _hung_baby(an, bsk, _cut_anim(carrier, at, min(T, at + an["ticks"])), csk, CRIB_HOLD)
        else:
            an = _root_framed(an, bsk, sq, sp)
        if an is None:
            return None
        parts.append((an, at))
        at += an["ticks"]
    W0, W1 = {}, {}
    F.pose_skeleton(csk, carrier, 0.0, world_out=W0)
    F.pose_skeleton(csk, carrier, T, world_out=W1)
    v = F._qrot(F._qmul(W1["pelvis"][0], F._qconj(W0["pelvis"][0])), [0.0, 1.0, 0.0]) if "pelvis" in W0 and "pelvis" in W1 else [0.0, 1.0, 0.0]
    turned = math.atan2(v[1], v[0]) - math.pi / 2
    turned = round((turned + math.pi) % (2 * math.pi) - math.pi, 3)
    return _joined_anim(parts, T, loop_last=len(parts) == 1), ([round(x, 4) for x in route], turned)


def _cut_anim(anim, t0, t1):
    """(1.05) The part of an animation from t0 to t1 ms, both ends kept, its keys sampled ANIM_FPS a second (and at
    t1), starting at 0: the carrier's stretch of time a baby's part is hung over."""
    import face3d as F
    n = max(1, int((t1 - t0) * F.ANIM_FPS / 1000))
    times = sorted({min(t1 - t0, i * 1000 / F.ANIM_FPS) for i in range(n + 1)} | {t1 - t0})

    def cut(keys):
        return [(t, F._key_at(keys, t0 + t)) for t in times] if keys else keys
    return dict(anim, ticks=t1 - t0, bones={b: {kind: [cut(x) for x in comps] for kind, comps in ch.items()} for b, ch in anim["bones"].items()},
                ik={n: cut(v) for n, v in (anim.get("ik") or {}).items()}, morphs={n: cut(v) for n, v in (anim.get("morphs") or {}).items()},
                reach={n: cut(v) for n, v in (anim.get("reach") or {}).items()})


def _root_framed(baby, bsk, fq, fp):
    """(1.05) A baby's half with its keyed root (turn and place) taken in a fixed frame (turn fq, place fp), written
    back as its root: the crib's slot in the carrier's frame, as the game keys the in-crib clips from the slot."""
    import face3d as F
    rt = baby["bones"].get("root_trans", {})
    base_q, base_t = bsk["root_trans"]["q"], list(bsk["root_trans"]["t"])
    orient = bsk["root_trans"].get("orient")
    T = baby["ticks"]
    n = max(2, int(round(T * F.ANIM_FPS / 1000)) + 1)
    pos, rot, last = [[], [], []], [[], [], []], None
    for t in (T * i / (n - 1) for i in range(n)):
        lq = F._euler_q(*(F._key_at(c, t) for c in rt["rot"])) if "rot" in rt else base_q
        if "rot" in rt and orient:
            lq = F._qmul(orient, lq)
        lt = [F._key_at(c, t) for c in rt["pos"]] if "pos" in rt else base_t
        q = F._qmul(fq, lq)
        p = [a + b for a, b in zip(F._qrot(fq, lt), fp)]
        e = list(F._q_euler(F._qmul(F._qconj(orient), q) if orient else q))
        if last:
            e = [v + 360.0 * round((w - v) / 360.0) for v, w in zip(e, last)]
        last = e
        for c in range(3):
            pos[c].append((t, p[c]))
            rot[c].append((t, e[c]))
    return dict(baby, bones={**baby["bones"], "root_trans": {**rt, "pos": pos, "rot": rot}})


def _joined_anim(parts, total, loop_last=False):
    """(1.05) Animations played one after another [(animation, its start in ms)] as one, total ms long, keyed ANIM_FPS
    a second: each moment from the part playing then (the last one cut at total, or going round if loop_last), a turn
    kept within half a turn of the moment before, so a join doesn't spin the long way round."""
    import face3d as F
    n = max(1, int(total * F.ANIM_FPS / 1000))
    times = sorted({min(total, i * 1000 / F.ANIM_FPS) for i in range(n + 1)} | {total})

    def part_at(t):
        i = max(j for j, (_, st) in enumerate(parts) if st <= t + 1e-6 or j == 0)
        an, st = parts[i]
        u = t - st
        if i == len(parts) - 1 and loop_last and an["ticks"]:
            u %= an["ticks"]
        return an, min(max(u, 0.0), an["ticks"])

    def joined(get, turn=False, missing=None):
        out, last = [], None
        for t in times:
            an, u = part_at(t)
            keys = get(an)
            if not keys and missing is not None:   # (a weight a part doesn't key: what face3d takes it as there)
                v = missing(an)
                out.append((t, v))
                last = v
                continue
            if not keys:   # (a bone a part doesn't key holds where the part before left it, or the next one starts)
                i = next(j for j, (a, _) in enumerate(parts) if a is an)
                before = [a for a, _ in parts[:i] if get(a)]
                after = [a for a, _ in parts[i + 1:] if get(a)]
                if before:
                    keys, u = get(before[-1]), before[-1]["ticks"]
                elif after:
                    keys, u = get(after[0]), 0.0
            if not keys:
                return keys
            v = F._key_at(keys, u)
            if turn and last is not None:
                v += 360.0 * round((last - v) / 360.0)
            last = v
            out.append((t, v))
        return out
    first = parts[0][0]
    names = list(dict.fromkeys(b for an, _ in parts for b in an["bones"]))
    bones = {}
    for b in names:
        kinds = list(dict.fromkeys(kd for an, _ in parts for kd in an["bones"].get(b, {})))
        bones[b] = {kd: [joined(lambda an, b=b, kd=kd, c=c: (an["bones"].get(b, {}).get(kd) or [[], [], []])[c] if len((an["bones"].get(b, {}).get(kd) or [])) > c else [], turn=kd == "rot")
                         for c in range(max(len(an["bones"].get(b, {}).get(kd) or []) for an, _ in parts))] for kd in kinds}
    def joined_map(field, missing=None, more=()):
        keys = list(dict.fromkeys([m for an, _ in parts for m in (an.get(field) or {})] + list(more)))
        return {m: joined(lambda an, m=m: (an.get(field) or {}).get(m), missing=missing and (lambda an, m=m: missing(an, m))) for m in keys}
    # A hand target's weight a part doesn't key is what face3d.hand_weights takes it as: held (1) where the part keys
    # the target's place, not held (0) where it doesn't (its place is carried over from a neighbouring part, so it
    # mustn't count as held). A target some part doesn't key gets its weight written out for that reason. The plain
    # reach weight a part doesn't key is 1, the arm reaching as far as its targets say (_hand_aim's no cap).
    # (1.06 review: only a first target, _handcontrol0, counts as held without a weight, as hand_weights has it)
    held = lambda an, m: 1.0 if m[:-2].endswith("_handcontrol0") and "pos" in an["bones"].get(m[:-2], {}) else 0.0   # noqa: E731
    targets = {b for an, _ in parts for b in an["bones"] if re.fullmatch(r"[lr]_handcontrol\d", b)}
    patchy = [b + "_a" for b in sorted(targets) if any("pos" not in an["bones"].get(b, {}) for an, _ in parts)]
    # (The reach chains are the first part's, as the parts' own are today: the tosses' start names every target the
    # loops do, plus its free ones.)
    return dict(first, ticks=total, bones=bones, ik=joined_map("ik", held, patchy), morphs=joined_map("morphs"),
                reach=joined_map("reach", lambda an, m: 1.0))


def pair_prop(planner, key, age, sex, who):
    """(1.04, part D; owner, 11 Dec: draw it) The thing a Sim holds in a two-Sim clip (face3d.PAIR_OBJECTS: the
    pillow in a pillow fight), for one half: {"pieces": [{"parts", "more", "bone"}], "label"}, its meshes posed by its
    own clip's first moment and placed in the hand bone's space (as USE_PROPS' pieces are), so the page ties it to
    that bone; None if there's none or it can't be had. who: "a" or "b", the half. Children (age 1) hold it in the
    children's pillow fight (KID_PAIRS), teens and older in the adults' (face3d.PAIRS)."""
    import face3d
    if key not in face3d.PAIR_OBJECTS or who not in ("a", "b") or sex not in ("f", "m"):
        return None
    grip, model = face3d.PAIR_OBJECTS[key]
    col = 0 if who == "a" else 1
    if age == 1:
        entry = next((p for p in KID_PAIRS if p[0] == key and p[2] == "c2c"), None)
        name = entry and entry[4 + col]
    elif age in (2, 3, 4):
        entry = next((p for p in face3d.PAIRS if p[0] == key), None)
        name = entry and face3d.PAIR_SEXED.get(entry[3 + col], {}).get(sex, entry[3 + col])
    else:
        return None
    sk = planner._body_res(face3d.SKELETONS.get(age, ""), face3d.read_skeleton)
    d = planner._obj_res("cres", model + "_cres")
    if not name or not sk or not d:
        return None
    if age == 1:
        with _USE_LOCK:
            files = _anim_index(planner, re.compile("|".join(re.escape(n) for n in _pair_names())), "_kid_pair_files", "kidpairs.json", KID_PAIRS_FORMAT)
        loc = files.get(face3d.held_clip(name) + "_anim")
        oan = face3d.read_anim(face3d.read_res(*loc)) if loc else None
    else:
        oan = planner._body_res(face3d.held_clip(name) + "_anim", face3d.read_anim)
    if not oan:
        return None
    try:
        osk = object_skeleton(d)
    except ValueError:
        return None
    S = {}
    face3d.pose_skeleton(sk, {"ticks": 0, "bones": {}, "ik": {}}, 0.0, world_out=S)
    if grip not in S or "r_hand" not in S:
        return None
    W = {}
    face3d.pose_skeleton(osk, oan, 0.0, world_out=W)
    gq, gt = S[grip]
    W = {n: (face3d._qmul(gq, q), [a + b for a, b in zip(face3d._qrot(gq, t), gt)]) for n, (q, t) in W.items()}
    got = _posed_prop(planner, model, osk, W, S["r_hand"])
    return got and {"pieces": [dict(got, bone="r_hand")], "label": "Pillow"}


def pair_prop_route(h, qs):
    """/api/studio/pairprop.json?pair=<key>&who=<a|b>&age=<face3d age>&sex=<f|m>: pair_prop."""
    try:
        age = int(qs.get("age", [""])[0])
    except ValueError:
        return h._send(400, {"error": "bad request"})
    key, who, sex = (qs.get(n, [""])[0] for n in ("pair", "who", "sex"))
    import face3d
    if key not in face3d.PAIR_OBJECTS or who not in ("a", "b") or sex not in ("f", "m") or age not in (1, 2, 3, 4):
        return h._send(400, {"error": "bad request"})
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        got = pair_prop(planner, key, age, sex, who)
    except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
        log.info("Studio: the pillow couldn't be drawn", exc_info=True)
        got = None
    return h._send(200, got or {"error": "The tracker couldn't read that from the game."})


def pet_pair(planner, key, age_a, sex_a, letter):
    """(0.37) A PET_PAIRS animation for a teen or older (face3d age 2 to 4) and a pet (its letter), kept as kid_pair's are."""
    entry = next((p for p in PET_PAIRS if p[0] == key and letter in p[2]), None)
    if not entry or age_a not in (2, 3, 4):
        return None
    cache = _cache(planner).setdefault("_kid_pairs", {})
    ck = ("pet", key, age_a, sex_a, letter)
    with _KID_LOCK:
        if ck in cache:
            cache[ck] = cache.pop(ck)
            return cache[ck]
        got = _pair_of(planner, key, [(age_a, _pet_names(entry, letter, 0)), (letter, _pet_names(entry, letter, 1))], entry[3], PET_TOUCH.get(key),
                       loop=False if key in PET_SEQUENCES else None)
        while len(cache) >= 12:
            cache.pop(next(iter(cache)))
        cache[ck] = got
        return got


PALM_FLOOR = 0.25   # (0.97: a pet's half whose root stays under this height is made on the floor, to be carried)


def _hung_baby(baby, bsk, carrier, csk, bone):
    """(1.04, part D, R5) A baby's half hung from a bone of the carrier, as the game's containment slots hang it: the
    baby's keyed root (its turn and place) is taken in that bone's frame as the carrier moves, frame by frame, and
    written back as the baby's root in the room. None if the carrier has no such bone."""
    import face3d as F
    if bone not in csk:
        return None
    rt = baby["bones"].get("root_trans", {})
    base_q, base_t = bsk["root_trans"]["q"], list(bsk["root_trans"]["t"])
    T = carrier["ticks"]
    n = max(2, int(round(T * F.ANIM_FPS / 1000)) + 1)
    ticks = [T * i / (n - 1) for i in range(n)]
    tb = baby["ticks"] or T
    pos, rot, last = [[], [], []], [[], [], []], None
    for t in ticks:
        W = {}
        F.pose_skeleton(csk, carrier, t, world_out=W)
        bq, bt = W[bone]
        u = t * tb / T if T else 0.0   # (the baby's half follows the carrier's clock, as pair_frames stretches it)
        lq = F._euler_q(*(F._key_at(c, u) for c in rt["rot"])) if "rot" in rt else base_q
        if "rot" in rt and bsk["root_trans"].get("orient"):
            lq = F._qmul(bsk["root_trans"]["orient"], lq)
        lt = [F._key_at(c, u) for c in rt["pos"]] if "pos" in rt else base_t
        q = F._qmul(bq, lq)
        p = [a + b for a, b in zip(F._qrot(bq, lt), bt)]
        orient = bsk["root_trans"].get("orient")   # (pose_skeleton puts the joint's orientation before keyed turns)
        e = list(F._q_euler(F._qmul(F._qconj(orient), q) if orient else q))
        if last:   # (each angle kept within half a turn of the last, so the keys between turn the short way)
            e = [v + 360.0 * round((w - v) / 360.0) for v, w in zip(e, last)]
        last = e
        for c in range(3):
            pos[c].append((u, p[c]))
            rot[c].append((u, e[c]))
    return dict(baby, bones={**baby["bones"], "root_trans": {**rt, "pos": pos, "rot": rot}})


def _held_pet(pet, psk, carrier, csk, side="l"):
    """(0.97) A pet's half carried in the Sim's palm, as the game holds a puppy or kitten: neither half says where the
    pet goes (the game hangs it from a point on the Sim), and the pet's own half stays on the floor even while the
    Sim lifts it overhead. Measured on the game's clips: of the carrier's hand, its grip, and the left hand's first
    target with and without its turn, only the target with its turn (the hand's own frame, as pose_skeleton turns
    the hand) keeps the other hand on the pet's rump within an arm's reach in every clip (0.13-0.49 m from the
    shoulder; 0.61-0.64 m in the toss, past reach, by its place alone). The pet's root is keyed frame by frame in
    that frame. A half made lifted already (the cat's hug and toss) is left as it is."""
    import face3d as F
    rt = pet["bones"].get("root_trans", {})
    base_q, base_t = psk["root_trans"]["q"], list(psk["root_trans"]["t"])
    T = min(pet["ticks"], carrier["ticks"]) or pet["ticks"]   # (a carrier's still pose holds through the pet's loop)
    n = max(2, int(round(T * F.ANIM_FPS / 1000)) + 1)
    ticks = [T * i / (n - 1) for i in range(n)]
    at = lambda t: [F._key_at(k, t) for k in rt["pos"]] if "pos" in rt else base_t   # noqa: E731
    if max(at(t)[2] for t in ticks) >= PALM_FLOOR:
        return pet
    goal, turn = carrier["bones"].get(side + "_handcontrol0", {}), carrier["bones"].get(side + "_handcontrol0rot", {})
    if "pos" not in goal:
        return pet
    first = next(iter(((carrier.get("chains") or {}).get(side + "_hand") or {}).get("targets", [])), {})
    on = (first.get("bone") or F._crc_lookup(first.get("bone_h"))) if first.get("type") == 1 else None   # (1.05: held against the Sim's own bone, the animal
    # officer's carry: the target is keyed in that bone's frame, which moves with the Sim)

    def node(ch, name, t, rest):
        if "rot" in ch:
            q = F._euler_q(*(F._key_at(k, t) for k in ch["rot"]))
            return F._qmul(csk[name]["orient"], q) if name in csk and csk[name].get("orient") else q
        return csk[name]["q"] if name in csk else rest
    pos, rot, last = [[], [], []], [[], [], []], None
    for t in ticks:
        pq = F._qmul(node(goal, side + "_handcontrol0", t, (0.0, 0.0, 0.0, 1.0)), node(turn, side + "_handcontrol0rot", t, F._HAND_ROT))
        pt = [F._key_at(k, t) for k in goal["pos"]]
        if on:
            W = {}
            F.pose_skeleton(csk, carrier, t, world_out=W)
            if on not in W:
                return pet
            bq, bt = W[on]
            pq, pt = F._qmul(bq, pq), [a + b for a, b in zip(F._qrot(bq, pt), bt)]
        q = F._qmul(pq, base_q)
        p = [a + b for a, b in zip(F._qrot(pq, at(t)), pt)]
        e = list(F._q_euler(q))
        if last:   # (each angle kept within half a turn of the last, so the keys between turn the short way)
            e = [v + 360.0 * round((w - v) / 360.0) for v, w in zip(e, last)]
        last = e
        for c in range(3):
            pos[c].append((t, p[c]))
            rot[c].append((t, e[c]))
    return dict(pet, bones={**pet["bones"], "root_trans": {**rt, "pos": pos, "rot": rot}})


def _shifted(anim, dx, dy, dz, sk):
    """(0.41) An animation moved by (dx, dy, dz): its root and its targets made where the Sim stands (feet, poles,
    first hand targets), as _lifted raises one."""
    import face3d
    rest = list((sk.get("root_trans") or {}).get("t") or [0.0, 0.0, 0.0])
    d = (dx, dy, dz)
    bones = {}
    for name, ch in anim["bones"].items():
        ch = dict(ch)
        if "pos" in ch and len(ch["pos"]) == 3 and (name == "root_trans" or re.search(r"ikctr|ikpole|handcontrol0$", name)):
            ch["pos"] = [face3d.keys_mapped(ch["pos"][c], add=d[c]) or [(0, (rest[c] if name == "root_trans" else 0.0) + d[c])] for c in range(3)]
        bones[name] = ch
    if "pos" not in bones.get("root_trans", {}):
        bones["root_trans"] = dict(bones.get("root_trans", {}), pos=[[(0, rest[c] + d[c])] for c in range(3)])
    return dict(anim, bones=bones)


TRUNK_DEPTH = 0.1   # (0.41: the hips', back's and head's joints this far above the floor, as they sit inside the body)
FLOOR_HOLD = 5   # (frames either way the lift is held for, so it doesn't bob)


def _floor_both(halves, fps=None):
    """(0.41) Both halves raised together, frame by frame, by however far the lowest bone of either is below the floor
    (their root's height keyed at every frame), so a fight made partly under the floor plays on it."""
    import face3d
    fps = fps or face3d.ANIM_FPS
    ticks = [f * 1000 / fps for f in range(max(1, int(round(min(h[1]["ticks"] for h in halves) * fps / 1000))))]
    # (the body's own joints, not its helper bones, and not the hands or forearms: a hand held on the other Sim is drawn
    # there by pair_frames, not where it's posed here. The legs no lower than a standing toe; the hips, back and head
    # TRUNK_DEPTH above the floor, as those joints sit inside the body)
    legs = ("l_toe", "r_toe", "l_foot", "r_foot", "l_calf", "r_calf", "l_thigh", "r_thigh")
    trunk = ("pelvis", "spine0", "spine1", "spine2", "neck", "head")
    rest = min(p[2] for sk, _, _ in halves for n, (q, p) in face3d._skeleton_world(sk, {m: (b["q"], b["t"]) for m, b in sk.items()}).items() if n in legs)
    ups = []
    for t in ticks:
        need = 0.0
        for sk, an, _ in halves:
            W = {}
            face3d.pose_skeleton(sk, an, t, world_out=W)
            need = max([need] + [rest - p[2] for n, (q, p) in W.items() if n in legs] + [TRUNK_DEPTH - p[2] for n, (q, p) in W.items() if n in trunk])
        ups.append(need)
    # (smoothed round the loop, the most needed within FLOOR_HOLD frames either way, so no one bobs up and down with
    # each dip of a foot and the loop starts again where it ended)
    n = len(ups)
    ups = [max(ups[(f + d) % n] for d in range(-FLOOR_HOLD, FLOOR_HOLD + 1)) for f in range(n)]
    if not any(u > 1e-3 for u in ups):
        return
    for h in halves:
        sk, an, _ = h
        rest = list((sk.get("root_trans") or {}).get("t") or [0.0, 0.0, 0.0])
        ch = dict(an["bones"].get("root_trans", {}))
        pos = ch.get("pos") if isinstance(ch.get("pos"), list) and len(ch.get("pos")) == 3 else [[(0, rest[0])], [(0, rest[1])], [(0, rest[2])]]
        z = [(t, (face3d._key_at(pos[2], t) if pos[2] else rest[2]) + u) for t, u in zip(ticks, ups)]
        bones = dict(an["bones"])
        bones["root_trans"] = dict(ch, pos=[pos[0] or [(0, rest[0])], pos[1] or [(0, rest[1])], z])
        for name, c in an["bones"].items():   # (its feet's targets with it, or the legs would stay down)
            if name != "root_trans" and "pos" in c and len(c["pos"]) == 3 and re.search(r"ikctr|ikpole|handcontrol0$", name):
                bones[name] = dict(c, pos=[c["pos"][0], c["pos"][1], [(t, face3d._key_at(c["pos"][2], t) + u if c["pos"][2] else u) for t, u in zip(ticks, ups)]])
        h[1] = dict(an, bones=bones)


def _lifted(anim, up, sk):
    """(0.37) An animation raised by up metres: its root, its foot and hand pole targets and its first hand targets
    (made where the Sim stands), not its second targets (on the other Sim). A root or height the animation doesn't
    key is given one: the skeleton's resting place, raised."""
    import face3d
    rest = list((sk.get("root_trans") or {}).get("t") or [0.0, 0.0, 0.0])
    bones = {}
    for name, ch in anim["bones"].items():
        ch = dict(ch)
        if "pos" in ch and len(ch["pos"]) == 3 and (name == "root_trans" or re.search(r"ikctr|ikpole|handcontrol0$", name)):
            ch["pos"] = [ch["pos"][0], ch["pos"][1], face3d.keys_mapped(ch["pos"][2], add=up) or [(0, (rest[2] if name == "root_trans" else 0.0) + up)]]
        bones[name] = ch
    if "pos" not in bones.get("root_trans", {}):
        bones["root_trans"] = dict(bones.get("root_trans", {}), pos=[[(0, rest[0])], [(0, rest[1])], [(0, rest[2] + up)]])
    return dict(anim, bones=bones)


def kid_pair_route(h, qs):
    """/api/studio/kidpair.json?pair=<key>&aa=<age>&sa=<f|m>&ab=<age>&sb=<f|m> (ages as face3d's, 0 toddler to 4
    elder): only ages and sexes count, so a possible child from Babies plays as a neighbourhood child does."""
    planner = h._get_planner()
    pet = qs.get("pet", [""])[0]
    if pet:   # (0.37: ...&pet=<letter> in place of ab and sb: a teen or older with a pet)
        try:
            age = int(qs.get("aa", [""])[0])
        except ValueError:
            return h._send(400, {"error": "bad request"})
        key = qs.get("pair", [""])[0]
        if pet not in PET_LETTERS or len(pet) != 1 or qs.get("sa", [""])[0] not in ("f", "m") or age not in (2, 3, 4) or not any(p[0] == key and pet in p[2] for p in PET_PAIRS):
            return h._send(400, {"error": "bad request"})
        if not h._planner_ready(planner):
            return h._send(200, {"error": "The game's 3D files aren't read yet."})
        try:
            got = pet_pair(planner, key, age, qs["sa"][0], pet)
        except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
            got = None
        return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})
    try:
        ages = [int(qs.get(n, [""])[0]) for n in ("aa", "ab")]
    except ValueError:
        return h._send(400, {"error": "bad request"})
    sexes = [qs.get(n, [""])[0] for n in ("sa", "sb")]
    key = qs.get("pair", [""])[0]
    if not all(s in ("f", "m") for s in sexes) or not kid_kind(*ages) or not any(p[0] == key and p[2] == kid_kind(*ages) for p in KID_PAIRS):
        return h._send(400, {"error": "bad request"})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        got = kid_pair(planner, key, ages[0], sexes[0], ages[1], sexes[1])
    except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
        got = None
    return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})


def move_anim(planner, age, sex, key, tick=None):
    """The Sim's own skeleton playing one of moves_for's animations: {"anim": face3d.anim_frames, "ticks"} or, with
    tick (milliseconds), {"studio": the skeleton at that moment (face3d.studio_json)}; None if it can't be had."""
    import face3d
    skn = face3d.SKELETONS.get(age)
    sk = planner._body_res(skn, face3d.read_skeleton) if skn and age != 5 else None
    if key.startswith("cc:"):
        files = _cc_anims(planner)
    else:
        with _USE_LOCK:
            files = _move_files(planner)
    for name in (_cc_names(key, age, sex) if key.startswith("cc:") else face3d.anim_names([key], age, sex)) if sk else []:
        loc = files.get(name)
        if not loc:
            continue
        try:
            an = face3d.read_anim(face3d.read_res(*loc))
            k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            if not k:
                continue
            an = face3d.scaled_anim(an, k)
            if tick is None:
                return {"anim": face3d.anim_frames(sk, an, loop=face3d.clip_loops(name)), "ticks": an["ticks"]}
            local = {}
            face3d.pose_skeleton(sk, an, max(0.0, min(float(an["ticks"]), tick)), None, local)
            return {"studio": face3d.studio_json(sk, local)}
        except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, struct.error):
            continue
    return None


# (0.91) The game's own dances as a library for "Move like a Sims 2 animation": a copied dance's moves are matched to
# the nearest stretch of one of these and blended towards it (scene.js gameMoves). Only the upper body's turns: the
# legs and hips stay as copied, so planted feet stay put.
DANCE_BONES = ("spine0", "spine1", "spine2", "neck", "head", "l_clavicle", "r_clavicle", "l_upperarm", "r_upperarm",
               "l_forearm", "r_forearm", "l_hand", "r_hand")
DANCE_FPS = 15   # (scene.js MOTION_FPS: a copied movement's frames a second)
# (0.95) the partner dances' moves, each Sim's half (sima/simb): couples rave's moves at each level (a2a-couplesdance-
# rave-beg-sima-posaheadbob; 1.00, before only the slow and close dances were found), and the slow and close dances'
# loops; not the joining, accepting, turning, stepping or ending clips
PAIR_DANCES = re.compile(r"a2a-(?:couplesdance-rave-(?:beg|med|dif)-sim[ab]-(?!.*(?:join|start|accept|reject))[a-z0-9-]+"
                         r"|(?:slowdance|closedance)-sim[ab]-loop\d+)", re.I)
_PAIR_NAME = re.compile(r"a2a-(couplesdance-rave-(?:beg|med|dif)|slowdance|closedance)-sim([ab])-(.+)")


def dance_library(planner, age, sex):
    """Every dance in the Dances menu (moves_for) this age and sex has, as the Sim's own skeleton plays it: {"fps",
    "bones": DANCE_BONES, "clips": [{"key", "group", "label", "frames", "q": base64 float32, per frame per bone
    (qx, qy, qz, qw) relative to its parent, as a copied movement's}]}. Worked out once per age and sex, kept with
    the planner."""
    import face3d
    cache = _cache(planner).setdefault("_dances", {})
    if (age, sex) in cache:
        return cache[(age, sex)]
    skn = face3d.SKELETONS.get(age)
    sk = planner._body_res(skn, face3d.read_skeleton) if skn and age != 5 else None
    clips = []
    if sk and all(b in sk for b in DANCE_BONES):
        with _USE_LOCK:
            files = dict(_move_files(planner))
            # (0.95) one half of each of the game's partner dances too (couples rave, slow dance, close dance: Base and
            # Nightlife), so a dancer holding a partner has moves to match; teens and elders take the adults' (scaled)
            pairs = _anim_index(planner, PAIR_DANCES, "_pairdances", "pairdances.json", 1) if age in (2, 3, 4) else {}
        files.update(pairs)
        wanted = [(key, group, label) for key, menu, group, label in moves_for(planner, age, sex) if menu == "dances" and not key.startswith("cc:")]
        for n in sorted(pairs):
            m = _PAIR_NAME.fullmatch(n[:-5].lower())
            if m:
                kind = {"slowdance": "Slow dance", "closedance": "Close dance"}.get(m.group(1)) or "Couples rave, " + {"beg": "easy", "med": "medium", "dif": "hard"}[m.group(1)[-3:]]
                wanted.append((n[:-5], "Partner dances", "%s: %s (%s)" % (kind, _move_label(re.sub(r"^pos[abc]", "", m.group(3)), "Partner dances").lower(), m.group(2).upper())))
        for key, group, label in wanted:
            for name in ([key + "_anim"] if key.startswith("a2a-") else face3d.anim_names([key], age, sex)):
                loc = files.get(name)
                if not loc:
                    continue
                try:
                    an = face3d.read_anim(face3d.read_res(*loc))
                    k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
                    if not k:
                        continue
                    an = face3d.scaled_anim(an, k)
                    n = max(2, int(round(an["ticks"] * DANCE_FPS / 1000)))
                    data = []
                    for f in range(n):
                        local = {}
                        face3d.pose_skeleton(sk, an, f * 1000 / DANCE_FPS, None, local)
                        for b in DANCE_BONES:
                            data += list(local[b][0])
                    clips.append({"key": key, "group": group, "label": label, "frames": n, "q": face3d._b64("f", data)})
                    break
                except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, struct.error):
                    continue
    out = {"fps": DANCE_FPS, "bones": list(DANCE_BONES), "clips": clips}
    if clips:   # (1.05: an empty library, from files that couldn't be read just then, isn't kept, so it's tried again)
        cache[(age, sex)] = out
    return out


# (Plan A) "Dance as the game does": every clip the game's own dance choosers play (the research's R14 and list D,
# TS2Anthropometry dance_chooser.json), for the page's chooser (studio/web/gamedance.js), which decides what plays
# next. One Sim's clips: solo rave (moves, pose changes, shy loops, the turn and step specials), goofy, slap, the
# fire dance, poplocking's performer, streaking's hula and the hobby practice poses; teens and elders take the adults'
# (scaled), as the game does. Partner dances (both halves at once, game_dance_pair): couples rave (its join and its
# moves), Nightlife's slow and close dance and Apartment Life's (the same clips, with the dip kiss). The patterns are
# families, not the chooser's lists: which clips it picks (and the ones it never does) is gamedance.js's.
GAME_DANCES_FORMAT = 1
_GD_SOLO = (r"(?:solodance-(?:rave|goofy)-[a-z0-9-]+|dance-(?:shy-loop[a-z]+|hula)|slapdance-[a-z0-9-]+|firedance-[a-z0-9-]+"
            r"|signatureidle-hobby-dance-practiceposes-[a-z0-9]+)")
GAME_DANCE_SOLO = re.compile(r"a-%s|a2a-poplocking-dancer-[a-z0-9-]+|a2a-couplesdance-rave-(?:med|join)-sim[ab]-[a-z0-9-]+" % _GD_SOLO)   # (the last: four of streaking's six, one Sim's half danced alone)
GAME_DANCE_PAIR = re.compile(r"a2a-(?:couplesdance-rave-(?:beg|med|dif|join)-sim[ab]-[a-z0-9-]+|slowdance-(?:sim[ab]-[a-z0-9]+|dipkiss-loop-dipp(?:er|ee))"
                             r"|closedance-sims?[ab]-[a-z0-9]+|slowdance-transtoclosedance-sim[ab]|closedance-transtoslowdance-sim[ab])")
# (where the second Sim stands for each partner dance: each half was made at its own spot facing forward (both start
# at the middle of their own space), so the second faces the first the game's social distance away (face3d's
# SOCIAL_DISTANCE, 0.7 tiles), as the social that starts them routes them; the slow dance's start then brings them
# together. Checked on the clips: the slow dance's turn ends exactly where the next loop starts in a frame turned a
# quarter round about the middle of that gap, for both halves at once (STAGE_LEDGER, plan A))
GAME_DANCE_DIST = {"couplesdance": 0.7, "slowdance": 0.7, "closedance": 0.7}


def _game_dance_files(planner):
    rx = re.compile(r"[pctae]-%s|%s" % (_GD_SOLO, GAME_DANCE_PAIR.pattern.replace("a2a-(?:", "a2a-(?:poplocking-dancer-[a-z0-9-]+|", 1)))
    with _USE_LOCK:
        return _anim_index(planner, rx, "_game_dances", "gamedances.json", GAME_DANCES_FORMAT)


def _mirrored_frames(sk, fr):
    """face3d.anim_frames' frames mirrored across the Sim's middle (x is to their right), left and right swapped: each
    bone's turn from its resting turn, in the Sim's space, reflected (y and z change sign) onto the other side's
    bone, its place mirrored. A special's turn to the left is the turn to the right played so (the game's mirror
    flag on Animate Sim, R14)."""
    import face3d
    name_of = {b["bone"]: n for n, b in sk.items() if b["bone"] is not None}
    rest = face3d._skeleton_world(sk, {n: (b["q"], b["t"]) for n, b in sk.items()})
    nums = fr["bones"]
    at = {n: k for k, n in enumerate(nums)}
    swap = lambda n: ("r_" + n[2:]) if n.startswith("l_") else ("l_" + n[2:]) if n.startswith("r_") else n
    other = [at.get(sk.get(swap(name_of[n]), {}).get("bone"), k) for k, n in enumerate(nums)]
    d = list(struct.unpack("<%df" % (len(nums) * 7 * fr["frames"]), base64.b64decode(fr["data"])))
    out = d[:]
    nb = len(nums)
    for f in range(fr["frames"]):
        for k, n in enumerate(nums):
            o, j = 7 * (f * nb + k), other[k]
            q = d[o:o + 4]
            r0 = rest[name_of[n]][0]
            c = face3d._qmul(q, (-r0[0], -r0[1], -r0[2], r0[3]))
            q2 = face3d._qmul((c[0], -c[1], -c[2], c[3]), rest[name_of[nums[j]]][0])
            p = 7 * (f * nb + j)
            out[p:p + 7] = list(q2) + [-d[o + 4], d[o + 5], d[o + 6]]
    m = fr.get("morph")
    if m:
        m = dict(m, names=[swap(x) for x in m["names"]])
    return dict(fr, data=face3d._b64("f", out), morph=m)


def game_dance_anim(planner, age, sex, name, mirror=False):
    """One clip a dance chooser plays (GAME_DANCE_SOLO), on this age and sex's own skeleton: {"anim":
    face3d.anim_frames, played once (the chooser picks the next as it ends), "ticks"}, or None. mirror: played
    mirrored (_mirrored_frames)."""
    import face3d
    if age not in (2, 3, 4) or not GAME_DANCE_SOLO.fullmatch(name):
        return None
    skn = face3d.SKELETONS.get(age)
    sk = planner._body_res(skn, face3d.read_skeleton) if skn else None
    files = _game_dance_files(planner)
    for n in ([name + "_anim"] if name.startswith("a2a-") else face3d.anim_names(["{a}" + name[1:]], age, sex)) if sk else []:
        loc = files.get(n)
        if not loc:
            continue
        try:
            an = face3d.read_anim(face3d.read_res(*loc))
            k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            if not k:
                continue
            an = face3d.scaled_anim(an, k)
            fr = face3d.anim_frames(sk, an, loop=False)
            return {"anim": _mirrored_frames(sk, fr) if mirror else fr, "ticks": an["ticks"]}
        except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, struct.error):
            continue
    return None


def game_dance_pair(planner, age_a, sex_a, age_b, sex_b, na, nb):
    """Both halves of one partner-dance clip (GAME_DANCE_PAIR), worked out together as the adults' interactions are
    (one size for both, the second half locked to the first's length): {"a", "b"} as face3d.pair_frames gives them,
    played once, or None. Teens and older; kept as kid_pair's are."""
    if not (age_a in (2, 3, 4) and age_b in (2, 3, 4) and GAME_DANCE_PAIR.fullmatch(na) and GAME_DANCE_PAIR.fullmatch(nb)):
        return None
    family = na.split("-")[1]
    cache = _cache(planner).setdefault("_game_dance_pairs", {})
    ck = (na, nb, age_a, sex_a, age_b, sex_b)
    with _KID_LOCK:
        if ck in cache:
            cache[ck] = cache.pop(ck)
            return cache[ck]
        got = _pair_of(planner, "", [(age_a, na), (age_b, nb)], GAME_DANCE_DIST.get(family, "shared"), files=_game_dance_files(planner), loop=False)
        while len(cache) >= 24:
            cache.pop(next(iter(cache)))
        cache[ck] = got
        return got


def game_dance_pair_route(h, qs):
    """/api/studio/gamedancepair.json?a=<clip>&b=<clip>&aa=<age>&sa=<f|m>&ab=<age>&sb=<f|m> (ages as face3d's: 2 teen
    to 4 elder): a partner dance's two halves (game_dance_pair). Only ages and sexes count, so photo Sims dance too."""
    planner = h._get_planner()
    try:
        ages = [int(qs.get(n, [""])[0]) for n in ("aa", "ab")]
    except ValueError:
        return h._send(400, {"error": "bad request"})
    sexes, names = [qs.get(n, [""])[0] for n in ("sa", "sb")], [qs.get(n, [""])[0] for n in ("a", "b")]
    if not all(s in ("f", "m") for s in sexes) or not all(a in (2, 3, 4) for a in ages) or not all(GAME_DANCE_PAIR.fullmatch(n) for n in names):
        return h._send(400, {"error": "bad request"})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        got = game_dance_pair(planner, ages[0], sexes[0], ages[1], sexes[1], *names)
    except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
        got = None
    return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})


# ---------------------------------------------------------------- any life stage (G5)
# A Sim drawn at another life stage than their own: the game keeps every Sim's face shapes for every age (in their
# character file, read by face3d.Planner._shape) and the face textures saved for each age. face3d.Planner.sim_face
# draws the age asked for; other_age=True (added for the Studio, off everywhere else) gives them the game's clothes
# and hair for that age when they had none saved for it, instead of their current ones. Toddler up (no babies).
AGES = {"Toddler": 0, "Child": 1, "Teen": 2, "Adult": 3, "Elder": 4}


def sim_at_age(h, hood_key, guid, qs):
    """The tracker's /api/face3d/<hood>/<guid>.json for the photo studio (studio=1, whole body), at the age asked for.
    Everything but the age is checked as the tracker's own route checks it."""
    import face3d
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    hood = h._hood(hood_key)
    if not hood:
        return h._send(404, {"error": "no such neighbourhood"})
    age = AGES.get(qs.get("age", [""])[0])
    outfit = qs.get("outfit", ["everyday"])[0] or "everyday"
    stance = qs.get("stance", [""])[0]
    try:
        oseed = int(qs.get("oseed", ["0"])[0] or 0) % 2_000_000_000
    except ValueError:
        return h._send(400, {"error": "bad request"})
    if age is None or outfit not in face3d.OUTFIT_CATS or stance not in [""] + face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS:
        return h._send(400, {"error": "bad request"})
    sim = next((x for x in (h.store.hood(hood) or {}).get("sims", []) if x["guid"] == guid), None)
    if not sim:
        return h._send(404, {"error": "That Sim isn't in this neighbourhood any more."})
    if sim.get("species"):
        return h._send(200, {"error": "Pets can't be shown at another age."})
    hood_dir = h.watcher.hood_path(hood)
    f = face3d.character_file(hood_dir, guid) if hood_dir else None
    if not f:
        return h._send(200, {"error": "The game hasn't saved a 3D face for this Sim yet."})
    own = AGES.get("Adult" if sim.get("age") == "Young Adult" else sim.get("age"))
    try:
        wear, whair = _wear_args(qs)
    except Bad:
        return h._send(400, {"error": "bad request"})
    try:
        out = planner.sim_face(f, dict(sim.get("genes") or {}, body=face3d.body_flags(sim)), outfit, oseed, "", whole=True, stance=stance, studio=True,
                               age=None if age == own and age in (3, 4) else age, other_age=age != own)
        if wear or whair:
            sex = {"Female": "f", "Male": "m"}.get(sim.get("gender"), "f")
            m = re.search(r"face-s(\d)", ((out.get("face") or {}).get("tex") or [""])[0] or "")
            tone = int(m.group(1)) if m else face3d.SKIN_NUM.get(((sim.get("genes") or {}).get("skin") or ["Medium"])[0], 2)
            out = wear_on(planner, discovery.user_dir_of(hood_dir), out, age, sex, stance, wear, whair,
                          tone=tone, skin_guid=face3d.character_info(f).get("skin_guid", ""), shape=face3d.body_shape(face3d.body_flags(sim)) if age == own else None)
    except Bad as e:
        return h._send(200, {"error": "Couldn't put that on them: %s. Try another." % e})
    except ValueError as e:
        return h._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't draw this Sim at that age: part of their saved face couldn't be read."})
    except Exception:  # noqa: BLE001 - one odd save or pack file shouldn't break the Studio
        return h._send(200, {"error": "Couldn't draw this Sim at that age: part of their saved face couldn't be read."})
    return h._send(200, out)


def _sim_in(h, hood_key, guid):
    """(hood, its folder, the Sim) for a Sim of any neighbourhood, or None."""
    import server   # (the key already decoded from the query: checked as the tracker's _hood does, without decoding again)
    hood = hood_key if isinstance(hood_key, str) and server.HOOD_KEY_RE.fullmatch(hood_key) and h.store.stamp(hood_key) is not None else None
    if not hood or not re.fullmatch(r"[0-9a-f]{8}", guid or ""):
        return None
    sim = next((x for x in (h.store.hood(hood) or {}).get("sims", []) if x["guid"] == guid), None)
    return (hood, h.watcher.hood_path(hood), sim) if sim else None


def kids_across(h, ga, gb, qs):
    """(0.22) /api/studio/kids/<a>/<b>.json?ha=<hood>&hb=<hood>&seed=...: two Sims' possible children when the parents
    live in different neighbourhoods (Scene, every face with its skeleton, as the tracker's own child route sends them
    with studio=1). The same roll as that route: face3d.Planner.children takes the two character files, so face3d is
    unchanged. No First-Born mode (a first child is one of both of them, in one neighbourhood).
    (0.68) Either parent may be a photo Sim, "p<id>": its faces made by the game's formula (photo_parent) and its
    genes from its colours (photo_genes); its ha or hb is the scene's neighbourhood, for the game folder."""
    planner = h._get_planner()

    def side(g, hood_key):
        if g[0] == "p":
            try:
                spec = _scenes(h).photo_sim(g[1:])
            except Bad:
                return None
            game = _game_of(h, hood_key)
            if not spec or not game:
                return None
            if PHOTO_GAME_MODEL and spec.get("v") != PHOTO_SPEC:   # (a photo Sim saved before 0.64: moved to the game's model first)
                _scenes(h).migrate_photo_sims(planner)
                spec = _scenes(h).photo_sim(g[1:]) or spec
            return ("photo", spec, game)
        got = _sim_in(h, hood_key, g)
        return got if got and got[1] else None
    A, B = side(ga, qs.get("ha", [""])[0]), side(gb, qs.get("hb", [""])[0])
    if not A or not B:
        return h._send(404, {"error": "Those Sims aren't in their neighbourhoods or My photo Sims any more."})
    one = lambda k, d="": qs.get(k, [d])[0]
    try:
        seed = int(one("seed", "1")) % 2_000_000_000
        oseed = int(one("oseed", "0") or 0) % 2_000_000_000
    except ValueError:
        return h._send(400, {"error": "bad request"})
    import face3d
    sex, style, outfit, pin, carrier, twins, stance = one("sex"), one("style"), one("outfit", "everyday") or "everyday", one("pin"), one("carrier"), one("twins", "0"), one("stance")
    if sex not in ("", "m", "f") or not re.fullmatch(r"[a-z]{0,40}", style) or outfit not in face3d.OUTFIT_CATS \
            or not re.fullmatch(r"(?:[12-]{6})?", pin) or carrier not in ("", ga, gb) or twins not in ("0", "1") \
            or stance not in [""] + face3d.STANCE_KEYS:
        return h._send(400, {"error": "bad request"})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        parents, game = [], None
        for X, g in ((A, ga), (B, gb)):
            if X[0] == "photo":
                parents.append((photo_parent(X[1], planner=planner), photo_genes(X[1], g[1:])))
                game = game or X[2]
            else:
                f = face3d.character_file(X[1], g)
                if not f:
                    return h._send(200, {"error": "The game hasn't saved a 3D face for one of these Sims yet."})
                parents.append((f, dict(X[2].get("genes") or {}, no_genes=X[2].get("no_genes", 0), body=face3d.body_flags(X[2]))))
        (fa, gna), (fb, gnb) = parents
        out = planner.children(fa, fb, gna, gnb, seed, sex or None, style or None, outfit, oseed, "",
                               carrier="a" if carrier == ga else "b" if carrier == gb else None,
                               pin=pin, twins=twins == "1", copy_of=None, whole=True, stance=stance, anim="", only="", studio=True,
                               game=None if isinstance(fa, str) or isinstance(fb, str) else game)
    except ValueError as e:
        return h._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't make 3D faces for these two Sims: part of their saved faces couldn't be read."})
    except Exception:  # noqa: BLE001 - one odd save or pack file shouldn't break the Studio
        return h._send(200, {"error": "Couldn't make 3D faces for these two Sims: part of their saved faces couldn't be read."})
    return h._send(200, out)


def pair_across(h, qs):
    """(0.22) /api/studio/pair.json?pair=<key>&a=<guid>&ha=<hood>&b=<guid>&hb=<hood>: two Sims' animation together when
    they're from different neighbourhoods (only their ages and sexes matter, as the tracker's own pair route)."""
    import face3d
    planner = h._get_planner()
    key = qs.get("pair", [""])[0]
    if key not in face3d.PAIR_KEYS:
        return h._send(400, {"error": "bad request"})
    A, B = _sim_in(h, qs.get("ha", [""])[0], qs.get("a", [""])[0]), _sim_in(h, qs.get("hb", [""])[0], qs.get("b", [""])[0])
    if not A or not B:
        return h._send(404, {"error": "Those Sims aren't in their neighbourhoods any more."})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    who = [(h.FACE3D_STAGE.get(x[2].get("age")), "f" if x[2].get("gender") == "Female" else "m") for x in (A, B)]
    if any(age not in (2, 3, 4) for age, _ in who):
        return h._send(200, {"error": "Interactions are for teens and older."})
    try:
        got = planner.pair(who[0][0], who[0][1], who[1][0], who[1][1], key)
    except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
        got = None
    return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})


def sim_use(h, what, hood_key, guid, qs):
    """/api/studio/uses/<hood>/<guid>.json: the USES this Sim can do ({"uses": [[key, label, use]]});
    /api/studio/use/<hood>/<guid>.json?use=<key>: their skeleton in that pose. ?age= as sim_at_age's."""
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    hood = h._hood(hood_key)
    sim = next((x for x in (h.store.hood(hood) or {}).get("sims", []) if x["guid"] == guid), None) if hood else None
    ps = None
    if not sim and hood and re.fullmatch(r"[0-9a-f]{16}", guid):   # (a photo Sim: an adult of their sex, at any age asked for)
        ps = next((x for x in _scenes(h).photo_sims()["sims"] if x["id"] == guid), None)
        sim = ps and {"age": "Adult", "gender": "Female" if ps["sex"] == "f" else "Male"}
    if not sim and hood and re.fullmatch(r"c[0-9a-f]{1,8}[de]\d{1,2}", guid) and qs.get("sex", [""])[0] in ("f", "m"):
        # (0.37: a possible child from Babies, not a Sim in the neighbourhood: only the age (?age=) and sex count)
        sim = {"age": "Child", "gender": "Female" if qs["sex"][0] == "f" else "Male"}
    if not sim or sim.get("species"):
        return h._send(404, {"error": "That Sim isn't in this neighbourhood any more."})
    own = AGES.get("Adult" if sim.get("age") == "Young Adult" else sim.get("age"))
    if sim.get("age") == "Baby" and what in ("uses", "use"):   # (1.04, part D: a baby's crib uses)
        own = 5
    want = qs.get("age", [""])[0]
    age = AGES.get(want) if want else own
    sex = {"Female": "f", "Male": "m"}.get(sim.get("gender"))
    if age is None or sex is None:
        return h._send(200, {"uses": []} if what == "uses" else {"moves": []} if what == "moves" else {"error": "This Sim can't be posed like that."})
    try:
        if what == "moves":
            return h._send(200, {"moves": moves_for(planner, age, sex)})
        if what == "move" and qs.get("dances", [""])[0] == "1":   # (0.91: the game's dances, for matching)
            return h._send(200, dance_library(planner, age, sex))
        if what == "move" and qs.get("game", [""])[0] == "1":   # (Plan A: one clip of "Dance as the game does")
            name = qs.get("name", [""])[0]
            if not GAME_DANCE_SOLO.fullmatch(name):
                return h._send(400, {"error": "bad request"})
            got = game_dance_anim(planner, age, sex, name, qs.get("mirror", [""])[0] == "1")
            return h._send(200, got or {"error": "The game's animation for that couldn't be read."})
        if what == "move":
            key, tick = qs.get("name", [""])[0], qs.get("tick", [""])[0]
            if key not in {x[0] for x in moves_for(planner, age, sex)} or not re.fullmatch(r"(\d{1,6}(\.\d{1,3})?)?", tick):
                return h._send(400, {"error": "bad request"})
            got = move_anim(planner, age, sex, key, float(tick) if tick else None)
            return h._send(200, got or {"error": "That animation couldn't be read." if key.startswith("cc:") else "The game's animation for that couldn't be read."})
        if what == "uses":
            return h._send(200, {"uses": uses_for(planner, age, sex)})
        key = qs.get("use", [""])[0]
        if key not in USE_KEYS:
            return h._send(400, {"error": "bad request"})
        import face3d
        # (0.99) their body points as fat or pregnant where their body is drawn so: a saved Sim at their own age, a
        # photo Sim (fat or not, never pregnant) from teen to elder, as sim_at_age and photo_face draw them
        flags = (PHOTO_BODIES.get(ps.get("body"), 0) if age in (2, 3, 4) else 0) if ps else face3d.body_flags(sim) if age == own else 0
        got = use_pose(planner, age, sex, key, face3d.body_shape(flags)[:2])
    except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
        got = None
    return h._send(200, got or {"error": "The game hasn't got that pose for this Sim."})


# ---------------------------------------------------------------- the scene layout
class Bad(ValueError):
    """A scene (or request) that doesn't fit the layout. The message is shown to the player."""


def _num(v, lo=-1e4, hi=1e4):
    try:
        ok = not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v) and lo <= v <= hi
    except (OverflowError, TypeError):   # (a whole number too big for a float, in a damaged file)
        ok = False
    if not ok:
        raise Bad("a number in the scene is out of range")
    return round(float(v), 5)


def _text(v, n, pattern=None):
    if v is None:
        return ""
    if not isinstance(v, str) or len(v) > n or (pattern and v and not re.fullmatch(pattern, v)):
        raise Bad("some text in the scene isn't what the Studio writes")
    return v


def _flag(v):
    if v is None:
        return False
    if not isinstance(v, bool):
        raise Bad("a setting in the scene isn't on or off")
    return v


def _dict(v, keys, what):
    if not isinstance(v, dict):
        raise Bad(f"the scene's {what} isn't what the Studio writes")
    extra = set(v) - set(keys)
    if extra:
        raise Bad(f"the scene's {what} has something the Studio doesn't know ({sorted(extra)[0][:30]})")
    return v


def _place(v):
    v = _dict(v or {}, ("x", "y", "turn"), "places")
    return {"x": _num(v.get("x", 0), -1000, 1000), "y": _num(v.get("y", 0), -1000, 1000), "turn": _num(v.get("turn", 0), -100, 100)}


def _pose(v):
    if v is None:
        return None
    v = _dict(v, ("q", "t"), "poses")
    q, t = v.get("q"), v.get("t")
    if not isinstance(q, list) or not isinstance(t, list) or len(q) != len(t) or not 0 < len(q) <= MAX_BONES:
        raise Bad("a pose in the scene isn't what the Studio writes")
    if any(not isinstance(r, list) or len(r) != 4 for r in q) or any(not isinstance(r, list) or len(r) != 3 for r in t):
        raise Bad("a pose in the scene isn't what the Studio writes")
    return {"q": [[_num(c, -2, 2) for c in r] for r in q], "t": [[_num(c, -100, 100) for c in r] for r in t]}


GUID = r"[0-9a-fA-F]{1,16}"
WORD = r"[A-Za-z0-9_.:|-]{1,60}"
SIM_KEYS = ("guid", "name", "stance", "with", "expr", "hands", "seat", "place", "pose", "hidden", "locked",
            "outfit", "oseed", "face", "look", "age", "ghost", "kid", "keys", "sound", "motion", "more", "photo", "wear", "hood", "hold")
# (G3) how a Sim who died is drawn: as a ghost of this kind (scene.js GHOSTS), or as in life ("")
GHOSTS = ("oldage", "drowning", "fire", "electrocution", "starvation", "fright", "illness", "satellite", "flies", "cowplant",
          "sunlight", "rally", "hail", "wishingwell", "murphybed")
ITEM_KEYS = ("key", "label", "place", "hidden", "locked", "model")
CAMERA_KEYS = ("yaw", "pitch", "zoom", "lift", "pan", "cas")   # (B: cas, Create-a-Sim's camera, kept with the scene's own camera only)


def _cas_camera(v):
    """(B) Create-a-Sim's camera as the page keeps it with a scene: {"age": the camera's age, "d": its distance (m)},
    or None when the scene isn't in that view."""
    if v is None:
        return None
    v = _dict(v, ("age", "d"), "camera")
    if v.get("age") not in ("Adult", "Teen", "Child", "Toddler"):
        raise Bad("the scene's camera isn't what the Studio writes")
    return {"age": v["age"], "d": _num(v.get("d"), 0.3, 1.0)}
SCENE_KEYS = ("v", "name", "hood", "sims", "items", "camera", "backdrop", "pair", "couple", "guide", "grid", "points", "light", "weather", "free", "noshadows", "room", "timeline", "fx", "captions", "camkeys", "lot", "camtrack", "lighttrack", "music", "refvideo")


def _face(v):
    """A Sim's face sliders: {blend shape: amount}, at most 40 of them, each -1 to 1."""
    if v is None:
        return {}
    if not isinstance(v, dict) or len(v) > 40:
        raise Bad("a Sim's face in the scene isn't what the Studio writes")
    return {_text(k, 40, WORD): _num(x, -1, 1) for k, x in v.items()}


def _seed(v):
    if v is None:
        return 0
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 2_000_000_000:
        raise Bad("a number in the scene is out of range")
    return v


def check_scene(s):
    """The scene in the Studio's fixed layout, with every value checked and numbers rounded; raises Bad otherwise."""
    s = _dict(s, SCENE_KEYS, "layout")
    if isinstance(s.get("v"), int) and not isinstance(s.get("v"), bool) and s["v"] > 1:
        raise Bad("the scene was saved by a newer Studio")
    if s.get("v") != 1 or isinstance(s.get("v"), bool):
        raise Bad("the file isn't a Studio scene")
    sims, items = s.get("sims") or [], s.get("items") or []
    if not isinstance(sims, list) or not isinstance(items, list) or len(sims) > MAX_SIMS or len(items) > MAX_ITEMS:
        raise Bad("the scene has too many Sims or pieces")
    out_items = []
    for it in items:
        it = _dict(it, ITEM_KEYS, "furniture")
        out_items.append({"key": _text(it.get("key"), 40, r"[a-z0-9_]+") or _bad("a piece of furniture has no name"),
                          "label": _text(it.get("label"), NAME_LEN), "place": _place(it.get("place")),
                          "hidden": _flag(it.get("hidden")), "locked": _flag(it.get("locked")),
                          "model": _text(it.get("model"), 60, r"[a-z0-9_]+")})
    out_sims = []
    for x in sims:
        x = _dict(x, SIM_KEYS, "Sims")
        seat = x.get("seat")
        if seat is not None:
            seat = _dict(seat, ("item", "slot"), "seats")
            item, slot = seat.get("item"), seat.get("slot")
            if not all(isinstance(n, int) and not isinstance(n, bool) for n in (item, slot)) or not (0 <= item < len(out_items) and 0 <= slot < 16):
                raise Bad("a Sim's seat in the scene isn't on a piece of furniture")
            seat = {"item": item, "slot": slot}
        out_sims.append({"guid": _text(x.get("guid"), 16, GUID) or _bad("a Sim in the scene has no ID"),
                         "name": _text(x.get("name"), 120), "stance": _text(x.get("stance"), 60, WORD),
                         "with": _text(x.get("with"), 16, GUID), "expr": _text(x.get("expr"), 40, WORD),
                         "hands": _text(x.get("hands"), 20, WORD), "seat": seat, "place": _place(x.get("place")),
                         "pose": _pose(x.get("pose")), "hidden": _flag(x.get("hidden")), "locked": _flag(x.get("locked")),
                         "outfit": _text(x.get("outfit"), 20, WORD), "oseed": _seed(x.get("oseed")), "face": _face(x.get("face")),
                         "look": _text(x.get("look"), 16, r"camera|[0-9a-fA-F]{1,16}"),
                         "age": _text(x.get("age"), 10, "|".join(AGES)),
                         "ghost": _text(x.get("ghost"), 20, "|".join(GHOSTS)), "kid": _kid(x.get("kid")),
                         "keys": _keys(x.get("keys")), "sound": _sim_sound(x.get("sound")),
                         "motion": _motion(x.get("motion")), "more": _more(x.get("more"), x.get("motion")), "photo": _text(x.get("photo"), 16, r"[0-9a-f]{16}"), "wear": _wear(x.get("wear")),
                         "hood": _text(x.get("hood"), 200, r"[^\x00-\x1f]*"),   # (0.22: a Sim from another neighbourhood than the scene's)
                         "hold": _text(x.get("hold"), 30, r"(?:%s)\|[lr]" % "|".join(HELD_KEYS))})   # (0.46: what they hold, and in which hand)
    if sum(len(x["keys"]) for x in out_sims) > MAX_SCENE_KEYS:
        raise Bad("the scene has too many poses on its timeline")
    if sum(len(m["q"]) + len((m.get("face") or {}).get("v", [])) for x in out_sims for m in ([x["motion"]] if x["motion"] else []) + (x["more"] or [])) > MAX_SCENE_MOTION:
        raise Bad("the scene has too much movement copied from videos")
    cam = _dict(s.get("camera") or {}, CAMERA_KEYS, "camera")
    pan = cam.get("pan", [0, 0])
    if not isinstance(pan, list) or len(pan) != 2:
        raise Bad("the scene's camera isn't what the Studio writes")
    return {"v": 1, "name": _text(s.get("name"), NAME_LEN).strip(), "hood": _text(s.get("hood"), 200, r"[^\x00-\x1f]*"),
            "sims": out_sims, "items": out_items,
            "camera": {"yaw": _num(cam.get("yaw", 0), -10, 10), "pitch": _num(cam.get("pitch", 0), -90, 90),
                       "zoom": _num(cam.get("zoom", 1), 0.01, 100), "lift": _num(cam.get("lift", 0), -100, 100),
                       "pan": [_num(pan[0], -1000, 1000), _num(pan[1], -1000, 1000)],
                       **({"cas": _cas_camera(cam["cas"])} if cam.get("cas") is not None else {})},
            "backdrop": _text(s.get("backdrop"), 40, WORD), "pair": _text(s.get("pair"), 60, WORD),
            "couple": _text(s.get("couple"), 60, WORD), "guide": _text(s.get("guide"), 20, WORD),
            "grid": _flag(s.get("grid")), "points": _text(s.get("points"), 20, WORD), "light": _text(s.get("light"), 20, WORD), "weather": _text(s.get("weather"), 20, WORD),
            "free": _flag(s.get("free")), "noshadows": _flag(s.get("noshadows")), "room": _room(s.get("room")), "lot": _lot_ref(s.get("lot")), "camtrack": _camtrack(s.get("camtrack")), "lighttrack": _lighttrack(s.get("lighttrack")),
            "timeline": _timeline(s.get("timeline")), "fx": _fx(s.get("fx")), "captions": _captions(s.get("captions"), out_sims),
            "camkeys": _camkeys(s.get("camkeys")), "music": _music(s.get("music")),
            "refvideo": _refvideo(s.get("refvideo"), out_sims)}


MAX_KEYS = 30   # poses on the timeline per Sim (step 6)
MAX_SCENE_KEYS = 200   # and in the whole scene (about 1.6 MB of poses, inside MAX_BODY)


def _keys(v):
    """A Sim's poses on the timeline: [{at: seconds, q, t: their skeleton's turns and places, place}], in time order."""
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > MAX_KEYS:
        raise Bad("a Sim's poses on the timeline aren't what the Studio writes")
    out = []
    for k in v:
        k = _dict(k, ("at", "q", "t", "place"), "timeline poses")
        pose = _pose({"q": k.get("q"), "t": k.get("t")})
        if pose is None:
            raise Bad("a pose on the timeline has no skeleton")
        out.append({"at": _num(k.get("at"), 0, 60), **pose, "place": _place(k.get("place"))})
    return sorted(out, key=lambda k: k["at"])


FX_LOOKS = ("", "warm", "cool", "bw", "old")


def _fx(v):
    """Camera effects (step 8): a colour look, and bloom, vignette, film grain and letterbox on or off."""
    if v is None:
        return {}
    v = _dict(v, ("look", "bloom", "vignette", "grain", "letterbox"), "camera effects")
    look = v.get("look") or ""
    if look not in FX_LOOKS:
        raise Bad("the scene's camera effects aren't what the Studio writes")
    return {"look": look, **{k: _flag(v.get(k)) for k in ("bloom", "vignette", "grain", "letterbox")}}


def _captions(v, sims):
    """Captions and bubbles (step 8): [{id, kind, text, x, y, who}], up to 10; a bubble points at a Sim in the scene."""
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > 10:
        raise Bad("the scene has too many captions")
    guids, out = {x["guid"] for x in sims}, []
    for c in v:
        c = _dict(c, ("id", "kind", "text", "x", "y", "who"), "captions")
        kind = c.get("kind") or "caption"
        who = _text(c.get("who"), 16, GUID)
        if kind not in ("caption", "speech", "thought"):
            raise Bad("a caption in the scene isn't what the Studio writes")
        if who not in guids:
            who = ""   # (a Sim no longer in the scene: the bubble points at no one, and the scene still saves)
        out.append({"id": _text(c.get("id"), 16, r"[0-9a-f]{1,16}") or _bad("a caption has no ID"), "kind": kind,
                    "text": _text(c.get("text"), 200, r"[^\x00-\x08\x0b-\x1f]*"), "x": _num(c.get("x", 0.5), 0, 1), "y": _num(c.get("y", 0.5), 0, 1),
                    "who": who})
    return out


def _camkeys(v):
    """Camera points on the timeline (step 8): up to 5 [{at, camera}], in time order."""
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > 5:
        raise Bad("the scene has too many camera points")
    out = []
    for k in v:
        k = _dict(k, ("at", "camera"), "camera points")
        cam = _dict(k.get("camera") or {}, CAMERA_KEYS, "camera points")
        pan = cam.get("pan", [0, 0])
        if not isinstance(pan, list) or len(pan) != 2:
            raise Bad("a camera point isn't what the Studio writes")
        out.append({"at": _num(k.get("at"), 0, 60), "camera": {"yaw": _num(cam.get("yaw", 0), -10, 10), "pitch": _num(cam.get("pitch", 0), -90, 90),
                    "zoom": _num(cam.get("zoom", 1), 0.01, 100), "lift": _num(cam.get("lift", 0), -100, 100), "pan": [_num(pan[0], -1000, 1000), _num(pan[1], -1000, 1000)]}})
    return sorted(out, key=lambda k: k["at"])


MAX_MOTION_SECONDS = 30
MAX_SCENE_MOTION = 400_000   # (numbers in all the Sims' copied movement: about 2 MB of a scene)
MOTION_BONE = r"[a-z][a-z0-9_]{0,23}"


def _motion(v):
    """Movement copied from a video (step 10): {at, fps, bones, q, lift, turn, name, src}. q: each frame's turn of each
    bone in `bones`, as whole numbers (x 10,000), frame after frame; lift: the hips' height change per frame (mm);
    turn: the body's turn per frame (milliradians)."""
    if v is None:
        return None
    v = _dict(v, ("at", "fps", "bones", "q", "lift", "turn", "x", "y", "face", "name", "src", "cuts", "style"), "copied movement")
    fps = v.get("fps")
    bones = v.get("bones")
    if fps not in (10, 12, 15, 20, 24, 25, 30) or not isinstance(bones, list) or not 1 <= len(bones) <= 48 or \
            len(set(map(str, bones))) != len(bones) or any(not isinstance(b, str) or not re.fullmatch(MOTION_BONE, b) for b in bones):
        raise Bad("the scene's copied movement isn't what the Studio writes")
    q, lift, turn = v.get("q"), v.get("lift"), v.get("turn")
    if not isinstance(lift, list) or not isinstance(turn, list) or not isinstance(q, list):
        raise Bad("the scene's copied movement isn't what the Studio writes")
    frames = len(lift)
    if not 2 <= frames <= MAX_MOTION_SECONDS * fps or len(turn) != frames or len(q) != frames * len(bones) * 4:
        raise Bad("the scene's copied movement isn't what the Studio writes")
    # (0.27) x, y: how far the body has travelled across the floor since the start (mm, up to 100 m), when planted
    # feet carry it
    x, y = v.get("x"), v.get("y")
    if (x is None) != (y is None) or (x is not None and (not isinstance(x, list) or not isinstance(y, list) or len(x) != frames or len(y) != frames)):
        raise Bad("the scene's copied movement isn't what the Studio writes")
    for arr, lim in ((q, 10000), (lift, 3000), (turn, 63000), (x or [], 100000), (y or [], 100000)):
        if any(isinstance(n, bool) or not isinstance(n, int) or not -lim <= n <= lim for n in arr):
            raise Bad("a number in the scene's copied movement is out of range")
    for k in range(0, len(q), 4):   # (each a turn: about 10,000 long, never nothing)
        if not 0.81e8 <= q[k] * q[k] + q[k + 1] * q[k + 1] + q[k + 2] * q[k + 2] + q[k + 3] * q[k + 3] <= 1.21e8:
            raise Bad("a number in the scene's copied movement is out of range")
    out = {"at": _num(v.get("at", 0), 0, 60), "fps": fps, "bones": list(bones), "q": list(q), "lift": list(lift), "turn": list(turn),
           "name": _text(v.get("name"), 120), "src": _text(v.get("src"), 200)}
    if x is not None:
        out["x"], out["y"] = list(x), list(y)
    # (1.05) style: "game" for a movement copied in the Sims' style (it joins the next as the game fades its clips)
    if v.get("style") is not None:
        if v.get("style") != "game":
            raise Bad("the scene's copied movement isn't what the Studio writes")
        out["style"] = "game"
    # (0.55) cuts: the frames where a new shot starts, rising, so playback doesn't blend across them
    cuts = v.get("cuts")
    if cuts is not None:
        if not isinstance(cuts, list) or len(cuts) > 400 or any(isinstance(c, bool) or not isinstance(c, int) or not 0 < c < frames for c in cuts)                 or any(b <= a for a, b in zip(cuts, cuts[1:])):
            raise Bad("the scene's copied movement isn't what the Studio writes")
        if cuts:
            out["cuts"] = list(cuts)
    # (0.28) face: the face's movements copied too, {names: up to 16 face shapes, v: each frame's values x 1000}
    # (0.71) up to 32 shapes and values to 3 (x 1000): the game's own expressions, as "Move like a Sims 2 animation"
    # copies a face, use all of its face shapes, some past 1 as the game stores them
    face = v.get("face")
    if face is not None:
        face = _dict(face, ("names", "v"), "copied face")
        names, vals = face.get("names"), face.get("v")
        ok = isinstance(names, list) and 1 <= len(names) <= 32 and len(set(map(str, names))) == len(names) \
            and all(isinstance(nm, str) and len(nm) <= 40 and re.fullmatch(WORD, nm) for nm in names) \
            and isinstance(vals, list) and len(vals) == frames * len(names) \
            and all(not isinstance(n, bool) and isinstance(n, int) and -3000 <= n <= 3000 for n in vals)
        if not ok:
            raise Bad("the scene's copied face isn't what the Studio writes")
        out["face"] = {"names": list(names), "v": list(vals)}
    return out


def _wear(v):
    """What a Sim was given to wear in Scene (step 12a): {outfit, hair}, each a key of the game's index, or None."""
    if v is None:
        return None
    v = _dict(v, ("outfit", "hair", "oname", "hname"), "clothes")
    out = {"outfit": _text(v.get("outfit"), 17, WEAR_KEY), "hair": _text(v.get("hair"), 17, WEAR_KEY),
           "oname": _text(v.get("oname"), 120), "hname": _text(v.get("hname"), 120)}
    return out if out["outfit"] or out["hair"] else None


def _sim_sound(v):
    """A Sim's sound on the timeline (step 9): {src: "game:<set>:<clip>", "own:<id>" or (0.84) "voice:<speaker>:<mood>:
    <seconds>:<seed>" (studio/voices.py), at: seconds, lips: lip sync on}."""
    if v is None:
        return None
    v = _dict(v, ("src", "at", "lips", "name"), "sounds")
    src = _text(v.get("src"), 80, r"game:[a-z0-9_.-]{1,60}:[0-9a-f]{8}|own:[0-9a-f]{16}|voice:[a-z]{1,3}:[a-z]{2,10}:[0-9]{1,2}:[0-9]{1,9}")
    if not src:
        raise Bad("a Sim's sound in the scene isn't what the Studio writes")
    return {"src": src, "at": _num(v.get("at", 0), 0, 60), "lips": _flag(v.get("lips", True)), "name": _text(v.get("name"), 120)}


def _music(v):
    """(0.47) The whole scene's music on the timeline: {src (as a Sim's sound, or (Phase 5, P9) "radio:<id>", a song
    put on the game's radio: radio_song), at: seconds, vol: 0 to 1, name}."""
    if v is None:
        return None
    v = _dict(v, ("src", "at", "vol", "name"), "music")
    src = _text(v.get("src"), 80, r"game:[a-z0-9_.-]{1,60}:[0-9a-f]{8}|own:[0-9a-f]{16}|radio:[0-9a-f]{16}")
    if not src:
        raise Bad("the scene's music isn't what the Studio writes")
    return {"src": src, "at": _num(v.get("at", 0), 0, 60), "vol": _num(v.get("vol", 0.8), 0, 1), "name": _text(v.get("name"), 120)}


def _refvideo(v, sims):
    """(0.47) The video a movement was copied from, kept by the tracker (studio/videos) so it plays beside the Sim on a
    later visit: {id, from: seconds into it, at: seconds on the timeline, speed, who: the Sims it was copied to}; one
    not sent to the tracker yet (no id) isn't kept."""
    if v is None:
        return None
    v = _dict(v, ("id", "from", "at", "speed", "who"), "video")
    vid = _text(v.get("id"), 16, r"[0-9a-f]{16}")
    who = v.get("who") or []
    if not isinstance(who, list) or len(who) > 16 or not all(isinstance(g, str) and re.fullmatch(GUID, g) for g in who):
        raise Bad("the scene's video isn't what the Studio writes")
    if not vid:
        return None
    have = {x["guid"] for x in sims}
    return {"id": vid, "from": _num(v.get("from", 0), 0, 86400), "at": _num(v.get("at", 0), 0, 60), "speed": _num(v.get("speed", 1), 0.1, 4),
            "who": [g for g in who if g in have]}


def _timeline(v):
    """The timeline's settings: its length in seconds, whether it loops, whether Sims breathe and blink."""
    if v is None:
        return {"len": 4, "loop": True, "alive": True}
    v = _dict(v, ("len", "loop", "alive"), "timeline")
    return {"len": _num(v.get("len", 4), 1, 60), "loop": _flag(v.get("loop", True)), "alive": _flag(v.get("alive", True))}


KID_KEYS = ("a", "b", "seed", "sex", "style", "outfit", "oseed", "pin", "carrier", "twins", "firstborn", "k", "ha", "hb")


def _kid(v):
    """(step 5) One of two Sims' possible children: the Babies roll as the tracker's child route takes it, and which
    face ("k<n>", or "t<n>" for a twin); None for a Sim."""
    if v is None:
        return None
    v = _dict(v, KID_KEYS, "children")
    parent = r"[0-9a-f]{8}|p[0-9a-f]{16}"   # (0.68: p<id>, a photo Sim)
    out = {"a": _text(v.get("a"), 17, parent), "b": _text(v.get("b"), 17, parent), "seed": _seed(v.get("seed")),
           "sex": _text(v.get("sex"), 1, r"[mf]"), "style": _text(v.get("style"), 40, r"[a-z]{1,40}"),
           "outfit": _text(v.get("outfit"), 20, WORD), "oseed": _seed(v.get("oseed")), "pin": _text(v.get("pin"), 6, r"[12-]{6}"),
           "carrier": _text(v.get("carrier"), 17, parent), "twins": _flag(v.get("twins")),
           "firstborn": _text(v.get("firstborn"), 8, r"[0-9a-f]{8}"), "k": _text(v.get("k"), 3, r"[kt]\d{1,2}"),
           "ha": _text(v.get("ha"), 200, r"[^\x00-\x1f]*"), "hb": _text(v.get("hb"), 200, r"[^\x00-\x1f]*")}   # (0.22: each parent's neighbourhood)
    if not out["a"] or not out["b"] or not out["k"]:
        raise Bad("a child in the scene isn't what the Studio writes")
    for k in ("ha", "hb"):   # (only when a parent is from another neighbourhood than the scene's)
        if not out[k]:
            del out[k]
    return out


def _camtrack(v):
    """The camera copied from a video (0.20): {at, fps, pitch, yaw, zoom, px, py, lift, name}; the five lists one value
    a frame, the same length, up to 30 seconds."""
    if v is None:
        return None
    v = _dict(v, ("at", "fps", "pitch", "yaw", "zoom", "px", "py", "lift", "name"), "copied camera")
    fps = v.get("fps")
    if fps not in (10, 12, 15, 20, 24, 25, 30):
        raise Bad("the scene's copied camera isn't what the Studio writes")
    lists = {k: v.get(k) for k in ("yaw", "zoom", "px", "py", "lift")}
    if any(not isinstance(x, list) for x in lists.values()):
        raise Bad("the scene's copied camera isn't what the Studio writes")
    n = len(lists["zoom"])
    if not 2 <= n <= MAX_MOTION_SECONDS * fps or any(len(x) != n for x in lists.values()):
        raise Bad("the scene's copied camera isn't what the Studio writes")
    lim = {"yaw": (-100, 100), "zoom": (0.05, 20), "px": (-1000, 1000), "py": (-1000, 1000), "lift": (-100, 100)}
    out = {k: [_num(x, *lim[k]) for x in arr] for k, arr in lists.items()}
    return dict(out, at=_num(v.get("at", 0), 0, 60), fps=fps, pitch=_num(v.get("pitch", 0), -90, 90), name=_text(v.get("name"), 120))


def _more(v, first):
    """(0.34) Movements after a Sim's first, one after another (each joined smoothly to the one before): up to 7, each
    as a copied movement is, and only with a first."""
    if v is None or v == []:
        return None
    if not isinstance(v, list) or not first or len(v) > 7:
        raise Bad("the scene's movements one after another aren't what the Studio writes")
    return [_motion(m) for m in v]


def _lighttrack(v):
    """The lighting copied from a video or photo (0.32): {at, fps, v}, v nine numbers a frame (the main light's
    direction x, y, z, -1 to 1; its colour r, g, b and the light all round r, g, b, 0 to 3), up to 30 seconds."""
    if v is None:
        return None
    v = _dict(v, ("at", "fps", "v"), "copied lighting")
    fps, vals = v.get("fps"), v.get("v")
    if fps not in (10, 12, 15, 20, 24, 25, 30) or not isinstance(vals, list) or not vals or len(vals) % 9 or len(vals) > 9 * MAX_MOTION_SECONDS * fps:
        raise Bad("the scene's copied lighting isn't what the Studio writes")
    out = [_num(x, -1, 1) if k % 9 < 3 else _num(x, 0, 3) for k, x in enumerate(vals)]
    return {"at": _num(v.get("at", 0), 0, 60), "fps": fps, "v": out}


def _lot_query(qs):
    """(13d) A lot request's spot (at=x,y), floor (level=n, or None for lot_stage's own choice) and things left out
    (gone=n,n,...); Bad if they're odd."""
    at, level, gone = None, None, ()
    try:
        if qs.get("at", [""])[0]:
            x, y = (float(c) for c in qs["at"][0].split(","))
            if not all(math.isfinite(c) and abs(c) <= LOT_REACH for c in (x, y)):
                raise ValueError
            at = (x, y)
        level = int(qs["level"][0]) if qs.get("level", [""])[0] else None
        if level is not None and not 1 <= level < LOT_LEVELS_MAX:
            raise ValueError
        g = qs.get("gone", [""])[0]
        gone = tuple(int(c) for c in g.split(",")) if g else ()
        if len(gone) > LOT_GONE_MAX or not all(0 <= c < 100000 for c in gone):
            raise ValueError
    except (ValueError, TypeError):
        raise Bad("bad request") from None
    return at, level, gone


def _lot_ref(v):
    """A scene's lot (step 13b): {"id": its lot number, "name", "where": front, inside or middle, "turn"}, or None;
    (0.83) "things": true where the things on it are drawn too (scenes saved before have none)."""
    if v is None:
        return None
    if isinstance(v, dict) and "made" in v:   # (Phase 6: a lot from the Lot maker, kept whole: Scene draws it again from this)
        v = _dict(v, ("made", "name", "where", "turn", "walls"), "lot")
        made = _dict(v["made"], ("kind", "width", "depth", "name", "description", "plan", "key"), "lot")
        if not isinstance(made.get("key"), str) or not re.fullmatch(r"[0-9a-z]{4,24}", made["key"]) or "plan" not in made \
                or v.get("where", "front") not in LOT_WHERE:
            raise Bad("the scene's lot isn't what the Studio writes")
        try:
            _lot_ask(made)
        except Bad:
            raise Bad("the scene's lot isn't what the Studio writes") from None
        out = {"made": made, "name": _text(v.get("name"), 120), "where": v.get("where", "front"), "turn": _num(v.get("turn", 0), -100, 100)}
        walls = _text(v.get("walls"), 8, "|".join(LOT_WALLS))
        return dict(out, walls=walls) if walls else out
    v = _dict(v, ("id", "name", "where", "turn", "things", "at", "level", "walls", "top", "gone"), "lot")
    lid = v.get("id")
    if isinstance(lid, bool) or not isinstance(lid, int) or not 0 <= lid <= 99999 or v.get("where", "front") not in LOT_WHERE:
        raise Bad("the scene's lot isn't what the Studio writes")
    out = {"id": lid, "name": _text(v.get("name"), 120), "where": v.get("where", "front"), "turn": _num(v.get("turn", 0), -100, 100)}
    if _flag(v.get("things")):
        out["things"] = True
    # (13d-13f) a spot of the player's own, the floor stood on, walls cut away or down, the floors shown, and the things
    # taken off the lot
    at = v.get("at")
    if at is not None:
        if not isinstance(at, list) or len(at) != 2:
            raise Bad("the scene's lot isn't what the Studio writes")
        out["at"] = [_num(at[0], -LOT_REACH, LOT_REACH), _num(at[1], -LOT_REACH, LOT_REACH)]
    for k in ("level", "top"):
        n = v.get(k)
        if n is not None:
            if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < LOT_LEVELS_MAX:
                raise Bad("the scene's lot isn't what the Studio writes")
            if n:
                out[k] = n
    walls = _text(v.get("walls"), 8, "|".join(LOT_WALLS))
    if walls:
        out["walls"] = walls
    gone = v.get("gone")
    if gone is not None:
        if not isinstance(gone, list) or len(gone) > LOT_GONE_MAX or not all(isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 100000 for n in gone):
            raise Bad("the scene's lot isn't what the Studio writes")
        if gone:
            out["gone"] = sorted(set(gone))
    return out


def _room(v):
    """A scene's room (step 4b): {"floor": the game's floor covering, "wall": its wall covering}, or None."""
    if v is None:
        return None
    v = _dict(v, ("floor", "wall"), "room")
    out = {"floor": _text(v.get("floor"), 80, r"floor_[a-z0-9_]+"), "wall": _text(v.get("wall"), 80, r"wall_[a-z0-9_]+")}
    if not out["floor"] or not out["wall"]:
        raise Bad("the scene's room isn't what the Studio writes")
    return out


def _bad(msg):
    raise Bad(msg)


# ---------------------------------------------------------------- scene files
class Scenes:
    """Saved scenes in <data>/studio/scenes/<id>.json and the autosave in <data>/studio/autosave.json."""

    def __init__(self, data_dir):
        self.root = os.path.join(data_dir, "studio")
        self.dir = os.path.join(self.root, "scenes")

    def _path(self, sid):
        if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
            raise Bad("that saved scene isn't one the Studio knows")
        return os.path.join(self.dir, sid + ".json")

    @staticmethod
    def _read(path, limit=MAX_BODY):
        try:
            with safefile.open_shared(path) as f:   # (0.74: a save replacing the file meanwhile isn't refused by this read)
                raw = f.read(limit + 1)
        except FileNotFoundError:
            return None
        if len(raw) > limit:
            raise Bad("the file is too big")
        try:
            doc = json.loads(raw)
        except ValueError:
            raise Bad("the file is damaged") from None
        if not isinstance(doc, dict):
            raise Bad("the file is damaged")
        return doc

    def list(self):
        out = []
        if not os.path.isdir(self.dir):
            return out
        for fn in os.listdir(self.dir):
            if not re.fullmatch(r"[0-9a-f]{16}\.json", fn):
                continue
            path = os.path.join(self.dir, fn)
            try:
                doc = self._read(path) or {}
                sc = check_scene(doc.get("scene"))
                out.append({"id": fn[:16], "name": sc["name"] or "Untitled scene", "hood": sc["hood"],
                            "saved": _num(doc.get("saved", os.path.getmtime(path)), 0, 1e11), "sims": len(sc["sims"]),
                            "who": [x["name"] for x in sc["sims"] if x["name"]][:6], "items": len(sc["items"])})
            except (Bad, OSError, OverflowError, TypeError, ValueError) as e:   # one damaged file is listed as such; the rest carry on
                out.append({"id": fn[:16], "name": "", "error": f"Couldn't read this scene: {e}. Try again."})
        out.sort(key=lambda r: -r.get("saved", 0))
        return out

    def get(self, sid):
        doc = self._read(self._path(sid))
        if doc is None:
            raise Bad("that saved scene isn't there any more")
        return {"id": sid, "saved": _num(doc.get("saved", 0), 0, 1e11), "scene": check_scene(doc.get("scene"))}

    def save(self, scene, sid=None):
        sc = check_scene(scene)
        if not sc["name"]:
            raise Bad("give the scene a name")
        with _lock:
            os.makedirs(self.dir, exist_ok=True)
            if sid:
                if not os.path.isfile(self._path(sid)):   # (saving again: only a scene that's there)
                    raise Bad("that saved scene isn't there any more")
            else:
                if len([f for f in os.listdir(self.dir) if f.endswith(".json")]) >= MAX_SCENES:
                    raise Bad(f"there are already {MAX_SCENES} saved scenes; delete some first")
                sid = secrets.token_hex(8)
            now = time.time()
            safefile.write_json(self._path(sid), {"saved": now, "scene": sc}, ensure_ascii=False, separators=(",", ":"))
        return {"id": sid, "saved": now, "name": sc["name"]}

    def delete(self, sid):
        """Moved to <data>/studio/removed (kept for Undo), never deleted outright."""
        path = self._path(sid)
        with _lock:
            if not os.path.isfile(path):
                raise Bad("that saved scene isn't there any more")
            gone = os.path.join(self.root, "removed")
            os.makedirs(gone, exist_ok=True)
            os.replace(path, os.path.join(gone, sid + ".json"))
        return {"ok": True}

    def restore(self, sid):
        path = self._path(sid)
        src = os.path.join(self.root, "removed", sid + ".json")
        with _lock:
            if not os.path.isfile(src) or os.path.exists(path):
                raise Bad("that scene can't be put back")
            os.makedirs(self.dir, exist_ok=True)
            os.replace(src, path)
        return {"ok": True}

    def autosave(self, scene):
        sc = check_scene(scene)
        with _lock:
            os.makedirs(self.root, exist_ok=True)
            safefile.write_json(os.path.join(self.root, "autosave.json"), {"saved": time.time(), "scene": sc},
                                ensure_ascii=False, separators=(",", ":"))
        return {"ok": True}

    def last_autosave(self):
        try:
            doc = self._read(os.path.join(self.root, "autosave.json"))
            if doc is None:
                return {"scene": None}
            return {"saved": _num(doc.get("saved", 0), 0, 1e11), "scene": check_scene(doc.get("scene"))}
        except Bad as e:
            return {"scene": None, "error": f"Couldn't read the last autosave: {e}."}

    def clear_autosave(self):
        with _lock:
            try:
                os.remove(os.path.join(self.root, "autosave.json"))
            except FileNotFoundError:
                pass
        return {"ok": True}

    # Background pictures (0.2): the page sends a JPEG it made itself from the player's picture (drawn again, at
    # most 2048 pixels, so nothing but the picture comes along); kept by its content's hash, never run or opened.
    MAX_PICTURE = 2_800_000

    def save_bench(self, name, data):
        """(0.57) A piece of the golden run's results (JSON text the bench page made), kept as bench/<name>.json for the
        scoring script. Only reachable on a scratch tracker started with S2T_STUDIO_BENCH=1 (handle_post)."""
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,60}", name):
            raise Bad("that isn't a bench result's name")
        if not isinstance(data, str) or len(data) > MAX_BODY:
            raise Bad("that bench result is too big")
        try:
            json.loads(data)
        except ValueError:
            raise Bad("that bench result isn't JSON") from None
        folder = os.path.join(self.root, "bench")
        with _lock:
            os.makedirs(folder, exist_ok=True)
            safefile.write_bytes(os.path.join(folder, name + ".json"), data.encode("utf-8"))
        return {"ok": True}

    def save_picture(self, b64):
        if not isinstance(b64, str) or len(b64) > MAX_BODY:
            raise Bad("that picture is too big")
        try:
            raw = base64.b64decode(b64, validate=True)
        except ValueError:
            raise Bad("that isn't a picture") from None
        if len(raw) > self.MAX_PICTURE:
            raise Bad("that picture is too big")
        if not raw.startswith(bytes((0xFF, 0xD8, 0xFF))) or bytes((0xFF, 0xD9)) not in raw[-16:]:   # (JPEG's start and end)
            raise Bad("that isn't a picture")
        pid = hashlib.sha256(raw).hexdigest()[:16]
        folder = os.path.join(self.root, "pictures")
        with _lock:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, pid + ".jpg")
            # a picture already under this name is reused only if it really is this one: a shared file could have put
            # other bytes under the name a picture would get later (readiness review)
            if not os.path.isfile(path) or not safefile.holds(path, raw):
                safefile.write_bytes(path, raw)
            else:
                try:
                    os.utime(path)   # (0.49: sent again: as new, so tidying doesn't take it as long unused)
                except OSError:
                    pass
            self._prune_pictures(folder, pid)
        return {"id": pid}

    KEEP_LOOSE_PICTURES = 30

    def _prune_pictures(self, folder, keep, spare=None, at_least=None, newer=0):
        """(0.24) Pictures no scene, autosave or kept picture names any more are deleted, the newest few (spare) kept
        for Undo; only once there are more than at_least. Called with _lock held; only ever touches
        <data>/studio/pictures. How many were deleted."""
        spare = self.KEEP_LOOSE_PICTURES if spare is None else spare
        at_least = 2 * self.KEEP_LOOSE_PICTURES if at_least is None else at_least
        try:
            names = [f for f in os.listdir(folder) if re.fullmatch(r"[0-9a-f]{16}\.jpg", f)]
        except OSError:
            return 0
        if len(names) <= at_least:
            return 0
        used = {keep} if isinstance(keep, str) else set()
        for dp, _, fn in os.walk(self.root):   # (every scene, the autosave, deleted scenes and kept.json: any picture ID in them)
            if os.path.normcase(dp).startswith(os.path.normcase(folder)):
                continue
            for f in fn:
                if f.endswith(".json"):
                    try:
                        with open(os.path.join(dp, f), encoding="utf-8") as fh:
                            used.update(re.findall(r"[0-9a-f]{16}", fh.read()))
                    except (OSError, ValueError):
                        return 0   # (anything unreadable: nothing deleted this time)
        used |= set(keep) if isinstance(keep, (set, list, tuple)) else set()
        cut = time.time() - newer   # (newer than this: kept whatever names it, for a scene not yet kept or Undo)
        loose = sorted((f for f in names if f[:16] not in used and os.path.getmtime(os.path.join(folder, f)) < cut),
                       key=lambda f: os.path.getmtime(os.path.join(folder, f)), reverse=True)
        gone = 0
        for f in loose[spare:]:
            try:
                os.remove(os.path.join(folder, f))
                gone += 1
            except OSError:
                pass
        return gone

    def picture(self, pid):
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid):
            raise Bad("that picture isn't one the Studio knows")
        try:
            with open(os.path.join(self.root, "pictures", pid + ".jpg"), "rb") as f:
                return f.read(self.MAX_PICTURE + 1)
        except FileNotFoundError:
            raise Bad("that picture isn't there any more") from None

    # Pictures kept with Sims (step 8, G7): [{id (a picture above), guids, hood, made}] in <data>/studio/kept.json,
    # newest first, at most MAX_KEPT; shown on each pictured Sim's page. Never written to the game's Album.
    MAX_KEPT = 500

    def _kept_path(self):
        return os.path.join(self.root, "kept.json")

    @staticmethod
    def _list_file(path, what, strict=False):
        """A list kept as JSON: [] when there's no file yet. One that's there but can't be read (damaged, or held by
        another program) is [] for showing, and refused for saving (strict), so saving never writes over it and loses
        every entry in it (0.74; save_pose already worked this way)."""
        try:
            with safefile.open_shared(path) as f:
                got = json.loads(f.read().decode("utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            got = None
        if isinstance(got, list):
            return got
        if strict:
            raise Bad(f"{what} couldn't be read, so nothing was changed (the file is kept as it is)")
        return []

    def _kept(self, strict=False):
        got = self._list_file(self._kept_path(), "the list of kept pictures", strict)
        return [k for k in got if isinstance(k, dict) and re.fullmatch(r"[0-9a-f]{16}", str(k.get("id", "")))]

    def keep(self, b64, guids, hood, scene=None):
        """(0.34: scene, the saved scene it came from, if it was saved, so its Sims' pages can open it again)"""
        if scene is not None and not (isinstance(scene, str) and re.fullmatch(r"[0-9a-f]{16}", scene)):
            raise Bad("that scene isn't one the Studio knows")
        if not isinstance(guids, list) or not 0 < len(guids) <= 64 or not all(isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g) for g in guids):
            raise Bad("those Sims aren't ones the Studio knows")
        hood = _text(hood, 200, r"[^\x00-\x1f]*")
        pid = self.save_picture(b64)["id"]
        with _lock:
            # (the same picture kept again in the same neighbourhood: its Sims together; one of several neighbourhoods'
            # Sims gets an entry for each, so it shows on every one's page)
            have = self._kept(strict=True)
            old = next((k for k in have if k["id"] == pid and k.get("hood") == hood), None)
            kept = [k for k in have if not (k["id"] == pid and k.get("hood") == hood)]
            kept.insert(0, {"id": pid, "guids": sorted(set(guids) | set((old or {}).get("guids") or [])), "hood": hood, "made": int(time.time()),
                            **({"scene": scene} if scene else ({"scene": old["scene"]} if old and old.get("scene") else {}))})
            os.makedirs(self.root, exist_ok=True)
            safefile.write_json(self._kept_path(), kept[:self.MAX_KEPT])
        return {"id": pid}

    def kept(self, hood, guid):
        if not re.fullmatch(r"[0-9a-f]{8}", guid or ""):
            raise Bad("that Sim isn't one the Studio knows")
        return {"kept": [k for k in self._kept() if k.get("hood") == hood and guid in (k.get("guids") or [])]}

    def unkeep(self, pid, guid, hood=None):
        """Takes a kept picture off one Sim's page (off everyone's when it was only theirs); returns it, for Undo.
        hood (0.22): only that neighbourhood's entry (a Sim with the same ID elsewhere keeps theirs)."""
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid) or not re.fullmatch(r"[0-9a-f]{8}", guid or ""):
            raise Bad("that picture isn't one the Studio knows")
        with _lock:
            kept, was = self._kept(strict=True), None
            for k in kept:
                if k["id"] == pid and guid in k.get("guids", []) and (hood is None or k.get("hood") == hood):
                    was = dict(k)
                    k["guids"] = [g for g in k["guids"] if g != guid]
            if was:   # (0.74: nothing found, nothing written)
                safefile.write_json(self._kept_path(), [k for k in kept if k.get("guids")])
        if not was:
            raise Bad("that picture isn't kept with them any more")
        return {"was": was}

    def rekeep(self, entry):
        """Undo of unkeep: the Sim back on that picture's list."""
        if not isinstance(entry, dict):
            raise Bad("that picture isn't one the Studio knows")
        pid, guids, hood = entry.get("id"), entry.get("guids"), entry.get("hood")
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid) or not os.path.isfile(os.path.join(self.root, "pictures", pid + ".jpg")):
            raise Bad("that picture isn't there any more")
        if not isinstance(guids, list) or not all(isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g) for g in guids) or not guids:
            raise Bad("those Sims aren't ones the Studio knows")
        with _lock:
            kept = self._kept(strict=True)
            have = next((k for k in kept if k["id"] == pid and k.get("hood") == hood), None)
            if have:
                have["guids"] = sorted(set(have["guids"]) | set(guids))
            else:
                sc = entry.get("scene")   # (0.33: Undo keeps the scene it came from)
                kept.insert(0, {"id": pid, "guids": sorted(set(guids)), "hood": _text(hood, 200, r"[^\x00-\x1f]*"), "made": int(time.time()),
                                **({"scene": sc} if isinstance(sc, str) and re.fullmatch(r"[0-9a-f]{16}", sc) else {})})
            safefile.write_json(self._kept_path(), kept[:self.MAX_KEPT])
        return {"id": pid}

    # The player's own sounds (step 9): [{id, name, ext, made}] in <data>/studio/sounds.json, the files beside it
    MAX_SOUNDS = 200

    def _sounds_path(self):
        return os.path.join(self.root, "sounds.json")

    def sounds(self, strict=False):
        got = self._list_file(self._sounds_path(), "the list of your sounds", strict)
        return {"sounds": [x for x in got if isinstance(x, dict) and re.fullmatch(r"[0-9a-f]{16}", str(x.get("id", "")))]}

    def save_sound(self, b64, name):
        from studio import sound
        if not isinstance(b64, str) or len(b64) > MAX_BODY * 3:
            raise Bad("that sound is too big")
        try:
            raw = base64.b64decode(b64, validate=True)
        except ValueError:
            raise Bad("that isn't a sound") from None
        if len(raw) > sound.MAX_OWN:
            raise Bad("it's bigger than about 3 MB")
        if len(raw) < 16:
            raise Bad("that isn't a sound")
        ext = next((e for e, _, test in sound.OWN_TYPES if test(raw)), None)
        if not ext:
            raise Bad("that isn't a sound the Studio can play (WAV, MP3, OGG, M4A or a recording)")
        sid = hashlib.sha256(raw).hexdigest()[:16]
        name = re.sub(r"[\x00-\x1f\x7f]+", " ", name if isinstance(name, str) else "").strip()[:80].strip() or "A sound"
        with _lock:
            have = [x for x in self.sounds(strict=True)["sounds"] if x["id"] != sid]   # (first: an unreadable list leaves no file behind)
            os.makedirs(os.path.join(self.root, "sounds"), exist_ok=True)
            path = os.path.join(self.root, "sounds", sid + "." + ext)
            if not os.path.isfile(path):
                safefile.write_bytes(path, raw)
            have.insert(0, {"id": sid, "name": name, "ext": ext, "made": int(time.time())})
            safefile.write_json(self._sounds_path(), have[:self.MAX_SOUNDS])
            for x in have[self.MAX_SOUNDS:]:   # (the oldest past the limit: their files go too)
                try:
                    os.remove(os.path.join(self.root, "sounds", x["id"] + "." + x.get("ext", "")))
                except (OSError, TypeError):
                    pass
        return {"id": sid, "name": name}

    def own_sound(self, sid):
        from studio import sound
        if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
            raise Bad("that sound isn't one the Studio knows")
        x = next((x for x in self.sounds()["sounds"] if x["id"] == sid), None)
        ext = x and x.get("ext")
        ctype = next((t for e, t, _ in sound.OWN_TYPES if e == ext), None)
        if not ctype:
            raise Bad("that sound isn't there any more")
        try:
            with open(os.path.join(self.root, "sounds", sid + "." + ext), "rb") as f:
                return ctype, f.read(sound.MAX_OWN + 1)
        except FileNotFoundError:
            raise Bad("that sound isn't there any more") from None

    # Photo Sims (step 11): [{id, name, sex, fit, tone, eye, brow, hair, made}] in <data>/studio/photosims.json
    MAX_PHOTO_SIMS = 200

    def photo_sims(self):
        got = self._photo_file()
        out = []
        for x in got if isinstance(got, list) else []:
            if not (isinstance(x, dict) and re.fullmatch(r"[0-9a-f]{16}", str(x.get("id", "")))):
                continue
            for y in (x, {k: v for k, v in x.items() if k not in PHOTO_OPTIONAL}):   # (0.72c: an extra the tables no longer know, e.g. a renamed make-up item: the Sim listed without it)
                try:
                    out.append(dict(_photo_spec(y), id=x["id"], made=int(x.get("made") or 0)))
                    break
                except (Bad, ValueError, TypeError):
                    continue   # (a damaged entry: left out, the rest listed; it stays in the file)
        return {"sims": out}

    def _photo_file(self, strict=False):
        """photosims.json's entries as stored (a list), for saving: entries that can't be listed now are kept as they are.
        strict (0.74): a file that's there but can't be read is refused rather than written over."""
        return self._list_file(os.path.join(self.root, "photosims.json"), "My photo Sims", strict)

    def migrate_photo_sims(self, planner):
        """(0.64) Photo Sims saved before 0.64 re-fitted onto the game's own face model (migrate_photo_fit), each once,
        with the file kept first as photosims-before-0.64[-n].json (a new copy only when something is to be changed).
        One that can't be matched within 0.5 mm at any point, or can't be read, stays as it was (still drawn the old
        way) and is marked so it isn't tried again. How many were moved. (0.72c) Only once the game's 3D files are
        read, and a failure of the game's files rather than of one entry leaves the rest to be tried next time; the
        fitting runs outside the Studio's lock, so saving a scene doesn't wait for it."""
        if planner.status() != "ready" or planner.game_faces() is None:
            return 0
        path = os.path.join(self.root, "photosims.json")
        with _lock:
            got = self._photo_file()
            todo = [dict(x) for x in got if isinstance(x, dict) and x.get("v") != PHOTO_SPEC and x.get("tried") != PHOTO_SPEC]
        if not todo:
            return 0
        done = {}   # id -> fit (moved) or None (kept on the old model)
        for x in todo:
            try:
                spec = _photo_spec(x)
            except (Bad, ValueError, TypeError) as e:   # (a damaged entry: it stays as it was)
                log.warning("Studio: photo Sim %s can't be read, so it stays on the old face model: %s", x.get("id"), e)
                done[x.get("id")] = None
                continue
            try:
                r = migrate_photo_fit(planner, spec)
            except Exception as e:   # noqa: BLE001 - the game's files or an odd install: the rest wait for next time
                log.warning("Studio: couldn't move photo Sim %s to the game's face model: %s", x.get("id"), e)
                break
            if r is None:
                break   # (the game's face files aren't read: the rest are tried next time)
            fit, worst = r
            done[x.get("id")] = fit if fit is not None and worst <= 0.5 else None
            if done[x.get("id")] is None:
                log.info("Studio: photo Sim %s kept on the old face model (%.2f mm apart)", x.get("id"), worst)
        if not done:
            return 0
        with _lock:   # (the file read again: a Sim saved meanwhile keeps what it was saved with)
            got, moved, changed = self._photo_file(), 0, False
            for x in got:
                if not isinstance(x, dict) or x.get("id") not in done or x.get("v") == PHOTO_SPEC or x.get("tried") == PHOTO_SPEC:
                    continue
                fit = done[x["id"]]
                if fit is not None:
                    x["fit"], x["v"] = fit, PHOTO_SPEC
                    x.pop("tried", None)
                    moved += 1
                else:
                    x["tried"] = PHOTO_SPEC
                changed = True
            if not changed:
                return 0
            try:   # (the file as it was, before anything in it changes; never over an older copy)
                import shutil
                keep, n = os.path.join(self.root, "photosims-before-0.64.json"), 1
                while os.path.exists(keep):
                    n += 1
                    keep = os.path.join(self.root, "photosims-before-0.64-%d.json" % n)
                shutil.copy2(path, keep)
            except OSError as e:
                log.warning("Studio: couldn't keep a copy of the photo Sims, so they weren't moved to the game's face model: %s", e)
                return 0
            try:
                safefile.write_json(path, got)
            except OSError as e:
                log.warning("Studio: couldn't save the photo Sims moved to the game's face model: %s", e)
                return 0
            return moved

    def photo_sim(self, pid):
        x = next((x for x in self.photo_sims()["sims"] if x["id"] == pid), None) if isinstance(pid, str) else None
        if not x:
            raise Bad("that photo Sim isn't there any more")
        return x

    def save_photo_sim(self, spec, pid=None):
        spec = _photo_spec(spec)
        if pid is not None and not (isinstance(pid, str) and re.fullmatch(r"[0-9a-f]{16}", pid)):
            raise Bad("that photo Sim isn't one the Studio knows")
        with _lock:
            have = self._photo_file(strict=True)
            same = lambda x: isinstance(x, dict) and pid is not None and x.get("id") == pid
            if not any(same(x) for x in have) and len(have) >= self.MAX_PHOTO_SIMS:
                raise Bad("there are 200 photo Sims already; remove some first")
            was = next((x for x in have if same(x)), None)
            if was and was.get("tried") == PHOTO_SPEC and spec.get("v") != PHOTO_SPEC:
                spec = dict(spec, tried=PHOTO_SPEC)   # (0.72c: one that couldn't be moved to the game's model isn't tried again on every save)
            pid = pid or secrets.token_hex(8)
            have = [x for x in have if not same(x)]
            have.insert(0, dict(spec, id=pid, made=int(time.time())))
            os.makedirs(self.root, exist_ok=True)
            safefile.write_json(os.path.join(self.root, "photosims.json"), have)
        return {"id": pid}

    def delete_photo_sim(self, pid):
        with _lock:
            have = self.photo_sims()["sims"]
            was = next((x for x in have if x["id"] == pid), None)
            if not was:
                raise Bad("that photo Sim isn't there any more")
            safefile.write_json(os.path.join(self.root, "photosims.json"), [x for x in self._photo_file(strict=True) if not (isinstance(x, dict) and x.get("id") == pid)])
        return {"was": was}

    # Saved poses (step 3): [{id, name, bones: [names], pose: {q, t}}] in <data>/studio/poses.json. A pose fits a Sim
    # whose skeleton has the same bones (one age group); the page only offers those.
    MAX_POSES = 300   # (about 24 kB each: the file stays well under POSES_FILE)
    POSES_FILE = 16_000_000

    def _poses_path(self):
        return os.path.join(self.root, "poses.json")

    def poses(self):
        try:
            doc = self._read(self._poses_path(), self.POSES_FILE)
        except Bad as e:
            return {"poses": [], "error": f"Couldn't read the saved poses: {e}."}
        out = []
        for p in (doc or {}).get("poses", []) if isinstance(doc, dict) else []:
            try:
                out.append(self._check_pose(p))
            except (Bad, TypeError, ValueError, OverflowError):
                continue   # (one damaged pose is left out; the rest carry on)
        return {"poses": out}

    @staticmethod
    def _check_pose(p):
        p = _dict(p, ("id", "name", "bones", "pose"), "pose")
        bones = p.get("bones")
        if not isinstance(bones, list) or not 0 < len(bones) <= MAX_BONES or not all(isinstance(b, str) and re.fullmatch(r"[A-Za-z0-9_]{1,40}", b) for b in bones):
            raise Bad("that pose isn't what the Studio writes")
        pose = _pose(p.get("pose"))
        if len(pose["q"]) != len(bones):
            raise Bad("that pose isn't what the Studio writes")
        name = _text(p.get("name"), NAME_LEN).strip()
        if not name:
            raise Bad("give the pose a name")
        return {"id": _text(p.get("id"), 16, r"[0-9a-f]{16}"), "name": name, "bones": bones, "pose": pose}

    def save_pose(self, p):
        if not isinstance(p, dict):
            raise Bad("that pose isn't what the Studio writes")
        p = self._check_pose({**p, "id": secrets.token_hex(8)})
        with _lock:
            os.makedirs(self.root, exist_ok=True)
            got = self.poses()
            if got.get("error"):   # (never write over a file that couldn't be read: that would lose every pose in it)
                raise Bad("the saved poses couldn't be read, so nothing was saved (the file is kept as it is)")
            have = got["poses"]
            if len(have) >= self.MAX_POSES:
                raise Bad(f"there are already {self.MAX_POSES} saved poses; delete some first")
            safefile.write_json(self._poses_path(), {"poses": have + [p]}, ensure_ascii=False, separators=(",", ":"))
        return {"id": p["id"]}

    def delete_pose(self, pid):
        with _lock:
            got = self.poses()
            if got.get("error"):
                raise Bad("the saved poses couldn't be read")
            have = got["poses"]
            keep = [p for p in have if p["id"] != pid]
            if len(keep) == len(have):
                raise Bad("that pose isn't there any more")
            safefile.write_json(self._poses_path(), {"poses": keep}, ensure_ascii=False, separators=(",", ":"))
        return {"ok": True, "pose": next(p for p in have if p["id"] == pid)}

    # (0.25) what Help's About Studio lists: each part of the Studio's data folder
    USAGE_PARTS = (("scenes", "Saved scenes"), ("removed", "Deleted scenes kept for Undo"), ("autosave.json", "The scene kept as you left it"),
                   ("pictures", "Pictures (backgrounds and kept pictures)"), ("sounds", "Your sounds"), ("videos", "Videos from links and copied movements"),
                   ("musicvideos", "Music videos (their song, movement and finished video)"),
                   ("edits", "Videos from the video editor (their clips and finished video)"))

    def usage(self):
        """{"total": bytes, "parts": [[key, label, bytes], ...]} the Studio keeps in the data folder; anything else
        (poses, photo Sims, lists) counted as "Poses, photo Sims and lists"."""
        def size(path):
            if os.path.isfile(path):
                return os.path.getsize(path)
            n = 0
            for d, _, fs in os.walk(path):
                for f in fs:
                    try:
                        n += os.path.getsize(os.path.join(d, f))
                    except OSError:
                        pass
            return n
        total = size(self.root) if os.path.isdir(self.root) else 0
        parts = [[k, label, size(os.path.join(self.root, k))] for k, label in self.USAGE_PARTS]
        parts.append(["other", "Poses, photo Sims and lists", max(0, total - sum(p[2] for p in parts))])
        return {"total": total, "parts": parts}

    def clear(self, what, keep=()):
        """(0.25) Help's Clear buttons: "removed" (deleted scenes kept for Undo), "autosave", "pictures" (those nothing
        names any more) or "videos" (fetched from links). Only ever inside <data>/studio. How many files went."""
        if what not in ("removed", "autosave", "pictures", "videos"):
            raise Bad("that isn't something Studio can clear")
        gone = 0
        with _lock:
            if what == "autosave":
                path = os.path.join(self.root, "autosave.json")
                if os.path.isfile(path):
                    os.remove(path)
                    gone = 1
            elif what == "pictures":
                ids = {k for k in (keep if isinstance(keep, list) else []) if isinstance(k, str) and re.fullmatch(r"[0-9a-f]{16}", k)}
                gone = self._prune_pictures(os.path.join(self.root, "pictures"), ids, spare=0, at_least=0, newer=3600)
            else:
                folder = os.path.join(self.root, what)
                pat = r"[0-9a-f]{16}\.json" if what == "removed" else r"[0-9a-f]{16}\.(mp4|webm)"
                for sub in ("musicvideos", "edits"):   # (0.75: music videos moved aside; 1.07: videos deleted in the editor)
                    if what == "removed" and os.path.isdir(os.path.join(folder, sub)):
                        for f in os.listdir(os.path.join(folder, sub)):
                            if re.fullmatch(r"[0-9a-f]{16}", f):
                                shutil.rmtree(os.path.join(folder, sub, f), ignore_errors=True)
                                gone += 1
                for f in (os.listdir(folder) if os.path.isdir(folder) else []):
                    if re.fullmatch(pat, f):
                        try:
                            os.remove(os.path.join(folder, f))
                            gone += 1
                        except OSError:
                            pass
        return {"gone": gone, "usage": self.usage()}


# ---------------------------------------------------------------- requests
WHATS_NEW = [
    ["0.1", ["Studio: Faces, Babies and Scene in one place, on the D key.",
             "Scene fills the window: Sims and furniture listed on the left, what's selected on the right.",
             "Save a scene and open it again later; the Studio also keeps your work every few seconds.",
             "Redo (Ctrl+Y) beside Undo."]],
    ["0.2", ["Your own picture or a lot's picture behind the Sims, or the colour of Nightlife's photo booth backdrop.",
             "Framing guides for pictures: square, 4:5, 16:9 and 9:16, with a rule-of-thirds grid.",
             "Pose from the keyboard: Tab to a round handle, then the arrow keys (Shift for bigger steps)."]],
    ["0.3", ["Natural posing: joints stay within a body's range (a tick box allows more), and Joints turns any joint on its own with sliders.",
             "Mirror an arm, hand and leg to the other side, copy one Sim's pose to others, and a note when a pose would topple.",
             "Saved poses for each age group; outfits; lighting (daylight, sunset, night); face sliders; look at the camera or another Sim."]],
    ["0.4", ["Faster drawing: Sims are posed on the graphics card, and adding or removing one no longer makes the whole picture again.",
             "Arrange several Sims: in a row, two rows, a half circle or a family portrait; everyone can look at the camera."]],
    ["0.5", ["Soft shadows on the floor under every Sim and piece, made the way the game makes its Sims' shadows.",
             "Any life stage: show a Sim younger or older, in their own clothes for that age if the game kept some, else the game's.",
             "Through the ages: one Sim at every life stage, side by side."]],
    ["0.6", ["Group poses: family portrait, wedding, team photo and party, each Sim in a body pose of their own.",
             "Sims who have died can join a scene as ghosts, in the colour for how they died, or as they were in life.",
             "Pets join Scene: their body poses, head and paws to drag, every joint down to the tail.",
             "Faces and Babies draw all their faces through one 3D view, so a big family never goes blank."]],
    ["0.7", ["Every piece of furniture comes in the game's other styles: choose one under Style.",
             "A dining set: a table with a chair at each side.",
             "A room behind your Sims, with the game's own floors and wallpaper."]],
    ["0.8", ["More to do on furniture: legs crossed, dozing, knitting, lounging or napping on a sofa, eating at the table.",
             "In bed: watching TV, listening to music, asleep on one side, and relaxing with the hands resting.",
             "Warming hands by the fire, under Body pose."]],
    ["0.9", ["Babies: Open in Scene brings both parents and their possible child, to pose together.",
             "Show the child at any age, every age side by side, or roll another child without moving anyone else."]],
    ["0.10", ["Animate: give Sims poses at moments on a timeline and Scene moves them smoothly from one to the next.",
              "Play it once or round and round, with Sims breathing and blinking, or record it as a video."]],
    ["0.11", ["Poses, dances and moves: the game's own, from the photo booth and Create-a-Sim to rave dancing and cheering.",
              "Choose one to play it, then Hold this moment to keep that pose and change it by hand."]],
    ["0.12", ["Couple poses the right way round: an arm round the shoulder or a kiss on the cheek now reaches the other Sim.",
              "Easier posing: quick poses for the arms, legs and head, Mirror as you pose, and handles with Select and move too."]],
    ["0.13", ["Photo: choose the size (up to 4K or your own height) and PNG or JPG, and keep it on the Sims' pages.",
              "Camera effects: warm, cool, black and white, old photo, bloom, vignette, film grain and letterbox.",
              "Captions and speech or thought bubbles; camera points on the timeline; Record one loop of what's playing."]],
    ["0.14", ["Sound: give a Sim one of the game's voices, music or sound effects, or your own file or recording.",
              "Lip sync: their mouth moves with the sound while the timeline plays.",
              "Record a video keeps the sound too."]],
    ["0.15", ["Copy movement from a video: choose a video file, and a Sim moves as the person in it does.",
              "Up to 30 seconds and four people; choose the part, the speed and which Sim copies whom.",
              "The video plays beside the Sim while the timeline plays. Videos never leave your PC."]],
    ["0.16", ["A Sim from a photo: the game's own face sliders fitted to a face photo, with skin, eye and hair colour read from it.",
              "Change any slider or colour, save them in My photo Sims, and put them in a scene at any age.",
              "The photo isn't kept, and nothing is added to the game yet."]],
    ["0.17", ["Try on: any installed outfit or hairstyle on a Sim in Scene, the game's and your custom content.",
              "Custom content is listed first, with what the custom content checker found in its file.",
              "What they're wearing is kept with the scene; Their own puts their own clothes back."]],
    ["0.18", ["A lot as the backdrop: any lot of the neighbourhood around the scene, its ground, walls and roofs.",
              "Stand in front of the buildings, among them or in the middle of the lot, and turn the lot any way round.",
              "It's the lot as the neighbourhood view draws it; things on the lot come later."]],
    ["0.19", ["Videos and photos: a warning when Studio was updated while it was open, plain reasons when a file can't be played.",
              "Trim a video with a bar of its frames, and pick a person by clicking them; group and full-length photos find every face.",
              "People are followed more surely through crowds: each gets a close look, and their clothes tell them apart."]],
    ["0.20", ["Copy the camera's moves from a video too: its zooms and framing follow the dancer, cut for cut.",
              "When they turn, choose whether they turn or the camera goes round them; Studio suggests which from the background.",
              "The copied camera plays on the timeline and can be removed again."]],
    ["0.21", ["Pose any way round: click a part of the body, then drag its rings, or the ball inside to turn it any way.",
              "Every joint has sliders with number boxes, named for it (the head nods, tilts and turns); Reset joint and Same on the other side.",
              "Pin a hand or foot (P or a right-click) so it stays put; Shift or the wheel moves a hand nearer or further away."]],
    ["0.22", ["Mix Sims from every neighbourhood in one scene: Add a Sim and Add a household have a neighbourhood list.",
              "Two selected Sims get Their child, even from two neighbourhoods; interactions work between them too.",
              "Faces and Babies have a neighbourhood list beside their tabs."]],
    ["0.23", ["A tidier Scene: the top bar is one row, with View and File menus.",
              "A selected Sim's settings are in four tabs: Pose, Face, Looks and Animate, with the joint sliders near the top.",
              "Plainer names, a shorter timeline bar with More for the rest, and three first steps along the top of the picture."]],
    ["0.24", ["Every feature checked: Photo saves a picture again (it had opened A Sim from a photo).",
              "Undo now takes back a first look, life stage, outfit or furniture style; a furniture style is saved with the scene.",
              "30 seconds of copied movement saves, a recording isn't lost when you change tab, and many smaller fixes."]],
    ["0.25", ["Help's About Studio shows how much room Studio's files take, with Clear for deleted scenes, unused pictures and videos.",
              "Studio checks there's room before saving a video or a 4K picture, and rests while its window is hidden.",
              "Clearer high contrast in Scene, and longer hints fold under More about this."]],
    ["0.26", ["Copy movement from a video now says how close it came: the average distance of each joint from the person's.",
              "It also counts joints held at their limits, limbs passing through the body and feet sliding, to measure the next improvements."]],
    ["0.27", ["Copied movement is steadier and truer: each person gets a closer look with a more accurate model, smoothed over the whole clip.",
              "Planted feet stay put and carry the Sim across the floor; joints ease into their limits; hands no longer pass through the body.",
              "Crouches and turns no longer kink the Sim's waist."]],
    ["0.28", ["Copy movement can copy hands and fingers too, and, if you tick it, the person's face.",
              "Arms held out towards the camera now reach out instead of folding back to the chest.",
              "The accuracy note says how much of the clip showed the hands and face clearly."]],
    ["0.29", ["Copied dances match the video more closely: arms, legs and hips follow what the picture shows.",
              "With several people, each keeps their own number instead of jumping to whoever is next to them; Swap from here fixes any that still do.",
              "Cuts in an edited video are found as soon as it opens, and can be added or taken away; each shot is followed on its own.",
              "Finding the people can carry on in the background while you work.",
              "Arms and legs out of the picture stay as they were last seen instead of flailing."]],
    ["0.30", ["Sims' eyes move the way the game moves them: they follow a copied face's gaze and look at what the Sim looks at.",
              "Copied heads nod and turn as the person's do, and with the face copied they follow the face exactly.",
              "Copy movement takes a photo too: each Sim takes the pose of the person you choose.",
              "Move like a Sims 2 animation: an option that copies a dance pose to pose, as the game's own animations move.",
              "Copied movement plays back more smoothly, and a blurry start no longer turns the Sim sideways."]],
    ["0.31", ["Someone walking towards or away from the camera now comes forward or goes back, instead of walking on the spot.",
              "Several people copied together are placed as they stand in the video or photo.",
              "Copied Sims are much steadier: no more twitching wrists, sudden jumps or leaning.",
              "A person's number no longer jumps to someone next to them."]],
    ["0.32", ["Copy movement can use the capture helper, where it's set up on this PC: a body fitted by the graphics card, more accurate, above all in depth.",
              "Copy the lighting too: the scene is lit as the video or photo is, changing as the video does.",
              "Find the people starts at once, looking for cuts in just the part being used."]],
    ["0.33", ["A Quality choice in the View menu: Auto steps down by itself if playing can't keep up.",
              "Videos are recorded as MP4 where your browser can, which every phone and editor plays.",
              "Their babies in 3D, from a couple in Relationships.",
              "A picture kept on a Sim's page opens the scene it came from."]],
    ["0.34", ["One movement after another: copy another video for a Sim and choose Put this after it; each one flows into the next."]],
    ["0.35", ["Finding the people in a video is about twice as quick, and the page stays responsive while it works.",
              "People half out of the picture at the sides are followed far more often.",
              "Add a household offers each couple with their children, set out as a family.",
              "Keep, and add another: a possible child stays while another is rolled beside them.",
              "A piece of furniture lists who's on it."]],
    ["0.36", ["Interactions with children and toddlers: a hug, a tickle, peekaboo, a clapping game and more, from the game's own.",
              "Children sit and lie on furniture in the right place.",
              "A pet's back paws have handles to move the legs.",
              "Story pages: collect shots from Photo and save them as one page with captions."]],
    ["0.37", ["Carry a toddler, snuggle them or toss them in the air, the game's own way.",
              "Interactions with pets: praise, scold, yell at, rub their belly, play rough, play dead.",
              "Possible children from Babies sit and lie on furniture too."]],
    ["0.38", ["The photo booth's twelve poses for two, and playing in bed, as interactions.",
              "On furniture: bouncing on the sofa, lounging with the remote, laughing at TV in bed.",
              "Held hands in more interactions reach the other Sim, as in the slow dance and the photo booth."]],
    ["0.39", ["Your pose packs: poses and animations in your Downloads folder are in the poses list.",
              "Put it on the timeline: a pose, dance or move becomes timeline poses you can change."]],
    ["0.40", ["Our own dances, not the game's: Floss, Macarena steps, YMCA and the Robot, as timeline poses you can change."]],
    ["0.41", ["The whole fight: Grapple and Tackle, and a Headlock whose arms reach round the other Sim, all kept above the floor."]],
    ["0.42", ["The Studio menu beside the side bar shows in full, instead of being cut off at the side bar's edge."]],
    ["0.43", ["Add furniture has a sectional sofa, in the game's diner or sporty style: four pieces joined into one long sofa."]],
    ["0.44", ["Furniture from your Downloads: custom sofas, chairs and beds with seats are in Add furniture, and Sims can use them."]],
    ["0.45", ["Scene opens in a Studio window of its own, beside the tracker; Faces and Babies stay in the tracker's window."]],
    ["0.46", ["A Sim can hold something: a phone, a rose, a bouquet, a guitar and more of the game's own, in either hand. It's on the Pose tab, under Holding."]],
    ["0.47", ["Music for the whole scene: the game's music or your own, under everyone's sounds, with its own volume. It's in the Scene settings when nothing is selected.",
              "The video a movement was copied from is kept with the scene, so it plays beside the Sim again next time."]],
    ["0.48", ["A Sim from a photo can have the hairstyle closest to the photo's: Find the closest to the photo compares every installed hairstyle, your Downloads' too, and offers the five nearest."]],
    ["0.49", ["A photo Sim can keep their photo (off unless you tick it), so later you can change them from it: fit the face again or look for the closest hairstyle."]],
    ["0.50", ["A photo Sim can wear the clothes closest to the photo's: Find the closest to the photo, under Clothes, compares the colours and how much of the arms and legs every installed outfit covers."]],
    ["0.51", ["Looking for cuts is much quicker for MP4 videos (a 3-minute music video in a few seconds) and checks every frame.",
              "Flashes, strobes and changes of light are no longer taken for cuts, and cuts into or out of dark shots are found."]],
    ["0.52", ["Pick who to follow: click the person you want in each shot, and the movement keeps to them across cuts and swaps. Afterwards it shows the moments it wasn't sure of, to click them there too."]],
    ["0.53", ["The capture helper follows the person you picked too, shot by shot, instead of whoever it saw most."]],
    ["0.54", ["Smooth and fix, for a copied movement: steadier, still where they stand still, on the floor and never through it, planted feet kept still, with before and after figures. Undo puts it back."]],
    ["0.55", ["A copied movement faces the camera the way the person faces it in every shot, and a camera that follows them keeps the Sim in view instead of letting them wander off."]],
    ["0.56", ["A Sim shown at another life stage keeps their own skin tone, eyes and brows, and aliens stay green at every age."]],
    ["0.57", ["Behind the scenes: a measuring run that takes a photo all the way to a dancing Sim and scores every step, so each version can show what got better."]],
    ["0.58", ["Copy movement looks again, more carefully, at moments that can't be right, and a click to pick someone now counts from the moment you clicked, which follows them better after a cut.",
              "When the person leaves the picture for good, the Sim eases back to a relaxed stance instead of holding a guessed pose."]],
    ["0.59", ["Copy movement checks which way someone faces against their face, so a person with their back to the camera is no longer copied facing it, and a body seen upright no longer leans far back."]],
    ["0.60", ["The capture helper no longer stops on dark videos: where it can't follow the camera, it treats the camera as still and carries on."]],
    ["0.61", ["Hands are found more often in fast moves.", "Smooth and fix is suggested when a copied movement shakes, turns around or sinks into the floor."]],
    ["0.62", ["Photo Sims look more like the photo: the face is checked and adjusted a few times.", "Hair colour is read from the whole of the hair, so short and tied-back hair no longer comes out red."]],
    ["0.63", ["Photo Sims look much more like the photo: after the first fit, the Studio tries over a hundred small face changes and keeps the ones a face recogniser finds more alike.",
              "Men made from a photo can have stubble, a beard, a goatee or a moustache."]],
    ["0.75", ["Make a music video (File menu): choose a song's video, click each performer once, and Studio finds them in every shot and copies them onto your Sims.",
              "Studio asks only where it isn't sure who someone is.",
              "A whole song is copied in parts and kept as it goes, so you can stop and carry on later.",
              "The finished video is an MP4 at 720 or 1080 lines, with the song's own sound."]],
    ["0.76", ["Put a song in the game (File menu): your own MP3 or WAV on one of the game's radio stations, with Undo.",
              "A photo Sim can be put in the game from their dialog, with the steps to find them in Create-a-Sim's Sim Bin."]],
    ["0.77", ["Recolour hair or clothes for the game (File menu): a photo Sim's hairstyle or clothes in your own colour, to pick in Create-a-Sim, with Undo.",
              "From a photo Sim's dialog, their hair or clothes in the photo's own colours."]],
    ["0.78", ["The tracker's custom content check gains Look inside every file: every texture, mesh and animation in Downloads is read for damage the game doesn't check."]],
    ["0.79", ["Add from Mod The Sims (File menu): paste a page's address, tick the downloads you want, and the tracker gets them, checks them and puts them in Downloads, with Undo."]],
    ["0.80", ["What the tracker put in the game (File menu): every photo Sim, song and recolour Studio added, each with Undo."]],
    ["0.81", ["Music videos: in a long shot, Sims carry on across the floor instead of starting again every 24 seconds.",
              "The camera follows the performer who stands out most in each shot, not the first one cast."]],
    ["0.82", ["Pets' faces move in their interactions with Sims, as the game moves them: eyes, brows, smiles and growls."]],
    ["0.83", ["A lot now shows the things on it: the game's own furniture, windows, fences and plants where they stand, in their colours.",
              "Things on the lot can be switched off in the lot box, for a quicker, plainer backdrop."]],
    ["0.84", ["Sims can talk in the game's own voices: Their voice, in a Sim's sound, picks lines by mood, or a run of them for a few seconds."]],
    ["0.85", ["Walk round a lot: its own floors, walls cut away or down, each storey to stand on, and double-click to move there.",
              "Things on a lot can be made scene pieces for Sims to sit or lie on, or taken away and put back.",
              "Add who lives here brings in the household on the lot, and visitors the Live link sees there.",
              "Follow the selected Sim, in View, keeps the camera on them."]],
    ["0.86", ["Music videos: in each shot the Sims stand as the dancers do, across the picture and nearer or further, instead of where they were placed in the scene.",
              "The camera keeps its distance when a performer crouches or bends, and close-ups are framed more steadily.",
              "Legs hidden below the picture or behind black bars are no longer copied as a crouch or a sit."]],
    ["0.87", ["A lot's ground, wallpapers, roofs and fences are drawn with the game's own textures at full size.",
              "The ground shows its painted grass, dirt and paths, laid as the game lays them.",
              "Furniture and the things on a lot use their full-size textures too, so close-ups stay sharp."]],
    ["0.88", ["Houses without a pool stand at their right height: their walls were a storey too high.",
              "Roofs have their ridge caps, hips and valleys, and walls stop under the roof instead of showing through it.",
              "A foundation's brick sides are drawn with the game's own brick."]],
    ["0.89", ["Copied hands look more natural: their fingers take the game's own hand shapes, blended, and rest when the hand can't be seen.",
              "Wrists follow the dancer's palm more closely and stay within the bends the game's own dances use.",
              "Someone sitting on a chair in the video now sits, instead of standing with bent knees.",
              "Music videos with Move like a Sims 2 animation: the poses land on the song's beat."]],
    ["0.90", ["Move like a Sims 2 animation: hands hold each shape for at least a second and ease into the next, as the game's dances do.",
              "Seated Sims rest their thighs at the game's own slight slope."]],
    ["0.91", ["Knitting draws the game's needles and yarn in the Sim's hands, held where the game holds them.",
              "Eating from a bowl draws the spoon in the hand and the bowl of cereal on the table.",
              "Eating and dozing sit down on the chair: before, the Sim stood in front of it."]],
    ["0.92", ["Move like a Sims 2 animation now dances in the game's own moves: each move is matched to the closest part of a game dance and blended towards it.",
              "The dancer's rhythm and direction stay, and moves the game has nothing like stay the dancer's own."]],
    ["0.93", ["Sims on furniture rest their hands where the game puts them: on their thighs, belly, hip or under the head.",
              "The bowl only appears when a dining table is in front of the Sim.",
              "Scenes saved with someone eating or dozing standing up now sit them down."]],
    ["0.94", ["Pets have expressions: happy, sad, whining, growling, howling, hissing, yawning and asleep, as each kind of pet makes them in the game.",
              "The close-up now frames a pet's face, from a kitten to a large dog."]],
    ["0.95", ["Dancing in the game's moves also uses each game dance mirrored, so a dancer leading with their left arm finds a match.",
              "Partner dances (couples rave, slow dance) are matched too, and each game move is played a little faster or slower to keep the dancer's timing."]],
    ["0.96", ["Babies can be added to a scene: lying awake, asleep or crying, as the game's babies lie.",
              "A teen or older can carry a baby, hold and bounce them, nuzzle them, pat their back or bounce them in the air, with the game's own animations.",
              "Two portrait poses hold a baby in the left or right arm."]],
    ["0.97", ["Sims can pick up pets: hug a cat or toss them in the air, and hold, snuggle, tickle or toss a puppy or kitten, with the game's own animations."]],
    ["0.98", ["Puppies and kittens can be picked up and put down, stroked and shaken playfully in a Sim's arms."]],
    ["0.99", ["A fat or pregnant Sim's hands rest on their own belly and hips when lying in bed or lounging, as in the game."]],
    ["1.00", ["Two people dancing close together in a video can dance one of the game's partner dances as a couple, in step, where its moves fit them both.",
              "Couples rave's moves are now among the game's dances matched, and the Shoulder shake dance is no longer called \"Shoulders hake\"."]],
    ["1.01", ["Teens stand up straight in their own poses: they were drawn with bent knees. Some adult poses and dances are fixed the same way."]],
    ["1.02", ["In a music video, a Sim no longer snaps round where a long shot runs on from one part of the copy to the next: they carry on facing the way they were."]],
    ["1.03", ["Two people dancing as a couple share more of the game's partner dance moves, and making them no longer holds up the page or the Stop button.",
              "In a music video, a Sim copied without moving across the floor no longer jumps back to their place partway through a long shot."]],
    ["1.07", ["Videos, in the side bar: put Scene clips, music videos, your own video files, pictures, titles and music together, and save one video.",
              "Your own MP4 and MOV videos go into a video too, phone videos either way up.",
              "Music videos can blend each shot into the next with a short cross-fade instead of a straight cut."]],
]


_sound_pkgs = {"at": 0.0, "pkgs": []}


# ---------------------------------------------------------------- a Sim from a photo (step 11)
# The face: Create-a-Sim's own sliders (the game's "uumod" shapes, the tracker's face basis), fitted in the page's
# photo to the points MediaPipe's Face Landmarker finds, each within its range. Drawn by the same code as Babies'
# parents (face3d's _parent_face) from a made-up parent record: no save file, nothing written to the game.
PHOTO_EYES = ("dkbrown", "dkblue", "ltblue", "green", "gray")
PHOTO_HAIR = ("black", "brown", "blond", "red")
PHOTO_BROWS = ("combed", "bushy", "tweased")   # (the install spells it "tweased")
# (0.63) facial hair painted on the face, as Create-a-Sim's: the texture's name less its colour ("uuface-stubble2" ->
# "uuface-stubble2-brown"), on men, adults and elders only
PHOTO_BEARDS = ("", "uuface-stubble1", "uuface-stubble2", "uuface-stubble3", "uuface-stubble4", "uuface-beard", "uuface-goatee",
                "uuface-mustache")
# (not the "um..." soul patch, wispy beard or thin moustache: those textures are drawn on the game's beard meshes, laid
# out differently, so painted on the face they show as a dark patch)
_MAKEUP = {}


def photo_makeup():
    """(0.70, B7) The game's make-up a photo Sim can wear (studio/web/makeup.json, tools/make_makeup_table.py):
    {kind: {texture: item}}, read once; {} if missing."""
    if "d" not in _MAKEUP:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "makeup.json"), encoding="utf-8") as f:
                _MAKEUP["d"] = {k: {i["tex"]: i for i in v["items"]} for k, v in json.load(f)["kinds"].items()}
        except (OSError, ValueError, KeyError, TypeError):
            _MAKEUP["d"] = {}
    return _MAKEUP["d"]


def _photo_makeup(v):
    """A photo Sim's make-up, checked: {kind: texture}, each one of the game's for that kind."""
    if v in (None, {}):
        return {}
    table = photo_makeup()
    if not isinstance(v, dict) or len(v) > len(table) or any(k not in table or v[k] not in table[k] for k in v):
        raise Bad("that photo Sim isn't what the Studio writes")
    return dict(v)


# ---- (0.70c, B8) glasses and jewellery: the game's own, from studio/web/accessories.json (tools/make_accessory_table.py)
_ACC = {}
ACC_MENUS = ("glasses", "earrings", "nose")
ACC_INDEX_VERSION = 1


def photo_accessories():
    """{"looks": {menu: {look: {"name", "at": {"3f": [item, ...]}}}}, "items": {item: {"mesh", "mask", "mats"}}}, read
    once; empty menus if the file is missing."""
    if "d" not in _ACC:
        try:
            with open(os.path.join(WEB, "accessories.json"), encoding="utf-8") as f:
                d = json.load(f)
            _ACC["d"] = {"looks": {m: d["looks"].get(m, {}) for m in ACC_MENUS}, "items": d["items"]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _ACC["d"] = {"looks": {m: {} for m in ACC_MENUS}, "items": {}}
    return _ACC["d"]


def _photo_acc(v):
    """A photo Sim's glasses and jewellery, checked: {menu: look}, each one of the table's."""
    if v in (None, {}):
        return {}
    looks = photo_accessories()["looks"]
    if not isinstance(v, dict) or any(k not in looks or not isinstance(x, str) or x not in looks[k] for k, x in v.items()):
        raise Bad("that photo Sim isn't what the Studio writes")
    return dict(v)


def _acc_index(planner):
    """Where the game keeps its glasses' and jewellery's meshes and textures ({"gmdc": {name: [path, off, size, comp]},
    "tex": {...}}): the tracker's own index leaves them out, so the game's 3D packages are looked through once (about
    10 s) and the answer kept in the data folder until those packages change."""
    import face3d
    got = planner.__dict__.get("_acc_index")
    if got is not None:
        return got
    idx = planner.install.idx
    cc_from = idx.get("cc_from", len(idx["pkgs"]))
    pkgs = [p for p in idx["pkgs"][:cc_from] if any(os.sep + d + os.sep in p.lower() for d in ("sims3d", "3d", "textures"))]
    sig = []
    for p in pkgs:
        try:
            st = os.stat(p)
            sig.append([p, st.st_size, int(st.st_mtime)])
        except OSError:
            continue
    path = os.path.join(os.path.dirname(planner.rig_file), "studio", "studio_accessories.json")   # (0.72c: in Studio's own folder)
    try:
        with open(path, encoding="utf-8") as f:
            kept = json.load(f)
        if kept.get("version") == ACC_INDEX_VERSION and kept.get("sig") == sig:
            planner._acc_index = kept
            return kept
    except (OSError, ValueError, AttributeError):
        pass
    found = face3d._scan_packages([(p, False) for p, _, _ in sig], keep=(r"acc", r"acc"))
    out = {"version": ACC_INDEX_VERSION, "sig": sig, "gmdc": {}, "tex": {}}
    for p, f in found.items():
        for kind in ("gmdc", "tex"):
            for name, loc in f[kind].items():
                out[kind][name] = [p] + list(loc[1:])   # (a later pack's copy wins, as in the tracker's index)
    try:
        import safefile
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safefile.write_json(path, out)
    except Exception as e:  # noqa: BLE001 - kept for this run only; looked through again next time
        log.info("Studio: the glasses list couldn't be kept: %s", e)
    planner._acc_index = out
    return out


def _acc_mesh(planner, name):
    import face3d
    cache = planner.__dict__.setdefault("_acc_meshes", {})
    if name not in cache:
        loc = _acc_index(planner)["gmdc"].get(name.lower() + "_tslocator_gmdc")
        m = planner.model.mesh(name)   # (the masks are in the tracker's own index)
        if not m and loc:
            m = face3d.Mesh(face3d.read_res(*loc))
        cache[name] = m
    return cache[name]


def _acc_anchors(mask):
    """The mask's anchor points: those whose colour's alpha is over half (the game's rule, STUDIO_DATA section 23)."""
    import face3d
    col = face3d.element(mask._g, 0xDB830795, "<4B") if mask else []
    return [p for p, c in zip(mask.v, col) if c[3] > 127] if mask and len(col) == len(mask.v) else []


def acc_bind(points, anchors, rest, now):
    """An accessory's points moved with the face the game's way (FUN_010ef6f0, STUDIO_DATA section 23): a point within
    0.1 mm of an anchor holds on (no anchors at all: every point does); one sitting on a face corner goes where that
    corner goes, another moves as its 3 nearest corners do on average; the rest move as their up to 5 nearest held
    points do. rest, now: the face's corners on the plain head and on this Sim's face (same order). anchors None: no
    mask, so the piece stays as it is on the head."""
    if anchors is None:
        return [list(p) for p in points]
    cells = {}
    for a in anchors:
        cells.setdefault(tuple(round(x / 1e-4) for x in a), []).append(a)
    near = lambda p: any(all(abs(x - y) <= 1e-4 for x, y in zip(p, a))   # noqa: E731
                         for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
                         for a in cells.get((round(p[0] / 1e-4) + dx, round(p[1] / 1e-4) + dy, round(p[2] / 1e-4) + dz), ()))
    held = [k for k, p in enumerate(points) if not anchors or near(p)]
    move = {}
    for k in held:
        p = points[k]
        d2 = sorted((sum((x - y) ** 2 for x, y in zip(p, r)), j) for j, r in enumerate(rest))
        if d2[0][0] < 1e-6:
            j = d2[0][1]
            move[k] = [b - a for a, b in zip(rest[j], now[j])]
        else:
            js = [j for _, j in d2[:3]]
            move[k] = [sum(now[j][i] - rest[j][i] for j in js) / len(js) for i in range(3)]
    out = []
    for k, p in enumerate(points):
        if k in move:
            m = move[k]
        elif held:
            ks = [h for _, h in sorted((sum((x - y) ** 2 for x, y in zip(p, points[h])), h) for h in held)[:5]]
            m = [sum(move[h][i] for h in ks) / len(ks) for i in range(3)]
        else:
            m = (0.0, 0.0, 0.0)
        out.append([x + y for x, y in zip(p, m)])
    return out


def acc_extras(planner, acc, sex, stage):
    """face3d's P["extras"] for a photo Sim's glasses and jewellery ({menu: look}): a function (href, V, age) giving
    each item as a hair piece, fitted to the face V (the plain head href's corners moved), drawn with its own
    textures, or a plain colour where the game's material has none (lenses and most jewellery, see-through where
    it is). Items the game hasn't got for that life stage are left out."""
    import face3d
    table = photo_accessories()

    def extras(href, V, age):
        at = "%d%s" % (age if age in (1, 2, 3, 4) else stage, sex)
        out = []
        for menu in ACC_MENUS:
            look = table["looks"][menu].get(acc.get(menu) or "")
            for name in (look or {}).get("at", {}).get(at, []):
                item = table["items"].get(name)
                try:
                    out += _acc_pieces(planner, item, href, V)
                except Exception as e:  # noqa: BLE001 - one odd item is left out, the face still shows
                    log.info("Studio: %s isn't drawn: %s", name, e)
        return out
    return extras


def _acc_pieces(planner, item, href, V):
    import face3d
    hm = _acc_mesh(planner, item["mesh"]) if item else None
    if not (hm and hm.v and hm.uv):
        raise ValueError("its mesh isn't in the game")
    anchors = _acc_anchors(_acc_mesh(planner, item["mask"])) if item.get("mask") else None
    moved = acc_bind(hm.v, anchors, href.v, V) if len(V) == len(href.v) else [list(p) for p in hm.v]
    mats, first = {}, None
    for g, (tex, blend, alpha, rgb) in item["mats"].items():
        name = tex or "plain:%02x%02x%02x%02x" % (*(max(0, min(255, round(255 * c))) for c in rgb), max(0, min(255, round(255 * alpha))))
        mats[g.lower()] = (name, bool(blend), 0, False, "")
        first = first or name
    mesh = face3d.hair_json(hm, planner.__dict__.get("_turns"), mats, first, reshape=lambda v: moved)
    out = []
    for t, piece in [(first, mesh)] + mesh.pop("more", []):
        if not piece.get("tri"):
            continue
        tid = _acc_tex(planner, t)
        if tid:
            out.append({"mesh": piece, "tex": tid, "acc": True})
    return out


def _acc_tex(planner, name):
    """A texture id for the page: the game's own texture, or a plain colour ("plain:rrggbbaa")."""
    import face3d
    if name.startswith("plain:"):
        rgba = bytes.fromhex(name[6:])
        return planner._tid("h", "acc-plain-" + name[6:]) if planner._png(planner._tid("h", "acc-plain-" + name[6:]), lambda: (4, 4, 0, rgba * 16)) else None
    idx = _acc_index(planner)["tex"]

    def get(key):
        loc = idx.get(key)
        return face3d.read_res(*loc) if loc else planner.install.get("tex", key)
    tid = planner._tid("h", name)
    return tid if planner._png(tid, lambda: planner.tex._load(name, face3d.TEXTURE_SIZE, decode=False, get=get)) else None


SLIDER = r"uumod[a-z]{3,40}"
NOT_FITTED = ("uumodfat", "uumodteethonly", "uumodeyelashbigsmall", "uumodpinchorpullface", "uumodunderneckupdown")
# (0.63) the game's own range: every Create-a-Sim slider record in Skins.package ("facemodifier") has positivelimit 1.5
# and negativelimit -1.5, past the -1..1 the sliders were held to before. And the face templates Create-a-Sim starts
# from (face3d.ARCH, less the alien), each 0..1, mixed in as a Sim's face mixes them (face3d's project).
SLIDER_LIMIT = 1.5
TEMPLATES = ("Heart", "Cara", "Caus", "Cban", "Ccel", "Ceth", "Cind", "Cino", "Cmas", "Cmay", "Cmed", "Cper", "Cpla", "Cpol", "Csla", "Cteu",
             "Eafr", "Easi", "Ecer", "Eeas", "Eelf", "Eeng", "Emed", "Erus", "Este", "Etge")


def _fit_value(k, x):
    return round(_num(x, 0, 1), 4) if k in TEMPLATES else round(_num(x, -SLIDER_LIMIT, SLIDER_LIMIT), 4)


PHOTO_AGES = {"Child": 1, "Teen": 2, "Adult": 3, "Elder": 4}   # (0.67, B11: the ages a photo can show; young adults use the adult head)
PHOTO_OPTIONAL = ("makeup", "acc", "hshape", "body")   # (0.72c: a photo Sim's extras that hang on the game's tables; see Scenes.photo_sims)
PHOTO_SPEC = 2   # (0.64) the photo Sim format: 2 = slider values in Create-a-Sim's units and sign, drawn by the game's formula
# (0.64) New photo Sims fitted on the game's own face model (photo_fit) rather than the tracker's (photo_fit_tracker), and
# older ones moved to it. On since 0.64b (owner, 8 Dec), so the face Studio draws is one the game can make. Measured on
# the ten portraits at the switch, three seeds: SFace 0.267 -> 0.262, FaceNet 0.268 -> 0.256 (the tracker's model draws faces the
# game can't, such as ears up to twice Ear Size's reach); studio/STAGE_LEDGER.md tracks it being won back.
# S2T_STUDIO_GAME_FACES=0 brings back the 0.63 fit, for measuring only.
PHOTO_GAME_MODEL = os.environ.get("S2T_STUDIO_GAME_FACES", "1") != "0"
# (0.67, B3) The photo fit's prior from real Sims (photo_fit's prior): 0 is off. S2T_STUDIO_PRIOR sets it for measuring.
PHOTO_PRIOR = float(os.environ.get("S2T_STUDIO_PRIOR", "0") or 0)
PHOTO_RIDGE = float(os.environ.get("S2T_STUDIO_RIDGE", "0.02") or 0.02)   # (the plain hold, against the points' average weight)
_PRIOR = {}


def _face_prior():
    """{sex: {slider name: [mean, sd]}} from face_prior.json (tools/make_face_prior.py), read once; {} if missing."""
    if "d" not in _PRIOR:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_prior.json"), encoding="utf-8") as f:
                _PRIOR["d"] = {s: v["sliders"] for s, v in json.load(f)["sexes"].items()}
        except (OSError, ValueError, KeyError, TypeError):
            _PRIOR["d"] = {}
    return _PRIOR["d"]


def _photo_spec(v):
    """A photo Sim as the page sends it: {name, sex, fit {slider: -1..1}, tone 1-4, eye, brow, hair}."""
    v = _dict(v, ("name", "sex", "fit", "tone", "eye", "brow", "hair", "beard", "style", "sname", "outfit", "oname", "photo", "photos", "pick", "strength", "made", "id", "v", "tried", "age", "hshape", "makeup", "acc", "sims", "body", "fmt", "skin", "eyeg", "hairg", "cmk", "codes", "marks", "look", "agel", "xs"), "photo Sim")
    fit = v.get("fit") or {}
    if not isinstance(fit, dict) or len(fit) > 100 or any(not isinstance(k, str) or not (re.fullmatch(SLIDER, k) or k in TEMPLATES) for k in fit):
        raise Bad("that photo Sim's face isn't what the Studio writes")
    if v.get("sex") not in ("f", "m") or type(v.get("tone")) is not int or v.get("tone") not in (1, 2, 3, 4) or v.get("eye") not in PHOTO_EYES \
            or v.get("brow") not in PHOTO_BROWS or v.get("hair") not in PHOTO_HAIR or v.get("beard", "") not in PHOTO_BEARDS:
        raise Bad("that photo Sim isn't what the Studio writes")
    name = re.sub(r"[\x00-\x1f\x7f]+", " ", v.get("name") if isinstance(v.get("name"), str) else "").strip()[:60]
    return {"name": name or "A photo Sim", "sex": v["sex"], "fit": {k: _fit_value(k, x) for k, x in fit.items()},
            "tone": v["tone"], "eye": v["eye"], "brow": v["brow"], "hair": v["hair"], "beard": v.get("beard", ""),
            "style": _text(v.get("style"), 17, WEAR_KEY), "sname": _text(v.get("sname"), 120),   # (0.48: a hairstyle of the game's or Downloads', by its key)
            "outfit": _text(v.get("outfit"), 17, WEAR_KEY), "oname": _text(v.get("oname"), 120),   # (0.50: their everyday clothes, by key)
            "photo": _text(v.get("photo"), 16, r"[0-9a-f]{16}"),   # (0.49: the photo, only if the player chose to keep it: a picture in studio/pictures)
            "pick": int(_num(v.get("pick", 0), 0, 9)), "strength": _num(v.get("strength", 1.5), 0.5, 2),   # (0.49: which face in it, and how closely it was followed)
            **({"age": v["age"]} if v.get("age") in PHOTO_AGES and v["age"] != "Adult" else {}),   # (0.67, B11: the photo's age, which the scene shows them at first)
            **({"hshape": _hair_shape(v["hshape"])} if v.get("hshape") and v.get("style") else {}),   # (0.67, D3: their hairstyle made to the photo)
            **({"makeup": _photo_makeup(v["makeup"])} if v.get("makeup") else {}),   # (0.70, B7: the game's make-up, by kind)
            **({"acc": _photo_acc(v["acc"])} if v.get("acc") else {}),   # (0.70c, B8: the game's glasses and jewellery, by menu)
            **({"sims": True} if v.get("sims") is True else {}),   # (0.71, B4: made with the Sims-style face ticked)
            **({"body": v["body"]} if v.get("body") in PHOTO_BODIES else {}),   # (0.72, B6: fit or fat, as the game's Body Flags)
            **({"agel": v["agel"]} if v.get("agel") in PHOTO_AGE_LINES else {}),   # (Phase 4b, item 12: the game's age lines, light to strong)
            **({"xs": _extra_shape(v["xs"])} if v.get("xs") else {}),   # (Phase 4b, 2b: the extra shape beyond the sliders)
            "v": PHOTO_SPEC if v.get("v") == PHOTO_SPEC else 1,   # (0.64: 2 = the fit in the game's own units and sign; 1 = before)
            **({"tried": PHOTO_SPEC} if v.get("tried") == PHOTO_SPEC and v.get("v") != PHOTO_SPEC else {}),   # (0.64: couldn't be moved; not tried again)
            **_photo_custom(v),   # (phase 2: custom skins, colours and make-up, by GUID; format 2)
            **({"codes": _photo_codes(v["codes"])} if v.get("codes") else {}),
            **({"look": _photo_look(v["look"])} if v.get("look") else {}),   # (13 Dec 2026: what the photo showed, for things made to it later)   # (phase 2: the photo's colours, for Check for closer matches without it)
            **({"marks": _photo_marks(v["marks"])} if v.get("marks") else {}),   # (phase 2, 2.5: skin marks from the photo)
            **({"photos": _photo_more(v["photos"])} if v.get("photos") else {})}   # (13 Dec 2026: more photos from other angles, if kept)


PHOTO_ANGLES = ("front", "angled", "side", "back")
EXTRA_PLACES = 600   # (Phase 4b, 2b: at most this many places in an extra shape: the face model has 468 points)
EXTRA_SHAPE_IN_GAME = False   # (written by Put in the game only after a test on the Legacy copy: it loads, ages, a baby
#                              inherits it by region, and a Create-a-Sim slider edit keeps it)


def extra_list(s):
    """(Phase 4b, 2b) A photo Sim's extra shape as kept (base64 of little-endian 16-bit numbers, five a place: u and
    v in ten-thousandths, then x, y and z in hundredths of a millimetre; short enough to go in a picture's address)
    as [[u, v, x, y, z]] (metres); Bad if it isn't one."""
    import face3d
    bad = Bad("that photo Sim isn't what the Studio writes")
    try:
        raw = base64.b64decode(s.encode("ascii"), validate=True) if isinstance(s, str) and len(s) <= EXTRA_PLACES * 14 else None
    except (ValueError, UnicodeEncodeError):
        raw = None
    if not raw or len(raw) % 10:
        raise bad
    out = []
    for k in range(0, len(raw), 10):
        u, v, x, y, z = struct.unpack_from("<HHhhh", raw, k)
        if u > 10000 or v > 10000 or max(abs(x), abs(y), abs(z)) > face3d.EXTRA_MAX * 1e5 + 0.5:
            raise bad
        out.append([u / 1e4, v / 1e4, x / 1e5, y / 1e5, z / 1e5])
    if len(out) > EXTRA_PLACES:
        raise bad
    return out


def extra_text(xs):
    """extra_list's other way round."""
    return base64.b64encode(b"".join(struct.pack("<HHhhh", round(c[0] * 1e4), round(c[1] * 1e4), *(round(x * 1e5) for x in c[2:])) for c in xs)).decode("ascii")


def _extra_shape(v):
    """(Phase 4b, 2b) A photo Sim's extra shape (face3d.EXTRA_SPREAD) as kept, checked (see extra_list)."""
    extra_list(v)
    return v


def photo_extra(planner, sex, age, rows, deltas, xs=None, gain=1.0, wz=0.3, spread=0.025):
    """(Phase 4b, 2b) The next extra shape: what the sliders leave off at each face point (deltas: per row, metres in
    the head's own axes, as the page's draw-compare-adjust rounds see it), times gain, added to the shape so far (xs),
    smoothed over its neighbours on the face's texture (a Gaussian of `spread`), depth counted wz as much (the photo's
    is a guess), each move held within face3d.EXTRA_MAX. Only for adult heads: the average person the moves are read
    against is an adult's."""
    import face3d
    gf = planner.game_faces()
    if gf is None:
        raise Bad("the game's face sliders aren't read yet")
    st = gf.stages.get("3|%d|0|0" % (1 if sex == "f" else 0))
    if not st:
        raise Bad("the game's face sliders aren't read yet")
    uvs = st["uv"]
    have = {face3d._key(c[0], c[1]): c[2:] for c in (xs or ())}
    pts = []
    for v, d in zip(rows, deltas):
        if not (isinstance(v, int) and 0 <= v < len(uvs)) or not (isinstance(d, list) and len(d) == 3):
            raise Bad("those face points aren't what the Studio sends")
        u, w = uvs[v]
        was = have.get(face3d._key(u, w), (0.0, 0.0, 0.0))
        step = (_num(d[0], -0.05, 0.05), wz * _num(d[1], -0.05, 0.05), _num(d[2], -0.05, 0.05))
        pts.append((u, w, [was[i] + gain * step[i] for i in range(3)]))
    s2, out = 2 * spread ** 2, []
    for u, w, _ in pts:
        sw, acc = 0.0, [0.0, 0.0, 0.0]
        for u2, w2, m in pts:
            d2 = (u - u2) ** 2 + (w - w2) ** 2
            if d2 < 9 * spread ** 2:
                g = math.exp(-d2 / s2)
                sw += g
                for i in range(3):
                    acc[i] += g * m[i]
        m = [a / sw for a in acc]
        size = math.sqrt(sum(x * x for x in m))
        if size > face3d.EXTRA_MAX:
            m = [x * face3d.EXTRA_MAX / size for x in m]
        out.append([round(u, 4), round(w, 4)] + [round(x, 5) for x in m])
    return extra_text(out)


def _photo_more(v):
    """(13 Dec 2026) A photo Sim's other kept photos: up to five {photo: picture id, kind, yaw in radians}."""
    if not isinstance(v, list) or len(v) > 5:
        raise Bad("that photo Sim isn't what the Studio writes")
    out = []
    for x in v:
        if not isinstance(x, dict) or not isinstance(x.get("photo"), str) or not re.fullmatch(r"[0-9a-f]{16}", x["photo"]) or x.get("kind") not in PHOTO_ANGLES:
            raise Bad("that photo Sim isn't what the Studio writes")
        out.append({"photo": x["photo"], "kind": x["kind"], "yaw": round(_num(x.get("yaw", 0), -3.2, 3.2), 3)})
    return out


# (Phase 2, 2.1) The photo Sim format. 1: only the game's own tables (tone 1-4, the game's eye and hair colours, make-up
# from makeup.json). 2: also custom content and Studio-made items, each by its GUID ("family"), always beside a game
# value to fall back on (tone, eye, hair stay required), so a Sim whose custom item has gone still opens as before:
#   skin   a custom skin tone (its face and body textures; tone is the game's nearest);
#   eyeg   a custom eye colour; hairg: a custom hair colour (the hairstyle in it, and the genes children inherit);
#   cmk    custom make-up, brows and facial hair, {kind: family}, kinds as face3d.OVERLAY_KINDS (one each).
# A Sim without any of them is written exactly as before (no "fmt"), so older photo Sims open and save unchanged.
PHOTO_FORMAT = 2
PHOTO_CUSTOM_KINDS = ("lipstick", "blush", "eyeshadow", "eyeliner", "brows", "beard", "stubble")
_GUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_GAME_GUID = r"0000000[0-6]-0000-0000-0000-000000000000"


def _photo_custom(v):
    """The format-2 fields of a photo Sim, checked ({} when it has none)."""
    out = {}
    for k in ("skin", "eyeg", "hairg"):
        x = v.get(k)
        if x in (None, ""):
            continue
        if not isinstance(x, str) or not re.fullmatch(_GUID, x) or re.fullmatch(_GAME_GUID, x):
            raise Bad("that photo Sim isn't what the Studio writes")
        out[k] = x
    cmk = v.get("cmk")
    if cmk not in (None, {}):
        if not isinstance(cmk, dict) or len(cmk) > len(PHOTO_CUSTOM_KINDS) \
                or any(k not in PHOTO_CUSTOM_KINDS or not isinstance(x, str) or not re.fullmatch(_GUID, x) for k, x in cmk.items()):
            raise Bad("that photo Sim isn't what the Studio writes")
        out["cmk"] = dict(sorted(cmk.items()))
    if out or v.get("fmt") == PHOTO_FORMAT:
        if v.get("fmt") not in (None, 1, PHOTO_FORMAT):
            raise Bad("that photo Sim isn't what the Studio writes")
        if out:
            out["fmt"] = PHOTO_FORMAT
    elif v.get("fmt") not in (None, 1):
        raise Bad("that photo Sim isn't what the Studio writes")
    return out


def _photo_codes(v):
    """(Phase 2, 2.3) The colours read from a photo Sim's photo ({"skin", "eye", "hair": "#rrggbb"}), checked: kept so
    Check for closer matches can still compare colours when the photo itself wasn't kept."""
    if not isinstance(v, dict) or not v or any(k not in ("skin", "eye", "hair") or not isinstance(x, str) or not re.fullmatch(r"#[0-9a-f]{6}", x) for k, x in v.items()):
        raise Bad("that photo Sim isn't what the Studio writes")
    return dict(sorted(v.items()))


# (13 Dec 2026) What a photo Sim's photos showed, kept so things made to the photo later (a skin, a hairstyle, marks
# in the game) can be made from a saved Sim whose photos weren't kept:
#   v      1
#   skin   each face area's colour ({area: "#rrggbb"}, the area reader's nine)
#   cast   the light's colour as the reader saw it ([r, g, b] near 1), when one was read
#   hair   the hair outline seen in each photo: [{turn, grid: 64 x 64 bits as base64}], at most six
PHOTO_LOOK_AREAS = ("forehead", "foreheadL", "foreheadR", "underL", "underR", "cheekL", "cheekR", "nose", "chin")


def _grid_ok(g):
    """A hair outline as the page keeps it: base64 of HAIR_GRID x HAIR_GRID bits."""
    if not isinstance(g, str) or len(g) > 800:
        return False
    try:
        return len(base64.b64decode(g, validate=True)) == HAIR_GRID * HAIR_GRID // 8
    except ValueError:
        return False


def _photo_look(v):
    bad = Bad("that photo Sim isn't what the Studio writes")
    if not isinstance(v, dict) or v.get("v") != 1 or set(v) - {"v", "skin", "cast", "hair"}:
        raise bad
    out = {"v": 1}
    skin = v.get("skin")
    if skin is not None:
        if not isinstance(skin, dict) or any(k not in PHOTO_LOOK_AREAS or not isinstance(x, str) or not re.fullmatch(r"#[0-9a-f]{6}", x) for k, x in skin.items()):
            raise bad
        out["skin"] = dict(sorted(skin.items()))
    cast = v.get("cast")
    if cast is not None:
        if not isinstance(cast, list) or len(cast) != 3:
            raise bad
        out["cast"] = [round(_num(x, 0.3, 3), 3) for x in cast]
    hair = v.get("hair")
    if hair is not None:
        if not isinstance(hair, list) or len(hair) > 6:
            raise bad
        out["hair"] = []
        for x in hair:
            g = x.get("grid") if isinstance(x, dict) else None
            if not isinstance(g, str) or set(x) - {"turn", "grid", "fit"} or not _grid_ok(g):
                raise bad
            one = {"turn": round(_num(x.get("turn", 0), -3.2, 3.2), 3), "grid": g}
            fit = x.get("fit")
            if fit is not None:   # (Phase 4b group 4: the server's way round, for making a hairstyle to it)
                if not isinstance(fit, dict) or set(fit) != {"hair", "known", "box", "turn", "mid"} or not _grid_ok(fit["hair"]) \
                        or not _grid_ok(fit["known"]) or not isinstance(fit["box"], list) or len(fit["box"]) != 4 \
                        or not isinstance(fit["mid"], list) or len(fit["mid"]) != 2:
                    raise bad
                box = [round(_num(b, -1, 3), 4) for b in fit["box"]]
                if not (box[0] < box[1] and box[2] < box[3]):
                    raise bad
                one["fit"] = {"hair": fit["hair"], "known": fit["known"], "box": box, "turn": round(_num(fit["turn"], -3.2, 3.2), 3),
                              "mid": [round(_num(m, -1, 1), 4) for m in fit["mid"]]}
            out["hair"].append(one)
    return out


# (Phase 2, 2.5) Skin marks found on a photo (moles, freckles, scars, birthmarks), placed on the head's texture by the
# page (scene.js skinMarks / marksOnHead) and drawn as one face layer over the skin, under the eyes and make-up. Each:
#   k  kind; u, v  its middle on the face texture (0-1, as the head's UVs); r  its short radius (texture widths);
#   e  how many times longer than wide (1 round; a scar's long thin line up to 12); t  its turn (radians);
#   c  colour "#rrggbb"; a  how strongly it shows (0-1); n  freckles in a patch (freckles only); off  turned off.
# Kept with the photo Sim; nothing goes into the game until the owner's face overlay test (Phase 1.6) picks the route.
# (16 Dec 2026) "undereye": the colour under one eye (dark circles), a wide soft patch whose edge fades over its whole
# size rather than a mark's narrow soft edge; placed by the page under each eye (scene.js underEyeMarks), from the photo
# or chosen by hand, and goes into the game with the other marks as part of the face details.
MARK_KINDS = ("mole", "freckles", "scar", "birthmark", "undereye")
MARKS_MAX = 40
MARKS_SIZE = 512   # (the layer's side: a mole of 2 mm is 2-3 texels, as the game's own face texture at 1,024 shows it)


def _photo_marks(v):
    """A photo Sim's skin marks, checked and rounded (see MARK_KINDS)."""
    if not isinstance(v, list) or len(v) > MARKS_MAX:
        raise Bad("that photo Sim isn't what the Studio writes")
    out = []
    for m in v:
        if not isinstance(m, dict) or set(m) - {"k", "u", "v", "r", "e", "t", "c", "a", "n", "off", "where"} or m.get("k") not in MARK_KINDS \
                or not re.fullmatch(r"[a-z ]{0,40}", m.get("where", "")) \
                or not isinstance(m.get("c"), str) or not re.fullmatch(r"#[0-9a-f]{6}", m["c"]) or m.get("off") not in (None, True):
            raise Bad("that photo Sim isn't what the Studio writes")
        x = {"k": m["k"], "u": round(_num(m.get("u"), 0, 1), 4), "v": round(_num(m.get("v"), 0, 1), 4), "r": round(_num(m.get("r"), 0.0005, 0.08), 5),
             "e": round(_num(m.get("e", 1), 1, 12), 2), "t": round(_num(m.get("t", 0), -3.1416, 3.1416), 3), "c": m["c"], "a": round(_num(m.get("a", 0.6), 0, 1), 3)}
        if m["k"] == "freckles":
            x["n"] = int(_num(m.get("n", 12), 1, 80))
        if m.get("where"):
            x["where"] = m["where"]
        if m.get("off"):
            x["off"] = True
        out.append(x)
    return out


def marks_layer(planner, marks, size=MARKS_SIZE):
    """(Phase 2, 2.5) The face layer for a photo Sim's skin marks that are on: its picture id (painted by the page over
    the skin, as the game paints its face layers), or None when none is on. The same marks always give the same id
    and picture (freckles are scattered by a seed from their own place)."""
    import random
    import zlib as _z
    on = [{k: x for k, x in m.items() if k != "where"} for m in marks or () if not m.get("off")]
    if not on:
        return None
    tid = "t-s2tmarks-%08x" % _z.crc32(json.dumps(on, sort_keys=True).encode())

    def paint():
        px = bytearray(size * size * 4)

        def spot(cx, cy, rx, ry, turn, rgb, alpha, soft=False):
            cs, sn = math.cos(turn), math.sin(turn)
            reach = max(rx, ry) + 1.5
            for y in range(max(0, int(cy - reach)), min(size, int(cy + reach) + 2)):
                for x in range(max(0, int(cx - reach)), min(size, int(cx + reach) + 2)):
                    dx, dy = x + 0.5 - cx, y + 0.5 - cy
                    d = math.hypot((dx * cs + dy * sn) / max(rx, 0.5), (-dx * sn + dy * cs) / max(ry, 0.5))
                    if soft:   # (under the eyes: strongest in the middle, fading to nothing at the edge)
                        w = alpha * (max(0.0, 1.0 - d) ** 2) * (3 - 2 * max(0.0, 1.0 - d)) if d < 1 else 0.0
                    else:
                        w = alpha * min(1.0, max(0.0, (1.0 - d) / 0.4))   # (a soft edge, as a real mark's)
                    if w <= 0:
                        continue
                    o = 4 * (y * size + x)
                    a0 = px[o + 3] / 255
                    a1 = w + a0 * (1 - w)
                    for k in range(3):
                        px[o + k] = int(round((rgb[k] * w + px[o + k] * a0 * (1 - w)) / a1)) if a1 > 0 else 0
                    px[o + 3] = int(round(a1 * 255))
        for m in on:
            rgb = [int(m["c"][i:i + 2], 16) for i in (1, 3, 5)]
            cx, cy, r = m["u"] * size, m["v"] * size, m["r"] * size
            if m["k"] == "freckles":   # (a patch of small dots, scattered the same way every time)
                rnd = random.Random(int(m["u"] * 1e4) * 10007 + int(m["v"] * 1e4))
                for _ in range(m.get("n", 12)):
                    ang, dist = rnd.uniform(0, 2 * math.pi), r * math.sqrt(rnd.random())
                    dr = max(0.6, r * rnd.uniform(0.06, 0.12))
                    spot(cx + dist * math.cos(ang) * m["e"], cy + dist * math.sin(ang), dr, dr, 0, rgb, m["a"] * rnd.uniform(0.6, 1.0))
            else:
                spot(cx, cy, r * m["e"], r, m["t"], rgb, m["a"], m["k"] == "undereye")
        return (size, size, 0, bytes(px))
    return tid if planner._png(tid, paint) else None


def _hair_shape(v):
    """(0.67, D3) A stored hair shape (hair_reshape's), checked: 1 + 2 * HAIR_SHAPE_K numbers, each -0.5..0.5."""
    if not isinstance(v, list) or len(v) != 1 + 2 * HAIR_SHAPE_K or any(type(x) not in (int, float) or not -0.5 <= x <= 0.5 for x in v):
        raise Bad("that photo Sim isn't what the Studio writes")
    return [round(float(x), 4) for x in v]


def _photo_names(spec, age, planner=None):
    """The face's texture layers at a life stage (skin, eyes, brows), named as Babies' children's are. planner (phase
    2): to draw format 2's custom skin, eye colour, make-up, brows and facial hair, each found through the index;
    any it can't find is drawn as the game's value beside it (the tone, eye and the game's make-up)."""
    import face3d
    fp = face3d.HEAD_PFX[age] if age in (0, 1, 5) else face3d.HEAD_PFX[age] + spec["sex"]
    fp = "af" if fp == "tf" else fp   # (the game has no teen-girl skin: it uses the adult one)
    beard = ["%s-%s" % (spec["beard"], "grey" if age == 4 else spec["hair"])] if spec.get("beard") and spec["sex"] == "m" and age in (3, 4) else []   # (the game's order: skin, eyes, stubble or beard, brows)
    # (0.70, B7) make-up in the game's layer order (blush 20, eyeshadow 30, eyeliner 40, under facial hair at 60-70;
    # lipstick 90, over it), at the ages the game offers each item (children to elders)
    table, ages = photo_makeup(), {1: "child", 2: "teen", 3: "adult", 4: "elder"}
    mk = sorted((table[k][t]["layer"], t) for k, t in (spec.get("makeup") or {}).items() if k in table and t in table[k] and ages.get(age) in table[k][t]["ages"])
    skin, eye = "%sface-s%d" % (fp, spec["tone"]), "uuface-eye-" + spec["eye"]
    brow = "uuface-brow%s-%s" % (spec["brow"], "grey" if age == 4 else spec["hair"])
    if planner is not None and spec.get("fmt") == PHOTO_FORMAT:
        sex = spec["sex"]
        skin = (planner.skin_face(spec["skin"], age, sex) if spec.get("skin") else None) or skin
        got = planner.overlay_layer(spec["eyeg"], age, sex) if spec.get("eyeg") else None
        eye = got[0] if got and got[1] == "eye" else eye
        cmk = spec.get("cmk") or {}
        kinds = {"blush", "eyeshadow", "eyeliner", "lipstick"}
        for kind, fam in cmk.items():
            got = planner.overlay_layer(fam, age, sex) if age in (1, 2, 3, 4) else None
            if not got:
                continue
            if kind == "brows":
                brow = got[0]
            elif kind in ("beard", "stubble"):
                if sex == "m" and age in (3, 4):
                    beard = [got[0]]
            elif kind in kinds:
                mk = [x for x in mk if not (table.get(kind) and x[1] in table[kind])] + [(got[2] or {"blush": 20, "eyeshadow": 30, "eyeliner": 40, "lipstick": 90}[kind], got[0])]
        mk.sort(key=lambda x: x[0])
    if spec.get("agel") in PHOTO_AGE_LINES and age in (3, 4):   # (Phase 4b, item 12; held lighter, as they go in the game)
        mk = sorted(mk + [(60, age_lines_name(planner, spec["agel"]))], key=lambda x: x[0])
    under, over = [t for l, t in mk if l < 60], [t for l, t in mk if l >= 60]
    return [skin, eye] + under + beard + over + [brow]


# (Phase 4b, item 12) Age lines: the game's own three age-line pictures (uuface_aging1-3: one picture at about 0.37,
# 0.71 and 1 times aging3's strength, a dark brown, mean alpha up to 0.17 round the eyes, peak 0.8; research R5), drawn
# at their own layer (60) on adults and elders. Chosen by the player: read from the photo they told a person in their
# twenties from one over 60 only 61-68% of the time on FairFace (STAGE_LEDGER), too weakly to set.
PHOTO_AGE_LINES = (1, 2, 3)
# Age lines are held to half the game's own strength wherever Studio draws them and in face details (Sitting A, 16 Dec:
# the game's picture, worn at full strength in the blush place, gave an adult deep elder wrinkles). The game offers its
# own only to young adults and elders, on an elder skin that already carries faint creases; face details are worn
# from adult on, on smoother skin. So Strong is now between the game's aging1 and aging2, Light far below aging1
# (R5: the three are one picture at x0.37, x0.71 and x1). Judged in the game before AGE_LINES_IN_GAME goes on.
AGE_LINES_HELD = 0.5
AGE_LINES_IN_GAME = True   # (switched on in 8.06 after the short sitting on the Legacy copy, 16 Dec 2026: a saved adult
#                           wore Medium lines at AGE_LINES_HELD, clear but moderate; they go in as part of face details)
# (Phase 4b, 2b) Face details: a photo Sim's skin marks and age lines made as one make-up item of their own, a copy
# of the game's first blush with their picture in place of its texture (layer 20: over the skin, under the eyes and
# make-up; children to elders, so an adult's age lines show too, which the game's own age lines don't). Put in the
# game makes it (recorded, with Undo and sharing) and the saved Sim wears it in the blush place. Off until a test on
# the Legacy copy: it loads, Create-a-Sim lists it and shows it at every age, and a saved Sim wears it. Switched on in
# 8.06: Sitting A (16 Dec 2026) saw it listed and worn at adult and elder, the short sitting a saved Sim wearing it on load.
DETAILS_IN_GAME = True


def _held(layer):
    """(w, h, RGBA) of a game age-line picture with its alpha held to AGE_LINES_HELD."""
    w, h, px = layer
    px = bytearray(px)
    px[3::4] = bytes(int(round(a * AGE_LINES_HELD)) for a in px[3::4])
    return w, h, bytes(px)


def age_lines_name(planner, step):
    """The face layer name for a photo Sim's age lines at step 1-3: the game's picture held to AGE_LINES_HELD, painted
    by Studio (face3d's made_layers). Without a planner (nothing drawn), the game's own name."""
    game = "uuface-aging%d" % step
    if planner is None:
        return game
    name = "s2t-agel%d-held%02d" % (step, round(AGE_LINES_HELD * 100))

    def paint(size):
        got = planner.tex.rgba(game, size)
        if not got:
            return None
        w, h, px = _held(got)
        return w, h, 0, px
    planner.__dict__.setdefault("made_layers", {})[name] = paint
    return name


def _details_base(src):
    """The game blush a photo Sim's face details are copied from: the plainest (shortest name, then key: the base
    game's "uuface_makeup") that the writer can make and that every skin tone wears (some of the game's blushes are
    made for one tone only, and some are face paint)."""
    from studio import cc_check, makeup
    items = src.items()
    for key in sorted(items, key=lambda k: (len(str(items[k][1].get("name", ""))), k)):
        props = items[key][1]
        if (makeup.kind_of(props) or {}).get("what") == "blush" and props.get("skintone") == cc_check.ZERO_GUID:
            try:
                makeup.plan(src, key)
            except makeup.MakeupError:
                continue
            return key
    return None


def _over(px, w, h, layer):
    """Lays (lw, lh, RGBA) over px (w by h, straight alpha), scaled to w by h by nearest texel."""
    lw, lh, lp = layer
    for y in range(h):
        sy = y * lh // h
        for x in range(w):
            o, s = 4 * (y * w + x), 4 * (sy * lw + x * lw // w)
            a1 = lp[s + 3] / 255
            if a1 <= 0:
                continue
            a0 = px[o + 3] / 255
            a = a1 + a0 * (1 - a1)
            for k in range(3):
                px[o + k] = int(round((lp[s + k] * a1 + px[o + k] * a0 * (1 - a1)) / a))
            px[o + 3] = int(round(a * 255))


def _has_details(spec):
    """Whether a photo Sim has face details to put in: a mark that's on, or age lines."""
    return any(not m.get("off") for m in spec.get("marks") or ()) or spec.get("agel") in PHOTO_AGE_LINES


def face_details(planner, src, spec):
    """(key of the game blush, (w, h, RGBA)) of a photo Sim's face details: age lines (the game's own picture), then
    the skin marks that are on; None when there are none. Raises makeup.MakeupError when the game's parts can't be
    read."""
    from studio import makeup
    marks = [m for m in spec.get("marks") or () if not m.get("off")]
    lines = spec.get("agel") if spec.get("agel") in PHOTO_AGE_LINES else None
    if not _has_details(spec):
        return None
    key = _details_base(src)
    if key is None:
        raise makeup.MakeupError("the game's blush couldn't be read")
    got = src.texture(makeup.plan(src, key)["texture"])
    if got is None:
        raise makeup.MakeupError("the game's blush picture couldn't be read")
    w, h = got[0], got[1]
    px = bytearray(w * h * 4)
    if lines:
        age = src.texture("uuface-aging%d" % lines)
        if age is None:
            raise makeup.MakeupError("the game's age lines couldn't be read")
        _over(px, w, h, _held(age))
    if marks:
        tid = marks_layer(planner, marks)
        data = planner.pngs.get(tid) if tid else None
        if not data:
            raise makeup.MakeupError("the skin marks couldn't be drawn")
        mw, mh, fmt = struct.unpack_from("<3I", data, 4)
        _over(px, w, h, (mw, mh, data[16:]))
    return key, (w, h, bytes(px))


def _details_spec(spec):
    """A photo Sim's spec as it goes into the game: age lines left out until they're switched on (Sitting A, 16 Dec:
    with face details on they went in anyway, at full strength, so an adult showed deep elder lines)."""
    return spec if AGE_LINES_IN_GAME else {k: v for k, v in spec.items() if k != "agel"}


def details_label(spec):
    return re.sub(r" {2,}", " ", re.sub(r"[^A-Za-z0-9 _-]+", " ", "Face details %s" % (spec.get("name") or ""))).strip()[:40].strip()


def photo_details_check(h, sc, body):
    """(Phase 4b, 2b) A photo Sim's face details made and checked as Put in the game would, but not saved: {"ok",
    "problems", "size", "name", "family"}, {"none": True} when they have no marks or age lines, or {"error"}."""
    from studio import cc_check, dbpf_write, makeup
    sid = body.get("id")
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
        raise Bad("bad request")
    spec = next((x for x in sc.photo_sims()["sims"] if x["id"] == sid), None)
    if spec is None:
        raise Bad("that photo Sim isn't one the Studio knows")
    got = _make_ready(h, sc, body.get("hood", ""), "check it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    src = _makeup_source(planner, install)
    try:
        det = face_details(planner, src, _details_spec(spec))
        if det is None:
            return {"none": True}
        res = makeup.make(src, det[0], None, details_label(spec), small=True, pixels=det[1])
    except makeup.MakeupError as e:
        return {"error": "Couldn't check it: %s." % e}
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, _saved_sim_world(install, made.downloads))
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "name": res["name"], "family": res["family"]}


def _details_into_game(planner, install, made, spec):
    """Put in the game's own step for face details: made (or the same file found already made). (family, the file
    name if it was made just now, else None), or (None, None) when there are none. Raises makeup.MakeupError or
    dbpf_write.Refused."""
    from studio import dbpf_write, makeup
    if not _has_details(spec):   # (8.06: nothing to make, so the game's make-up isn't read for it)
        return None, None
    src = _makeup_source(planner, install)
    det = face_details(planner, src, spec)
    if det is None:
        return None, None
    title = details_label(spec)
    res = makeup.make(src, det[0], None, title, small=True, pixels=det[1])
    raw = dbpf_write.package_bytes(res["resources"])
    digest = hashlib.sha256(raw).hexdigest()
    live = [r for r in made.manifest()["made"] if not r.get("undone") and os.path.isfile(os.path.join(made.folder, r["file"]))]
    new = None
    if not any(r.get("sha256") == digest for r in live):
        stem, n = "Sims 2 Tracker %s" % title, 2
        while os.path.lexists(os.path.join(made.folder, stem + ".package")):
            stem, n = "Sims 2 Tracker %s %d" % (title, n), n + 1
        new = made.save(stem, raw, _saved_sim_world(install, made.downloads), "the face details “%s”" % title, kind="makeup", full_colour=False)["file"]
    return res["family"], new


PHOTO_BODIES = {"fit": 0x10, "fat": 0x1}   # (0.72, B6) the Body Flags bits a photo Sim's body shape stands for (face3d.body_shape)


def photo_parent(spec, age=None, planner=None):
    """(0.68) A photo Sim as a parent record, the shape face3d.Planner.parent gives: no stored faces, so each age's
    and sex's face is made by the game's own formula from their sliders (GameFaces), as the game replays
    Create-a-Sim on every stage head when it saves a Sim. age: the life stage drawn (4: their elder skin)."""
    game_fit = spec.get("v") == PHOTO_SPEC   # (0.64: in the game's own units; older ones in the tracker's)
    return {"sex": spec["sex"], "shapes": None, "fit": None if game_fit else dict(spec["fit"]), "own": None, "file": None,
            "game": dict(spec["fit"]) if game_fit else None, "extra": extra_list(spec["xs"]) if game_fit and spec.get("xs") else None,
            "faces": {a: _photo_names(spec, a, planner) for a in (0, 1, 2, 3, 4, 5)}, "tex": _photo_names(spec, 4 if age == 4 else 3, planner), "style": None,
            "outfits": {}, "outfits_by_age": {}, "skin_guid": spec.get("skin", "") if spec.get("fmt") == PHOTO_FORMAT else ""}   # (phase 2: a custom skin's body too)


def photo_genes(spec, pid):
    """(0.68) A photo Sim's genes as the tracker reads a saved Sim's ("raw": {gene: [dominant, recessive]}): their hair,
    skin and eye colours on both sides, as for a Sim made in Create-a-Sim, and their dominant face parts drawn once
    with the game's own dice and table for a new Sim (ts2gen.reference.assign_dominant_regions), seeded by their id
    so they never change."""
    import face3d
    from ts2gen import reference as R
    from ts2gen.genetics import GAME_CATALOG
    by = lambda kind, name: next(it["id"] for it in GAME_CATALOG[kind] if it["name"] == name)   # noqa: E731
    hair = by("hair", spec["hair"].capitalize())
    skin = by("skin", ("Light", "Medium", "Medium-Dark", "Dark")[spec["tone"] - 1])
    eye = by("eye", {v: k for k, v in face3d.EYE_TEX.items()}[spec["eye"]])
    dna = R.Dna({5: ["", ""]})
    R.assign_dominant_regions(R.Rng(int(pid[:8], 16)), dna, 1 if spec["sex"] == "f" else 0, R.GAME_DOMINANCE_THRESHOLDS)
    if spec.get("fmt") == PHOTO_FORMAT:   # (phase 2: a custom colour is the gene children inherit, by its GUID, as a saved Sim's)
        hair, skin, eye = spec.get("hairg") or hair, spec.get("skin") or skin, spec.get("eyeg") or eye
    raw = {"1": [hair, hair], "2": [skin, skin], "3": [eye, eye], "5": dna.get(5), "6": [skin, skin]}
    return {"hair": [spec["hair"].capitalize()], "skin": [("Light", "Medium", "Medium-Dark", "Dark")[spec["tone"] - 1]], "raw": raw, "no_genes": 0,
            "body": PHOTO_BODIES.get(spec.get("body"), 0)}   # (0.72: drawn fit or fat as a parent too)


def photo_face(planner, game, spec, outfit="everyday", oseed=0, stance="", age=None, whole=True):
    """{"face": ...} for a photo Sim, as sim_face gives a saved Sim's (whole body, Studio's skeleton). whole=False: the
    face alone, its head untilted (no body pose), for the photo dialog: quicker, and in the head's own axes."""
    import random
    import face3d
    with planner.__dict__.setdefault("_work", threading.Lock()):
        try:
            planner._turns = planner._head_turns = None
            planner._whole, planner._stance_key = bool(whole), stance if whole and stance in face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS else ""
            planner._anim_key, planner._studio, planner._partner_age = "", bool(whole), None
            outfit = outfit if outfit in face3d.OUTFIT_CATS else "everyday"
            planner.job = {"pct": 5, "text": "Reading the game's 3D files"}
            planner.install.ready(discovery.downloads_of(game))
            rig, why = planner.rig(game)
            if rig is None:
                raise ValueError(why)
            planner.job = {"pct": 60, "text": "Making the face"}
            P = photo_parent(spec, age, planner)   # (0.64: drawn by the game's own formula, GameFaces, at every age)
            if spec.get("acc"):   # (0.70c: their glasses and jewellery, only here: Faces and Babies show them without)
                P["extras"] = acc_extras(planner, spec["acc"], spec["sex"], age if age in (1, 2, 3, 4) else 3)
            genes = {"hair": [spec["hair"].capitalize()], "skin": [("Light", "Medium", "Medium-Dark", "Dark")[spec["tone"] - 1]],
                     "body": PHOTO_BODIES.get(spec.get("body"), 0) if age in (None, 2, 3, 4) else 0}   # (0.72, B6: fit or fat skin and shape, teens to elders)
            face = planner._parent_face(P, genes, 1, outfit, random.Random(oseed or 1), rig,
                                        None if age in (None, 3, 4) else age)   # (an elder: from their elder skin, as a saved elder's)
            if not face:
                raise ValueError("The tracker couldn't make a 3D face for this photo Sim.")
            if spec.get("marks") and isinstance(face.get("tex"), list) and face["tex"]:   # (phase 2, 2.5: over the skin, under the eyes)
                mid = marks_layer(planner, spec["marks"])
                if mid:
                    face["tex"] = face["tex"][:1] + [mid] + face["tex"][1:]
            if whole:
                face.update(planner.studio_for(face) or {})
            return face3d._drop_private({"face": face, "outfit": outfit, "expressions": planner.expressions(), "poses": sorted(planner.head_poses()),
                                         "portrait": planner.portrait(game)})
        finally:
            planner.job = None
            planner._whole, planner._anim_key, planner._studio, planner._partner_age = False, "", False, None


def photo_fit(planner, sex, rows, deltas, wz=0.3, strength=1.0, limit=1.0, templates=0.0, prior=None, weights=None, report=None, aim=None, aim_hold=1.0, age=3):
    """{slider: amount}: Create-a-Sim's sliders that move these points of the plain adult head (rows: point numbers
    in the head's order) by these amounts (metres, the head's own axes), each kept within -limit..limit (a ridge fit,
    then held within range one slider at a time). wz: how much the depth counts (the photo's is a guess). templates
    (0.63): above 0, the face templates join in, each 0..1, held back that many times more than a slider.
    0.64: the game's own face model (face3d.GameFaces): amounts in Create-a-Sim's units and sign, each slider's move
    scaled as the game scales it for adults on that side (ten sliders differ by side), so the face drawn and the face
    the game would make are the same.
    prior (0.67, B3): above 0, each slider is held towards real Sims' average for it rather than 0, held harder the
    less real Sims use it (face_prior.json, from the saves); that many times the plain hold. None: PHOTO_PRIOR.
    weights (0.67, B1): how much each point counts (0..1, one per row; None: all 1).
    report (0.67a): a dict given the share of the asked moves the fitted sliders leave unexplained ("resid", 0..1+,
    weighted as the fit weights them), for the bench's loss breakdown.
    aim (0.67a): {slider: value} each slider is held towards instead of 0 (the learned mapping's guess from the face
    points), aim_hold times the plain hold; sliders it leaves out keep the plain hold towards 0.
    age (0.67, B11): the photo's life stage (1 child, 2 teen, 3 adult, 4 elder). The rows are that stage's head points
    and each slider moves them as the game moves them at that age (the same values make every age, A6), so a child's
    photo isn't read as an adult head pushed to extremes."""
    prior = PHOTO_PRIOR if prior is None else prior
    gf = planner.game_faces()
    if gf is None:
        raise Bad("the game's face sliders aren't read yet")
    age = age if age in (1, 2, 3, 4) else 3
    # (Studio draws an elder woman on the adult woman's head, 571 points, until elder women get a made face of their
    # own (plan A1b), so her points are matched to that head's columns; the elder scales still apply.)
    tnames, tcols, scols = gf.columns(3 if (age == 4 and sex == "f") else age, sex)
    names, cols = list(tnames) + list(gf.names_sliders), list(tcols) + list(scols)
    use = [k for k, n in enumerate(names) if (re.fullmatch(SLIDER, n) and n not in NOT_FITTED) or (templates > 0 and n in TEMPLATES)]
    if not use:
        raise Bad("the game's face sliders aren't read yet")
    # (each one's scale on its plus and minus side: 1 for templates; the fit works on the moves themselves, c = v x scale)
    side = [(1.0, 1.0) if names[k] in TEMPLATES else (gf.scale(names[k], age, 1.0), gf.scale(names[k], age, -1.0)) for k in use]
    W = (1.0, wz, 1.0)   # (the head's axes: x across, y to the front (the photo's guess of depth), z up)
    A = []   # (row of the basis, weight, target)
    V = len(cols[0]) // 3
    for j, (v, d) in enumerate(zip(rows, deltas)):
        if not (isinstance(v, int) and 0 <= v < V) or not (isinstance(d, list) and len(d) == 3):
            raise Bad("those face points aren't what the Studio sends")
        wt = 1.0 if weights is None else weights[j]
        for i in range(3):
            A.append((3 * v + i, W[i] * wt, _num(d[i], -1, 1) * strength))
    n = len(use)
    G = [[0.0] * n for _ in range(n)]
    b = [0.0] * n
    for r, w, y in A:
        x = [cols[k][r] for k in use]
        for i in range(n):
            if x[i]:
                b[i] += w * x[i] * y
                for j in range(i, n):
                    G[i][j] += w * x[i] * x[j]
    for i in range(n):
        for j in range(i):
            G[i][j] = G[j][i]
    lam = PHOTO_RIDGE * (sum(G[i][i] for i in range(n)) / n or 1.0)
    hold = [lam * (templates if names[k] in TEMPLATES else 1.0) for k in use]
    tpl = [names[k] in TEMPLATES for k in use]
    aim, aim_to = [0.0] * n, aim   # (the value each one is held towards)
    if prior > 0:
        real, gnames = _face_prior().get(sex, {}), {k: v.get("name") for k, v in gf.sliders.items()}
        sds = sorted(sd for _, sd in real.values() if sd > 0)
        mid = sds[len(sds) // 2] if sds else 0.0
        for i, k in enumerate(use):
            got = real.get(gnames.get(names[k])) if not tpl[i] else None
            if got and got[1] > 0 and mid:
                hold[i] = lam * prior * (mid / max(got[1], 0.25 * mid)) ** 2
                aim[i] = got[0]
    if aim_to:
        for i, k in enumerate(use):
            if not tpl[i] and names[k] in aim_to:
                hold[i], aim[i] = lam * aim_hold, aim_to[names[k]]
    c = [0.0] * n
    for _ in range(300):   # (box-constrained: one at a time, each held in range; the ridge is on the slider's value, so per side: measured
                           # against a ridge on the move, which judged 0.246 / 0.235 against 0.267 / 0.250)
        moved = 0.0
        for i in range(n):
            r = b[i] - sum(G[i][j] * c[j] for j in range(n) if j != i)
            pos, neg = side[i]
            hi, lo = (1.0, 0.0) if tpl[i] else (limit * pos, -limit * neg)
            new, best = 0.0, 0.5 * hold[i] * aim[i] * aim[i]   # (c = 0, then the best on each side, its own scale there)
            for sc, sgn, edge in ((pos, 1, hi), (neg, -1, lo)):
                if sc <= 0:
                    continue
                h = hold[i] / (sc * sc)
                x = (r + h * sc * aim[i]) / (G[i][i] + h)
                x = min(edge, x) if sgn > 0 else max(edge, x)
                if x * sgn <= 0:
                    continue
                cost = 0.5 * G[i][i] * x * x - r * x + 0.5 * h * (x - sc * aim[i]) ** 2
                if cost < best:
                    new, best = x, cost
            moved = max(moved, abs(new - c[i]))
            c[i] = new
        if moved < 1e-6:
            break
    if report is not None:   # (what's left: the asked moves the sliders can't make, against the moves asked)
        left = sum(w * (y - sum(cols[k][r] * c[i] for i, k in enumerate(use))) ** 2 for r, w, y in A)
        asked = sum(w * y * y for r, w, y in A)
        report["resid"] = round(math.sqrt(left / asked), 4) if asked > 0 else 0.0
    out = {}
    for i, k in enumerate(use):
        sc = side[i][0] if c[i] >= 0 else side[i][1]
        val = c[i] / sc if sc else 0.0
        if abs(val) >= 1e-4:
            out[names[k]] = round(max(0.0 if tpl[i] else -limit, min(1.0 if tpl[i] else limit, val)), 4)
    return out


def photo_fit_tracker(planner, sex, rows, deltas, wz=0.3, strength=1.0, limit=1.0, templates=0.0):
    """(The fit before 0.64b, kept for measuring with S2T_STUDIO_GAME_FACES=0.) {slider: amount}: Create-a-Sim's sliders that move these points of the plain adult head (rows: point numbers
    in the head's order) by these amounts (metres, the head's own axes), each kept within -limit..limit (a ridge fit,
    then held within range one slider at a time). wz: how much the depth counts (the photo's is a guess). templates
    (0.63): above 0, the face templates join in, each 0..1, held back that many times more than a slider."""
    names, cols, _ = planner.model.basis(3, sex)
    use = [k for k, n in enumerate(names) if (re.fullmatch(SLIDER, n) and n not in NOT_FITTED) or (templates > 0 and n in TEMPLATES)]
    if not use:
        raise Bad("the game's face sliders aren't read yet")
    W = (1.0, wz, 1.0)   # (the head's axes: x across, y to the front (the photo's guess of depth), z up)
    A = []   # (row of the basis, weight, target)
    V = len(cols[0]) // 3
    for v, d in zip(rows, deltas):
        if not (isinstance(v, int) and 0 <= v < V) or not (isinstance(d, list) and len(d) == 3):
            raise Bad("those face points aren't what the Studio sends")
        for i in range(3):
            A.append((3 * v + i, W[i], _num(d[i], -1, 1) * strength))
    n = len(use)
    G = [[0.0] * n for _ in range(n)]
    b = [0.0] * n
    for r, w, y in A:
        x = [cols[k][r] for k in use]
        for i in range(n):
            if x[i]:
                b[i] += w * x[i] * y
                for j in range(i, n):
                    G[i][j] += w * x[i] * x[j]
    for i in range(n):
        for j in range(i):
            G[i][j] = G[j][i]
    lam = 0.02 * (sum(G[i][i] for i in range(n)) / n or 1.0)
    lo = [0.0 if names[k] in TEMPLATES else -limit for k in use]
    hi = [1.0 if names[k] in TEMPLATES else limit for k in use]
    for i, k in enumerate(use):
        G[i][i] += lam * (templates if names[k] in TEMPLATES else 1.0)
    w = [0.0] * n
    for _ in range(300):   # (box-constrained: one slider at a time, each held within -1..1; converges, G is positive)
        moved = 0.0
        for i in range(n):
            s = b[i] - sum(G[i][j] * w[j] for j in range(n) if j != i)
            new = max(lo[i], min(hi[i], s / G[i][i]))
            moved = max(moved, abs(new - w[i]))
            w[i] = new
        if moved < 1e-6:
            break
    return {names[k]: round(w[i], 4) for i, k in enumerate(use) if abs(w[i]) >= 1e-4}


def migrate_photo_fit(planner, spec):
    """(0.64) A photo Sim saved before 0.64 (spec version 1: the tracker's own slider model, its sign the opposite of
    the game's, adult columns size-scaled) re-fitted onto the game's model: the adult face it drew matched point for
    point by the game's sliders and templates (least squares, each held in its range while fitting: sliders
    -1.5..1.5, templates 0..1; Base and Alien aren't among the Studio's templates, so they stay 0). (fit, largest point
    move in mm), or None when the game's face files aren't read. The move is measured where the game's model moves
    points at all. Many older photo Sims can't be matched this closely (the old model drew ears up to twice what the
    game's Ear Size allows, for one): those stay as they were (see Scenes.migrate_photo_sims)."""
    import face3d
    gf = planner.game_faces()
    if gf is None:
        return None
    sex = spec["sex"]
    href = planner.model.head(3, sex)
    # (the old model's face without its fill step, which copied a moved point's move onto points no slider reaches,
    # up to 3 cm on some faces: an error of the old drawing the game can't make, so not held against the new one)
    raw = planner.__dict__.get("_unfilled_model")
    if raw is None:
        raw = planner._unfilled_model = face3d.FaceModel(planner.install, None)
        raw._fill = lambda cols, ref: cols
    old = raw.project(dict(spec["fit"]), 3, sex)
    was = face3d.place(href, old)   # (as 0.63 drew it: the neck ring faded)
    target = [[p[i] - h[i] for i in range(3)] for p, h in zip(was, href.v)]
    allowed = [k for k in list(gf.TEMPLATES) + list(gf.names_sliders) if k in TEMPLATES or re.fullmatch(SLIDER, k)]
    raw = gf.fit_within(target, 3, sex, limit=SLIDER_LIMIT, use=allowed)
    fit = {k: round(v, 4) for k, v in raw.items() if abs(v) >= 1e-3}
    tn, tc, sc = gf.columns(3, sex)
    moved = [any(c[3 * j + i] for c in tc + sc for i in range(3)) for j in range(len(target))]
    now = gf.project(fit, 3, sex)
    worst = max((math.dist(n, t) for n, t, m in zip(now, target, moved) if m), default=0.0) * 1000
    return fit, worst


def bench_truth(planner, charfile, sex, fit, moves=None, made=None, age=3, fit_age=None):
    """(0.67a, the ground-truth test; bench only) How close a photo fit of a drawn game Sim came to the face the game
    stored for them (resource 0xCCCEF852, their adult face of their own sex). Gives, in mm per point over the head:
    "fit_mm", the fitted face against the stored one; "best_mm", the closest the photo fit's own sliders can come
    (fitted to the stored face directly, held within -1..1, no templates: what a perfect pipeline would reach); and
    "plain_mm", the plain head against it (doing nothing). Also the Sim's own values (sliders and templates, the
    game's model fitted to the stored face) as "truth", to set beside the photo fit's. None if unreadable.
    moves ({"rows", "want"}: the head points and the moves the page saw on the drawn Sim, as fitNow sends them): the
    loss broken down. "seen": how the seen moves follow the true ones (per axis of the head, the slope of seen against
    true, its R^2, and the true moves' size in mm); "given_true_mm": the photo fit given the true moves at those
    points (perfect face points); "first_mm": the first fit from the seen moves alone, before the rounds.
    made (instead of charfile): a face made from these sliders (a photo Sim's values), for faces the sliders can make.
    age (0.67, B11): the stage compared (1 child, 2 teen, 3 adult, 4 elder): their stored face for it, and the fit's
    values drawn at it; fit_age, the age the fit was made at (the photo fit's own head)."""
    import face3d
    from ts2gen import genetics as G
    fit_age = age if fit_age is None else fit_age
    gf = planner.game_faces()
    if gf is None:
        return None
    (rig, _) = planner.rig()
    s01 = 1 if sex == "f" else 0
    if made is not None:
        y = gf.project(dict(made), age, sex)
    else:
        faces = None
        for t, g, i, i2, off, size, comp in face3d._package_index(charfile):
            if t == face3d.T_LXNR:
                faces = G.parent_faces(face3d.read_res(charfile, off, size, comp), rig)
                break
        if not faces or (age, s01) not in faces:
            return None
        base = rig["vertexBase"]["%d|%d|0|0" % (age, s01)]
        y = [[a - b for a, b in zip(v, h)] for v, h in zip(faces[(age, s01)], base)]
    rms = lambda P: 1000 * math.sqrt(sum(math.dist(p, q) ** 2 for p, q in zip(P, y)) / len(y))
    allowed = [k for k in gf.names_sliders if re.fullmatch(SLIDER, k) and k not in NOT_FITTED]
    best = gf.fit_within(y, age, sex, limit=1.0, use=allowed)
    truth = gf.fit(y, age, sex)
    out = {"fit_mm": round(rms(gf.project(dict(fit), age, sex)), 3), "best_mm": round(rms(gf.project(best, age, sex)), 3),
           "plain_mm": round(rms([[0.0, 0.0, 0.0]] * len(y)), 3),
           "truth": {k: round(v, 3) for k, v in truth.items() if abs(v) >= 0.01}}
    rows, want = (moves or {}).get("rows"), (moves or {}).get("want")
    if fit_age == age and isinstance(rows, list) and isinstance(want, list) and 10 <= len(rows) == len(want) <= 600             and all(isinstance(v, int) and 0 <= v < len(y) for v in rows) and all(isinstance(d, list) and len(d) == 3 for d in want):
        want = [[_num(x, -1, 1) for x in d] for d in want]
        yr = [y[v] for v in rows]
        seen = []
        for i in range(3):   # (seen = slope x true, per axis, through 0)
            st = sum(t[i] * t[i] for t in yr) or 1e-12
            k = sum(w[i] * t[i] for w, t in zip(want, yr)) / st
            sw = sum(w[i] * w[i] for w in want) or 1e-12
            r2 = 1 - sum((w[i] - k * t[i]) ** 2 for w, t in zip(want, yr)) / sw
            seen.append({"slope": round(k, 3), "r2": round(r2, 3), "true_mm": round(1000 * math.sqrt(st / len(yr)), 3),
                         "seen_mm": round(1000 * math.sqrt(sw / len(yr)), 3)})
        out["seen"] = seen
        out["given_true_mm"] = round(rms(gf.project(photo_fit(planner, sex, rows, yr, age=fit_age), age, sex)), 3)
        out["given_true_wz1_mm"] = round(rms(gf.project(photo_fit(planner, sex, rows, yr, wz=1.0, age=fit_age), age, sex)), 3)
        out["first_mm"] = round(rms(gf.project(photo_fit(planner, sex, rows, want, strength=1.5, age=fit_age), age, sex)), 3)
    return out


# ---------------------------------------------------------------- your mod collection (step 12a, read only)
# Every outfit and hairstyle the tracker's 3D index knows (the game's and the Downloads folder's), for one age and
# sex, to try on a Sim in Scene: worn by the same code that dresses Sims (face3d's body and hair), under its lock.
WEAR_KEY = r"[0-9a-f]{8}:[0-9a-f]{8}"


def _is_cc(planner, pi):
    return isinstance(pi, int) and pi >= planner.install.idx.get("cc_from", 1 << 30)


def _cc_file(planner, pi, downloads=None):
    """A custom content file's name inside the Downloads folder, as the custom content checker names it (the game's
    files: "")."""
    pkgs = planner.install.idx.get("pkgs") or []
    if not _is_cc(planner, pi) or not 0 <= pi < len(pkgs):
        return ""
    p = os.path.normpath(pkgs[pi])
    if downloads:
        try:
            rel = os.path.relpath(p, os.path.normpath(downloads))
            if not rel.startswith(".."):
                return rel.replace("/", "\\")
        except ValueError:   # (another drive)
            pass
    return os.path.basename(p)


def studio_outfits(planner, age, sex, cat):
    """(Phase 2, 2.6) The outfits Studio offers (its wardrobe, so Find the closest and photo Sims' clothes): the game's
    choice (face3d.Planner.outfit_choices, which the Baby planner also uses and keeps as it is) and also custom content
    and Studio's own clothes recolours ("s2t_...") whatever their names, by the same fields: the age, sex and
    category, not hidden (flags 1), a top or a whole outfit. outfit_choices asks for names starting with the age's
    letter, which left made recolours out."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner).setdefault("_studio_outfits", {})
    if cache.get("idx") is not idx:
        cache.clear(); cache["idx"] = idx
    key = (age, sex, cat)
    if key not in cache:
        out = list(planner.outfit_choices(age, sex, cat))
        have, cc_from, bit = set(out), idx.get("cc_from", 1 << 30), face3d.OUTFIT_CATS.get(cat, 1)
        extra = []
        for k, v in idx.get("outfits", {}).items():
            if k in have or len(v) < 7 or not isinstance(v[1], int) or v[1] < cc_from or v[5] not in (4, 8):
                continue
            name, ages, gender, category, flags = v[0] or "", v[2] or 0, v[3] or 0, v[4] or 0, v[6] or 0
            if (ages & (8 if age == 3 else face3d.AGE_BITS[age]) and (not gender or gender & face3d.GENDER_BITS[sex]) and category & bit
                    and not flags & 1 and not name.startswith("casie_") and not face3d.OUTFIT_BAD.search(name)):
                extra.append((name, k))
        cache[key] = out + [k for _, k in sorted(extra)]
    return cache[key]


_HAT_SUBSETS = re.compile(r"hat|mask|earmuff|bandana")
_HAT_NAMES = re.compile(r"bandana|hatsafari")   # (research E1's gaps: head coverings without the hat flag or a hat subset)
_HAIR_COLOURS = {"0000000%d-0000-0000-0000-000000000000" % n: c for n, c in enumerate(("black", "brown", "blond", "red", "grey"), 1)}


def photo_hair_db(planner):
    """(Phase 2, 2.2) The hairstyles Studio offers (its wardrobe, so photo matching and Find the closest), chosen by
    each part's own fields as the game reads them (research E1, the notes' end_e1_hair_fields.md), not by its name, so
    differently named Downloads hair and Studio's own recolours ("s2t_...") count:
    - a hair part (the index's), not hidden from Create-a-Sim (flags 1), not a hat (flags 2, or a mesh group named hat,
      mask, earmuff or bandana), worn every day (category 1, where it has one);
    - its ages from its own age bits, adults with a family getting young adults too, as the game adds on load;
    - its sex from gender (1 female, 2 male, 3 both), else the name's letter; its colour from hairtone, else the name.
    The Baby planner keeps face3d.Planner._hair_db (by name), so the children it draws are unchanged. Remade whenever the
    index is read again (new Downloads, a made recolour)."""
    import face3d
    idx = planner.install.idx
    got = planner.__dict__.get("_photo_hdb")
    if got and got["idx"] is idx:
        return got
    parts = []
    cc_from = idx.get("cc_from", 1 << 30)
    for key, v in idx.get("gzps", {}).items():
        name = v[0] or ""
        cc = isinstance(v[1], int) and v[1] >= cc_from
        if name.startswith("casie_") and not cc:   # (the game's Create-a-Sim copies; custom hair is often named so too, 2c)
            continue
        v = list(v) + [None] * (9 - len(v))   # (a part read without the fields is told by its name alone)
        flags, category, gender, tone = v[5] or 0, v[6] or 0, v[7] or 0, v[8] or ""
        ovr = v[4] if isinstance(v[4], list) else []
        if flags & 3 or (category and not category & 1) or any(_HAT_SUBSETS.search(str(x[0] if isinstance(x, list) and x else "")) for x in ovr) \
                or _HAT_NAMES.search(name):
            continue
        m = re.match(r"^(?:casie_)?([a-z])([mfu])hair", name)
        if not m and v[5] is None:   # (no fields and not named as hair: not one the index read as hair by its fields)
            continue
        sex = {1: "f", 2: "m", 3: "u"}.get(gender & 3) or (m.group(2) if m else "u")
        ages = v[3] or 0
        if not ages and m:
            ages = {"p": 1, "c": 2, "t": 4, "y": 64, "a": 8 | 64, "e": 16, "u": 1 | 2 | 4 | 8 | 16 | 64}.get(m.group(1), 0)
        fam = v[2] if v[2] and v[2].strip("0-") else ""
        if ages & 8 and fam:
            ages |= 64
        if not ages:
            continue
        cm = re.search(r"_(black|brown|blond|red|grey)(?:_clone)?$", name)
        colour = _HAIR_COLOURS.get(tone) or (cm.group(1) if cm else "")
        parts.append({"key": key, "name": name, "sex": sex, "ages": ages, "colour": colour, "tone": tone, "fam": fam or "n:" + name, "cc": cc})
    got = {"idx": idx, "parts": parts, "by_key": {p["key"]: p for p in parts}}
    planner._photo_hdb = got
    return got


def wardrobe(planner, age, sex, kind, downloads=None):
    """[[key, name, file]] of what a Sim of this age and sex can wear: kind "outfit" (whole outfits and tops, every
    category, as Create-a-Sim offers them) or "hair". file: the custom content file it's in ("" for the game's)."""
    import face3d
    idx = planner.install.idx
    out = []
    if kind == "outfit":
        seen = set()
        for cat in face3d.OUTFIT_CATS:
            for k in studio_outfits(planner, age, sex, cat):
                if k not in seen:
                    seen.add(k)
                    v = idx["outfits"][k]
                    out.append([k, v[0], _cc_file(planner, v[1], downloads)])
    else:
        bit = face3d.AGE_BITS.get(age, 8)
        for p in photo_hair_db(planner)["parts"]:   # (Phase 2: by the parts' fields; the Baby planner keeps _hair_db)
            if p["sex"] in (sex, "u") and p["ages"] & bit:
                out.append([p["key"], p["name"], _cc_file(planner, idx["gzps"][p["key"]][1], downloads)])
    once = {}
    for x in out:   # (the same part in several packs: listed once, from the first)
        once.setdefault((x[1], x[2]), x)
    return sorted(once.values(), key=lambda x: (not x[2], x[1]))   # (custom content first)


def hair_colours(planner, age, sex, key, downloads=None):
    """(B) [[key, name, file], ...]: the same hairstyle as key in each colour the game has it in, for a Sim of this age
    and sex (from wardrobe, so custom content counts), key's own first. Colours of one style share a name but for
    the colour (`afhairbob_black`, `..._brown`) and the file they're in. [] if key isn't a hair part the game lists."""
    items = wardrobe(planner, age, sex, "hair", downloads)
    me = next((x for x in items if x[0] == key), None)
    stem = lambda nm: re.sub(r"_(?:black|brown|blond|red|grey)(_clone)?$", r"_*\1", (nm or "").lower())
    db = photo_hair_db(planner)["by_key"]
    col = lambda x: x + [(db.get(x[0]) or {}).get("colour", "")]   # (Phase 2: each with its colour by hairtone)
    if not me:
        return []
    fam = (db.get(me[0]) or {}).get("fam", "")
    if fam and not fam.startswith("n:"):   # (Phase 2: a style's colours share its family, whatever their names)
        same = [x for x in items if x is not me and x[2] == me[2] and (db.get(x[0]) or {}).get("fam") == fam]
        if same:
            return [col(me)] + [col(x) for x in same]
    if stem(me[1]) == (me[1] or "").lower():
        return [col(me)]
    return [col(me)] + [col(x) for x in items if x is not me and x[2] == me[2] and stem(x[1]) == stem(me[1])]


def _tex_mean(planner, name, alpha_min=8, inner=None, colourful=0.0):
    """(Phase 2) A texture's mean colour (sRGB 0-255) over texels at least alpha_min opaque, and their mean alpha (0-1),
    read small (64 wide); inner: (x0, y0, x1, y1) as parts of the width and height, to read only there (a face's
    cheeks); colourful: only that share of the texels furthest from grey (an eye texture's iris, not its white). None
    if it can't be read."""
    look = planner._texname(name) if name.startswith("##") else name
    try:
        got = planner.tex._load(look, 64, decode=True)
    except Exception:  # noqa: BLE001 - an odd custom texture is passed over
        got = None
    if not got:
        return None
    w, h, px = got
    x0, y0, x1, y1 = inner or (0, 0, 1, 1)
    keep = []
    for y in range(int(y0 * h), max(int(y0 * h) + 1, int(y1 * h))):
        for x in range(int(x0 * w), max(int(x0 * w) + 1, int(x1 * w))):
            o = 4 * (y * w + x)
            if o + 3 < len(px) and px[o + 3] >= alpha_min:
                keep.append(px[o:o + 4])
    if colourful and keep:
        keep.sort(key=lambda c: max(c[:3]) - min(c[:3]), reverse=True)
        keep = keep[:max(1, int(len(keep) * colourful))]
    if not keep:
        return None
    n = len(keep)
    return {"rgb": [round(sum(c[k] for c in keep) / n, 1) for k in range(3)], "alpha": round(sum(c[3] for c in keep) / n / 255, 3)}


_FACE_INNER = (0.3, 0.45, 0.7, 0.75)
# (Phase 4b) Where facial hair shows on a face texture, as the page's upper lip, chin and jaw readings (makeupColours)
_BEARD_AREAS = ([(0.34, 0.57, 0.66, 0.68)], [(0.34, 0.78, 0.66, 0.93)], [(0.12, 0.45, 0.26, 0.80), (0.74, 0.45, 0.88, 0.80)])


def _tex_areas(planner, name, areas=_BEARD_AREAS):
    """(Phase 4b) A face overlay's colour in each area, for facial hair: [[r, g, b, alpha], ...] with the colour weighted
    by alpha (sRGB 0-255, 0s where it's bare) and the alpha the mean over every texel in the area, so a sparse stubble
    reads fainter than a full beard. None if it can't be read."""
    look = planner._texname(name) if name.startswith("##") else name
    try:
        got = planner.tex._load(look, 64, decode=True)
    except Exception:  # noqa: BLE001 - an odd custom texture is passed over
        got = None
    if not got:
        return None
    w, h, px = got
    out = []
    for boxes in areas:
        n, sa, sc = 0, 0.0, [0.0, 0.0, 0.0]
        for x0, y0, x1, y1 in boxes:
            for y in range(int(y0 * h), max(int(y0 * h) + 1, int(y1 * h))):
                for x in range(int(x0 * w), max(int(x0 * w) + 1, int(x1 * w))):
                    o = 4 * (y * w + x)
                    if o + 3 < len(px):
                        a = px[o + 3] / 255
                        n += 1; sa += a
                        for k in range(3):
                            sc[k] += a * px[o + k]
        out.append([round(c / sa, 1) if sa else 0 for c in sc] + [round(sa / n, 3) if n else 0])
    return out   # (where a face texture holds the cheeks and nose: the skin's own colour)


def _rgb_near(rgb, table):
    """The key of table ({key: [r, g, b]}) nearest rgb, by plain distance."""
    return min(table, key=lambda k: sum((a - b) ** 2 for a, b in zip(rgb, table[k])))


_TONE_NAMES = {"", "custom", "light", "medium", "medium-dark", "medium dark", "dark", "s1", "s2", "s3", "s4"}


def custom_skin_name(name, pkg_path=""):
    """A custom skin's name for the photo menus: its own, unless that's only one of the game's tone names (makers
    often leave "Light"), when its package's file name reads better ("SleepyTabby_Imperfection_Ebony.package" ->
    "SleepyTabby Imperfection Ebony")."""
    name = str(name or "").strip()
    if name.lower() not in _TONE_NAMES or not pkg_path:
        return (name or "Custom")[:60]
    stem = os.path.splitext(os.path.basename(str(pkg_path)))[0]
    stem = re.sub(r"[_\s]+", " ", stem).strip()
    return (stem or name or "Custom")[:60]


def made_item_name(pkg_path):
    """(Phase 4b) The name a player gave something made in Make for the game, from its file ("Sims 2 Tracker Anna's
    green eyes.package" -> "Anna's green"), or "" for anything else: the game knows it only by an inner name such as
    "s2t_annasgreen_eyegray_rc9a911_s"."""
    m = re.fullmatch(r"Sims 2 Tracker (.+?) (?:facial hair|\S+)(?: \d+)?\.package", os.path.basename(str(pkg_path or "")), re.I)
    return m.group(1).strip()[:60] if m else ""


def photo_custom_items(planner, sex="f", age=3):
    """(Phase 2, 2.1) What photo Sims can wear from custom content and Studio's own made items, beside the game's:
    {"skin": [{"id", "name", "tone", "rgb"}], "eye": [{"id", "name", "eye", "rgb"}], "hair": [{"id", "name", "hair",
    "rgb"}], "makeup": {kind: [{"id", "name", "rgb", "alpha", "layer"}]}, "game": {"skin": {tone: rgb}, "eye": {...},
    "hair": {...}}}. Each custom item's colour is its texture's, and the game's are read the same way, so the page can
    set one against the other (its drawn colours are known only for the game's). "tone", "eye", "hair": the game's
    nearest, kept beside it in the photo Sim. Worked out once for each reading of the index."""
    import face3d
    cache = _cache(planner).setdefault("_photo_custom", {})
    if cache.get("idx") is not planner.install.idx:
        cache.clear(); cache["idx"] = planner.install.idx
    key = (sex, age)
    if key in cache:
        return cache[key]
    idx = planner.install.idx
    cat = face3d.genetics_catalog(idx)
    names = {k: {it["id"].lower(): it.get("name") or "Custom" for it in v} for k, v in cat.items()}
    fp = face3d.HEAD_PFX[age] + sex if age not in (0, 1, 5) else face3d.HEAD_PFX[age]
    fp = "af" if fp == "tf" else fp
    game = {"skin": {}, "eye": {}, "hair": {}}
    for t in (1, 2, 3, 4):
        got = _tex_mean(planner, "%sface-s%d" % (fp, t), inner=_FACE_INNER)
        if got:
            game["skin"][t] = got["rgb"]
    for e in PHOTO_EYES:
        got = _tex_mean(planner, "uuface-eye-" + e, alpha_min=128, colourful=0.15)
        if got:
            game["eye"][e] = got["rgb"]
    hair_parts = {}   # hairtone -> a hair part key in it, for its colour
    for k, v in sorted(idx.get("gzps", {}).items()):
        if len(v) > 8 and v[8] and not (v[5] or 0) & 3:
            hair_parts.setdefault(v[8], k)
    tones = {"0000000%d-0000-0000-0000-000000000000" % n: c for n, c in enumerate(PHOTO_HAIR, 1)}

    def hair_rgb(k):
        try:
            tex = planner._hair_materials(k)[1]
        except Exception:  # noqa: BLE001
            tex = None
        got = _tex_mean(planner, tex, alpha_min=128) if tex else None
        return got and got["rgb"]
    for guid, c in tones.items():
        if guid in hair_parts:
            got = hair_rgb(hair_parts[guid])
            if got:
                game["hair"][c] = got
    # (Phase 4b) the game's lipsticks and facial hair read the same way as custom ones, so the page can learn how a
    # texture's colour shows on the face from the game's items and judge Downloads and Studio-made ones by it
    game["lipstick"] = {t: m for t in sorted(photo_makeup().get("lipstick", {})) if (m := _tex_mean(planner, t))}
    if sex == "m" and age in (3, 4):
        game["beard"] = {"%s-%s" % (b, c): a for b in PHOTO_BEARDS if b for c in ("black", "brown", "blond", "red", "grey")
                         if (a := _tex_areas(planner, "%s-%s" % (b, c)))}
    out = {"skin": [], "eye": [], "hair": [], "makeup": {k: [] for k in PHOTO_CUSTOM_KINDS}, "game": game}
    pkgs, skin_pkg = idx.get("pkgs") or [], {}
    for v in (idx.get("skinfaces") or {}).values():
        if len(v) > 2 and isinstance(v[1], int) and 0 <= v[1] < len(pkgs):
            skin_pkg.setdefault(v[2], pkgs[v[1]])
    for guid in sorted({v[2] for v in (idx.get("skinfaces") or {}).values() if len(v) > 2}):
        layer = planner.skin_face(guid, age, sex)
        got = _tex_mean(planner, layer, inner=_FACE_INNER) if layer else None
        if got and game["skin"]:
            name = custom_skin_name(names["skin"].get(guid, ""), skin_pkg.get(guid, ""))
            out["skin"].append({"id": guid, "name": name, "tone": _rgb_near(got["rgb"], game["skin"]), "rgb": got["rgb"]})
    seen = set()
    for k, v in sorted((idx.get("overlays") or {}).items()):
        if len(v) < 8 or v[2] in seen or v[7] & 1:   # (flags 1: hidden from Create-a-Sim)
            continue
        seen.add(v[2])
        got = planner.overlay_layer(v[2], age, sex)
        if not got:
            continue
        if v[3] == "eye":
            m = _tex_mean(planner, got[0], alpha_min=128, colourful=0.15)
            if m and game["eye"]:
                made_name = made_item_name(pkgs[v[1]]) if isinstance(v[1], int) and 0 <= v[1] < len(pkgs) else ""
                out["eye"].append({"id": v[2], "name": made_name or (names["eye"].get(v[2]) or v[0] or "Custom")[:60], "eye": _rgb_near(m["rgb"], game["eye"]), "rgb": m["rgb"]})
        elif v[3] in out["makeup"]:
            m = _tex_mean(planner, got[0])
            if m:
                made_name = made_item_name(pkgs[v[1]]) if isinstance(v[1], int) and 0 <= v[1] < len(pkgs) else ""
                out["makeup"][v[3]].append({"id": v[2], "name": made_name or (v[0] or "Custom")[:60], "rgb": m["rgb"], "alpha": m["alpha"], "layer": got[2],
                                            **({"areas": a} if v[3] in ("beard", "stubble") and (a := _tex_areas(planner, got[0])) else {})})
    for guid, part in sorted(hair_parts.items()):
        if guid in tones or re.fullmatch(_GAME_GUID, guid) or not re.fullmatch(_GUID, guid):
            continue
        rgb = hair_rgb(part)
        if rgb and game["hair"]:
            out["hair"].append({"id": guid, "name": names["hair"].get(guid, "Custom")[:60], "hair": _rgb_near(rgb, game["hair"]), "rgb": rgb})
    cache[key] = out
    return out


HAIR_GRID = 64   # (0.48) a hairstyle's outline, front on, as 64 x 64 cells
HAIR_HEAD = True   # (0.67, D1) hair behind the face and bald scalp left out of the outline (hair exam: top five 10 -> 15 of 17)


def _front_depths(V, T, box, grid):
    """For each cell of the grid over box (as hair_outline), the front-most depth (y, the head's forward axis) of the
    mesh there, or None where it doesn't reach."""
    x0, x1, z0, z1 = box
    cw, ch = (x1 - x0) / grid, (z1 - z0) / grid
    depth = [None] * (grid * grid)
    if cw <= 0 or ch <= 0:
        return depth
    P = [((v[0] - x0) / cw, (z1 - v[2]) / ch, v[1]) for v in V]
    for t in T:
        (ax, ay, ad), (bx, by, bd), (qx, qy, qd) = P[t[0]], P[t[1]], P[t[2]]
        area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
        if abs(area) < 1e-9:
            continue
        lx, hx = max(0, int(min(ax, bx, qx))), min(grid - 1, int(max(ax, bx, qx)))
        ly, hy = max(0, int(min(ay, by, qy))), min(grid - 1, int(max(ay, by, qy)))
        for y in range(ly, hy + 1):
            py = y + 0.5
            for x in range(lx, hx + 1):
                px = x + 0.5
                w0 = ((bx - px) * (qy - py) - (by - py) * (qx - px)) / area
                w1 = ((qx - px) * (ay - py) - (qy - py) * (ax - px)) / area
                if w0 >= 0 and w1 >= 0 and w0 + w1 <= 1:
                    i = y * grid + x
                    d = w0 * ad + w1 * bd + (1 - w0 - w1) * qd
                    if depth[i] is None or d > depth[i]:
                        depth[i] = d
    return depth


def _turned(V, turn, mid=(0.0, 0.0)):
    """(13 Dec 2026) The mesh's points turned round an upright axis (z) through mid (x, y) by turn radians, as a photo
    taken from that side sees them: x across, y depth. The same turn as the page's drawHead (round the head's middle)."""
    if not turn:
        return V
    c, s, mx, my = math.cos(turn), math.sin(turn), mid[0], mid[1]
    return [((v[0] - mx) * c - (v[1] - my) * s + mx, (v[0] - mx) * s + (v[1] - my) * c + my, v[2]) for v in V]


def hair_outline(V, T, box, grid=HAIR_GRID, head=None, turn=0.0, mid=(0.0, 0.0)):
    """Which cells of a grid laid over box (x0, x1, z0, z1, in the head's own space: x across, z up; row 0 at the
    top, column 0 at x0) the mesh covers seen front on, as bytes (a bit a cell, row by row). head (0.67, D1): the
    head's own meshes [(V, T), ...] (face and bald scalp); hair behind them doesn't count, as a photo can't show it.
    turn: seen from a photo taken that far round (0 is face on), round mid (the head's middle, x and y)."""
    depth = _front_depths(_turned(V, turn, mid), T, box, grid)
    shade = [None] * (grid * grid)
    for hv, ht in head or ():
        for i, d in enumerate(_front_depths(_turned(hv, turn, mid), ht, box, grid)):
            if d is not None and (shade[i] is None or d > shade[i]):
                shade[i] = d
    on = bytearray(grid * grid // 8)
    for i, d in enumerate(depth):
        if d is not None and (shade[i] is None or d >= shade[i] - 0.002):   # (within 2 mm of the skin: lying on it)
            on[i >> 3] |= 1 << (i & 7)
    return bytes(on)


def hair_outlines(planner, age, sex, box, start=0, count=40, downloads=None, head=False, turn=0.0, mid=(0.0, 0.0), only=None):
    """(0.48) {"total", "items": [[key, name, file, outline (base64 of hair_outline, "" if it can't be read)], ...]}
    for the hairstyles a Sim of this age and sex can wear (wardrobe's, custom content first), count of them from
    start; each worked out once (meshes only, no textures). downloads: that game folder's Downloads, readied first, as
    the wardrobe route does (the cache goes with each reading of the install)."""
    box = tuple(round(float(b), 4) for b in box)
    out = []
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if downloads:
            planner.install.ready(downloads)
        items = wardrobe(planner, age, sex, "hair", downloads)
        if only is not None:   # (Phase 4b, 2c: only the items being tried on)
            items = [x for x in items if x[0] in only]
        cache = _cache(planner).setdefault("_hair_outlines", {})
        if cache.get("idx") is not planner.install.idx:
            cache.clear(); cache["idx"] = planner.install.idx
        shade = _head_meshes(planner, age, sex) if head else None   # (0.67, D1: the head and bald scalp hide the hair behind them)
        for key, name, file in items[start:start + count]:
            got = cache.get((key, box, bool(head), age, sex, turn, mid))   # (0.72c: the head and scalp depend on the age and sex)
            if got is None:
                got = ""
                try:
                    mname = planner._hair_materials(key)[0]
                    hm = planner._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
                    if hm and hm.v and hm.t:
                        got = base64.b64encode(hair_outline(hm.v, hm.t, box, head=shade, turn=turn, mid=mid)).decode()
                except Exception as e:  # noqa: BLE001 - one odd custom hair shouldn't stop the rest
                    log.info("Studio: the outline of hairstyle %s couldn't be made: %s", key, e)
                    got = ""
                if len(cache) > 4000:
                    cache.clear(); cache["idx"] = planner.install.idx
                cache[(key, box, bool(head), age, sex, turn, mid)] = got
            out.append([key, name, file, got, (photo_hair_db(planner)["by_key"].get(key) or {}).get("colour", "")])   # (Phase 2: its colour by hairtone)
    return {"total": len(items), "items": out}


# (0.67, D3) A photo Sim's hairstyle made to their photo: the hair outside the head's own outline (seen front on)
# moved in or out from the head by a smooth factor round the head, so the hairstyle's outline comes closer to the
# hair in the photo. The roots and everything inside the head's outline stay where they are, the depth is kept (the
# back stays the style's own), and the factor is held to HAIR_SHAPE_RANGE so it never becomes something the game
# wouldn't draw. Stored with the photo Sim as "hshape": the factor's logarithm as a short Fourier series round the
# head (1 + 2 * HAIR_SHAPE_K numbers).
HAIR_SHAPE_K = 4
HAIR_SHAPE_RANGE = (0.9, 1.4)   # (shrinking further followed the photo's hair finder, which misses the soft edges of short hair)
HAIR_SHAPE_BINS = 72


def _head_meshes(planner, age, sex):
    """[(V, T), ...]: the plain head of that age and sex and its bald scalp (elders wear the adult one)."""
    rig, _why = planner.rig()
    hm0 = (rig or {}).get("heads", {}).get((age, sex))
    pfx = {5: "bu", 0: "pu", 1: "cu", 2: "t" + sex, 3: "a" + sex, 4: "a" + sex}.get(age, "a" + sex)   # (0.72c: 0 is a toddler, "pu"; 5 a baby)
    sc = planner._mesh(pfx + "hairbald")
    return [(m.v, m.t) for m in (hm0, sc) if m and m.v and m.t]


def head_profile(meshes, bins=HAIR_SHAPE_BINS):
    """(cx, cz, radii): the head seen front on, as a centre (across, up; a little above the middle, so rays reach
    the sides, top and chin) and its outline's distance from there in each of `bins` directions round it (bin 0
    pointing left of centre, at -180 degrees, then anticlockwise)."""
    pts = [(v[0], v[2]) for V, _t in meshes for v in V]
    if not pts:
        return None
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    cx, cz = (min(xs) + max(xs)) / 2, min(zs) + 0.6 * (max(zs) - min(zs))
    R = [None] * bins
    gap = 0.25 * min(max(xs) - min(xs), max(zs) - min(zs)) * math.pi / bins   # (a quarter of a direction's width near the outline)
    for V, T in meshes:   # (along every triangle edge, so a direction between two points still gets its reach)
        for t in T:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                steps = max(1, min(400, math.ceil(math.hypot(V[b][0] - V[a][0], V[b][2] - V[a][2]) / max(gap, 1e-6))))
                for q in range(steps):
                    f = q / steps
                    x, z = V[a][0] + f * (V[b][0] - V[a][0]), V[a][2] + f * (V[b][2] - V[a][2])
                    r = math.hypot(x - cx, z - cz)
                    k = int((math.atan2(z - cz, x - cx) + math.pi) / (2 * math.pi) * bins) % bins
                    if R[k] is None or r > R[k]:
                        R[k] = r
    if all(r is None for r in R):
        return None
    for k in range(bins):   # (a direction nothing reached: between its nearest neighbours')
        if R[k] is None:
            lo = next((R[(k - d) % bins] for d in range(1, bins) if R[(k - d) % bins] is not None), 0.0)
            hi = next((R[(k + d) % bins] for d in range(1, bins) if R[(k + d) % bins] is not None), 0.0)
            R[k] = (lo + hi) / 2
    return cx, cz, R


def _head_profile_of(planner, age, sex):
    """head_profile of that age and sex's plain head and scalp, worked out once per reading of the game's files."""
    cache = _cache(planner).setdefault("_head_profiles", {})
    rig = (planner.rig()[0] or {}).get("heads")
    if cache.get("rig") is not rig:
        cache.clear(); cache["rig"] = rig
    if (age, sex) not in cache:
        cache[(age, sex)] = head_profile(_head_meshes(planner, age, sex))
    return cache[(age, sex)]


def _profile_at(R, a):
    bins = len(R)
    u = (a + math.pi) / (2 * math.pi) * bins - 0.5
    k = math.floor(u)
    f = u - k
    return R[k % bins] * (1 - f) + R[(k + 1) % bins] * f


def hair_shape_factor(shape, a, rng=HAIR_SHAPE_RANGE):
    """The reshape's factor in direction a (radians, as head_profile's), held to HAIR_SHAPE_RANGE."""
    v = shape[0] if shape else 0.0
    for k in range(1, (len(shape) - 1) // 2 + 1):
        v += shape[2 * k - 1] * math.cos(k * a) + shape[2 * k] * math.sin(k * a)
    lo, hi = rng
    return min(hi, max(lo, math.exp(v)))


def hair_reshape(shape, prof, rng=HAIR_SHAPE_RANGE):
    """A function giving a hair mesh's points (x across, y forward, z up) moved by this shape (see above), or None
    for no change."""
    if not shape or not prof or not any(abs(x) > 1e-4 for x in shape):
        return None
    cx, cz, R = prof

    def move(V):
        out = []
        for v in V:
            dx, dz = v[0] - cx, v[2] - cz
            r = math.hypot(dx, dz)
            a = math.atan2(dz, dx)
            rs = _profile_at(R, a)
            if r <= rs or r < 1e-9:
                out.append((v[0], v[1], v[2]))
                continue
            k = (rs + hair_shape_factor(shape, a, rng) * (r - rs)) / r
            out.append((cx + dx * k, v[1], cz + dz * k))
        return out
    return move


def _hair_reach(bits, known, box, prof, grid=HAIR_GRID):
    """For each direction round the head: (how far the hair reaches past the head's outline, in metres, or 0 if none;
    whether that reach is certain: False where the photo stops before the hair does). bits, known: bytes of a grid as
    hair_outline's (known None: the whole grid)."""
    cx, cz, R = prof
    x0, x1, z0, z1 = box
    cw, ch = (x1 - x0) / grid, (z1 - z0) / grid
    bins = len(R)
    hit = [[] for _ in range(bins)]
    edge = [None] * bins   # (the nearest unknown cell past the head in each direction)
    on = lambda b, i: (b[i >> 3] >> (i & 7)) & 1   # noqa: E731
    for j in range(grid):
        for i in range(grid):
            n = j * grid + i
            x, z = x0 + (i + 0.5) * cw, z1 - (j + 0.5) * ch
            a = math.atan2(z - cz, x - cx)
            k = int((a + math.pi) / (2 * math.pi) * bins) % bins
            out = math.hypot(x - cx, z - cz) - R[k]
            if out <= 0:
                continue
            if known is not None and not on(known, n):
                edge[k] = out if edge[k] is None else min(edge[k], out)
            elif on(bits, n):
                hit[k].append(out)
    step = 1.6 * max(cw, ch)
    res = []
    for k in range(bins):
        reach = 0.0
        for d in sorted(hit[k]):   # (outwards from the head while the hair carries on: a stray patch further out doesn't count)
            if d - reach > step:
                break
            reach = d
        res.append((reach, edge[k] is None or edge[k] > reach + step))
    return res


def _solve(A, b):
    """x for A x = b (a small square system, Gaussian elimination with pivoting); None if it's singular."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [M[r][q] - f * M[c][q] for q in range(n + 1)]
    return [M[i][n] / M[i][i] for i in range(n)]


def _iou(a, b, known, grid=HAIR_GRID):
    both = any_ = 0
    for n in range(grid * grid):
        if known is not None and not (known[n >> 3] >> (n & 7)) & 1:
            continue
        p, q = (a[n >> 3] >> (n & 7)) & 1, (b[n >> 3] >> (n & 7)) & 1
        both += p & q
        any_ += p | q
    return both / any_ if any_ else 0.0


def turned_reshape(shape, prof, turn=0.0, mid=(0.0, 0.0), rng=HAIR_SHAPE_RANGE):
    """(Phase 4b group 4) hair_reshape's move made in a view turned by turn round mid (prof: the head seen from that
    side), as a function of the mesh's own points; None for no change."""
    move = hair_reshape(shape, prof, rng)
    if move is None or not turn:
        return move
    return lambda V: _turned(move(_turned(V, turn, mid)), -turn, mid)


def _turned_profile(planner, age, sex, turn, mid):
    """head_profile of the head seen from a photo turned by turn round mid."""
    if not turn:
        return _head_profile_of(planner, age, sex)
    return head_profile([(_turned(V, turn, mid), T) for V, T in _head_meshes(planner, age, sex)])


def hair_shape_fit(planner, age, sex, key, box, photo, known, downloads=None, truth=None, rng=HAIR_SHAPE_RANGE, k=HAIR_SHAPE_K,
                   turn=0.0, mid=(0.0, 0.0), start=None):
    """(0.67, D3) {"shape": [...] (as hair_reshape's; [] when it doesn't help), "before", "after": how closely the
    hairstyle's outline matches the photo's hair (shared cells over all, 0-1) before and after}. photo, known: the
    photo's hair and which cells the photo covers, as hair_outline's bytes over box. truth (the bench's hairstyle
    exam): the key of the style really worn; adds "truth": [overlap with its outline before, after]. rng, k: the
    factor's range and the number of waves (the bench's measuring only: stored shapes use the defaults).
    (Phase 4b group 4) turn, mid: a photo taken that far round (as hair_outline's), the shape then made in that view
    (turned_reshape); start: a move made first (the face-on photo's, for a turned one); adds "move": the two as one
    function of the mesh's points, or None."""
    box = tuple(float(b) for b in box)
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if downloads:
            planner.install.ready(downloads)
        if key not in planner.install.idx.get("gzps", {}):
            raise Bad("that hairstyle isn't in the game or its Downloads folder")
        mname = planner._hair_materials(key)[0]
        hm = planner._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
        if not (hm and hm.v and hm.t):
            raise Bad("that hairstyle's mesh couldn't be read")
        head = _head_meshes(planner, age, sex)
        prof = _turned_profile(planner, age, sex, turn, mid)
        if not prof:
            raise Bad("the head's mesh couldn't be read")
        V0 = start(hm.v) if start else hm.v
        ours = hair_outline(V0, hm.t, box, head=head, turn=turn, mid=mid)
        before = _iou(ours, photo, known)
        want, have = _hair_reach(photo, known, box, prof), _hair_reach(ours, None, box, prof)
        lo, hi = rng
        cell = max(box[1] - box[0], box[3] - box[2]) / HAIR_GRID
        rows = []
        bins = len(prof[2])
        for d in range(bins):
            (wp, sure), (hp, _s) = want[d], have[d]
            if not sure or hp < 1.5 * cell:   # (the photo doesn't show the end, or the style has no hair there to move)
                continue
            rows.append(((d + 0.5) / bins * 2 * math.pi - math.pi, math.log(min(hi, max(lo, wp / hp)))))
        n = 1 + 2 * k
        shape = []
        if len(rows) >= n:
            A = [[0.0] * n for _ in range(n)]
            b = [0.0] * n
            for a, y in rows:
                f = [1.0] + [g for w in range(1, k + 1) for g in (math.cos(w * a), math.sin(w * a))]
                for i in range(n):
                    b[i] += f[i] * y
                    for j in range(n):
                        A[i][j] += f[i] * f[j]
            for i in range(n):   # (a gentle hold on each wave, firmer on the finer ones: smooth shapes only)
                A[i][i] += 0.05 * len(rows) / bins * (1 + (i + 1) // 2) ** 2
            shape = [round(max(-0.5, min(0.5, v)), 4) for v in _solve(A, b) or []]
        move = turned_reshape(shape, prof, turn, mid, rng)
        made = hair_outline(move(V0), hm.t, box, head=head, turn=turn, mid=mid) if move else ours
        after = _iou(made, photo, known)
        if after <= before:   # (kept only when the outline comes closer to the photo's hair)
            shape, made, after, move = [], ours, before, None
        out = {"shape": shape, "before": round(before, 4), "after": round(after, 4)}
        if start or turn:
            out["move"] = (lambda V, a=start, b=move: b(a(V))) if start and move else move or start
        tname = planner._hair_materials(truth)[0] if truth and truth in planner.install.idx.get("gzps", {}) else None
        tm = planner._mesh(tname[:-len("_tslocator_gmdc")]) if tname else None
        if tm and tm.v and tm.t:
            real = hair_outline(tm.v, tm.t, box, head=head)
            out["truth"] = [round(_iou(ours, real, None), 4), round(_iou(made, real, None), 4)]
        return out


# (0.50) What an outfit looks like, for the closest to a photo: its main colours and how much of each limb it
# covers, from its own mesh (arms down, as Sims stand), bone weights and texture. Each point goes with its strongest
# bone: these are the skeleton's bone numbers (as face3d.ARM_BONES), checked on an adult's skeleton.
LOOK_PARTS = {"top": {2, 3, 4, 5, 9, 24, 40}, "up": {10, 11, 51, 25, 26, 53}, "fore": {12, 13, 27, 28, 50, 52},
              "thigh": {41, 45}, "shin": {42, 46}}


class _WithBones(dict):
    """An empty pose (nothing turned) that asks _body_mesh for each part's bone weights ("rig")."""
    skin = True


def outfit_look(planner, okey, head):
    """{"top": [r, g, b] or None, "low": [r, g, b] or None, "cover": [upper arm, forearm, thigh, shin], each 0-1 or
    -1 where the outfit has no points}, or None if it can't be read. Cloth is what isn't see-through over the skin."""
    v = planner.install.idx.get("outfits", {}).get(okey)
    parts = planner._body_mesh(v, okey, -1e9, _WithBones(), head) if v else None
    if not parts:
        return None
    acc = {r: [0, 0, 0, 0, 0] for r in LOOK_PARTS}   # (red, green, blue, cloth, all)
    for mesh, cloth, skin in parts:
        rig, img = mesh.get("rig"), planner.tex._load(cloth, 64)
        if not rig or not img:
            continue
        w, h, px = img
        uvb, idx = base64.b64decode(mesh["uv"]), base64.b64decode(rig["idx"])
        uv = struct.unpack("<%df" % (len(uvb) // 4), uvb)
        for j in range(min(mesh["n"], len(idx) // 4, len(uv) // 2)):
            part = next((r for r, bones in LOOK_PARTS.items() if idx[4 * j] in bones), None)
            if not part:
                continue
            x, y = min(w - 1, max(0, int(uv[2 * j] * w))), min(h - 1, max(0, int(uv[2 * j + 1] * h)))
            o, a = 4 * (y * w + x), acc[part]
            a[4] += 1
            if not skin or px[o + 3] >= 128:
                a[0] += px[o]; a[1] += px[o + 1]; a[2] += px[o + 2]; a[3] += 1
    colour = lambda r: [round(acc[r][i] / acc[r][3]) for i in range(3)] if acc[r][3] else None
    return {"top": colour("top"), "low": colour("thigh") or colour("shin"),
            "cover": [round(acc[r][3] / acc[r][4], 2) if acc[r][4] else -1 for r in ("up", "fore", "thigh", "shin")]}


def outfit_looks(planner, age, sex, start=0, count=25, downloads=None, only=None):
    """(0.50) {"total", "items": [[key, name, file, look (outfit_look's, or None)], ...]} for the everyday outfits a
    Sim of this age and sex can wear (wardrobe's, as a photo Sim's own clothes are their everyday ones), count of them
    from start; each worked out once per reading of the install. The lock is let go between outfits, so Sims waiting
    to be drawn don't wait for the whole batch."""
    work = planner.__dict__.setdefault("_work", threading.Lock())
    with work:
        if downloads:
            planner.install.ready(downloads)
        every = set(studio_outfits(planner, age, sex, "everyday"))
        items = [x for x in wardrobe(planner, age, sex, "outfit", downloads) if x[0] in every and (only is None or x[0] in only)]
        cache = _cache(planner).setdefault("_outfit_looks", {})
        if cache.get("idx") is not planner.install.idx or len(cache) > 4000:
            cache.clear(); cache["idx"] = planner.install.idx
        head = planner.model.head(age, sex)
    out = []
    for key, name, file in items[start:start + count]:
        if (key, age, sex) not in cache:
            with work:
                try:
                    look = outfit_look(planner, key, head) if head and head.v else None
                except Exception as e:  # noqa: BLE001 - one odd custom outfit shouldn't stop the rest
                    log.info("Studio: the look of outfit %s couldn't be read: %s", key, e)
                    look = None
            cache[(key, age, sex)] = look
        out.append([key, name, file, cache[(key, age, sex)]])
    return {"total": len(items), "items": out}


def wear_on(planner, game, out, age, sex, stance, outfit=None, hair=None, tone=None, skin_guid="", hshape=None, shape=None, bottom=None):
    """The Sim in out (sim_face's or photo_face's) wearing this outfit or hairstyle instead (keys from wardrobe).
    tone, skin_guid: their skin, as sim_face had it (a custom skin's body under the clothes). hshape (0.67, D3): the
    hairstyle made to a photo (hair_reshape's shape). shape (0.72): face3d.body_shape's, for a fat or fit Sim.
    bottom (Make for the game): the bottom worn under a top outfit instead of its own (a bottom being recoloured);
    without one, nothing changes."""
    import face3d
    face = out.get("face") or {}
    if tone is None:
        m = re.search(r"face-s(\d)", (face.get("tex") or [""])[0] or "")
        tone = int(m.group(1)) if m else 2
    bit = face3d.AGE_BITS.get(age, 8)
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if outfit and not any(outfit in studio_outfits(planner, age, sex, c) for c in face3d.OUTFIT_CATS):
            raise Bad("it isn't made for their age and sex")
        if bottom:
            bv = planner.install.idx.get("outfits", {}).get(bottom)
            if not outfit or not bv or bv[5] != 16 or not (bv[2] or 0) & (8 if age == 3 else bit) or (bv[3] and not bv[3] & face3d.GENDER_BITS[sex]):
                raise Bad("it isn't made for their age and sex")
        if hair:
            p = photo_hair_db(planner)["by_key"].get(hair) or planner._hair_db()["by_key"].get(hair)   # (Phase 2: either list's)
            if not p or p["sex"] not in (sex, "u") or not p["ages"] & bit or (p["name"].startswith("casie_") and not p.get("cc")):
                raise Bad("it isn't made for their age and sex")
        try:
            planner._whole, planner._studio, planner._anim_key, planner._partner_age = True, True, "", None
            planner._stance_key = stance if stance in face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS else ""
            planner._turns = planner._head_turns = None
            planner._turns = planner._pose_turns(age, sex, None)
            rig, _ = planner.rig(game)
            href = ((rig or {}).get("heads") or {}).get((age, sex)) or planner.model.head(age, sex)
            if outfit:
                body = planner.body(outfit, age, sex, tone, href, skin_guid or "", shape=shape if shape and (any(shape[:2]) or shape[2]) else None,
                                    **({"bottom": bottom} if bottom else {}))
                if not body:
                    raise Bad("its file couldn't be read")
                body["own"] = False
                face["body"] = body
            if hair:
                was = (face.get("hair") or {}).get("more")
                move = hair_reshape(hshape, _head_profile_of(planner, age, sex)) if hshape else None
                got = planner._hair_entry(hair, planner.install.idx["gzps"][hair][0], scalp=face3d.scalp_texture(age, sex, tone), own=True, reshape=move)   # (the part's key, then its name, as _parent_face asks)
                if not got:
                    raise Bad("its file couldn't be read")
                if was:
                    got.setdefault("more", []).extend(was)   # (a beard or moustache stays)
                face["hair"] = got
        finally:
            planner._whole, planner._studio, planner._anim_key, planner._partner_age = False, False, "", None
            planner._turns = planner._head_turns = None
    return face3d._drop_private(out)


def _wear_args(qs):
    """(outfit key or None, hair key or None) from a request; Bad if they aren't keys."""
    o, hk = qs.get("wear", [""])[0], qs.get("whair", [""])[0]
    for k in (o, hk):
        if k and not re.fullmatch(WEAR_KEY, k):
            raise Bad("bad request")
    return o or None, hk or None


def _game_of(h, hood_key):
    """The game's save folder for a neighbourhood (where its Downloads and the rig are found), or None."""
    hood = h._hood(hood_key) if hood_key else None
    hood_dir = h.watcher.hood_path(hood) if hood else None
    return discovery.user_dir_of(hood_dir) if hood_dir else None


def _sound_sets(h, fresh=False):
    """The game's sound sets (studio/sound.py), from every game folder the tracker knows. The game folders are walked
    again only when the list is asked for (fresh) or after 10 minutes, not for every sound played."""
    import discovery
    from studio import sound
    # (the game folders walked without the Studio's lock, so a save or autosave never waits for it)
    if fresh or time.time() - _sound_pkgs["at"] > 600:
        pkgs = []
        for root in discovery.game_folders(discovery.game_installs()):
            for dp, dn, fn in os.walk(root):
                if os.path.basename(dp).lower() == "sound" and os.path.basename(os.path.dirname(dp)).lower() == "res":
                    pkgs += [os.path.join(dp, f) for f in fn if f.lower().endswith(".package")]
        with _lock:
            _sound_pkgs.update(at=time.time(), pkgs=pkgs)
    with _lock:
        pkgs = list(_sound_pkgs["pkgs"])
    return sound.sound_sets(pkgs)


def voice_lines(h, code):
    """(0.84) {speaker, name, moods: [[key, name, lines]], lines: [[name, mood, clips]]} of one speaker's voice lines
    (studio/voices.py); made from the game's files the first time (about half a minute), then kept."""
    from studio import voices
    if code not in voices.CODES:
        return {"error": "Couldn't list that voice: it isn't one the tracker knows. Try again."}
    sets = [x for x in _sound_sets(h) if x["group"] == "voice"]
    if not sets:
        return {"error": "Couldn't list the voices: the tracker didn't find the game's voice files.", "lines": [], "moods": []}
    try:
        idx = voices.index(sets, _scenes(h).root)
    except (OSError, ValueError, struct.error) as e:
        return {"error": "Couldn't name the game's voices: %s. Try again." % (getattr(e, "strerror", None) or e)}
    got = voices.lines_for(idx, code)
    count = {}
    for l in got:
        count[l[1]] = count.get(l[1], 0) + 1
    return {"speaker": code, "name": dict(voices.SPEAKERS)[code],
            "moods": [[k, t, count[k]] for k, t in voices.MOOD_NAMES.items() if count.get(k)],
            "lines": [[voices.label(e), m, c] for e, m, c in got]}


def _send_path(h, path, ctype, extra):
    """(0.75) A big file sent from the disk in pieces, never read whole into memory (a finished 1080-line music video
    can be several hundred MB), with the tracker's own security headers."""
    import shutil
    import server
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        h.send_response(200)
        h.send_header("Content-Type", ctype)
        h.send_header("Content-Length", str(size))
        for k, v in {**server.SECURITY_HEADERS, **extra}.items():
            h.send_header(k, v)
        h.end_headers()
        try:
            shutil.copyfileobj(f, h.wfile, 1 << 20)
        except (ConnectionError, OSError):
            h.close_connection = True   # (the window closed or reloaded part way)


def _send_range(h, path, ctype, extra):
    """(1.07) As _send_path, answering a Range request ("bytes=a-b", one range) with just those bytes, so the video
    editor's preview can jump to any moment of a long clip without fetching all of it."""
    import server
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", (h.headers.get("Range") or "").strip())
        start, end = 0, size - 1
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start, end = int(m.group(1)), min(size - 1, int(m.group(2))) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            if start >= size or start > end:
                h.send_response(416)
                h.send_header("Content-Range", f"bytes */{size}")
                h.send_header("Content-Length", "0")
                for k, v in server.SECURITY_HEADERS.items():
                    h.send_header(k, v)
                h.end_headers()
                return
        part = m is not None and (m.group(1) or m.group(2))
        h.send_response(206 if part else 200)
        h.send_header("Content-Type", ctype)
        h.send_header("Accept-Ranges", "bytes")
        h.send_header("Content-Length", str(end - start + 1))
        if part:
            h.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        for k, v in {**server.SECURITY_HEADERS, **extra}.items():
            h.send_header(k, v)
        h.end_headers()
        f.seek(start)
        left = end - start + 1
        try:
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                h.wfile.write(chunk)
                left -= len(chunk)
        except (ConnectionError, OSError):
            h.close_connection = True


def _scenes(h):
    data_dir = os.path.dirname(os.path.abspath(h.store.path))
    return Scenes(data_dir)


# ---- Phase 4b group 2c: closer custom content online (studio/online.py reads Mod The Sims' listings; the page ranks
# the cover pictures by SigLIP 2's picture half, MODEL below, and offers the closest; nothing goes in but by Add from
# Mod The Sims). On since release "models-1" was published (15 Dec 2026); ONLINE_ON switches it off.
ONLINE_ON = True
# SigLIP 2 B/16 at 224 (Google, Apache 2.0), its picture half made into ONNX here, with 8-bit weights (MatMulNBits:
# the sums stay in full precision; the same results as the full model, 0.9999 alike, in ONNX Runtime Web 1.31.1).
# Fetched from the tracker's own GitHub release "models-1" (owner, 15 Dec 2026) when the player first uses Find online,
# kept in <data>/studio/models, never kept or served unless it matches (credit: vendor/onnx/LICENSE-siglip2.txt).
MODEL = {"name": "siglip2_b16_224_img_w8.onnx", "size": 107147842,
         "sha256": "a090e1c6a4ea431a1c9c8ee121622e0f175a18249a135f2d01a4670844b4a6dd",
         "url": "https://github.com/Albinoboy64/sims2-tracker/releases/download/models-1/siglip2_b16_224_img_w8.onnx"}
_finders = {}
_model_job = {"state": "idle"}


def _finder(h):
    from studio import online
    root = _scenes(h).root
    with _lock:
        if root not in _finders:
            _finders[root] = online.Finder(root)
        return _finders[root]


def model_path(h):
    return os.path.join(_scenes(h).root, "models", MODEL["name"])


def model_bytes(h):
    """The matching model's bytes if it's here and is the one checked, else None."""
    path = model_path(h)
    try:
        with open(path, "rb") as f:
            data = f.read(MODEL["size"] + 1)
    except OSError:
        return None
    if len(data) != MODEL["size"] or not MODEL["sha256"] or hashlib.sha256(data).hexdigest() != MODEL["sha256"]:
        return None
    return data


def installed_pages(h, hood_key):
    """The Mod The Sims pages (numbers) whose files are in this game's Downloads folder, from the record the Custom
    content page keeps of where each file came from (Add from Mod The Sims, Keep, or linked by hand). A file taken out
    since (Undo, or deleted) no longer counts."""
    import ccsources
    m = re.match(r"(\d+)~", hood_key or "")
    game = _game_of(h, hood_key) if m else None
    if not game:
        return []
    dl = os.path.abspath(discovery.downloads_of(game))
    out = set()
    for rel, e in ccsources.Sources(os.path.dirname(os.path.abspath(h.store.path))).all(int(m.group(1))).items():
        path = os.path.abspath(os.path.join(dl, str(rel)))
        if isinstance(e, dict) and type(e.get("page")) is int and path.startswith(dl + os.sep) and os.path.isfile(path):
            out.add(e["page"])
    return sorted(out)


def online_find(h, qs):
    from studio import online
    kind, sex, age = qs.get("kind", [""])[0], qs.get("sex", [""])[0], qs.get("age", ["a"])[0] or "a"
    if (kind, sex) not in online.LISTINGS or age not in online.ATS_AGES:
        raise Bad("bad request")
    fd = _finder(h)
    hood = qs.get("hood", [""])[0]
    return {"on": ONLINE_ON, "job": fd.view(), "items": fd.items(kind, sex, age), "model": os.path.isfile(model_path(h)),
            "model_job": dict(_model_job), "model_mb": round(MODEL["size"] / 1e6),
            "installed": installed_pages(h, hood) if hood else []}


_trials = {}   # studio root -> the open try's planner and keys


def trial_for(h, planner, game):
    """(block B) The open try's planner and its items' keys ({key: [kind, Mod The Sims number]}), made once a try and
    again when the main index changes; None without a try ready. Reading a few packages takes a moment."""
    import face3d
    fd = _finder(h)
    t = fd.trial
    if not t or t.get("state") != "ready":
        return None
    root = _scenes(h).root
    work = planner.__dict__.setdefault("_work", threading.Lock())
    with work:
        planner.install.ready(discovery.downloads_of(game))
        base = planner.install.idx
        got = _trials.get(root)
        if got and got["id"] == t["id"] and got["base"] is base:
            return got
        pkgs = [p for it in t["items"] for p in it["packages"]]
        owner = {p: it["n"] for it in t["items"] for p in it["packages"]}
        found = face3d._scan_packages([(p, True) for p in pkgs])
        tp = face3d.trial_planner(planner, face3d.overlay_index(base, found, pkgs), "t%s-" % t["id"][-6:])
        keys, meshless = {}, {}
        for p in pkgs:
            parts = found.get(p) or {}
            for k in parts.get("gzps") or {}:
                keys[k] = ["hair", owner[p]]
            for k in parts.get("outfits") or {}:
                v = tp.install.idx["outfits"].get(k)
                if v and v[1] >= len(base.get("pkgs") or []) and not face3d.part_has_mesh(tp, v, k):
                    meshless[owner[p]] = meshless.get(owner[p], 0) + 1   # (its mesh is another download's)
                    continue
                keys[k] = ["outfit", owner[p]]
        got = {"id": t["id"], "base": base, "keys": keys, "meshless": meshless, "planner": tp}
        _trials[root] = got
        return got


def trial_texture(h, tid):
    """A texture the open try's drawing pointed to (ids "t<try>-..."), or None."""
    got = _trials.get(_scenes(h).root)
    return got["planner"].texture(tid) if got and tid.startswith("t%s-" % got["id"][-6:]) else None


def online_try(h, qs):
    fd = _finder(h)
    out = {"job": fd.try_view(), "keys": {}, "meshless": {}, "installed": installed_pages(h, qs.get("hood", [""])[0])}
    game = _game_of(h, qs.get("hood", [""])[0])
    planner = h._get_planner()
    if game and fd.trial and fd.trial.get("state") == "ready" and h._planner_ready(planner):
        tr = trial_for(h, planner, game)
        out["keys"], out["meshless"] = tr["keys"], tr["meshless"]
    return out


def online_try_start(h, body):
    if set(body) - {"kind", "numbers", "who"} or body.get("kind") not in ("hair", "clothes") or not isinstance(body.get("numbers"), list) \
            or not re.fullmatch(r"[ptcyae][fm]", str(body.get("who", "af"))):
        raise Bad("bad request")
    if not ONLINE_ON:
        return {"error": "Finding custom content online isn't switched on yet."}
    from studio import online
    try:
        return {"job": _finder(h).try_start(body["kind"], body["numbers"], body.get("who", "af"))}
    except online.Busy as e:
        return {"error": str(e)}
    except ValueError:
        raise Bad("bad request") from None


def online_try_clear(h):
    _trials.pop(_scenes(h).root, None)
    return {"job": _finder(h).try_clear()}


def model_get(h):
    """(the player's click) Fetches the matching model in the background; the panel follows model_job."""
    from studio import online
    import savebackup
    if not ONLINE_ON:
        return {"error": "Finding custom content online isn't switched on yet."}
    path = model_path(h)
    with _lock:
        if _model_job.get("state") == "running":
            return {"model_job": dict(_model_job)}
        if os.path.isfile(path):
            return {"model_job": {"state": "done"}}
        try:
            savebackup.check_space(os.path.dirname(os.path.dirname(path)), MODEL["size"], "the picture-matching model")
        except ValueError as e:
            return {"error": str(e)}
        _model_job.clear()
        _model_job.update(state="running", progress=0.0, error="")

    def run():
        try:
            online.fetch_model(MODEL, path, progress=lambda p: _model_job.update(progress=round(p, 3)))
            _model_job.update(state="done", progress=1.0)
        except ValueError as e:
            _model_job.update(state="error", error=str(e))
        except OSError:
            _model_job.update(state="error", error="GitHub couldn't be reached. Check the internet connection and try again.")
        except Exception:  # noqa: BLE001
            log.exception("Studio: getting the picture-matching model failed")
            _model_job.update(state="error", error="Something went wrong. The details are in tracker.log.")
    threading.Thread(target=run, name="online-model", daemon=True).start()
    return {"model_job": dict(_model_job)}


def online_start(h, body):
    from studio import online
    kind, sex = body.get("kind"), body.get("sex")
    if (kind, sex) not in online.LISTINGS or not isinstance(body.get("pages", 0), int) or set(body) - {"kind", "sex", "pages", "places", "age"} \
            or not isinstance(body.get("places", False), bool) or body.get("age", "a") not in online.ATS_AGES:
        raise Bad("bad request")
    if not ONLINE_ON:
        return {"error": "Finding custom content online isn't switched on yet."}
    try:
        return {"job": _finder(h).start(kind, sex, body.get("pages") or None, body.get("places", False), body.get("age", "a"))}
    except online.Busy as e:
        return {"error": str(e)}


# ---- 0.73b: a photo Sim into the game as a saved Sim (studio/savedsim.py; written only by dbpf_write.MadeFolder) ----
_saved_world = {"key": None, "world": None}


def _game_running():
    import server
    return server.running_game() is not None


def _ingame_place(h, sc, hood_key):
    """(game folder, its install, MadeFolder) for the neighbourhood's game; Bad if it can't be found. Each game folder
    keeps its own record of what was made, in <data>/studio/games/<id>."""
    import discovery
    import madefiles
    from studio import dbpf_write
    game = _game_of(h, hood_key)
    if not game or not os.path.isdir(game):
        raise Bad("the game's folder for this neighbourhood wasn't found")
    install = discovery.install_for(game)
    if not install:
        raise Bad("the game that plays this neighbourhood wasn't found")
    gid = madefiles.game_id(game)   # (the id madefiles reads the record under, so the two never drift apart)
    made = dbpf_write.MadeFolder(discovery.downloads_of(game), os.path.join(sc.root, "games", gid), _game_running)
    return game, install, made


def _saved_sim_world(install, downloads):
    """cc_check's world for saved Sims: the install's packages (savedsim.game_packages) and Downloads (none there if
    the game has no Downloads folder). Kept while neither changes (each package's size and time), so a second saved
    Sim doesn't wait for the game's 1,700 packages again; a world that couldn't read the game isn't kept. (Part 9) Nor
    is one that couldn't open a file, or one a save has added to since (MadeFolder.save notes what it wrote there): after
    an Undo, Downloads looks as it did, but that file has gone."""
    from studio import cc_check, savedsim
    pkgs = savedsim.game_packages(install)

    import ccfolder   # (phase 5.5: the shared reading of Downloads, read again now, as this guards a write)
    got = ccfolder.reading(downloads, fresh=True)

    def stamp(paths, of=os.stat):
        out = []
        for p in paths:
            try:
                st = of(p)
                out.append((p, st.st_size, st.st_mtime_ns))
            except OSError:
                out.append((p, -1, -1))
        return tuple(out)
    dl = sorted(p for p in got.files() if p.lower().endswith(".package"))
    key = (os.path.normcase(install), os.path.normcase(downloads), stamp(pkgs), stamp(dl, got.stat))
    with _lock:
        if _saved_world["key"] == key and getattr(_saved_world["world"], "added", 0) == _saved_world.get("added"):
            return _saved_world["world"]
    world = cc_check.World.from_install(pkgs, downloads if os.path.isdir(downloads) else "")
    if world.game_read and world.premade_parts and not world.game_unreadable and not world.downloads_unreadable:
        with _lock:
            _saved_world.update(key=key, world=world, added=getattr(world, "added", 0))
    return world


def photo_sims_in_game(h, sc, hood_key):
    """The photo Sims the tracker put into this neighbourhood's game (not undone): [{file, tag, what, made, needs}]."""
    from studio import dbpf_write
    try:
        _, _, made = _ingame_place(h, sc, hood_key)
        m = made.manifest()
    except dbpf_write.Refused as e:
        return {"sims": [], "error": str(e)}
    except Bad:
        return {"sims": []}
    # every one still there, also a damaged or unfinished save (so its Undo shows): pending ones only while the file is
    out = [{"file": r["file"], "tag": r.get("tag"), "what": r.get("what"), "made": r.get("made"), "state": r["state"],
            "needs": len(r.get("needs_downloads") or [])}
           for r in m["made"] if r.get("place") == "savedsims" and not r.get("undone")
           and (r["state"] != "pending" or os.path.isfile(os.path.join(made.saved_sims, r["file"])))]
    return {"sims": out, "extra": EXTRA_SHAPE_IN_GAME}   # (Phase 4b, 2b: whether an extra face shape goes in, for the page's warning)


MADE_TONE_IN_GAME = True   # (17 Dec 2026: a photo Sim wearing a skin tone made in Studio goes in wearing it, not
# the nearest game tone; on since 18 Dec after its Legacy copy test: listed in the Sim Bin wearing it, a child made
# from two of them wore it, kept through Create-a-Sim's teen and elder, moved in, saved and loaded)


def _made_tone(planner, spec, downloads=None):
    """The family of the Studio-made skin tone a photo Sim wears, if Put in the game should write it
    (MADE_TONE_IN_GAME), or None: the game's own tones, a Downloads tone and an undone one go in as the nearest game
    tone, as before. (Sitting, 18 Dec) Downloads is read into the 3D index first: a tone made a moment ago isn't in it
    yet, and the Sim went in wearing a game tone without a word."""
    from studio import savedsim
    guid = str(spec.get("skin") or "").lower()
    if not MADE_TONE_IN_GAME or spec.get("fmt") != PHOTO_FORMAT or not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", guid) \
            or re.fullmatch(r"0000000[0-6]-0000-0000-0000-000000000000", guid):
        return None
    try:
        if downloads:
            planner.install.ready(downloads)
        savedsim.made_tone_parts(planner, guid, {})
    except (savedsim.Cannot, OSError, ValueError):
        return None
    return guid


def photo_sim_into_game(h, sc, body):
    """Make the photo Sim body["id"] as a saved Sim and save it into the game's SavedSims folder (the player's
    click, with the game closed: MadeFolder.save checks that, checks the package and writes it safely)."""
    from studio import dbpf_write, savedsim
    sid, age = body.get("id"), body.get("age") or None
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid) or (age is not None and age not in savedsim.AGES):
        raise Bad("bad request")
    spec = next((x for x in sc.photo_sims()["sims"] if x["id"] == sid), None)
    if spec is None:
        raise Bad("that photo Sim isn't one the Studio knows")
    planner = h._get_planner()
    if not h._planner_ready(planner) or planner.game_faces() is None:
        return {"error": "Couldn't put them in the game: the game's 3D files aren't read yet. Try again in a moment."}
    game, install, made = _ingame_place(h, sc, body.get("hood", ""))
    if _game_running():
        return {"error": "Couldn't put them in the game: The Sims 2 is open. Close the game, then try again."}
    if not EXTRA_SHAPE_IN_GAME:   # (Phase 4b, 2b: the extra shape stays in Studio until it's been tested in the game)
        spec = {k: v for k, v in spec.items() if k != "xs"}
    spec = _details_spec(spec)
    names, extra, made_now = _photo_names, {}, None

    def failed(msg):
        """(short sitting, 16 Dec) the Sim didn't go in: face details made for them just now come out again (Undo)."""
        if made_now:
            try:
                made.undo(made_now, "downloads")
            except dbpf_write.Refused:
                pass   # (still recorded, so the made list's Undo can take it out)
        return {"error": msg}
    if DETAILS_IN_GAME:   # (Phase 4b, 2b: marks and age lines as the Sim's own make-up, in the blush place)
        from studio import makeup
        try:
            fam, made_now = _details_into_game(planner, install, made, spec)
        except (makeup.MakeupError, dbpf_write.Refused) as e:
            return {"error": "Couldn't put them in the game: their face details couldn't be made: %s." % e}
        spec = {k: v for k, v in spec.items() if k not in ("agel", "marks")}
        if fam:
            # (Sitting A, 16 Dec) the 3D index must hold the file just made, or the saved Sim is written without it
            # and loads with no face details: read Downloads again now (only new or changed files are read)
            planner.install.ready(made.downloads)
            if not planner.overlay_layer(fam, 3, spec["sex"]):
                return failed("Couldn't put them in the game: their face details were made but couldn't be found "
                              "again in Downloads. Try again in a moment.")
            def names(sp, stage, fam=fam):
                out = _photo_names(sp, stage)
                got = planner.overlay_layer(fam, stage, sp["sex"]) if stage in (1, 2, 3, 4) else None
                if not got:
                    return out
                extra[got[0]] = fam
                blush = set(photo_makeup().get("blush") or {})
                rest = [x for x in out[2:] if x not in blush]
                return out[:2] + [got[0]] + rest
    try:
        try:
            tone = _made_tone(planner, spec, made.downloads)
            got = savedsim.make(planner, install, spec, names, age, **({"extra_families": extra} if names is not _photo_names else {}),
                                **({"skin_tone": tone} if tone else {}))   # (filled as the layers are named)
        except savedsim.Cannot as e:
            return failed("Couldn't put them in the game: %s." % e)
        world = _saved_sim_world(install, made.downloads)
        stem, n = got["file"], 2
        while os.path.lexists(os.path.join(made.saved_sims, stem + ".package")):
            stem, n = "%s %d" % (got["file"], n), n + 1
        try:
            rec = made.save(stem, got["raw"], world, "the saved Sim “%s”" % spec["name"], place="savedsims", tag=sid)
        except dbpf_write.Refused as e:
            return failed(str(e))
    except BaseException:   # (anything unexpected: their face details don't stay behind either; audit 20 Dec)
        failed("")
        raise
    # (details: their face details' file, so a family put in together can take it out again with them)
    return {"file": rec["file"], "age": got["age"], "held": got["held"], "kept_clothes": got["kept_clothes"],
            "needs": len(rec.get("needs_downloads") or []), **({"made_tone": True} if tone else {}),
            **({"details": made_now} if made_now else {})}


def photo_sim_out_of_game(h, sc, body):
    """Undo: the saved Sim's file moved out of SavedSims into the tracker's data folder (never deleted)."""
    from studio import dbpf_write
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        made.undo(body.get("file"), "savedsims")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True}


# (0.76) The player's own songs into the game's stations. The page sends a song in pieces (a request body holds at most
# 4 MB) into <data>/studio/gamesong.part, then asks for it to go into a station; the part file is removed after.
SONG_PART = "gamesong.part"


def _song_part(sc):
    return os.path.join(sc.root, SONG_PART)


def game_song_piece(sc, body):
    """Add one piece of the song being sent (at the offset the page says; 0 starts again)."""
    from studio import gamemusic
    at, total, b64 = body.get("at"), body.get("total"), body.get("b64")
    if not isinstance(at, int) or not isinstance(total, int) or not isinstance(b64, str) or isinstance(at, bool) \
            or not 0 <= at < total <= gamemusic.MAX_SONG or len(b64) > MAX_BODY:
        raise Bad("bad request")
    try:
        piece = base64.b64decode(b64, validate=True)
    except ValueError:
        raise Bad("that isn't part of a song") from None
    if not piece or at + len(piece) > total:
        raise Bad("that piece doesn't fit the song")
    path = _song_part(sc)
    with _lock:
        os.makedirs(sc.root, exist_ok=True)
        have = os.path.getsize(path) if os.path.isfile(path) else 0
        if at == 0:
            have = 0
        elif at != have:
            raise Bad("a piece of the song went missing. Choose it again")
        with open(path, "r+b" if at else "wb") as f:
            f.seek(at)
            f.write(piece)
            f.truncate()
    return {"have": at + len(piece)}


def game_songs(h, sc, hood_key):
    """The game's stations and the songs the tracker put in them (not undone): {stations, songs}."""
    from studio import dbpf_write, gamemusic
    try:
        _, _, made = _ingame_place(h, sc, hood_key)
    except Bad as e:
        return {"stations": [], "songs": [], "error": "Couldn't find the game's music: %s. Open a neighbourhood first." % e}
    stations = [{"key": k, "name": t} for k, t in gamemusic.stations(made.music)]
    try:
        m = made.manifest()
    except dbpf_write.Refused as e:
        return {"stations": stations, "songs": [], "error": str(e)}
    names = dict(gamemusic.STATIONS)
    songs = [{"file": r["file"], "station": r["station"], "station_name": names.get(r["station"], r["station"]),
              "what": r.get("what"), "made": r.get("made"), "state": r["state"],
              "id": str(r.get("sha256") or "")[:16]}   # (Phase 5, P9: "radio:<id>" plays it in Scene and the video editor)
             for r in m["made"] if r.get("place") == "music" and not r.get("undone")
             and (r["state"] != "pending" or os.path.isfile(os.path.join(made.music, r["station"], r["file"])))]
    return {"stations": stations, "songs": songs}


RADIO_ID = re.compile(r"[0-9a-f]{16}")


def radio_song(h, sc, sid):
    """(Phase 5, P9) A song the tracker put on a game's radio, for Scene's music and the video editor ("radio:<id>",
    the start of its SHA-256): (content type, path) from the record of the game folder of any copy of the game the
    tracker knows (place "music", not undone, the file still the size written). Read only; Bad if it isn't there."""
    import madefiles
    from studio import gamemusic
    if not isinstance(sid, str) or not RADIO_ID.fullmatch(sid):
        raise Bad("bad request")
    data = os.path.dirname(sc.root)
    for inst in h.store.instances():
        game = inst.get("path") or ""
        for r in madefiles.all_made(data, game):
            if r.get("place") != "music" or r.get("undone") or not str(r.get("sha256") or "").startswith(sid) \
                    or not gamemusic.STATION.fullmatch(str(r.get("station") or "")):
                continue
            if not isinstance(r.get("file"), str) or os.path.basename(r["file"]) != r["file"]:
                continue   # (only a plain file name in its station's folder)
            p = os.path.join(game, "Music", r["station"], r["file"])
            try:
                size = os.path.getsize(p)
            except OSError:
                continue
            if size == r.get("size") and 0 < size <= gamemusic.MAX_SONG:
                return ("audio/wav" if p.lower().endswith(".wav") else "audio/mpeg"), p
    raise Bad("that song isn't on the game's radio any more")


def game_song_in(h, sc, body):
    """Put the song sent in pieces into a station of the neighbourhood's game (the player's click, game closed)."""
    from studio import dbpf_write, gamemusic
    station, total, name = body.get("station"), body.get("total"), body.get("name")
    if not isinstance(station, str) or not gamemusic.STATION.fullmatch(station) or not isinstance(total, int) \
            or isinstance(total, bool) or not 0 < total <= gamemusic.MAX_SONG:
        raise Bad("bad request")
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    path = _song_part(sc)
    try:
        with open(path, "rb") as f:
            raw = f.read(gamemusic.MAX_SONG + 1)
    except OSError:
        return {"error": "Couldn't put it in the game: the song wasn't all sent. Choose it again."}
    if len(raw) != total:
        return {"error": "Couldn't put it in the game: the song wasn't all sent. Choose it again."}
    try:
        kind, seconds = gamemusic.check_song(raw)
    except gamemusic.SongError as e:
        return {"error": "Couldn't put it in the game: %s." % e}
    title = re.sub(r"[^A-Za-z0-9 _-]+", " ", name if isinstance(name, str) else "")
    title = re.sub(r" {2,}", " ", title).strip()[:50].strip() or "A song"
    stem, n = "Sims 2 Tracker " + title, 2
    while os.path.lexists(os.path.join(made.music, station, "%s.%s" % (stem, kind))):
        stem, n = "Sims 2 Tracker %s %d" % (title, n), n + 1
    try:
        rec = made.save_song("%s.%s" % (stem, kind), raw, station, "the song “%s”" % title)
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    try:
        os.remove(path)
    except OSError:
        pass
    return {"file": rec["file"], "station": station, "station_name": dict(gamemusic.STATIONS).get(station, station),
            "seconds": round(seconds)}


def game_song_out(h, sc, body):
    """Undo: the song moved out of the station's folder into the tracker's data folder (never deleted)."""
    from studio import dbpf_write
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        made.undo(body.get("file"), "music", body.get("station") if isinstance(body.get("station"), str) else None)
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True}


# (0.77) Recolours of the game's own hairstyles and clothes, into Downloads\Sims 2 Tracker made (studio/recolour.py)
PART_KEY = re.compile(r"[0-9a-f]{8}:[0-9a-f]{8}")
HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
RECOLOUR_KINDS = {"hair": "hair", "top": "top", "bottom": "bottom", "body": "outfit"}


def _recolour_args(body):
    key, colour = body.get("key"), body.get("colour")
    if not isinstance(key, str) or not PART_KEY.fullmatch(key) or not isinstance(colour, str) or not HEX_COLOUR.fullmatch(colour):
        raise Bad("bad request")
    return key, tuple(int(colour[k:k + 2], 16) for k in (1, 3, 5))


def _recolour_source(planner, install):
    """recolour.InstallSource for the 3D files' index and this install's catalogue packages, kept on the planner
    (so it goes when an idle planner is let go) while its index and the install are the same."""
    from studio import recolour, savedsim
    with _lock:
        got = getattr(planner, "_s2t_recolour", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = recolour.InstallSource(planner.install, planner.tex, savedsim.bins_files(install), meshes=getattr(planner, "_mesh", None))
    with _lock:
        planner._s2t_recolour = (planner.install.idx, install, src)
    return src


def _recolour_ready(h, sc, hood, doing):
    """(planner, install, MadeFolder) or {"error"} when the 3D files aren't read."""
    planner = h._get_planner()
    if not h._planner_ready(planner) or planner.game_faces() is None:
        return {"error": "Couldn't %s: the game's 3D files aren't read yet. Try again in a moment." % doing}
    _, install, made = _ingame_place(h, sc, hood)
    return planner, install, made


def recolour_preview(h, sc, body):
    """A small picture of the part's texture in the new colour: {png (data: URL), kind, tone, parts}."""
    from studio import recolour
    key, colour = _recolour_args(body)
    got = _recolour_ready(h, sc, body.get("hood", ""), "show the new colour")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    src = _recolour_source(planner, install)
    try:
        parts = recolour.parts_for(src, key)
        pic = recolour.preview(src, key, colour)
    except recolour.RecolourError as e:
        return {"error": "Couldn't show the new colour: %s." % e}
    if pic is None:
        return {"error": "Couldn't show the new colour: its texture can't be read from the game."}
    kind = recolour.OUTFITS[recolour.props_of(parts[0][1])["outfit"]]
    tone = recolour.shown_tone(parts, recolour.nearest_hair(recolour.lab(colour))) if kind == "hair" else None
    return {"png": "data:image/png;base64," + base64.b64encode(face3d_png(*pic)).decode(), "kind": kind,
            "tone": tone, "parts": len(parts)}


def face3d_png(w, h, rgba):
    import face3d
    return face3d.png(w, h, rgba)


def recolours_in_game(h, sc, hood_key):
    """The recolours the tracker put into this neighbourhood's game (not undone): hair and clothes, and (stage 1)
    furniture colours, each with its kind."""
    from studio import dbpf_write
    try:
        _, _, made = _ingame_place(h, sc, hood_key)
        m = made.manifest()
    except dbpf_write.Refused as e:
        return {"recolours": [], "error": str(e)}
    except Bad:
        return {"recolours": []}
    out = [{"file": r["file"], "what": r.get("what"), "made": r.get("made"), "state": r["state"], "kind": r["kind"], "pack": _made_switched_on(r)}
           for r in m["made"] if r.get("kind") in MADE_KINDS and r.get("place", "downloads") == "downloads" and not r.get("undone")
           and (r["state"] != "pending" or os.path.isfile(os.path.join(made.folder, r["file"])))]
    return {"recolours": out}


def recolour_into_game(h, sc, body):
    """Make the recolour and save it into the "Sims 2 Tracker made" folder in Downloads (the player's click, the game closed:
    MadeFolder.save checks that, checks the package twice and writes it safely)."""
    from studio import dbpf_write, recolour
    key, colour = _recolour_args(body)
    name = body.get("name")
    title = re.sub(r"[^A-Za-z0-9 _-]+", " ", name if isinstance(name, str) else "")
    title = re.sub(r" {2,}", " ", title).strip()[:40].strip() or "Recolour"
    got = _recolour_ready(h, sc, body.get("hood", ""), "put the recolour in the game")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    if _game_running():
        return {"error": "Couldn't put the recolour in the game: The Sims 2 is open. Close the game, then try again."}
    try:
        res = recolour.make(_recolour_source(planner, install), key, colour, title)
    except recolour.RecolourError as e:
        return {"error": "Couldn't put the recolour in the game: %s." % e}
    raw = dbpf_write.package_bytes(res["resources"])
    kind = RECOLOUR_KINDS.get(res["kind"], "outfit")
    mine = {tuple(r[:4]) for r in res["resources"]}
    try:
        have = made.manifest()["made"]
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    if any(r.get("kind") == "recolour" and not r.get("undone") and os.path.isfile(os.path.join(made.folder, r["file"]))
           and mine & {tuple(x) for x in r.get("resources") or ()} for r in have):
        return {"error": "Couldn't put the recolour in the game: that %s in that colour is already there. Choose another colour, "
                         "or Undo the one in the game first." % ("hairstyle" if kind == "hair" else "outfit")}
    stem, n = "Sims 2 Tracker %s %s" % (title, kind), 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "Sims 2 Tracker %s %s %d" % (title, kind, n), n + 1
    world = _saved_sim_world(install, made.downloads)
    try:
        rec = made.save(stem, raw, world, "the %s recolour “%s”" % (kind, title), kind="recolour", full_colour=True)
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    from studio import sharing   # (phase 4.3: as Make for the game's colour recipe, so it can be shared)
    sharing.keep_recipe(os.path.dirname(made.home), rec["sha256"], {"kind": "hair" if res["kind"] == "hair" else "clothes", "key": key,
                                                                    "recipe": body.get("colour"), "name": title, "small": False})
    return {"file": rec["file"], "kind": res["kind"], "tone": res["hairtone"], "parts": res["parts"],
            "needs": len(rec.get("needs_downloads") or [])}


def _eye_family(made, file):
    """The family ID (the gene a Sim carries) of the made eye colour in `file`, or None if it can't be read."""
    import dbpf
    from studio import cc_check, dbpf_write, recolour
    try:
        pk = dbpf.Package(os.path.join(made.downloads, dbpf_write.FOLDER, file))
        e = next(e for e in pk.entries if e[0] == cc_check.T["XTOL"])
        fam = recolour.props_of(recolour.cpf_items(pk.data(e))).get("family")
    except (OSError, ValueError, StopIteration, recolour.RecolourError, cc_check.Bad):
        return None
    return fam.lower() if isinstance(fam, str) else None


def eye_carriers(h, game, family):
    """[(name, neighbourhood)] of every Sim, in the neighbourhoods this game plays, whose eye genes (shown or carried)
    include `family`, from the tracker's last read of each save."""
    out = []
    for hood in h.store.hoods():
        if _game_of(h, hood["id"]) != game:
            continue
        data = h.store.hood(hood["id"]) or {}
        for s in data.get("sims", []):
            pair = (((s.get("genes") or {}).get("raw") or {}).get("3") or [])
            if any(isinstance(x, str) and x.strip().lower() == family for x in pair):
                name = " ".join(x for x in (s.get("first"), s.get("last")) if x) or "A Sim with no name"
                out.append((name, data.get("name") or hood.get("name") or hood["folder"]))
    return sorted(out)


def recolour_out_of_game(h, sc, body):
    """Undo: the recolour's file moved out of Downloads into the tracker's data folder (never deleted). An eye colour
    first lists the Sims who carry it (rule C: children inherit eye colours) and is taken out only once the player
    has seen them and said yes ("confirm")."""
    from studio import dbpf_write
    game, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        rec = next((r for r in made.manifest()["made"] if r.get("kind") in MADE_KINDS and r.get("file") == body.get("file")), None)
        if rec is None:
            return {"error": "Couldn't undo it: the tracker has no record of that recolour."}
        if rec.get("kind") == "eyes" and body.get("confirm") is not True:
            fam = _eye_family(made, rec["file"])
            sims = eye_carriers(h, game, fam) if fam else []
            if sims:
                return {"ask": True, "count": len(sims), "sims": [{"name": n, "hood": hd} for n, hd in sims[:60]]}
        made.undo(body.get("file"), "downloads")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True}


# ---------------------------------------------------------------- Make for the game (stage 1)
# One screen for everything Studio makes for the game (docs/CONTENT_MAKER_PROPOSAL.md, studio/web/maker.js): hair and
# clothes colours (recolour.py) and furniture colours (furniture.py), each painted by a recipe (paint.py), shown on a
# stand-in Sim or the piece itself, checked and put in the game through MadeFolder.save as the 0.77 recolours are.
MAKE_KINDS = ("hair", "clothes", "furniture", "makeup", "eyes", "accessories", "skins", "hairstyles", "walls")
SHARED_TRIES = 9   # (phase 4.3: names a shared made item may try before it gives up rather than clash)
MADE_KINDS = ("recolour", "furniture", "makeup", "eyes", "skin", "hairstyle", "covering", "table", "decor", "accessories")   # (the records the made list shows and its Undo takes)
ACCESSORIES_IN_GAME = True   # (Phase 4b: glasses and jewellery colours; switched on in 8.06 after the Legacy copy tests
#                              of 16 Dec 2026: made glasses and a made earring listed first with a star and worn right)
SKINS_IN_GAME = True   # (Phase 4b group 3: skin tones; on in 8.11 after the Legacy copy sittings of 17-18 Dec 2026, where
#                        made tones were listed under Custom Skins and worn right, and the owner judged the look)
SKIN_KEY = re.compile(r"0000000[1-4]-0000-0000-0000-000000000000")   # (a game tone to start from: its family)
HAIRSTYLES_IN_GAME = True   # (Phase 4b group 4: hairstyles made to a photo; on in 8.07 after Sitting B on the Legacy copy,
#                             where made ones loaded and moved right; adult only, so a Sim ageing up gets a game style)
HAIRSTYLE_AGES_IN_GAME = True   # (17 Dec 2026: a made hairstyle also at the game style's other ages, one family, so a
#                                  teen or child photo Sim keeps it growing up; and their own made style. On since
#                                  18 Dec after its Legacy copy test: listed as a teen style in Create-a-Sim with no
#                                  holes, grey at elder; a real birthday is left to the owner)
AGE_BIT_INDEX = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4, 64: 3}   # (a part's lowest age bit to AGES' number; young adults the adults')
HAIRSTYLE_TURN = (0.35, 0.6)   # (a kept outline under the first turn is the face-on one; from the second, the side one)
OVERLAY_KINDS = ("makeup", "eyes")   # (the kinds studio/makeup.py makes: make-up, brows and beards; eye colours)
COVERINGS_IN_GAME = True   # (Phase 6 extra: walls and floors; switched on in 8.04 after Phase 6's Sitting 1 on the
#                            Legacy copy, 16 Dec 2026: listed in Build mode with name and price, drawn evenly, kept
#                            after save and reload, and after Undo the game's own covering in their place)
COVER_KEY = re.compile(r"[0-9a-f]{8}")   # (a game wall or floor to start from: its catalogue GUID)
FURNITURE_IN_GAME = True   # (furniture colours: their in-game test passed on 12 Dec 2026, a checked club sofa in Buy mode)
MAKEUP_IN_GAME = True      # (stage 2: make-up, brows and facial hair passed their in-game test on 12 Dec 2026, listed in
#                            Create-a-Sim and drawn right; switched on at the owner's yes)
EYES_IN_GAME = True        # (stage 2: eye colours are genes, passed on to children; their game test passed on 12 Dec 2026
#                            (listed, drawn, inherited; brown after Undo) and the owner said yes to rule C: Undo first
#                            names the Sims who carry one and asks)
MODEL_NAME = re.compile(r"[a-z0-9_]{1,80}_cres")
MAKE_LIST_MAX = 400
MAKE_SIZES = (128, 256, 512)
DATA_PNG = "data:image/png;base64,"
STAND_IN = {"sex": "f", "tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "fit": {}}   # (who wears it)
CLOTHES_WORD = {4: "top", 8: "outfit", 16: "bottom"}
CLOTHES_WORDS = sorted(set("""shirt pants jeans skirt dress top long sleeve sleeves short shorts collar vneck hooded sweatshirt
sweat jacket boots coat polo tucked waist sheer halter wrap arm open over cargo tank tee suit tux formal gown sweater vest
cardigan blouse overalls belt button down denim leather sport athletic swim swimsuit bikini pajama robe kimono trench hoodie
cap tie scarf plaid striped stripes floral layered peasant cropped capri slacks khaki cuffed rolled low high mini maxi
sleeveless turtleneck scoop neck crew blazer jumper puffy fur trim lab coat apron uniform work out workout jogging track
pleated flared bell bottoms baggy skinny tight loose dressy casual lace silk satin velvet wool knit cable hawaiian print
camo camouflage leggings tights stockings socks shoes sneakers heels sandals boot tunic poncho cape shawl wedding party
evening cocktail prom ball school business office night gown nightgown underwear briefs boxers bra tankini one piece two
plain black white red blue green yellow orange purple pink brown grey gray tan beige cream navy olive teal maroon gold
silver dark light toxic rose and with""".split()), key=len, reverse=True)
CLOTHES_START = re.compile(r"^([pctyae])([mfu])(body|top|bottom)?")
HAIR_COLOURS = ("black", "brown", "blond", "red", "grey")
AGE_WORD = {"p": "toddler ", "c": "child ", "t": "teen ", "e": "elder "}   # (the first letter of a part's name; adults say nothing)
HAT_HAIR = re.compile(r"^([pctyae])([mfu])hairhat(?!.*_clone$)(.+)$")
# (stage 2) words in the names of the game's make-up, brows and facial hair, with the clothes' colours
MAKEUP_WORDS = sorted(set(CLOTHES_WORDS) | set("""eye eyeliner liner shadow eyeshadow lip lips bright bushy tweased tweezed
combed thin thick goatee mustache moustache beard stubble sideburns chin cold mint glitter fade burgundy ice amber always
drenched pale very base cheeks hint of mauve plum gloss nude coral frost natural smoky shade soft deep hot berry wine
cherry rust peach dk lt vandyke twotone wispy""".split()), key=len, reverse=True)


def _split_words(text, words=None):
    """'vnecklongsleeve' -> 'vneck long sleeve': the longest known word at each point (CLOTHES_WORDS unless given),
    letters between known words kept together."""
    words = CLOTHES_WORDS if words is None else words
    out, i = [], 0
    while i < len(text):
        w = next((w for w in words if text.startswith(w, i)), None)
        if not w:
            j = i + 1
            while j < len(text) and not any(text.startswith(w, j) for w in words if len(w) > 2):
                j += 1
            w = text[i:j]
        out.append(w)
        i += len(w)
    return " ".join(x for x in out if x.strip("_ ")).replace("_", " ")


def _clothes_label(name):
    """'aftopvnecklongsleeve_orange' -> 'Vneck long sleeve, orange': the style's words (longest known word at each
    point, as _words) and its colour after the comma."""
    stem = CLOTHES_START.sub("", name.lower()).replace("_clone", "")
    style, _, colour = stem.partition("_")

    split = _split_words
    text = split(style) or style or name
    if colour:
        text += ", " + split(colour)
    return text[:1].upper() + text[1:]


def _painting_of(src, model):
    """(Phase 6) {"painting": furniture.picture_box's} for one of the game's paintings a photo can go in
    (furniture.PAINTINGS): its picture part, where that is in its texture and which way up; {} for other furniture."""
    from studio import furniture
    if model not in furniture.PAINTINGS:
        return {}
    got = furniture.picture_box(src, model)
    if got is None:   # (its meshes not found: the whole texture, upright)
        k = next((i for i, p in enumerate(furniture.parts(src, model)) if p["subset"] == furniture.PAINTINGS[model][0]), 0)
        got = {"part": k, "box": [0, 0, 1, 1], "turn": 0, "mirror": False}
    return {"painting": got}


def _covering_source(planner, install):
    """(Phase 6) coverings.GameSource for the 3D files' index and the game's Catalog packages, kept as
    _furniture_source keeps its own."""
    from studio import coverings
    with _lock:
        got = getattr(planner, "_s2t_coverings", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = coverings.GameSource(planner, coverings.catalogue_files(install))
    with _lock:
        planner._s2t_coverings = (planner.install.idx, install, src)
    return src


def _covering_size(body):
    """A wall or floor's texture size from a request ("tsize": "size" is the preview's): None (the kind's first) or [width, height]; Bad for anything else."""
    v = body.get("tsize")
    if v is None:
        return None
    if not isinstance(v, list) or len(v) != 2 or not all(type(x) is int for x in v):
        raise Bad("bad request")
    return tuple(v)


def _furniture_source(planner, install):
    """furniture.GameSource for the 3D files' index and this install's Catalog packages, kept on the planner while
    both are the same (as _recolour_source)."""
    from studio import furniture
    with _lock:
        got = getattr(planner, "_s2t_furniture", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = furniture.GameSource(planner, furniture.materials_files(install))
    with _lock:
        planner._s2t_furniture = (planner.install.idx, install, src)
    return src


def _makeup_source(planner, install):
    """makeup.GameSource for this install, kept on the planner while its index and the install are the same."""
    from studio import makeup, savedsim
    with _lock:
        got = getattr(planner, "_s2t_makeup", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = makeup.GameSource(install, planner.tex, savedsim.bins_files(install))
    with _lock:
        planner._s2t_makeup = (planner.install.idx, install, src)
    return src


def _accessory_source(planner, install):
    """accessories.GameSource for this install, kept as _makeup_source keeps its own."""
    from studio import accessories, savedsim
    with _lock:
        got = getattr(planner, "_s2t_accessories", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = accessories.GameSource(install, planner.tex, savedsim.bins_files(install))
    with _lock:
        planner._s2t_accessories = (planner.install.idx, install, src)
    return src


ACCESSORY_WORDS = sorted(set(CLOTHES_WORDS) | set("""eyeglasses sunglasses glasses goggles rave snorkel monocle patch earring
bracelet bangle necklace ring rings nose stud studs septum lip eyebrow clip frame noframe aviator thin rims rim
designer retro hip more even shell beaded beads watch cuff band gem gems pearl pearls hoop hoops chain silver gold
gem tortoiseshell tortoise jade ruby diamond lens lenses""".split()), key=len, reverse=True)


def _accessory_error():
    """(Phase 4b) The errors glasses, jewellery, (group 3) skin tones and (group 4) hairstyles give, for an except
    clause."""
    from studio import accessories, coverings, hairstyles, skins
    return (accessories.AccessoryError, skins.SkinError, hairstyles.HairstyleError, coverings.CoveringError)


def _hair_source(planner, install):
    """hairstyles.GameSource for this install, kept as _skin_source keeps its own."""
    from studio import hairstyles, savedsim
    with _lock:
        got = getattr(planner, "_s2t_hairstyles", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = hairstyles.GameSource(planner.install, planner.tex, savedsim.bins_files(install), hairstyles.scene_files(install))
    with _lock:
        planner._s2t_hairstyles = (planner.install.idx, install, src)
    return src


def _hair_fits(spec):
    """(face-on, side): the photo Sim's kept hair outlines a hairstyle is made to (each look.hair's "fit"), or None."""
    fits = [x["fit"] for x in ((spec.get("look") or {}).get("hair") or []) if isinstance(x, dict) and x.get("fit")]
    lo, hi = HAIRSTYLE_TURN
    front = min((x for x in fits if abs(x["turn"]) < lo), key=lambda x: abs(x["turn"]), default=None)
    side = max((x for x in fits if abs(x["turn"]) >= hi), key=lambda x: abs(x["turn"]), default=None)
    return front, side


def _hairstyle_sim(h, body):
    """(Phase 4b group 4) The photo Sim a hairstyle is made for (body "sim", their id), as photo_sims lists it, with
    their age and sex as the 3D faces take them; Bad if there's no such Sim or they wear another style."""
    sid = body.get("sim")
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
        raise Bad("bad request")
    sim = next((x for x in _scenes(h).photo_sims()["sims"] if x.get("id") == sid), None)
    if sim is None or sim.get("style") != body.get("key") or not any(_hair_fits(sim)):
        raise Bad("bad request")
    age = AGES.get(sim.get("age") or "Adult")
    if age is None or sim.get("sex") not in ("f", "m"):
        raise Bad("bad request")
    return sim, age, sim["sex"]


def hairstyle_steps(planner, age, sex, key, spec, downloads=None):
    """(Phase 4b group 4) How a hairstyle is reshaped to the photo Sim's kept outlines: the face-on one's shape
    (hair_shape_fit), then the side one's, made in its own view after the first. ([{"shape", "turn", "mid"}] for each
    that brought the outline closer, {"front": [before, after], "side": [...]}: how closely the outline matches each
    photo's hair). The steps are all a shared hairstyle carries (never the photo)."""
    steps, scores, move = [], {}, None
    for name, fit in zip(("front", "side"), _hair_fits(spec)):
        if fit is None:
            continue
        photo, known = base64.b64decode(fit["hair"]), base64.b64decode(fit["known"])
        turn, mid = float(fit["turn"]), [float(m) for m in fit["mid"]]
        got = hair_shape_fit(planner, age, sex, key, fit["box"], photo, known, downloads, turn=turn, mid=tuple(mid), start=move)
        scores[name] = [got["before"], got["after"]]
        if got["shape"]:
            steps.append({"shape": got["shape"], "turn": round(turn, 4), "mid": [round(m, 4) for m in mid]})
            move = steps_move(planner, age, sex, steps)
    return steps, scores


def steps_move(planner, age, sex, steps):
    """The steps (hairstyle_steps') as one move of the mesh's points, or None for none."""
    moves = [turned_reshape(s["shape"], _turned_profile(planner, age, sex, s["turn"], tuple(s["mid"])), s["turn"], tuple(s["mid"])) for s in steps]
    moves = [m for m in moves if m]
    if not moves:
        return None

    def move(V):
        for m in moves:
            V = m(V)
        return V
    return move


def _hair_recipe(r):
    """A hairstyle's recipe as it's kept and shared: {"age", "sex", "steps"} (hairstyle_steps'). Bad otherwise."""
    num = lambda v, lim: type(v) in (int, float) and math.isfinite(v) and abs(v) <= lim   # noqa: E731
    if not (isinstance(r, dict) and set(r) == {"age", "sex", "steps"} and r["age"] in AGES and r["sex"] in ("f", "m")
            and isinstance(r["steps"], list) and len(r["steps"]) <= 2):
        raise Bad("bad request")
    for s in r["steps"]:
        if not (isinstance(s, dict) and set(s) == {"shape", "turn", "mid"} and isinstance(s["shape"], list)
                and len(s["shape"]) == 1 + 2 * HAIR_SHAPE_K and all(num(v, 0.5) for v in s["shape"])
                and num(s["turn"], math.pi) and isinstance(s["mid"], list) and len(s["mid"]) == 2 and all(num(m, 10) for m in s["mid"])):
            raise Bad("bad request")
    return r


def _hair_tag(steps):
    return hashlib.sha256(json.dumps(steps, sort_keys=True).encode()).hexdigest()[:8]


HAIRSTYLE_VIEW = 3   # (each outline cell drawn as 3 x 3 pixels)


def hairstyle_views(planner, age, sex, key, spec, move, downloads=None):
    """[(index, (w, h, rgba))]: for each kept outline (face on, then side), a picture of the photo's hair (light), the
    game's style (mid) and the made one (dark) where they cover it, over the photo's part of the picture."""
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if downloads:
            planner.install.ready(downloads)
        mname = planner._hair_materials(key)[0]
        hm = planner._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
        if not (hm and hm.v and hm.t):
            raise Bad("that hairstyle's mesh couldn't be read")
        head = _head_meshes(planner, age, sex)
        moved = move(hm.v) if move else hm.v
        out = []
        for n, fit in enumerate(_hair_fits(spec)):
            if fit is None:
                continue
            photo, known = base64.b64decode(fit["hair"]), base64.b64decode(fit["known"])
            turn, mid, box = fit["turn"], tuple(fit["mid"]), tuple(fit["box"])
            game = hair_outline(hm.v, hm.t, box, head=head, turn=turn, mid=mid)
            made = hair_outline(moved, hm.t, box, head=head, turn=turn, mid=mid)
            G, s = HAIR_GRID, HAIRSTYLE_VIEW
            on = lambda b, i: (b[i >> 3] >> (i & 7)) & 1   # noqa: E731
            px = bytearray(G * s * G * s * 4)
            for j in range(G):
                for i in range(G):
                    c = j * G + i
                    col = (52, 58, 70) if on(made, c) else (120, 140, 175) if on(game, c) else (226, 214, 190) if on(photo, c) \
                        else (238, 238, 238) if on(known, c) else (200, 200, 200)
                    for y in range(s):
                        row = ((j * s + y) * G * s + i * s) * 4
                        for x in range(s):
                            px[row + 4 * x:row + 4 * x + 4] = bytes(col) + b"\xff"
            out.append((n, (G * s, G * s, bytes(px))))
        return out


def _skin_source(planner, install):
    """skins.GameSource for this install, kept as _accessory_source keeps its own."""
    from studio import skins
    with _lock:
        got = getattr(planner, "_s2t_skins", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = skins.GameSource(install, planner.tex)
    with _lock:
        planner._s2t_skins = (planner.install.idx, install, src)
    return src


def _skin_genetic(body, src, target):
    """(owner, 13 Dec) The genetic value the player chose: "off" (Not genetic, 0, the default) or "scale" (On the
    scale, from the tone's darkness). Bad for anything else."""
    from studio import skins
    g = body.get("genetic", "off")
    if g not in ("off", "scale"):
        raise Bad("bad request")
    return skins.genetic_on_scale(src, target) if g == "scale" else 0.0


def _skin_colour(target):
    """A skin tone's one colour, from the recipe the page sends (its first picture's even colour)."""
    from studio import skins
    c = target if isinstance(target, tuple) else _main_colour(target)
    if c is None:
        raise skins.SkinError("a skin tone is one colour")
    return c


def _accessory_label(props):
    """'afaccessoryeyeglassesaviatorframe_black' -> 'Eyeglasses aviator frame, black'."""
    stem = re.sub(r"^[a-z]{1,2}acc(?:essory)?_?", "", str(props.get("name", "")).lower())
    words = [x for x in stem.split("_") if x and not re.fullmatch(r"ep\d+", x)]
    text = ", ".join(_split_words(x, ACCESSORY_WORDS).lower() for x in words) or "accessory"
    text = re.sub(r"^([lr]) ", lambda m: "left " if m.group(1) == "l" else "right ", text)   # (the packs' left- and right-hand pieces)
    text = text.replace("evenmore", "even more").replace("noframe", "rimless")
    return text[:1].upper() + text[1:]


def _makeup_label(props):
    """'uuface_browbushy_black' -> 'Bushy, black'; a lipstick or other make-up by the name 3D faces' table gives it."""
    from studio import makeup
    kind = makeup.kind_of(props)
    name = str(props.get("name", "")).lower()
    stem = re.sub(r"^uuface_?", "", name)
    for k in ("lip_", "lip", "makeup", "eyeshadown", "eyeshadow", "eyeshade", "brow", "eye_"):
        if stem.startswith(k) and len(stem) > len(k):
            stem = stem[len(k):].lstrip("_")
            break
    words = [x for x in stem.split("_") if x and not re.fullmatch(r"ep\d+", x)]
    text = ", ".join(_split_words(x, MAKEUP_WORDS).replace("dk ", "dark ").replace("lt ", "light ").replace("vandyke", "Van Dyke")
                     .replace("twotone", "two-tone").replace("gray", "grey") for x in words)
    if not text or stem == "makeup" or text.isdigit():
        text = kind["what"] + (" " + text if text.isdigit() else "")   # ('uuface_makeup2': "Blush 2")
    return text[:1].upper() + text[1:]


def _make_target(kind, body):
    """The recipe a request gives, as _make_recipe; hairstyles (Phase 4b group 4) have none from the page (their shape
    is the photo Sim's) but carry their steps when shared (_hair_recipe)."""
    if kind == "hairstyles":
        return _hair_recipe(body["recipe"]) if body.get("recipe") is not None else None
    return _make_recipe(body.get("recipe"))


def _make_args(body):
    """(kind, key or model) from a request; Bad if they aren't one."""
    kind, key = body.get("kind"), body.get("key")
    if kind not in MAKE_KINDS or not isinstance(key, str) or not (MODEL_NAME if kind == "furniture" else SKIN_KEY if kind == "skins" else COVER_KEY if kind == "walls" else PART_KEY).fullmatch(key):
        raise Bad("bad request")
    return kind, key


def _make_recipe(v):
    """A recipe as the page sends it (a colour "#rrggbb", or {"textures": [...]} with each layer a PNG data URL), as
    paint.recipe_from takes it; Bad for anything not in that form (recipe_from then checks what's in it)."""
    if isinstance(v, str) and HEX_COLOUR.fullmatch(v):
        return tuple(int(v[k:k + 2], 16) for k in (1, 3, 5))
    if not isinstance(v, dict) or set(v) != {"textures"} or not isinstance(v["textures"], list) or len(v["textures"]) > 16:
        raise Bad("bad request")
    out = []
    for r in v["textures"]:
        if r == "keep":
            out.append(r)
            continue
        if not isinstance(r, dict):
            raise Bad("bad request")
        r = dict(r)
        for c in ("colour", "second"):
            if isinstance(r.get(c), str):
                if not HEX_COLOUR.fullmatch(r[c]):
                    raise Bad("bad request")
                r[c] = [int(r[c][k:k + 2], 16) for k in (1, 3, 5)]
        if r.get("layer") is not None:
            lay = r["layer"]
            if not isinstance(lay, str) or not lay.startswith(DATA_PNG) or len(lay) > MAX_BODY:
                raise Bad("bad request")
            try:
                r["layer"] = base64.b64decode(lay[len(DATA_PNG):], validate=True)
            except (ValueError, TypeError):
                raise Bad("bad request") from None
        out.append(r)
    return {"textures": out}


def _make_ready(h, sc, hood, doing):
    """(planner, install, MadeFolder) or {"error"}, as _recolour_ready."""
    return _recolour_ready(h, sc, hood, doing)


def photo_sims_wearing(h, sc, body):
    """(Phase 5, P8) {"wearing": {file: [{"name", "what"}]}}: the photo Sims whose hairstyle or everyday clothes come
    from one of these Downloads files (relative to `folder`). Read only. Answered only once the game's 3D files are
    read (it never starts the reading): before that, {"wearing": {}, "unknown": True}."""
    folder, files = body.get("folder"), body.get("files")
    if not isinstance(folder, str) or not folder or not isinstance(files, list) or len(files) > 500 or not all(isinstance(f, str) for f in files):
        raise Bad("bad request")
    planner = h._get_planner()
    if planner.status() != "ready":
        return {"wearing": {}, "unknown": True}
    want = {os.path.normcase(os.path.abspath(os.path.join(folder, f))): f for f in files}
    idx = planner.install.idx
    out = {}
    for sim in sc.photo_sims()["sims"]:
        for field, table, what in (("style", "gzps", "hair"), ("outfit", "outfits", "clothes")):
            v = idx.get(table, {}).get(sim.get(field) or "")
            f = want.get(os.path.normcase(os.path.abspath(v[1]))) if v and v[1] else None
            if f:
                out.setdefault(f, []).append({"name": sim.get("name") or "A photo Sim", "what": what})
    return {"wearing": out}


def make_items(h, sc, qs):
    """{"items": [{"key", "label", "who", "file", "what", "name"}], "total"}: what can be started from for a kind, the game's
    and (hair and clothes) Downloads', matching `find`, at most MAKE_LIST_MAX."""
    import face3d
    kind, find = qs.get("kind", [""])[0], qs.get("find", [""])[0][:60].strip().lower()
    if kind not in MAKE_KINDS:
        raise Bad("bad request")
    got = _make_ready(h, sc, qs.get("hood", [""])[0], "list them")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    if kind == "hairstyles":   # (Phase 4b group 4: each photo Sim's hairstyle with the outlines kept from their photos)
        out = []
        for sim in _scenes(h).photo_sims()["sims"]:
            key, (front, side) = sim.get("style"), _hair_fits(sim)
            if not key or key not in planner.install.idx.get("gzps", {}) or not (front or side):
                continue
            views = " and ".join(w for w, x in (("face on", front), ("side", side)) if x)
            out.append({"key": key, "label": "%s's hairstyle" % sim.get("name", "A photo Sim"), "who": {"f": "women", "m": "men"}.get(sim.get("sex"), ""),
                        "file": "", "what": "hairstyle, made to the photo " + views, "name": sim.get("sname") or "", "sim": sim["id"]})
        items = [x for x in out if not find or any(find in x[f].lower() for f in ("label", "name", "who"))]
        return {"items": items[:MAKE_LIST_MAX], "total": len(items)}
    cache = _cache(planner).setdefault("make_items", {})
    if kind not in cache:
        out = []
        if kind == "hair":
            best = {}
            for p in planner._hair_db()["parts"]:
                v = planner.install.idx["gzps"].get(p["key"])
                if not v or p["clone"] or p["name"].startswith("casie_"):
                    continue
                file = _cc_file(planner, v[1], made.downloads)
                k = (p["sex"], p["stem"], p["colour"], file)
                rank = (bool(p["ages"] & 8), p["ages"])
                if k not in best or rank > best[k][0]:
                    best[k] = (rank, p, file)
            for (sex, stem, colour, file), (_, p, _f) in best.items():
                out.append({"key": p["key"], "label": "%s, %s" % (_words(stem), colour), "who": {"f": "women", "m": "men"}.get(sex, "everyone"),
                            "file": file, "what": "hair", "name": p["name"]})
            # (hat hairstyles, which 3D faces' hair list leaves out: one entry a name, the hat's colour and the hair's)
            hats = {}
            for k, v in planner.install.idx["gzps"].items():
                m = HAT_HAIR.match(v[0] or "")
                if not m or (v[0] in hats and (v[3] or 0) <= (hats[v[0]][1][3] or 0)):
                    continue
                hats[v[0]] = (k, v, m)
            for name, (k, v, m) in hats.items():
                words = [x for x in m.group(3).split("_") if x and not re.fullmatch(r"ep\d+", x)] or ["hat"]
                hair_colour = words.pop() if len(words) > 1 and words[-1] in HAIR_COLOURS else ""
                label = ", ".join([_words(words[0]) + " hat"] + [_words(x).lower() for x in words[1:]] + ([hair_colour + " hair"] if hair_colour else []))
                out.append({"key": k, "label": label,
                            "who": AGE_WORD.get(m.group(1), "") + {"f": "women", "m": "men"}.get(m.group(2), "everyone"), "file": _cc_file(planner, v[1], made.downloads),
                            "what": "hair", "name": name})
        elif kind == "clothes":
            for k, v in planner.install.idx.get("outfits", {}).items():
                name, ages, gender, part, flags = v[0], v[2] or 0, v[3] or 0, v[5], v[6] or 0
                if part not in CLOTHES_WORD or flags & 1 or name.startswith("casie_") or face3d.OUTFIT_BAD.search(name):
                    continue
                m = CLOTHES_START.match(name.lower())
                who = "%s%s" % (AGE_WORD.get(m.group(1) if m else "", ""),
                                {1: "women", 2: "men"}.get(gender, "everyone"))
                out.append({"key": k, "label": _clothes_label(name), "who": who, "file": _cc_file(planner, v[1], made.downloads),
                            "what": CLOTHES_WORD[part], "name": name})
        elif kind == "skins":   # (Phase 4b group 3: the game's four tones, to start from; each with its face's colour)
            from studio import recolour, skins
            ssrc = _skin_source(planner, install)
            for fam, (name, genetic, parts) in sorted(ssrc.tones().items()):
                try:
                    colour = "#%02x%02x%02x" % tuple(recolour.rgb(skins.face_lab(ssrc, fam)))
                except skins.SkinError:
                    continue
                out.append({"key": fam, "label": name or "Skin tone", "who": "everyone", "file": "", "what": "skin tone",
                            "name": name, "colour": colour})
        elif kind == "walls":   # (Phase 6: the game's walls and floors, to start from)
            from studio import coverings
            for k, props in _covering_source(planner, install).items().items():
                out.append({"key": k, "label": str(props.get("name") or props.get("material")), "who": "", "file": "",
                            "what": coverings.kind_of(props), "name": str(props.get("material", ""))})
        elif kind == "accessories":   # (Phase 4b: the game's glasses and jewellery)
            from studio import accessories
            for k, (_, props, _) in _accessory_source(planner, install).makeable().items():
                who = AGE_WORD.get(str(props.get("name", ""))[:1], "") + {2: "men", 1: "women"}.get(props.get("gender"), "everyone")
                out.append({"key": k, "label": _accessory_label(props), "who": who, "file": "", "what": accessories.kind_of(props),
                            "name": props.get("name", "")})
        elif kind in OVERLAY_KINDS:
            from studio import makeup
            src = _makeup_source(planner, install)
            seen = {}
            for k, (_, props, _) in sorted(src.items().items(), key=lambda kv: str(kv[1][1].get("name"))):
                who = {2: "men", 1: "women"}.get(props.get("gender"), "everyone")
                what, label = makeup.kind_of(props)["what"], _makeup_label(props)
                if (what == "eye colour") != (kind == "eyes"):
                    continue
                seen[(what, label)] = n = seen.get((what, label), 0) + 1
                out.append({"key": k, "label": label + (" %d" % n if n > 1 else ""), "who": who, "file": "", "what": what,
                            "name": props.get("name", "")})   # (two of the game's eyeshadows are both burgundy: "Burgundy 2")
        else:
            from studio import furniture
            src = _furniture_source(planner, install)
            for model in src.models():
                if MODEL_NAME.fullmatch(model) and furniture.parts(src, model):
                    out.append({"key": model, "label": _words(model[:-len("_cres")]), "who": "", "file": "", "what": "furniture", "name": model})
        if kind != "skins":   # (skins keep the game's order, lightest first)
            out.sort(key=lambda x: (bool(x["file"]), x["what"] if kind in OVERLAY_KINDS + ("accessories", "walls") else "", x["label"].lower(), x["who"]))
        cache[kind] = out
    pool = cache[kind]
    if kind == "furniture" and qs.get("only", [""])[0] == "paintings":   # (Phase 6: the paintings a photo can go in)
        from studio import furniture
        pool = sorted(({**x, "label": furniture.PAINTINGS[x["key"]][1], "what": "painting"} for x in pool
                       if x["key"] in furniture.PAINTINGS), key=lambda x: x["label"].lower())
    items = [x for x in pool if not find or any(find in x[f].lower() for f in ("label", "file", "name", "who"))]
    return {"items": items[:MAKE_LIST_MAX], "total": len(items)}


def _tids(planner, name):
    """The ids the page's 3D view may know a texture by (outfits' layers, hair, furniture)."""
    return [planner._tid(k, name) for k in ("t", "h", "ob")]


def make_plan(h, sc, body):
    """What a thing is made of, for the page: {"kind", "textures": [{"label", "tids"}], "ages", "sex", "what",
    "colours" (furniture: the game's colours for each part)}."""
    from studio import furniture, recolour
    kind, key = _make_args(body)
    got = _make_ready(h, sc, body.get("hood", ""), "start from that")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    if kind == "hairstyles":   # (Phase 4b group 4)
        from studio import hairstyles, recolour
        sim, age, sex = _hairstyle_sim(h, body)
        hsrc = _hair_source(planner, install)
        try:
            ch = hairstyles.chain(hsrc, key)
            cols = hairstyles.colours(hsrc, key, ch)
        except hairstyles.HairstyleError as e:
            return {"error": "Couldn't start from that: %s." % e}
        front, side = _hair_fits(sim)
        return {"kind": kind, "what": "hairstyle", "sex": sex, "ages": [], "textures": [], "parts": len(cols),
                "colours": [str(recolour.props_of(it).get("name", "")) for _k, it, _r in cols], "views": [bool(front), bool(side)],
                "tested": HAIRSTYLES_IN_GAME, "from": sim.get("sname") or "the game's hairstyle"}
    if kind == "skins":   # (Phase 4b group 3)
        from studio import skins
        ssrc = _skin_source(planner, install)
        try:
            pl = skins.plan(ssrc, key)
        except skins.SkinError as e:
            return {"error": "Couldn't start from that: %s." % e}
        return {"kind": kind, "what": "skin tone", "sex": "f", "ages": ["Baby", "Toddler", "Child", "Teen", "Adult", "Elder"],
                "textures": [{"label": "skin", "tids": [], "size": _size_of(ssrc, pl["face"])}], "parts": len(pl["parts"]),
                "tested": SKINS_IN_GAME, "from": pl["name"]}
    if kind == "walls":   # (Phase 6: a wall or floor, its texture at the size the player picks)
        from studio import coverings
        try:
            pl = coverings.plan(_covering_source(planner, install), key, _covering_size(body))
        except coverings.CoveringError as e:
            return {"error": "Couldn't start from that: %s." % e}
        return {"kind": kind, "what": pl["what"], "ages": [], "parts": 1, "tested": COVERINGS_IN_GAME, "flat": pl["what"],
                "textures": [{"label": pl["what"], "tids": [], "size": pl["size"]}], "sizes": pl["sizes"],
                "cost": pl["cost"], "subsort": pl["subsort"], "from": pl["label"]}
    if kind == "accessories":   # (Phase 4b)
        from studio import accessories
        asrc = _accessory_source(planner, install)
        try:
            pl = accessories.plan(asrc, key)
        except accessories.AccessoryError as e:
            return {"error": "Couldn't start from that: %s." % e}
        p = pl["props"]
        first = next(t for _, (_, names, paint_it) in sorted(pl["materials"].items()) if paint_it for t in names)
        texs = [{"label": pl["kind"], "tids": _tids(planner, first), "size": _size_of(asrc, first)}]   # (one colour for all but lenses)
        return {"kind": kind, "what": pl["kind"], "sex": "m" if p.get("gender") == 2 else "f",
                "ages": [a for a, bit in (("Child", 2), ("Teen", 4), ("Adult", 8 | 64), ("Elder", 16)) if p.get("age", 0) & bit],
                "textures": texs[:1], "parts": 1, "tested": ACCESSORIES_IN_GAME}
    if kind in OVERLAY_KINDS:
        from studio import makeup
        msrc = _makeup_source(planner, install)
        try:
            pl = makeup.plan(msrc, key)
        except makeup.MakeupError as e:
            return {"error": "Couldn't start from that: %s." % e}
        p = pl["props"]
        if (pl["kind"]["what"] == "eye colour") != (kind == "eyes"):
            raise Bad("bad request")
        return {"kind": kind, "what": pl["kind"]["what"], "sex": "m" if p.get("gender") == 2 else "f",
                "ages": [a for a, bit in (("Child", 2), ("Teen", 4), ("Adult", 8 | 64), ("Elder", 16)) if p.get("age", 0) & bit],
                "textures": [{"label": pl["kind"]["what"], "tids": _tids(planner, pl["texture"]), "size": _size_of(msrc, pl["texture"])}],
                "parts": 1, "tested": EYES_IN_GAME if kind == "eyes" else MAKEUP_IN_GAME,
                **({"genetic": p.get("genetic")} if kind == "eyes" else {})}
    try:
        if kind == "furniture":
            fsrc = _furniture_source(planner, install)
            pl = furniture.plan(fsrc, key, body.get("starts") or None)
            return {"kind": kind, "what": "furniture", "tested": FURNITURE_IN_GAME,
                    "textures": [{"label": _words(p["subset"]), "subset": p["subset"], "tids": [], "size": _size_of(fsrc, p["texture"]),
                                  "colours": [[c, _colour_name(c, key[:-len("_cres")], p["subset"])] for c in p["colours"]],
                                  "default": p["default"]} for p in pl["parts"]],
                    **_painting_of(fsrc, key)}
        src = _recolour_source(planner, install)
        pl = recolour.plan(src, key)
    except (recolour.RecolourError, furniture.FurnitureError) as e:
        return {"error": "Couldn't start from that: %s." % e}
    props = [recolour.props_of(items) for _, items, _ in pl["parts"]]
    ages = 0
    for p in props:
        ages |= p.get("age", 0) if isinstance(p.get("age"), int) else 0
    return {"kind": kind, "what": recolour.OUTFITS[props[0]["outfit"]], "sex": "m" if props[0].get("gender") == 2 else "f",
            "ages": [a for a, bit in (("Toddler", 1), ("Child", 2), ("Teen", 4), ("Adult", 8 | 64), ("Elder", 16)) if ages & bit],
            "textures": [{"label": lab, "tids": _tids(planner, t), "size": _size_of(src, t)} for t, lab in zip(pl["textures"], pl["labels"])],
            "parts": len(pl["parts"]), "tested": True}


def _colour_name(material, base, subset):
    """'sofaclub_fabric_dkcamel' -> 'Dark camel': one of the game's colours for a part, in words."""
    rest = material[len(base) + 1:] if material.startswith(base + "_") else material
    if rest.startswith(subset + "_"):
        rest = rest[len(subset) + 1:]
    return _words(rest.replace("_", "")) or material


def _size_of(src, name):
    """[width, height] of one of the game's textures, or [256, 256] if it can't be read (the page's layer size)."""
    got = src.texture(name)
    return [got[0], got[1]] if got else [256, 256]


def make_view(h, sc, qs):
    """What the maker's 3D view draws: a stand-in Sim of the right age and sex wearing the hairstyle or clothes
    (photo_face, wear_on), or the piece of furniture on its own; with "tids" (furniture: each part's)."""
    import face3d
    from studio import recolour
    kind, key = _make_args({"kind": qs.get("kind", [""])[0], "key": qs.get("key", [""])[0]})
    hood = qs.get("hood", [""])[0]
    got = _make_ready(h, sc, hood, "draw it")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    if kind == "furniture":
        base = key[:-len("_cres")]
        with planner.__dict__.setdefault("_work", threading.Lock()):
            stage = planner.object_stage("plant", base)
        if not stage:
            return {"error": "Couldn't draw that piece: its 3D files couldn't be read."}
        return dict(stage, subsets=_furniture_tids(planner, base))
    game = _game_of(h, hood)
    age = AGES.get(qs.get("age", ["Adult"])[0] or "Adult")
    if age is None or not game:
        raise Bad("bad request")
    if kind in OVERLAY_KINDS:
        return _makeup_view(planner, install, game, key, age)
    if kind == "accessories":   # (Phase 4b: shown as its texture only, until worn in the 3D view)
        return {"error": "Couldn't draw it: glasses and jewellery are shown as their colours only."}
    src = _recolour_source(planner, install)
    try:
        parts = recolour.parts_for(src, key)
    except recolour.RecolourError as e:
        return {"error": "Couldn't draw it: %s." % e}
    bit = face3d.AGE_BITS.get(age, 8)
    part = next((k for k, items, _ in parts if recolour.props_of(items).get("age", 0) & bit), None)
    if part is None:
        return {"error": "Couldn't draw it: it isn't made for that age."}
    props = recolour.props_of(next(items for k, items, _ in parts if k == part))
    spec = dict(STAND_IN, sex="m" if props.get("gender") == 2 else "f")
    try:
        out = photo_face(planner, game, spec, "everyday", 0, "", age, whole=True)
        if props.get("outfit") == 1:
            out = wear_on(planner, game, out, age, spec["sex"], "", hair=part, tone=spec["tone"])
        elif props.get("outfit") == 16:
            top = next((k for k in planner.outfit_choices(age, spec["sex"], "everyday") if planner.install.idx["outfits"][k][5] == 4), None)
            out = wear_on(planner, game, out, age, spec["sex"], "", top, tone=spec["tone"], bottom=part)
        else:
            out = wear_on(planner, game, out, age, spec["sex"], "", part, tone=spec["tone"])
    except Bad as e:
        return {"error": "Couldn't draw it: %s." % e}
    except Exception as e:  # noqa: BLE001 - an odd custom content file shouldn't break the Studio
        log.info("Studio: the maker's stand-in couldn't wear %s: %s", key, e)
        return {"error": "Couldn't draw it: its files couldn't be read."}
    return out


def _makeup_view(planner, install, game, key, age):
    """The maker's stand-in Sim with the game's item on their face: its texture layer put among the face's in the
    game's order (skin, eyes, make-up under 80, brows, lipstick), brows in place of the stand-in's own."""
    import face3d
    from studio import makeup
    try:
        pl = makeup.plan(_makeup_source(planner, install), key)
    except makeup.MakeupError as e:
        return {"error": "Couldn't draw it: %s." % e}
    p = pl["props"]
    if not p.get("age", 0) & face3d.AGE_BITS.get(age, 8):
        return {"error": "Couldn't draw it: it isn't made for that age."}
    spec = dict(STAND_IN, sex="m" if p.get("gender") == 2 else "f")
    try:
        out = photo_face(planner, game, spec, "everyday", 0, "", age, whole=True)
    except (Bad, ValueError) as e:
        return {"error": "Couldn't draw it: %s." % str(e).rstrip(".")}
    face = out.get("face") or {}
    layers = list(face.get("tex") or [])
    with planner.__dict__.setdefault("_work", threading.Lock()):
        mine = planner._layers([pl["texture"]])
    if len(layers) < 3 or not mine:
        return {"error": "Couldn't draw it: its picture couldn't be read."}
    what, at = pl["kind"]["what"], len(layers) - 1      # (the stand-in's layers: skin, eyes, brows)
    if what == "eye colour":
        layers[1] = mine[0]
    elif what == "eyebrows":
        layers[at] = mine[0]
    elif what == "lipstick":
        layers.append(mine[0])
    else:
        layers.insert(at, mine[0])
    face["tex"] = layers
    return out


def _furniture_tids(planner, base):
    """{mesh group: [texture ids]} of a piece as object_stage draws it: each shape's mesh groups and the texture of the
    material the shape names for each (the same reading as object_stage's)."""
    import face3d
    out = {}
    objs = planner._objects()
    for sname in sorted(n for n in objs["shpe"] if n.startswith(base + "_") and not re.search(r"thumbnail|lod\d|shadow", n)):
        texts = face3d._sg_texts(planner._obj_res("shpe", sname) or b"")
        node = next((x for x in texts if x.endswith("_gmnd") and "lod" not in x), None)
        if not node:
            continue
        k = texts.index(node) + 1
        while k + 1 < len(texts):
            group, mat = texts[k], texts[k + 1]
            k += 2
            md = planner._obj_res("txmt", mat + "_txmt")
            tex = face3d._txmt_texture(md) if md else None
            if tex:
                tid = planner._tid("ob", tex)
                if tid not in out.setdefault(group.lower(), []):
                    out[group.lower()].append(tid)
    return out


def make_preview(h, sc, body):
    """{"pictures": [{"index", "w", "h", "rgba" (base64)}], "tone"}: each of the thing's pictures painted by the recipe,
    at most `size` wide (a kept one is the game's own)."""
    from studio import furniture, recolour
    kind, key = _make_args(body)
    target = _make_target(kind, body)
    size = body.get("size", 256)
    if size not in MAKE_SIZES:
        raise Bad("bad request")
    got = _make_ready(h, sc, body.get("hood", ""), "show it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    from studio import makeup
    extra = {}
    try:
        if kind == "hairstyles":   # (Phase 4b group 4: its outline against the photo's hair, face on and from the side)
            sim, age, sex = _hairstyle_sim(h, body)
            steps, scores = hairstyle_steps(planner, age, sex, key, sim, made.downloads)
            pics, tone = hairstyle_views(planner, age, sex, key, sim, steps_move(planner, age, sex, steps), made.downloads), None
            extra = {"scores": scores}
        elif kind in OVERLAY_KINDS:
            pics, tone = makeup.previews(_makeup_source(planner, install), key, target, size), None
        elif kind == "accessories":
            from studio import accessories
            pics, tone = accessories.previews(_accessory_source(planner, install), key, target, size)[:1], None
        elif kind == "skins":   # (Phase 4b group 3: the adult woman's face and body; and the value On the scale would give)
            from studio import skins
            ssrc = _skin_source(planner, install)
            colour = _skin_colour(target)
            pics, tone = skins.previews(ssrc, key, colour, size), None
            extra = {"genetic": skins.genetic_on_scale(ssrc, colour)}
        elif kind == "walls":   # (Phase 6)
            from studio import coverings
            pics, tone = [(0, coverings.previews(_covering_source(planner, install), key, target, _covering_size(body), size))], None
        elif kind == "furniture":
            pics = [(k, pic) for k, _, pic in furniture.previews(_furniture_source(planner, install), key, target, body.get("starts") or None, size)]
            tone = None
        else:
            src = _recolour_source(planner, install)
            pics = recolour.previews(src, key, target, size)
            parts = recolour.parts_for(src, key)
            colour = target if isinstance(target, tuple) else _main_colour(target)
            tone = recolour.shown_tone(parts, recolour.nearest_hair(recolour.lab(colour))) if recolour.OUTFITS.get(recolour.props_of(parts[0][1]).get("outfit")) == "hair" and colour else None
    except (recolour.RecolourError, furniture.FurnitureError, makeup.MakeupError) + _accessory_error() as e:
        return {"error": "Couldn't show it: %s." % e}
    # (the pixels themselves, not a PNG: the page's 2D canvas would premultiply a PNG, turning see-through texels'
    # colour black, as f3dTex notes for the game's own)
    return {"pictures": [{"index": k, "w": pic[0], "h": pic[1], "rgba": base64.b64encode(pic[2]).decode()} for k, pic in pics],
            "tone": tone, **extra}


def _main_colour(target):
    first = next((r for r in target["textures"] if r != "keep"), None)
    c = first.get("colour") if isinstance(first, dict) else None
    return tuple(c) if isinstance(c, list) and len(c) == 3 and all(type(x) is int and 0 <= x <= 255 for x in c) else None


def _make_resources(planner, install, kind, key, target, title, body, small):
    """(resources, what make gave, record kind, word for the file name, what it is in words)."""
    from studio import accessories, furniture, makeup, recolour
    if kind == "hairstyles":   # (Phase 4b group 4: body "_sim" is _hairstyle_sim's, set by the route; or a shared recipe)
        from studio import cc_check, dbpf_write, hairstyles
        if body.get("_sim"):
            sim, age, sex = body["_sim"]
            steps, _scores = hairstyle_steps(planner, age, sex, key, sim)
            body["recipe"] = {"age": next(a for a, n in AGES.items() if n == age), "sex": sex, "steps": steps}   # (kept for sharing)
        else:
            r = _hair_recipe(body.get("recipe"))
            age, sex, steps = AGES[r["age"]], r["sex"], r["steps"]
        move_for = accept = None
        if HAIRSTYLE_AGES_IN_GAME:   # (the same steps on each other age's own head; an age the checker refuses is left out)
            world = body.get("_world")

            def move_for(bits):
                try:
                    return steps_move(planner, AGE_BIT_INDEX.get(bits & -bits, 3), sex, steps)
                except (Bad, ValueError, KeyError, IndexError, TypeError) as e:
                    raise hairstyles.HairstyleError("that age's head couldn't be read") from e

            def accept(resources, copied):
                if world is None:
                    return False
                world.add_copied(copied)
                return cc_check.check(dbpf_write.package_bytes(resources), world).ok
        res = hairstyles.make(_hair_source(planner, install), key, steps_move(planner, age, sex, steps), title, _hair_tag(steps),
                              move_for=move_for, accept=accept)
        return res, "hairstyle", "hairstyle", "the hairstyle “%s”" % title
    if kind == "skins":   # (Phase 4b group 3: always the smaller picture format; see studio/skins.py)
        from studio import skins
        ssrc = _skin_source(planner, install)
        colour = _skin_colour(target)
        world = body.get("_world")   # (a name that clashes steps to the next free one, as walls and floors do)
        res = skins.make(ssrc, key, colour, title, _skin_genetic(body, ssrc, colour), clash=world.clash if world is not None else None)
        return res, "skin", "skin tone", "the skin tone “%s”" % title
    if kind == "accessories":
        res = accessories.make(_accessory_source(planner, install), key, target, title, small=small)
        return res, "accessories", res["what"], "the %s colour “%s”" % (res["what"], title)
    if kind in OVERLAY_KINDS:
        res = makeup.make(_makeup_source(planner, install), key, target, title, small=small)
        if (res["what"] == "eye colour") != (kind == "eyes"):
            raise makeup.MakeupError("that isn't one of the game's %s" % ("eye colours" if kind == "eyes" else "make-up"))
        if kind == "eyes":
            return res, "eyes", "eyes", "the eye colour “%s”" % title
        return res, "makeup", res["what"], "the %s colour “%s”" % (res["what"], title)
    if kind == "furniture":
        res = furniture.make(_furniture_source(planner, install), key, target, title, body.get("starts") or None, small=small)
        return res, "furniture", "furniture", "the furniture colour “%s”" % title
    if kind == "walls":   # (Phase 6: always DXT1; a GUID no covering or object in the game or Downloads has)
        from studio import coverings
        world = body.get("_world")
        taken = (world.covering_guids | world.object_guids) if world is not None else set()
        cost = body.get("cost")
        if cost is not None and type(cost) is not int:
            raise coverings.CoveringError("its price must be a whole number")
        desc = body.get("description")
        res = coverings.make(_covering_source(planner, install), key, target, title, taken, _covering_size(body), cost,
                             desc if isinstance(desc, str) else "", clash=world.clash if world is not None else None)
        res["parts"] = 1
        return res, "covering", res["what"], "the %s “%s”" % (res["what"], title)
    res = recolour.make(_recolour_source(planner, install), key, target, title, small=small)
    word = RECOLOUR_KINDS.get(res["kind"], "outfit")
    return res, "recolour", word, "the %s recolour “%s”" % (word, title)


def _make_title(body, kind):
    name = body.get("name")
    title = re.sub(r"[^A-Za-z0-9 _-]+", " ", name if isinstance(name, str) else "")
    return re.sub(r" {2,}", " ", title).strip()[:40].strip() or {"tables": "Table", "decor": "Decor", "walls": "Wall or floor", "furniture": "Furniture colour", "makeup": "Make-up", "eyes": "Eye colour", "accessories": "Accessory colour", "skins": "Skin tone", "hairstyles": "Hairstyle"}.get(kind, "Recolour")


def make_check(h, sc, body):
    """The Check button: the file made and checked as Put in the game would check it, but not saved. {"ok", "problems",
    "size", "needs", "resources", "kinds"}."""
    from studio import cc_check, dbpf_write, furniture, makeup, recolour
    kind, key = _make_args(body)
    target = _make_target(kind, body)
    small = body.get("small", True)
    if type(small) is not bool:
        raise Bad("bad request")
    if kind == "hairstyles":
        body["_sim"] = _hairstyle_sim(h, body)
    got = _make_ready(h, sc, body.get("hood", ""), "check it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    world = _saved_sim_world(install, made.downloads)
    if kind in ("walls", "skins", "hairstyles"):
        body["_world"] = world   # (Phase 6: the GUIDs a made wall or floor mustn't take; free names, other ages' checks)
    try:
        res, rkind, _, _ = _make_resources(planner, install, kind, key, target, _make_title(body, kind), body, small)
    except (recolour.RecolourError, furniture.FurnitureError, makeup.MakeupError) + _accessory_error() as e:
        return {"error": "Couldn't check it: %s." % e}
    raw = dbpf_write.package_bytes(res["resources"])
    world.add_copied(res.get("copied", ()))   # (Phase 4b group 4: the game's own models and mesh nodes it copies)
    rep = cc_check.check(raw, world)
    kinds = {}
    for r in res["resources"]:
        kinds[cc_check.NAMES.get(r[0], "%08X" % r[0])] = kinds.get(cc_check.NAMES.get(r[0], "%08X" % r[0]), 0) + 1
    import gamegate   # (phase 4c) the memory it adds once on screen, at High and at Medium, for the gauge's line
    facts = gamegate.inspect_bytes(raw)
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "needs": len(rep.needs_downloads),
            "resources": len(res["resources"]), "kinds": kinds, "parts": res["parts"],
            "cost": gamegate.cost([facts])["bytes"], "cost_medium": gamegate.cost([facts], 1)["bytes"],
            "replaced_by": _replaced_names(h, made, rep) if rkind == "recolour" else []}


def _known_names(h, downloads):
    """(Phase 5, P6) {Downloads file, as normcase'd relative path: the known mod's name} from the last Downloads check of
    the user folder these Downloads belong to (its kept result's knownmods entries). {} when there's none. Read only."""
    import discovery
    import json
    try:
        location = os.path.dirname(downloads)
        inst = next((i for i in h.store.instances() if discovery.same_path(i["path"], location)), None)
        if not inst:
            return {}
        with open(h._cc_saved(inst["id"]), encoding="utf-8") as f:
            known = (json.load(f).get("report") or {}).get("known") or []
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return {}
    out = {}
    for e in known if isinstance(known, list) else []:
        if isinstance(e, dict) and isinstance(e.get("name"), str):
            for f in e.get("files") or []:
                if isinstance(f, str):
                    out[os.path.normcase(f.replace("/", os.sep))] = e["name"]
    return out


def _replaced_names(h, made, rep):
    """(Phase 5, P6) The Downloads files that replace a game part a hair or clothes recolour is drawn with (its mesh,
    say: a default replacement), so the game may draw theirs instead of the new colour. [{"file", "name"}], each named
    as the last Downloads check knew it (knownmods), else by its file name. Only said, never a reason to refuse."""
    files = sorted({x[3] for x in rep.replaced})
    if not files:
        return []
    known = _known_names(h, made.downloads)
    return [{"file": f, "name": known.get(os.path.normcase(f.replace("/", os.sep))) or os.path.splitext(os.path.basename(f))[0]}
            for f in files[:5]]


def make_into_game(h, sc, body, shared=None):
    """Make it and save it into "Sims 2 Tracker made" in Downloads, as recolour_into_game: the player's click, the game
    closed, checked twice, recorded with Undo; refused if the same thing is there already. shared (phase 4.3): a made
    item from a shared file (shared_into_game): if its names would clash with the game, Downloads or something made
    here, it's made again under a new name (so new IDs), up to SHARED_TRIES times; the very same file already made
    here is reported as there rather than refused."""
    from studio import cc_check, dbpf_write, furniture, makeup, recolour
    kind, key = _make_args(body)
    target = _make_target(kind, body)
    small = body.get("small", True)
    if type(small) is not bool:
        raise Bad("bad request")
    title = _make_title(body, kind)
    if kind == "hairstyles" and not HAIRSTYLES_IN_GAME:
        return {"error": "Couldn't put it in the game: hairstyles wait for their test in the game first."}
    if kind == "hairstyles" and shared is None:
        body["_sim"] = _hairstyle_sim(h, body)
    if kind == "hairstyles" and not HAIRSTYLE_AGES_IN_GAME and (body["_sim"][1] if body.get("_sim") else AGES.get((target or {}).get("age"))) != AGES["Adult"]:
        return {"error": "Couldn't put it in the game: hairstyles for teens, children and elders wait for their test in the game first."}
    if kind == "furniture" and not FURNITURE_IN_GAME:
        return {"error": "Couldn't put it in the game: furniture colours wait for their test in the game first."}
    if kind == "makeup" and not MAKEUP_IN_GAME:
        return {"error": "Couldn't put it in the game: make-up waits for its test in the game first."}
    if kind == "eyes" and not EYES_IN_GAME:
        return {"error": "Couldn't put it in the game: eye colours aren't switched on in the tracker yet."}
    if kind == "accessories" and not ACCESSORIES_IN_GAME:
        return {"error": "Couldn't put it in the game: glasses and jewellery wait for their test in the game first."}
    if kind == "skins" and not SKINS_IN_GAME:
        return {"error": "Couldn't put it in the game: skin tones wait for their test in the game first."}
    if kind == "walls" and not COVERINGS_IN_GAME:
        return {"error": "Couldn't put it in the game: walls and floors wait for their test in the game first."}
    got = _make_ready(h, sc, body.get("hood", ""), "put it in the game")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    try:
        have = made.manifest()["made"]
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    ages = kind == "hairstyles" and HAIRSTYLE_AGES_IN_GAME
    world = _saved_sim_world(install, made.downloads) if shared is not None or kind in ("walls", "skins") or ages else None
    if kind in ("walls", "skins") or ages:
        body["_world"] = world
    base_title = title
    for attempt in range(1, (SHARED_TRIES if shared is not None else 1) + 1):
        if attempt > 1:
            title = "%s %d" % (base_title[:36].strip(), attempt)
        try:
            res, rkind, word, what = _make_resources(planner, install, kind, key, target, title, body, small)
        except (recolour.RecolourError, furniture.FurnitureError, makeup.MakeupError) + _accessory_error() as e:
            return {"error": "Couldn't put it in the game: %s." % e}
        raw = dbpf_write.package_bytes(res["resources"])
        mine = {tuple(r[:4]) for r in res["resources"]}
        live = [r for r in have if not r.get("undone") and os.path.isfile(os.path.join(made.folder, r["file"]))]
        if shared is not None:
            digest = hashlib.sha256(raw).hexdigest()
            same = next((r for r in live if r.get("sha256") == digest), None)
            if same:
                return {"already": same["file"], "error": "It's in your game already, as “%s”." % same["file"]}
            if any(world.clash(r[0], r[2]) for r in res["resources"]) or any(mine & {tuple(x) for x in r.get("resources") or ()} for r in live):
                continue   # (a name taken here: made again under the next name)
            what = what.replace("the ", "the shared ", 1)
            break
        if any(r.get("kind") == rkind and mine & {tuple(x) for x in r.get("resources") or ()} for r in live):
            return {"error": "Couldn't put it in the game: the same thing is already there. Change it a little, or Undo the one in the game first."}
        break
    else:
        return {"error": "Couldn't put it in the game: its names clash with things already in your game or Downloads folder, even under new names."}
    stem, n = "Sims 2 Tracker %s %s" % (title, word), 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "Sims 2 Tracker %s %s %d" % (title, word, n), n + 1
    world = world or _saved_sim_world(install, made.downloads)
    world.add_copied(res.get("copied", ()))
    # (Phase 5, P6) a default replacement in Downloads for the same hair or clothes is named, as the check did (asked
    # before saving: the world then holds the new package too)
    replaced = _replaced_names(h, made, cc_check.check(raw, world)) if rkind == "recolour" else []
    try:
        rec = made.save(stem, raw, world, what, kind=rkind, full_colour=not small)
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    from studio import sharing   # (phase 4.3: what it was made from, so it can be shared and made again)
    sharing.keep_recipe(os.path.dirname(made.home), rec["sha256"], {"kind": kind, "key": key, "recipe": body.get("recipe"), "name": title,
                                                                    "small": small, **({"starts": body["starts"]} if body.get("starts") else {}),
                                                                    **{k: body[k] for k in ("tsize", "cost", "description") if kind == "walls" and body.get(k) is not None}})
    return {"file": rec["file"], "kind": rkind, "tone": res.get("hairtone"), "parts": res["parts"], "size": len(raw),
            "needs": len(rec.get("needs_downloads") or []), "family": res.get("family", ""),   # (13 Dec 2026: a photo Sim can then wear it)
            "replaced_by": replaced}


# ---- (phase 4.3, 4.4) sharing from Studio: the format and reader are studio/share.py, the choosing studio/sharing.py
def _share_dirs(sc):
    from studio import share
    return os.path.join(sc.root, "outgoing"), share.Incoming(sc.root)


def _share_made_rows(h, sc, body):
    """The made-items records named in a share request (by file name), from the record of the neighbourhood's game
    (body["hood"]), or from every game's record when no neighbourhood is given."""
    files = body.get("made") or []
    if not isinstance(files, list) or len(files) > 200 or not all(isinstance(f, str) and len(f) < 200 for f in files):
        raise Bad("bad request")
    if not files:
        return []
    import madefiles   # (each game folder keeps its own record, in <data>/studio/games/<id>/made)
    data = os.path.dirname(sc.root)
    game = _game_of(h, body["hood"]) if isinstance(body.get("hood"), str) and body["hood"] else None
    records = {"game": madefiles.all_made(data, game)} if game else madefiles.every_record(data)   # the game shared from
    if not any(records.values()):
        raise Bad("the record of made items couldn't be read")
    want, out, seen = set(files), [], set()
    for rows in records.values():
        for r in rows:
            key = (r.get("file"), r.get("sha256"))
            if r.get("file") in want and not r.get("undone") and r.get("kind") in MADE_KINDS and key not in seen:
                seen.add(key)
                out.append(r)
    return out


def _share_asked(body, *need):
    """A share request's own fields checked before anything is read (Bad, so a 400, for anything its page doesn't send)."""
    from studio import share
    if "kind" in need and body.get("kind") not in share.KINDS:
        raise Bad("bad request")
    if "token" in need and not (isinstance(body.get("token"), str) and re.fullmatch(r"[0-9a-f]{32}", body["token"])):
        raise Bad("bad request")
    if "id" in need and not (isinstance(body.get("id"), str) and re.fullmatch(r"[0-9a-f]{16}", body["id"])):
        raise Bad("bad request")


def share_plan(h, sc, body):
    from studio import share, sharing
    _share_asked(body, "kind")
    try:
        plan = sharing.plan_for(sc, os.path.dirname(sc.root), body.get("kind"), body.get("ids"), _share_made_rows(h, sc, body))
    except share.ShareError as e:
        return {"error": "Couldn't get it ready to share: %s." % e}
    out = plan.summary()
    if body.get("kind") == "all":
        for p in out["private"]:
            p["ticked"] = True   # (Export all is the player's own copy: their photos and videos go unless they untick them)
    return out


def share_make(h, sc, body):
    import server
    from studio import share, sharing
    _share_asked(body, "kind")
    include = body.get("include") or []
    if not isinstance(include, list) or len(include) > 400 or not all(isinstance(x, str) and len(x) < 80 for x in include):
        raise Bad("bad request")
    out_dir, _ = _share_dirs(sc)
    _tidy_outgoing(out_dir)
    token = secrets.token_hex(16)
    try:
        plan = sharing.plan_for(sc, os.path.dirname(sc.root), body.get("kind"), body.get("ids"), _share_made_rows(h, sc, body))
        got = sharing.make_file(plan, include, os.path.join(out_dir, token), server.VERSION,
                                "My Studio work %s" % time.strftime("%Y-%m-%d") if body.get("kind") == "all" else None)
    except share.ShareError as e:
        return {"error": "Couldn't make the file: %s. Try again." % e}
    except OSError as e:
        return {"error": "Couldn't make the file: %s. Try again." % (e.strerror or e)}
    return {"token": token, "name": got["name"], "size": got["size"], "left_out": got["left_out"]}


def _tidy_outgoing(out_dir, older=3600):
    """Made files the page has had an hour to save go (only folders named as share_make names them)."""
    import shutil
    try:
        names = os.listdir(out_dir)
    except OSError:
        return
    now = time.time()
    for n in names:
        d = os.path.join(out_dir, n)
        try:
            if re.fullmatch(r"[0-9a-f]{32}", n) and os.path.isdir(d) and now - os.path.getmtime(d) > older:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def share_file(h, sc, token):
    """(the made file, its name) for the page to save; Bad if it's gone."""
    from studio import share
    out_dir, _ = _share_dirs(sc)
    if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{32}", token):
        raise Bad("that file isn't one the tracker made")
    d = os.path.join(out_dir, token)
    try:
        names = [n for n in os.listdir(d) if n.endswith((share.EXT, ".Sims2Pack"))]   # (and a lot made as a Sims2Pack)
    except OSError:
        names = []
    if len(names) != 1:
        raise Bad("that file isn't there any more; make it again")
    return os.path.join(d, names[0]), names[0]


def _custom_check(h, sc, hood):
    """have(guid) -> bool for custom skins, colours and make-up on this PC, or None while the game's 3D files aren't read."""
    try:
        planner = h._get_planner()
        if not h._planner_ready(planner):
            return None
        seen = set()
        for sex in ("f", "m"):
            got = photo_custom_items(planner, sex)
            groups = [got.get(k) or [] for k in ("skin", "eye", "hair")] + list((got.get("makeup") or {}).values())
            for group in groups:
                for x in group:
                    if isinstance(x, dict) and x.get("id"):
                        seen.add(str(x["id"]).lower())
        return lambda g: str(g).lower() in seen
    except Exception:  # noqa: BLE001 - a check that can't be made just says nothing is missing
        return None


def share_upload(h, sc, body):
    from studio import share
    _, inc = _share_dirs(sc)
    try:
        if body.get("op") == "start":
            return {"token": inc.start(body.get("size"))}
        if body.get("op") == "add":
            data = body.get("data")
            if not isinstance(data, str) or len(data) > share.Incoming.PIECE * 4 // 3 + 8:
                raise share.ShareError("that piece of the file is too big")
            try:
                raw = base64.b64decode(data, validate=True)
            except ValueError:
                raise share.ShareError("that piece of the file didn't arrive whole") from None
            return {"have": inc.add(body.get("token"), body.get("at"), raw)}
        if body.get("op") == "cancel":
            inc.drop(body.get("token"))
            return {"ok": True}
    except share.ShareError as e:
        return {"error": "Couldn't open the file: %s. Try again." % e}
    raise Bad("bad request")


def share_read(h, sc, body):
    """Open the sent file and say what it holds and what this PC lacks; a file that isn't right is refused and dropped."""
    from studio import share, sharing
    _share_asked(body, "token")
    _, inc = _share_dirs(sc)
    try:
        path = inc.path(body.get("token"))
        with share.open_shared(path) as s:
            sharing.check_contents(s)
            # (only checked when it needs custom items: reading the game's lists can take a while)
            have = _custom_check(h, sc, body.get("hood")) if s.manifest.get("needs") else None
            return sharing.preview(s, have, sc)
    except share.ShareError as e:
        inc.drop(body.get("token"))
        return {"error": "Couldn't open the file: %s." % e}


def share_add(h, sc, body):
    from studio import share, sharing
    _share_asked(body, "token")
    _, inc = _share_dirs(sc)
    hood = body.get("hood") if isinstance(body.get("hood"), str) and len(body.get("hood")) < 200 else ""
    try:
        path = inc.path(body.get("token"))
        with share.open_shared(path) as s:
            sharing.check_contents(s)
            got = sharing.add_to_studio(s, sc, os.path.dirname(sc.root), hood)
    except sharing.NoRoom as e:
        return {"error": str(e)}
    except share.ShareError as e:
        return {"error": "Couldn't add it: %s. Try again." % e}
    except Bad as e:
        return {"error": "Couldn't add it: %s." % e}
    except OSError as e:
        return {"error": "Couldn't add it: %s. Try again." % (e.strerror or e)}
    inc.drop(body.get("token"))
    return got


def shared_into_game(h, sc, body):
    """(phase 4.3) A made item from a shared file, made again from this PC's own game files and put in the game on the
    player's click: the same checks, record and Undo as make_into_game (owner approved, 12 Dec 2026). If its names
    would clash with something in the game or Downloads, it's given a new name (so new IDs); if the very same file is
    there already, nothing is written."""
    from studio import sharing, share
    _share_asked(body, "id")
    sid = body.get("id")
    try:
        item = next((x for x in sharing.shared_made(sc) if x["id"] == sid), None)
    except Bad as e:
        return {"error": "Couldn't put it in the game: %s." % e}
    if not item:
        return {"error": "Couldn't put it in the game: it isn't waiting any more."}
    r = item["recipe"]
    got = make_into_game(h, sc, dict(r, hood=body.get("hood", "")), shared=item)
    if got.get("file"):
        try:
            sharing.mark_shared_made(sc, sid, done=got["file"])
        except (share.ShareError, Bad, OSError):
            pass
    return got


def daily_studio_copy(data_dir, folder, keep, version):
    """(phase 4.4) The daily copy of Studio's work (sharing.daily_copy), called beside the tracker's daily data copy."""
    from studio import sharing
    return sharing.daily_copy(Scenes(data_dir), data_dir, folder, keep, version)


# ---------------------------------------------------------------- (Phase 6) the Lot maker
# Stage 2: an empty lot of any size the game has a template for, into the game's lot bin (studio/lots.py), through
# MadeFolder.save's place "lotcatalog": the game closed, checked twice against the template it was made from, the
# lowest free cx_ number, recorded, Undo, Changes to your game. Shown and checked now; saved only after Phase 6's first
# sitting (S1) has shown the bin lists it, places it and the lot loads.
LOTS_IN_GAME = True   # (switched on in 8.05: Sitting 1 part C, 16 Dec, the bin listed six made lots, placed and loaded)
# Stage 2b: one room of ordinary walls with a floor (studio/lotwalls.py), on flat ground clear of the edges (lotwalls.safe_area). Its
# own switch: on only once the sitting has loaded such a lot, its rooms lit and scored. Stage 3's builder rides on it
# for ground-floor walls, floors and paint (Sitting 1 parts D and E); roofs and an upstairs keep their own switches.
ROOMS_IN_GAME = True
# Stage 3b roofs (Sitting 1 part F) and stage 3's second storey (part G): off until their part of the sitting.
ROOFS_IN_GAME = True   # (switched on in 8.23: the 19 Dec night sitting set the game's own gable beside ours; both show
# and hide alike in every view: drawn with the Roof tool or one floor up with walls up, hidden on the ground floor)
UPSTAIRS_IN_GAME = True   # (switched on in 8.26: on 20 Dec, B2 made in 8.25 took the game's stairs and a one-Sim family and
# saved with him outside, downstairs and upstairs; the earlier hangs were the part order fixed in 8.25, r99)
# (18 Dec 2026) Building on the gently uneven ground of the game's home templates: the lot is built on ground levelled
# under its walls, floors and roofs as Build mode levels it (lotwalls.level_ground, r33 and r68), up to lotwalls.STEEP,
# for the plan, its 3D view, Check and Scene alike. Off, a lot that needed levelling waits to go in the game (the lot
# bin, with a family, or as a Sims2Pack) and only perfectly flat lots go in. On once a sitting has placed a levelled lot
# from the bin and seen its walls stand on the ground, nothing floating or buried, and Build mode add to it.
LEVEL_GROUND_IN_GAME = True   # (switched on in 8.24: on 19 Dec late a levelled lot placed from the bin stood on the
# ground; Build mode added a wall and floor beside it, and all of it came back after saving and reopening)
# The four community sizes (4 x 5, 5 x 4, 5 x 5, 6 x 3) whose templates were saved from a played lot: offered once
# lots.without_leftovers takes out what that lot left (r25), after a sitting has placed and opened one of each.
LEFTOVER_SIZES_IN_GAME = True   # (switched on in 8.22: one of each placed from the bin in Strangetown and opened, 19 Dec)
ROOM_WALL, ROOM_FLOOR = "2cd905d3", "8d5b8978"
ROOF_COVERING = "2cdcc1f8"   # (Gray Slate, the covering "S3b roofs 2" passed with in the game, 17 Dec. Covering 0 drew
# only the gable ends on a made lot, 18 Dec; the cause isn't settled, as 105 of the game's own lot files store 0 on every
# roof row and the game writes 0 itself (r94). Neutral Slate, 0cdcc049, is the game's own default look if wanted.)
LOT_MOST_WALLS, LOT_MOST_FLOORS, LOT_MOST_ROOFS = 4000, 3600, 64
# Stage 4: doors, windows and one-tile things copied from the game's own bin lots (studio/lotthings.py). Its own switch:
# on only once the sitting's S10 has seen a copied door and window cut their walls and Sims walk through.
THINGS_IN_GAME = True   # (switched on in 8.23: on 19 Dec a copied Base door cut its wall, gave the game's own door menu
# and a Sim walked in and out through it)
# (r36) things of more than one object (Base doors, most windows, beds, sofas, desks) copied whole: every part, only
# the lead's object record. Its own switch, on only once a sitting has seen them work from both sides in the game;
# off, only one-part things are offered.
MULTI_PART_THINGS_IN_GAME = True   # (switched on in 8.23: the two-part door above, and a two-tile bath with a short end
# against a wall shown, used and kept through save and reload on 19 Dec; lotthings.END_WALL keeps baths that way)
LOT_MOST_THINGS = 200
LOT_THING_KEY = re.compile(r"([A-Za-z0-9]{1,12})/(\d{8})/(\d{1,5})")   # (pack folder / bin lot number / its set's lead)
LOT_THING_SKIP = re.compile(r"(staircase|chimney|nullmodel|plumbob|mailbox|placeholder|fence|pool|column)")
LOT_ROOF_SHAPES = ("gable", "hipped", "tall")   # (stage 3b: lotwalls.ROOF_SHAPES)     # (stage 3: the builder's plan, at most a 6 x 6 lot's worth)   # ("Paste" Paint and "Snow-Blind White" Carpet, both base game)


def _lot_held(room):
    """What in a lot request still waits for its test in the game, as the words for "... go in the game only after
    they've been tested in it", or "" if nothing does. room is _lot_ask's: None, a stage 2b room or {"plan": ...}."""
    if not LOTS_IN_GAME:
        return "lots"
    if not room:
        return ""
    if not ROOMS_IN_GAME:
        return "lots with walls or floors"
    plan = room.get("plan") or {}
    if plan.get("roofs") and not ROOFS_IN_GAME:
        return "roofs"
    if not UPSTAIRS_IN_GAME and (any(len(x) == 7 and x[6] == 1 for x in plan.get("walls", []))
                                 or any(len(x) == 4 and x[3] == 1 for x in plan.get("floors", []))
                                 or any(len(x) == 6 and x[5] == 1 for x in plan.get("roofs", []))
                                 or any(x[4] == 1 for x in plan.get("things", []))):
        return "upstairs rooms"
    if plan.get("things") and not THINGS_IN_GAME:
        return "doors, windows and things"
    return ""


def _lot_place(h, sc, hood):
    """(game folder, install, MadeFolder, {(kind, width, depth): template path}); Bad when the game isn't found."""
    from studio import lots
    game, install, made = _ingame_place(h, sc, hood)
    return game, install, made, lots.templates(install)


def _lot_parts(path):
    """A template's parts (lots.template_parts), kept while the file is unchanged."""
    from studio import lots
    st = os.stat(path)
    key = (os.path.normcase(path), st.st_size, st.st_mtime_ns)
    with _lock:
        got = _LOT_PARTS.get(key)
    if got is None:
        got = lots.template_parts(path)
        with _lock:
            if len(_LOT_PARTS) >= 64:
                _LOT_PARTS.clear()
            _LOT_PARTS[key] = got
    return lots.without_leftovers(got) if LEFTOVER_SIZES_IN_GAME else got


_LOT_PARTS = {}


_LOT_OFFERS = {}


def _lot_bin_files(install):
    """{(pack, number): path} of the game's own bin lots, every pack's (TSData\\Res\\UserData\\LotCatalog)."""
    out = {}
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        folder = os.path.join(install, pack, "TSData", "Res", "UserData", "LotCatalog")
        for name in sorted(os.listdir(folder)) if re.fullmatch(r"[A-Za-z0-9]{1,12}", pack) and os.path.isdir(folder) else ():
            m = re.fullmatch(r"cx_(\d{8})\.package", name, re.I)
            if m:
                out[(pack, m.group(1))] = os.path.join(folder, name)
    return out


def _lot_bin_parts(path):
    """A shipped bin lot's parts (type, group, instance, instance-high, bytes), read whole."""
    import dbpf
    with open(path, "rb") as f:
        raw = f.read()
    p = dbpf.Package(path, raw)
    return [(e[0], e[1], e[2], e[3], p.data(e)) for e in p.entries]


_OBJD_TILES = {}


def _objd_tiles(install):
    """{GUID: lotthings.multi_tile} of the object definitions (OBJD) in every pack's objects package
    (TSData\\Res\\Objects\\objects.package, and a stuff pack's TSData\\Res\\StuffPack\\Objects\\SPObjects.package), so
    lotthings.offers can tell a lot's live state record from a dead object's leftover (r101). Kept for the files as
    they are; an unreadable package is left out."""
    import dbpf
    from studio import lotthings, measured
    files = []
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        for f in (os.path.join(install, pack, "TSData", "Res", "Objects", "objects.package"),
                  os.path.join(install, pack, "TSData", "Res", "StuffPack", "Objects", "SPObjects.package")):
            if re.fullmatch(r"[A-Za-z0-9]{1,12}", pack) and os.path.isfile(f):
                files.append(f)
    key = tuple((f, os.path.getsize(f), os.path.getmtime(f)) for f in files)
    with _lock:
        if _OBJD_TILES.get("key") == key:
            return _OBJD_TILES["got"]
    got = {}
    for f in files:
        try:
            p = dbpf.Package(f)
            for e in p.of_type(measured.T_OBJD):
                d = p.data(e)
                if len(d) >= 88:
                    got.setdefault(measured.guid_of(d), lotthings.multi_tile(d))
        except (OSError, ValueError, struct.error, dbpf.Damaged):
            continue
    with _lock:
        _OBJD_TILES.clear()
        _OBJD_TILES.update(key=key, got=got)
    return got


def _lot_offers(install):
    """{key: {"kind", "model", "guid", "version", "path", "lead"}} of the things the game's own bin lots can give
    (lotthings.offers; LOT_THING_SKIP's kinds left out: stairs, chimneys and the like need more than one tile or the
    game's own tools), kept for the files as they are. Reading all 69 takes a few seconds."""
    import dbpf
    from studio import lotthings
    files = _lot_bin_files(install)
    key = (MULTI_PART_THINGS_IN_GAME,) + tuple(sorted((k, os.path.getsize(f), os.path.getmtime(f)) for k, f in files.items()))
    with _lock:
        if _LOT_OFFERS.get("key") == key:
            return _LOT_OFFERS["got"]
    got, tiles = {}, _objd_tiles(install)
    for (pack, num), f in sorted(files.items()):
        try:
            offered = lotthings.offers(_lot_bin_parts(f), MULTI_PART_THINGS_IN_GAME, tiles)
        except (OSError, ValueError, struct.error, dbpf.Damaged, lotthings.Bad):
            continue
        for lead, o in offered.items():
            if not LOT_THING_SKIP.search(o["model"]):
                got["%s/%s/%d" % (pack, num, lead)] = {"kind": o["kind"], "model": o["model"], "guid": o["guid"],
                                                       "version": o["version"], "path": f, "lead": lead,
                                                       "parts": o["parts"], "direction": o["direction"]}
    with _lock:
        _LOT_OFFERS.clear()
        _LOT_OFFERS.update(key=key, got=got)
    return got


def _lot_version(parts):
    from studio import lotthings
    raw = next((p[4] for p in parts if p[0] == lotthings.T_OBJM and p[2] == 1), None)
    return lotthings.read_objm(raw)["version"] if raw else 0


# ---- (Phase 6 stage 5) tables from their sizes: a copy of one of the game's tables, its code byte for byte (the owner's
# narrow exception), a new GUID and group clash-checked, a shape of the player's sizes (studio/measured.py)
MEASURED_IN_GAME = True   # (switched on in 8.23: a made end table listed in Buy mode at its price, took a lamp on its
                          # top as the game's own end table does, and both came back after saving and reopening the lot, 19 Dec)
# (Phase 6 stage 6) decor from a photo: its own switch, on once a sitting had bought one and seen it saved and reloaded
DECOR_IN_GAME = True   # (switched on in 8.24: a made jug listed under Sculptures at its price, put down on a lot,
                       # and still there after saving and a full restart of the game, 19 Dec late)


def _table_source(planner, install):
    """measured.GameSource for this install, kept on the planner while its index and the install are the same."""
    from studio import measured
    with _lock:
        got = getattr(planner, "_s2t_tables", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = measured.GameSource(planner, install)
    with _lock:
        planner._s2t_tables = (planner.install.idx, install, src)
    return src


def _table_asked(body):
    """A made table's request checked before anything is read: Bad (a 400) for anything its page never sends."""
    from studio import measured
    if not isinstance(body, dict) or body.get("kind") not in measured.KINDS or body.get("base") not in measured.BASES \
            or measured.KINDS[body["kind"]].get("family"):
        raise Bad("bad request")
    if not isinstance(body.get("hood", ""), str) or any(not isinstance(body.get(k), str) for k in ("top_finish", "frame_finish")):
        raise Bad("bad request")
    for k in ("width", "depth", "top", "leg", "price"):
        if type(body.get(k)) not in (int, float):
            raise Bad("bad request")
    for k in ("name", "description", "top_picture", "frame_picture"):
        if body.get(k) is not None and not isinstance(body.get(k), str):
            raise Bad("bad request")


def _table_picture(body, part):
    """(256, 256, RGBA) of the player's picture for a finish of "photo" (a PNG data URL), measured.MeasuredError if
    it's missing or isn't one."""
    from studio import measured, paint
    url = body.get(part + "_picture") or ""
    if not url.startswith(DATA_PNG):
        raise measured.MeasuredError("pick the part of your photo to use as its finish")
    try:
        got = paint.png_read(base64.b64decode(url[len(DATA_PNG):], validate=True))
    except (ValueError, paint.PaintError):
        raise measured.MeasuredError("the picture for its finish couldn't be read") from None
    if got[:2] != (measured.PICTURE, measured.PICTURE):
        raise measured.MeasuredError("the picture for its finish isn't %d by %d" % (measured.PICTURE, measured.PICTURE))
    return got


def _table_body(planner, body):
    """The made table's choices from a request, the finishes as the game's floor textures; Bad for anything the page
    never sends, measured.MeasuredError for a choice it can't take."""
    from studio import measured
    if body.get("kind") not in measured.KINDS or body.get("base") not in measured.BASES:
        raise Bad("bad request")
    out = {k: body.get(k) for k in ("width", "depth", "top", "leg", "base", "price")}
    floors = {n for n, _ in (room_materials(planner) or {}).get("floors", [])}
    for k in ("top_finish", "frame_finish"):
        f = body.get(k)
        if f == "photo":   # (stage 6: the player's own photo, a texture of its own)
            out[k] = _table_picture(body, k[:-len("_finish")])
            continue
        tex = _cover_texture(planner, f) if isinstance(f, str) and f in floors else None
        if not tex:
            raise measured.MeasuredError("choose a finish for its top and its frame from the list")
        out[k] = tex
    for k in ("name", "description"):
        if body.get(k) is not None and not isinstance(body.get(k), str):
            raise Bad("bad request")
    return out


def tables_info(h, sc, qs):
    """(Phase 6 stage 5) What a table can be made from: {kinds: [{key, label, height (cm)}], finishes: [[key, label]],
    bases, sizes, price, tested}; {"error"} while the game's 3D files aren't read."""
    from studio import measured
    got = _make_ready(h, sc, qs.get("hood", [""])[0], "list the tables")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    heights = _table_source(planner, install).heights()
    mats = room_materials(planner) or {}
    return {"kinds": [{"key": k, "label": v["label"], "height": round(heights[k] * 100)} for k, v in measured.KINDS.items() if k in heights],
            "finishes": mats.get("floors", []), "bases": list(measured.BASES), "sizes": measured.SIZE, "price": list(measured.PRICE),
            "tested": MEASURED_IN_GAME}


def _table_made(h, sc, body, doing):
    """(planner, install, made, world, resources from measured.make) or {"error"}."""
    from studio import measured
    got = _make_ready(h, sc, body.get("hood", ""), doing)
    if isinstance(got, dict):
        return got
    planner, install, made = got
    world = _saved_sim_world(install, made.downloads)
    src = _table_source(planner, install)
    try:
        choice = _table_body(planner, body)
        groups = set(world.game_groups) | {(k >> 64) & 0xFFFFFFFF for k in world._dl}
        res = measured.make(src.objects(), src.scene, body["kind"], choice, _make_title(body, "tables"),
                            body.get("description") or "", world.object_guids | world.covering_guids, groups)
    except measured.MeasuredError as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    world.allow_objects(src.objects(), src.scene)
    return planner, install, made, world, res


def tables_check(h, sc, body):
    """The made table, made and checked as Put in the game would check it, but not saved."""
    from studio import cc_check, dbpf_write
    _table_asked(body)
    got = _table_made(h, sc, body, "check it")
    if isinstance(got, dict):
        return got
    _, _, _, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, world)
    import gamegate
    facts = gamegate.inspect_bytes(raw)
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(res["resources"]),
            "height": round(res["height"] * 100), "cost": gamegate.cost([facts])["bytes"], "tested": MEASURED_IN_GAME}


def tables_put(h, sc, body):
    """Put the made table in Downloads, as make_into_game: the game closed, checked twice, recorded with Undo."""
    from studio import dbpf_write
    _table_asked(body)
    if not MEASURED_IN_GAME:
        return {"error": "Couldn't put it in the game: made tables wait for their test in the game first."}
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    got = _table_made(h, sc, body, "put it in the game")
    if isinstance(got, dict):
        return got
    _, _, made, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    title = _make_title(body, "tables")
    stem, n = "Sims 2 Tracker %s table" % title, 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "Sims 2 Tracker %s table %d" % (title, n), n + 1
    try:
        rec = made.save(stem, raw, world, "the table “%s”" % title, kind="table")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"file": rec["file"], "kind": "table", "size": len(raw)}


# ---- Phase 6 stage 6: decor from a photo (studio/photoshape.py makes the shape, measured.py the game object). The
# optional photo-to-3D model (TripoSR, MIT; cgb/triposr-onnx-webgpu's export, its picture half with 8-bit weights) runs
# in the page on the graphics card with ONNX Runtime Web's WebGPU build (MIT, 1.31.1 as vendor/onnx), fetched with it
# rather than shipped (its .wasm, the asyncify build its WebGPU part loads, is 29 MB). Trial 16 Dec on this PC's RTX 4070: loaded in 2.6 s, a photo read in 1.0 s,
# its 64-point grid in 1.1 s. Kept in <data>/studio/models/triposr, fetched on the player's click (the panel names the
# model, its size, where it comes from and the licences first) from the tracker's own GitHub pre-release models-2
# (the owner's choice, 16 Dec; published by the plan chat with the three licence files and credits), each file's size
# and SHA-256 checked as online.fetch_model checks Find online's model.
SHAPE_MODEL = [{"name": "triplane_q8.onnx", "size": 885712, "sha256": "7721f5a45e79e02de8c6e909c21fb8e922fd0b594038a8fc1cfefa42c79ad6d5"},
               {"name": "triplane_q8.onnx.data", "size": 483785728, "sha256": "50bf9b1c1218dc2c7fb6051d0d2cb7a48a1c5f75cc86e67a9d0e09a931298e35"},
               {"name": "decoder.onnx", "size": 173796, "sha256": "6ff43581f1d2b46aa61764c2729a8d33985b51cb6c8088cf36ffee3fd70355eb"},
               {"name": "ort.webgpu.min.mjs", "size": 70742, "sha256": "329cd956772397a1aedd668e911195d39afefb182f6fc14aafa4f08ac8d8f379"},
               {"name": "ort-wasm-simd-threaded.asyncify.mjs", "size": 53457, "sha256": "59cf781530e1a16df2a291d78798e3ec1152467edaec402d6f9599d85047c302"},
               {"name": "ort-wasm-simd-threaded.asyncify.wasm", "size": 28747738, "sha256": "ca319e9539cd0f1e291cf56074760121eaf39650f5dbf84b6e52c07f4b2944ec"}]
SHAPE_MODEL_URL = "https://github.com/Albinoboy64/sims2-tracker/releases/download/models-2/"
_shape_model_seen = {}   # path -> (size, mtime) of a file whose hash matched
_shape_job = {"state": "idle"}


def _shape_model_path(h, name):
    return os.path.join(_scenes(h).root, "models", "triposr", name)


def _shape_file_ok(path, m):
    """One of the model's files here and matching (hashed once while its size and time stay)."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    if st.st_size != m["size"]:
        return False
    if _shape_model_seen.get(path) == (st.st_size, st.st_mtime_ns):
        return True
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            sha.update(b)
    if sha.hexdigest() != m["sha256"]:
        return False
    _shape_model_seen[path] = (st.st_size, st.st_mtime_ns)
    return True


def shape_model_here(h):
    """Every file of the photo-to-3D model here and matching."""
    return all(_shape_file_ok(_shape_model_path(h, m["name"]), m) for m in SHAPE_MODEL)


def decor_model_get(h):
    """(the player's click, after the panel's words on it) Fetches the photo-to-3D model's files that aren't here and
    matching, in the background, from SHAPE_MODEL_URL; the panel follows "job"."""
    from studio import online
    import savebackup
    if not SHAPE_MODEL_URL:
        return {"error": "The photo-to-3D model isn't offered yet."}
    with _lock:
        if _shape_job.get("state") == "running":
            return {"job": dict(_shape_job)}
        if shape_model_here(h):
            return {"job": {"state": "done"}}
        want = [m for m in SHAPE_MODEL if not _shape_file_ok(_shape_model_path(h, m["name"]), m)]
        try:
            savebackup.check_space(os.path.dirname(os.path.dirname(_shape_model_path(h, "x"))), sum(m["size"] for m in want), "the photo-to-3D model")
        except ValueError as e:
            return {"error": str(e)}
        _shape_job.clear()
        _shape_job.update(state="running", progress=0.0, error="")
    total, done = sum(m["size"] for m in want), [0]

    def run():
        try:
            for m in want:
                online.fetch_model(dict(m, url=SHAPE_MODEL_URL + m["name"]), _shape_model_path(h, m["name"]),
                                   progress=lambda p, m=m: _shape_job.update(progress=round((done[0] + p * m["size"]) / total, 3)))
                done[0] += m["size"]
            _shape_job.update(state="done", progress=1.0)
        except ValueError as e:
            _shape_job.update(state="error", error=str(e).replace("picture-matching", "photo-to-3D"))
        except OSError:
            _shape_job.update(state="error", error="GitHub couldn't be reached. Check the internet connection and try again.")
        except Exception:  # noqa: BLE001
            log.exception("Studio: getting the photo-to-3D model failed")
            _shape_job.update(state="error", error="Something went wrong. The details are in tracker.log.")
    threading.Thread(target=run, name="shape-model", daemon=True).start()
    return {"job": dict(_shape_job)}


def _decor_asked(body, saving):
    """A decor request checked before anything is read: Bad (a 400) for anything its page never sends."""
    if not isinstance(body, dict) or body.get("way") not in ("turned", "model"):
        raise Bad("bad request")
    for k in ("height", "turn") + (("width",) if body["way"] == "turned" else ()):
        if type(body.get(k)) not in (int, float):
            raise Bad("bad request")
    if type(body.get("detail")) is not int or type(body.get("smooth")) is not int:
        raise Bad("bad request")
    if body["way"] == "turned" and not isinstance(body.get("profile"), list):
        raise Bad("bad request")
    if body["way"] == "model" and (not isinstance(body.get("grid"), str) or type(body.get("n")) is not int or len(body["grid"]) > 2_000_000):
        raise Bad("bad request")
    if saving:
        if type(body.get("price")) is not int or not isinstance(body.get("picture"), str) or not isinstance(body.get("hood", ""), str):
            raise Bad("bad request")
        for k in ("name", "description"):
            if body.get(k) is not None and not isinstance(body.get(k), str):
                raise Bad("bad request")


def _decor_shape(body):
    """(mesh group, triangles) from the request, photoshape.ShapeError if it can't be made."""
    from studio import photoshape
    spec = {k: body.get(k) for k in ("way", "profile", "width", "height", "turn", "detail", "smooth", "n")}
    if body["way"] == "model":
        try:
            spec["grid"] = base64.b64decode(body["grid"], validate=True)
        except ValueError:
            raise photoshape.ShapeError("the model's shape couldn't be read") from None
    return photoshape.made_shape(spec)


def decor_info(h, sc, qs):
    """What decor from a photo takes: {height, detail, price, tested, model: {"here", "offered", "mb", "job"}}."""
    from studio import measured, photoshape
    here = shape_model_here(h)
    return {"height": list(photoshape.HEIGHT), "detail": list(photoshape.BUDGET), "width": [2, 100], "price": list(measured.PRICE),
            "tested": DECOR_IN_GAME, "model": {"here": here, "offered": bool(SHAPE_MODEL_URL), "job": dict(_shape_job),
                                                  "mb": round(sum(m["size"] for m in SHAPE_MODEL) / 1e6)}}


def decor_shape(h, sc, body):
    """The shape as the game will have it, for the page to draw: {"pos" (cm, rounded), "faces", "triangles",
    "height", "across": [x, y] (cm)} or {"error"}."""
    from studio import photoshape
    _decor_asked(body, False)
    try:
        g, n = _decor_shape(body)
    except photoshape.ShapeError as e:
        return {"error": "Couldn't make its shape: %s." % e}
    pos = [[round(c * 100, 1) for c in p] for p in g["pos"]]
    span = lambda k: round(max(p[k] for p in pos) - min(p[k] for p in pos))
    return {"pos": pos, "uv": [[round(u, 4), round(v, 4)] for u, v in g["uv"]], "faces": g["faces"], "triangles": n,
            "height": round(max(p[2] for p in pos)), "across": [span(0), span(1)]}


def _decor_made(h, sc, body, doing):
    """(planner, install, made, world, resources from measured.make) or {"error"}."""
    from studio import measured, photoshape
    got = _make_ready(h, sc, body.get("hood", ""), doing)
    if isinstance(got, dict):
        return got
    planner, install, made = got
    world = _saved_sim_world(install, made.downloads)
    src = _table_source(planner, install)
    try:
        shape, _n = _decor_shape(body)
        crop = _table_picture({"top_picture": body.get("picture")}, "top")
        choice = {"shape": shape, "picture": (photoshape.PICTURE, photoshape.PICTURE, photoshape.picture(crop)), "price": body["price"]}
        groups = set(world.game_groups) | {(k >> 64) & 0xFFFFFFFF for k in world._dl}
        res = measured.make(src.objects(), src.scene, "decor", choice, _make_title(body, "decor"),
                            body.get("description") or "", world.object_guids | world.covering_guids, groups)
    except (measured.MeasuredError, photoshape.ShapeError) as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    world.allow_objects(src.objects(), src.scene)
    return planner, install, made, world, res


def decor_check(h, sc, body):
    """The made decor, made and checked as Put in the game would check it, but not saved."""
    from studio import cc_check, dbpf_write
    _decor_asked(body, True)
    got = _decor_made(h, sc, body, "check it")
    if isinstance(got, dict):
        return got
    _, _, _, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, world)
    import gamegate
    facts = gamegate.inspect_bytes(raw)
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(res["resources"]),
            "height": round(res["height"] * 100), "cost": gamegate.cost([facts])["bytes"], "tested": DECOR_IN_GAME}


def decor_put(h, sc, body):
    """Put the made decor in Downloads, as tables_put."""
    from studio import dbpf_write
    _decor_asked(body, True)
    if not DECOR_IN_GAME:
        return {"error": "Couldn't put it in the game: made decor waits for its test in the game first."}
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    got = _decor_made(h, sc, body, "put it in the game")
    if isinstance(got, dict):
        return got
    _, _, made, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    title = _make_title(body, "decor")
    stem, n = "Sims 2 Tracker %s decor" % title, 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "Sims 2 Tracker %s decor %d" % (title, n), n + 1
    try:
        rec = made.save(stem, raw, world, "the decor “%s”" % title, kind="decor")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"file": rec["file"], "kind": "decor", "size": len(raw)}


def decor_model_file(h, name):
    """Send a file of the photo-to-3D model (one of SHAPE_MODEL's, all of them here and matching) from the disk in
    pieces; True if sent."""
    if not any(m["name"] == name for m in SHAPE_MODEL) or not shape_model_here(h):
        return False
    ctype = {".mjs": "text/javascript", ".wasm": "application/wasm"}.get(os.path.splitext(name)[1], "application/octet-stream")
    _send_path(h, _shape_model_path(h, name), ctype, {"Cache-Control": "no-store"})
    return True


def lots_things(h, sc, qs):
    """(Phase 6 stage 4) The things the Lot maker can copy into a lot of this kind and size: {"things": [{"key",
    "kind", "name"}], "tested"}, one a kind of thing, those whose records fit the size's template (lotthings.fits)."""
    from studio import lotthings
    one = lambda k: qs.get(k, [""])[0]
    try:
        w, d = int(one("width")), int(one("depth"))
    except ValueError:
        raise Bad("bad request") from None
    _lot_ask({"kind": one("kind"), "width": w, "depth": d})
    try:
        _, install, _, temps = _lot_place(h, sc, one("hood"))
    except Bad as e:
        return {"error": "Couldn't list the things: %s." % e}
    path = temps.get((one("kind"), w, d))
    if not path:
        return {"things": [], "tested": THINGS_IN_GAME}
    try:
        version = _lot_version(_lot_parts(path))
    except (OSError, ValueError, lotthings.Bad) as e:
        return {"error": "Couldn't list the things: the game's lot template couldn't be read (%s)." % e}
    seen, rows = set(), []
    for key, o in sorted(_lot_offers(install).items()):
        if lotthings.fits(o["version"], version) and (o["kind"], o["guid"]) not in seen:
            seen.add((o["kind"], o["guid"]))
            rows.append({"key": key, "kind": o["kind"], "name": _words(o["model"]), "parts": o["parts"], "dir": o["direction"]})
    rows.sort(key=lambda r: (("door", "window", "thing").index(r["kind"]), r["name"].lower(), r["key"]))
    return {"things": rows, "tested": THINGS_IN_GAME}


def _lot_ask(body):
    """(kind, width, depth, name, description, room) from a request, room None, {"width", "depth", "wall", "floor"}
    (stage 2b) or {"plan": {"walls", "floors"}, and (3b) "roofs" and "roof"} (stage 3, the builder); Bad for anything
    the page never sends."""
    kind, w, d = body.get("kind"), body.get("width"), body.get("depth")
    name, desc, room, plan = body.get("name", ""), body.get("description", ""), body.get("room"), body.get("plan")
    if kind not in ("home", "community") or type(w) is not int or type(d) is not int or not (20 <= w <= 60 and 20 <= d <= 60) \
            or not isinstance(name, str) or not isinstance(desc, str) or len(name) > 200 or len(desc) > 2000:
        raise Bad("bad request")
    if room is not None:
        if not isinstance(room, dict) or set(room) != {"width", "depth", "wall", "floor"} \
                or any(type(room[k]) is not int or not 2 <= room[k] <= 40 for k in ("width", "depth")) \
                or any(not isinstance(room[k], str) or not re.fullmatch(r"[0-9a-f]{8}", room[k]) for k in ("wall", "floor")):
            raise Bad("bad request")
    if plan is not None:   # (stage 3: the builder's walls and floors, in the template's tiles)
        hexg = lambda g: isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g)
        tile = lambda v: type(v) is int and 0 <= v <= 60
        storey = lambda rest: rest in ([], [0], [1]) and all(type(v) is int for v in rest)   # (none, or 0 or 1: r16 Q4)
        roofs = plan.get("roofs", []) if isinstance(plan, dict) else None
        things = plan.get("things", []) if isinstance(plan, dict) else None   # (stage 4: [key, x, y, direction, storey])
        if not isinstance(things, list) or len(things) > LOT_MOST_THINGS \
                or any(not isinstance(x, list) or len(x) != 5 or not isinstance(x[0], str) or not LOT_THING_KEY.fullmatch(x[0])
                       or not tile(x[1]) or not tile(x[2]) or x[3] not in (0, 2, 4, 6) or type(x[3]) is not int or x[4] not in (0, 1)
                       or type(x[4]) is not int for x in things):
            raise Bad("bad request")
        if room is not None or not isinstance(plan, dict) or set(plan) - {"things"} not in ({"walls", "floors"}, {"walls", "floors", "roofs", "roof"}) \
                or not isinstance(roofs, list) or len(roofs) > LOT_MOST_ROOFS or plan.get("roof", "") != "" and not hexg(plan.get("roof")) \
                or any(not isinstance(x, list) or len(x) not in (5, 6) or not all(tile(v) for v in x[:4]) or x[4] not in LOT_ROOF_SHAPES
                       or not storey(x[5:]) for x in roofs) \
                or not isinstance(plan["walls"], list) or not isinstance(plan["floors"], list) \
                or len(plan["walls"]) > LOT_MOST_WALLS or len(plan["floors"]) > LOT_MOST_FLOORS \
                or any(not isinstance(x, list) or len(x) not in (6, 7) or not all(tile(v) for v in x[:4]) or not hexg(x[4]) or not hexg(x[5])
                       or not storey(x[6:]) for x in plan["walls"]) \
                or any(not isinstance(x, list) or len(x) not in (3, 4) or not tile(x[0]) or not tile(x[1]) or not hexg(x[2])
                       or not storey(x[3:]) for x in plan["floors"]):
            raise Bad("bad request")
        room = {"plan": plan}
    return kind, w, d, name, desc, room



def _lot_pick(rows, want):
    """want's GUID if the catalogue rows hold it, else the first row's, or None for an empty catalogue."""
    return want if any(r["guid"] == want for r in rows) else (rows[0]["guid"] if rows else None)


_LOT_COVERINGS = {}
LOT_ROOF_ENTRY = 0xACA8EA06   # (a roof covering's catalogue entry, XROF)


def _lot_coverings(install):
    """{"walls": [{"guid", "name", "cost"}], "floors": [...], "roofs": [{"guid", "name"}]} the game's catalogue shows
    (coverings.entry_props; roofs from their own entries, XROF 0xACA8EA06, research r16 Q3), by name, kept for the
    install's catalogue files as they are. A wall or floor's cost is its catalogue entry's, as build mode charges it
    (research r17 Q2: per wall side, per floor tile); roofs cost nothing (r17 Q3)."""
    from studio import cc_check, coverings
    import dbpf
    files = coverings.catalogue_files(install)
    key = tuple((f, os.path.getsize(f), os.path.getmtime(f)) for f in files if os.path.isfile(f))
    with _lock:
        if _LOT_COVERINGS.get("key") == key:
            return _LOT_COVERINGS["got"]
    out = {"wall": {}, "floor": {}, "roof": {}}
    for f in files:
        try:
            pk = dbpf.Package(f)
            for e in pk.of_type(coverings.COVER):
                props = coverings.entry_props(pk.data(e))
                if props and props.get("showincatalog", 1) and not props.get("deprecated", 0):
                    cost = props.get("cost", 0)
                    out[coverings.kind_of(props)].setdefault("%08x" % props["guid"], (str(props.get("name") or "").strip() or "%08x" % props["guid"],
                                                                                    cost if isinstance(cost, int) and 0 <= cost <= 100000 else 0))
            for e in pk.of_type(LOT_ROOF_ENTRY):
                try:
                    props = {k.lower(): v for k, v in cc_check.read_cpf(pk.data(e), "catalogue entry").items()}
                except cc_check.Bad:
                    continue
                if str(props.get("type", "")).lower() == "roof" and isinstance(props.get("guid"), int) and 0 < props["guid"] <= 0xFFFFFFFF \
                        and props.get("showincatalog", 1) and not props.get("deprecated", 0):
                    out["roof"].setdefault("%08x" % props["guid"], (str(props.get("name") or "").strip() or "%08x" % props["guid"], None))
        except (OSError, ValueError, struct.error, dbpf.Damaged):
            continue
    got = {}
    for k, v in out.items():
        rows = sorted(({"guid": g, "name": n, **({} if c is None else {"cost": c})} for g, (n, c) in v.items()), key=lambda r: (r["name"].lower(), r["guid"]))
        seen = {}
        for r in rows:   # (one name for several colours: numbered, so the list tells them apart)
            seen[r["name"]] = seen.get(r["name"], 0) + 1
            if seen[r["name"]] > 1:
                r["name"] = "%s %d" % (r["name"], seen[r["name"]])
        got[k + "s"] = rows
    with _lock:
        _LOT_COVERINGS.clear()
        _LOT_COVERINGS.update(key=key, got=got)
    return got


def _lot_made(made, hood_key):
    """The lots this game's record lists in the lot bin and not undone, newest first."""
    rows = [r for r in made.manifest()["made"] if r.get("place") == "lotcatalog" and not r.get("undone") and r.get("state") != "pending"]
    return [{"file": r["file"], "what": r.get("what") or r["file"], "made": r.get("made"), "state": r.get("state")} for r in reversed(rows)]


LOT_PLAN_KEYS = ("kind", "width", "depth", "name", "description", "plan")
MAX_LOT_PLANS = 200


class LotPlans:
    """(Phase 6) The Lot maker's lots, kept as they're made so the player can carry on later or share one:
    <data>/studio/lotplans/<id>.json, {"saved", "lot": the request the page sends for Check (kind, width, depth, name,
    description, plan)}, checked with _lot_ask on the way in and out. Deleted ones go to studio/removed, for Undo."""

    def __init__(self, data_dir):
        self.root = os.path.join(data_dir, "studio")
        self.dir = os.path.join(self.root, "lotplans")

    def _path(self, pid):
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid):
            raise Bad("that lot isn't one the Lot maker knows")
        return os.path.join(self.dir, pid + ".json")

    def _gone(self, pid):
        return os.path.join(self.root, "removed", "lot_" + pid + ".json")

    @staticmethod
    def check(lot):
        if not isinstance(lot, dict) or set(lot) - set(LOT_PLAN_KEYS) or "plan" not in lot:
            raise Bad("that lot isn't what the Lot maker writes")
        try:
            _lot_ask(lot)
        except Bad:
            raise Bad("that lot isn't what the Lot maker writes") from None
        return {k: lot[k] for k in LOT_PLAN_KEYS if k in lot}

    def list(self):
        out = []
        if not os.path.isdir(self.dir):
            return out
        for fn in os.listdir(self.dir):
            if not re.fullmatch(r"[0-9a-f]{16}\.json", fn):
                continue
            path = os.path.join(self.dir, fn)
            try:
                doc = Scenes._read(path) or {}
                lot = self.check(doc.get("lot"))
                out.append({"id": fn[:16], "name": lot["name"] or "My lot", "kind": lot["kind"], "width": lot["width"], "depth": lot["depth"],
                            "saved": _num(doc.get("saved", os.path.getmtime(path)), 0, 1e11), "walls": len(lot["plan"]["walls"])})
            except (Bad, OSError, OverflowError, TypeError, ValueError) as e:   # (one damaged file is listed as such)
                out.append({"id": fn[:16], "name": "", "error": f"Couldn't read this lot: {e}."})
        out.sort(key=lambda r: -r.get("saved", 0))
        return out

    def get(self, pid):
        doc = Scenes._read(self._path(pid))
        if doc is None:
            raise Bad("that lot isn't there any more")
        return {"id": pid, "saved": _num(doc.get("saved", 0), 0, 1e11), "lot": self.check(doc.get("lot"))}

    def keep(self, lot, pid=None):
        lot = self.check(lot)
        with _lock:
            os.makedirs(self.dir, exist_ok=True)
            if pid:
                if not os.path.isfile(self._path(pid)):   # (kept again: only a lot that's there)
                    raise Bad("that lot isn't there any more")
            else:
                if len([f for f in os.listdir(self.dir) if f.endswith(".json")]) >= MAX_LOT_PLANS:
                    raise Bad(f"there are already {MAX_LOT_PLANS} lots kept; delete some first")
                pid = secrets.token_hex(8)
            now = time.time()
            safefile.write_json(self._path(pid), {"saved": now, "lot": lot}, ensure_ascii=False, separators=(",", ":"))
        return {"id": pid, "saved": now}

    def forget(self, pid):
        path = self._path(pid)
        with _lock:
            if not os.path.isfile(path):
                raise Bad("that lot isn't there any more")
            os.makedirs(os.path.dirname(self._gone(pid)), exist_ok=True)
            os.replace(path, self._gone(pid))
        return {"ok": True}

    def unforget(self, pid):
        path = self._path(pid)
        with _lock:
            if not os.path.isfile(self._gone(pid)) or os.path.exists(path):
                raise Bad("that lot can't be put back")
            os.makedirs(self.dir, exist_ok=True)
            os.replace(self._gone(pid), path)
        return {"ok": True}


def _lot_plans(h):
    return LotPlans(os.path.dirname(os.path.abspath(h.store.path)))


def lots_start(h, sc, qs):
    """The Lot maker's start: {"sizes": [{"kind", "width", "depth"}], "tested", "made": [...], "next"} or {"error"}."""
    from studio import dbpf_write
    hood = qs.get("hood", [""])[0]
    try:
        game, install, made, temps = _lot_place(h, sc, hood)
    except Bad as e:
        return {"error": "Couldn't open the Lot maker: %s." % e}
    try:
        rows = _lot_made(made, hood)
    except dbpf_write.Refused as e:
        rows, err = [], str(e)
    else:
        err = ""
    sizes = _lot_sizes(temps)
    cov = _lot_coverings(install)
    return {"sizes": sizes, "tested": LOTS_IN_GAME, "rooms_tested": ROOMS_IN_GAME, "roofs_tested": ROOFS_IN_GAME, "upstairs_tested": UPSTAIRS_IN_GAME, "level_tested": LEVEL_GROUND_IN_GAME, "things_tested": THINGS_IN_GAME, "made": rows, "next": made.next_lot(), "plans": _lot_plans(h).list(),
            "bin": os.path.isdir(made.lot_bin), "walls": cov["walls"], "floors": cov["floors"], "roofs": cov["roofs"],
            "wall": _lot_pick(cov["walls"], ROOM_WALL), "floor": _lot_pick(cov["floors"], ROOM_FLOOR), "roof": _lot_pick(cov["roofs"], ROOF_COVERING),
            **({"made_error": err} if err else {})}


def _lot_build(h, sc, body, doing, for_game=False):
    """(the lot, its template's parts, MadeFolder) or {"error"}. for_game: it's going into a game, so a lot on ground
    that needed levelling is refused until LEVEL_GROUND_IN_GAME; otherwise the lot says so in "uneven"."""
    import dbpf
    from studio import lots
    from studio import lotwalls
    kind, w, d, name, desc, room = _lot_ask(body)
    try:
        _, install, made, temps = _lot_place(h, sc, body.get("hood", ""))
    except Bad as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    path = temps.get((kind, w, d))
    if not path:
        return {"error": "Couldn't %s: your game has no %s lot of %d by %d." % (doing, "home" if kind == "home" else "community", w // 10, d // 10)}
    try:
        parts = _lot_parts(path)
        if not room:
            return lots.empty_lot(parts, name, desc), parts, made
        cov = _lot_coverings(install)
        raw = next((p[4] for p in parts if p[0] == lotwalls.T_ARRAY and p[2] == 1), None)
        if raw is None:
            raise lotwalls.Bad("the game's lot template isn't one the tracker knows")
        heights = lotwalls.read_array(raw)
        if "plan" in room:
            plan = room["plan"]
            walls_ok, floors_ok = {r["guid"] for r in cov["walls"]}, {r["guid"] for r in cov["floors"]}
            if any(x[4] not in walls_ok or x[5] not in walls_ok for x in plan["walls"]) or any(x[2] not in floors_ok for x in plan["floors"]):
                return {"error": "Couldn't %s: a wall or floor isn't in your game's catalogue." % doing}
            roofs, roof = plan.get("roofs", []), plan.get("roof", "")
            if roofs and roof and roof not in {r["guid"] for r in cov["roofs"]}:
                return {"error": "Couldn't %s: that roof isn't in your game's catalogue." % doing}
            if roofs and not roof:   # (none picked: a real covering, never 0, see ROOF_COVERING)
                roof = _lot_pick(cov["roofs"], ROOF_COVERING)
                if not roof:
                    return {"error": "Couldn't %s: your game's catalogue has no roofs." % doing}
            z = [struct.unpack("<f", c)[0] for c in heights["cells"]]
            used = {(x, y) for a in plan["walls"] for x, y in ((a[0], a[1]), (a[2], a[3]))} \
                | {(x[0] + i, x[1] + j) for x in plan["floors"] for i in (0, 1) for j in (0, 1)} \
                | {(x, y) for r in roofs for x in range(min(r[0], r[2]), max(r[0], r[2]) + 1)
                   for y in range(min(r[1], r[3]), max(r[1], r[3]) + 1)}   # (a roof's whole ceiling)
            # (levelled where it isn't flat; built_lot refuses ground too steep to level, as the game does past 0.9375,
            # r68. Into a game only once levelling has passed its sitting, LEVEL_GROUND_IN_GAME)
            uneven = len({z[x * (d + 1) + y] for x, y in used if x <= w and y <= d}) > 1
            if uneven and for_game and not LEVEL_GROUND_IN_GAME:
                return {"error": "Couldn't %s: walls or floors on sloping ground go in the game only after they've been "
                                 "tested in it. Build on the flat part of the lot for now." % doing}
            lev = lambda x, n: x[n] if len(x) > n else 0
            if len({(x[0], x[1], lev(x, 3)) for x in plan["floors"]}) != len(plan["floors"]):
                return {"error": "Couldn't %s: two floors are on one tile." % doing}
            walls = [((x[0], x[1]), (x[2], x[3]), x[4], x[5], lev(x, 6)) for x in plan["walls"]]
            floors = {(x[0], x[1], lev(x, 3)): x[2] for x in plan["floors"]}
            lot = lotwalls.built_lot(parts, name, desc, walls, floors, [((x[0], x[1]), (x[2], x[3]), x[4], lev(x, 5)) for x in roofs],
                                     int(roof, 16) if roofs and roof else 0, level=True)
            lot["uneven"] = uneven
            if plan.get("things"):   # (stage 4: copied from the game's own bin lots, lotthings.place_things)
                from studio import lotthings
                offered, sources, want = _lot_offers(install), {}, []
                for x in plan["things"]:
                    o = offered.get(x[0])
                    if not o:
                        return {"error": "Couldn't %s: a thing on it isn't in your game's own lots." % doing}
                    if o["path"] not in sources:
                        sources[o["path"]] = _lot_bin_parts(o["path"])
                    want.append({"src": sources[o["path"]], "lead": o["lead"], "x": x[1], "y": x[2], "direction": x[3], "level": x[4]})
                try:
                    lot["resources"] = lotthings.place_things([tuple(r) for r in lot["resources"]], want, MULTI_PART_THINGS_IN_GAME,
                                                              _objd_tiles(install))
                except lotthings.Bad as e:
                    return {"error": "Couldn't %s: %s." % (doing, e)}
            return lot, parts, made
        if not any(r["guid"] == room["wall"] for r in cov["walls"]) or not any(r["guid"] == room["floor"] for r in cov["floors"]):
            return {"error": "Couldn't %s: that wall or floor isn't in your game's catalogue." % doing}
        spot = lotwalls.flat_spot([struct.unpack("<f", c)[0] for c in heights["cells"]], w, d, room["width"], room["depth"])
        if not spot:
            return {"error": "Couldn't %s: there's no flat ground for a %d × %d room on this lot, clear of its "
                             "edges. Try a smaller room or a bigger lot." % (doing, room["width"], room["depth"])}
        return lotwalls.walled_lot(parts, name, desc, spot, room["wall"], room["floor"]), parts, made
    except lots.LotError as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    except (OSError, dbpf.Damaged) as e:
        return {"error": "Couldn't %s: the game's lot template couldn't be read (%s). Try again." % (doing, getattr(e, "strerror", None) or e)}


def lots_preview(h, sc, body):
    """The bin's picture of the lot, as a data URL, and its size in tiles."""
    import base64
    from studio import lots
    got = _lot_build(h, sc, body, "show it")
    if isinstance(got, dict):
        return got
    lot = got[0]
    pic = next(r[4] for r in lot["resources"] if r[0] == lots.T_PICTURE)
    return {"picture": "data:image/jpeg;base64," + base64.b64encode(pic).decode(), "tiles": [lot["width"], lot["depth"]],
            "room": list(lot.get("room") or []), "ground": _lot_ground(got[1], lot["width"], lot["depth"]),
            "rooms": lot.get("rooms", 0), "uneven": bool(lot.get("uneven"))}


def _lot_heights(parts, w, d):
    """The template's ground corner heights, x-major over (w + 1) x (d + 1), or None."""
    from studio import lotwalls
    raw = next((p[4] for p in parts if p[0] == lotwalls.T_ARRAY and p[2] == 1), None)
    try:
        heights = lotwalls.read_array(raw) if raw else None
    except lotwalls.Bad:
        heights = None
    if not heights or len(heights["cells"]) < (w + 1) * (d + 1):
        return None
    return [struct.unpack("<f", c)[0] for c in heights["cells"][:(w + 1) * (d + 1)]]


def _lot_ground(parts, w, d):
    """[[x, y]] of the tiles walls and floors can't go on, shown dark on the builder's plan: those whose own corners rise
    more than lotwalls.STEEP, too steep to level (18 Dec; before, every tile that wasn't quite flat)."""
    from studio import lotwalls
    z = _lot_heights(parts, w, d)
    if z is None:
        return []
    return [[x, y] for x in range(w) for y in range(d)
            if (lambda c: max(c) - min(c))([z[(x + i) * (d + 1) + y + j] for i in (0, 1) for j in (0, 1)]) > lotwalls.STEEP + 1e-6]


def _lot_uneven(parts, w, d):
    """[[x, y]] of the tiles whose corners aren't all at the lot's usual ground height (the ones building levels)."""
    z = _lot_heights(parts, w, d)
    if z is None:
        return []
    usual = max(set(z), key=z.count)
    return [[x, y] for x in range(w) for y in range(d)
            if any(z[(x + i) * (d + 1) + y + j] != usual for i in (0, 1) for j in (0, 1))]


LOT_VIEW_EAVE = 0.5       # (metres a made roof's eaves reach past its walls, every side: r33, from 600 of the game's own roofs)
LOT_VIEW_SLOPE = 1.0      # (rise a metre across: twice the pitch, so the Lot maker's 0.5 is 45 degrees, r33)
LOT_VIEW_EAVE_DROP = 0.225   # (the eaves' edge sits this far below the walls' top, so the roof clears the walls by 0.275 m, r33)


def _ridge_x_faces(x0, x1, y0, y1, base, hipped):
    """A roof's faces with its ridge along x (see roof_faces)."""
    e, k = LOT_VIEW_EAVE, LOT_VIEW_SLOPE
    d = y1 - y0
    low = base - LOT_VIEW_EAVE_DROP                            # (r33: the eaves' edge, under the walls' top)
    ym, top, over = (y0 + y1) / 2, low + k * (d / 2 + e), low + k * e   # (the ridge; the roof where it passes over the walls)
    ex0, ex1, ey0, ey1 = x0 - e, x1 + e, y0 - e, y1 + e
    if hipped:
        r0, r1 = x0 + d / 2, x1 - d / 2                       # (the ridge's ends: a square roof comes to a point)
        if r1 < r0:
            r0 = r1 = (x0 + x1) / 2
        return [(True, [(ex0, ey0, low), (ex1, ey0, low), (r1, ym, top), (r0, ym, top)]),
                (True, [(ex1, ey1, low), (ex0, ey1, low), (r0, ym, top), (r1, ym, top)]),
                (True, [(ex0, ey1, low), (ex0, ey0, low), (r0, ym, top)]),
                (True, [(ex1, ey0, low), (ex1, ey1, low), (r1, ym, top)])]
    return [(True, [(ex0, ey0, low), (ex1, ey0, low), (ex1, ym, top), (ex0, ym, top)]),
            (True, [(ex1, ey1, low), (ex0, ey1, low), (ex0, ym, top), (ex1, ym, top)]),
            (False, [(x0, y0, base), (x0, y1, base), (x0, y1, over), (x0, ym, top), (x0, y0, over)]),   # (the gable ends, walls up to the roof)
            (False, [(x1, y1, base), (x1, y0, base), (x1, y0, over), (x1, ym, top), (x1, y1, over)])]


def roof_faces(x0, x1, y0, y1, base, shape):
    """The faces of a made roof over tiles x0-x1, y0-y1 (the lot's own metres), its eaves at the walls' top (base):
    [(covered, [(x, y, z), ...])], covered False for a gable's end. As r16 Q2 has the game build them: a gable's
    ridge along the longer side, a tall gable's along the shorter (both along x when square), a hipped roof's ridge
    along the longer side with its ends sloped too. The eaves reach LOT_VIEW_EAVE past the walls on every side, their
    edge LOT_VIEW_EAVE_DROP below the walls' top, and the ridge is half the span plus the eave above that edge at
    LOT_VIEW_SLOPE (r33: exact for the game's own roofs). A shed's high side, when sheds come, has no eave."""
    w, d = x1 - x0, y1 - y0
    along_x = w <= d if shape == "tall" else w >= d   # (r16 S8: a 6 x 10 gable's ridge along the 10, a tall one's along the 6)
    if along_x:
        return _ridge_x_faces(x0, x1, y0, y1, base, shape == "hipped")
    return [(c, [(y, x, z) for x, y, z in f]) for c, f in _ridge_x_faces(y0, y1, x0, x1, base, shape == "hipped")]


def lot_view_roofs(planner, pkg, lv, place, tris=None):
    """(stage 3b) A made lot's roofs for the Lot maker's view, from its ROOF record: each roof_faces' covered faces in
    the covering's top texture (laid as lot_stage lays the game's, a tile a cell, its rows along the eave) and its
    gable ends in a plain pale wall, at the ceiling's height. tris (a list): the covered faces' triangles in the lot's
    own space are added to it, for lot_wall_parts to cut the walls under them, and the gable ends are left to those
    walls (the attic walls the writer puts under each gable, lotwalls.gable_ends), as Scene draws a placed lot's."""
    import face3d
    from studio import lotwalls
    raw = next((pkg.data(e) for e in pkg.of_type(lotwalls.T_ROOF) if e[2] == 0), None)
    rows = lotwalls.read_roofs(raw)["rows"] if raw else []
    shape = {s: k for k, (s, _) in lotwalls.ROOF_SHAPES.items()}
    groups = {}
    for row in rows:
        _, xa, ya, la, xb, yb, _, style, guid, _, _ = struct.unpack("<iffiffiiIfi", row)
        if style not in shape:
            continue
        name = roof_patterns(planner).get(guid) or _catalog_scripts(planner)["roofs"].get(guid) or _catalog_scripts(planner)["roofs"].get(0)
        tid = _roof_tex(planner, name) if name else None
        base = _level_at(lv, la + 1, (xa + xb) / 2, (ya + yb) / 2)   # (lot_levels counts from level -1)
        if base is None:
            continue
        for covered, f in roof_faces(xa, xb, ya, yb, base, shape[style]):
            if tris is not None:
                if not covered:
                    continue
                tris += [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]
            key = (tid if covered and tid else "lm-gable", covered)
            V, uv, T, N = groups.setdefault(key, ([], [], [], []))
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = f[0], f[1], f[2]
            ux, uy, uz, vx, vy, vz = x1 - x0, y1 - y0, z1 - z0, x2 - x0, y2 - y0, z2 - z0
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            if covered and nz < 0 or not covered and (nx * (x0 - (xa + xb) / 2) + ny * (y0 - (ya + yb) / 2)) < 0:
                nx, ny, nz = -nx, -ny, -nz   # (up for the covered faces, out for a gable's end)
            hx, hy = nx / ln, ny / ln
            down = math.hypot(hx, hy)
            k = len(V)
            for X, Y, Z in f:
                V.append(place(X, Y, Z))
                if covered and down > 0.05:   # (one cell a tile seen from above, its rows along the eave)
                    uv.append((X * -hy / down + Y * hx / down, (X * hx + Y * hy) / down))
                else:
                    uv.append((X + Y, Z) if not covered else (X, Y))
                N.append((-nx / ln, -ny / ln, nz / ln))
            T += [(k, k + i, k + i + 1) for i in range(1, len(f) - 1)]
    if any(k[0] == "lm-gable" for k in groups):
        planner._png("lm-gable", lambda: (4, 4, 0, bytes(LOT_VIEW_GABLE + (255,)) * 16))
    return [{"mesh": dict(face3d.mesh_json(V, uv, T, N), **({"roof": 1, "repeat": 1} if covered else {"wall": 1, "repeat": 1})), "tex": tid}
            for (tid, covered), (V, uv, T, N) in groups.items()]


LOT_VIEW_GABLE = (226, 221, 208)   # (a made gable's end in the view: the game fills it with the walls below, to be seen in the sitting)
LOT_VIEW_LAWN = (104, 150, 76)   # (the lot's ground in the Lot maker's view: its template has no model of its own)


def lots_view(h, sc, body):
    """(stage 3) The lot being made, in 3D for the Lot maker's small view: its floors and walls in the game's own
    coverings, read from the made lot's records exactly as Scene reads a placed lot's (lot_floor_parts,
    lot_wall_parts), the template's own street among its floors, on a flat lawn, as a stage S3View draws (lot_stage's form)."""
    import dbpf
    import face3d
    from studio import dbpf_write
    from studio import lots
    _lot_ask(body)   # (a request its page didn't send is refused before anything is read)
    where = body.get("where", "middle")   # (Scene's set: where the scene stands, as for a placed lot; the view: the middle)
    if where not in LOT_WHERE:
        raise Bad("bad request")
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return {"error": "The game's 3D files aren't read yet. Try again in a minute."}
    got = _lot_build(h, sc, body, "draw it")
    if isinstance(got, dict):
        return got
    lot = got[0]
    p = dbpf.Package("made lot", dbpf_write.package_bytes(lot["resources"]))
    w, d = lot["width"], lot["depth"]
    lv = lot_levels(p)
    if not lv:
        return {"error": "Couldn't draw it: the lot's heights couldn't be read."}
    sx, sy = (w + lots.STREET) / 2, d / 2            # (the middle of the part that can be built on: its street is x 0 to 9)
    ground_walls = [x for x in (body.get("plan") or {}).get("walls") or [] if len(x) < 7 or x[6] == 0]
    if where != "middle" and ground_walls:   # (on a tile's middle, never on a wall line)
        xs, ys = [v for x in ground_walls for v in (x[0], x[2])], [v for x in ground_walls for v in (x[1], x[3])]
        sy = math.floor((min(ys) + max(ys)) / 2) + 0.5
        sx = math.floor((min(xs) + max(xs)) / 2) + 0.5 if where == "inside" else max(lots.STREET + 1.5, min(xs) - 2.5)   # (front: off the street)
    ground = _level_at(lv, 1, sx, sy) or 0.0
    place = lambda X, Y, Z: (sx - X, sy - Y, Z - ground)
    turn = lambda nx, ny, nz: (-nx, -ny, nz)
    out = []
    planner._png("lm-lawn", lambda: (4, 4, 0, bytes(LOT_VIEW_LAWN + (255,)) * 16))
    V = [place(X, Y, ground - 0.01) for X, Y in ((0, 0), (w, 0), (w, d), (0, d))]   # (1 cm under the floors, so they never fight)
    out.append({"mesh": dict(face3d.mesh_json(V, [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], [(0, 0, 1)] * 4), ground=1), "tex": "lm-lawn"})
    try:
        out += lot_floor_parts(planner, p, lv, (0, w, 0, d), place)
        tris = []   # (18 Dec: the roofs first, so the attic walls under a gable stop at the roof, not 3 m up through it)
        roofs = lot_view_roofs(planner, p, lv, place, tris)
        out += lot_wall_parts(planner, p, lv, place, turn, roofs=tris)[0]
        out += roofs
    except Exception as e:  # noqa: BLE001 - one odd covering shouldn't stop the view
        log.info("Studio: the Lot maker's view couldn't draw a covering: %s", e)
        return {"error": "Couldn't draw it: a wall or floor couldn't be read from your game's files."}
    info = {"w": w, "d": d, "spot": [round(sx, 3), round(sy, 3)], "level": 1, "floors": [[1, 0.0]]}
    return {"body": {"parts": out}, "room": True, "noshadow": True, "noframe": True, "label": "Lot", "slots": [], "use": "", "lot": info}

def lots_check(h, sc, body):
    """The Check button: the lot made and checked as Put in the lot bin would check it, not saved."""
    from studio import cc_check, dbpf_write
    got = _lot_build(h, sc, body, "check it")
    if isinstance(got, dict):
        return got
    lot, parts, made = got
    raw = dbpf_write.package_bytes(lot["resources"])
    rep = cc_check.check_lot(raw, parts)
    kinds = {}
    for r in rep.resources:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(lot["resources"]), "kinds": kinds,
            "next": made.next_lot()}


def lots_put(h, sc, body):
    """Put in the lot bin: the player's click, the game closed, checked twice, the lowest free cx_ number, recorded with
    Undo. Refused for anything still waiting for its sitting (_lot_held)."""
    from studio import dbpf_write
    room = _lot_ask(body)[5]
    held = _lot_held(room)
    if held:
        return {"error": "Couldn't put it in the lot bin: %s go in the game only after they've been tested in it."
                         % held}
    got = _lot_build(h, sc, body, "put it in the lot bin", for_game=True)
    if isinstance(got, dict):
        return got
    lot, parts, made = got
    try:
        rec = made.save(None, dbpf_write.package_bytes(lot["resources"]), parts, what=lot["name"], place="lotcatalog", kind="lot")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True, "file": rec["file"]}


FAMILY_MOST = 8   # (the game's households hold at most 8 Sims)


def lots_family(h, sc, body):
    """(Phase 6 extra) A family and their home: the lot into the lot bin and the photo Sims body["sims"] ([{"id",
    "age"}], 1 to FAMILY_MOST) into SavedSims together, each as Put in the lot bin and Put in the game do it (the gate,
    the made record, Undo). All or nothing: if one can't go in, the ones already in come out again. The player then
    places the lot, makes the family from the Sim Bin and moves them in, with the game's own tools. Switched off with
    Put in the lot bin."""
    from studio import dbpf_write, savedsim
    sims = body.get("sims")
    if not isinstance(sims, list) or not 1 <= len(sims) <= FAMILY_MOST or any(
            not isinstance(s, dict) or set(s) - {"id", "age"} or not isinstance(s.get("id"), str) or not re.fullmatch(r"[0-9a-f]{16}", s["id"])
            or s.get("age") is not None and s.get("age") not in savedsim.AGES for s in sims):
        raise Bad("bad request")
    room = _lot_ask(body)[5]
    held = _lot_held(room)
    if held:
        return {"error": "Couldn't put them in the game: %s go in the game only after they've been tested in it."
                         % held}
    known = {x["id"]: x for x in sc.photo_sims()["sims"]}
    if any(s["id"] not in known for s in sims):
        raise Bad("that photo Sim isn't one the Studio knows")
    got = _lot_build(h, sc, body, "put them in the game", for_game=True)   # (built and checked before anything goes in)
    if isinstance(got, dict):
        return got
    lot, parts, made = got
    put = []   # [(saved Sim's file, its face details' file or None)]

    def back(why):
        """The ones already in come out again, newest first, face details too; any that can't are named (audit
        20 Dec: "Nothing was put in" was said even when a Sim stayed)."""
        stayed = []
        for f, details in reversed(put):
            try:
                made.undo(f, "savedsims")
            except dbpf_write.Refused as e:
                log.warning("Studio: a family's Sim couldn't be taken out again: %s", e)
                stayed.append(f)
                continue
            if details:
                try:
                    made.undo(details, "downloads")
                except dbpf_write.Refused as e:   # (still recorded: the made list's Undo can take it out)
                    log.warning("Studio: a family's face details couldn't be taken out again: %s", e)
        if not stayed:
            return {"error": "%s Nothing was put in." % why}
        names = ", ".join(os.path.splitext(f)[0] for f in reversed(stayed))
        return {"error": "%s %s stayed in the Sim Bin: open %s in Studio and press Undo under In the game." % (why, names, "them" if len(stayed) == 1 else "each")}
    try:
        for s in sims:
            r = photo_sim_into_game(h, sc, {"id": s["id"], "age": s.get("age"), "hood": body.get("hood", "")})
            if r.get("error"):
                return back("%s (%s)." % (r["error"].rstrip("."), known[s["id"]]["name"]))
            put.append((r["file"], r.get("details")))
        rec = made.save(None, dbpf_write.package_bytes(lot["resources"]), parts, what=lot["name"], place="lotcatalog", kind="lot")
    except dbpf_write.Refused as e:
        return back(str(e))
    except BaseException:   # (anything unexpected: nothing stays in half done)
        back("")
        raise
    return {"ok": True, "lot": rec["file"], "sims": [f for f, _ in put], "name": lot["name"]}


def lots_family_undo(h, sc, body):
    """Undo a family and their home: the lot out of the lot bin and each Sim out of SavedSims (never deleted)."""
    import sims2pack
    from studio import dbpf_write
    lot, sims = body.get("lot"), body.get("sims")
    if not isinstance(lot, str) or not isinstance(sims, list) or len(sims) > FAMILY_MOST or not all(isinstance(f, str) and sims2pack.plain_name(f) for f in sims):
        raise Bad("bad request")
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    left = []
    for f, place in [(lot, "lotcatalog")] + [(f, "savedsims") for f in sims]:
        try:
            made.undo(f, place)
        except dbpf_write.Refused as e:
            left.append(str(e))
    return {"error": " ".join(dict.fromkeys(left))} if left else {"ok": True}


LOT_PACK_FILE = "lotSegmentForUpload.sims"   # (the name the game itself gives a lot in a Sims2Pack, research r10 §3)


def lots_sims2pack(h, sc, body):
    """(Phase 6 extra) The lot as a Sims2Pack for another player to install: the same package Put in the lot bin
    writes, packed as the game packs a lot (one file, LOT_PACK_FILE, type Lot; a made lot has no household or Sims),
    in the game's own layout (sims2pack.write, r10 §4). Made in the outgoing folder for the page to save, as shared
    files are; nothing goes in the game. Switched off with Put in the lot bin, since another player's game would take
    what this one hasn't been seen to."""
    import sims2pack
    from studio import dbpf_write
    room = _lot_ask(body)[5]
    held = _lot_held(room)
    if held:
        return {"error": "Couldn't make the Sims2Pack: %s go to other players only after they've been tested in the game."
                         % held}
    got = _lot_build(h, sc, body, "make the Sims2Pack", for_game=True)
    if isinstance(got, dict):
        return got
    lot = got[0]
    name = (re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "", lot["name"]).strip(" .")[:80] or "My lot") + ".Sims2Pack"
    out_dir, _ = _share_dirs(sc)
    _tidy_outgoing(out_dir)
    token = secrets.token_hex(16)
    folder = os.path.join(out_dir, token)
    os.makedirs(folder)
    pack = sims2pack.Pack("Lot", [sims2pack.PackedFile(LOT_PACK_FILE, "Lot", dbpf_write.package_bytes(lot["resources"]))])
    try:
        sims2pack.write(os.path.join(folder, name), pack)
    except (ValueError, OSError) as e:
        shutil.rmtree(folder, ignore_errors=True)
        return {"error": "Couldn't make the Sims2Pack: %s." % e}
    return {"token": token, "name": name, "size": os.path.getsize(os.path.join(folder, name))}


# (Phase 6 extra) What the tracker made, as the game's own Sims2Pack for a friend without the tracker. The type text
# for each file is the packager's own (research r10 §3, r13 §1): "sim" for a saved Sim (exact, real files), "Object",
# "WallPattern" and "FloorPattern" (exact, a real pack); the Sim part names (Hairtone, Top, Bottom, Fullbody,
# Eyecolor, Skintone, FullFaceMakeup) are the game's table's, not yet seen in a real pack. The Clean Installer sorts
# by what's in each file (r12), so the text is a label.
MADE_PACK_TYPES = {"furniture": "Object", "table": "Object", "decor": "Object", "eyes": "Eyecolor", "skin": "Skintone",
                   "makeup": "FullFaceMakeup", "hairstyle": "Hairtone", "accessories": "Accesory"}   # ("Accesory": the game's own spelling, r13)
RECOLOUR_PACK_TYPES = {"hair": "Hairtone", "top": "Top", "bottom": "Bottom", "outfit": "Fullbody"}
MADE_PACK_MOST = 50


def _made_switched_on(rec):
    """Whether a made record's kind is switched on for the player's own game, so it may go to another player's in a
    Sims2Pack too (a friend's game takes it with no tracker to check or undo it). Saved Sims are always on; what they
    wear that's still off is never written into them."""
    kind = rec.get("kind")
    if rec.get("place") == "savedsims":
        return True
    if kind == "makeup" and str(rec.get("what") or "").startswith("the face details"):
        return DETAILS_IN_GAME and MAKEUP_IN_GAME
    return {"recolour": True, "furniture": FURNITURE_IN_GAME, "makeup": MAKEUP_IN_GAME, "eyes": EYES_IN_GAME,
            "skin": SKINS_IN_GAME, "hairstyle": HAIRSTYLES_IN_GAME, "covering": COVERINGS_IN_GAME,
            "table": MEASURED_IN_GAME, "decor": DECOR_IN_GAME, "accessories": ACCESSORIES_IN_GAME}.get(kind, False)


def _made_pack_type(rec, raw):
    """The packager's type text for one made file."""
    import dbpf
    from studio import coverings
    if rec.get("place") == "savedsims":
        return "sim"
    kind = rec.get("kind")
    if kind == "covering":
        try:
            p = dbpf.Package("", raw)
            props = next((coverings.entry_props(p.data(e)) for e in p.of_type(coverings.COVER)), None) or {}
        except (dbpf.Damaged, ValueError):
            props = {}
        return {"wall": "WallPattern", "floor": "FloorPattern"}.get(props.get("type"), "UnknownType")
    if kind == "recolour":
        m = re.match(r"the (?:shared )?(hair|top|bottom|outfit) recolour", str(rec.get("what") or ""))
        return RECOLOUR_PACK_TYPES[m.group(1)] if m else "UnknownType"
    return MADE_PACK_TYPES.get(kind, "UnknownType")


def made_sims2pack(h, sc, body):
    """(Phase 6 extra) Made items ("files": their names in Downloads' "Sims 2 Tracker made") and saved Sims ("sims":
    their names in SavedSims), as the tracker recorded and still has them, unchanged since, packed as one Sims2Pack
    (sims2pack.write) in the outgoing folder for the page to save, as shared files are. A tracker-made file one of them
    needs goes in too; other custom content from Downloads is only named (it's other people's to share). Nothing in
    the game changes."""
    import sims2pack
    from studio import cc_check, dbpf_write
    files, sims, hood = (body.get(k, d) for k, d in (("files", []), ("sims", []), ("hood", ""))) if isinstance(body, dict) else (None,) * 3
    names = lambda v: isinstance(v, list) and len(v) <= MADE_PACK_MOST and len(set(v)) == len(v) and all(
        isinstance(f, str) and sims2pack.plain_name(f) and f.lower().endswith(".package") for f in v)
    if not names(files) or not names(sims) or not files and not sims or len(files) + len(sims) > MADE_PACK_MOST or not isinstance(hood, str):
        raise Bad("bad request")
    doing = "make the Sims2Pack"
    try:
        _, _, made = _ingame_place(h, sc, hood)
        rows = made.manifest()["made"]
    except Bad as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    live = {}
    for r in rows:
        place = r.get("place", "downloads")
        if not r.get("undone") and r.get("state") == "saved" and (place == "savedsims" or place == "downloads" and r.get("kind") in MADE_KINDS):
            live[(place, r["file"])] = r
    want = [("downloads", f) for f in files] + [("savedsims", f) for f in sims]
    packed, needs, done = [], [], set()
    while want:
        key = want.pop(0)
        if key in done:
            continue
        done.add(key)
        rec = live.get(key)
        if rec is None:
            return {"error": "Couldn't %s: “%s” isn't one the tracker made and still has in the game." % (doing, key[1])}
        if not _made_switched_on(rec):
            return {"error": "Couldn't %s: “%s” is a kind still waiting for its test in the game, so it can't go to "
                             "another player's game yet." % (doing, key[1])}
        path = os.path.join(made.saved_sims if key[0] == "savedsims" else made.folder, key[1])
        try:
            with open(path, "rb") as f:
                raw = f.read(cc_check.MAX_PACKAGE + 1)
        except OSError as e:
            return {"error": "Couldn't %s: “%s” couldn't be read (%s)." % (doing, key[1], e.strerror or e)}
        if hashlib.sha256(raw).hexdigest() != rec["sha256"]:
            return {"error": "Couldn't %s: “%s” has changed since the tracker made it, so it isn't packed." % (doing, key[1])}
        what = re.sub(r"^the (?:shared )?", "", str(rec.get("what") or ""))
        packed.append(sims2pack.PackedFile(key[1], _made_pack_type(rec, raw), raw, display_name=what[:200]))
        for n in rec.get("needs_downloads") or ():
            where = str(n[3]) if isinstance(n, list) and len(n) == 4 else ""
            head, _, tail = where.replace("/", "\\").partition("\\")
            if head == dbpf_write.FOLDER and ("downloads", tail) in live:
                want.append(("downloads", tail))
            elif where and where not in needs:
                needs.append(where)
    sims_in = [p for p in packed if p.type == "sim"]
    kind = "Sim" if sims_in else packed[0].type if len({p.type for p in packed}) == 1 else "Object"
    title = (packed[0].display_name or packed[0].name[:-8]) if len(files) + len(sims) == 1 else "%d made items" % (len(files) + len(sims))
    name = (re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f“”]', "", title).strip(" .")[:80] or "Made items") + ".Sims2Pack"
    out_dir, _ = _share_dirs(sc)
    _tidy_outgoing(out_dir)
    token = secrets.token_hex(16)
    folder = os.path.join(out_dir, token)
    os.makedirs(folder)
    try:
        sims2pack.write(os.path.join(folder, name), sims2pack.Pack(kind, packed))
    except (ValueError, OSError) as e:
        shutil.rmtree(folder, ignore_errors=True)
        return {"error": "Couldn't %s: %s." % (doing, e)}
    return {"token": token, "name": name, "size": os.path.getsize(os.path.join(folder, name)), "files": [p.name for p in packed],
            "needs": needs[:40]}


def _lot_sizes(temps):
    """[{"kind", "width", "depth"}]: the templates the Lot maker can make a lot from, homes first, smallest first."""
    import dbpf
    from studio import lots
    sizes = []
    for k, w, d in sorted(temps, key=lambda x: (x[0] != "home", x[1] * x[2], x[1])):
        try:
            lots.plain_def(_lot_parts(temps[(k, w, d)]))
        except (lots.LotError, OSError, ValueError, dbpf.Damaged):
            continue
        sizes.append({"kind": k, "width": w, "depth": d})
    return sizes


# ---- (Phase 6 stage 7) From a real building: buildings near a place from OpenStreetMap (the public Overpass service,
# only when the player asks, or a map file they saved), and one of them proposed on the Lot maker's grid
# (studio/building.py) for the player to change. Nothing here reads or writes the game.
AREA_RADIUS = 80          # metres round the place
AREA_MOST = 200           # buildings listed, the nearest first


def _osm_cache(h):
    return os.path.join(_scenes(h).root, "osm")


def lots_area(h, body):
    """{"buildings": [{"id", "name", "kind", "levels", "height", "roof", "outline", "holes", "across"}], "left_out",
    "credit", "centre"} near the place the player gave, or from their map file; {"error"} otherwise."""
    from studio import building, osm_outline
    if not isinstance(body, dict) or not (isinstance(body.get("place"), str) ^ isinstance(body.get("file"), str)):
        raise Bad("bad request")
    centre = data = None
    if isinstance(body.get("file"), str):
        if len(body["file"]) > osm_outline.MAX_BYTES * 4 // 3 + 8:
            return {"error": "Couldn't read the map file: it's too big. Export a smaller area."}
        try:
            data = base64.b64decode(body["file"], validate=True)
        except ValueError:
            raise Bad("bad request") from None
    try:
        if data is None:
            centre = building.place_of(body["place"])
            if centre is None:
                return {"error": "Couldn't find that place: type its position as 52.2022, 0.1334, or paste a map link that has it."}
            data = osm_outline.fetch_area(centre[0], centre[1], AREA_RADIUS, cache_dir=_osm_cache(h))
        got = osm_outline.read_area(data, centre)
    except ValueError as e:
        return {"error": str(e) if str(e).startswith("Couldn't") else "Couldn't read the map: %s" % e}
    near = lambda b: min(math.hypot(x, y) for x, y in b["outline"])
    rows = []
    for b in sorted(got["buildings"], key=near)[:AREA_MOST]:
        xs, ys = [p[0] for p in b["outline"]], [p[1] for p in b["outline"]]
        rows.append({"id": b["id"], "name": b["name"] or "", "kind": b["kind"], "levels": b["levels"], "height": b["height"],
                     "roof": b["roof"] or "", "outline": [[round(x, 2), round(y, 2)] for x, y in b["outline"]],
                     "holes": [[[round(x, 2), round(y, 2)] for x, y in r] for r in b["holes"]],
                     "across": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1)]})
    return {"buildings": rows, "left_out": len(got["left_out"]), "credit": osm_outline.ATTRIBUTION,
            "centre": list(centre) if centre else None}


def _lot_sloping(temps):
    """size -> the template's sloping tiles on the Lot maker's plan (its tileFromLot), for building.proposal."""
    def ground(size):
        w, d = size["width"], size["depth"]
        try:
            return {(d - 1 - y, w - 1 - x) for x, y in _lot_uneven(_lot_parts(temps[(size["kind"], w, d)]), w, d)}
        except (KeyError, OSError, ValueError):
            return set()
    return ground


def lots_planread(h, sc, body):
    """The room labels on a floor plan picture (planread.read_picture; base64 in "picture"): {"rooms", "area", "text"},
    with "none" when Windows has no text reading here; {"error"} when it can't be read."""
    from studio import planread
    if not isinstance(body, dict) or not isinstance(body.get("picture"), str):
        raise Bad("bad request")
    if len(body["picture"]) > planread.MAX_BYTES * 4 // 3 + 8:
        return {"error": "Couldn't read the plan: that picture is too big."}
    try:
        data = base64.b64decode(body["picture"], validate=True)
    except ValueError:
        raise Bad("bad request") from None
    try:
        return planread.read_picture(data, os.path.join(_scenes(h).root, "planread"))
    except planread.Unread as e:
        return {"error": "Couldn't read the plan: %s." % e}


def _lot_scale_ok(body):
    """A request's "scale" (tiles a metre, r26: the page's Room size) is left out or one building.SCALES has."""
    from studio import building
    s = body.get("scale", 1.0)
    return type(s) in (int, float) and not isinstance(s, bool) and s in building.SCALES


def lots_scan(h, sc, body):
    """A phone's room scan (RoomPlan JSON, base64) proposed on the grid (roomscan.proposal): on the lot size the
    player has chosen ("size": [width, depth]), or the smallest that takes it; {"error"} otherwise."""
    from studio import roomscan
    size = body.get("size") if isinstance(body, dict) else None
    if (not isinstance(body, dict) or not isinstance(body.get("file"), str) or body.get("kind") not in ("home", "community")
            or size is not None and not (isinstance(size, list) and len(size) == 2 and all(type(v) is int for v in size))
            or not isinstance(body.get("hood", ""), str) or not _lot_scale_ok(body)):
        raise Bad("bad request")
    if len(body["file"]) > roomscan.MAX_BYTES * 4 // 3 + 8:
        return {"error": "Couldn't read the room scan: it's too big."}
    try:
        data = base64.b64decode(body["file"], validate=True)
    except ValueError:
        raise Bad("bad request") from None
    try:
        _, _, _, temps = _lot_place(h, sc, body.get("hood", ""))
    except Bad as e:
        return {"error": "Couldn't open the Lot maker: %s." % e}
    sizes = _lot_sizes(temps)
    if size:
        sizes = [s for s in sizes if s["kind"] == body["kind"] and [s["width"], s["depth"]] == size]
    try:
        return roomscan.proposal(roomscan.read(data), sizes, body["kind"], _lot_sloping(temps), chosen=bool(size), scale=body.get("scale", 1.0))
    except roomscan.Bad as e:
        return {"error": "Couldn't use the room scan: %s." % e}


def lots_building(h, sc, body):
    """One building proposed on the grid for the player's game's lot sizes (building.proposal); {"error"}."""
    from studio import building
    if (not isinstance(body, dict) or not isinstance(body.get("building"), dict) or body.get("kind") not in ("home", "community")
            or body.get("turn") is not None and type(body.get("turn")) is not int or not isinstance(body.get("hood", ""), str)
            or not _lot_scale_ok(body)):
        raise Bad("bad request")
    b = body["building"]
    for k, kinds in (("levels", (int, type(None))), ("height", (int, float, type(None))), ("roof", (str, type(None))), ("kind", (str, type(None)))):
        if type(b.get(k)) not in kinds:
            raise Bad("bad request")
    try:
        _, _, _, temps = _lot_place(h, sc, body.get("hood", ""))
    except Bad as e:
        return {"error": "Couldn't open the Lot maker: %s." % e}
    try:
        return building.proposal(b, _lot_sizes(temps), body["kind"], body.get("turn"), _lot_sloping(temps), scale=body.get("scale", 1.0))
    except building.Bad as e:
        return {"error": "Couldn't build it: %s." % e}


def lots_colours(h, sc, body):
    """{"matches": [[{"guid", "name", "colour"}]]}: for each colour the player picked in a photo of a room (sRGB), the
    game's walls or floors nearest it, by their textures' mean colour (worked out once for the 3D files' index)."""
    from studio import coverings, recolour
    cols = body.get("colours") if isinstance(body, dict) else None
    if (body.get("kind") not in ("wall", "floor") or not isinstance(cols, list) or not 1 <= len(cols) <= 6
            or not all(isinstance(c, list) and len(c) == 3 and all(type(v) is int and 0 <= v <= 255 for v in c) for c in cols)
            or not isinstance(body.get("hood", ""), str)):
        raise Bad("bad request")
    got = _make_ready(h, sc, body.get("hood", ""), "match the colours")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    src = _covering_source(planner, install)
    cache = _cache(planner).setdefault("cover_labs", {})
    with _lock:
        labs = cache.get(install)
    if labs is None:
        labs = {}
        for k, props in src.items().items():
            lab = coverings.colour_of(src, k)
            if lab is not None:
                labs[k] = (coverings.kind_of(props), str(props.get("name") or props.get("material")), lab)
        with _lock:
            cache[install] = labs
    mine = {k: v[2] for k, v in labs.items() if v[0] == body["kind"]}
    hexed = lambda lab: "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in recolour.rgb(lab))
    return {"matches": [[{"guid": k, "name": labs[k][1], "colour": hexed(labs[k][2])} for k in coverings.nearest(mine, c)] for c in cols]}


def lots_undo(h, sc, body):
    """Undo: the lot's file moved out of the lot bin into the tracker's data folder (never deleted). Lots already
    placed in a neighbourhood stay there."""
    from studio import dbpf_write
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        made.undo(body.get("file"), "lotcatalog")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True}


def handle_get(h, path, qs):
    """A GET under /studio/ or /api/studio/. h is server.Handler; returns its reply."""
    if path.startswith("/studio/mp/"):
        name = path[len("/studio/mp/"):]
        if name not in MP_FILES:
            return h._send(404, {"error": "not found"})
        data = mp_file(name)
        if data is None:   # (changed or missing since it was checked: never served)
            return h._send(404, {"error": "Couldn't load Studio's pose model: its files changed since they were checked. Build the test copy again."})
        return h._send(200, data, MP_FILES[name], {"Cache-Control": "private, max-age=604800"})
    if path.startswith("/studio/"):
        name = path[len("/studio/"):]
        if name not in FILES or not os.path.isfile(os.path.join(WEB, name)):   # (bench.js isn't in the test build)
            return h._send(404, {"error": "not found"})
        with open(os.path.join(WEB, name), "rb") as f:
            # (0.35) a worker takes its rules from its own script's reply, not the page's: the same "talk only to this
            # tracker" rule (connect-src 'self'), so MediaPipe's usage log can't reach Google from there either, plus
            # 'wasm-unsafe-eval' for the model's WebAssembly
            return h._send(200, f.read(), FILES[name], {"Content-Security-Policy": WORKER_POLICY} if name == "mpworker.js" else None)
    m = re.fullmatch(r"/api/studio/sim/([^/]{1,80})/([0-9a-fA-F]{1,16})[.]json", path)
    if m:
        return sim_at_age(h, m.group(1), m.group(2), qs)
    m = re.fullmatch(r"/api/studio/(uses|use|moves|move)/([^/]{1,80})/([0-9a-fA-F]{1,16})[.]json", path)
    if m:
        return sim_use(h, m.group(1), m.group(2), m.group(3), qs)
    m = re.fullmatch(r"/api/studio/kids/([0-9a-f]{8}|p[0-9a-f]{16})/([0-9a-f]{8}|p[0-9a-f]{16})[.]json", path)   # (0.68: p<id>, a photo Sim)
    if m:
        return kids_across(h, m.group(1), m.group(2), qs)
    if path == "/api/studio/kidpairs.json":   # (0.36: the interactions with children and toddlers, for the page's menus)
        # ("baby": held at BABY_PLACE from the carrier's own spot, so "shared" to the page)
        return h._send(200, {"pairs": [[k, lab, kind, "shared" if d == "baby" else d] for k, lab, kind, d, *_ in KID_PAIRS],
                             "pets": [[k, lab, pets, "shared" if d == "held" else d] for k, lab, pets, d, *_ in PET_PAIRS]})
    if path == "/api/studio/kidpair.json":
        return kid_pair_route(h, qs)
    if path == "/api/studio/pairprop.json":
        return pair_prop_route(h, qs)
    if path == "/api/studio/pair.json":
        return pair_across(h, qs)
    if path == "/api/studio/gamedancepair.json":   # (Plan A)
        return game_dance_pair_route(h, qs)
    try:
        if path == "/api/studio/info":
            sc = _scenes(h)
            return h._send(200, {"version": VERSION, "whats_new": WHATS_NEW, "usage": sc.usage(), "online": ONLINE_ON})
        if path == "/api/studio/space":   # (0.25) room in Downloads for a video or a big picture, the tracker's own check
            import savebackup
            try:
                mb = max(1, min(4000, int(qs.get("mb", ["100"])[0])))
            except ValueError:
                raise Bad("bad request") from None
            what = {"this video": "save this video", "this picture": "save this picture"}.get(qs.get("what", [""])[0], "save that")
            free = savebackup.free_space(discovery.windows_downloads())   # (where the browser saves)
            need = mb * 1_000_000 * 1.1 + savebackup.RESERVE
            if free is not None and free < need:
                gb = lambda n: f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{max(1, round(n / 1e6))} MB"
                return h._send(200, {"error": f"Couldn't {what}: the drive with your Downloads folder has {gb(free)} free and it needs about "
                                              f"{gb(mb * 1_000_000)}, with 1 GB kept free so The Sims 2 can save. Free up some space and try again."})
            return h._send(200, {"ok": True})
        if path == "/api/studio/scenes":
            return h._send(200, {"scenes": _scenes(h).list()})
        if path == "/api/studio/scene":
            return h._send(200, _scenes(h).get(qs.get("id", [""])[0]))
        if path == "/api/studio/autosave":
            return h._send(200, _scenes(h).last_autosave())
        if path == "/api/studio/picture":
            return h._send(200, _scenes(h).picture(qs.get("id", [""])[0]), "image/jpeg")
        if path == "/api/studio/poses":
            return h._send(200, _scenes(h).poses())
        if path == "/api/studio/lots/health.json":   # (Phase 6 extra: Lot check, this neighbourhood's lots)
            hood = h._hood(qs.get("hood", [""])[0])
            hood_dir = h.watcher.hood_path(hood) if hood else None
            if not hood_dir:
                return h._send(404, {"error": "no such neighbourhood"})
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "Couldn't check the lots: the game's 3D files aren't read yet. Try again in a moment."})
            return h._send(200, lot_health(planner, hood_dir))
        if path == "/api/studio/lots/history.json":   # (Phase 6 extra: Lot history, one lot across the backups)
            hood = h._hood(qs.get("hood", [""])[0])
            hood_dir = h.watcher.hood_path(hood) if hood else None
            if not hood_dir:
                return h._send(404, {"error": "no such neighbourhood"})
            try:
                lid = int(qs.get("id", [""])[0])
            except ValueError:
                raise Bad("bad request") from None
            return h._send(200, lot_history(h.watcher.data_dir, hood, hood_dir, lid))
        if path in ("/api/studio/lots.json", "/api/studio/lot.json"):   # (step 13b: a neighbourhood's lots, one lot's model)
            hood = h._hood(qs.get("hood", [""])[0])
            hood_dir = h.watcher.hood_path(hood) if hood else None
            if not hood_dir:
                return h._send(404, {"error": "no such neighbourhood"})
            if path == "/api/studio/lots.json":
                return h._send(200, {"lots": lot_list(hood_dir)})
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            try:
                lid = int(qs.get("id", [""])[0])
            except ValueError:
                raise Bad("bad request") from None
            where = qs.get("where", ["front"])[0]
            if where not in LOT_WHERE:
                raise Bad("bad request")
            at, level, gone = _lot_query(qs)
            src, downloads = qs.get("from", ["now"])[0], None
            if src != "now":   # (Phase 6 extra, Lot history: the lot as it was in a backup)
                try:
                    downloads = _hood_downloads(hood_dir)
                    hood_dir = lot_from_backup(h.watcher.data_dir, _scenes(h).root, hood, hood_dir, lid, src)
                except Bad as e:
                    return h._send(200, {"error": "Couldn't draw that lot as it was: %s." % e})
            try:
                got = lot_stage(planner, hood_dir, lid, where, objects=qs.get("things", [""])[0] == "1", at=at, level=level, gone=gone,
                                near=qs.get("near", [""])[0] == "1", lit=qs.get("lit", [""])[0] == "1", downloads=downloads)
            except Exception:  # noqa: BLE001 - one odd lot file shouldn't break the Studio
                got = None
            return h._send(200, got or {"error": "That lot's file has no model the Studio can draw yet (the game makes one when the lot is saved)."})
        if path == "/api/studio/lotthing.json":   # (13e: one thing on a lot, as a piece of the scene's own)
            hood = h._hood(qs.get("hood", [""])[0])
            hood_dir = h.watcher.hood_path(hood) if hood else None
            if not hood_dir:
                return h._send(404, {"error": "no such neighbourhood"})
            try:
                lid, n = int(qs.get("id", [""])[0]), int(qs.get("n", [""])[0])
                dz = float(qs.get("dz", ["0"])[0])
            except ValueError:
                raise Bad("bad request") from None
            if not (0 <= lid <= 99999 and 0 <= n < 100000 and math.isfinite(dz) and abs(dz) <= 100):
                raise Bad("bad request")
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            try:
                got = lot_thing(planner, hood_dir, lid, n, dz)
            except Exception:  # noqa: BLE001 - one odd lot file shouldn't break the Studio
                got = None
            return h._send(200, got or {"error": "It isn't on the lot any more (the lot may have been saved again in the game)."})
        if path == "/api/studio/wardrobe.json":   # (what an age and sex can wear: the game's and custom content)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            age, sex, kind = AGES.get(qs.get("age", [""])[0]), qs.get("sex", [""])[0], qs.get("kind", [""])[0]
            if age is None or sex not in ("f", "m") or kind not in ("outfit", "hair"):
                raise Bad("bad request")
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            downloads = discovery.downloads_of(game)
            with planner.__dict__.setdefault("_work", threading.Lock()):   # (that game folder's custom content, as sim_face reads it)
                planner.install.ready(downloads)
                items = wardrobe(planner, age, sex, kind, downloads)
            return h._send(200, {"items": items})
        if path == "/api/studio/photo/sliders.json":   # (Create-a-Sim's sliders the fit uses, by name)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"sliders": {}})
            names = planner.model.basis(3, "f")[0]
            got = {n: 1 for n in names if re.fullmatch(SLIDER, n) and n not in NOT_FITTED}
            got.update({n: 2 for n in TEMPLATES if n in names})   # (face templates: 0-1 mixes, which the dialog's slider list leaves out)
            return h._send(200, {"sliders": got})
        if path == "/api/studio/photosim/ingame":   # (0.73b: the photo Sims put into this neighbourhood's game)
            return h._send(200, photo_sims_in_game(h, _scenes(h), qs.get("hood", [""])[0]))
        if path == "/api/studio/online/find":   # (Phase 4b, 2c: what's been read from Mod The Sims for a kind, and the search)
            return h._send(200, online_find(h, qs))
        if path == "/api/studio/online/picture":   # (a kept cover picture)
            got = _finder(h).picture(qs.get("name", [""])[0])
            if not got:
                return h._send(404, {"error": "not found"})
            return h._send(200, got[0], got[1], {"Cache-Control": "private, max-age=604800"})
        if path == "/api/studio/online/try":   # (block B: the items being tried on, and their keys once read)
            return h._send(200, online_try(h, qs))
        if path == "/api/studio/online/model":   # (the matching model, only as checked)
            data = model_bytes(h)
            if data is None:
                return h._send(404, {"error": "The matching model isn't here yet."})
            return h._send(200, data, "application/octet-stream", {"Cache-Control": "private, max-age=604800"})
        if path == "/api/studio/recolours":   # (0.77: the recolours put into this neighbourhood's game)
            return h._send(200, recolours_in_game(h, _scenes(h), qs.get("hood", [""])[0]))
        if path == "/api/studio/make/items.json":   # (Make for the game, stage 1: what to start from)
            return h._send(200, make_items(h, _scenes(h), qs))
        if path == "/api/studio/tables.json":   # (Phase 6 stage 5: tables from their sizes)
            return h._send(200, tables_info(h, _scenes(h), qs))
        if path == "/api/studio/decor.json":    # (Phase 6 stage 6: decor from a photo)
            return h._send(200, decor_info(h, _scenes(h), qs))
        if path == "/api/studio/decor/model":   # (its photo-to-3D model's files, when they're here)
            if not decor_model_file(h, qs.get("file", [""])[0]):
                return h._send(404, {"error": "That part of the photo-to-3D model isn't here."})
            return None
        if path == "/api/studio/lots/things.json":   # (Phase 6 stage 4: doors, windows and things from the game's own lots)
            return h._send(200, lots_things(h, _scenes(h), qs))
        if path == "/api/studio/lots/start.json":   # (Phase 6: the Lot maker's ways to start and what's in the lot bin)
            return h._send(200, lots_start(h, _scenes(h), qs))
        if path == "/api/studio/make/view.json":   # (a stand-in Sim wearing it, or the piece)
            return h._send(200, make_view(h, _scenes(h), qs))
        if path == "/api/studio/gamesongs":   # (0.76: the game's stations and the songs put in them)
            return h._send(200, game_songs(h, _scenes(h), qs.get("hood", [""])[0]))
        if path == "/api/studio/share/file":   # (phase 4.3: a made shared file, saved by the browser)
            from urllib.parse import quote
            p, name = share_file(h, _scenes(h), qs.get("token", [""])[0])
            return _send_path(h, p, "application/octet-stream", {"Cache-Control": "no-store", "Content-Disposition": "attachment; filename*=UTF-8''" + quote(name)})
        if path == "/api/studio/share/made":   # (made items from shared files, waiting for Put in the game)
            from studio import sharing
            return h._send(200, {"items": sharing.shared_made(_scenes(h))})
        if path == "/api/studio/photosims":
            planner = h._get_planner()
            if PHOTO_GAME_MODEL and planner.status() == "ready":   # (0.64: older photo Sims moved to the game's face model, once)
                _scenes(h).migrate_photo_sims(planner)
            return h._send(200, _scenes(h).photo_sims())
        if path == "/api/studio/photo/face.json":   # (a saved photo Sim by id, or one being made, by its spec)
            import face3d
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            pid = qs.get("id", [""])[0]
            if pid:
                if PHOTO_GAME_MODEL:
                    _scenes(h).migrate_photo_sims(planner)
                spec = _scenes(h).photo_sim(pid)
            else:
                try:
                    spec = _photo_spec(json.loads(qs.get("spec", ["{}"])[0][:16000]))   # (Phase 4b: room for an extra shape)
                except (ValueError, RecursionError):
                    raise Bad("that photo Sim isn't what the Studio writes") from None
            if spec and _finder(h).trial and (spec.get("style") or spec.get("outfit")):   # (Phase 4b, 2c: one being tried on)
                tr = trial_for(h, planner, game)
                if tr and (spec.get("style") in tr["keys"] or spec.get("outfit") in tr["keys"]):
                    planner = tr["planner"]
            age = AGES.get(qs.get("age", ["Adult"])[0] or "Adult")
            stance = qs.get("stance", [""])[0]
            try:
                oseed = int(qs.get("oseed", ["0"])[0] or 0) % 2_000_000_000
            except ValueError:
                raise Bad("bad request") from None
            if age is None or stance not in [""] + face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS:
                raise Bad("bad request")
            try:
                wear, whair = _wear_args(qs)
                out = photo_face(planner, game, spec, qs.get("outfit", ["everyday"])[0], oseed, stance, age, whole=qs.get("view", [""])[0] != "face")
                own = [(None, spec.get("style"))] if spec.get("style") and not whair else []   # (0.48: their own hairstyle)
                if spec.get("outfit") and not wear and qs.get("outfit", ["everyday"])[0] in ("", "everyday") and qs.get("view", [""])[0] != "face":   # (0.50: their own everyday clothes; the dialog's face alone needs none)
                    own.append((spec["outfit"], None))
                for o, hk in own:   # (one not made for this age, or gone, leaves the game's)
                    try:
                        out = wear_on(planner, game, out, age, spec["sex"], stance, o, hk, tone=spec["tone"], skin_guid=spec.get("skin", ""), hshape=spec.get("hshape") if hk else None,
                                      shape=face3d.body_shape(PHOTO_BODIES.get(spec.get("body"), 0) if age in (None, 2, 3, 4) else 0))
                    except Bad:
                        pass
                    except Exception as e:  # noqa: BLE001 - an odd custom content file shouldn't stop the Sim being drawn
                        log.info("Studio: a photo Sim's %s couldn't be put on: %s", "clothes" if o else "hairstyle", e)
                if wear or whair:
                    try:
                        out = wear_on(planner, game, out, age, spec["sex"], stance, wear, whair, tone=spec["tone"], skin_guid=spec.get("skin", ""), shape=face3d.body_shape(PHOTO_BODIES.get(spec.get("body"), 0) if age in (None, 2, 3, 4) else 0))
                    except Bad as e:
                        return h._send(200, {"error": "Couldn't put that on them: %s. Try another." % e})
                    except Exception:  # noqa: BLE001 - an odd custom content file shouldn't break the Studio
                        return h._send(200, {"error": "Couldn't put that on them: its file couldn't be read. Try another."})
                return h._send(200, out)
            except ValueError as e:
                return h._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't draw that photo Sim: part of the game's face files couldn't be read."})
            except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
                return h._send(200, {"error": "Couldn't draw that photo Sim: part of the game's face files couldn't be read. Try again."})
        if path == "/api/studio/video":
            from studio import video
            try:
                ctype, data = video.read(os.path.join(_scenes(h).root, "videos"), qs.get("id", [""])[0])
            except video.VideoError as e:
                raise Bad(str(e)) from None
            return h._send(200, data, ctype, {"Cache-Control": "private, max-age=86400"})
        if path.startswith("/api/studio/mv/"):   # (0.75) music videos, kept so a whole song can be made in parts
            from studio import musicvideo
            mvs = musicvideo.MusicVideos(_scenes(h).root)
            q = lambda k: qs.get(k, [""])[0]   # noqa: E731
            try:
                if path == "/api/studio/mv/list":
                    return h._send(200, {"videos": mvs.list()})
                if path == "/api/studio/mv/project":
                    return h._send(200, mvs.get(q("id")))
                if path == "/api/studio/mv/video":
                    ctype, p = mvs.video(q("id"))
                    return _send_path(h, p, ctype, {"Cache-Control": "private, max-age=86400"})
                if path == "/api/studio/mv/part":
                    return h._send(200, mvs.part(q("id"), q("n"), q("who")), "application/json; charset=utf-8")
                if path == "/api/studio/mv/file":
                    name, p = mvs.file(q("id"))
                    from urllib.parse import quote
                    return _send_path(h, p, "video/mp4", {"Cache-Control": "no-store", "Content-Disposition": "attachment; filename*=UTF-8''" + quote(name)})
            except musicvideo.MusicVideoError as e:
                raise Bad(str(e)) from None
            return h._send(404, {"error": "not found"})
        if path.startswith("/api/studio/edit/"):   # (1.07) the video editor's videos
            from studio import videoedit
            eds = videoedit.Edits(_scenes(h).root)
            q = lambda k: qs.get(k, [""])[0]   # noqa: E731
            try:
                if path == "/api/studio/edit/list":
                    return h._send(200, {"videos": eds.list()})
                if path == "/api/studio/edit/project":
                    return h._send(200, eds.get(q("id")))
                if path == "/api/studio/edit/media":
                    ctype, p = eds.media_path(q("id"), q("m"))
                    return _send_range(h, p, ctype, {"Cache-Control": "private, max-age=86400"})
                if path == "/api/studio/edit/scene":
                    return h._send(200, eds.scene(q("id"), q("m")))
                if path == "/api/studio/edit/pictures":
                    return h._send(200, {"pictures": eds.kept_pictures()})
                if path == "/api/studio/edit/sim":   # (Phase 5, P10: the made videos a Sim is in, for their page)
                    return h._send(200, {"videos": eds.for_sim(q("hood"), q("guid"))})
                if path == "/api/studio/edit/file":
                    name, p = eds.file(q("id"))
                    from urllib.parse import quote
                    return _send_path(h, p, "video/mp4", {"Cache-Control": "no-store", "Content-Disposition": "attachment; filename*=UTF-8''" + quote(name)})
            except videoedit.EditError as e:
                raise Bad(str(e)) from None
            return h._send(404, {"error": "not found"})
        if path == "/api/studio/front":   # (0.74: whether the game's window is in front, so the page's drawing rests)
            import gamefocus
            import server
            return h._send(200, {"game": gamefocus.game_in_front(server.is_game_exe)})
        if path == "/api/studio/helper":   # (0.32: whether the capture helper is set up on this PC)
            from studio import helper
            return h._send(200, {"ready": bool(helper.find())})
        if path == "/api/studio/helper/status":
            from studio import helper
            try:
                return h._send(200, helper.status(qs.get("job", [""])[0]))
            except helper.HelperError as e:
                raise Bad(str(e)) from None
        if path == "/api/studio/mysounds":
            return h._send(200, _scenes(h).sounds())
        if path == "/api/studio/mysound":
            ctype, data = _scenes(h).own_sound(qs.get("id", [""])[0])
            return h._send(200, data, ctype, {"Cache-Control": "private, max-age=86400"})
        if path == "/api/studio/radiosong":   # (Phase 5, P9: a song put on the game's radio, as music in Scene or a video)
            ctype, p = radio_song(h, _scenes(h), qs.get("id", [""])[0])
            return _send_range(h, p, ctype, {"Cache-Control": "no-store"})
        if path == "/api/studio/sounds":
            sets = _sound_sets(h, fresh=True)
            return h._send(200, {"sets": [{k: v for k, v in x.items() if k not in ("clips", "path", "where")} for x in sets]})
        m = re.fullmatch(r"/api/studio/sounds/([a-z0-9_.-]{1,60})[.]json", path)
        if m:
            st = next((x for x in _sound_sets(h) if x["key"] == m.group(1)), None)
            return h._send(200, {"clips": st["clips"]} if st else {"error": "That set of sounds isn't in the game's files any more."})
        m = re.fullmatch(r"/api/studio/sound/([a-z0-9_.-]{1,60})/([0-9a-f]{8})[.]wav", path)
        if m:
            from studio import sound
            try:
                ctype, data = sound.game_sound(_sound_sets(h), m.group(1), m.group(2))
            except sound.SoundError as e:
                return h._send(200, {"error": "Couldn't play that sound: %s. Try again." % e})
            except (OSError, ValueError, struct.error, IndexError):
                return h._send(200, {"error": "Couldn't play that sound: the game's file couldn't be read. Try again."})
            return h._send(200, data, ctype, {"Cache-Control": "private, max-age=86400"})
        if path == "/api/studio/voices.json":   # (0.84: the game's voice lines for one speaker, by mood)
            return h._send(200, voice_lines(h, qs.get("code", [""])[0]))
        if path == "/api/studio/voicerun.wav":   # (0.84: a speaker talking for a while in one mood)
            from studio import sound, voices
            m = voices.SOURCE.fullmatch("voice:%s:%s:%s:%s" % tuple(qs.get(k, [""])[0] for k in ("code", "mood", "secs", "seed")))
            if not m:
                return h._send(200, {"error": "Couldn't play that voice: it isn't one the tracker knows. Try again."})
            try:
                sets = [x for x in _sound_sets(h) if x["group"] == "voice"]
                data = voices.run(sets, voices.index(sets, _scenes(h).root), m.group(1), m.group(2), int(m.group(3)), int(m.group(4)))
            except sound.SoundError as e:
                return h._send(200, {"error": "Couldn't play that voice: %s. Try again." % e})
            except (OSError, ValueError, struct.error, IndexError):
                return h._send(200, {"error": "Couldn't play that voice: the game's files couldn't be read. Try again."})
            return h._send(200, data, "audio/wav", {"Cache-Control": "private, max-age=86400"})
        if path == "/api/studio/sim/wear.json":   # (Phase 2, 2.4: a saved Sim's own everyday clothes and hair, the exams' answers)
            import face3d
            got = _sim_in(h, qs.get("hood", [""])[0], qs.get("guid", [""])[0])
            if not got:
                return h._send(404, {"error": "no such Sim"})
            f = face3d.character_file(got[1], got[2]["guid"]) if got[1] else None
            if not f:
                return h._send(200, {"error": "The game hasn't saved a 3D face for this Sim yet."})
            info = face3d.character_info(f)
            every = (info.get("outfits") or {}).get(1) or {}
            return h._send(200, {"outfit": every.get(4) or every.get(8) or "", "bottom": every.get(16) or "", "hair": every.get(1) or ""})
        if path == "/api/studio/kept":
            return h._send(200, _scenes(h).kept(qs.get("hood", [""])[0], qs.get("guid", [""])[0]))
        if path == "/api/studio/extras":
            return h._send(200, {"extras": extras(h._get_planner())})
        if path == "/api/studio/models":
            return h._send(200, {"models": object_models(h._get_planner(), qs.get("kind", [""])[0])})
        if path == "/api/studio/rooms":
            return h._send(200, room_materials(h._get_planner()) or {"error": "The game's 3D files aren't read yet."})
        if path == "/api/studio/room":
            got = room_stage(h._get_planner(), qs.get("floor", [""])[0], qs.get("wall", [""])[0])
            return h._send(200, got or {"error": "The tracker couldn't read that floor or wall from the game."})
        if path == "/api/studio/photo/hairs.json":   # (0.48: hairstyles' outlines, for the closest to a photo)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            age, sex = AGES.get(qs.get("age", ["Adult"])[0] or "Adult"), qs.get("sex", [""])[0]
            try:
                box = [float(x) for x in qs.get("box", [""])[0].split(",")]
                start, count = int(qs.get("from", ["0"])[0]), int(qs.get("n", ["40"])[0])
                turn = round(float(qs.get("turn", ["0"])[0] or 0), 3)   # (13 Dec 2026: for a photo taken from the side)
                mid = tuple(round(float(x), 4) for x in (qs.get("mid", [""])[0] or "0,0").split(","))   # (turned round the head's middle)
            except ValueError:
                raise Bad("bad request") from None
            if not (math.isfinite(turn) and abs(turn) <= 3.2) or len(mid) != 2 or not all(math.isfinite(x) and abs(x) < 1 for x in mid):
                raise Bad("bad request")
            if age is None or sex not in ("f", "m") or len(box) != 4 or not all(math.isfinite(b) and abs(b) < 10 for b in box) \
                    or box[1] - box[0] < 0.01 or box[3] - box[2] < 0.01 or not 0 <= start < 100000 or not 1 <= count <= 80:
                raise Bad("bad request")
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            head = qs.get("head", [""])[0]
            head = HAIR_HEAD if head not in ("0", "1") else head == "1"
            only = None
            if qs.get("trial", [""])[0] == "1":   # (Phase 4b, 2c: only the hairstyles being tried on)
                tr = trial_for(h, planner, game)
                if not tr:
                    return h._send(200, {"error": "Nothing is being tried on."})
                planner, only = tr["planner"], {k for k, v in tr["keys"].items() if v[0] == "hair"}
            return h._send(200, hair_outlines(planner, age, sex, box, start, count, discovery.downloads_of(game), head, turn, mid, only=only))
        if path == "/api/studio/photo/custom.json":   # (Phase 2: custom skins, colours and make-up photo Sims can wear)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            age, sex = AGES.get(qs.get("age", ["Adult"])[0] or "Adult"), qs.get("sex", [""])[0]
            if age is None or sex not in ("f", "m"):
                raise Bad("bad request")
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            with planner.__dict__.setdefault("_work", threading.Lock()):
                planner.install.ready(discovery.downloads_of(game))
                return h._send(200, photo_custom_items(planner, sex, age))
        if path == "/api/studio/photo/haircolours.json":   # (B: a chosen hairstyle in another colour, when a photo Sim is changed)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            age, sex, key = AGES.get(qs.get("age", ["Adult"])[0] or "Adult"), qs.get("sex", [""])[0], qs.get("key", [""])[0]
            if age is None or sex not in ("f", "m") or not re.fullmatch(r"[0-9a-fA-Fx:]{3,40}", key or ""):
                raise Bad("bad request")
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            with planner.__dict__.setdefault("_work", threading.Lock()):
                planner.install.ready(discovery.downloads_of(game))
                return h._send(200, {"items": hair_colours(planner, age, sex, key)})
        if path == "/api/studio/photo/outfits.json":   # (0.50: outfits' looks, for the closest to a photo)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            age, sex = AGES.get(qs.get("age", ["Adult"])[0] or "Adult"), qs.get("sex", [""])[0]
            try:
                start, count = int(qs.get("from", ["0"])[0]), int(qs.get("n", ["25"])[0])
            except ValueError:
                raise Bad("bad request") from None
            if age is None or sex not in ("f", "m") or not 0 <= start < 100000 or not 1 <= count <= 80:
                raise Bad("bad request")
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            only = None
            if qs.get("trial", [""])[0] == "1":   # (Phase 4b, 2c: only the outfits being tried on)
                tr = trial_for(h, planner, game)
                if not tr:
                    return h._send(200, {"error": "Nothing is being tried on."})
                planner, only = tr["planner"], {k for k, v in tr["keys"].items() if v[0] == "outfit"}
            return h._send(200, outfit_looks(planner, age, sex, start, count, discovery.downloads_of(game), only=only))
        if path == "/api/studio/petfaces.json":   # (0.94: a posed pet's expressions, by kind)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"kinds": {}})
            try:
                return h._send(200, {"kinds": pet_expressions(planner)})
            except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio: no expressions for now
                log.info("Studio: pets' expressions couldn't be read", exc_info=True)
                return h._send(200, {"kinds": {}})
        if path == "/api/studio/held.json":   # (0.46: things a Sim holds)
            planner, key = h._get_planner(), qs.get("item", [""])[0]
            if not key:
                return h._send(200, {"items": held_list(planner)})
            if key not in HELD_KEYS:
                return h._send(404, {"error": "not found"})
            try:
                got = held_stage(planner, key)
            except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
                got = None
            return h._send(200, got or {"error": "The tracker couldn't read that from the game."})
        if path == "/api/studio/ccfurniture.json":   # (0.44: furniture from Downloads with seat or bed spots)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"pieces": [], "error": "The game's 3D files aren't read yet."})
            return h._send(200, {"pieces": [{k: f[k] for k in ("id", "label", "use", "key")} for f in cc_furniture(planner)[0]]})
        if path == "/api/studio/ccobject.json":
            planner, cid = h._get_planner(), qs.get("id", [""])[0]
            if not re.fullmatch(r"cc[0-9a-f]{16}", cid):
                return h._send(400, {"error": "bad request"})
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            try:
                got = cc_object(planner, cid)
            except Exception:  # noqa: BLE001 - one odd custom piece shouldn't break the Studio
                got = {"error": "the tracker couldn't read it"}
            return h._send(200, got)
        m = re.fullmatch(r"/api/studio/object/([a-z]{1,30})[.]json", path)
        if m:
            planner, key, model = h._get_planner(), m.group(1), qs.get("model", [""])[0]
            if model not in {b for b, _ in object_models(planner, key)}:
                return h._send(404, {"error": "not found"})
            try:
                got = planner.object_stage(key, model)
            except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
                got = None
            return h._send(200, got or {"error": "The tracker couldn't read that piece from the game."})
    except Bad as e:
        return h._send(400, {"error": str(e)})
    return h._send(404, {"error": "not found"})


def handle_post(h, path, body):
    """A POST under /api/studio/, body already read as a JSON object."""
    try:
        sc = _scenes(h)
        if path == "/api/studio/scene":
            return h._send(200, sc.save(body.get("scene"), body.get("id") or None))
        if path == "/api/studio/scene/delete":
            return h._send(200, sc.delete(body.get("id")))
        if path == "/api/studio/scene/restore":
            return h._send(200, sc.restore(body.get("id")))
        if path == "/api/studio/picture":
            return h._send(200, sc.save_picture(body.get("data")))
        if path == "/api/studio/pose":
            return h._send(200, sc.save_pose(body.get("pose")))
        if path == "/api/studio/pose/delete":
            return h._send(200, sc.delete_pose(body.get("id")))
        if path == "/api/studio/mysound":
            return h._send(200, sc.save_sound(body.get("data"), body.get("name")))
        if path == "/api/studio/photosim":
            return h._send(200, sc.save_photo_sim(body.get("sim"), body.get("id")))
        if path == "/api/studio/photosim/delete":
            return h._send(200, sc.delete_photo_sim(body.get("id")))
        if path == "/api/studio/photosims/wearing":   # (Phase 5, P8: before Set aside, which photo Sims wear these files)
            return h._send(200, photo_sims_wearing(h, sc, body))
        if path == "/api/studio/photosim/ingame":   # (0.73b: into the game as a saved Sim, on the player's click)
            return h._send(200, photo_sim_into_game(h, sc, body))
        if path == "/api/studio/online/find":   # (Phase 4b, 2c: the player's click: read Mod The Sims' listing, politely)
            return h._send(200, online_start(h, body))
        if path == "/api/studio/online/try":   # (block B: the player's click: the closest few into the holding folder)
            return h._send(200, online_try_start(h, body))
        if path == "/api/studio/online/try/clear":   # (the try ended: its holding folder emptied)
            if body:
                raise Bad("bad request")
            return h._send(200, online_try_clear(h))
        if path == "/api/studio/decor/model/get":   # (the player's click: the photo-to-3D model from the tracker's GitHub)
            if body:
                raise Bad("bad request")
            return h._send(200, decor_model_get(h))
        if path == "/api/studio/online/model/get":   # (the player's click: the model from the tracker's GitHub release)
            if body:
                raise Bad("bad request")
            return h._send(200, model_get(h))
        if path == "/api/studio/online/stop":
            if body:
                raise Bad("bad request")
            return h._send(200, {"job": _finder(h).stop()})
        if path == "/api/studio/photosim/ingame/undo":
            return h._send(200, photo_sim_out_of_game(h, sc, body))
        if path == "/api/studio/photo/details/check":   # (Phase 4b, 2b: face details made and checked, not saved)
            return h._send(200, photo_details_check(h, sc, body))
        if path == "/api/studio/recolour/preview":   # (0.77: a hairstyle or clothes in a new colour, into the game)
            return h._send(200, recolour_preview(h, sc, body))
        if path == "/api/studio/recolour":
            return h._send(200, recolour_into_game(h, sc, body))
        if path == "/api/studio/recolour/undo":
            return h._send(200, recolour_out_of_game(h, sc, body))
        if path == "/api/studio/make/plan":   # (Make for the game, stage 1)
            return h._send(200, make_plan(h, sc, body))
        if path == "/api/studio/make/preview":
            return h._send(200, make_preview(h, sc, body))
        if path == "/api/studio/make":
            return h._send(200, make_into_game(h, sc, body))
        if path == "/api/studio/make/check":
            return h._send(200, make_check(h, sc, body))
        if path == "/api/studio/tables/check":   # (Phase 6 stage 5)
            return h._send(200, tables_check(h, sc, body))
        if path == "/api/studio/tables/put":
            return h._send(200, tables_put(h, sc, body))
        if path == "/api/studio/decor/shape":   # (Phase 6 stage 6)
            return h._send(200, decor_shape(h, sc, body))
        if path == "/api/studio/decor/check":
            return h._send(200, decor_check(h, sc, body))
        if path == "/api/studio/decor/put":
            return h._send(200, decor_put(h, sc, body))
        if path == "/api/studio/lots/preview":   # (Phase 6: the Lot maker)
            return h._send(200, lots_preview(h, sc, body))
        if path == "/api/studio/lots/view":   # (stage 3: the small 3D view)
            return h._send(200, lots_view(h, sc, body))
        if path == "/api/studio/lots/check":
            return h._send(200, lots_check(h, sc, body))
        if path == "/api/studio/lots/area":   # (stage 7: buildings near a place, from OpenStreetMap)
            return h._send(200, lots_area(h, body))
        if path == "/api/studio/lots/building":
            return h._send(200, lots_building(h, sc, body))
        if path == "/api/studio/made/sims2pack":   # (Phase 6 extra: made items and saved Sims for another player)
            return h._send(200, made_sims2pack(h, sc, body))
        if path == "/api/studio/lots/scan":   # (stage 7: a phone's room scan on the grid)
            return h._send(200, lots_scan(h, sc, body))
        if path == "/api/studio/lots/planread":   # (r26, r28: the room labels on a floor plan picture, for its scale)
            return h._send(200, lots_planread(h, sc, body))
        if path == "/api/studio/lots/colours":   # (stage 7: walls and floors like the ones in a photo of a room)
            return h._send(200, lots_colours(h, sc, body))
        if path == "/api/studio/lots/sims2pack":   # (Phase 6 extra: the lot for another player)
            return h._send(200, lots_sims2pack(h, sc, body))
        if path == "/api/studio/lots/keep":   # (Phase 6: the lot being made, kept as it's built)
            return h._send(200, _lot_plans(h).keep(body.get("lot"), body.get("id") or None))
        if path == "/api/studio/lots/plan":
            return h._send(200, _lot_plans(h).get(body.get("id")))
        if path == "/api/studio/lots/forget":
            return h._send(200, _lot_plans(h).forget(body.get("id")))
        if path == "/api/studio/lots/unforget":
            return h._send(200, _lot_plans(h).unforget(body.get("id")))
        if path == "/api/studio/lots/put":
            return h._send(200, lots_put(h, sc, body))
        if path == "/api/studio/lots/undo":
            return h._send(200, lots_undo(h, sc, body))
        if path == "/api/studio/lots/family":   # (Phase 6 extra: a family and their home, together)
            return h._send(200, lots_family(h, sc, body))
        if path == "/api/studio/lots/family/undo":
            return h._send(200, lots_family_undo(h, sc, body))
        if path == "/api/studio/share/plan":   # (phase 4.3, 4.4) sharing: what would go in, before anything is made
            return h._send(200, share_plan(h, sc, body))
        if path == "/api/studio/share/make":
            return h._send(200, share_make(h, sc, body))
        if path == "/api/studio/share/upload":   # (a friend's file, sent in pieces)
            return h._send(200, share_upload(h, sc, body))
        if path == "/api/studio/share/read":
            return h._send(200, share_read(h, sc, body))
        if path == "/api/studio/share/add":
            return h._send(200, share_add(h, sc, body))
        if path == "/api/studio/share/made/put":   # (a shared made item into the game: the player's click, game closed)
            return h._send(200, shared_into_game(h, sc, body))
        if path == "/api/studio/share/made/remove":
            from studio import share, sharing
            _share_asked(body, "id")
            try:
                sharing.mark_shared_made(sc, body.get("id"), remove=True)
            except share.ShareError as e:
                return h._send(200, {"error": "Couldn't remove it: %s." % e})
            return h._send(200, {"ok": True})
        if path == "/api/studio/gamesong/piece":   # (0.76: a song into the game, sent in pieces, on the player's click)
            return h._send(200, game_song_piece(sc, body))
        if path == "/api/studio/gamesong":
            return h._send(200, game_song_in(h, sc, body))
        if path == "/api/studio/gamesong/undo":
            return h._send(200, game_song_out(h, sc, body))
        if path == "/api/studio/photo/fit":
            rows, deltas = body.get("rows"), body.get("d")
            if body.get("sex") not in ("f", "m") or not isinstance(rows, list) or not isinstance(deltas, list) or not 10 <= len(rows) == len(deltas) <= 600:
                raise Bad("those face points aren't what the Studio sends")
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            ws = body.get("w")   # (0.67, B1: how much each point counts, 0..1; a smiling mouth counts for less)
            if ws is not None and not (isinstance(ws, list) and len(ws) == len(rows)):
                raise Bad("those face points aren't what the Studio sends")
            ws = [_num(x, 0, 1) for x in ws] if ws is not None else None
            rep = {}
            if PHOTO_GAME_MODEL:
                aim = body.get("aim")   # (0.67a: the learned mapping's guess, each slider held towards it; measuring for now)
                if aim is not None and not (isinstance(aim, dict) and len(aim) <= 200 and all(isinstance(k, str) and re.fullmatch(SLIDER, k) for k in aim)):
                    raise Bad("those face points aren't what the Studio sends")
                aim = {k: _num(v, -SLIDER_LIMIT, SLIDER_LIMIT) for k, v in aim.items()} if aim else None
                fit = photo_fit(planner, body["sex"], rows, deltas, _num(body.get("wz", 0.3), 0, 1), _num(body.get("strength", 1), 0, 2),
                                _num(body.get("limit", 1), 0.5, SLIDER_LIMIT), _num(body.get("templates", 0), 0, 100), weights=ws, report=rep,
                                aim=aim, aim_hold=_num(body.get("aimHold", 1), 0, 1000), age=PHOTO_AGES.get(body.get("age") or "Adult", 3))
            else:
                fit = photo_fit_tracker(planner, body["sex"], rows, deltas, _num(body.get("wz", 0.3), 0, 1), _num(body.get("strength", 1), 0, 2),
                                        _num(body.get("limit", 1), 0.5, SLIDER_LIMIT), _num(body.get("templates", 0), 0, 100))
            return h._send(200, {"fit": fit, **rep,
                                 "v": PHOTO_SPEC if PHOTO_GAME_MODEL else 1})   # (which model the fit is in, kept with the photo Sim)
        if path == "/api/studio/photo/extra":   # (Phase 4b, 2b: the extra shape beyond the sliders, one round)
            rows, deltas, xs = body.get("rows"), body.get("d"), body.get("xs")
            if body.get("sex") not in ("f", "m") or not isinstance(rows, list) or not isinstance(deltas, list) or not 10 <= len(rows) == len(deltas) <= EXTRA_PLACES:
                raise Bad("those face points aren't what the Studio sends")
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            xs = extra_list(xs) if xs else None
            return h._send(200, {"xs": photo_extra(planner, body["sex"], 3, rows, deltas, xs, _num(body.get("gain", 1), 0, 4), _num(body.get("wz", 0.3), 0, 1),
                                                   _num(body.get("spread", 0.025), 0.005, 0.1))})
        if path == "/api/studio/photo/hairshape":   # (0.67, D3: a hairstyle made to the photo's hair)
            age, sex, key, box = AGES.get(body.get("age") or "Adult"), body.get("sex"), body.get("key"), body.get("box")
            try:
                photo, known = base64.b64decode(str(body.get("hair", "")), validate=True), base64.b64decode(str(body.get("known", "")), validate=True)
            except ValueError:
                raise Bad("bad request") from None
            if age is None or sex not in ("f", "m") or not isinstance(key, str) or not re.fullmatch(WEAR_KEY, key) or not isinstance(box, list) \
                    or len(box) != 4 or not all(type(b) in (int, float) and math.isfinite(b) and abs(b) < 10 for b in box) \
                    or box[1] - box[0] < 0.01 or box[3] - box[2] < 0.01 or len(photo) != HAIR_GRID * HAIR_GRID // 8 or len(known) != len(photo):
                raise Bad("bad request")
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            game = _game_of(h, body.get("hood", ""))
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            truth = body.get("truth") if isinstance(body.get("truth"), str) and re.fullmatch(WEAR_KEY, body.get("truth")) else None   # (the bench's exam)
            more = {}
            if os.environ.get("S2T_STUDIO_BENCH") == "1" and isinstance(body.get("range"), list) and len(body["range"]) == 2:   # (measuring only, on a scratch tracker)
                more = {"rng": (_num(body["range"][0], 0.3, 1), _num(body["range"][1], 1, 3)), "k": int(_num(body.get("k", HAIR_SHAPE_K), 1, 8))}
            try:
                got = hair_shape_fit(planner, age, sex, key, box, photo, known, discovery.downloads_of(game), truth, **more)
            except Bad:
                raise
            except Exception as e:  # noqa: BLE001 - one odd custom hairstyle: a clear message, not a broken page
                log.warning("Studio: hairstyle %s couldn't be made to the photo: %s", key, e)
                return h._send(200, {"error": "Couldn't make the hairstyle to the photo: that hairstyle's files couldn't be read. Try again."})
            return h._send(200, got)
        if path == "/api/studio/video/fetch":   # (only on the player's button press: a direct link to a video file)
            from studio import video
            try:
                return h._send(200, video.fetch(body.get("url"), os.path.join(sc.root, "videos")))
            except video.VideoError as e:
                raise Bad(str(e)) from None
        if path == "/api/studio/helper/cancel":
            from studio import helper
            try:
                return h._send(200, helper.cancel(body.get("job")))
            except helper.HelperError as e:
                raise Bad(str(e)) from None
        if path in ("/api/studio/video/part", "/api/studio/helper/start"):   # (0.32: a video for the capture helper, then its run)
            from studio import helper, video
            try:
                return h._send(200, (helper.upload_part if path.endswith("part") else helper.start)(os.path.join(sc.root, "videos"), body))
            except (helper.HelperError, video.VideoError) as e:
                raise Bad(str(e)) from None
        if path.startswith("/api/studio/mv/"):   # (0.75) music videos
            from studio import musicvideo
            mvs = musicvideo.MusicVideos(sc.root)
            try:
                if path == "/api/studio/mv/save":
                    mid = body.get("id")
                    return h._send(200, mvs.save(mid if mid else None, body.get("project"), body.get("video"), os.path.join(sc.root, "videos")))
                if path == "/api/studio/mv/part":
                    return h._send(200, mvs.save_part(body.get("id"), body.get("n"), body.get("who"), body.get("data")))
                if path == "/api/studio/mv/out":
                    return h._send(200, mvs.out(body.get("id"), body))
                if path == "/api/studio/mv/drop":
                    return h._send(200, mvs.drop_parts(body.get("id")))
                if path == "/api/studio/mv/delete":
                    return h._send(200, mvs.delete(body.get("id")))
            except musicvideo.MusicVideoError as e:
                raise Bad(str(e)) from None
            except Exception as e:  # noqa: BLE001 - a full disk or a file in use: said plainly
                if not isinstance(e, OSError):
                    raise
                raise Bad("the tracker couldn't write it (" + (e.strerror or "the disk said no").lower() + ")") from None
            return h._send(404, {"error": "not found"})
        if path.startswith("/api/studio/edit/"):   # (1.07) the video editor's videos
            from studio import videoedit
            eds = videoedit.Edits(sc.root)
            vid = body.get("id")
            try:
                if path == "/api/studio/edit/save":
                    return h._send(200, eds.save(vid if vid else None, body.get("project")))
                if path == "/api/studio/edit/media":
                    return h._send(200, eds.media_out(vid, body))
                if path == "/api/studio/edit/scene":
                    return h._send(200, eds.save_scene(vid, body.get("m"), body.get("scene")))
                if path == "/api/studio/edit/picture":
                    return h._send(200, eds.add_picture(vid, body.get("data"), body.get("kept")))
                if path == "/api/studio/edit/mv":
                    return h._send(200, eds.add_music_video(vid, body.get("mv")))
                if path == "/api/studio/edit/out":
                    return h._send(200, eds.out(vid, body))
                if path == "/api/studio/edit/delete":
                    return h._send(200, eds.delete(vid))
                if path == "/api/studio/edit/restore":
                    return h._send(200, eds.restore(vid))
                if path == "/api/studio/edit/offpage":   # (Phase 5, P10: off one Sim's page, with Undo)
                    return h._send(200, eds.off_page(vid, body.get("hood"), body.get("guid")))
                if path == "/api/studio/edit/onpage":
                    return h._send(200, eds.on_page(body.get("was")))
            except videoedit.EditError as e:
                raise Bad(str(e)) from None
            except OSError as e:   # (a full disk or a file in use: said plainly)
                raise Bad("the tracker couldn't write it (" + (e.strerror or "the disk said no").lower() + ")") from None
            return h._send(404, {"error": "not found"})
        if path == "/api/studio/keep":
            return h._send(200, sc.keep(body.get("data"), body.get("guids"), body.get("hood"), body.get("scene")))
        if path == "/api/studio/clear":
            return h._send(200, sc.clear(body.get("what"), body.get("keep") or []))
        if path == "/api/studio/kept/delete":
            return h._send(200, sc.unkeep(body.get("id"), body.get("guid"), body["hood"] if isinstance(body.get("hood"), str) else None))
        if path == "/api/studio/kept/restore":
            return h._send(200, sc.rekeep(body.get("was")))
        if path == "/api/studio/bench":   # (0.57) the golden run's results: only on a scratch tracker started with S2T_STUDIO_BENCH=1
            if os.environ.get("S2T_STUDIO_BENCH") != "1":
                return h._send(404, {"error": "not found"})
            if body.get("truth"):   # (0.67a: the ground-truth test, a fit of a drawn game Sim against their stored face)
                hood, guid, sex, fit, made = body.get("hood"), body.get("guid"), body.get("sex"), body.get("fit"), body.get("made")
                if sex not in ("f", "m") or not isinstance(fit, dict):
                    raise Bad("bad request")
                mv = body.get("moves") if isinstance(body.get("moves"), dict) else None
                if isinstance(made, dict):   # (a face made from known sliders)
                    return h._send(200, bench_truth(h._get_planner(), None, sex, {k: _num(v, -2, 2) for k, v in fit.items()}, mv,
                                                    {k: _num(v, -1.5, 1.5) for k, v in made.items() if isinstance(k, str)}) or {"error": "no face"})
                if not isinstance(guid, str) or not re.fullmatch(r"[0-9a-f]{8}", guid):
                    raise Bad("bad request")
                import face3d
                hood_dir = h.watcher.hood_path(h._hood(hood)) if h._hood(hood) else None
                f = face3d.character_file(hood_dir, guid) if hood_dir else None
                planner = h._get_planner()
                ages = PHOTO_AGES.get(body.get("age") or "Adult", 3), PHOTO_AGES.get(body.get("fitAge") or body.get("age") or "Adult", 3)   # (0.67, B11)
                return h._send(200, (bench_truth(planner, f, sex, {k: _num(v, -2, 2) for k, v in fit.items()}, mv, age=ages[0], fit_age=ages[1]) if f else None)
                               or {"error": "no stored face"})
            return h._send(200, sc.save_bench(body.get("name"), body.get("data")))
        if path == "/api/studio/autosave":
            if body.get("clear") is True:
                return h._send(200, sc.clear_autosave())
            return h._send(200, sc.autosave(body.get("scene")))
    except Bad as e:
        return h._send(400, {"error": str(e)})
    return h._send(404, {"error": "not found"})


# Every route Studio serves (a test checks each handler's path is listed; one example for each pattern), so the
# cross-site and hostile-request checks cover them all
GET_ROUTES = ["/api/studio/info", "/api/studio/scenes", "/api/studio/scene", "/api/studio/autosave", "/api/studio/picture", "/api/studio/extras", "/api/studio/poses", "/api/studio/kept", "/api/studio/mysounds", "/api/studio/mysound", "/api/studio/sounds", "/api/studio/video", "/api/studio/helper", "/api/studio/helper/status", "/api/studio/front", "/api/studio/photosims", "/api/studio/photosim/ingame", "/api/studio/online/find", "/api/studio/online/picture", "/api/studio/online/model", "/api/studio/online/try", "/api/studio/gamesongs", "/api/studio/radiosong", "/api/studio/recolours", "/api/studio/make/items.json", "/api/studio/make/view.json", "/api/studio/lots/start.json", "/api/studio/lots/health.json", "/api/studio/lots/history.json", "/api/studio/lots/things.json", "/api/studio/tables.json", "/api/studio/decor.json", "/api/studio/decor/model", "/api/studio/photo/face.json", "/api/studio/photo/sliders.json", "/api/studio/wardrobe.json", "/api/studio/lots.json", "/api/studio/lot.json", "/api/studio/lotthing.json",
              "/api/studio/sim/1~N001/00000001.json", "/api/studio/uses/1~N001/00000001.json", "/api/studio/use/1~N001/00000001.json", "/api/studio/moves/1~N001/00000001.json",
              "/api/studio/move/1~N001/00000001.json", "/api/studio/kids/00000001/00000002.json", "/api/studio/pair.json", "/api/studio/gamedancepair.json", "/api/studio/kidpairs.json", "/api/studio/kidpair.json", "/api/studio/pairprop.json", "/api/studio/sounds/voices1.json", "/api/studio/voices.json", "/api/studio/voicerun.wav",
              "/api/studio/sound/voices1/00000001.wav", "/api/studio/models", "/api/studio/rooms", "/api/studio/room", "/api/studio/object/sofa.json", "/api/studio/space", "/api/studio/ccfurniture.json", "/api/studio/ccobject.json", "/api/studio/held.json", "/api/studio/petfaces.json", "/api/studio/photo/hairs.json", "/api/studio/photo/custom.json", "/api/studio/sim/wear.json", "/api/studio/photo/haircolours.json", "/api/studio/photo/outfits.json",
              "/api/studio/mv/list", "/api/studio/mv/project", "/api/studio/mv/video", "/api/studio/mv/part", "/api/studio/mv/file",
              "/api/studio/edit/list", "/api/studio/edit/project", "/api/studio/edit/media", "/api/studio/edit/scene", "/api/studio/edit/pictures", "/api/studio/edit/file", "/api/studio/edit/sim",
              "/api/studio/share/file", "/api/studio/share/made"]
POST_ROUTES = ["/api/studio/photosims/wearing", "/api/studio/clear", "/api/studio/scene", "/api/studio/scene/delete", "/api/studio/scene/restore", "/api/studio/autosave", "/api/studio/picture", "/api/studio/pose", "/api/studio/pose/delete", "/api/studio/keep", "/api/studio/kept/delete", "/api/studio/kept/restore", "/api/studio/mysound", "/api/studio/video/fetch", "/api/studio/video/part", "/api/studio/helper/start", "/api/studio/helper/cancel", "/api/studio/photosim", "/api/studio/photosim/delete", "/api/studio/photosim/ingame", "/api/studio/photosim/ingame/undo", "/api/studio/online/find", "/api/studio/online/stop", "/api/studio/online/model/get", "/api/studio/decor/model/get", "/api/studio/online/try", "/api/studio/online/try/clear", "/api/studio/photo/details/check", "/api/studio/gamesong/piece", "/api/studio/gamesong", "/api/studio/gamesong/undo", "/api/studio/recolour/preview", "/api/studio/recolour", "/api/studio/recolour/undo", "/api/studio/make/plan", "/api/studio/make/preview", "/api/studio/make", "/api/studio/make/check", "/api/studio/tables/check", "/api/studio/tables/put", "/api/studio/decor/shape", "/api/studio/decor/check", "/api/studio/decor/put", "/api/studio/lots/preview", "/api/studio/lots/view", "/api/studio/lots/check", "/api/studio/lots/keep", "/api/studio/lots/sims2pack", "/api/studio/lots/area", "/api/studio/lots/building", "/api/studio/lots/colours", "/api/studio/lots/scan", "/api/studio/lots/planread", "/api/studio/made/sims2pack", "/api/studio/lots/plan", "/api/studio/lots/forget", "/api/studio/lots/unforget", "/api/studio/lots/put", "/api/studio/lots/undo", "/api/studio/lots/family", "/api/studio/lots/family/undo", "/api/studio/photo/fit", "/api/studio/photo/extra", "/api/studio/photo/hairshape", "/api/studio/bench",
               "/api/studio/mv/save", "/api/studio/mv/part", "/api/studio/mv/out", "/api/studio/mv/drop", "/api/studio/mv/delete",
               "/api/studio/edit/save", "/api/studio/edit/media", "/api/studio/edit/scene", "/api/studio/edit/picture", "/api/studio/edit/mv", "/api/studio/edit/out", "/api/studio/edit/delete", "/api/studio/edit/restore", "/api/studio/edit/offpage", "/api/studio/edit/onpage",
               "/api/studio/share/plan", "/api/studio/share/make", "/api/studio/share/upload", "/api/studio/share/read", "/api/studio/share/add",
               "/api/studio/share/made/put", "/api/studio/share/made/remove"]
