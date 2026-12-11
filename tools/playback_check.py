r"""The research's check values for how the game plays its animations (R16, TS2Anthropometry\data\
playback_check_values.json), worked out from the game's own clips by face3d's key reader. Read only.

    py tools\playback_check.py <data folder> <playback_check_values.json>
    py tools\playback_check.py <data folder> --slopes

--slopes (a reading check only, it decides nothing): every timed key's stored slopes in every clip of the game's Sims
and Objects packages, against the slope of the line through its neighbouring keys. Read right, the median ratio is
about 1 and most are within 2% (the research found 73-80% on the adults' dances; the game uses the stored slopes
either way); read from the wrong place, few would be.

<data folder> is a tracker data folder whose 3D index is made (a scratch copy's data folder will do). Every row must
match within 0.00001; the exit code is 1 if any doesn't, or if a clip can't be found.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import face3d  # noqa: E402
import safefile  # noqa: E402

TOLERANCE = 1e-5


def find(planner, names):
    """{clip name: its bytes} for these clips, from the game's Sims and Objects packages."""
    idx = planner.install.idx
    pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"(sims0|objects\d)", os.path.basename(p).lower())]
    out = {}
    for p in pkgs:
        with safefile.open_shared(p) as fh:
            total = os.fstat(fh.fileno()).st_size
            for t, g, i, i2, off, size, comp in face3d._package_index(p):
                if t != face3d.T_ANIM or size > 1 << 22:
                    continue
                name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                if name in names and name not in out:
                    out[name] = face3d.read_res(p, off, size, comp)
        if len(out) == len(names):
            break
    return out


def slopes(planner):
    """As the research measured it (anim_blend_curves.md 1.4): each inner key's stored slope (kind 1's one, kind 2's in
    and out apiece) against the central difference through its neighbours, over every clip and over the adults'
    dance clips ("a-*dance*", where the research found 73-80% within 2% and a median ratio of 0.999)."""
    idx = planner.install.idx
    pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"(sims0|objects\d)", os.path.basename(p).lower())]
    seen, tally = set(), {"every clip": [0, 0, 0, []], "adults' dances": [0, 0, 0, []]}
    clips = 0
    for p in pkgs:
        with safefile.open_shared(p) as fh:
            total = os.fstat(fh.fileno()).st_size
            for t, g, i, i2, off, size, comp in face3d._package_index(p):
                if t != face3d.T_ANIM or size > 1 << 22:
                    continue
                name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                if not name or name in seen:
                    continue
                seen.add(name)
                try:
                    ch = face3d.anim_channels(face3d._read_from(fh, off, size, comp, total=total))
                except (ValueError, OSError):
                    continue
                clips += 1
                groups = [tally["every clip"]] + ([tally["adults' dances"]] if re.match(r"a-.*dance", name) else [])
                for chans in ch["targets"].values():
                    for c in chans:
                        for k in c["keys"]:
                            sl = getattr(k, "slopes", None)
                            for j in range(1, len(k) - 1) if sl else ():
                                (ta, va), (tb, vb) = k[j - 1], k[j + 1]
                                chord = (vb - va) / (tb - ta) if tb > ta else 0.0
                                if abs(chord) < 1e-9:
                                    continue
                                for s in {sl[j][0], sl[j][1]}:
                                    ratio = s / chord
                                    for g in groups:
                                        g[0] += 1
                                        g[1] += abs(ratio - 1) <= 0.02
                                        g[2] += ratio > 0
                                        if len(g[3]) < 400000:
                                            g[3].append(ratio)
    print("%d clips read" % clips)
    for label, (n, near, same, ratios) in tally.items():
        ratios.sort()
        print("%s: %d slopes, %.1f%% within 2%% of the central difference, %.1f%% the same sign, median ratio %.3f"
              % (label, n, 100 * near / max(1, n), 100 * same / max(1, n), ratios[len(ratios) // 2] if ratios else 0))


def main():
    if sys.argv[2:3] == ["--slopes"]:
        p = face3d.Planner(sys.argv[1], lambda: False)
        p.install.ready()
        return slopes(p)
    data, values = sys.argv[1], sys.argv[2]
    got = json.load(open(values, encoding="utf-8"))
    rows = got["rows"] + ([got["hula_recheck"]] if got.get("hula_recheck") else [])
    p = face3d.Planner(data, lambda: False)
    p.install.ready()
    clips = find(p, {r["clip"] for r in rows})
    bad, checks = 0, len(rows)
    for r in rows:
        d = clips.get(r["clip"])
        if d is None:
            print("missing", r["clip"])
            bad += 1
            continue
        ch = face3d.anim_channels(d)
        kind = 3 if r["channel_kind"].startswith("rotation") else 4
        keys = next((c["keys"] for chans in ch["targets"].values() for c in chans if c["name"] == r["channel"] and c["kind"] == kind), None)
        comp = "xyz".index(r["component"])
        got = face3d._key_at(keys[comp], float(r["time_ms"])) if keys else None   # (the channel on its own: R16's rows)
        ok = got is not None and abs(got - r["value"]) <= TOLERANCE
        bad += not ok
        print("%-4s %-45s %-14s %-8s %6d  want %.9f  got %s" % ("ok" if ok else "FAIL", r["clip"], r["channel"] + " " + r["component"],
                                                              r["key_kind"], r["time_ms"], r["value"], "%.9f" % got if got is not None else "-"))
    # the clip's clock stops at its header's length (R6, R16): a Sim posed past the end of a-sloppy-trashsalvage-start
    # holds the value at its header end (181.50), never its last key's (156.54, keyed 17 ms past it)
    d = clips.get("a2o-sloppy-trashsalvage-start_anim")
    if d:
        an = face3d.read_anim(d)
        sk = p._body_res("auskel_cres", face3d.read_skeleton)
        loc = {}
        face3d.pose_skeleton(sk, an, 3267.0, locals_out=loc)
        loc_end = {}
        face3d.pose_skeleton(sk, an, float(an["ticks"]), locals_out=loc_end)
        ok = loc == loc_end and abs(face3d._key_at(an["bones"]["r_hand"]["rot"][0], an["ticks"]) - 181.50390625) < TOLERANCE
        bad += not ok
        checks += 1
        print("%-4s the clip's clock stops at its header's length (posed at 3267 ms, held at %d)" % ("ok" if ok else "FAIL", an["ticks"]))
    print("%d of %d checks match" % (checks - bad, checks))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
