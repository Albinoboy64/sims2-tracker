"""Sims 2 Tracker Studio: what goes in a shared file and what's done with one (end-of-work plan, phase 4.3 and 4.4).

The file format and its reader are studio/share.py; this module chooses the files and reads them back into Studio.

Privacy (owner, 12 Dec 2026): a photo Sim's kept photo and anything else that may show a real person (background
and other pictures, video files from the PC, a dance video a movement was copied from, the player's own music and
sounds, made items painted with the player's own picture) are left out unless the sender ticks them; what's left out
is listed. A share never holds the sender's folder paths, neighbourhood folder names, notes or saves: a scene's
neighbourhood and lot are cleared, and its Sims from the sender's neighbourhood are kept only by their game ID and
name (a premade Sim such as Don Lothario has the same ID in everyone's copy of their neighbourhood).

Safety: made items travel as recipes only. The friend's tracker makes them again from its own game's files, on the
friend's click, through studio_server.shared_into_game: the same checks (cc_check), the clash check against the game
and Downloads (a new name, so new IDs, if it would clash), the made-items record, Undo, and Tracker's changes.

Opening adds to Studio only what isn't there already, giving a new ID to anything whose ID is taken by something
different; nothing of the player's own is written over."""
import json
import os
import re
import secrets
import shutil
import time

import safefile
from studio import share

ID = re.compile(r"[0-9a-f]{16}")
MADE_PART = re.compile(r"(?i)1c050000:[0-9a-f]{8}")   # (the group everything made in Studio or Body Shop goes in)
SOUND_EXT = ("wav", "mp3", "ogg", "m4a", "webm")
SHARED_MADE = "shared_made.json"   # (in <data>/studio: made items from shares, waiting for the player's Put in the game)
MAX_SHARED_MADE = 500
DAILY_SKIP = re.compile(r".*\.(?:mp4|webm)")   # (the daily copy leaves out video: Export all carries it)
DAILY_MAX = 300_000_000


def _ss():
    from studio import studio_server
    return studio_server


