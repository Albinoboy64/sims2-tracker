# Sims 2 Tracker Studio's server: sharing from Studio.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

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
        return {"error": "Couldn't make the file: %s. Try again." % why(e)}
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
    """have(guid) -> bool for custom skins, colours and make-up on this PC (and hair and clothes, by key), or None while the
    game's 3D files aren't read."""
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
        parts = [planner.install.idx.get(k) or {} for k in ("gzps", "outfits")]
        return lambda g: str(g).lower() in seen or any(str(g).lower() in p for p in parts)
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
        return {"error": "Couldn't add it: %s. Try again." % why(e)}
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


