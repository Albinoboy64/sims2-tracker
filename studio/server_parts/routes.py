# Sims 2 Tracker Studio's server: the request handlers and route lists.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

_put_together = {}   # a script -> (the stamp of its files, its bytes)


def handle_get(h, path, qs):
    """A GET under /studio/ or /api/studio/. h is server.Handler; returns its reply."""
    if path.startswith("/studio/lib/"):
        name = path[len("/studio/lib/"):]
        if name not in MP_FILES:
            return h._send(404, {"error": "not found"})
        # (2051) asked about each time, by what's in it: these said to keep them for a week, under /studio/mp/, so after 8.99's newer MediaPipe
        # the browser could go on with 8.98's, or with some of each, which stops as it starts. So the address is another one now too.
        head = {"Cache-Control": "private, no-cache", "ETag": '"%s"' % MP_SHA256[name][:32]}
        if h.headers.get("If-None-Match") == head["ETag"]:
            return h._send(304, b"", MP_FILES[name], head)
        data = mp_file(name)
        if data is None:   # (changed or missing since it was checked: never served)
            return h._send(404, {"error": "Couldn't load Studio's pose model: its files changed since they were checked. Build the test copy again."})
        return h._send(200, data, MP_FILES[name], head)
    if path.startswith("/studio/"):
        name = path[len("/studio/"):]
        if name not in FILES or not os.path.isfile(os.path.join(WEB, name)):   # (bench.js isn't in the test build)
            return h._send(404, {"error": "not found"})
        # (8.33) scripts are put back together from their parts first: scene.js includes web/scene/ (pagefiles.py)
        if name.endswith(".js"):
            key = pagefiles.stamp(WEB, name)   # (2418) kept put together until one of its files changes
            kept = _put_together.get(name)
            if not kept or kept[0] != key:
                kept = _put_together[name] = (key, pagefiles.page_bytes(WEB, name))
            data = kept[1]
        else:
            with open(os.path.join(WEB, name), "rb") as f:
                data = f.read()
        # (0.35) a worker takes its rules from its own script's reply, not the page's: the same "talk only to this
        # tracker" rule (connect-src 'self'), so MediaPipe's usage log can't reach Google from there either, plus
        # 'wasm-unsafe-eval' for the model's WebAssembly
        return h._send(200, data, FILES[name], {"Content-Security-Policy": WORKER_POLICY} if name in ("mpworker.js", "ortworker.js") else None)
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
            return h._send(200, {"version": VERSION, "usage": sc.usage(), "online": ONLINE_ON})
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
        if path == "/api/studio/unsaved":   # (8.37, item 25)
            return h._send(200, _scenes(h).unsaved())
        if path == "/api/studio/picture":
            try:
                return h._send(200, _scenes(h).picture(qs.get("id", [""])[0]), "image/jpeg")
            except Gone as e:
                return h._send(404, {"error": str(e)})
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
                                near=qs.get("near", [""])[0] == "1", lit=(qs.get("lit", [""])[0] == "1") + 2 * (qs.get("on", [""])[0] == "1"), downloads=downloads)
            except Exception as e:  # noqa: BLE001 - one odd lot file shouldn't break the Studio
                log.info("Studio: lot %s couldn't be drawn: %s", lid, e, exc_info=True)
                return h._send(200, {"error": "Part of that lot's file couldn't be read."})   # (1179: not that it has no model)
            return h._send(200, got or {"error": "That lot's file has no model Studio can draw yet (the game makes one when the lot is saved)."})
        if path == "/api/studio/convert":   # (8.47)
            return h._send(200, video_convert_state(qs))
        if path == "/api/studio/convert/file":
            return video_convert_file(h, qs)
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
            if qs.get("colours", [""])[0] == "1":   # (8.47: what it could be recoloured in)
                got = _make_ready(h, _scenes(h), hood, "list its colours")
                return h._send(200, got if isinstance(got, dict) else lot_thing_colours(planner, got[1], hood_dir, lid, n))
            pairs = [x.split(":") for x in qs.get("dress", [""])[0].split(",") if x]
            if any(len(x) != 2 for x in pairs):
                raise Bad("bad request")
            dress = _item_dress(dict(pairs)).get("dress")
            try:
                got = lot_thing(planner, hood_dir, lid, n, dz, dress)
            except Exception:  # noqa: BLE001 - one odd lot file shouldn't break the Studio
                got = None
            return h._send(200, got or {"error": "It isn't on the lot any more (the lot may have been saved again in the game)."})
        if path == "/api/studio/wardrobe.json":   # (what an age and sex can wear: the game's and custom content)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            age, sex, kind = AGES.get(qs.get("age", [""])[0]), qs.get("sex", [""])[0], qs.get("kind", [""])[0]
            if age is None or sex not in ("f", "m") or kind not in ("outfit", "bottom", "hair", "underwear"):
                raise Bad("bad request")
            game = _game_of(h, qs.get("hood", [""])[0])
            if not game:
                return h._send(404, {"error": "no such neighbourhood"})
            downloads = discovery.downloads_of(game)
            with planner.__dict__.setdefault("_work", threading.Lock()):   # (that game folder's custom content, as sim_face reads it)
                planner.install.ready(downloads)
                items = wardrobe(planner, age, sex, kind, downloads)
            return h._send(200, {"items": items, "labels": wear_labels((x[1] for x in items), {x[1]: x[2] for x in items})})
        if path == "/api/studio/wardrobe/pic.json":   # (819: a picture of a top, bottom or outfit in that list)
            return h._send(200, clothes_pic(h, _scenes(h), qs))
        if path == "/api/studio/photo/sliders.json":   # (Create-a-Sim's sliders the fit uses, by name)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"sliders": {}, "reach": {}})
            names = planner.model.basis(3, "f")[0]
            got = {n: 1 for n in names if re.fullmatch(SLIDER, n) and n not in NOT_FITTED}
            got.update({n: 2 for n in TEMPLATES if n in names})   # (face templates: 0-1 mixes, which the dialog's slider list leaves out)
            gf = planner.game_faces()   # (N4: the ones to move by hand: all of the game's own, the few the photo fit leaves alone too)
            by_hand = gf.names_sliders if gf else [n for n in got if n not in TEMPLATES]
            return h._send(200, {"sliders": got, "reach": {n: slider_reach(n) for n in by_hand}, "spread": face_spread(gf)})
        if path == "/api/studio/photosim/ingame":   # (0.73b: the photo Sims put into this neighbourhood's game)
            return h._send(200, photo_sims_in_game(h, _scenes(h), qs.get("hood", [""])[0], qs.get("style", [""])[0], qs.get("sex", [""])[0]))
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
            head = {"Cache-Control": "private, no-cache", "ETag": '"%s"' % MODEL["sha256"][:32]}   # (2104: asked about each time, as 2051's files are)
            if h.headers.get("If-None-Match") == head["ETag"]:
                return h._send(304, b"", "application/octet-stream", head)
            return h._send(200, data, "application/octet-stream", head)
        if path == "/api/studio/made/again.json":   # (E14: Change it again)
            return h._send(200, made_again(h, _scenes(h), qs))
        if path == "/api/studio/made/pic.json":
            return h._send(200, made_pic(h, _scenes(h), qs))
        if path == "/api/studio/made/ready.json":   # (E15)
            return h._send(200, made_ready(h, _scenes(h), qs))
        if path == "/api/studio/recolours":   # (0.77: the recolours put into this neighbourhood's game)
            return h._send(200, recolours_in_game(h, _scenes(h), qs.get("hood", [""])[0]))
        if path == "/api/studio/make/drafts.json":   # (8.37, item 26: Carry on)
            return h._send(200, {"drafts": _maker_drafts(h).list()})
        if path == "/api/studio/make/items.json":   # (Make for the game, stage 1: what to start from)
            return h._send(200, make_items(h, _scenes(h), qs))
        if path == "/api/studio/make/worn.json":    # (8.38: a Sim's own hair and clothes)
            return h._send(200, make_worn(h, _scenes(h), qs))
        if path == "/api/studio/make/card.json":    # (8.37, item 47: a picture on each card)
            return h._send(200, make_card(h, _scenes(h), qs))
        if path == "/api/studio/tables.json":   # (Phase 6 stage 5: tables from their sizes)
            return h._send(200, tables_info(h, _scenes(h), qs))
        if path == "/api/studio/photohair.json":   # (29 Dec 2026: hair made from a photo)
            return h._send(200, photo_hair_info(h, _scenes(h), qs))
        if path == "/api/studio/photohair/view.json":
            return h._send(200, photo_hair_view(h, _scenes(h), qs))
        if path == "/api/studio/decor.json":    # (Phase 6 stage 6: decor from a photo)
            return h._send(200, decor_info(h, _scenes(h), qs))
        if path == "/api/studio/decor/model":   # (its photo-to-3D model's files, when they're here)
            if not decor_model_file(h, qs.get("file", [""])[0]):
                return h._send(404, {"error": "That part of the photo-to-3D model isn't here."})
            return None
        if path == "/api/studio/lots/thingpic.json":   # (8.61, plan 267)
            return h._send(200, lot_thing_pic(h, _scenes(h), qs))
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
            got = _scenes(h).photo_sims()
            return h._send(200, {**got, "labels": wear_labels(s.get(k) for s in got.get("sims") or () for k in ("oname", "bname", "sname") if isinstance(s.get(k), str))})
        if path == "/api/studio/photo/face.json":   # (a saved photo Sim by id, or one being made, by its spec)
            import face3d
            from studio import dbpf_write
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
                    spec = _photo_spec(json.loads(qs.get("spec", ["{}"])[0][:16000]))
                except (ValueError, RecursionError):
                    raise Bad("that Sim is damaged") from None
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
            mate = AGES.get(qs.get("mate", [""])[0])   # (1587: the other one's age, in a couple pose)
            if age is None or stance not in [""] + face3d.STANCE_KEYS + face3d.COUPLE_STANCE_KEYS + face3d.OBJECT_POSE_KEYS:
                raise Bad("bad request")
            try:
                wear, whair, low = _wear_args(qs)
                out = photo_face(planner, game, spec, qs.get("outfit", ["everyday"])[0], oseed, stance, age, whole=qs.get("view", [""])[0] != "face", lists=qs.get("lists", ["1"])[0] != "0", partner=mate)
                own = [(None, own_style_at(planner, spec, age), None)] if spec.get("style") and not whair else []   # (0.48: their own hairstyle; 1092: as it is at this age)
                kept = (spec.get("wears") or {}).get(qs.get("outfit", [""])[0])   # (N3: their own clothes for this kind of wear)
                if kept and not wear and qs.get("view", [""])[0] != "face":
                    own.append((kept[0], None, kept[1] or None))
                if spec.get("outfit") and not wear and qs.get("outfit", ["everyday"])[0] in ("", "everyday") and qs.get("view", [""])[0] != "face":   # (0.50: their own everyday clothes; the dialog's face alone needs none)
                    low1 = spec.get("bottom")
                    if not low1:
                        try:
                            low1 = _bottom_they_have(planner, _ingame_place(h, _scenes(h), qs.get("hood", [""])[0])[2], pid, spec) if pid else None   # (1217: the one they have in the game)
                        except (Bad, dbpf_write.Refused):
                            pass   # (no game folder here, or no record to read: one picked, as before)
                    own.append((spec["outfit"], None, low1))
                if own and own[-1][2]:   # (O2: their bottom gone, or not made for this age: their top still, with one picked for it)
                    own.insert(-1, own[-1][:2] + (None,))
                for o, hk, lo in own:   # (one not made for this age, or gone, leaves the game's)
                    try:
                        out = wear_on(planner, game, out, age, spec["sex"], stance, o, hk, tone=spec["tone"], skin_guid=spec.get("skin", ""),
                                      shape=face3d.body_shape(PHOTO_BODIES.get(spec.get("body"), 0) if age in (None, 2, 3, 4) else 0), bottom=lo, partner=mate, theirs=True)
                        if kept and o == kept[0]:
                            out["face"]["body"]["own"] = True
                    except Bad:
                        pass
                    except Exception as e:  # noqa: BLE001 - an odd custom content file shouldn't stop the Sim being drawn
                        log.info("Studio: a photo Sim's %s couldn't be put on: %s", "clothes" if o else "hairstyle", e)
                if wear or whair:
                    try:
                        out = wear_on(planner, game, out, age, spec["sex"], stance, wear, whair, tone=spec["tone"], skin_guid=spec.get("skin", ""), shape=face3d.body_shape(PHOTO_BODIES.get(spec.get("body"), 0) if age in (None, 2, 3, 4) else 0), bottom=low, partner=mate)
                    except Bad as e:
                        return h._send(200, {"error": "Couldn't put that on them: %s. Try another." % e})
                    except Exception:  # noqa: BLE001 - an odd custom content file shouldn't break the Studio
                        return h._send(200, {"error": "Couldn't put that on them: its file couldn't be read. Try another."})
                body = (out.get("face") or {}).get("body")
                if body and spec.get("outfit"):   # (1123, 1124: the ages their clothes don't go on at in the game, and why; body may be the game's instead)
                    body["kept_for"], body["kept_off"] = spec["outfit"], clothes_in_game(planner, spec["outfit"], spec["sex"], spec.get("bottom"))
                out["hair_cant"] = bool(spec.get("style") and _hair_cant(planner, spec["style"], 3 if age is None else age, spec["sex"]))   # (2287: the list says it only once it's been looked for)
                return h._send(200, out)
            except ValueError as e:
                return h._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't draw that Sim: part of the game's face files couldn't be read."})
            except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
                return h._send(200, {"error": "Couldn't draw that Sim: part of the game's face files couldn't be read. Try again."})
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
                    return h._send(200, {"videos": mvs.list(), "removed": _scenes(h).removed_videos()})
                if path == "/api/studio/mv/project":
                    got = mvs.get(q("id"))
                    if got.get("scene") is not None:   # (8.37: read back through the scene's own checker; a hand-edited one is left out)
                        try:
                            got["scene"] = check_scene(got["scene"])
                        except Bad:
                            got["scene"] = None
                    return h._send(200, got)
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
                    return h._send(200, {"videos": eds.list(), "removed": _scenes(h).removed_videos()})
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
        if path == "/api/studio/copysim/none.json":   # (2434)
            return h._send(200, cant_copy(h, qs.get("hood", [""])[0]))
        if path == "/api/studio/kept":
            return h._send(200, _scenes(h).kept(qs.get("hood", [""])[0], qs.get("guid", [""])[0]))
        if path == "/api/studio/extras":
            return h._send(200, {"extras": extras(h._get_planner())})
        if path == "/api/studio/furniture.json":   # (E13: every piece of the game's, for Scene's Add box)
            return h._send(200, scene_furniture(h, _scenes(h), qs))
        if path == "/api/studio/models":
            return h._send(200, {"models": object_models(h._get_planner(), qs.get("kind", [""])[0])})
        if path == "/api/studio/rooms":
            return h._send(200, room_materials(h._get_planner()) or {"error": "The game's 3D files aren't read yet."})
        if path == "/api/studio/roompic.json":   # (E11)
            planner = h._get_planner()
            return h._send(200, cover_pic(planner, qs.get("name", [""])[0]) if h._planner_ready(planner) else {"error": "The game's 3D files aren't read yet."})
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
        if path == "/api/studio/photo/hairlooks.json":   # (637: the picture-matching model's numbers for Downloads hairstyles)
            return h._send(200, hair_looks(h))
        if path == "/api/studio/photo/clotheslooks.json":   # (P1: the same for Downloads clothes)
            return h._send(200, hair_looks(h, *CLOTHES_LOOKS))
        if path == "/api/studio/photo/clotheslook/pic.json":   # (P1: a piece drawn large, to be compared by its shape)
            return h._send(200, clothes_look_pic(h, qs))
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
                items = hair_colours(planner, age, sex, key, discovery.downloads_of(game))
                return h._send(200, {"items": items, "labels": wear_labels((x[1] for x in items), {x[1]: x[2] for x in items})})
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
            only, low = None, qs.get("part", [""])[0] == "bottom"   # (637: the bottoms, to go with a top)
            if qs.get("trial", [""])[0] == "1":   # (Phase 4b, 2c: only the outfits being tried on)
                tr = trial_for(h, planner, game)
                if not tr:
                    return h._send(200, {"error": "Nothing is being tried on."})
                planner, only = tr["planner"], {k for k, v in tr["keys"].items() if v[0] == "outfit"}
            return h._send(200, outfit_looks(planner, age, sex, start, count, discovery.downloads_of(game), only=only, bottoms=low))
        if path == "/api/studio/petfaces.json":   # (0.94: a posed pet's expressions, by kind)
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"kinds": {}})
            try:
                return h._send(200, {"kinds": pet_expressions(planner)})
            except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio: no expressions for now
                log.info("Studio: pets' expressions couldn't be read", exc_info=True)
                return h._send(200, {"kinds": {}})
        if path == "/api/studio/piecemoves.json":   # (furniture that moves with the Sims on it)
            planner = h._get_planner()
            return h._send(200, piece_moves(planner) if h._planner_ready(planner) else {})
        if path == "/api/studio/pieceshapes.json":
            import face3d
            planner, key = h._get_planner(), qs.get("piece", [""])[0]
            model = next((o[2] for o in face3d.OBJECTS if o[0] == key), None)
            if not model:
                return h._send(404, {"error": "not found"})
            try:
                got = piece_shapes(planner, model, planner.object_stage(key)) if h._planner_ready(planner) else {}
            except Exception:  # noqa: BLE001 - one odd game file: the piece is drawn still
                got = {}
            return h._send(200, got)
        if path == "/api/studio/held.json":   # (0.46: things a Sim holds)
            planner, key = h._get_planner(), qs.get("item", [""])[0]
            if not key:
                return h._send(200, {"items": held_list(planner)})
            if key not in HELD_KEYS:
                return h._send(404, {"error": "not found"})
            if qs.get("way", [""])[0]:   # (E2: held as the game has it: the arms, and the thing in place)
                age, sex, hand = AGES.get(qs.get("age", [""])[0]), qs.get("sex", [""])[0], qs.get("hand", ["r"])[0]
                play, tick = qs.get("play", [""])[0] == "1", qs.get("tick", [""])[0]
                if not re.fullmatch(r"(\d{1,6}(\.\d{1,3})?)?", tick):
                    return h._send(400, {"error": "bad request"})
                try:
                    if play:   # (E8: the game's own movement for it)
                        got = hold_anim(planner, age, sex, key, qs["way"][0], float(tick) if tick else None) if h._planner_ready(planner) else None
                        return h._send(200, got or {"error": "The game's animation for that couldn't be read."})
                    got = hold_pose(planner, age, sex, key, qs["way"][0], hand) if hand in ("l", "r") and h._planner_ready(planner) else None
                except Exception:  # noqa: BLE001 - as below
                    got = None
                return h._send(200, got or {"error": "The game hasn't got that pose for this Sim."})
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
            if not re.fullmatch(r"[a-z0-9_]{1,60}", model) or key not in OBJ_FAMILY:
                return h._send(404, {"error": "not found"})
            try:
                got = scene_piece(planner, key, model)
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
        if path == "/api/studio/pieces":   # (audit of 8.47, item 6: a request over MAX_BODY, a piece at a time)
            return big_request(h, body)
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
            try:
                return h._send(200, sc.save_sound(body.get("data"), body.get("name")))
            except Bad as e:   # (620) about the file itself: trying again won't help
                return h._send(400, {"error": str(e), "final": True})
        if path == "/api/studio/photosim":
            return h._send(200, sc.save_photo_sim(body.get("sim"), body.get("id")))
        if path == "/api/studio/copysim":   # (N2: a Sim in the player's game, read into a record to change; nothing of theirs is written to)
            return h._send(200, copy_sim(h, sc, body))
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
        if path == "/api/studio/photo/hairlooks":
            return h._send(200, hair_looks_keep(h, body))
        if path == "/api/studio/photo/clotheslooks":
            return h._send(200, hair_looks_keep(h, body, *CLOTHES_LOOKS))
        if path == "/api/studio/online/stop":
            if body:
                raise Bad("bad request")
            return h._send(200, {"job": _finder(h).stop()})
        if path == "/api/studio/photosim/ingame/undo":
            return h._send(200, photo_sim_out_of_game(h, sc, body))
        if path == "/api/studio/recolour/undo":
            return h._send(200, recolour_out_of_game(h, sc, body))
        if path == "/api/studio/made/putback":   # (8.37, item 27: Put it back, after Undo)
            return h._send(200, made_put_back(h, sc, body))
        if path == "/api/studio/made/again":   # (E14: what a thing just put in the game was made with, and a picture of it)
            return h._send(200, made_again_keep(h, sc, body))
        if path == "/api/studio/made/downloads":   # (E15)
            return h._send(200, make_downloads(h, sc, body))
        if path == "/api/studio/made/downloads/undo":   # (1365)
            return h._send(200, unmake_downloads(h, sc, body))
        if path == "/api/studio/make/draft/keep":   # (8.37, item 26: Make for the game's drafts)
            return h._send(200, _maker_drafts(h).keep(body.get("draft"), body.get("id") or None))
        if path == "/api/studio/make/draft":
            return h._send(200, _maker_drafts(h).get(body.get("id")))
        if path == "/api/studio/make/draft/forget":
            return h._send(200, _maker_drafts(h).forget(body.get("id")))
        if path == "/api/studio/make/draft/unforget":
            return h._send(200, _maker_drafts(h).unforget(body.get("id")))
        if path == "/api/studio/make/plan":   # (Make for the game, stage 1)
            return h._send(200, make_plan(h, sc, body))
        if path == "/api/studio/make/preview":
            return h._send(200, make_preview(h, sc, body))
        if path == "/api/studio/make":
            return h._send(200, make_into_game(h, sc, body))
        if path == "/api/studio/make/check":
            return h._send(200, make_check(h, sc, body))
        if path == "/api/studio/convert":   # (8.47)
            return h._send(200, video_convert(sc, body))
        if path in PHOTO_HAIR_ROUTES:   # (29 Dec 2026: hair made from a photo)
            return h._send(200, PHOTO_HAIR_ROUTES[path](h, sc, body))
        if path in SHAPE_ROUTES:   # (8.47: new shapes of clothes, hair, glasses and jewellery)
            return h._send(200, SHAPE_ROUTES[path](h, sc, body))
        if path == "/api/studio/tables/shape":   # (8.47)
            return h._send(200, tables_shape(body, h._get_planner()))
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
                raise Bad("those face points didn't arrive properly")
            planner = h._get_planner()
            if not h._planner_ready(planner):
                return h._send(200, {"error": "The game's 3D files aren't read yet."})
            ws = body.get("w")   # (0.67, B1: how much each point counts, 0..1; a smiling mouth counts for less)
            if ws is not None and not (isinstance(ws, list) and len(ws) == len(rows)):
                raise Bad("those face points didn't arrive properly")
            ws = [_num(x, 0, 1) for x in ws] if ws is not None else None
            rep = {}
            if PHOTO_GAME_MODEL:
                aim = body.get("aim")   # (0.67a: the learned mapping's guess, each slider held towards it; measuring for now)
                if aim is not None and not (isinstance(aim, dict) and len(aim) <= 200 and all(isinstance(k, str) and re.fullmatch(SLIDER, k) for k in aim)):
                    raise Bad("those face points didn't arrive properly")
                aim = {k: _num(v, -GAME_LIMIT, GAME_LIMIT) for k, v in aim.items()} if aim else None
                fit = photo_fit(planner, body["sex"], rows, deltas, _num(body.get("wz", 0.3), 0, 1), _num(body.get("strength", 1), 0, 2),
                                _num(body.get("limit", 1), 0.5, GAME_LIMIT), _num(body.get("templates", 0), 0, 100), weights=ws, report=rep,
                                aim=aim, aim_hold=_num(body.get("aimHold", 1), 0, 1000), age=PHOTO_AGES.get(body.get("age") or "Adult", 3))
            else:
                fit = photo_fit_tracker(planner, body["sex"], rows, deltas, _num(body.get("wz", 0.3), 0, 1), _num(body.get("strength", 1), 0, 2),
                                        _num(body.get("limit", 1), 0.5, GAME_LIMIT), _num(body.get("templates", 0), 0, 100))
            return h._send(200, {"fit": fit, **rep,
                                 "v": PHOTO_SPEC if PHOTO_GAME_MODEL else 1})   # (which model the fit is in, kept with the photo Sim)
        if path == "/api/studio/video/fetch":   # (only on the player's button press: a direct link to a video file)
            from studio import video
            try:
                return h._send(200, video.fetch(body.get("url"), os.path.join(sc.root, "videos")))
            except video.VideoError as e:
                raise Bad(str(e)) from None
        if path == "/api/studio/video/drop":   # (810) a copy discarded: the tracker's copy of its video, unless something saved has it
            from studio import video
            if not isinstance(body.get("id"), str) or not re.fullmatch(r"[0-9a-f]{16}", body["id"]):
                raise Bad("bad request")
            return h._send(200, {"gone": video.drop(os.path.join(sc.root, "videos"), body.get("id"), sc.root)})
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
                    scene = check_scene(body["scene"]) if body.get("scene") is not None else None   # (8.37, item 30: the scene it's made in)
                    return h._send(200, mvs.save(mid if mid else None, body.get("project"), body.get("video"), os.path.join(sc.root, "videos"), scene))
                if path == "/api/studio/mv/part":
                    return h._send(200, mvs.save_part(body.get("id"), body.get("n"), body.get("who"), body.get("data")))
                if path == "/api/studio/mv/out":
                    return h._send(200, mvs.out(body.get("id"), body))
                if path == "/api/studio/mv/drop":
                    return h._send(200, mvs.drop_parts(body.get("id")))
                if path == "/api/studio/mv/delete":
                    return h._send(200, mvs.delete(body.get("id")))
                if path == "/api/studio/mv/restore":   # (8.35: Undo for Remove)
                    return h._send(200, mvs.restore(body.get("id")))
            except musicvideo.MusicVideoError as e:
                raise Bad(str(e)) from None
            except Exception as e:  # noqa: BLE001 - a full disk or a file in use: said plainly
                if not isinstance(e, OSError):
                    raise
                raise Bad("the tracker couldn't write it (" + why(e) + ")") from None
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
                raise Bad("the tracker couldn't write it (" + why(e) + ")") from None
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
        if path == "/api/studio/unsaved":   # (8.37, item 25: set aside, or taken off the list)
            if "forget" in body:
                return h._send(200, sc.unsaved_forget(body.get("forget")))
            return h._send(200, sc.set_aside(body.get("scene")))
        if path == "/api/studio/autosave":
            if body.get("clear") is True:
                return h._send(200, sc.clear_autosave())
            return h._send(200, sc.autosave(body.get("scene"), aside=body.get("aside") is True))
    except Bad as e:
        return h._send(400, {"error": str(e)})
    return h._send(404, {"error": "not found"})


