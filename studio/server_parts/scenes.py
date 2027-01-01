# Sims 2 Tracker Studio's server: saved scenes: the layout check, the scene store and Studio's What's new.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# ---------------------------------------------------------------- the scene layout
class Bad(ValueError):
    """A scene (or request) that doesn't fit the layout. The message is shown to the player."""


class Gone(Bad):
    """What was asked for isn't kept any more (1651: told apart from one that couldn't be read just now)."""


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
        raise Bad("some text in the scene is damaged")
    return v


def _flag(v):
    if v is None:
        return False
    if not isinstance(v, bool):
        raise Bad("a setting in the scene isn't on or off")
    return v


def _dict(v, keys, what):
    if not isinstance(v, dict):
        raise Bad(f"the scene's {what} is damaged")
    extra = set(v) - set(keys)
    if extra:
        raise Bad(f"the scene's {what} has something Studio doesn't know ({sorted(extra)[0][:30]})")
    return v


def _place(v):
    v = _dict(v or {}, ("x", "y", "turn", "z"), "places")
    out = {"x": _num(v.get("x", 0), -1000, 1000), "y": _num(v.get("y", 0), -1000, 1000), "turn": _num(v.get("turn", 0), -100, 100)}
    if v.get("z"):   # (8.37, item 45: raised with Page Up, up to 10 m; kept only when it isn't 0)
        out["z"] = _num(v["z"], -10, 10)
    return out


def _pose(v):
    if v is None:
        return None
    v = _dict(v, ("q", "t", "shut"), "poses")
    q, t = v.get("q"), v.get("t")
    if not isinstance(q, list) or not isinstance(t, list) or len(q) != len(t) or not 0 < len(q) <= MAX_BONES:
        raise Bad("a pose in the scene is damaged")
    if any(not isinstance(r, list) or len(r) != 4 for r in q) or any(not isinstance(r, list) or len(r) != 3 for r in t):
        raise Bad("a pose in the scene is damaged")
    return {"q": [[_num(c, -2, 2) for c in r] for r in q], "t": [[_num(c, -100, 100) for c in r] for r in t],
            **({"shut": True} if _flag(v.get("shut")) else {})}   # (2383: held asleep, their eyes shut)


GUID = r"[0-9a-fA-F]{1,16}"
WORD = r"[A-Za-z0-9_.:|-]{1,60}"
SIM_KEYS = ("guid", "name", "stance", "with", "expr", "hands", "seat", "place", "pose", "hidden", "locked",
            "outfit", "oseed", "face", "look", "age", "ghost", "kid", "keys", "sound", "motion", "more", "photo", "wear", "hood", "hold")
# (G3) how a Sim who died is drawn: as a ghost of this kind (scene.js GHOSTS), or as in life ("")
GHOSTS = ("oldage", "drowning", "fire", "electrocution", "starvation", "fright", "illness", "satellite", "flies", "cowplant",
          "sunlight", "rally", "hail", "wishingwell", "murphybed")
ITEM_KEYS = ("key", "label", "place", "hidden", "locked", "model", "dress")
CAMERA_KEYS = ("yaw", "pitch", "zoom", "lift", "pan", "cas")   # (B: cas, Create-a-Sim's camera, kept with the scene's own camera only)


def _cas_camera(v):
    """(B) Create-a-Sim's camera as the page keeps it with a scene: {"age": the camera's age, "d": its distance (m)},
    or None when the scene isn't in that view."""
    if v is None:
        return None
    v = _dict(v, ("age", "d"), "camera")
    if v.get("age") not in ("Adult", "Teen", "Child", "Toddler"):
        raise Bad("the scene's camera is damaged")
    return {"age": v["age"], "d": _num(v.get("d"), 0.3, 1.0)}
SCENE_KEYS = ("v", "name", "hood", "sims", "items", "camera", "backdrop", "pair", "couple", "guide", "grid", "points", "light", "weather", "free", "noshadows", "room", "timeline", "fx", "captions", "camkeys", "lot", "camtrack", "lighttrack", "music", "refvideo")


