# Sims 2 Tracker Studio's server: Put it back, after Undo.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

# (8.37, item 27; 8.44: every kind) What Studio made and Undo took out, saved again from the copy Undo kept, through
# MadeFolder.save as if new: the game closed, checked twice against the game and Downloads as they are now, recorded,
# Undo. The bytes are the ones that passed before; a clash with something added since refuses it. Each kind is checked by
# the rules it was made under, so what those need is worked out again from the game's own files, never kept with the copy.
PUT_BACK_PLACES = ("downloads", "savedsims", "music", "lotcatalog")


def can_put_back(made, file, place="downloads", station=None):
    """Whether Undo kept a copy of this made file that made_put_back can save again."""
    from studio import dbpf_write
    try:
        return made.has_undone(file, place, station)
    except dbpf_write.Refused:
        return False


def _put_back_world(h, install, made, rec, raw):
    """(cc_check's world for a made package from Downloads, or {"error"}): with the game's own models a made hairstyle
    copies, or the game's objects a made table or decor is a copy of."""
    from studio import hairstyles, sharing
    kind = rec.get("kind")
    world = _saved_sim_world(install, made.downloads)
    note = _shape_note(os.path.dirname(made.home), rec.get("sha256") or "")
    if note or kind == "clothes":   # (8.47: a new shape, checked against the game's files it copies)
        if not note:
            return {"error": "Couldn't put it back: the tracker has no note of what it was made from. Make it again in Make for the game."}
        if not h._planner_ready(h._get_planner()):
            return {"error": "Couldn't put it back: the game's 3D files aren't read yet. Try again in a moment."}
        return _shape_world(h, install, world, note)
    if kind not in ("hairstyle", "table", "decor") and not (kind == "covering" and str(rec.get("what") or "").split("“")[0].endswith("fence ")):
        return world
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return {"error": "Couldn't put it back: the game's 3D files aren't read yet. Try again in a moment."}
    if kind == "covering":   # (8.47: a fence is checked against the game's own)
        world.made_fences = _covering_source(planner, install)
        return world
    if "PHOTO_HAIR_IN_GAME" in (rec.get("uses") or ()):   # (29 Dec 2026: hair made from a photo, a copy of a style an age)
        keys = _photo_hair_note(os.path.dirname(made.home), rec.get("sha256") or "")
        return _photo_hair_world(h, install, world, keys) if keys else \
            {"error": "Couldn't put it back: the tracker has no note of which hairstyles it was made from. Make it again in Make for the game."}
    if kind == "hairstyle":
        recipe = sharing.recipe_of(os.path.dirname(made.home), rec.get("sha256") or "")
        if not recipe or recipe.get("kind") != "hairstyles":
            return {"error": "Couldn't put it back: the tracker has no note of which hairstyle it was made from. Make it again in Make for the game."}
        src = _hair_source(planner, install)
        try:
            first = hairstyles.chain(src, recipe["key"])
            chains = [first]
            for _, key in hairstyles.other_ages(src, recipe["key"], first):
                try:
                    chains.append(hairstyles.chain(src, key))
                except hairstyles.HairstyleError:
                    continue   # (an age that couldn't be copied when it was made either)
        except hairstyles.HairstyleError as e:
            return {"error": "Couldn't put it back: %s." % e}
        for ch in chains:
            world.add_copied([ch["cres"]] + ch["nodes"])
    else:
        src = _table_source(planner, install)
        world.allow_objects(src.objects(), src.scene)
    return world


def _lot_template_of(install, raw):
    """The parts of the game's template a made lot (bytes) was made from, found by its size and kind: what check_lot
    compares it with. None when the game has none."""
    import dbpf
    from studio import lots
    p = dbpf.Package("made lot", raw)
    d = lots.read_def(bytes(next(p.data(e) for e in p.entries if e[0] == lots.T_LOTDEF)))
    path = lots.templates(install).get(("community" if d["type"] == 1 else "home", d["width"] * 10, d["depth"] * 10))
    return _lot_parts(path) if path else None


def _needs_first(made, rec):
    """(1276) What this was made from, where that has been taken out too and would have to go back first: its name, or None."""
    recs = made.manifest()["made"]
    there = {tuple(x[:3]) for r in recs if not r.get("undone") for x in r.get("resources") or ()}
    needs = {tuple(n[:3]) for n in rec.get("needs_downloads") or ()} - there
    return next((r.get("what") for r in reversed(recs) if r.get("undone") and r["undone"].get("kept") and not r["undone"].get("back") and r.get("what")
                 and r.get("sha256") != rec.get("sha256") and needs & {tuple(x[:3]) for x in r.get("resources") or ()}), None)


def _worn_first(made, raw):
    """(2355) The make-up, facial hair, glasses or jewellery a saved Sim's file (bytes) wears that has been taken out too: its name, or None.
    Known by its family, which the Sim's face lists."""
    import dbpf
    from studio import cc_check, recolour
    recs = made.manifest()["made"]
    live = {r.get("sha256") for r in recs if not r.get("undone")}
    for r in reversed(recs):
        if not (r.get("undone") and r["undone"].get("kept") and not r["undone"].get("back") and r.get("what")) or r.get("kind") not in ("makeup", "accessories", "eyes") or r.get("sha256") in live:
            continue
        try:
            pk = dbpf.Package(os.path.join(made.home, r["undone"]["kept"]))
            fams = {str(recolour.props_of(recolour.cpf_items(pk.data(e))).get("family") or "") for e in pk.entries if e[0] in (cc_check.T["XTOL"], cc_check.T["XMOL"])}
        except (OSError, dbpf.Damaged, cc_check.Bad, ValueError, IndexError, struct.error):
            continue   # (its kept copy can't be read: nothing to name)
        if any(f and f.encode() in raw for f in fams):
            return r["what"]
    return None