def _dumps(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


# ---------------------------------------------------------------- made items' recipes
def recipes_dir(data_dir):
    return os.path.join(os.path.abspath(data_dir), "made", "recipes")


def keep_recipe(data_dir, sha256, recipe):
    """What a made item was made from (from 7.92), kept beside the made-items record as made/recipes/<sha256>.json, so
    it can be shared and made again. Never fatal: an item that can't keep its recipe just can't be shared."""
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        return
    try:
        doc = check_recipe(recipe)
        os.makedirs(recipes_dir(data_dir), exist_ok=True)
        safefile.write_json(os.path.join(recipes_dir(data_dir), sha256 + ".json"), dict(doc, v=1), ensure_ascii=False, separators=(",", ":"))
    except (OSError, ValueError, share.ShareError):
        pass


def recipe_places(data_dir):
    """(plan 204) Every folder recipes are kept in: beside each game folder's own record (<data>/studio/games/<id>/made/recipes,
    where they're written), and the tracker's data folder, where Share alone looked, so it refused everything made here."""
    games = os.path.join(os.path.abspath(data_dir), "studio", "games")
    try:
        ids = sorted(os.listdir(games))
    except OSError:
        ids = []
    return [recipes_dir(data_dir)] + [recipes_dir(os.path.join(games, gid)) for gid in ids]


def recipe_of(data_dir, sha256):
    """The recipe kept for a made item, by its file's hash, from any of recipe_places; None when there's none."""
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        return None
    for place in recipe_places(data_dir):
        try:
            with open(os.path.join(place, sha256 + ".json"), encoding="utf-8") as f:
                return check_recipe(json.load(f))
        except (OSError, ValueError, TypeError, share.ShareError):
            continue
    return None


def check_recipe(r):
    """A made item's recipe in its fixed layout: {"kind", "key", "recipe" (a colour "#rrggbb" or {"textures": [...]},
    as the page sends it), "name", "small", "starts"?, "what"?}. ShareError otherwise. The recipe's pictures are
    checked again (as PNGs) only when the item is made."""
    ss = _ss()
    if not isinstance(r, dict) or not set(r) <= {"kind", "key", "recipe", "name", "small", "starts", "what", "v", "made",
                                                 "tsize", "cost", "description"}:
        raise share.ShareError("a made item in it is damaged")
    kind, key = r.get("kind"), r.get("key")
    if kind not in ss.MAKE_KINDS or not isinstance(key, str) or not (ss.MODEL_NAME if kind == "furniture" else ss.COVER_KEY if kind == "walls" else ss.PART_KEY).fullmatch(key):
        raise share.ShareError("a made item in it is damaged")
    # (Phase 6: a wall or floor keeps its size, price and description; nothing else has them)
    if kind != "walls" and set(r) & {"tsize", "cost", "description"}:
        raise share.ShareError("a made item in it is damaged")
    size, cost, desc = r.get("tsize"), r.get("cost"), r.get("description")
    if size is not None and not (isinstance(size, list) and len(size) == 2 and all(type(x) is int and 1 <= x <= 1024 for x in size)):
        raise share.ShareError("a made item in it is damaged")
    if cost is not None and not (type(cost) is int and 1 <= cost <= 500):
        raise share.ShareError("a made item in it is damaged")
    if desc is not None and not (isinstance(desc, str) and len(desc) <= 200):
        raise share.ShareError("a made item in it is damaged")
    try:
        ss._hair_recipe(r.get("recipe")) if kind == "hairstyles" else ss._make_recipe(r.get("recipe"))
    except (ss.Bad, ValueError, TypeError):
        raise share.ShareError("a made item's recipe in it is damaged") from None
    if type(r.get("small", True)) is not bool:
        raise share.ShareError("a made item in it is damaged")
    starts = r.get("starts")
    # (1281: furniture's are the game's colour each part starts from, by the part's name, as Make for the game sends them. Only a list of
    # numbers was let through, so no furniture colour's recipe was kept, and none could be shared)
    named = isinstance(starts, dict) and len(starts) <= 64 and all(isinstance(x, str) and re.fullmatch(r"[a-z0-9_~#!.\-]{1,160}", x, re.I) for kv in starts.items() for x in kv)
    if starts is not None and not named and not (isinstance(starts, list) and len(starts) <= 64 and all(type(x) is int and 0 <= x < 1 << 31 for x in starts)):
        raise share.ShareError("a made item in it is damaged")
    out = {"kind": kind, "key": key, "recipe": r["recipe"], "name": ss._make_title(r, kind), "small": r.get("small", True)}
    if starts:
        out["starts"] = dict(starts) if named else list(starts)
    for k, v in (("tsize", size), ("cost", cost), ("description", desc)):
        if v is not None:
            out[k] = list(v) if k == "tsize" else v
    if isinstance(r.get("what"), str):
        out["what"] = re.sub(r"[\x00-\x1f\x7f]+", " ", r["what"])[:160]
    if type(r.get("made")) is int and 0 <= r["made"] < 1e11:
        out["made"] = r["made"]
    return out


def has_picture(recipe):
    """True when the recipe paints a picture of the player's own on the item (it may show a real person)."""
    rec = recipe.get("recipe")
    return isinstance(rec, dict) and any(isinstance(t, dict) and t.get("layer") for t in rec.get("textures") or [])


# ---------------------------------------------------------------- choosing what goes in
class Plan:
    """What a shared file will hold: entries (name -> bytes or ("file", path)), the private things it may also hold
    (key -> {"label", "names", "size", "drop"}), and the lines the sharing window shows."""

    def __init__(self, kind, title):
        self.kind, self.title = kind, title
        self.entries, self.private = {}, {}
        self.lines, self.left_out, self.needs, self.counts = [], [], [], {}

    def add(self, name, data):
        self.entries.setdefault(name, data)

    def offer(self, key, label, names, drop=None):
        """A private thing, left out unless ticked: names are its entries; drop(plan) takes it out of what's kept."""
        p = self.private.setdefault(key, {"label": label, "names": {}, "drop": []})
        p["names"].update(names)
        if drop:
            p["drop"].append(drop)

    def size_of(self, data):
        return len(data) if isinstance(data, (bytes, bytearray)) else _size(data[1])

    def summary(self):
        return {"kind": self.kind, "title": self.title, "lines": self.lines, "left_out": self.left_out,
                "needs": self.needs, "private": [{"key": k, "label": p["label"], "size": sum(self.size_of(d) for d in p["names"].values())}
                                                 for k, p in self.private.items()],
                "size": sum(self.size_of(d) for d in self.entries.values()), "hint": share.PRIVATE_HINT}

    def final(self, include):
        """(entries, left_out) with the ticked private things in and the rest taken out."""
        include = set(include or ())
        entries, left = dict(self.entries), list(self.left_out)
        for k, p in self.private.items():
            if k in include:
                entries.update(p["names"])
            else:
                for f in p["drop"]:
                    f(entries)
                left.append(p["label"].replace("Include ", "", 1))
        return sorted(entries.items()), left


def _photo_rows(sc):
    """photosims.json's entries as stored, by ID."""
    return {x["id"]: x for x in sc._photo_file() if isinstance(x, dict) and ID.fullmatch(str(x.get("id", "")))}


def _add_photo_sims(plan, sc, ids, said=True):
    """The photo Sims with these IDs into the plan (photosims.json); each kept photo offered separately."""
    ss = _ss()
    rows, out = _photo_rows(sc), []
    for pid in ids:
        x = rows.get(pid)
        if not x:
            continue
        try:
            spec = dict(ss._photo_spec(x), id=pid, made=int(x.get("made") or 0))
        except (ss.Bad, ValueError, TypeError):
            plan.left_out.append("A made Sim that couldn't be read")
            continue
        if spec.get("shape"):   # (N2: a copied Sim's face beyond the sliders goes with them, or is said to be left behind)
            kept = os.path.join(sc.root, "shapes", spec["shape"] + ".face")
            if os.path.isfile(kept) and ss.own_shape(spec["shape"]):
                plan.add("shapes/%s.face" % spec["shape"], ("file", kept))
            else:
                plan.left_out.append("%s's own face shape, which couldn't be read: they go with the nearest the sliders make" % spec["name"])
                spec.pop("shape")
        out.append(spec)
        photo = spec.get("photo")
        pic = os.path.join(sc.root, "pictures", (photo or "") + ".jpg")
        if photo and os.path.isfile(pic):
            plan.offer("photo:" + pid, "Include %s's kept photo" % spec["name"], {"pictures/%s.jpg" % photo: ("file", pic)},
                       drop=lambda e, pid=pid: _strip_photo(e, pid))
        for k in ("skin", "eyeg", "hairg"):
            if spec.get(k):
                plan.needs.append({"what": {"skin": "custom skin", "eyeg": "custom eye colour", "hairg": "custom hair colour"}[k], "name": spec[k]})
        for k, g in (spec.get("cmk") or {}).items():
            plan.needs.append({"what": "custom " + k, "name": g})
        for k, g in (spec.get("macc") or {}).items():   # (P3: without it, a friend's Sim wears the game's own colour of them)
            plan.needs.append({"what": "custom " + {"earrings": "earrings", "nose": "nose jewellery", "necklace": "necklace"}.get(k, "glasses"), "name": g})
        for k, part in [(k, spec.get(k)) for k in ("style", "outfit", "bottom")] + [("outfit" if n == 0 else "bottom", x) for pair in (spec.get("wears") or {}).values() for n, x in enumerate(pair)]:
            # (917: hair and clothes made in Studio, or in Body Shop, by their key; N3: for any occasion)
            if MADE_PART.fullmatch(part or ""):
                plan.needs.append({"what": {"style": "custom hairstyle"}.get(k, "custom " + k), "name": part.lower()})
    if out:
        old = json.loads(plan.entries["photosims.json"]) if "photosims.json" in plan.entries else []
        have = {x["id"] for x in old}
        plan.entries["photosims.json"] = _dumps(old + [x for x in out if x["id"] not in have])
        if said:
            plan.lines.append("%d made Sim%s: %s (their faces as Sims, not the photos)" % (len(out), "" if len(out) == 1 else "s", ", ".join(x["name"] for x in out[:8])))
        plan.counts["photo_sims"] = plan.counts.get("photo_sims", 0) + len(out)
    return out


def _strip_photo(entries, pid):
    """A photo Sim's kept photo taken out of photosims.json, once the photo itself isn't going."""
    rows = json.loads(entries["photosims.json"])
    for x in rows:
        if x.get("id") == pid:
            x.pop("photo", None)
            x.pop("photos", None)   # (the other angles too: they never go)
    entries["photosims.json"] = _dumps(rows)


def _scene_doc(sc, sid):
    return sc.get(sid)["scene"]


def _add_scene(plan, sc, sid, said=True, name_as=None):
    """A saved scene into the plan, with the photo Sims it uses; its neighbourhood and lot are the sender's own, so
    they're left behind."""
    ss = _ss()
    scene = _scene_doc(sc, sid)
    photo_ids = [r["photo"] for r in scene["sims"] if r.get("photo")]
    game = [r["name"] or "a Sim" for r in scene["sims"] if not r.get("photo") and not r.get("kid")]
    photos = _add_photo_sims(plan, sc, photo_ids, said=False)
    doc = json.loads(json.dumps(scene))
    doc["hood"] = ""
    for r in doc["sims"]:
        r["hood"] = ""
    lot = doc.get("lot")
    doc["lot"] = lot if lot and lot.get("made") else None   # (Phase 6: a lot from the Lot maker is the player's own work, not their neighbourhood's)
    radio = str((doc.get("music") or {}).get("src", "")).startswith("radio:")
    if radio:   # (Phase 5, P9: the player's own song in their game, never sent)
        doc["music"] = None
    ss.check_scene(doc)
    name = name_as or "scenes/%s.json" % sid
    plan.add(name, _dumps({"saved": time.time(), "scene": doc}))
    raw = json.dumps(doc)
    for pic in sorted(set(re.findall(r"[0-9a-f]{16}", raw))):   # (a background picture, if any: offered, never sent unticked)
        p = os.path.join(sc.root, "pictures", pic + ".jpg")
        if os.path.isfile(p) and pic not in photo_ids:
            plan.offer("pictures", "Include the scene's pictures", {"pictures/%s.jpg" % pic: ("file", p)})
    music = doc.get("music") or {}
    own = [m.get("src", "")[4:] for m in [music] + [r.get("sound") or {} for r in doc["sims"]] if isinstance(m, dict) and str(m.get("src", "")).startswith("own:")]
    _offer_sounds(plan, sc, own)
    ref = (doc.get("refvideo") or {}).get("id")
    if ref:
        for ext in ("mp4", "webm"):
            p = os.path.join(sc.root, "videos", "%s.%s" % (ref, ext))
            if os.path.isfile(p):
                plan.offer("refvideo", "Include the video its movement was copied from", {"videos/%s.%s" % (ref, ext): ("file", p)})
    if said:
        bits = ["%d Sim%s" % (len(doc["sims"]), "" if len(doc["sims"]) == 1 else "s")]
        if doc["items"]:
            bits.append("%d piece%s of furniture" % (len(doc["items"]), "" if len(doc["items"]) == 1 else "s"))
        plan.lines.append("The scene “%s”: %s" % (doc["name"] or "Untitled scene", ", ".join(bits)))
        if photo_ids:
            plan.lines.append("%d made Sim%s it uses%s" % (len(set(photo_ids)), "" if len(set(photo_ids)) == 1 else "s",
                                                           (": " + ", ".join(x["name"] for x in photos[:8])) if photos else ""))
        if game:
            plan.left_out.append("Sims from your neighbourhood (%s): your friend sees them only if they have the same neighbourhood, "
                                 "such as a premade one" % ", ".join(game[:6]) + (" and more" if len(game) > 6 else ""))
        if lot and not lot.get("made"):
            plan.left_out.append("The lot it was set on (%s)" % (lot.get("name") or "a lot"))
        if radio:
            plan.left_out.append(RADIO_LEFT)
    plan.counts["scenes"] = plan.counts.get("scenes", 0) + 1
    return doc


# (Phase 5, P9) a song from the game's radio is the player's own file in their game: it isn't sent, only named
RADIO_LEFT = "A song you put on the game's radio: songs in your game aren't sent"


def _offer_sounds(plan, sc, ids):
    if not ids:
        return
    got = {x["id"]: x for x in sc.sounds()["sounds"]}
    names, rows = {}, []
    for i in ids:
        x = got.get(i)
        if x and x.get("ext") in SOUND_EXT:
            p = os.path.join(sc.root, "sounds", "%s.%s" % (i, x["ext"]))
            if os.path.isfile(p):
                names["sounds/%s.%s" % (i, x["ext"])] = ("file", p)
                rows.append({"id": i, "name": re.sub(r"[\x00-\x1f\x7f]", "", str(x.get("name") or ""))[:80] or "A sound", "ext": x["ext"], "made": int(x.get("made") or 0)})
    if names:
        names["sounds.json"] = _dumps(rows)
        plan.offer("sounds", "Include your own music and sounds", names)


# (2387) made items that stay on this PC, and why, as the made list's hint and the sharing window say it: making one again never helps
STAYS = {"sizes": "furniture from sizes or a photo", "photohair": "hair from a photo", "moving": "moving paintings", "skin": "skin tones", "shape": "new shapes"}


def why_not_shared(rec):
    """Why a made item with no recipe kept can't be shared: a key of STAYS, or "old" (made before 7.92: made again, it can)."""
    uses = rec.get("uses") or ()
    return ("sizes" if rec.get("kind") in ("table", "decor") else "photohair" if "PHOTO_HAIR_IN_GAME" in uses else "moving" if "MOVING_IN_GAME" in uses
            else "skin" if rec.get("kind") == "skin" else "shape" if "SHAPES_IN_GAME" in uses else "old")


def _add_made(plan, data_dir, made_rows, said=True):
    """Made items into the plan as recipes (made/recipes.json). One made before 7.92 has no recipe kept, so it's left
    out and said so; one painted with the player's own picture is offered separately."""
    plain, pictured, old, stays = [], [], [], {}
    for rec in made_rows:
        r = recipe_of(data_dir, rec.get("sha256", ""))
        if not r:
            why = why_not_shared(rec)
            (old if why == "old" else stays.setdefault(why, [])).append(rec.get("what") or rec.get("file") or "a made item")
            continue
        r = dict(r, what=str(rec.get("what") or "")[:160])
        (pictured if has_picture(r) else plain).append(r)
    if old:
        plan.left_out.append("Made items from before 7.92 (%s): make them again to share them" % ", ".join(str(x) for x in old[:4]))
    for why, names in stays.items():
        plan.left_out.append("%s (%s): they stay on this PC" % (STAYS[why][:1].upper() + STAYS[why][1:], ", ".join(str(x) for x in names[:4])))
    if plain or pictured:
        plan.add("made/recipes.json", _dumps(plain))
        if pictured:
            plan.offer("made_pictures", "Include made items with your own picture on them",
                       {"made/recipes.json": _dumps(plain + pictured)})
        if said:
            plan.lines.append("%d made item%s, made again on your friend's PC from their own game" % (len(plain) + len(pictured), "" if len(plain) + len(pictured) == 1 else "s"))
    plan.counts["made"] = len(plain) + len(pictured)


def _add_video(plan, sc, vid):
    """A video editor project, with the clips Studio drew (scenes, music videos); video files from the PC, pictures and
    own music are offered separately, and their clips are taken out of the project if they don't go."""
    from studio import videoedit
    eds = videoedit.Edits(sc.root)
    d = eds._dir(vid)
    p = eds._read(d)
    base = "edits/%s/" % vid
    media = os.path.join(d, "media")
    vids, pics = {}, {}
    for c in videoedit.media_of(p):   # (8.45: the second of two pictures too)
        m = c.get("m")
        if not m:
            continue
        path = os.path.join(media, m)
        if not os.path.isfile(path):
            continue
        if c["kind"] in ("scene", "mv"):
            plan.add(base + "media/" + m, ("file", path))
            if c["kind"] == "scene":
                j = os.path.join(media, m[:-4] + ".json")
                if os.path.isfile(j):
                    plan.add(base + "media/" + m[:-4] + ".json", ("file", j))
        elif c["kind"] == "vid":
            vids[base + "media/" + m] = ("file", path)
        elif c["kind"] == "pic":
            pics[base + "media/" + m] = ("file", path)

    def without(kinds):
        def drop(entries):
            proj = json.loads(entries[base + "project.json"])
            proj["clips"] = [{k: v for k, v in c.items() if k != "pair" or v["kind"] not in kinds} for c in proj["clips"] if c["kind"] not in kinds]
            entries[base + "project.json"] = _dumps(videoedit.check_project(proj))
        return drop

    if any(str(s.get("src", "")).startswith("radio:") for s in p["sounds"]):   # (Phase 5, P9: never sent)
        p = dict(p, sounds=[s for s in p["sounds"] if not str(s.get("src", "")).startswith("radio:")])
        plan.left_out.append(RADIO_LEFT)
    plan.add(base + "project.json", _dumps(p))
    if vids:
        plan.offer("vid", "Include your own video files (%d)" % len(vids), vids, drop=without(("vid",)))
    if pics:
        plan.offer("pic", "Include your pictures (%d)" % len(pics), pics, drop=without(("pic",)))
    own = [s["src"][4:] for s in p["sounds"] if str(s.get("src", "")).startswith("own:")]
    if own:
        _offer_sounds(plan, sc, own)

        def no_own(entries):
            proj = json.loads(entries[base + "project.json"])
            proj["sounds"] = [s for s in proj["sounds"] if not str(s.get("src", "")).startswith("own:")]
            entries[base + "project.json"] = _dumps(videoedit.check_project(proj))
        plan.private["sounds"]["drop"].append(no_own)
    plan.lines.append("The video “%s”: %d clip%s" % (p["name"] or "Untitled video", len(p["clips"]), "" if len(p["clips"]) == 1 else "s"))
    plan.counts["videos"] = 1


def plan_for(sc, data_dir, kind, ids, made_rows=()):
    """The Plan for sharing these things (ids: photo Sim IDs, one scene ID or one video ID); made_rows: the
    made-items records of the items to share. ShareError with a plain reason."""
    ss = _ss()
    ids = [i for i in (ids or []) if isinstance(i, str) and ID.fullmatch(i)][:200]
    try:
        if kind == "photo":
            if not ids:
                raise share.ShareError("choose a made Sim first")
            got = _add_photo_sims(plan := Plan("photo", ""), sc, ids)
            if not got:
                raise share.ShareError("that Sim isn't there any more")
            plan.title = got[0]["name"] if len(got) == 1 else "%d made Sims" % len(got)
            return plan
        if kind == "scene":
            if len(ids) != 1:
                raise share.ShareError("choose one scene")
            plan = Plan("scene", "")
            doc = _add_scene(plan, sc, ids[0])
            plan.title = doc["name"] or "A scene"
            return plan
        if kind == "video":
            if len(ids) != 1:
                raise share.ShareError("choose one video")
            plan = Plan("video", "")
            _add_video(plan, sc, ids[0])
            plan.title = json.loads(plan.entries["edits/%s/project.json" % ids[0]])["name"] or "A video"
            return plan
        if kind == "made":
            if not made_rows:
                raise share.ShareError("choose a made item first")
            plan = Plan("made", "")
            _add_made(plan, data_dir, made_rows)
            if not plan.counts.get("made"):
                raise share.ShareError(plan.left_out[0][:1].lower() + plan.left_out[0][1:] if plan.left_out else "made items from before 7.92 can't be shared: make them again first")
            plan.title = str(made_rows[0].get("what") or "Made items")[:120] if len(made_rows) == 1 else "%d made items" % len(made_rows)
            return plan
        if kind == "lot":
            if len(ids) != 1:
                raise share.ShareError("choose one lot")
            got = ss.LotPlans(data_dir).get(ids[0])
            lot = got["lot"]
            plan = Plan("lot", lot["name"] or "My lot")
            plan.add("lotplans/%s.json" % ids[0], _dumps({"saved": got["saved"], "lot": lot}))
            plan.lines.append(_lot_line(lot))
            plan.counts = {"lots": 1}
            return plan
        if kind == "all":
            return plan_all(sc, data_dir)
    except (ss.Bad, ValueError, TypeError) as e:
        if isinstance(e, share.ShareError):
            raise
        raise share.ShareError(str(e)) from None
    raise share.ShareError("that isn't something Studio shares")


def _lot_line(lot):
    plan = lot.get("plan") or {}
    walls, things = len(plan.get("walls") or ()), len(plan.get("things") or ())
    return "The lot “%s”: a %s lot of %d by %d tiles%s" % (
        lot["name"] or "My lot", "community" if lot["kind"] == "community" else "home", lot["depth"], lot["width"],
        ", %d wall%s%s" % (walls, "" if walls == 1 else "s", ", %d door%s, window%s and thing%s" % ((things,) + ("" if things == 1 else "s",) * 3) if things else "") if walls else ", empty")


def _read_lot(s, name):
    """A shared lot read with the Lot maker's own checks: {"saved", "lot"}; ShareError if it isn't right."""
    doc = s.json(name)
    try:
        if not isinstance(doc, dict):
            raise ValueError
        return {"saved": float(doc.get("saved", 0)), "lot": _ss().LotPlans.check(doc.get("lot"))}
    except (_ss().Bad, ValueError, TypeError, OverflowError):
        raise share.ShareError("a lot in it isn't one the Lot maker can open") from None


# ---------------------------------------------------------------- Export all, and the daily copy
_ALL_PRIVATE = re.compile(r"(?:pictures|sounds|videos)/.*|edits/[0-9a-f]{16}/(?:media|made)/.*|musicvideos/[0-9a-f]{16}/(?:source\..*|made/.*)")


def plan_all(sc, data_dir, media=True, daily=False):
    """Everything Studio keeps (the files share.NAMES allows, under <data>/studio and the made-items record with its
    recipes). media: video files, photos, pictures and sounds, offered as one tick ("media"). daily: no video, at most
    DAILY_MAX in all, and nothing over 25 MB."""
    plan = Plan("all", "All my Studio work")
    root = sc.root
    total = 0
    if os.path.isdir(root):
        for d, subs, files in os.walk(root):
            rel = os.path.relpath(d, root).replace("\\", "/")
            if rel.split("/")[0] in ("removed", "bench", "incoming", "outgoing"):
                subs[:] = []
                continue
            for f in sorted(files):
                name = f if rel == "." else rel + "/" + f
                lim = share.limit_of(name)
                if lim is None or name.startswith("made/"):
                    continue
                path = os.path.join(d, f)
                n = _size(path)
                if n > lim:
                    continue
                if daily and (DAILY_SKIP.fullmatch(name) or n > 25_000_000 or total + n > DAILY_MAX):
                    continue
                total += n
                if _ALL_PRIVATE.fullmatch(name):
                    if media:
                        plan.offer("media", "Include video files, kept photos, pictures and sounds", {name: ("file", path)})
                else:
                    plan.add(name, ("file", path))
    import madefiles   # every game folder's record of made items (<data>/studio/games/<id>/made), as one file
    records = madefiles.every_record(data_dir)
    if records:
        raw = _dumps({"made": [r for rows in records.values() for r in rows], "games": records})
        if len(raw) <= share.limit_of("made/manifest.json"):
            plan.add("made/manifest.json", raw)
    recipes = []
    names = set()
    for place in recipe_places(data_dir):
        try:
            names |= set(os.listdir(place))
        except OSError:
            continue
    for f in sorted(names):
        if re.fullmatch(r"[0-9a-f]{64}\.json", f):
            r = recipe_of(data_dir, f[:64])
            if r:
                recipes.append(dict(r, sha256=f[:64]))
    if recipes:
        raw = _dumps(recipes)
        if len(raw) <= share.limit_of("made/recipes.json"):
            plan.add("made/recipes.json", raw)
    rows = _photo_rows(sc) if os.path.isfile(os.path.join(root, "photosims.json")) else {}
    try:
        scenes = len([f for f in os.listdir(os.path.join(root, "scenes")) if f.endswith(".json")])
    except OSError:
        scenes = 0
    try:
        vids = len([f for f in os.listdir(os.path.join(root, "edits")) if ID.fullmatch(f)])
    except OSError:
        vids = 0
    try:
        mvs = len([f for f in os.listdir(os.path.join(root, "musicvideos")) if ID.fullmatch(f)])
    except OSError:
        mvs = 0
    try:
        lots = len([f for f in os.listdir(os.path.join(root, "lotplans")) if re.fullmatch(r"[0-9a-f]{16}\.json", f)])
    except OSError:
        lots = 0
    plan.counts = {"scenes": scenes, "photo_sims": len(rows), "videos": vids, "music_videos": mvs, "made": len(recipes), "lots": lots}
    plan.lines.append("%d saved scene%s and %d made Sim%s, with your poses" % (scenes, "" if scenes == 1 else "s", len(rows), "" if len(rows) == 1 else "s"))
    if vids or mvs:
        plan.lines.append("%d video project%s and %d music video%s" % (vids, "" if vids == 1 else "s", mvs, "" if mvs == 1 else "s"))
    if lots:
        plan.lines.append("%d lot%s from the Lot maker" % (lots, "" if lots == 1 else "s"))
    if records:
        plan.lines.append("The record of the items you made, and how to make %d of them again" % len(recipes))
    return plan


# ---------------------------------------------------------------- making the file
def make_file(plan, include, out_dir, made_with, name_hint=None):
    """Write the plan into out_dir as one shared file. {"path", "name", "size", "left_out"}."""
    entries, left = plan.final(include)
    os.makedirs(out_dir, exist_ok=True)
    name = share.file_name(name_hint or plan.title)
    path = os.path.join(out_dir, name)
    got = share.write(path, plan.kind, plan.title, made_with, entries, needs=_unique(plan.needs), left_out=left, counts=plan.counts)
    return {"path": path, "name": name, "size": got["size"], "left_out": left}


def _unique(needs):
    out, seen = [], set()
    for n in needs:
        k = (n.get("what"), n.get("name"))
        if k not in seen:
            seen.add(k)
            out.append(n)
    return out


def daily_copy(sc, data_dir, folder, keep, made_with):
    """(phase 4.4) Studio's work beside the tracker's daily data copy: data/backups/studio-YYYY-MM-DD.s2tshare, in the
    sharing format, without video; the same days kept as the data copies (keep_copies). None if there's nothing to
    copy, or today's is made already."""
    import db
    if not os.path.isdir(sc.root) and not os.path.isdir(os.path.join(os.path.abspath(data_dir), "made")):
        return None
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, time.strftime("studio-%Y-%m-%d") + share.EXT)
    if os.path.exists(dest):
        return None
    plan = plan_all(sc, data_dir, media=True, daily=True)
    if not plan.entries and not plan.private:
        return None
    entries, left = plan.final(["media"])
    share.write(dest, "all", "Studio work, daily copy", made_with, entries, left_out=left, counts=plan.counts)
    olds = sorted(f[7:17] for f in os.listdir(folder) if re.fullmatch(r"studio-\d{4}-\d{2}-\d{2}\.s2tshare", f))
    kept = set(db.keep_copies(["tracker-%s.db" % d for d in olds], keep))
    for d in olds:
        if "tracker-%s.db" % d not in kept:
            try:
                os.remove(os.path.join(folder, "studio-%s%s" % (d, share.EXT)))
            except OSError:
                pass
    return dest