def _face(v):
    """A Sim's face sliders: {blend shape: amount}, at most 40 of them, each -1 to 1."""
    if v is None:
        return {}
    if not isinstance(v, dict) or len(v) > 40:
        raise Bad("a Sim's face in the scene is damaged")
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
                          "model": _text(it.get("model"), 60, r"[a-z0-9_]+"), **_item_dress(it.get("dress"))})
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
                         "look": _text(x.get("look"), 16, r"camera|held|[it]\d{1,6}|[0-9a-fA-F]{1,16}"),
                         "age": _text(x.get("age"), 10, "|".join(AGES)),
                         "ghost": _text(x.get("ghost"), 20, "|".join(GHOSTS)), "kid": _kid(x.get("kid")),
                         "keys": _keys(x.get("keys")), "sound": _sim_sound(x.get("sound")),
                         "motion": _motion(x.get("motion")), "more": _more(x.get("more"), x.get("motion")), "photo": _text(x.get("photo"), 16, r"[0-9a-f]{16}"), "wear": _wear(x.get("wear")),
                         "hood": _text(x.get("hood"), 200, r"[^\x00-\x1f]*"),   # (0.22: a Sim from another neighbourhood than the scene's)
                         "hold": _text(x.get("hold"), 30, "(?:%s)" % HOLD_WORDS)})   # (0.46: what they hold, and in which hand)
    if sum(len(x["keys"]) for x in out_sims) > MAX_SCENE_KEYS:
        raise Bad("the scene has too many poses on its timeline")
    if sum(len(m["q"]) + len((m.get("face") or {}).get("v", [])) for x in out_sims for m in ([x["motion"]] if x["motion"] else []) + (x["more"] or [])) > MAX_SCENE_MOTION:
        raise Bad("the scene has too much movement copied from videos")
    cam = _dict(s.get("camera") or {}, CAMERA_KEYS, "camera")
    pan = cam.get("pan", [0, 0])
    if not isinstance(pan, list) or len(pan) != 2:
        raise Bad("the scene's camera is damaged")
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
        raise Bad("a Sim's poses on the timeline are damaged")
    out = []
    for k in v:
        k = _dict(k, ("at", "q", "t", "place", "flow"), "timeline poses")
        pose = _pose({"q": k.get("q"), "t": k.get("t")})
        if pose is None:
            raise Bad("a pose on the timeline has no skeleton")
        out.append({"at": _num(k.get("at"), 0, 60), **pose, "place": _place(k.get("place")), **({"flow": True} if _flag(k.get("flow", False)) else {})})   # (8.47: passed through without stopping)
    return sorted(out, key=lambda k: k["at"])


FX_LOOKS = ("", "warm", "cool", "bw", "old")


def _fx(v):
    """Camera effects (step 8): a colour look, and bloom, vignette, film grain and letterbox on or off."""
    if v is None:
        return {}
    v = _dict(v, ("look", "bloom", "vignette", "grain", "letterbox"), "camera effects")
    look = v.get("look") or ""
    if look not in FX_LOOKS:
        raise Bad("the scene's camera effects are damaged")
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
            raise Bad("a caption in the scene is damaged")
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
            raise Bad("a camera point is damaged")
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
        raise Bad("the scene's copied movement is damaged")
    q, lift, turn = v.get("q"), v.get("lift"), v.get("turn")
    if not isinstance(lift, list) or not isinstance(turn, list) or not isinstance(q, list):
        raise Bad("the scene's copied movement is damaged")
    frames = len(lift)
    if not 2 <= frames <= MAX_MOTION_SECONDS * fps or len(turn) != frames or len(q) != frames * len(bones) * 4:
        raise Bad("the scene's copied movement is damaged")
    # (0.27) x, y: how far the body has travelled across the floor since the start (mm, up to 100 m), when planted
    # feet carry it
    x, y = v.get("x"), v.get("y")
    if (x is None) != (y is None) or (x is not None and (not isinstance(x, list) or not isinstance(y, list) or len(x) != frames or len(y) != frames)):
        raise Bad("the scene's copied movement is damaged")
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
            raise Bad("the scene's copied movement is damaged")
        out["style"] = "game"
    # (0.55) cuts: the frames where a new shot starts, rising, so playback doesn't blend across them
    cuts = v.get("cuts")
    if cuts is not None:
        if not isinstance(cuts, list) or len(cuts) > 400 or any(isinstance(c, bool) or not isinstance(c, int) or not 0 < c < frames for c in cuts)                 or any(b <= a for a, b in zip(cuts, cuts[1:])):
            raise Bad("the scene's copied movement is damaged")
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
            raise Bad("the scene's copied face is damaged")
        out["face"] = {"names": list(names), "v": list(vals)}
    return out


