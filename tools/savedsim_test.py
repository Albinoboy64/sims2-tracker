"""Studio, saved Sim route (gates c and e): a test saved Sim for the in-game check (does Create-a-Sim offer a Sim
package put in the SavedSims folder, and can a Sim made from it be saved and loaded?).

It copies one of the game's premade Sims out of Catalog\\Bins\\globalcatbin.bundle.package (the 14 records each
premade has there: AGED, the baked face 0xCCCEF852, the skin GZPS, the face mesh chain, three 3IDR link lists and
the catalogue entry BINX) into a package of its own, moved from the premade's group to the group you choose
(0xFFFFFFFF, a package's own group, by default). References to the game's own clothes, skins and meshes stay as
they are. Nothing is written into the game or its user folder: the package goes into the folder you name, which must
be outside both. Copying it into the Legacy test copy's SavedSims folder is a step of the in-game test itself, done
by hand and undone after.

Usage:
  py tools/savedsim_test.py <output folder> [--game <game folder>] [--group 0xffffffff] [--pick N] [--name <file>]

--pick chooses which premade of that sex and --age (0 = the first in the file; AGED age 16 is elder, 8 adult).
--saved files it the way a Sim saved by Body Shop is filed (found on a real one, 10 Dec): its catalogue entry's
link list is cut to nothing, the "saved Sims" collection 0x0FFEFEFE:0x0FFE0001 and the AGED, and its bin is that
collection rather than the premades' own.
--fields aged,skin adds the fields a real saved Sim's AGED and skin GZPS carry and a premade's lack (product,
allowedparts, a creator ID and validparts on the AGED; version, product and priority on the skin).
--gender 1 (female) or 2 (male).
--face-from N swaps in the baked face (0xCCCEF852) of another premade of the same sex (gate g1: which record draws
the face, that or the face mesh).
"""
import argparse
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dbpf                          # noqa: E402
from studio import dbpf_write        # noqa: E402

LEGACY = r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection"
BINS = os.path.join("Base", "TSData", "Res", "Catalog", "Bins", "globalcatbin.bundle.package")
AGED, IDR, BINX, COLL = 0xAC598EAC, 0xAC506764, 0x0C560F39, 0x6C4F359D
SAVED_BIN = (COLL, 0x0FFEFEFE, 0x0FFE0001)
USER = os.path.join(os.path.expanduser("~"), "Documents", "EA Games", "The Sims 2 Legacy")


def cpf(d):
    """A property set as a dict (binary or XML; a kind this doesn't know ends the read)."""
    if d[:1] == b"<":
        return {k: (int(v) if v.isdigit() else v) for k, v in
                re.findall(r'key="([^"]+)"[^>]*>([^<]*)<', d.decode("utf-8", "replace"))}
    try:
        return _cpf(d)
    except (struct.error, UnicodeDecodeError):
        return {}


def _cpf(d):
    o, out = 10, {}
    for _ in range(struct.unpack_from("<I", d, 6)[0]):
        t, n = struct.unpack_from("<II", d, o)
        o += 8
        k = d[o:o + n].decode("latin1")
        o += n
        if t == 0x0B8BEA18:
            n = struct.unpack_from("<I", d, o)[0]
            v = d[o + 4:o + 4 + n].decode("latin1")
            o += 4 + n
        elif t == 0xCBA908E1:
            v, o = d[o], o + 1
        elif t == 0xABC78708:
            v, o = struct.unpack_from("<f", d, o)[0], o + 4
        else:
            v, o = struct.unpack_from("<I", d, o)[0], o + 4
        out[k] = v
    return out


def regroup_3idr(d, old, new):
    """A 3IDR list with every link into `old` moved to `new`."""
    d = bytearray(d)
    ver, n = struct.unpack_from("<II", d, 4)
    size = 16 if ver == 2 else 12
    for k in range(n):
        o = 12 + k * size + 4
        if struct.unpack_from("<I", d, o)[0] == old:
            struct.pack_into("<I", d, o, new)
    return bytes(d)


def set_uint(d, key, value):
    """A binary property set with one whole-number field changed in place."""
    k = struct.pack("<I", len(key)) + key.encode()
    at = d.index(k) + len(k)
    return d[:at] + struct.pack("<I", value) + d[at + 4:]


UINT, STR, INT = 0xEB61E4F7, 0x0B8BEA18, 0x0C264712
TEST_CREATOR = "53325453-7475-6469-6f00-000000000001"   # (a made-up creator ID for these tests only)
ADD = {AGED: [(UINT, "product", 0), (UINT, "allowedparts", 63), (STR, "creatorid", TEST_CREATOR),
              (UINT, "validparts", 0xFFFFFFFF)],
       0xEBCF3E27: [(UINT, "version", 6), (UINT, "product", 65535), (INT, "priority", 0)]}


