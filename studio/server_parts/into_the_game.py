# Sims 2 Tracker Studio's server: voices, closer custom content online, photo Sims and songs into the game.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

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
        return {"error": "Couldn't name the game's voices: %s. Try again." % why(e)}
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
            _model_job.update(state="error", error="Couldn't get the model: something unexpected stopped it (the details are in the tracker's log). Try again.")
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
    made = dbpf_write.MadeFolder(discovery.downloads_of(game), os.path.join(sc.root, "games", gid), _game_running, os.path.dirname(sc.root))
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
        had, kept, added = _saved_world["key"], _saved_world["world"], _saved_world.get("added")
        if had == key and kept is not None and kept.added == added:
            return kept.for_one_check()
        # (audit of 8.47, item 34) nothing changed but packages added to Downloads (by the tracker's own save, usually): only
        # those are read, not the game's 1,700 again. What a save noted must still be there as it was written: after an
        # Undo the world is made again
        if kept is not None and had and had[:3] == key[:3] and set(had[3]) <= set(key[3]) and hasattr(kept, "wrote"):
            there, before = {(os.path.normcase(p), *x) for p, *x in key[3]}, set(had[3])
            new = [x[0] for x in key[3] if x not in before]
            if len(new) <= 100 and (kept.wrote or kept.added == added) and all(w in there for w in kept.wrote) and kept.add_files(new, downloads):
                kept.wrote.clear()
                _saved_world.update(key=key, added=kept.added)
                return kept.for_one_check()
        _saved_world.update(key=None, world=None)   # (let go of first: two at once took twice the memory)
    world = cc_check.World.from_install(pkgs, downloads if os.path.isdir(downloads) else "")
    if world.game_read and world.premade_parts and not world.game_unreadable and not world.downloads_unreadable:
        with _lock:
            _saved_world.update(key=key, world=world, added=world.added)
        return world.for_one_check()
    return world


BOTTOM_IN_GAME = True   # (O2: a photo Sim's chosen bottom written with their top. The saved Sim's layout is the same as with
#                          the one the tracker picks. Seen in the Legacy copy, 25 Dec 2026; on by the owner's yes)


def _hair_kind(made, style):
    """(915) What a hairstyle in the group Body Shop and Studio both use is: "hair" (a new colour made in Studio), "shape" (a new shape) or ""
    (not made here: a download)."""
    kinds = {kind for _, kind in _made_chain(made, style)[1:]}
    return "" if not kinds else "hair" if kinds == {"hair"} else "shape"


def _hair_ages(h, made, style, own=False):
    """(942) The ages (savedsim.AGES' names) a hairstyle made in Studio, or the one it was made from, is made for, or None when the 3D files
    aren't read yet or don't have it: the page says before Put in the game that they'll wear another. own (2216): the made one's alone, as at
    its other ages they wear the one it was made from."""
    import face3d
    from studio import savedsim
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return None
    planner.install.ready(made.downloads)   # (a style made a moment ago is in the index: as photo_sim_into_game)
    db, bits = photo_hair_db(planner), 0
    for key in (style,) if own else (style, _style_made_from(made, style)):
        p = db["by_key"].get(key)
        for q in db["parts"] if p else ():
            bits |= q["ages"] if q["fam"] == p["fam"] else 0
    return [a for a, (_, stage) in savedsim.AGES.items() if bits & face3d.AGE_BITS[stage]] if bits else None


def _hair_grey(h, made, style, sex=""):
    """(935) Whether hair made in Studio has the game's grey with it, for elders of this sex (1127: as _made_hair looks for it):
    those made before 26 Dec 2026 don't."""
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return False
    db = photo_hair_db(planner)
    p = db["by_key"].get(style)
    return bool(p and any(q["fam"] == p["fam"] and q["ages"] & 16 and q["colour"] == "grey" and (not sex or q["sex"] in (sex, "u")) for q in db["parts"]))


def photo_sims_in_game(h, sc, hood_key, style="", sex=""):
    """The photo Sims the tracker put into this neighbourhood's game (not undone): [{file, tag, what, made, needs}]."""
    from studio import dbpf_write
    try:
        _, _, made = _ingame_place(h, sc, hood_key)
        m = made.manifest()
    except dbpf_write.Refused as e:
        return {"sims": [], "error": str(e)}
    except Bad:
        return {"sims": []}
    kind = _hair_kind(made, style) if style else ""
    # every one still there, also a damaged or unfinished save (so its Undo shows): pending ones only while the file is
    out = [{"file": r["file"], "tag": r.get("tag"), "what": r.get("what"), "made": r.get("made"), "state": r["state"],
            "needs": len(r.get("needs_downloads") or [])}
           for r in m["made"] if r.get("place") == "savedsims" and not r.get("undone")
           and (r["state"] != "pending" or os.path.isfile(os.path.join(made.saved_sims, r["file"])))]
    return {"sims": out, "made_acc": MADE_ACC_IN_GAME, "necklace": NECKLACE_IN_GAME, "lens": LENS_IN_GAME, "solid": SOLID_IN_GAME, "fhair": FHAIR_IN_GAME, "shapes": OWN_FACE_IN_GAME, "outfits": OUTFITS_IN_GAME,
            **({"hair": kind, **({"hair_ages": ages} if kind and (ages := _hair_ages(h, made, style)) else {}),
                **({"hair_own": mine} if kind and (mine := _hair_ages(h, made, style, own=True)) else {}),
                **({"hair_grey": True} if kind and _hair_grey(h, made, style, sex) else {})} if style else {})}