def _wear(v):
    """What a Sim was given to wear in Scene (step 12a): {outfit, hair}, each a key of the game's index, or None. bottom
    (O1): the one chosen to go with a top; without it the tracker picks one."""
    if v is None:
        return None
    v = _dict(v, ("outfit", "hair", "oname", "hname", "bottom", "bname"), "clothes")
    out = {"outfit": _text(v.get("outfit"), 17, WEAR_KEY), "hair": _text(v.get("hair"), 17, WEAR_KEY),
           "oname": _text(v.get("oname"), 120), "hname": _text(v.get("hname"), 120)}
    low = _text(v.get("bottom"), 17, WEAR_KEY)
    if low and out["outfit"]:   # (only when there is one: a scene without opens in older versions)
        out.update(bottom=low, bname=_text(v.get("bname"), 120))
    return out if out["outfit"] or out["hair"] else None


def _sim_sound(v):
    """A Sim's sound on the timeline (step 9): {src: "game:<set>:<clip>", "own:<id>" or (0.84) "voice:<speaker>:<mood>:
    <seconds>:<seed>" (studio/voices.py), at: seconds, lips: lip sync on}."""
    if v is None:
        return None
    v = _dict(v, ("src", "at", "lips", "name"), "sounds")
    src = _text(v.get("src"), 80, r"game:[a-z0-9_.-]{1,60}:[0-9a-f]{8}|own:[0-9a-f]{16}|voice:[a-z]{1,3}:[a-z]{2,10}:[0-9]{1,2}:[0-9]{1,9}")
    if not src:
        raise Bad("a Sim's sound in the scene is damaged")
    return {"src": src, "at": _num(v.get("at", 0), 0, 60), "lips": _flag(v.get("lips", True)), "name": _text(v.get("name"), 120)}


def _music(v):
    """(0.47) The whole scene's music on the timeline: {src (as a Sim's sound, or (Phase 5, P9) "radio:<id>", a song
    put on the game's radio: radio_song), at: seconds, vol: 0 to 1, name}."""
    if v is None:
        return None
    v = _dict(v, ("src", "at", "vol", "name"), "music")
    src = _text(v.get("src"), 80, r"game:[a-z0-9_.-]{1,60}:[0-9a-f]{8}|own:[0-9a-f]{16}|radio:[0-9a-f]{16}")
    if not src:
        raise Bad("the scene's music is damaged")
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
        raise Bad("the scene's video is damaged")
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
        raise Bad("a child in the scene is damaged")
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
        raise Bad("the scene's copied camera is damaged")
    lists = {k: v.get(k) for k in ("yaw", "zoom", "px", "py", "lift")}
    if any(not isinstance(x, list) for x in lists.values()):
        raise Bad("the scene's copied camera is damaged")
    n = len(lists["zoom"])
    if not 2 <= n <= MAX_MOTION_SECONDS * fps or any(len(x) != n for x in lists.values()):
        raise Bad("the scene's copied camera is damaged")
    lim = {"yaw": (-100, 100), "zoom": (0.05, 20), "px": (-1000, 1000), "py": (-1000, 1000), "lift": (-100, 100)}
    out = {k: [_num(x, *lim[k]) for x in arr] for k, arr in lists.items()}
    return dict(out, at=_num(v.get("at", 0), 0, 60), fps=fps, pitch=_num(v.get("pitch", 0), -90, 90), name=_text(v.get("name"), 120))


def _more(v, first):
    """(0.34) Movements after a Sim's first, one after another (each joined smoothly to the one before): up to 7, each
    as a copied movement is, and only with a first."""
    if v is None or v == []:
        return None
    if not isinstance(v, list) or not first or len(v) > 7:
        raise Bad("the scene's movements one after another are damaged")
    return [_motion(m) for m in v]


def _lighttrack(v):
    """The lighting copied from a video or photo (0.32): {at, fps, v}, v nine numbers a frame (the main light's
    direction x, y, z, -1 to 1; its colour r, g, b and the light all round r, g, b, 0 to 3), up to 30 seconds."""
    if v is None:
        return None
    v = _dict(v, ("at", "fps", "v"), "copied lighting")
    fps, vals = v.get("fps"), v.get("v")
    if fps not in (10, 12, 15, 20, 24, 25, 30) or not isinstance(vals, list) or not vals or len(vals) % 9 or len(vals) > 9 * MAX_MOTION_SECONDS * fps:
        raise Bad("the scene's copied lighting is damaged")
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