def made_put_back(h, sc, body):
    """Put it back: body {"hood", "file"[, "place", "station", "sha"]}, as the made list and Tracker's changes name it
    (sha: which one, when two undone files share a name)."""
    import dbpf
    from studio import cc_check, dbpf_write, lots
    place, station, file = body.get("place", "downloads"), body.get("station"), body.get("file")
    sha = body.get("sha")
    if place not in PUT_BACK_PLACES or any(x is not None and not isinstance(x, str) for x in (station, sha)):
        raise Bad("bad request")
    _, install, made = _ingame_place(h, sc, body.get("hood", ""))   # (Bad: refused, as the other routes)
    if _game_running():
        return {"error": "Couldn't put it back: The Sims 2 is open. Close the game, then try again."}
    rec, raw = None, b""
    try:
        rec, raw = made.undone_bytes(file, place, station, sha)
        what, kind = rec.get("what") or "the made item", rec.get("kind")
        if not _made_switched_on(rec, raw):   # (audit of 8.47, item 29: a kind switched off again since it was made)
            return {"error": "Couldn't put it back: %s." % (
                "the tracker doesn't know what kind of thing it is" if place == "downloads" and kind not in MADE_KINDS
                else "it's a kind the tracker has stopped putting in the game for now")}
        uses = rec.get("uses") or ()
        folder = {"downloads": made.folder, "savedsims": made.saved_sims, "music": os.path.join(made.music, rec.get("station") or "")}.get(place)
        if folder and os.path.lexists(os.path.join(folder, file)):   # (a lot takes the lot bin's next free number)
            return {"error": "Couldn't put it back: a file with its name is in the game again. Take that one out first.", "final": True}
        if place == "music":
            new = made.save_song(file, raw, rec.get("station"), what)
        elif place == "lotcatalog":
            try:
                parts = _lot_template_of(install, raw)
            except (OSError, StopIteration, dbpf.Damaged, lots.LotError):
                parts = None
            if not parts:
                return {"error": "Couldn't put it back: the game's own empty lot it was made from couldn't be read. Try again."}
            new = made.save(None, raw, parts, what, place=place, kind=kind, uses=uses)
        elif place == "savedsims":
            from studio import savedsim, worn
            own = ()
            if "MADE_ACC_IN_GAME" in (rec.get("uses") or ()):   # (P3: made glasses or jewellery are looked up in the index, so it's read first)
                planner = h._get_planner()
                if not h._planner_ready(planner):
                    return {"error": "Couldn't put it back: the game's 3D files aren't read yet. Try again in a moment."}
                planner.install.ready(made.downloads)
                own = made_accessories(planner).values()
            world = _saved_sim_world(install, made.downloads)
            try:   # (1001: their glasses and jewellery, checked as when they first went in)
                notes = worn.notes_for(install, photo_accessories(), raw, own)
            except (dbpf.Damaged, savedsim.Cannot, struct.error):
                notes = []   # (the check below says what's wrong with it)
            except OSError as e:   # (1040: one of the game's own files gone, or held by something)
                log.warning("Studio: %s", e)
                return {"error": "Couldn't put it back: one of the game's files their glasses or jewellery come from couldn't be read. Try again."}
            world.add_worn(notes)
            new = made.save(file[:-len(".package")], raw, world, what, place=place, tag=rec.get("tag"), **({"uses": uses} if uses else {}))
        else:
            world = _put_back_world(h, install, made, rec, raw)
            if isinstance(world, dict):
                return world
            if kind in ("table", "decor"):
                from studio import measured, sharing
                try:
                    raw, was = measured.text_now(raw), raw
                except (measured.MeasuredError, cc_check.Bad, ValueError, IndexError):
                    was = raw   # (the check below says what's wrong with it)
                if raw is not was:   # (945: what it was made from is kept by the file's hash, so it goes along)
                    recipe = sharing.recipe_of(os.path.dirname(made.home), rec.get("sha256") or "")
                    if recipe:
                        sharing.keep_recipe(os.path.dirname(made.home), hashlib.sha256(raw).hexdigest(), recipe)
                    again_follows(sc, rec.get("sha256"), hashlib.sha256(raw).hexdigest())   # (E14)
            # (full colour: these are the very bytes the gate passed when they were made; a small one passes either way)
            new = made.save(file[:-len(".package")], raw, world, what, kind=kind, full_colour=True, uses=uses)
        try:
            made.note_put_back(file, new["file"], place, station, rec.get("sha256"))
        except dbpf_write.Refused as e:   # (it's in the game all the same: only the note that it was put back is missing)
            log.warning("Studio: %s", e)
    except dbpf_write.Refused as e:
        first = _needs_first(made, rec) if rec and "that isn't in the package, the game or Downloads" in str(e) else None
        if not first and place == "savedsims" and ("which isn't in Downloads" in str(e) or "aren't one of the game's own, unchanged" in str(e)):
            first = _worn_first(made, raw)
        if first:
            return {"error": "Couldn't put back %s: it needs %s, which was taken out too. Put that back first." % (what, first), "final": True}
        return {"error": re.sub(r"^Couldn't (?:save (.+?)|put (.+?) in the game): ", lambda m: "Couldn't put back %s: " % (m.group(1) or m.group(2)), str(e)),
                **({"final": True} if isinstance(e, dbpf_write.NoCopy) else {})}   # (1059: no "Try again." after it)
    return {"ok": True, "file": new["file"], "what": what}