MADE_TONE_IN_GAME = True   # (17 Dec 2026: a photo Sim wearing a skin tone made in Studio goes in wearing it, not
# the nearest game tone; on since 18 Dec after its Legacy copy test: listed in the Sim Bin wearing it, a child made
# from two of them wore it, kept through Create-a-Sim's teen and elder, moved in, saved and loaded)


def _made_tone(planner, spec, downloads=None):
    """The family of the Studio-made skin tone a photo Sim wears, if Put in the game should write it
    (MADE_TONE_IN_GAME), or None: the game's own tones, a Downloads tone and an undone one go in as the nearest game
    tone, as before; (8.44) a Downloads tone goes in too once cc_check.CUSTOM_LOOKS is on. (Sitting, 18 Dec) Downloads is read into the 3D index first: a tone made a moment ago isn't in it
    yet, and the Sim went in wearing a game tone without a word."""
    from studio import cc_check, savedsim
    guid = str(spec.get("skin") or "").lower()
    if not MADE_TONE_IN_GAME or spec.get("fmt") != PHOTO_FORMAT or not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", guid) \
            or re.fullmatch(r"0000000[0-6]-0000-0000-0000-000000000000", guid):
        return None
    try:
        if downloads:
            planner.install.ready(downloads)
        savedsim.made_tone_parts(planner, guid, {}, **({"any_maker": True} if cc_check.CUSTOM_LOOKS else {}))
    except (savedsim.Cannot, OSError, ValueError):
        return None
    return guid


MADE_HAIR_IN_GAME = True   # (657, 661: a photo Sim in a hair colour made in Studio goes in wearing it. Seen on the Legacy copy, 25 Dec 2026: the
# Sim Bin, moved in, saved and loaded, as a teen; on by the owner's yes)
MADE_SHAPES_IN_GAME = True   # (28 Dec 2026: the same for a new shape of hair, and for a hairstyle from Downloads. Both seen on the Legacy copy that
DOWNLOADS_HAIR_IN_GAME = True   # day: moved in, saved and loaded, and the made one through a birthday from adult to elder)


# (656) Which of a photo Sim's glasses and jewellery go in with them, by the photo window's menus. Written as the game's own
# premade Sims' are (studio/worn.py). Seen on the Legacy copy, 25 Dec 2026: the Sim Bin, Create-a-Sim, moved in, saved and
# opened again, and older; on by the owner's yes. () leaves them all off.
ACC_IN_GAME = ("glasses", "earrings", "nose")
NECKLACE_IN_GAME = True   # (P7, 30 Dec 2026: their necklace too. Seen right on the Legacy copy and on by the owner's yes, 31 Dec 2026)
LENS_IN_GAME = False   # (P8, 30 Dec 2026: their glasses in the shape of the photo's, studio/lensshape.py. Off: on the Legacy copy the game drew its own shape, 31 Dec 2026, so
# they go in with the game's own shape, and the page says so)
MADE_ACC_IN_GAME = True   # (P3, 30 Dec 2026: the same in a colour made in Make for the game. Seen right on the Legacy copy and on by the owner's yes, 31 Dec 2026)


WEAR_IN_GAME = True   # (1096, 1134: a photo Sim's clothes that aren't for every day, written under what they're for. Seen on the Legacy copy,
# 26 Dec 2026: the Sim Bin, Create-a-Sim, moved in and saved; on by the owner's yes. Off, they wear the game's choice,
# as they did in 8.79, where the game swapped the clothes itself, and Put it back leaves out Sims made with them: 1143)


OUTFITS_IN_GAME = True    # (N3, 2 Jan 2027: an outfit for each occasion, "wears", underwear too. Seen on the Legacy copy that day. Off: they go in without, and the page says so)
OWN_FACE_IN_GAME = True    # (N2, 2 Jan 2027: a copied Sim's own face shape, beyond what the sliders make. Seen on the Legacy copy that day. Off: the nearest the sliders make, and the page says so)