# ---------------------------------------------------------------- opening a shared file
def preview(s, have_custom=None, sc=None):
    """What opening the shared file `s` (share.Shared, already checked) would add, and what this PC lacks:
    {"kind", "title", "made_with", "made", "adds": [lines], "missing": [lines], "made_items": n, "left_out": [lines]}.
    have_custom(guid) -> bool|None says whether a custom item is on this PC (None: can't tell yet)."""
    adds, missing = [], []
    photos = _read_photo_sims(s)
    if photos:
        adds.append("%d made Sim%s: %s" % (len(photos), "" if len(photos) == 1 else "s", ", ".join(x["name"] for x in photos[:8])))
        rows = {x.get("id"): x.get("shape") for x in s.json("photosims.json", []) if isinstance(x, dict)}
        for x in [x for x in photos if rows.get(x["id"]) and not x.get("shape")][:8]:   # (N2)
            missing.append("%s's own face shape: the nearest the sliders make is used" % x["name"])
    scenes = s.names("scenes/")
    for n in scenes[:20]:
        doc = _read_scene(s, n)
        adds.append("The scene “%s”" % (doc["name"] or "Untitled scene"))
        game = [r["name"] or "a Sim" for r in doc["sims"] if not r.get("photo") and not r.get("kid")]
        if game and s.kind != "all":
            missing.append("Sims from your friend's neighbourhood (%s): they're shown only in a neighbourhood that has them, "
                           "such as the same premade one; otherwise the scene leaves them out" % ", ".join(game[:6]))
    if len(scenes) > 20:
        adds.append("and %d more scenes" % (len(scenes) - 20))
    vids = sorted({n.split("/")[1] for n in s.names("edits/")})
    for v in vids[:20]:
        p = _read_project(s, v)
        adds.append("The video “%s”" % (p["name"] or "Untitled video"))
    mvs = sorted({n.split("/")[1] for n in s.names("musicvideos/")})
    if mvs:
        adds.append("%d music video%s" % (len(mvs), "" if len(mvs) == 1 else "s"))
    if "poses.json" in s.files:
        adds.append("Saved poses")
    lots = s.names("lotplans/")
    for n in lots[:20]:
        adds.append(_lot_line(_read_lot(s, n)["lot"]) + ", for the Lot maker")
    if len(lots) > 20:
        adds.append("and %d more lots" % (len(lots) - 20))
    if lots and s.kind != "all":
        missing.append("Walls, floors, doors, windows and things from packs or custom content you haven't got: when you "
                       "carry on with the lot, the Lot maker uses your chosen walls and floors instead and leaves the rest off")
    recipes = _read_recipes(s)
    if s.kind == "all" and "made/manifest.json" in s.files:
        adds.append("The record of made items (kept for reference)")
    if have_custom is not None:
        for n in s.manifest["needs"]:
            if MADE_PART.fullmatch(n["name"] or ""):   # (917)
                if have_custom(n["name"]) is False:
                    missing.append("A %s your friend has: one of the game's is worn instead, unless they send you that too" % (n["what"] or "custom item"))
                continue
            got = have_custom(n["name"]) if re.fullmatch(r"[0-9a-fA-Fx]{8,40}|[0-9a-f-]{36}", n["name"] or "") else None
            if got is False:
                missing.append("A %s your friend has (ID %s): the closest of yours is used" % (n["what"] or "custom item", n["name"]))
    return {"kind": s.kind, "title": s.manifest["title"], "made_with": s.manifest["made_with"], "made": s.manifest["made"],
            "adds": adds, "missing": missing, "made_items": len(recipes),
            "made_words": [r.get("what") or ("%s colour “%s”" % (r["kind"], r["name"])) for r in recipes[:20]],
            "left_out": s.manifest["left_out"][:20]}


