# Sims 2 Tracker Studio's server: how a made lot looks from the neighbourhood (studio/lotmodel.py).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

# (8.44, OUTSTANDING 56) The game's templates have a flat model for the neighbourhood view and it draws a new one only
# when something is built in Build mode, so a made house showed as bare ground.
MODEL_IN_GAME = True   # (switched on in 8.44: on 22 Dec two made houses showed from the neighbourhood, each as itself; one was
# moved into, played and saved and still showed, and once a wall was built there the game drew its own over it)


def _lot_paint(planner):
    """lotmodel's paint for the coverings the game (or Downloads) has: a wall's picture shrunk to 8 pixels a tile and a
    metre, a floor's or roof's mean colour; None for one that can't be read."""
    import face3d
    from studio import lotmodel, lotwalls

    def shrunk(tex, w_, h_, part=(0, 1, 0, 1)):
        w, h, px = planner.tex._load(tex, face3d.TEXTURE_SIZE, get=lambda k: planner._obj_res("txtr", k))
        x0, y0, wide, high = part[0] * w, part[2] * h, (part[1] - part[0]) * w, (part[3] - part[2]) * h
        out = []
        for j in range(h_):
            row = []
            for i in range(w_):
                xs = range(int(x0 + i * wide / w_), max(int(x0 + i * wide / w_) + 1, int(x0 + (i + 1) * wide / w_)))
                ys = range(int(y0 + j * high / h_), max(int(y0 + j * high / h_) + 1, int(y0 + (j + 1) * high / h_)))
                at = [4 * (y * w + x) for y in ys for x in xs]
                row.append(tuple(sum(px[o + c] for o in at) // len(at) for c in (0, 1, 2)))
            out.append(row)
        return out

    def paint(kind, g):
        try:
            if kind == "roof":
                name = roof_patterns(planner).get(g) or _catalog_scripts(planner)["roofs"].get(g)
                r, c = ROOF_PLAIN
                return shrunk(name, 1, 1, (c / ROOF_CELLS, (c + 1) / ROOF_CELLS, r / ROOF_CELLS, (r + 1) / ROOF_CELLS))[0][0] if name else None
            name = floor_materials(planner).get(g) or (_catalog_scripts(planner)["walls"].get(g) if kind == "wall" else None)
            tex = _cover_texture(planner, name) if name else None
            if not tex:
                return None
            return shrunk(tex, lotmodel.PER, int(lotwalls.STOREY * lotmodel.PER)) if kind == "wall" else shrunk(tex, 1, 1)[0][0]
        except Exception as e:  # noqa: BLE001 - one odd covering is drawn plain rather than stopping the lot
            log.info("Studio: a covering couldn't be read for a lot's model: %s", e)
            return None
    return paint


def _lot_with_model(h, lot, things=(), offered=None):
    """The lot with its distance model in place of the template's flat one. Until the game's 3D files are read, its walls,
    floors and roofs are drawn in plain colours."""
    from studio import lotmodel, lotthings
    openings = []
    for x in things:
        kind = (offered or {}).get(x[0], {}).get("kind")
        if kind in ("door", "window"):
            ax, ay, bx, by = lotthings.WALL_EDGE[x[3]]
            openings.append((x[1] + min(ax, bx), x[2] + min(ay, by), ax == bx, x[4], kind))
    planner = h._get_planner()
    paint = _lot_paint(planner) if h._planner_ready(planner) else lambda kind, g: None
    lot["resources"] = lotmodel.add(lot["resources"], paint, openings)
    return lot