def clothes_in_game(planner, outfit, sex, bottom=None):
    """(1124) {age: why these clothes don't go on them in the game at that age} for the page to say before it happens: savedsim.clothes_kept_off's
    words, or "off" for clothes that aren't for every day while WEAR_IN_GAME is off. Only the ages they don't go on at."""
    from studio import savedsim
    v = planner.install.idx.get("outfits", {}).get(outfit or "")
    if v and not WEAR_IN_GAME and savedsim.wear_kind(v[4]):
        return dict.fromkeys(savedsim.AGES, "off")
    return {a: why for a, (_, stage) in savedsim.AGES.items() if (why := savedsim.clothes_kept_off(planner, outfit, sex, stage, bottom))}


def _new_colour(made, style):
    """Whether a hairstyle made in Studio is only a new colour of one of the game's, by the records kept."""
    came = _made_chain(made, style)
    return len(came) > 1 and all(kind == "hair" for _, kind in came[1:]) and not re.match(r"(?i)1c050000:", came[-1][0])


def _hair_switch(planner, made, style):
    """The switch a photo Sim's hairstyle goes into the game by: a new colour, a new shape, or hair from Downloads. "" for the game's own, which
    savedsim.pick_hair knows, and for one that's gone."""
    if not style:
        return ""
    came = _made_chain(made, style)
    if len(came) > 1 and not re.match(r"(?i)1c050000:", came[-1][0]):
        return "MADE_HAIR_IN_GAME" if _new_colour(made, style) else "MADE_SHAPES_IN_GAME"
    p = photo_hair_db(planner)["by_key"].get(style)
    return "DOWNLOADS_HAIR_IN_GAME" if p and p.get("cc") else ""


def _own_tone(part):
    """The hair colour of its own (its hairtone) that a part of photo_hair_db is in, "" for one of the game's five."""
    tone = str(part.get("tone") or "").lower()
    return tone if tone.strip("0-") and tone not in _HAIR_COLOURS else ""


def _made_hair(planner, spec, stage):
    """(the hair part (key) of a photo Sim's own hairstyle for this age where savedsim.pick_hair can't know it (its list is the Baby planner's, by
    the game's names), the spec with that part's hair colour): in a custom hair colour chosen for them if the style comes in it, else the very part
    chosen, as Studio shows them (2202: brown went in for a style shown in caramel), or its colour's at another age. (934) The game
    takes off hair that isn't in a Sim's own colour as it loads them (Legacy copy, 25 Dec 2026: purple pigtails kept under brown became a blonde's
    bun), so they're given its colour, one of its own too ("hairg") while cc_check.CUSTOM_HAIR is on, or else they don't wear it. (935) An elder wears the grey one made with it, so they have the colour if they're made younger. (None, spec)
    if it isn't made for them."""
    if not MADE_HAIR_IN_GAME or not spec.get("style"):
        return None, spec
    import face3d
    from studio import cc_check
    db = photo_hair_db(planner)
    p = db["by_key"].get(spec["style"])
    if not p or p["key"] in planner._hair_db()["by_key"] and not p.get("cc"):
        return None, spec
    own_too, want = cc_check.CUSTOM_LOOKS and cc_check.CUSTOM_HAIR and stage != 4, str(spec.get("hairg") or "").lower()
    fits = [q for q in db["parts"] if q["fam"] == p["fam"] and q["ages"] & face3d.AGE_BITS[stage] and q["sex"] in (spec["sex"], "u")
            and (own_too if _own_tone(q) else q["colour"] == "grey" if stage == 4 else q["colour"] in PHOTO_HAIR)]
    asked = lambda q: bool(want and own_too and _own_tone(q) == want)   # noqa: E731
    tint = lambda q: _own_tone(q) or q["colour"]   # noqa: E731
    fits.sort(key=lambda q: (not asked(q), q["key"] != p["key"], tint(q) != tint(p), q["colour"] != spec.get("hair"), q["name"]))
    if not fits or stage == 4:
        return (fits[0]["key"] if fits else None), spec
    if _own_tone(fits[0]):   # (their "hair" stays the nearest of the game's, for their brows, and for when they're an elder)
        return fits[0]["key"], dict(spec, hairg=_own_tone(fits[0]))
    return fits[0]["key"], {**{k: v for k, v in spec.items() if k != "hairg"}, "hair": fits[0]["colour"]}


def own_style_at(planner, spec, age):
    """(1092) The hair part (key) a photo Sim is drawn in at another age than their hairstyle's: the same style made for that age (an elder's grey),
    as they wear it in the game (savedsim.make's choice). Their own key where it's made for that age, or where the style isn't made for it."""
    import face3d
    from studio import savedsim
    style, stage = spec.get("style"), 3 if age is None else age
    p = photo_hair_db(planner)["by_key"].get(style)
    if not p or stage not in face3d.AGE_BITS or p["ages"] & face3d.AGE_BITS[stage]:
        return style
    part = _made_hair(planner, spec, stage)[0] or savedsim.pick_hair(planner, style, None, spec["sex"], stage, spec["hair"])
    return part if part and _wears_style(planner, style, part) else style