def _read_photo_sims(s):
    ss = _ss()
    rows = s.json("photosims.json", [])
    if not isinstance(rows, list) or len(rows) > ss.Scenes.MAX_PHOTO_SIMS:
        raise share.ShareError("the made Sims in it can't be read")
    out = []
    for x in rows:
        if not isinstance(x, dict) or not ID.fullmatch(str(x.get("id", ""))):
            raise share.ShareError("the made Sims in it can't be read")
        try:
            spec = dict(ss._photo_spec(x), id=x["id"], made=int(x.get("made") or 0) if type(x.get("made")) is int else 0)
        except (ss.Bad, ValueError, TypeError):
            raise share.ShareError("a made Sim in it is damaged") from None
        if spec.get("photo") and "pictures/%s.jpg" % spec["photo"] not in s.files:
            spec.pop("photo")
        if spec.get("shape"):   # (N2)
            name = "shapes/%s.face" % spec["shape"]
            if name not in s.files:
                spec.pop("shape")   # (the sliders' nearest; preview says so)
            else:
                try:
                    ss.read_shape(s.data(name), spec["shape"])
                except ss.Bad:
                    raise share.ShareError("a made Sim in it is damaged") from None
        out.append(spec)
    return out


def _read_scene(s, name):
    ss = _ss()
    doc = s.json(name)
    if not isinstance(doc, dict):
        raise share.ShareError("a scene in it can't be read")
    try:
        return ss.check_scene(doc.get("scene"))
    except (ss.Bad, ValueError, TypeError, OverflowError) as e:
        raise share.ShareError("a scene in it can't be read (%s)" % e) from None