def _item_dress(v):
    """(8.47) {"dress": {mesh group: the game's material}} of a thing from a lot given other colours, or {}."""
    if v is None or v == {}:
        return {}
    if not isinstance(v, dict) or len(v) > 12 or not all(isinstance(x, str) and re.fullmatch(r"[a-z0-9_~#!.-]{1,80}", x) for kv in v.items() for x in kv):
        raise Bad("a piece of furniture's colours are damaged")
    return {"dress": dict(v)}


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
            raise Bad("the scene's lot is damaged")
        try:
            _lot_ask(made)
        except Bad:
            raise Bad("the scene's lot is damaged") from None
        out = {"made": made, "name": _text(v.get("name"), 120), "where": v.get("where", "front"), "turn": _num(v.get("turn", 0), -100, 100)}
        walls = _text(v.get("walls"), 8, "|".join(LOT_WALLS))
        return dict(out, walls=walls) if walls else out
    v = _dict(v, ("id", "name", "where", "turn", "things", "on", "at", "level", "walls", "top", "gone"), "lot")
    lid = v.get("id")
    if isinstance(lid, bool) or not isinstance(lid, int) or not 0 <= lid <= 99999 or v.get("where", "front") not in LOT_WHERE:
        raise Bad("the scene's lot is damaged")
    out = {"id": lid, "name": _text(v.get("name"), 120), "where": v.get("where", "front"), "turn": _num(v.get("turn", 0), -100, 100)}
    if _flag(v.get("things")):
        out["things"] = True
    if _flag(v.get("on")):   # (8.47: its televisions, computers and fires in use)
        out["on"] = True
    # (13d-13f) a spot of the player's own, the floor stood on, walls cut away or down, the floors shown, and the things
    # taken off the lot
    at = v.get("at")
    if at is not None:
        if not isinstance(at, list) or len(at) != 2:
            raise Bad("the scene's lot is damaged")
        out["at"] = [_num(at[0], -LOT_REACH, LOT_REACH), _num(at[1], -LOT_REACH, LOT_REACH)]
    for k in ("level", "top"):
        n = v.get(k)
        if n is not None:
            if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < LOT_LEVELS_MAX:
                raise Bad("the scene's lot is damaged")
            if n:
                out[k] = n
    walls = _text(v.get("walls"), 8, "|".join(LOT_WALLS))
    if walls:
        out["walls"] = walls
    gone = v.get("gone")
    if gone is not None:
        if not isinstance(gone, list) or len(gone) > LOT_GONE_MAX or not all(isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 100000 for n in gone):
            raise Bad("the scene's lot is damaged")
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
        raise Bad("the scene's room is damaged")
    return out


def _bad(msg):
    raise Bad(msg)


# ---------------------------------------------------------------- scene files
UNSAVED_KEPT = 5   # (8.37, item 25: unsaved scenes kept for Open a scene)


UNDO_FOR = 86400   # (1652, 1703) a removed photo Sim's pictures are kept this long whoever else lets go of them: Undo brings them back