def _style_made_from(made, style):
    """(901) The key of the hairstyle that one made in Studio (a new colour, shape or cut) was made from (a colour of a colour: the first of
    them), or `style` itself where it wasn't made here or its record has gone."""
    return _made_chain(made, style)[-1][0]


def _made_chain(made, style):
    """[(style, ""), (what it was made from, how: "hair" a new colour, "hairstyles" or "shape")...], by the records kept with made items."""
    from studio import cc_check, dbpf_write, sharing
    home, at = os.path.dirname(made.home), style or ""
    out = [(at, "")]
    for _ in range(5):
        if not re.fullmatch(r"(?i)1c050000:[0-9a-f]{8}", at):
            break
        want = [cc_check.T["GZPS"], 0x1C050000, int(at[9:], 16)]
        try:
            rec = next((r for r in made.manifest()["made"] if any(list(x[:3]) == want for x in r.get("resources") or ())), None)
        except dbpf_write.Refused:
            break
        shape = rec and _shape_note(home, rec.get("sha256"))
        note = shape or rec and sharing.recipe_of(home, rec.get("sha256"))
        if not note or note["kind"] not in ("hair", "hairstyles"):
            break
        at = note["key"]
        out.append((at, "shape" if shape else note["kind"]))
    return out


def _wears_style(planner, style, worn):
    """(661) Whether the hair part a photo Sim went in wearing is the hairstyle chosen for them, in any colour or age of it."""
    if not style or not worn or style == worn:
        return True
    for db in (planner._hair_db(), photo_hair_db(planner)):
        a, b = db["by_key"].get(style), db["by_key"].get(worn)
        if a and b:
            return a.get("group", a.get("fam")) == b.get("group", b.get("fam"))
    return False


def _games_own_hair(planner, style):
    """(1006) Whether a photo Sim's hairstyle is one of the game's that Studio draws but Put in the game doesn't write yet: Caesar bald
    and the others face3d.Planner._hair_db leaves out by how they're named, and those with a hat."""
    p = photo_hair_db(planner)["by_key"].get(style)
    return bool(p and not p["cc"] and style not in planner._hair_db()["by_key"])


def _hair_cant(planner, style, stage, sex):
    """(2272) Whether Put in the game would put another hairstyle on them, known beforehand: _games_own_hair, or (2289) an elder's from Downloads that
    comes in no grey: the game keeps an elder's hair grey, so a style with only a blue one can't go in. Not one made here, whose first style is worn."""
    p = photo_hair_db(planner)["by_key"].get(style)
    if stage != 4 or not MADE_HAIR_IN_GAME or not p or not p["cc"] or style.lower().startswith("1c050000:"):
        return _games_own_hair(planner, style)
    return not _made_hair(planner, {"style": style, "sex": sex}, 4)[0] and not _wears_style(planner, style, _pick_hair(planner, style, sex))


def _pick_hair(planner, style, sex):
    from studio import savedsim
    return savedsim.pick_hair(planner, style, None, sex, 4, "grey")


def _custom_looks(planner, spec, stage):
    """(8.44, cc_check.CUSTOM_LOOKS) What of a photo Sim's custom colours and make-up Put in the game can write, at this
    life stage: (the spec with only those left on it, {texture layer: its family}). Each is found in the 3D index as
    Studio draws it; one that has gone, isn't made for this age, sex, hair colour or skin tone (the game takes those off
    again when it loads the Sim: Legacy copy, 22 Dec 2026), or whose texture names no group (so it couldn't
    be told from another file's) is left off, and the game's own beside it is worn."""
    from studio import cc_check
    out = {k: v for k, v in spec.items() if k not in ("skin", "eyeg", "cmk", "hairg")}   # (the skin: _made_tone's, not a layer here)
    if spec.get("hairg") and cc_check.CUSTOM_LOOKS and cc_check.CUSTOM_HAIR:   # (2201: also where it's their hairstyle's own, on a Sim with no other custom colour)
        out["hairg"] = spec["hairg"]
    if not cc_check.CUSTOM_LOOKS or spec.get("fmt") != PHOTO_FORMAT:
        return out, {}
    found, layers, worn = {}, {}, _worn_tones({k: v for k, v in spec.items() if k != "hairg" or "hairg" in out}, stage)
    for kind, fam in [("eye", spec.get("eyeg"))] + sorted((spec.get("cmk") or {}).items()):
        got = planner.overlay_layer(fam, stage, spec["sex"], only=True, **worn) if fam else None
        if not got or not cc_check.CUSTOM_LAYER.fullmatch(got[0]) or (got[1] == "eye") != (kind == "eye") \
                or kind in ("beard", "stubble") and (spec["sex"] != "m" or stage not in (3, 4)):
            continue
        layers[got[0]] = fam
        found[kind] = fam
    if found.pop("eye", None):
        out["eyeg"] = spec["eyeg"]
    if found:
        out["cmk"] = found
    return out, layers


