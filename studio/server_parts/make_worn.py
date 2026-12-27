# Sims 2 Tracker Studio's server: what a saved Sim wears, to start from in Make for the game (8.38).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

WORN_WHEN = ((1, "Everyday"), (32, "Formal"), (16, "Pyjamas"), (8, "Swimwear"), (512, "Athletic"), (4096, "Outerwear"))
AGE_BITS = {"Toddler": 1, "Child": 2, "Teen": 4, "Adult": 8, "Elder": 16, "Young Adult": 64}


def make_worn(h, sc, qs):
    """{"worn": [{"kind": "hair" or "clothes", "key", "label", "when", "what", "file"}]}: a saved Sim's own hairstyle and
    outfits at the age they are, as their character file has them, everyday first and each once. Only parts Make for the
    game can start from (one that isn't in the game or Downloads any more is left out). Read only."""
    import face3d
    hood, guid = qs.get("hood", [""])[0], qs.get("guid", [""])[0]
    if not re.fullmatch(r"[0-9a-f]{8}", guid):
        raise Bad("that Sim can't be found")
    got = _make_ready(h, sc, hood, "list what they wear")
    if isinstance(got, dict):
        return got
    planner, _, made = got
    hood_dir = h.watcher.hood_path(hood)
    path = face3d.character_file(hood_dir, guid) if hood_dir else None
    if not path:
        return {"worn": []}
    try:
        info = face3d.character_info(path)
    except (OSError, ValueError, IndexError, struct.error) as e:
        log.warning("Studio: couldn't read what %s wears: %s", guid, e)
        return {"error": "Couldn't read what they wear from your save. Try again."}
    sim = next((s for s in (h.store.hood(hood) or {}).get("sims", []) if s["guid"] == guid), {})
    bit = AGE_BITS.get(sim.get("age"), 8)
    own = next((v for a, v in info["outfits_by_age"].items() if a & bit and v), None) or info["outfits"]
    hair, clothes, out, seen = planner._hair_db()["by_key"], planner.install.idx.get("outfits", {}), [], set()
    for cat, when in WORN_WHEN:
        for part in (1, 8, 4, 16):
            key = own.get(cat, {}).get(part)
            if not key or key in seen:
                continue
            seen.add(key)
            if part == 1:
                p, v = hair.get(key), planner.install.idx.get("gzps", {}).get(key)
                if p and v and not p["name"].startswith("casie_"):
                    out.append({"kind": "hair", "key": key, "label": "%s, %s" % (_hair_words(p["stem"]), p["colour"]), "when": when,
                                "what": "hair", "file": _cc_file(planner, v[1], made.downloads)})
            else:
                v = clothes.get(key)
                if v and v[5] == part and not (v[6] or 0) & 1 and (_is_cc(planner, v[1]) or not v[0].startswith("casie_")) and not face3d.OUTFIT_BAD.search(v[0]):
                    out.append({"kind": "clothes", "key": key, "label": _clothes_label(v[0]), "when": when, "what": CLOTHES_WORD[part],
                                "file": _cc_file(planner, v[1], made.downloads)})
    out.sort(key=lambda x: x["kind"] != "hair")   # (hair first; the rest stay in the order above)
    return {"worn": out}
