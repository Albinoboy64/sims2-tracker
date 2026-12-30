# Sims 2 Tracker Studio's server: glasses and jewellery made in Make for the game, worn by photo Sims (P3, 30 Dec 2026).
# One part of studio_server.py, run in its namespace (see SERVER_PARTS there).
#
# A photo Sim keeps the game's look it was made from ("acc", as before) and, beside it, the made one's family ("macc": {menu: family}). Where the
# file has gone from Downloads, or their age has another mesh, they wear the game's own colour.

def made_accessories(planner):
    """{family: {"family", "name", "menu", "look": the game's (accessories.json), "item": its name there, "at": ["3f", ...], "mats": {mesh group: material},
    "tex": {mesh group: texture}}} of the colours in Sims 2 Tracker made that keep the game's own mesh. Read once for each reading of the index."""
    import ccscan
    import dbpf
    from studio import cc_check, makeup, recolour
    idx = planner.install.idx
    cache = _cache(planner)
    got = cache.get("_made_acc")
    if got and got[0] is idx:
        return got[1]
    T, table, out = cc_check.T, photo_accessories(), {}
    meshes = {}
    for name, x in table["items"].items():
        meshes.setdefault(ccscan.name_key(x["mesh"].lower() + "_cres", T["CRES"])[1:], []).append(name)
    pkgs = idx.get("pkgs") or []
    for path in pkgs[idx.get("cc_from", len(pkgs)):]:
        if os.path.basename(os.path.dirname(path)).lower() != cc_check.MADE_DIR.lower():
            continue
        try:
            pk = dbpf.Package(path)
            for e in pk.entries:
                if e[0] != T["XMOL"]:
                    continue
                props = recolour.props_of(recolour.cpf_items(pk.data(e)))
                refs = makeup.game_refs(pk.data(next(x for x in pk.entries if x[0] == T["3IDR"] and x[1:3] == e[1:3])))
                names = meshes.get(tuple(refs[props["resourcekeyidx"]][2:4]))
                family = str(props.get("family", "")).lower()
                if not names or not re.fullmatch(_GUID, family):
                    continue
                mats, tex = {}, {}
                for n in range(props["numoverrides"]):
                    ref, group = refs[props["override%dresourcekeyidx" % n]], str(props["override%dsubset" % n]).lower()
                    own = next((x for x in pk.entries if tuple(x[:4]) == tuple(ref)), None)
                    if own:
                        block = cc_check.read_rcol(pk.data(own), T["TXMT"])
                        mats[group], tex[group] = re.sub(r"(?i)_txmt$", "", block["name"]), planner._texname(block["block"]["textures"][0])
                for menu, looks in table["looks"].items():
                    for look, x in looks.items():
                        at = sorted(k for k, v in x["at"].items() if set(v) & set(names))
                        if at and mats and family not in out:
                            out[family] = {"family": family, "name": made_item_name(path) or "Custom", "menu": menu, "look": look, "items": names, "at": at, "mats": mats, "tex": tex}
        except (OSError, ValueError, KeyError, IndexError, StopIteration, struct.error, cc_check.Bad, recolour.RecolourError) as e:
            log.info("Studio: %s isn't offered to photo Sims: %s", os.path.basename(path), e)
    cache["_made_acc"] = (idx, out)
    return out


def made_worn(planner, spec, stage):
    """{menu: made_accessories()'s} of the made glasses and jewellery a photo Sim wears at a life stage, over the game's look of the same mesh."""
    if not spec.get("macc"):
        return {}
    all_of, at = made_accessories(planner), "%d%s" % (stage, spec["sex"])
    looks = photo_accessories()["looks"]
    return {menu: it for menu, fam in spec["macc"].items() for it in [all_of.get(fam)]
            if it and it["menu"] == menu and at in it["at"] and set(looks[menu].get((spec.get("acc") or {}).get(menu) or "", {}).get("at", {}).get(at, ())) & set(it["items"])}


def _photo_macc(v, acc):
    """A photo Sim's "macc", checked: {menu: family}, each beside a look of the game's in "acc"."""
    if not isinstance(v, dict) or any(k not in ACC_MENUS or not isinstance(x, str) or not re.fullmatch(_GUID, x) or re.fullmatch(_GAME_GUID, x) for k, x in v.items()):
        raise Bad("that photo Sim is damaged")
    return {k: x.lower() for k, x in sorted(v.items()) if k in (acc or {})}