def _custom_left(asked, worn, tone, got):
    """The custom looks in `asked` (a photo Sim's spec) that didn't go into the game, as words for the page. (2218) Hair in another colour of its
    own than the one chosen counts too."""
    words = {"brows": "eyebrows", "beard": "facial hair", "stubble": "facial hair"}
    left = [w for w, k, ok in (("skin tone", "skin", bool(tone)), ("eye colour", "eyeg", "eyeg" in worn), ("hair colour", "hairg", got.get("own_hair") and worn.get("hairg", asked.get("hairg")) == asked.get("hairg")))
            if asked.get(k) and not ok]
    return left + sorted({words.get(k, k) for k in (asked.get("cmk") or {}) if k not in (worn.get("cmk") or {})})


WEAR_SAID = {"formal": " in formal wear", "swimwear": " in swimwear", "pyjamas": " in pyjamas", "athletic": " in sportswear", "outerwear": " in outerwear"}   # (1133: in Tracker's changes)


def _bottom_they_have(planner, made, sid, spec):
    """(1217) The bottom this photo Sim went into the game with, where none was chosen and the tracker picked one from Downloads for this very top:
    which one is picked can change (new clothes, a better rule), and they keep what they have. From the record of what was made, which lists
    the Downloads clothes each file needs; one taken out again (Undo) isn't what they have (1254), so then a bottom is picked afresh. None where
    there's none; one that no longer fits is passed over by whoever puts it on."""
    from studio import cc_check, savedsim
    outfits, top = planner.install.idx.get("outfits", {}), (spec.get("outfit") or "").lower()
    v = outfits.get(top)
    if spec.get("bottom") or not isinstance(v, (list, tuple)) or v[5] != 4 or not isinstance(v[1], int) or v[1] < planner.install.idx.get("cc_from", 1 << 30) or not savedsim.wear_kind(v[4]):
        return None
    for r in reversed(made.manifest()["made"]):
        if r.get("place") != "savedsims" or r.get("tag") != sid or r.get("undone"):
            continue
        needs = {"%08x:%08x" % (n[1], n[2]) for n in r.get("needs_downloads") or () if n[0] == cc_check.T["GZPS"]}
        lows = [k for k in needs if k in outfits and outfits[k][5] == 16]
        if top in needs and len(lows) == 1:
            return lows[0]
    return None


def _there_already(made, sid, raw):
    """(1275) The record of this photo Sim's file in the game that is these very bytes, or None: a second would only be the same Sim twice."""
    digest = hashlib.sha256(raw).hexdigest()
    for r in reversed(made.manifest()["made"]):
        if r.get("place") == "savedsims" and r.get("tag") == sid and r.get("state") == "saved" and not r.get("undone") and r.get("sha256") == digest:
            try:
                with open(os.path.join(made.saved_sims, r["file"]), "rb") as f:
                    if f.read(len(raw) + 1) == raw:
                        return r
            except OSError:
                pass   # (gone, or held by something: saved again, as before)
    return None


