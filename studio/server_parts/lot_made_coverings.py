# Sims 2 Tracker Studio's server: walls and floors the player made in Make for the game, on the Lot maker's lots (8.45, OUTSTANDING 15).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

# A lot names a covering by its catalogue GUID, whoever made it, so a made one goes on as the game's own do. Switched on
# after the 22 Dec 2026 sitting: a made wall and floor on a placed, played and saved lot, each as made.
MADE_COVERINGS_ON_LOTS = True


def _made_coverings(made):
    """{"walls": [{"guid", "name", "cost", "group": "made", "made": True, "file"}], "floors": [...], "roofs": [...]} of the coverings made here that
    are still in Downloads as they were made."""
    import dbpf
    from studio import coverings, dbpf_write, outdoors
    out = {"walls": [], "floors": [], "roofs": []}
    try:
        rows = made.manifest()["made"]
    except dbpf_write.Refused:
        return out
    for r in rows:
        if r.get("kind") != "covering" or r.get("undone") or r.get("state") != "saved" or r.get("place", "downloads") != "downloads":
            continue
        try:
            with open(os.path.join(made.folder, r["file"]), "rb") as f:
                raw = f.read()
            if hashlib.sha256(raw).hexdigest() != r.get("sha256"):
                continue
            p = dbpf.Package("", raw)
            for e in [e for t in (coverings.COVER, outdoors.ROOF) for e in p.of_type(t)]:
                props = coverings.entry_props(p.data(e)) if e[0] == coverings.COVER else outdoors.entry_props(p.data(e), e[0], made=True)
                kind = coverings.kind_of(props) if props else ""
                if kind + "s" in out:
                    cost = props.get("cost", 0)
                    out[kind + "s"].append({"guid": "%08x" % props["guid"], "name": str(props.get("name") or "").strip() or r["file"][:-8],
                                            "cost": cost if isinstance(cost, int) and 0 <= cost <= 2000 else 0, "group": "made", "made": True, "file": r["file"]})
        except (OSError, ValueError, KeyError, struct.error, dbpf.Damaged) as e:
            log.info("Studio: a made covering couldn't be read for the Lot maker: %s", e)
    return out


def _lot_choices(install, made):
    """_lot_coverings with the player's own made walls and floors first."""
    game, mine = _lot_coverings(install), _made_coverings(made)
    return {**game, **{k: sorted(mine[k], key=lambda r: r["name"].lower()) + game[k] for k in mine}}


def _lot_made_files(cov, plan):
    """The files of the made walls and floors a plan uses, in order."""
    used = {g for x in plan.get("walls", []) for g in x[4:6]} | {x[2] for x in plan.get("floors", [])} | {plan.get("foundation")} | ({plan.get("roof")} if plan.get("roofs") else set())
    return sorted({r["file"] for k in ("walls", "floors", "roofs") for r in cov[k] if r.get("made") and r["guid"] in used})


def _lot_pack_files(made, names):
    """[sims2pack.PackedFile] of made walls, floors, tables and decor to go in a lot's Sims2Pack, so the friend's game has them; Bad, in words, if one has
    changed or gone."""
    import sims2pack
    out, rows = [], {r["file"]: r for r in made.manifest()["made"] if r.get("kind") in ("covering", "table", "decor") and not r.get("undone")}
    for n in names:
        try:
            with open(os.path.join(made.folder, n), "rb") as f:
                raw = f.read()
        except OSError as e:
            raise Bad("“%s” couldn't be read (%s)" % (n, e.strerror or e)) from None
        if n not in rows or hashlib.sha256(raw).hexdigest() != rows[n].get("sha256"):
            raise Bad("“%s” has changed since the tracker made it" % n)
        if not _made_switched_on(rows[n]):
            raise Bad("“%s” is a kind the tracker has stopped putting in the game for now" % n)
        what = re.sub(r"^the (?:shared )?", "", str(rows[n].get("what") or ""))
        out.append(sims2pack.PackedFile(n, _made_pack_type(rows[n], raw), raw, display_name=what[:200]))
    return out
