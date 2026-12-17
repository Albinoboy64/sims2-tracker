"""How Sims died, from their urns and gravestones (17 Dec sitting, research r62). The save keeps a death's cause in one
place only: on the dead Sim's urnstone, in the file of the lot where it stands. Its state record's first (private)
attribute list holds attribute 1, the dead Sim's neighbour id (the instance of their SDSC record), and attribute 7,
the cause, set by the game's "Kill Sim" routine and copied on by "CT - Initialize UrnStone". The neighbourhood file and
the death memories don't carry it, so a Sim whose urn was sold, or a townie who died off a lot, has no cause.

Read only, with the files opened as the game allows (dbpf.Package), each lot file read again only when it changes."""
import glob
import os
import struct

import dbpf

T_OBJM, T_OBJT, T_XOBJ, T_XMTO = 0x4F626A4D, 0x6F626A74, 0x584F424A, 0x584D544F

# The game's urnstones (OBJD GUIDs from every pack's objects, r62): the aspiration ones, Moderate, Grilled Cheese, Pet
URNSTONES = {0x0DB66F06, 0x0F57F349, 0x2DB66EB0, 0x2ED43D0D, 0x6F57F44A, 0xADB66F48, 0xADB66FA6, 0xCDB66B3F, 0xF14A5922}

# Global BCON 0x130 "Death Types", as each way of dying passes it (r62; 9 has no writer), as words after "Died"
CAUSES = {0: "of hunger", 1: "from electrocution", 2: "by drowning", 3: "in a fire", 4: "of old age", 5: "of an illness",
          6: "from flies", 7: "of fright", 8: "from a falling satellite", 10: "from the cowplant",
          11: "peeking into a vampire's coffin", 12: "in sunlight", 13: "from Rally Forth",
          14: "from a wish for money gone wrong", 15: "in a hailstorm", 16: "from lightning", 17: "in a Murphy bed"}
OLD_AGE = 4

_cache = {}   # path -> ((mtime_ns, size), {nid: code})


def _lot_urns(path):
    """{neighbour id: cause code} of the urnstones on one lot file, {} when it has none or doesn't read."""
    try:
        st = os.stat(path)
    except OSError:
        return {}
    key = (st.st_mtime_ns, st.st_size)
    hit = _cache.get(path)
    if hit and hit[0] == key:
        return hit[1]
    out = {}
    try:
        p = dbpf.Package(path)
        by = {}
        for e in p.entries:
            if e[0] in (T_OBJM, T_OBJT, T_XOBJ, T_XMTO):
                by.setdefault((e[0], e[2] & 0xFFFF if e[0] in (T_XOBJ, T_XMTO) else e[2]), e)
        objt = next((e for (t, _), e in by.items() if t == T_OBJT), None)
        objm = by.get((T_OBJM, 1))
        if objt and objm:
            t = p.data(objt)
            urn_idx, o = set(), 76
            while o < len(t) - 4:   # (lotthings.read_objt's walk: guid, ..., the index at +24, a counted name, 8 bytes)
                guid, = struct.unpack_from("<I", t, o)
                idx, = struct.unpack_from("<H", t, o + 24)
                o += 28
                n = sh = 0
                while True:
                    c = t[o]
                    o += 1
                    n |= (c & 0x7F) << sh
                    sh += 7
                    if not c & 0x80:
                        break
                o += n + 8
                if guid in URNSTONES:
                    urn_idx.add(idx)
            if urn_idx:
                m = p.data(objm)
                version, count = struct.unpack_from("<I", m, 68)[0], struct.unpack_from("<I", m, 76)[0]
                for i in range(min(count, 20000)):
                    oid, idx = struct.unpack_from("<II", m, 80 + 8 * i)
                    if idx not in urn_idx:
                        continue
                    rec = by.get((T_XOBJ, oid)) or by.get((T_XMTO, oid))
                    if not rec:
                        continue
                    d = p.data(rec)
                    at = 104 + (4 if version > 214 else 0)
                    k, = struct.unpack_from("<h", d, at)
                    if 8 <= k <= 64:
                        a = struct.unpack_from("<%dh" % k, d, at + 2)
                        if a[1] > 0 and a[7] in CAUSES:
                            out[a[1]] = a[7]
    except (dbpf.Damaged, struct.error, IndexError, ValueError, OSError):
        out = {}
    if len(_cache) > 2000:
        _cache.clear()
    _cache[path] = (key, out)
    return out


def causes(hood_dir):
    """{neighbour id: cause code} for every urnstone on the neighbourhood's lots (its Lots folder, sub-
    neighbourhoods' lots included)."""
    out = {}
    for path in sorted(glob.glob(os.path.join(glob.escape(hood_dir), "Lots", "*.package"))):
        for nid, code in _lot_urns(path).items():
            out.setdefault(nid, code)
    return out