def photo_sim_into_game(h, sc, body):
    """Make the photo Sim body["id"] as a saved Sim and save it into the game's SavedSims folder (the player's
    click, with the game closed: MadeFolder.save checks that, checks the package and writes it safely)."""
    from studio import cc_check, dbpf_write, savedsim, worn
    sid, age = body.get("id"), body.get("age") or None
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid) or (age is not None and age not in savedsim.AGES):
        raise Bad("bad request")
    spec = next((x for x in sc.photo_sims()["sims"] if x["id"] == sid), None)
    if spec is None:
        raise Bad("that Sim can't be found")
    planner = h._get_planner()
    if not h._planner_ready(planner) or planner.game_faces() is None:
        return {"error": "Couldn't put them in the game: the game's 3D files aren't read yet. Try again in a moment."}
    game, install, made = _ingame_place(h, sc, body.get("hood", ""))
    if _game_running():
        return {"error": "Couldn't put them in the game: The Sims 2 is open. Close the game, then try again."}
    whole = spec
    if not BOTTOM_IN_GAME:
        spec = {k: v for k, v in spec.items() if k not in ("bottom", "bname")}
    spec = _details_spec(spec)
    if not SOLID_IN_GAME or spec.get("hairg"):   # (P9: painted then, as in the photo or the game's nearest; the game takes off facial hair made for another hair colour)
        spec = {k: v for k, v in spec.items() if k != "solid"}
    asked, stage = spec, savedsim.AGES[age if age in savedsim.AGES else spec.get("age") if spec.get("age") in savedsim.AGES else "Adult"][1]
    if cc_check.CUSTOM_LOOKS and spec.get("fmt") == PHOTO_FORMAT or spec.get("macc") or any(re.match(r"(?i)1c050000:", spec.get(k) or "") for k in ("style", "outfit", "bottom")):
        planner.install.ready(made.downloads)   # (something made a moment ago is in the index: as _made_tone; 933: made hair and clothes too)
    worn_for = savedsim.wear_kind((planner.install.idx.get("outfits", {}).get(spec.get("outfit") or "") or [0] * 5)[4]) if spec.get("outfit") and not WEAR_IN_GAME else ""
    if worn_for:   # (1134)
        spec = {k: v for k, v in spec.items() if k not in ("outfit", "oname", "bottom", "bname")}
    low = _bottom_they_have(planner, made, sid, spec)
    if low:
        spec = dict(spec, bottom=low)
    if spec.get("wears") and not OUTFITS_IN_GAME:   # (N3)
        spec = {k: v for k, v in spec.items() if k != "wears"}
    rest = own_shape(spec["shape"]) if spec.get("shape") and OWN_FACE_IN_GAME else None   # (N2)
    hair_by = _hair_switch(planner, made, spec.get("style"))
    part, spec = _made_hair(planner, spec, stage) if globals().get(hair_by) is True else (None, spec)   # (934: their hair colour is the hair's own, before their brows and beard are named)
    if part and hair_by == "MADE_HAIR_IN_GAME" and spec.get("hairg") != asked.get("hairg"):
        asked = {k: v for k, v in asked.items() if k != "hairg"}   # (the colour made for them is worn in its place, so it isn't said to be left out)
    if not part and spec.get("hairg") and not savedsim.pick_own_hair(planner, _style_made_from(made, spec.get("style")), spec["sex"], stage, spec["hairg"].lower()):
        spec = {k: v for k, v in spec.items() if k != "hairg"}   # (2214: known before their brows and beard are named: the game takes off ones made for another hair colour)
    spec, custom = _custom_looks(planner, spec, stage)
    if spec.get("skin") is None and asked.get("skin"):
        spec = dict(spec, skin=asked["skin"])   # (_made_tone reads it; photo_names below doesn't)
    drawn = lambda sp, at: _photo_names({k: v for k, v in sp.items() if k != "skin"}, at, *((planner, _worn_tones(dict(sp, skin=asked.get("skin")), at)) if custom else (None,)))   # noqa: E731
    # (2428) the game's make-up this game hasn't got (some came with a pack, or with a Sim a friend shared): left off, and said
    known, on = savedsim.overlay_families(install), set(drawn(spec, stage)) if spec.get("makeup") else ()
    no_makeup = [kind for kind, t in (spec.get("makeup") or {}).items() if t in on and t.replace("-", "_") not in known]
    if no_makeup:
        spec, asked = (dict(sp, makeup={k: t for k, t in sp["makeup"].items() if k not in no_makeup}) for sp in (spec, asked))
    names, extra, made_now = (drawn, dict(custom), []) if custom else (_photo_names, {}, [])

    def failed(msg):
        """(short sitting, 16 Dec) the Sim didn't go in: face details and facial hair made for them just now come out again (Undo)."""
        for file in made_now:
            try:
                made.undo(file, "downloads")
            except dbpf_write.Refused:
                pass   # (still recorded, so the made list's Undo can take it out)
        return {"error": msg}
    if DETAILS_IN_GAME and MAKEUP_IN_GAME:   # (Phase 4b, 2b: marks and age lines as the Sim's own make-up, in the blush place)
        from studio import makeup
        try:
            fam, new = _details_into_game(planner, install, made, spec)
        except (makeup.MakeupError, dbpf_write.Refused) as e:
            return {"error": "Couldn't put them in the game: their face details couldn't be made: %s." % str(e).rstrip(".")}
        spec = {k: v for k, v in spec.items() if k not in ("agel", "marks")}
        made_now += [new] if new else []
        if fam:
            # (Sitting A, 16 Dec) the 3D index must hold the file just made, or the saved Sim is written without it
            # and loads with no face details: read Downloads again now (only new or changed files are read)
            planner.install.ready(made.downloads)
            if not planner.overlay_layer(fam, 3, spec["sex"]):
                return failed("Couldn't put them in the game: their face details were made but couldn't be found "
                              "again in Downloads. Try again in a moment.")
            own_blush = {x for x, f in custom.items() if f == (spec.get("cmk") or {}).get("blush")}   # (their details take its place)

            def names(sp, stage, fam=fam):
                out = drawn(sp, stage)
                got = planner.overlay_layer(fam, stage, sp["sex"]) if stage in (1, 2, 3, 4) else None
                if not got:
                    return out
                extra[got[0]] = fam
                blush = set(photo_makeup().get("blush") or {}) | own_blush
                rest = [x for x in out[2:] if x not in blush]
                return out[:2] + [got[0]] + rest
    # (31 Dec 2026: with hair in a colour of its own they have the game's nearest, and are told)
    no_fhair = bool(FHAIR_IN_GAME and spec.get("hairg") and spec.get("beard") and _fhair_worn(spec, stage))
    if FHAIR_IN_GAME and MAKEUP_IN_GAME and spec.get("fhair") and spec.get("beard") and not spec.get("hairg") and not solid_worn(spec, stage):   # (P2: facial hair in the photo's own outline, in the
        # place of the game's nearest; not with hair in a colour of its own: the game takes off facial hair made for another hair colour)
        from studio import makeup
        try:
            own, new = _fhair_into_game(planner, install, made, spec, stage)
        except makeup.MakeupError as e:   # (2340's check: the game's nearest, named above, rather than nobody at all)
            log.info("Studio: a photo Sim's own facial hair couldn't be made: %s", e)
            own, new, no_fhair = None, None, True
        except dbpf_write.Refused as e:
            return failed("Couldn't put them in the game: their facial hair couldn't be made: %s." % str(e).rstrip("."))
        made_now += [new] if new else []
        if own:
            planner.install.ready(made.downloads)
            tones = _worn_tones(dict(spec, skin=asked.get("skin")), stage)
            if not planner.overlay_layer(own, stage, spec["sex"], **tones):
                return failed("Couldn't put them in the game: their facial hair was made but couldn't be found again in Downloads. Try again in a moment.")
            before = names

            def names(sp, stage, own=own, before=before, tones=tones):
                out, got = before(sp, stage), planner.overlay_layer(own, stage, sp["sex"], **tones) if stage in (3, 4) else None
                if not got:
                    return out
                extra[got[0]] = own
                return [got[0] if sp["beard"] and x.startswith(sp["beard"] + "-") else x for x in out]
    spec = {k: v for k, v in spec.items() if k != "fhair"}
    try:
        try:
            tone = _made_tone(planner, spec, made.downloads)
            more = {**({"extra_families": extra} if names is not _photo_names else {}), **({"own_hair": spec["hairg"]} if spec.get("hairg") else {})}
            if part:
                more["hair_part"] = part
            if rest:
                more["rest"] = rest
            wanted, bare = worn.chosen({**(asked.get("acc") or {}), **solid_worn(spec, stage)}, photo_accessories(), stage, 1 if spec["sex"] == "f" else 0,
                                       ACC_IN_GAME + ((worn.NECKLACE,) if NECKLACE_IN_GAME else ()) + ((SOLID_MENU,) if SOLID_IN_GAME else ()))
            if wanted:
                in_own = made_worn(planner, asked, stage) if MADE_ACC_IN_GAME else {}
                shape = asked.get("lens") if LENS_IN_GAME and any(menu == "glasses" for menu, _ in wanted) else None
                beard = asked.get("solid") if any(menu == SOLID_MENU for menu, _ in wanted) else None   # (P9)
                more["acc"] = (wanted, acc_on_face(planner, shape, planner.model.mesh(savedsim._head_name(stage, 1 if spec["sex"] == "f" else 0)) if shape or beard else None, **({"solid": beard} if beard else {}))) + ((in_own,) if in_own else ())
            base = _style_made_from(made, spec.get("style"))   # (901: till made hair goes in, the style it was made from, not one picked for them)
            if base != (spec.get("style") or ""):
                spec = dict(spec, style=base)
            try:   # (extra is filled as the layers are named)
                got = savedsim.make(planner, install, spec, names, age, **more,
                                    **({"skin_tone": tone, **({"any_maker": True} if cc_check.CUSTOM_LOOKS else {})} if tone else {}))
            except savedsim.Cannot:
                if not tone or not cc_check.CUSTOM_LOOKS:
                    raise
                tone = None   # (8.44: a tone from Downloads with no body or face for this age: the nearest game tone)
                got = savedsim.make(planner, install, spec, names, age, **more)
        except savedsim.Cannot as e:
            return failed("Couldn't put them in the game: %s." % e)
        world = _saved_sim_world(install, made.downloads)
        if ACC_IN_GAME:   # (every time, so nothing's left from the Sim before)
            world.add_worn(got.get("worn") or [])
        stem, n = got["file"], 2
        while os.path.lexists(os.path.join(made.saved_sims, stem + ".package")):
            stem, n = "%s %d" % (got["file"], n), n + 1
        same = None if made_now or body.get("again") else _there_already(made, sid, got["raw"])
        uses = (("WEAR_IN_GAME",) if got.get("wear") else ()) + (("OUTFITS_IN_GAME",) if got.get("wears") else ()) + (("OWN_FACE_IN_GAME",) if rest else ()) + (("MADE_ACC_IN_GAME",) if any(x.get("made") for x in got.get("worn") or ()) else ()) \
            + (("LENS_IN_GAME",) if LENS_IN_GAME and asked.get("lens") and any(not x.get("jewellery") and not x.get("necklace") and "beard" not in dict(x.get("parts") or ()) for x in got.get("worn") or ()) else ()) \
            + (("SOLID_IN_GAME",) if any("beard" in dict(x.get("parts") or ()) for x in got.get("worn") or ()) else ()) \
            + (("NECKLACE_IN_GAME",) if any(x.get("necklace") for x in got.get("worn") or ()) else ()) + ((hair_by,) if part and hair_by != "MADE_HAIR_IN_GAME" else ())
        try:
            rec = same or made.save(stem, got["raw"], world, "the saved Sim “%s” as %s %s%s" % (spec["name"], "an" if got["age"][0] in "AE" else "a", got["age"].lower(), WEAR_SAID.get(got.get("wear"), "")),
                            place="savedsims", tag=sid, **({"uses": uses} if uses else {}))
        except dbpf_write.Refused as e:
            return failed(str(e))
    except BaseException:   # (anything unexpected: their face details don't stay behind either; audit 20 Dec)
        failed("")
        raise
    bare = set(bare) | set(got.get("unworn") or ())
    # (660, 661, 668) what the Sim has here and hasn't in the game, never left out without a word
    lost = not _wears_style(planner, asked.get("style"), got.get("hair"))
    near = lost and spec.get("style") != asked.get("style") and _wears_style(planner, spec.get("style"), got.get("hair"))   # (901)
    own = lost and _games_own_hair(planner, asked.get("style"))   # (1006)
    off = [k for k, gone in (("made_style" if near else "own_style" if own else "style", lost),
                             ("bottom", asked.get("bottom") and got.get("bottom") and got["bottom"].lower() != asked["bottom"].lower()),   # (943)
                             ("blush", extra and extra != custom and ((asked.get("makeup") or {}).get("blush") or (asked.get("cmk") or {}).get("blush"))),
                             *(("acc_" + menu, menu in bare) for menu in ACC_MENUS + (SOLID_MENU,)),   # (914, 1021: each by name)
                             ("shape", asked.get("shape") and not rest), ("wears", asked.get("wears") and not OUTFITS_IN_GAME),   # (N2, N3)
                             *(("mk_" + kind, True) for kind in no_makeup),
                             ("fhair", no_fhair), ("body", whole.get("body"))) if gone]
    # (details: the files of their face details and facial hair, so a family put in together can take it out again with them)
    return {"file": rec["file"], "age": got["age"], "held": got["held"], "kept_clothes": "off" if worn_for else got["kept_clothes"],
            "needs": len(rec.get("needs_downloads") or []), **({"made_tone": True} if tone else {}),
            **({"left": left} if cc_check.CUSTOM_LOOKS and (left := _custom_left(asked, spec, tone, got)) else {}),
            **({"unwears": got["unwears"]} if got.get("unwears") else {}),   # (N3: the occasions whose clothes aren't made for this age)
            **({"wear": got["wear"]} if got.get("wear") else {}),   # (1096: clothes that aren't for every day, under the wear they're for)
            **({"off": off} if off else {}), **({"details": made_now} if made_now else {}), **({"same": True} if same else {})}