def _read_project(s, vid):
    from studio import videoedit
    try:
        return videoedit.check_project(s.json("edits/%s/project.json" % vid))
    except (videoedit.EditError, ValueError, TypeError) as e:
        raise share.ShareError("a video in it can't be read (%s)" % e) from None


def _read_recipes(s):
    rows = s.json("made/recipes.json", [])
    if not isinstance(rows, list) or len(rows) > 2000:
        raise share.ShareError("the made items in it can't be read")
    out = []
    for r in rows:
        if isinstance(r, dict):
            r = {k: v for k, v in r.items() if k != "sha256"}
        out.append(check_recipe(r))
    return out


def check_contents(s):
    """Every list in the shared file read with Studio's own checks (photo Sims, scenes, videos, poses, sounds, made
    items, pictures and video headers); ShareError on the first that isn't right."""
    from studio import sound, videoedit
    ss = _ss()
    _read_photo_sims(s)
    for n in s.names("scenes/"):
        _read_scene(s, n)
    for v in sorted({n.split("/")[1] for n in s.names("edits/")}):
        if "edits/%s/project.json" % v not in s.files:
            raise share.ShareError("a video in it has no plan")
        _read_project(s, v)
        for n in s.names("edits/%s/media/" % v):
            if n.endswith(".json"):
                doc = s.json(n)
                try:
                    ss.check_scene((doc or {}).get("scene") if isinstance(doc, dict) and "scene" in doc else doc)
                except (ss.Bad, ValueError, TypeError, OverflowError):
                    raise share.ShareError("a clip's scene in it can't be read") from None
    for m in sorted({n.split("/")[1] for n in s.names("musicvideos/")}):
        if "musicvideos/%s/project.json" % m not in s.files:
            raise share.ShareError("a music video in it has no plan")
        if not isinstance(s.json("musicvideos/%s/project.json" % m), dict):
            raise share.ShareError("a music video in it can't be read")
        _read_music_video(s, m)
    _read_recipes(s)
    for n in s.names("lotplans/"):
        _read_lot(s, n)
    snd = s.json("sounds.json", [])
    if not isinstance(snd, list) or len(snd) > ss.Scenes.MAX_SOUNDS:
        raise share.ShareError("the sounds in it can't be read")
    for x in snd:
        if not isinstance(x, dict) or not ID.fullmatch(str(x.get("id", ""))) or x.get("ext") not in SOUND_EXT:
            raise share.ShareError("the sounds in it can't be read")
    for n in s.names("sounds/"):
        head = s.data(n)[:16]
        if len(head) < 12 or not any(test(head) for _, _, test in sound.OWN_TYPES):
            raise share.ShareError("a sound in it isn't one Studio plays")
    for n in s.names("shapes/"):
        try:
            ss.read_shape(s.data(n), n[7:23])
        except ss.Bad:
            raise share.ShareError("a made Sim in it is damaged") from None
    for n in s.names("pictures/"):
        raw = s.data(n)
        if not raw.startswith(bytes((0xFF, 0xD8, 0xFF))):
            raise share.ShareError("a picture in it isn't a picture")
    for n in [x for x in s.files if re.fullmatch(r".*\.(?:mp4)", x)]:
        head = next(s._stream(n), b"")[:12]
        if head[4:8] != b"ftyp":
            raise share.ShareError("a video in it isn't a video")
    for n in [x for x in s.files if x.endswith(".webm") and not x.startswith("sounds/")]:
        if next(s._stream(n), b"")[:4] != bytes((0x1A, 0x45, 0xDF, 0xA3)):
            raise share.ShareError("a video in it isn't a video")
    for n in [x for x in s.files if x.endswith(".png")]:
        if not s.data(n).startswith(b"\x89PNG\r\n\x1a\n"):
            raise share.ShareError("a picture in it isn't a picture")
    for n in ("poses.json", "kept.json"):
        if n in s.files and not isinstance(s.json(n), (dict, list)):
            raise share.ShareError("a list in it can't be read")
    return True