# Every route Studio serves (a test checks each handler's path is listed; one example for each pattern), so the
# cross-site and hostile-request checks cover them all
GET_ROUTES = ["/api/studio/copysim/none.json", "/api/studio/photohair.json", "/api/studio/photohair/view.json", "/api/studio/info", "/api/studio/scenes", "/api/studio/scene", "/api/studio/autosave", "/api/studio/unsaved", "/api/studio/picture", "/api/studio/extras", "/api/studio/poses", "/api/studio/kept", "/api/studio/mysounds", "/api/studio/mysound", "/api/studio/sounds", "/api/studio/video", "/api/studio/helper", "/api/studio/helper/status", "/api/studio/front", "/api/studio/photosims", "/api/studio/photosim/ingame", "/api/studio/online/find", "/api/studio/online/picture", "/api/studio/online/model", "/api/studio/online/try", "/api/studio/gamesongs", "/api/studio/radiosong", "/api/studio/recolours", "/api/studio/make/drafts.json", "/api/studio/make/items.json", "/api/studio/make/card.json", "/api/studio/make/view.json", "/api/studio/lots/start.json", "/api/studio/lots/health.json", "/api/studio/lots/history.json", "/api/studio/lots/things.json", "/api/studio/tables.json", "/api/studio/decor.json", "/api/studio/decor/model", "/api/studio/photo/face.json", "/api/studio/photo/sliders.json", "/api/studio/wardrobe.json", "/api/studio/lots.json", "/api/studio/lot.json", "/api/studio/lotthing.json",
              "/api/studio/sim/1~N001/00000001.json", "/api/studio/uses/1~N001/00000001.json", "/api/studio/use/1~N001/00000001.json", "/api/studio/moves/1~N001/00000001.json",
              "/api/studio/move/1~N001/00000001.json", "/api/studio/kids/00000001/00000002.json", "/api/studio/pair.json", "/api/studio/gamedancepair.json", "/api/studio/kidpairs.json", "/api/studio/kidpair.json", "/api/studio/pairprop.json", "/api/studio/sounds/voices1.json", "/api/studio/voices.json", "/api/studio/voicerun.wav",
              "/api/studio/sound/voices1/00000001.wav", "/api/studio/models", "/api/studio/rooms", "/api/studio/roompic.json", "/api/studio/room", "/api/studio/object/sofa.json", "/api/studio/piecemoves.json", "/api/studio/pieceshapes.json", "/api/studio/space", "/api/studio/ccfurniture.json", "/api/studio/ccobject.json", "/api/studio/held.json", "/api/studio/petfaces.json", "/api/studio/photo/hairs.json", "/api/studio/photo/hairlooks.json", "/api/studio/photo/clotheslooks.json", "/api/studio/photo/clotheslook/pic.json", "/api/studio/photo/custom.json", "/api/studio/sim/wear.json", "/api/studio/photo/haircolours.json", "/api/studio/photo/outfits.json",
              "/api/studio/mv/list", "/api/studio/mv/project", "/api/studio/mv/video", "/api/studio/mv/part", "/api/studio/mv/file",
              "/api/studio/edit/list", "/api/studio/edit/project", "/api/studio/edit/media", "/api/studio/edit/scene", "/api/studio/edit/pictures", "/api/studio/edit/file", "/api/studio/edit/sim",
              "/api/studio/lots/thingpic.json", "/api/studio/furniture.json", "/api/studio/made/again.json", "/api/studio/made/pic.json", "/api/studio/made/ready.json", "/api/studio/wardrobe/pic.json", "/api/studio/share/file", "/api/studio/share/made", "/api/studio/make/worn.json", "/api/studio/convert", "/api/studio/convert/file"]