def photo_sim_out_of_game(h, sc, body):
    """Undo: the saved Sim's file moved out of SavedSims into the tracker's data folder (never deleted)."""
    from studio import dbpf_write
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        made.undo(body.get("file"), "savedsims")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True, "put_back": can_put_back(made, body.get("file"), "savedsims")}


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
        with _lock, open(path, "rb") as f:   # (never half way through a piece being written)
            raw, sent = f.read(gamemusic.MAX_SONG + 1), os.fstat(f.fileno()).st_mtime_ns
    except OSError:
        return {"error": "Couldn't put it in the game: the song wasn't all sent. Choose it again."}
    if len(raw) != total:
        return {"error": "Couldn't put it in the game: the song wasn't all sent. Choose it again."}
    try:
        kind, seconds = gamemusic.check_song(raw)
    except gamemusic.SongError as e:
        return {"error": "Couldn't put it in the game: %s." % e}
    from studio.plaintext import file_words
    title = file_words(name, 50) or "A song"
    stem, n = "Sims 2 Tracker " + title, 2
    while os.path.lexists(os.path.join(made.music, station, "%s.%s" % (stem, kind))):
        stem, n = "Sims 2 Tracker %s %d" % (title, n), n + 1
    try:
        rec = made.save_song("%s.%s" % (stem, kind), raw, station, "the song “%s”" % title)
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    try:
        with _lock:
            if os.stat(path).st_mtime_ns == sent:   # (not another song being sent since)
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
        station = body.get("station") if isinstance(body.get("station"), str) else None
        made.undo(body.get("file"), "music", station)
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True, "put_back": can_put_back(made, body.get("file"), "music", station)}