def _read_music_video(s, m):
    """A music video's plan and parts read with the checks musicvideo.save and save_part use (plain data, sizes): they
    were copied in unread, so a broken part slowed or broke the editor each time it opened (readiness review)."""
    from studio import musicvideo as mv
    for n in ["musicvideos/%s/project.json" % m] + s.names("musicvideos/%s/parts/" % m):
        cap = mv.MAX_PROJECT if n.endswith("project.json") else mv.MAX_PART
        doc = s.json(n)
        if s.files[n][0] > cap or not isinstance(doc, dict) or not mv.shape_ok(doc):
            raise share.ShareError("a music video in it can't be read")


class NoRoom(Exception):
    """Not enough free disk space for what a shared file holds (said in full, as savebackup.check_space words it)."""


def _room_for(s, sc, data_dir):
    """Before anything is written: the disk space for everything in the file (leaving the 1 GB The Sims 2 needs to save,
    rule SV3), and the counts that would stop it part way (photo Sims, scenes, lots) or push the player's own out of
    their list (sounds, made items a friend shared: audit 20 Dec), so a file that can't go in adds nothing rather than
    half of itself (readiness review)."""
    import savebackup
    ss = _ss()
    try:
        savebackup.check_space(sc.root, sum(size for size, _ in s.files.values()), "these Studio files")
    except ValueError as e:
        raise NoRoom(str(e)) from None
    photos = _read_photo_sims(s)
    if photos:
        have = sc._photo_file(strict=True)
        ids = {x.get("id") for x in have if isinstance(x, dict)}
        if len(have) + len([x for x in photos if x["id"] not in ids]) > sc.MAX_PHOTO_SIMS:
            raise share.ShareError("there would be more than %d made Sims; remove some first" % sc.MAX_PHOTO_SIMS)
    scenes = s.names("scenes/")
    if scenes and os.path.isdir(sc.dir):
        if len([f for f in os.listdir(sc.dir) if f.endswith(".json")]) + len(scenes) > ss.MAX_SCENES:
            raise share.ShareError("there would be more than %d saved scenes; delete some first" % ss.MAX_SCENES)
    snd = s.json("sounds.json", []) or []
    if snd:
        ids = {x["id"] for x in sc.sounds(strict=True)["sounds"]}
        more = {x["id"] for x in snd if x["id"] not in ids and "sounds/%s.%s" % (x["id"], x["ext"]) in s.files}
        if len(ids) + len(more) > sc.MAX_SOUNDS:
            raise share.ShareError("there would be more than %d of your own sounds; remove some first" % sc.MAX_SOUNDS)
    recipes = _read_recipes(s)
    if recipes:
        have = shared_made(sc, strict=True)
        seen = {json.dumps(x["recipe"], sort_keys=True) for x in have}
        if len(have) + len({json.dumps(r, sort_keys=True) for r in recipes} - seen) > MAX_SHARED_MADE:
            raise share.ShareError("there would be more than %d made items from friends; put in or remove some first" % MAX_SHARED_MADE)
    lots = s.names("lotplans/")
    if lots:
        store = ss.LotPlans(data_dir)
        have = {f[:16] for f in os.listdir(store.dir) if re.fullmatch(r"[0-9a-f]{16}\.json", f)} if os.path.isdir(store.dir) else set()
        if len(have | {n[9:25] for n in lots}) > ss.MAX_LOT_PLANS:
            raise share.ShareError("there would be more than %d lots in the Lot maker; delete some first" % ss.MAX_LOT_PLANS)


