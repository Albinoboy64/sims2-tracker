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
import pagefiles
import safefile
import upkeep
from winwords import why

VERSION = "1.07"
HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
# The page files the Studio serves, and their types. Anything else under /studio/ is "not found".
FILES = {"shell.js": "text/javascript; charset=utf-8", "scene.js": "text/javascript; charset=utf-8",
         "s3math.js": "text/javascript; charset=utf-8", "s3view.js": "text/javascript; charset=utf-8", "studio.css": "text/css; charset=utf-8",
         "bench.js": "text/javascript; charset=utf-8", "mpworker.js": "text/javascript; charset=utf-8", "ortworker.js": "text/javascript; charset=utf-8", "musicvideo.js": "text/javascript; charset=utf-8",
         "gamedance.js": "text/javascript; charset=utf-8", "dances.js": "text/javascript; charset=utf-8", "mp4write.js": "text/javascript; charset=utf-8", "videoedit.js": "text/javascript; charset=utf-8", "videomake.js": "text/javascript; charset=utf-8",
         "maker.js": "text/javascript; charset=utf-8", "leaving.js": "text/javascript; charset=utf-8", "bigsend.js": "text/javascript; charset=utf-8", "makermoving.js": "text/javascript; charset=utf-8", "makersizes.js": "text/javascript; charset=utf-8", "makershapes.js": "text/javascript; charset=utf-8", "videoconvert.js": "text/javascript; charset=utf-8", "lotmaker.js": "text/javascript; charset=utf-8", "lotkeep.js": "text/javascript; charset=utf-8", "colourpick.js": "text/javascript; charset=utf-8", "sliders.js": "text/javascript; charset=utf-8",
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
bunk crib cot sleigh four poster platform
activity adult airplane airvent algae alley aluminum anchor apartment apple aquarium arch architecture armoire articulated aspiration awning baby balcony ball ballet balloon balustrade banana banner bar
barbeque barrel barstool baseball basket basketball bass bay beach beans bee beveled birch bird birthday blender blinds block blocks blueprint bonsai boot booth bottle bouquet bowl brass brasserie broken
brush bucket bug buffet building bulb bumper bus buzzer cactus cafeteria cage cake camera camp candle candy car card cardboard career cart carving case cash cashregister castle cat catfish catwalk cell
cemetery centerpiece central asian century chandelier cheese chess child chimney china circular cliff clock closet clothes clothing coat coaster cocktail coin collectible column commercial compactor
connecting console cook cooking corn corner cornice corpse cow crab crabapple craft crafting crash crate creature crop cross crystal cube cubicle cup cupcake curtain curtains curve cypress daisy dance dead
debris deck desktop detail diagonal digital dirt dish dishwasher display diving dj doghouse dog doll dollhouse dorm dormer douglas fir drafting drawer drawers drawing dress dresses drift drinking driveway
droopy drum duck dumpster east easel electronic elephant elevator ember empire empty end erotica espresso euro evil executive exercise exhibit extension eye fabrication face factory fake fall family fan far
faucet female ficus field file filing fish fishing flamingo flare flat flip foil folk food foosball foot football forest fossil fountain freezer frosted fruit full futuristic game garage garbage garden garland
giant glasses globe good grand grass gravestone griddle group guitar gym gypsy hammock hammered hand handmade hardwood haunted headstone helmet hibiscus highchair holiday hologram home hood horse hotdog house
hung hutch hydrant ice industrial inlay iris island ivy jar japanese jet juice juicer karaoke kart kayak kitchen kite lace landscape lantern large lattice laundry lava leaf leash lectern lemon lemonade lily
litter llama lockers log lollipop loveseat machine magazine mahjong maker male man mannequin mansion marker mask massage mat medicine medium mega memorial menu metro micro microphone microscope microwave mid
mini minimalist mission mobile modular mountain movie multi murphybed music napkin natural nectar neighborhood neon newspaper night nightstand obelisk octagonal open orchid organ oriental ornate oval oyster
pagoda palace pansy pantry paper park particle partition paw payphone pedestal pendant perfume pergola pet photo photobooth piano picket picnic pie pier pile pillar pillow pin pinata pine pinball pirate pit
pizza place plate play playground plumbob podium poker pole pond pop poppy portrait post postcard poster potbelly power produce projector prop protest pub puddle pulpit pumpkin punching pyramid quilt rack
radial radio rail railings railroad rainbow ramp recliner record rectangle refrigerator reggae register residential restaurant retail reward ribbon rink robot rock rocket rocking rocks roller romantic roof room
rope rosebush ruin runner rustic safe salon satellite sauna scarecrow school science sconce scoreboard screens sculpture seahorse seaside secret security self servo sewing shade shed shells shelving shinto ship
shipwreck shiny shoji shop shovel shrine shrub sign signs simoleon simple singles sinks skate skateboard skeleton skin sky skylight slab slant slice slide snowman soap soccer sofas solar spa speaker spice spike
spiral sponge spoon spooky spray sprinkler stage stained stainless stall stand statue steam stepping stereo stool storage store story straight street striped studio stump stylish succulent sun sunflower super
surgery swan sweeping swing sword synth tablet taxidermy tea teen telescope temple tent texture theatre thin threshold ticket tie tire toaster tomato tomb tombstone topiary tori totem towel tower toys track
train training transom trashcan treadmill treasure trellis tribal trophies tropical trough trout truck trunk turkish turntable tv twin umbrella upper upright urn utensil vanity vase vehicle vending vent vertical
video view violin virtual volcano voodoo wagon walkway wardrobe warehouse washer washing watch waterfall weapons weathervane weight west wheel wide wild willow wind windmill winter wishing witch workbench
workout workstation wreath writing wrought yard yoga zen zoo
and at big by closed counter destroyed edge employee flash flipped frame half head in inside intl lod level lower medium mirror multiple no old only on opened outer overgrown overlay pet pets pots pushed ashlar
regular repeat rotating seven seat side snack station stones tall three to top tray two umbrellas used variation wedge white with without witch wooden bougainvillea hydrangea oleander prickly pear saltandpepper
goth centre century clerestory richardsonian composite patina citron citronette pas ultramarine kiosk pilot suspended mullion pediment diag swx texinfo ep second front cluster clump souvenir hobbies set serve print bill prep supplies restorable daisies grilled dart headphones handful player crockery canoe toucan knight jewelry template mushrooms rocks clouds bedding trophyshelf canister stair stairs waterfall tooth butter bread eat doors fame day search preview icon flies pineapple surprise aqua berry pork chop fried chicken college spore redbud border dirty diaper hcap hcappole qcap qext lights serving infail""".split()), key=len, reverse=True)


@functools.lru_cache(maxsize=4096)
def _words(name):
    """'expensivecamelback' -> 'Expensive camel back': split into WORDS as _split_words does (1180: taking the longest word at each point made
    'armoiremoroccan' "Arm oire moroccan"), digits kept apart."""
    out = []
    for bit in re.findall(r"(?<!\d)\d\ds(?![^\W_])|\d+|\D+", name):   # (1039: the 70s)
        out += [bit] if bit[0].isdigit() else _split_words(bit, WORDS, things=True).split()
    text = " ".join({"md": "medium", "wh": "white"}.get(x, x) for x in out)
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


# ---- The rest of the server is in studio/server_parts, one file per area (split from this file in 8.30, a straight
# move of code). Each is run here, in this order, into this module's own namespace, so every name is still
# studio_server.<name>: the tracker, the tests and their patches see one module, as before.
SERVER_PARTS = ("lot_reading", "lot_checks", "lot_objects", "moves", "scenes", "photo_likeness", "photo_wear", "into_the_game", "make", "make_cards", "make_worn", "sharing", "object_catalogue", "lot_bin_furniture", "lot_model", "lot_made_coverings", "lot_made_things", "lot_maker", "thing_pics", "clothes_pics", "put_back", "maker_drafts", "shapes", "convert", "big_requests", "routes")
for _part_name in SERVER_PARTS:
    _part_path = os.path.join(HERE, "server_parts", _part_name + ".py")
    with open(_part_path, encoding="utf-8") as _part_file:
        exec(compile(_part_file.read(), _part_path, "exec"), globals())
del _part_name, _part_path, _part_file
