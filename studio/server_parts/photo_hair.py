# Sims 2 Tracker Studio's server: hair made from a photo (29 Dec 2026; studio/hairkit.py runs the hair maker, studio/madehair.py packs what it makes).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.
# The page reads the photo itself (where the face and the hair are) and sends a square of it round the head; nothing leaves this PC.

PHOTO_HAIR_IN_GAME = True    # (on since its Legacy sittings, 29 and 30 Dec 2026, on the owner's yes)
PHOTO_HAIR_KINDS = ("straight", "wavy", "curly", "tight", "afro", "braids")
PHOTO_HAIR_SIDE = 1024
PHOTO_HAIR_PICTURES = {"photo": 3_000_000, "hair": 1_500_000, "what": 500_000}
_hair_kits = {}


def _hair_kit(sc):
    from studio import hairkit
    with _lock:
        if sc.root not in _hair_kits:
            _hair_kits[sc.root] = hairkit.Kit(sc.root)
        return _hair_kits[sc.root]


def photo_hair_info(h, sc, qs):
    """{"kit" (hairkit's state), "job", "tested"}: what the panel shows, and follows while something runs."""
    kit = _hair_kit(sc)
    job = kit.status()
    if job.get("state") == "error":                                            # (2328: said once, to whichever page asks first; a finished one waits for its picture to be shown)
        kit.shown(job.get("job"))
    return {"kit": kit.state(), "job": job, "tested": PHOTO_HAIR_IN_GAME}


def _nothing_more(body):
    if body:
        raise Bad("bad request")


def photo_hair_get(h, sc, body):
    """The player's click, after the panel's words on it: the hair maker from the tracker's own GitHub release."""
    _nothing_more(body)
    return _hair_kit_do(sc, lambda k: {"getting": k.get()}, "get the hair maker")


def photo_hair_stop_get(h, sc, body):
    _nothing_more(body)
    return _hair_kit(sc).stop_getting()


def photo_hair_remove(h, sc, body):
    _nothing_more(body)
    return _hair_kit_do(sc, lambda k: k.remove(), "remove it")


def _hair_kit_do(sc, do, doing):
    from studio import hairkit
    try:
        return do(_hair_kit(sc))
    except hairkit.KitError as e:
        text = str(e)
        return {"error": text if text[:1].isupper() else "Couldn't %s: %s." % (doing, text)}
    except OSError as e:
        log.warning("Studio: the hair maker: %r", e)
        return {"error": "Couldn't %s: its files couldn't be read or kept. Try again." % doing}


def _photo_hair_picture(text, name):
    """One of the page's pictures: a PNG of the size every one has. Bad for anything its page never sends."""
    if not isinstance(text, str) or len(text) > PHOTO_HAIR_PICTURES[name] * 4 // 3 + 64:
        raise Bad("bad request")
    try:
        raw = base64.b64decode(text.partition(",")[2] if text.startswith("data:image/png;base64,") else text, validate=True)
    except ValueError:
        raise Bad("bad request") from None
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or len(raw) < 60 or struct.unpack_from(">2I", raw, 16) != (PHOTO_HAIR_SIDE,) * 2:
        raise Bad("bad request")
    return raw


def _photo_hair_asked(body):
    """hair_make's job from a request, Bad for one its page never sends."""
    from studio import madehair
    sex, kind, up, share, marks = (body.get(k) for k in ("sex", "kind", "up", "share", "marks"))

    def number(x, lo, hi):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and lo <= x <= hi
    if type(sex) is not int or sex not in (1, 2) or kind not in PHOTO_HAIR_KINDS or not isinstance(up, bool) or type(body.get("processor", False)) is not bool \
            or not (isinstance(marks, list) and len(marks) == 5 and all(isinstance(p, list) and len(p) == 2 and all(number(x, 0, PHOTO_HAIR_SIDE) for x in p) for p in marks)) \
            or not (share is None or isinstance(share, list) and len(share) == len(PHOTO_HAIR_KINDS) and all(number(x, 0, 1) for x in share)):
        raise Bad("bad request")
    return {"sex": sex, "kind": kind, "up": up, "share": share, "marks": marks, "ages": list(madehair.AGES[sex]), "seed": 42}


def photo_hair_start(h, sc, body):
    """Starts making a hair: {"job"}. again: an earlier one of the same photo, when only the kind of hair was changed."""
    from studio import cc_check, madehair
    spec = _photo_hair_asked(body)
    again = body.get("again")
    if again is not None and not isinstance(again, str):
        raise Bad("bad request")
    pictures = {name + ".png": _photo_hair_picture(body.get(name), name) for name in PHOTO_HAIR_PICTURES}
    got = _make_ready(h, sc, body.get("hood", ""), "make the hair")
    if isinstance(got, dict):
        return got
    planner, install, _made = got
    kit = _hair_kit(sc)
    try:
        game = madehair.keep_game_files(_hair_source(planner, install), planner._hair_db(), os.path.join(kit.work, "game-%s.json" % hashlib.sha256(os.path.normcase(install).encode("utf-8", "replace")).hexdigest()[:8]))
    except (madehair.HairError, cc_check.Bad) as e:
        return {"error": "Couldn't make the hair: %s." % e}
    return _hair_kit_do(sc, lambda k: k.start(spec, pictures, game, again, body.get("processor") is True), "make the hair")