def _new_id(taken):
    while True:
        x = secrets.token_hex(8)
        if x not in taken:
            return x


def _kept_entry(k):
    """(audit of 8.47, item 13) One kept picture of a shared file in the form Scenes.keep writes, or None: its fields go
    into the page of each Sim in it."""
    guids, made = (k.get("guids"), k.get("made")) if isinstance(k, dict) else (None, None)
    if not isinstance(guids, list) or not isinstance(k.get("id"), str) or not ID.fullmatch(k["id"]):
        return None
    if not 0 < len(guids) <= 64 or not all(isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g) for g in guids):
        return None
    hood, scene = k.get("hood"), k.get("scene")
    if not isinstance(hood, str) or len(hood) > 200 or re.search(r"[\x00-\x1f]", hood):
        return None
    return {"id": k["id"], "guids": guids, "hood": hood, "made": made if type(made) is int and 0 <= made < 1 << 40 else 0,
            **({"scene": scene} if isinstance(scene, str) and ID.fullmatch(scene) else {})}


def add_to_studio(s, sc, data_dir, hood=""):
    """Everything in the shared file added to this Studio (s: share.Shared, checked, with check_contents passed):
    only what isn't there already; an ID taken by something different gets a new one, and what names it is changed to
    match. hood: the neighbourhood a shared scene opens in (the receiver's). {"added": [lines], "made": n}."""
    ss = _ss()
    added = []
    root = sc.root
    os.makedirs(root, exist_ok=True)
    _room_for(s, sc, data_dir)
    remap = {}
    # pictures, sounds and copied-from videos are named by their content's hash (or are the sender's own ID for a
    # video): one already here is the same file
    for n in s.names("pictures/") + s.names("videos/") + s.names("shapes/"):   # (shapes: N2, each read through by check_contents)
        dest = os.path.join(root, *n.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not os.path.exists(dest):
            s.copy_to(n, dest)
    snd = s.json("sounds.json", []) or []
    if snd:
        with ss._lock:
            have = sc.sounds(strict=True)["sounds"]
            ids = {x["id"] for x in have}
            new = []
            for x in snd:
                path = os.path.join(root, "sounds", "%s.%s" % (x["id"], x["ext"]))
                name = "sounds/%s.%s" % (x["id"], x["ext"])
                if x["id"] in ids or name not in s.files:
                    continue
                os.makedirs(os.path.dirname(path), exist_ok=True)
                if not os.path.exists(path):
                    s.copy_to(name, path)
                new.append({"id": x["id"], "name": re.sub(r"[\x00-\x1f\x7f]", "", str(x.get("name") or ""))[:80] or "A sound", "ext": x["ext"], "made": int(time.time())})
            if new:
                safefile.write_json(sc._sounds_path(), (new + have)[:sc.MAX_SOUNDS])
                added.append("%d sound%s" % (len(new), "" if len(new) == 1 else "s"))
    photos = _read_photo_sims(s)
    if photos:
        with ss._lock:
            have = sc._photo_file(strict=True)
            by_id = {x.get("id"): x for x in have if isinstance(x, dict)}
            new = []
            for x in photos:
                old = by_id.get(x["id"])
                if old is not None:
                    try:
                        same = ss._photo_spec(old) == ss._photo_spec(x)
                    except (ss.Bad, ValueError, TypeError):
                        same = False
                    if same:
                        continue
                    remap[x["id"]] = _new_id(set(by_id) | set(remap.values()))
                    x = dict(x, id=remap[x["id"]])
                new.append(dict(x, made=int(time.time())))
            if len(have) + len(new) > sc.MAX_PHOTO_SIMS:
                raise share.ShareError("there would be more than %d made Sims; remove some first" % sc.MAX_PHOTO_SIMS)
            if new:
                safefile.write_json(os.path.join(root, "photosims.json"), new + have)
                added.append("%d made Sim%s" % (len(new), "" if len(new) == 1 else "s"))
    scenes = s.names("scenes/")
    if scenes:
        n_new = 0
        with ss._lock:
            os.makedirs(sc.dir, exist_ok=True)
            have = [f for f in os.listdir(sc.dir) if f.endswith(".json")]
            if len(have) + len(scenes) > ss.MAX_SCENES:
                raise share.ShareError("there would be more than %d saved scenes; delete some first" % ss.MAX_SCENES)
            for n in scenes:
                sid = n[7:23]
                doc = _read_scene(s, n)
                raw = json.dumps(doc, ensure_ascii=False)
                for a, b in remap.items():
                    raw = raw.replace('"%s"' % a, '"%s"' % b)
                doc = json.loads(raw)
                if s.kind != "all":
                    doc["hood"] = hood if isinstance(hood, str) else ""
                doc = ss.check_scene(doc)
                path = os.path.join(sc.dir, sid + ".json")
                if os.path.exists(path):
                    try:
                        if sc.get(sid)["scene"] == doc:
                            continue
                    except ss.Bad:
                        pass
                    sid = _new_id({f[:16] for f in os.listdir(sc.dir)})
                    path = os.path.join(sc.dir, sid + ".json")
                safefile.write_json(path, {"saved": time.time(), "scene": doc}, ensure_ascii=False, separators=(",", ":"))
                n_new += 1
        if n_new:
            added.append("%d scene%s" % (n_new, "" if n_new == 1 else "s"))
    for part, label in (("edits", "video"), ("musicvideos", "music video")):
        n_new = 0
        for vid in sorted({n.split("/")[1] for n in s.names(part + "/")}):
            dest_root = os.path.join(root, part)
            os.makedirs(dest_root, exist_ok=True)
            new = vid
            if os.path.exists(os.path.join(dest_root, vid)):
                if s.kind == "all":
                    continue   # (Export all opened again: the one here is kept)
                new = _new_id(set(os.listdir(dest_root)))
            tmp = os.path.join(dest_root, "%s.%s.part" % (new, secrets.token_hex(3)))
            try:
                for n in s.names("%s/%s/" % (part, vid)):
                    dest = os.path.join(tmp, *n.split("/")[2:])
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    s.copy_to(n, dest)
                if part == "edits":
                    os.makedirs(os.path.join(tmp, "media"), exist_ok=True)
                os.replace(tmp, os.path.join(dest_root, new))
            finally:
                if os.path.exists(tmp):
                    shutil.rmtree(tmp, ignore_errors=True)
            n_new += 1
        if n_new:
            added.append("%d %s%s" % (n_new, label, "" if n_new == 1 else "s"))
    if "poses.json" in s.files:
        got = s.json("poses.json")
        poses = got.get("poses") if isinstance(got, dict) else None
        if isinstance(poses, list):
            with ss._lock:
                mine = sc.poses()
                if not mine.get("error"):
                    have = mine["poses"]
                    ids = {p["id"] for p in have}
                    new = []
                    for p in poses:
                        try:
                            p = sc._check_pose(p)
                        except (ss.Bad, TypeError, ValueError, OverflowError):
                            continue
                        if p["id"] not in ids:
                            new.append(p)
                    new = new[:max(0, sc.MAX_POSES - len(have))]
                    if new:
                        safefile.write_json(sc._poses_path(), {"poses": have + new}, ensure_ascii=False, separators=(",", ":"))
                        added.append("%d pose%s" % (len(new), "" if len(new) == 1 else "s"))
    if "kept.json" in s.files:
        got = s.json("kept.json")
        if isinstance(got, list):
            with ss._lock:
                try:
                    have = sc._list_file(sc._kept_path(), "the kept pictures", True)
                except ss.Bad:
                    have = None
                if have is not None:
                    seen = {json.dumps(k, sort_keys=True) for k in have}
                    new = [k for k in (_kept_entry(k) for k in got) if k
                           and json.dumps(k, sort_keys=True) not in seen][:max(0, sc.MAX_KEPT - len(have))]
                    if new:
                        safefile.write_json(sc._kept_path(), have + new)
    lots = s.names("lotplans/")
    if lots:
        n_new = 0
        store = ss.LotPlans(data_dir)
        with ss._lock:
            os.makedirs(store.dir, exist_ok=True)
            have = {f[:16] for f in os.listdir(store.dir) if re.fullmatch(r"[0-9a-f]{16}\.json", f)}
            if len(have | {n[9:25] for n in lots}) > ss.MAX_LOT_PLANS:
                raise share.ShareError("there would be more than %d lots in the Lot maker; delete some first" % ss.MAX_LOT_PLANS)
            kept = []   # (each kept lot as it is: the same lot already here, under any ID, isn't added again)
            for k in sorted(have):
                try:
                    kept.append(store.get(k)["lot"])
                except ss.Bad:
                    pass
            for n in lots:
                pid, got = n[9:25], _read_lot(s, n)
                if got["lot"] in kept:
                    continue
                if pid in have:
                    pid = _new_id(have)
                safefile.write_json(store._path(pid), {"saved": time.time(), "lot": got["lot"]}, ensure_ascii=False, separators=(",", ":"))
                have.add(pid)
                kept.append(got["lot"])
                n_new += 1
        if n_new:
            added.append("%d lot%s, in the Lot maker's Lots you're making" % (n_new, "" if n_new == 1 else "s"))
    if "made/manifest.json" in s.files:   # (Export all: the record as it was, for reference; this PC's own isn't touched)
        keep = os.path.join(root, "imported")
        os.makedirs(keep, exist_ok=True)
        s.copy_to("made/manifest.json", os.path.join(keep, "made-record-%s-%s.json" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(2))))
    recipes = _read_recipes(s)
    n_made = add_shared_made(sc, recipes, s.manifest["title"]) if recipes else 0
    if n_made:
        added.append("%d made item%s, waiting in Make for the game" % (n_made, "" if n_made == 1 else "s"))
    return {"added": added, "made": n_made}


