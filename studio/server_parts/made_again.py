# Sims 2 Tracker Studio's server: You've made, on Make for the game's first screen (E14): a picture of each thing made, and what it was made
# with, so it can be opened and changed again; and (E15) the game's Downloads folder made when it hasn't got one.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

# What the page had on screen when a thing went into the game is kept as a draft is (maker_drafts.py, checked the same way), by the
# file's hash, with a small picture of it: <data>/studio/drafts/made/<sha256>.json. Nothing here goes into the game: changing it again
# makes a new item from the game's files, as any other. Things made before this was kept open from their recipe (sharing.recipe_of).
AGAIN_MOST = 200                 # kept, newest first
AGAIN_BYTES = 200_000_000        # and never more than this in all
AGAIN_PIC = 60_000               # a picture's data address
AGAIN_SIDE = 64
AGAIN_LABELS = {"skins": "Skin tone", "hair": "Hairstyle", "clothes": "Clothes", "makeup": "Make-up", "eyes": "Eye colour", "accessories": "Glasses or jewellery",
                "walls": "Covering", "pets": "Coat"}


def _again_dir(sc):
    return os.path.join(sc.root, "drafts", "made")


def _again_path(sc, sha):
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise Bad("that isn't there any more")
    return os.path.join(_again_dir(sc), sha + ".json")


def _made_record(h, sc, hood, file):
    """(MadeFolder, its record) of a made file still in Downloads; Bad when it isn't one the tracker made."""
    from studio import dbpf_write
    _, _, made = _ingame_place(h, sc, hood)
    try:
        rec = next((r for r in made.manifest()["made"] if r.get("file") == file and r.get("kind") in MADE_KINDS
                    and r.get("place", "downloads") == "downloads" and not r.get("undone")), None)
    except dbpf_write.Refused as e:
        raise Bad(str(e)) from None
    if rec is None:
        raise Bad("that isn't in the game any more")
    return made, rec


def made_again_keep(h, sc, body):
    """What was on screen when `file` went into the game, kept for Change it again: {"draft", "pic"}, and (1453) "from", the made
    file it was changed from: made_from."""
    made, rec = _made_record(h, sc, body.get("hood", ""), body.get("file"))
    pic = body.get("pic") or ""
    if not isinstance(pic, str) or pic and (len(pic) > AGAIN_PIC or not DRAFT_PICTURE.fullmatch(pic)):
        raise Bad("bad request")
    doc = {"saved": time.time(), "draft": MakerDrafts.check(body.get("draft")), "pic": pic}
    old = body.get("from")
    if old is not None:
        if not isinstance(old, str):
            raise Bad("bad request")
        old = next((r for r in reversed(made.manifest()["made"]) if r.get("file") == old and r.get("kind") in MADE_KINDS
                    and r.get("place", "downloads") == "downloads" and r.get("sha256") != rec.get("sha256")), None)
        if old:
            doc["from"] = {"file": old["file"], "sha256": old.get("sha256")}
    folder = _again_dir(sc)
    with _lock:
        os.makedirs(folder, exist_ok=True)
        safefile.write_json(_again_path(sc, rec.get("sha256")), doc, ensure_ascii=False, separators=(",", ":"))
        have = sorted(((os.path.getmtime(p), os.path.getsize(p), p) for p in (os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".json"))), reverse=True)
        total = 0
        for n, (_, size, path) in enumerate(have):
            total += size
            if n >= AGAIN_MOST or n and total > AGAIN_BYTES:
                os.remove(path)
    return {"ok": True}


def _again_doc(sc, sha):
    """What's kept for a made file, or None (never kept, or its file is damaged)."""
    try:
        doc = Scenes._read(_again_path(sc, sha), MAX_DRAFT * 2)
        return {"draft": MakerDrafts.check(doc["draft"]), "pic": doc.get("pic") or "", "from": doc.get("from")} if isinstance(doc, dict) else None
    except (Bad, KeyError, TypeError):
        return None