def photo_hair_cancel(h, sc, body):
    _nothing_more(body)
    return _hair_kit(sc).cancel()


def photo_hair_view(h, sc, qs):
    """{"png"}: a finished hair on a Sim's head, from four sides."""
    from studio import hairkit
    kit, job = _hair_kit(sc), qs.get("job", [""])[0]
    try:
        with open(os.path.join(kit.folder(job), "view.png"), "rb") as f:
            png = base64.b64encode(f.read()).decode()
        kit.shown(job)
        return {"png": "data:image/png;base64," + png}
    except (OSError, hairkit.KitError):
        return {"error": "Couldn't show it: that hair isn't here any more."}


def _photo_hair_made(h, sc, body, doing):
    """(MadeFolder, the checker's world, madehair.build's answer, title) or {"error"}."""
    from studio import cc_check, dbpf_write, hairkit, madehair
    if not isinstance(body.get("job"), str) or not isinstance(body.get("name", ""), str):
        raise Bad("bad request")
    got = _make_ready(h, sc, body.get("hood", ""), doing)
    if isinstance(got, dict):
        return got
    planner, install, made = got
    title = _make_title(body, "hairstyles")
    try:
        folder = _hair_kit(sc).folder(body["job"])
        with open(os.path.join(folder, "job.json"), encoding="utf-8") as f:
            sex = json.load(f)["sex"]
        read = madehair.read_made(folder)
        world = _saved_sim_world(install, made.downloads)

        def fits(res, copied):
            one = world.for_one_check()
            one.add_copied(copied)
            return cc_check.check(dbpf_write.package_bytes(res), one).ok
        res = madehair.build(_hair_source(planner, install), planner._hair_db(), read, sex, title, body["job"], fits,
                             lambda t, g, i, i2: bool(world.clash(t, i)) and world.has(t, g, i, i2) in (None, "game"))   # (not this very hair, already in Downloads: Put says so)
    except (madehair.HairError, hairkit.KitError) as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    except (OSError, ValueError, KeyError) as e:
        log.warning("Studio: a made hair couldn't be read: %r", e)
        return {"error": "Couldn't %s: what the hair maker made can't be read. Make it again." % doing}
    world.add_copied(res["copied"])
    return made, world, res, title


def photo_hair_check(h, sc, body):
    """The Check only button: put together and checked as Put in the game would, not saved."""
    from studio import cc_check, dbpf_write
    got = _photo_hair_made(h, sc, body, "check it")
    if isinstance(got, dict):
        return got
    _, world, res, title = got
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, world)
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "ages": res["ages"], "colour": res["tone"], "triangles": res["triangles"], **_plain_words(body, title)}


def photo_hair_put(h, sc, body):
    """Put in the game: put together, checked twice and saved into Downloads by MadeFolder.save, recorded, with Undo."""
    from studio import dbpf_write
    if not isinstance(body.get("job"), str) or not isinstance(body.get("name", ""), str):
        raise Bad("bad request")
    if not PHOTO_HAIR_IN_GAME:
        return {"error": "Couldn't put it in the game: hair from a photo waits for its test in the game first."}
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    got = _photo_hair_made(h, sc, body, "put it in the game")
    if isinstance(got, dict):
        return got
    made, world, res, title = got
    if _same_there(made, res):
        return {"error": SAME_THERE}
    raw = dbpf_write.package_bytes(res["resources"])
    first = stem = _file_stem(title, "hairstyle")
    n = 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "%s %d" % (first, n), n + 1
    try:
        rec = made.save(stem, raw, world, "the hairstyle “%s”" % title, kind="hairstyle", uses=("PHOTO_HAIR_IN_GAME",))
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    _photo_hair_note(os.path.dirname(made.home), rec["sha256"], res["from"])
    return {"file": rec["file"], "kind": "hairstyle", "size": len(raw), "part": res["part"], "colour": res["tone"], "ages": res["ages"], **_plain_words(body, title)}


def _photo_hair_note(data, sha, keys=None):
    """The game's hair parts a made hair was copied from, kept or (keys None) read back, so Put it back can check it again. None if there's no note."""
    path = os.path.join(data, "made", "photohair", "%s.json" % sha)
    try:
        if keys is not None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            safefile.write_json(path, {"keys": keys})
            return keys
        with open(path, encoding="utf-8") as f:
            got = json.load(f)["keys"]
        return got if isinstance(got, list) and 1 <= len(got) <= 8 and all(isinstance(k, str) and PART_KEY.fullmatch(k) for k in got) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _photo_hair_world(h, install, world, keys):
    """The checker's world with the game's files a made hair was copied from, or {"error"}."""
    from studio import hairstyles
    src = _hair_source(h._get_planner(), install)
    for key in keys:
        try:
            ch = hairstyles.chain(src, key)
        except hairstyles.HairstyleError as e:
            return {"error": "Couldn't put it back: %s." % e}
        world.add_copied([ch["cres"]] + ch["nodes"])
    return world


PHOTO_HAIR_ROUTES = {"/api/studio/photohair/get": photo_hair_get, "/api/studio/photohair/stopget": photo_hair_stop_get, "/api/studio/photohair/remove": photo_hair_remove,
                     "/api/studio/photohair/start": photo_hair_start, "/api/studio/photohair/cancel": photo_hair_cancel,
                     "/api/studio/photohair/check": photo_hair_check, "/api/studio/photohair/put": photo_hair_put}
