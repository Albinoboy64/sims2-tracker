"""Studio 0.73, gate b: a test face template for the in-game check (does Create-a-Sim list a template the tracker made,
and does a Sim made from it save and load?).

It remakes one of the game's own templates (the adult female "Caus" face, afArchCaus) in the tracker's group, under
the tracker's own name and a family ID of its own, with studio/dbpf_write.py's face_template builders, then runs
studio/cc_check.py against the installed game and a Downloads folder, the same check MadeFolder.save runs. Nothing
is written into the game or into Downloads: the package goes into the folder you name, which must be outside both.
Copying it into the Legacy test copy's Downloads is a step of the in-game test itself, done by hand and undone after.

Usage:
  py tools/cc_template_test.py <output folder> [--game <game folder>] [--downloads <Downloads folder>] [--marked]

--marked makes the face 15% larger round its middle, so its picture in Create-a-Sim's template lists stands out
from the game's own (an exact copy of Caus looks the same as Caus there).
"""
import argparse
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import face3d                                   # noqa: E402
from studio import cc_check, dbpf_write          # noqa: E402

LEGACY = r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection"
LEGACY_DOWNLOADS = os.path.join(os.path.expanduser("~"), "Documents", "EA Games", "The Sims 2 Legacy", "Downloads")
SOURCE = "afarchcaus_tslocator_gmdc"
NAME = "s2t_gatebtest"
FAMILY = str(uuid.uuid5(uuid.NAMESPACE_URL, "sims2tracker:studio:gate-b-test"))   # the same every run
FILE = "S2T gate b test face"


def game_packages(game):
    out = []
    for root, _, files in os.walk(game):
        out += [os.path.join(root, f) for f in files if f.lower().endswith(".package")]
    return sorted(out)


def source_groups(game):
    """The game template's mesh as face_template's mesh groups (positions, normals and texture places per group)."""
    for path in game_packages(game):
        if os.path.basename(path).lower() != "casface.package":
            continue
        for t, g, i, i2, off, size, comp in face3d._package_index(path):
            if t != cc_check.T["GMDC"]:
                continue
            d = face3d.read_res(path, off, size, comp)
            if (face3d._sgname(d[:400]) or "").lower() != SOURCE:
                continue
            m = face3d.parse_gmdc(d)
            out = []
            for li, name, faces, *_ in m["groups"]:
                one = dict(m, groups=[(li, name, faces)])
                out.append({"name": name, "pos": face3d.element(one, face3d.E_POS),
                            "norm": face3d.element(one, face3d.E_NORM),
                            "uv": face3d.element(one, face3d.E_UV, "<2f"), "faces": list(faces)})
            return out
    return None


def marked(groups, by=1.15):
    """The same face 15% larger round the middle of its corners: unmistakable in Create-a-Sim's lists."""
    pts = [p for g in groups for p in g["pos"]]
    mid = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
    return [dict(g, pos=[tuple(m + (c - m) * by for c, m in zip(p, mid)) for p in g["pos"]]) for g in groups]


def inside(path, folder):
    path, folder = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(folder))
    return path == folder or path.startswith(folder.rstrip("\\/") + os.sep)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out")
    ap.add_argument("--game", default=LEGACY)
    ap.add_argument("--downloads", default=LEGACY_DOWNLOADS)
    ap.add_argument("--marked", action="store_true", help="a face 15%% larger, easy to tell apart in game")
    a = ap.parse_args(argv)
    if inside(a.out, a.game) or inside(a.out, a.downloads) or "downloads" in os.path.normcase(os.path.abspath(a.out)).split(os.sep):
        print("The output folder must be outside the game and any Downloads folder.")
        return 2
    groups = source_groups(a.game)
    if not groups:
        print(f"Couldn't find {SOURCE} in the game's CASFace.package.")
        return 1
    if a.marked:
        groups = marked(groups)
    res = dbpf_write.face_template(NAME, 8, 1, FAMILY, groups)
    raw = dbpf_write.package_bytes(res)
    world = cc_check.World.from_install(game_packages(a.game), a.downloads)
    rep = cc_check.check(raw, world)
    print(f"{len(res)} resources, {len(raw):,} bytes; checker: {'passed' if rep.ok else 'refused'}")
    for p in rep.problems:
        print("  " + p)
    for r in rep.resources:
        print(f"  {r['kind']:5s} {r['group']:08X} {r['instance']:08X} {r['instance2']:08X} {r['name'] or ''}")
    if not rep.ok:
        return 1
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, FILE + ".package")
    if os.path.exists(path):
        with open(path, "rb") as f:
            if f.read() == raw:
                print(f"Already there, unchanged: {path}")
                return 0
        print(f"A different file is already there: {path}")
        return 1
    with open(path, "xb") as f:
        f.write(raw)
    print(f"Written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