# ---------------------------------------------------------------- made items from shares, waiting for the player
def _shared_path(sc):
    return os.path.join(sc.root, SHARED_MADE)


def shared_made(sc, strict=False):
    """[{id, from, added, recipe, done?}] newest first; one that can't be read is left out of the list."""
    got = sc._list_file(_shared_path(sc), "the made items from shared files", strict)
    out = []
    for x in got:
        try:
            if isinstance(x, dict) and ID.fullmatch(str(x.get("id", ""))):
                out.append({"id": x["id"], "from": str(x.get("from") or "")[:120], "added": int(x.get("added") or 0),
                            "recipe": check_recipe(x.get("recipe")), **({"done": str(x["done"])[:160]} if x.get("done") else {})})
        except (share.ShareError, ValueError, TypeError):
            continue
    return out


def add_shared_made(sc, recipes, source):
    ss = _ss()
    with ss._lock:
        have = shared_made(sc, strict=True)
        seen = {json.dumps(x["recipe"], sort_keys=True) for x in have}
        new = []
        for r in recipes:
            k = json.dumps(r, sort_keys=True)
            if k in seen:
                continue
            seen.add(k)
            new.append({"id": _new_id({x["id"] for x in have + new}), "from": str(source or "")[:120], "added": int(time.time()), "recipe": r})
        if new:
            os.makedirs(sc.root, exist_ok=True)
            safefile.write_json(_shared_path(sc), (new + have)[:MAX_SHARED_MADE], ensure_ascii=False)
    return len(new)


def mark_shared_made(sc, sid, done=None, remove=False):
    ss = _ss()
    with ss._lock:
        have = shared_made(sc, strict=True)
        if not any(x["id"] == sid for x in have):
            raise share.ShareError("that made item isn't waiting any more")
        if remove:
            have = [x for x in have if x["id"] != sid]
        else:
            for x in have:
                if x["id"] == sid:
                    if done:
                        x["done"] = done
                    else:
                        x.pop("done", None)
        safefile.write_json(_shared_path(sc), have, ensure_ascii=False)