POST_ROUTES = ["/api/studio/copysim", "/api/studio/photohair/get", "/api/studio/photohair/stopget", "/api/studio/photohair/remove", "/api/studio/photohair/start", "/api/studio/photohair/cancel",
               "/api/studio/photohair/check", "/api/studio/photohair/put", "/api/studio/pieces", "/api/studio/photo/hairlooks", "/api/studio/photo/clotheslooks", "/api/studio/photosims/wearing", "/api/studio/clear", "/api/studio/scene", "/api/studio/scene/delete", "/api/studio/scene/restore", "/api/studio/autosave", "/api/studio/unsaved", "/api/studio/picture", "/api/studio/pose", "/api/studio/pose/delete", "/api/studio/keep", "/api/studio/kept/delete", "/api/studio/kept/restore", "/api/studio/mysound", "/api/studio/video/fetch", "/api/studio/video/drop", "/api/studio/video/part", "/api/studio/helper/start", "/api/studio/helper/cancel", "/api/studio/photosim", "/api/studio/photosim/delete", "/api/studio/photosim/ingame", "/api/studio/photosim/ingame/undo", "/api/studio/online/find", "/api/studio/online/stop", "/api/studio/online/model/get", "/api/studio/decor/model/get", "/api/studio/online/try", "/api/studio/online/try/clear", "/api/studio/gamesong/piece", "/api/studio/gamesong", "/api/studio/gamesong/undo", "/api/studio/recolour/undo", "/api/studio/made/putback", "/api/studio/made/again", "/api/studio/made/downloads", "/api/studio/made/downloads/undo", "/api/studio/make/draft/keep", "/api/studio/make/draft", "/api/studio/make/draft/forget", "/api/studio/make/draft/unforget", "/api/studio/make/plan", "/api/studio/make/preview", "/api/studio/make", "/api/studio/make/check", "/api/studio/convert", "/api/studio/shapes/plan", "/api/studio/shapes/move", "/api/studio/shapes/obj", "/api/studio/shapes/check", "/api/studio/shapes/put", "/api/studio/tables/shape", "/api/studio/tables/check", "/api/studio/tables/put", "/api/studio/decor/shape", "/api/studio/decor/check", "/api/studio/decor/put", "/api/studio/lots/preview", "/api/studio/lots/view", "/api/studio/lots/check", "/api/studio/lots/keep", "/api/studio/lots/sims2pack", "/api/studio/lots/area", "/api/studio/lots/building", "/api/studio/lots/colours", "/api/studio/lots/scan", "/api/studio/lots/planread", "/api/studio/made/sims2pack", "/api/studio/lots/plan", "/api/studio/lots/forget", "/api/studio/lots/unforget", "/api/studio/lots/put", "/api/studio/lots/undo", "/api/studio/lots/family", "/api/studio/lots/family/undo", "/api/studio/photo/fit", "/api/studio/bench",
               "/api/studio/mv/save", "/api/studio/mv/part", "/api/studio/mv/out", "/api/studio/mv/drop", "/api/studio/mv/delete", "/api/studio/mv/restore",
               "/api/studio/edit/save", "/api/studio/edit/media", "/api/studio/edit/scene", "/api/studio/edit/picture", "/api/studio/edit/mv", "/api/studio/edit/out", "/api/studio/edit/delete", "/api/studio/edit/restore", "/api/studio/edit/offpage", "/api/studio/edit/onpage",
               "/api/studio/share/plan", "/api/studio/share/make", "/api/studio/share/upload", "/api/studio/share/read", "/api/studio/share/add",
               "/api/studio/share/made/put", "/api/studio/share/made/remove"]