def made_from(sc, made, rec):
    """(1406, 1453) What a made item just taken out was changed from, when that's out of the game too and its copy can go back in:
    {"file", "sha", "what"}, or None. Kept by the tracker, so it's the same in every browser."""
    old = (_again_doc(sc, rec.get("sha256")) or {}).get("from") if isinstance(rec.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", rec["sha256"]) else None
    if not isinstance(old, dict) or not isinstance(old.get("file"), str) or not isinstance(old.get("sha256"), str):
        return None
    was = made.undone_of(old["file"], old["sha256"])
    return {"file": was["file"], "sha": was["sha256"], "what": was.get("what") or was["file"]} if was else None


def again_follows(sc, old, new):
    """What's kept for a made file, kept for its new bytes too (put back in the game's own layout of today)."""
    try:
        with open(_again_path(sc, old), "rb") as f:
            safefile.write_bytes(_again_path(sc, new), f.read())
    except (Bad, OSError):
        pass


def again_from(recipe, label):
    """A draft, as the page keeps one, from a made item's recipe: its colours as they were set, and whatever pattern, picture or painting it
    had as one painted layer. None for a kind whose recipe isn't enough to open it (a hairstyle needs its photo Sim)."""
    kind = recipe["kind"]
    if kind == "hairstyles":
        return None
    rows, pics, r = [], [], recipe["recipe"]
    even = isinstance(r, str)
    for x in [{"colour": r}] if even else r["textures"]:
        if x == "keep":
            rows.append({"keep": True})
            pics.append({"img": None, "paint": None})
            continue
        code = lambda c: c if isinstance(c, str) else "#%02x%02x%02x" % tuple(c)   # noqa: E731
        rows.append({"keep": False, "colour": code(x["colour"]), "style": x.get("style", "even"), "amount": x.get("amount", 50),
                     **({"second": code(x["second"])} if x.get("second") else {}), **({"flat": True} if x.get("flat") else {}),
                     **({"areas": x["areas"]} if x.get("areas") else {})})
        pics.append({"img": None, "paint": x.get("layer")})
    state = {"recipes": rows, "pics": pics, "small": recipe.get("small", True)}
    if even:
        state["even"] = True
    if isinstance(recipe.get("starts"), dict):
        state["starts"] = recipe["starts"]
    if recipe.get("tsize"):
        state["sizes"] = [recipe["tsize"]]
    if recipe.get("cost"):
        state["cost"] = recipe["cost"]
    if isinstance(recipe.get("description"), str):
        state["desc"] = recipe["description"]
    return {"kind": kind, "only": "", "item": {"key": recipe["key"], "label": label[:200], "who": "", "what": kind}, "name": recipe.get("name", "")[:200],
            "title": "", "state": state}


def made_again(h, sc, qs):
    """{"draft"} to open a made item again, from what was kept with it, or from its recipe; {"error"}."""
    from studio import sharing
    _, rec = _made_record(h, sc, qs.get("hood", [""])[0], qs.get("file", [""])[0])
    doc = _again_doc(sc, rec.get("sha256"))
    if doc:
        return {"draft": doc["draft"]}
    recipe = sharing.recipe_of(os.path.dirname(sc.root), rec.get("sha256"))
    draft = recipe and again_from(recipe, _words(recipe["key"][:-len("_cres")]) if recipe["kind"] == "furniture" else AGAIN_LABELS.get(recipe["kind"], "The item"))
    return {"draft": draft} if draft else {"error": "Couldn't open it again: how it was made wasn't kept. Make it afresh from the game's own."}


def can_make_again(sc, rec):
    """Whether Change it again can open this made item."""
    from studio import sharing
    sha = rec.get("sha256")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        return False
    if os.path.isfile(_again_path(sc, sha)):
        return True
    recipe = sharing.recipe_of(os.path.dirname(sc.root), sha)
    return bool(recipe) and recipe["kind"] != "hairstyles"


def made_pic(h, sc, qs):
    """{"png": a data URL} of a made item: the picture kept with it, or the first picture inside its file; "" when there's neither."""
    import dbpf
    from studio import cc_check
    made, rec = _made_record(h, sc, qs.get("hood", [""])[0], qs.get("file", [""])[0])
    doc = _again_doc(sc, rec.get("sha256"))
    if doc and doc["pic"]:
        return {"png": doc["pic"]}
    try:
        p = dbpf.Package(os.path.join(made.folder, rec["file"]))
        raw = next((p.data(e) for e in p.of_type(cc_check.T["TXTR"])), None)
        name = raw and re.search(rb"([ -~]+)_txtr", raw[:4096], re.I)   # (the texture's own name: _load looks for it in the file)
        got = name and h._get_planner().tex._load(name[1].decode("ascii").lower().split(":")[-1], AGAIN_SIDE, decode=True, get=lambda _: raw)
    except (OSError, ValueError, KeyError, IndexError, struct.error, dbpf.Damaged):
        got = None
    if not got or got[0] * got[1] * 4 != len(got[2]):
        return {"png": ""}
    return {"png": "data:image/png;base64," + base64.b64encode(face3d_png(*got)).decode()}


# ---------------------------------------------------------------- the game's Downloads folder (E15)
# A new install of the game has none, and the game doesn't make one: Put in the game used to refuse and tell the player to.

def made_ready(h, sc, qs):
    """{"downloads": whether the game's Downloads folder is there}, for the question before Put in the game."""
    try:
        _, _, made = _ingame_place(h, sc, qs.get("hood", [""])[0])
    except Bad:
        return {"downloads": True}   # (said by Put in the game itself, in its own words)
    return {"downloads": os.path.isdir(made.downloads)}


def make_downloads(h, sc, body):
    """The player's yes: the game's empty Downloads folder made, in the folder that holds its neighbourhoods and nowhere else."""
    game, _, made = _ingame_place(h, sc, body.get("hood", ""))
    if os.path.isdir(made.downloads):
        return {"ok": True}
    if os.path.dirname(os.path.abspath(made.downloads)) != os.path.abspath(game) or not os.path.isdir(os.path.join(game, "Neighborhoods")):
        return {"error": "Couldn't make the Downloads folder: the game's own folder wasn't found."}
    if _game_running():   # (1323: as everything else put in the game)
        return {"error": "Couldn't make the Downloads folder: The Sims 2 is open. Close the game, then try again."}
    try:
        os.mkdir(made.downloads)
    except OSError as e:
        return {"error": "Couldn't make the Downloads folder: %s." % why(e)}
    import gamechanges
    gamechanges.note_downloads(h.store, game)   # (1365: listed in Tracker's changes)
    log.info("Studio: made the game's Downloads folder")
    return {"ok": True}


def unmake_downloads(h, sc, body):
    """(1365) Undo of that: the folder taken away again, and only while it's empty (but for the tracker's own folder in it, empty too)."""
    import gamechanges
    game, _, made = _ingame_place(h, sc, body.get("hood", ""))
    at, undone = gamechanges.made_downloads(h.store, game)
    if at is None or undone is not None:
        return {"error": "Couldn't undo it: the tracker has no record of making that folder.", "final": True}
    if _game_running():
        return {"error": "Couldn't undo it: The Sims 2 is open. Close the game, then try again."}
    try:
        if os.path.isdir(made.downloads):
            if os.path.islink(made.downloads) or os.path.isjunction(made.downloads):
                return {"error": "Couldn't undo it: that isn't the folder the tracker made any more, so it was left alone.", "final": True}
            st = os.stat(made.downloads)
            if getattr(st, "st_birthtime", at) > at + 60:   # (1602: taken away by hand since, and this one made by the player)
                return {"error": "Couldn't undo it: the Downloads folder there now isn't the one the tracker made, so it was left alone.", "final": True}
            ours = [x for x in os.listdir(made.downloads) if os.path.join(made.downloads, x) == made.folder]
            if len(os.listdir(made.downloads)) > len(ours) or ours and (not os.path.isdir(made.folder) or os.listdir(made.folder)):
                return {"error": "Couldn't undo it: there are things in the Downloads folder. Take those out first.", "final": True}
            for path in [made.folder] * len(ours) + [made.downloads]:
                os.rmdir(path)   # (never more than an empty folder)
    except OSError as e:
        return {"error": "Couldn't undo it: %s." % why(e)}
    gamechanges.note_downloads(h.store, game, undone=True)
    log.info("Studio: took the game's empty Downloads folder away again")
    return {"ok": True}