def cpf_fields(d):
    """A binary property set as [(type, key, raw value bytes)], in file order."""
    o, out = 10, []
    for _ in range(struct.unpack_from("<I", d, 6)[0]):
        t, n = struct.unpack_from("<II", d, o)
        o += 8
        k = d[o:o + n].decode("latin1")
        o += n
        if t == STR:
            n = struct.unpack_from("<I", d, o)[0] + 4
        elif t == 0xCBA908E1:
            n = 1
        else:
            n = 4
        out.append((t, k, d[o:o + n]))
        o += n
    if o != len(d):
        raise SystemExit("property set not read to its end")
    return out


def with_fields(d, add):
    """A binary property set with fields set or added (whole numbers and strings)."""
    fields = cpf_fields(d)
    for t, k, v in add:
        raw = (struct.pack("<I", len(v)) + v.encode()) if t == STR else struct.pack("<i" if t == INT else "<I", v)
        at = [n for n, f in enumerate(fields) if f[1] == k]
        if at:
            fields[at[0]] = (t, k, raw)
        else:
            fields.append((t, k, raw))
    body = b"".join(struct.pack("<II", t, len(k)) + k.encode() + raw for t, k, raw in fields)
    return d[:6] + struct.pack("<I", len(fields)) + body


def premade(pkg, pick, gender=1, age=16):
    """(group, [entries]) of the pick'th elder premade (AGED age 16) of that sex in the bins package."""
    seen = 0
    for e in pkg.entries:
        if e[0] != AGED:
            continue
        a = cpf(pkg.data(e))
        if a.get("age") == age and a.get("gender") == gender and a.get("species") == 1:
            if seen == pick:
                return e[1], [x for x in pkg.entries if x[1] == e[1]]
            seen += 1
    raise SystemExit("no such premade")


def inside(path, folder):
    path, folder = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return path == folder or path.startswith(folder + os.sep)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--game", default=LEGACY)
    ap.add_argument("--group", default="0xffffffff")
    ap.add_argument("--pick", type=int, default=0)
    ap.add_argument("--name", default="S2T saved Sim test.package")
    ap.add_argument("--saved", action="store_true")
    ap.add_argument("--fields", default="")
    ap.add_argument("--gender", type=int, default=1)
    ap.add_argument("--face-from", type=int, default=-1)
    ap.add_argument("--age", type=int, default=16, help="AGED age flag: 8 adult, 16 elder, 4 teen, 2 child")
    a = ap.parse_args(argv)
    if inside(a.out, a.game) or inside(a.out, USER):
        raise SystemExit("the output folder must be outside the game and its user folder")
    new = int(a.group, 16)
    pkg = dbpf.Package(os.path.join(a.game, BINS))
    old, entries = premade(pkg, a.pick, a.gender, a.age)
    want = {"aged": AGED, "skin": 0xEBCF3E27}
    patch = {want[w] for w in a.fields.split(",") if w}
    old_text, new_text = ("0x%08x" % old).encode(), ("0x%08x" % new).encode()
    binx = next(e for e in entries if e[0] == BINX)
    res = []
    for t, g, i, i2, *_ in entries:
        d = pkg.data((t, g, i, i2) + tuple(_))
        if t == IDR:
            d = regroup_3idr(d, old, new)
        d = d.replace(old_text, new_text)   # (scene-graph names carry the group as text, same length)
        if a.saved and t == IDR and (g, i) == (binx[1], binx[2]):
            head = struct.unpack_from("<I", d)[0]   # (the list's own ID, kept; version 2: four numbers a link)
            d = (struct.pack("<3I", head, 2, 3) + struct.pack("<4I", 0, 0, 0, 0)
                 + struct.pack("<4I", *SAVED_BIN, 0) + struct.pack("<4I", AGED, new, 1, 0))
        if a.saved and t == BINX:
            d = set_uint(set_uint(d, "binidx", 1), "objectidx", 2)
        if t == 0xCCCEF852 and a.face_from >= 0:
            _, other = premade(pkg, a.face_from, a.gender, a.age)
            d = pkg.data(next(e for e in other if e[0] == 0xCCCEF852))
        if t in patch and i == 1:
            d = with_fields(d, ADD[t])
        res.append((t, new, i, i2, d))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, os.path.basename(a.name))
    with open(path, "wb") as f:
        f.write(dbpf_write.package_bytes(res))
    back = dbpf.Package(path)
    print(f"premade group 0x{old:08x} -> 0x{new:08x}: {len(res)} records, {os.path.getsize(path):,} bytes, read back "
          f"{len(back.entries)} records")
    print(path)


if __name__ == "__main__":
    main()