class Scenes:
    """Saved scenes in <data>/studio/scenes/<id>.json and the autosave in <data>/studio/autosave.json."""

    def __init__(self, data_dir):
        self._named = {}   # (1657) {file: (what it was like, the picture IDs in it)}: only a changed file is read again
        self.root = os.path.join(data_dir, "studio")
        self.dir = os.path.join(self.root, "scenes")

    def _path(self, sid):
        if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
            raise Bad("that saved scene can't be found")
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
                out.append({"id": fn[:16], "name": "", "error": f"Couldn't read this scene: {e if isinstance(e, Bad) else 'its file may be damaged'}."})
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
                    raise Bad(f"there are already {MAX_SCENES} saved scenes. Delete some in Open a scene, then try again")   # (8.35)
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
        upkeep.back_in_studio(self.root, sid + ".json")
        return {"ok": True}

    def autosave(self, scene, aside=False):
        """The scene being worked on, kept in case the window goes. aside (plan 302): this one was started without the kept
        one being opened, so that's put with the unsaved scenes first; if it can't be, it isn't written over."""
        sc = check_scene(scene)
        path = os.path.join(self.root, "autosave.json")
        with _lock:
            os.makedirs(self.root, exist_ok=True)
            if aside:
                self._last_aside(path, sc)
            safefile.write_json(path, {"saved": time.time(), "scene": sc}, ensure_ascii=False, separators=(",", ":"))
        return {"ok": True}

    def _last_aside(self, path, new):
        try:
            doc = self._read(path)
            old = check_scene(doc.get("scene")) if doc else None
        except Bad:   # (one that can't be read is kept as it is, beside the deleted scenes)
            gone = os.path.join(self.root, "removed")
            os.makedirs(gone, exist_ok=True)
            os.replace(path, os.path.join(gone, "last_%d.json" % (time.time() * 1000)))
            return
        if not old or not (old["sims"] or old["items"]) or old == check_scene(json.loads(json.dumps(new))):
            return
        kept = self._unsaved()
        if not any(x["scene"] == old for x in kept):
            safefile.write_json(os.path.join(self.root, "unsaved.json"), {"scenes": ([{"at": int(time.time() * 1000), "scene": old}] + kept)[:UNSAVED_KEPT]},
                                ensure_ascii=False, separators=(",", ":"))

    def last_autosave(self):
        try:
            doc = self._read(os.path.join(self.root, "autosave.json"))
            if doc is None:
                return {"scene": None}
            return {"saved": _num(doc.get("saved", 0), 0, 1e11), "scene": check_scene(doc.get("scene"))}
        except Bad as e:
            return {"scene": None, "error": f"Couldn't read your last scene: {str(e).rstrip('.')}. Open a scene still has your saved ones."}   # (8.35)

    # (8.37, item 25) a scene that was never saved, set aside when another takes its place, kept at the top of Open a
    # scene: the newest UNSAVED_KEPT, in <data>/studio/unsaved.json, each checked as a scene on the way in and out
    def _unsaved(self):
        try:
            doc = self._read(os.path.join(self.root, "unsaved.json"), MAX_BODY * UNSAVED_KEPT) or {}
        except Bad:
            return []
        out = []
        for x in doc.get("scenes") or []:
            try:
                out.append({"at": int(_num(x.get("at"), 0, 1e14)), "scene": check_scene(x.get("scene"))})
            except (Bad, AttributeError, TypeError, ValueError):
                continue
        return out[:UNSAVED_KEPT]

    def unsaved(self):
        return {"scenes": self._unsaved()}

    def set_aside(self, scene):
        sc = check_scene(scene)
        with _lock:
            keep = [{"at": int(time.time() * 1000), "scene": sc}] + self._unsaved()
            os.makedirs(self.root, exist_ok=True)
            safefile.write_json(os.path.join(self.root, "unsaved.json"), {"scenes": keep[:UNSAVED_KEPT]}, ensure_ascii=False, separators=(",", ":"))
        return {"ok": True, "at": keep[0]["at"]}

    def unsaved_forget(self, at):
        if isinstance(at, bool) or not isinstance(at, int):
            raise Bad("that unsaved scene can't be found")
        with _lock:
            keep = [x for x in self._unsaved() if x["at"] != at]
            os.makedirs(self.root, exist_ok=True)
            safefile.write_json(os.path.join(self.root, "unsaved.json"), {"scenes": keep}, ensure_ascii=False, separators=(",", ":"))
        return {"ok": True}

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

    def _pictures_named(self, folder):
        """Every picture ID in anything Studio keeps (scenes, the autosave, deleted scenes, kept.json, photo Sims), or None when
        any of it can't be read, so nothing should be deleted this time."""
        self._let_go()   # (1762: those let go of over a day ago aren't named any more)
        return self._names_in(folder)

    def _names_in(self, folder):
        used, seen = set(), {}
        for dp, _, fn in os.walk(self.root):
            if os.path.normcase(dp).startswith(os.path.normcase(folder)):
                continue
            for f in fn:
                if f.endswith(".json"):
                    path = os.path.join(dp, f)
                    try:   # (1811: a damaged letgo.json still names its pictures, and doesn't stop the tidying)
                        st = os.stat(path)
                        like, had = (st.st_mtime_ns, st.st_size, st.st_ino), self._named.get(path)
                        if not had or had[0] != like:
                            with open(path, encoding="utf-8", errors="replace" if f == "letgo.json" else "strict") as fh:
                                had = (like, frozenset(re.findall(r"[0-9a-f]{16}", fh.read())))
                    except (OSError, ValueError):
                        return None
                    seen[path] = had
                    used |= had[1]
        self._named = seen
        return used

    def _let_go(self, pid="", ids=(), back="", kept_for=UNDO_FOR):
        """(1652) Photo Sims just removed, when, and their pictures, in <data>/studio/letgo.json: {Sim: [when, picture, ...]}.
        _pictures_named finds them there, so they're kept for Undo. (1703: it was held in memory for an hour, and a restart
        lost it.) back: one put back by Undo, whose pictures are their own again (1764). Called with _lock held."""
        path, now = os.path.join(self.root, "letgo.json"), time.time()
        try:
            was = self._read(path)
        except (Bad, OSError, ValueError):
            try:
                young = now - os.path.getmtime(path) < kept_for
            except OSError:
                young = False
            if not ids and young:
                return   # (can't be read just now: left as it is, not taken for an empty one. 1811: a damaged one goes after its day)
            was = {}
        was = was if isinstance(was, dict) else {}
        new = {}
        for k, v in was.items():
            v = v if isinstance(v, list) else [v, k]   # (8.96 kept {picture: when})
            if k != back and v and isinstance(v[0], (int, float)) and now - v[0] < kept_for:
                new[k] = [min(v[0], int(now)), *v[1:]]   # (1763: from a clock since put back: from now)
        if ids:
            new[pid] = [int(now), *sorted(ids)]
        try:
            if new:
                if new != was:
                    safefile.write_json(path, new)
            elif os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass   # (only Undo's pictures would go early)

    def _drop_pictures(self, ids):
        """(1580) Picture files nothing names any more, deleted: a photo Sim's, saved again without them. Called with _lock held."""
        folder = os.path.join(self.root, "pictures")
        used = self._pictures_named(folder) if ids else None
        for pid in ids - used if used is not None else ():
            try:
                os.remove(os.path.join(folder, pid + ".jpg"))
            except OSError:
                pass   # (gone already, or in use: the tidying takes it later)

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
        used = self._pictures_named(folder)
        if used is None:
            return 0
        used |= {keep} if isinstance(keep, str) else set(keep) if isinstance(keep, (set, list, tuple)) else set()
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
            raise Bad("that picture can't be found")
        try:
            with open(os.path.join(self.root, "pictures", pid + ".jpg"), "rb") as f:
                return f.read(self.MAX_PICTURE + 1)
        except FileNotFoundError:
            raise Gone("that picture isn't there any more") from None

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
            raise Bad("that scene can't be found")
        if not isinstance(guids, list) or not 0 < len(guids) <= 64 or not all(isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g) for g in guids):
            raise Bad("those Sims can't be found")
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
            raise Bad("that Sim can't be found")
        return {"kept": [k for k in self._kept() if k.get("hood") == hood and guid in (k.get("guids") or [])]}

    def unkeep(self, pid, guid, hood=None):
        """Takes a kept picture off one Sim's page (off everyone's when it was only theirs); returns it, for Undo.
        hood (0.22): only that neighbourhood's entry (a Sim with the same ID elsewhere keeps theirs)."""
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid) or not re.fullmatch(r"[0-9a-f]{8}", guid or ""):
            raise Bad("that picture can't be found")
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
            raise Bad("that picture can't be found")
        pid, guids, hood = entry.get("id"), entry.get("guids"), entry.get("hood")
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid) or not os.path.isfile(os.path.join(self.root, "pictures", pid + ".jpg")):
            raise Bad("that picture isn't there any more")
        if not isinstance(guids, list) or not all(isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g) for g in guids) or not guids:
            raise Bad("those Sims can't be found")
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
            raise Bad("that isn't a sound Studio can play (WAV, MP3, OGG, M4A or a recording)")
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
            raise Bad("that sound can't be found")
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
            for y in (x, {k: v for k, v in x.items() if k in PHOTO_KEYS and k not in PHOTO_OPTIONAL}):   # (0.72c: an extra the tables no longer know, e.g. a renamed make-up item: the Sim listed without it)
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
            raise Bad("that photo Sim can't be found")
        if pid and self._photo_pictures(next((x for x in self._photo_file() if isinstance(x, dict) and x.get("id") == pid), None)) - self._photo_pictures(spec):
            self._names_in(os.path.join(self.root, "pictures"))   # (1657: read before the lock's held: with 180 MB of scenes it took 1.6 s, and everything else waited)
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
            if not was:
                self._let_go(back=pid)
            self._drop_pictures(self._photo_pictures(was) - self._photo_pictures(spec))
        return {"id": pid}

    @staticmethod
    def _photo_pictures(x):
        """The pictures a photo Sim's record names."""
        return {p for p in [(x or {}).get("photo"), *(m.get("photo") for m in (x or {}).get("photos") or [] if isinstance(m, dict))]
                if isinstance(p, str) and re.fullmatch(r"[0-9a-f]{16}", p)}

    def delete_photo_sim(self, pid):
        with _lock:
            have = self.photo_sims()["sims"]
            was = next((x for x in have if x["id"] == pid), None)
            if not was:
                raise Bad("that photo Sim isn't there any more")
            safefile.write_json(os.path.join(self.root, "photosims.json"), [x for x in self._photo_file(strict=True) if not (isinstance(x, dict) and x.get("id") == pid)])
            self._let_go(pid, self._photo_pictures(was))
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
            raise Bad("that pose is damaged")
        pose = _pose(p.get("pose"))
        if len(pose["q"]) != len(bones):
            raise Bad("that pose is damaged")
        name = _text(p.get("name"), NAME_LEN).strip()
        if not name:
            raise Bad("give the pose a name")
        return {"id": _text(p.get("id"), 16, r"[0-9a-f]{16}"), "name": name, "bones": bones, "pose": pose}

    def save_pose(self, p):
        if not isinstance(p, dict):
            raise Bad("that pose is damaged")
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
    USAGE_PARTS = (("scenes", "Saved scenes"), ("removed", "Things you deleted, kept for Undo"), ("autosave.json", "The scene kept as you left it"),
                   ("pictures", "Pictures (backgrounds and kept pictures)"), ("sounds", "Your sounds"), ("videos", "Videos from links and copied movements"),
                   ("musicvideos", "Music videos (their song, movement and finished video)"),
                   ("edits", "Videos from the video editor (their clips and finished video)"),
                   ("lotplans", "Lots from the Lot maker"), ("drafts", "Drafts in Make for the game"),
                   ("games", "Made items: their record, and copies of undone ones"),
                   ("hair", "Hair from photos (the last few)"), ("models", "Models for photos and movement"), ("online", "Pictures from Find online"))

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

    def removed_videos(self):
        """(plan 130) How much the deleted videos and music videos take, for the lists that delete them."""
        n = 0
        for sub in ("musicvideos", "edits"):
            for d, _, fs in os.walk(os.path.join(self.root, "removed", sub)):
                for f in fs:
                    try:
                        n += os.path.getsize(os.path.join(d, f))
                    except OSError:
                        pass
        return n

    def clear(self, what, keep=()):
        """(0.25) Help's Clear buttons: "removed" (whatever was deleted in Studio and kept for Undo), "autosave", "pictures" (those nothing
        names any more), "videos" (fetched from links) or (plan 130) "removedvideos" (deleted videos and music videos alone). Only ever inside <data>/studio. How many files went."""
        if what not in ("removed", "autosave", "pictures", "videos", "removedvideos"):
            raise Bad("that isn't something Studio can clear")
        gone = 0
        with _lock:
            if what == "autosave":
                path = os.path.join(self.root, "autosave.json")
                if os.path.isfile(path):
                    os.remove(path)
                    gone = 1
            elif what == "pictures":
                self._let_go(kept_for=3600)   # (asked to clear them: only the last hour's are kept)
                ids = {k for k in (keep if isinstance(keep, list) else []) if isinstance(k, str) and re.fullmatch(r"[0-9a-f]{16}", k)}
                gone = self._prune_pictures(os.path.join(self.root, "pictures"), ids, spare=0, at_least=0, newer=3600)
            else:
                folder = os.path.join(self.root, "removed" if what == "removedvideos" else what)
                pat = r"\w+\.json" if what == "removed" else r"[0-9a-f]{16}\.(mp4|webm)"
                for sub in ("musicvideos", "edits"):   # (0.75: music videos moved aside; 1.07: videos deleted in the editor)
                    if what in ("removed", "removedvideos") and os.path.isdir(os.path.join(folder, sub)):
                        for f in os.listdir(os.path.join(folder, sub)):
                            if re.fullmatch(r"[0-9a-f]{16}", f):
                                shutil.rmtree(os.path.join(folder, sub, f), ignore_errors=True)
                                gone += 1
                for f in (os.listdir(folder) if what != "removedvideos" and os.path.isdir(folder) else []):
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


