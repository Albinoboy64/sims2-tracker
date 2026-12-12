r"""Before-and-after checks for the package readers every part of the tracker shares (dbpf.py, ccscan.py and the
3D faces' index reader), on real files. Read only: it never writes anywhere but its own output file.

    py tools\reader_regress.py run <out.json> <label>=<folder> ... [--code <folder>] [--data] [--workers N]
    py tools\reader_regress.py compare <before.json> <after.json> [--expect <pattern> ...]

run: every .package under each folder, read by the tracker's code (or by another copy of it with --code, for
example the code as it was, unpacked with git archive). For each file it keeps a hash of:
- index: what dbpf.read_index gives (entries, which parts are compressed, entry size), or the error;
- faces: face3d._package_index (the 3D faces' and Downloads index);
- scan: ccscan.read_package's record (the Downloads check), with a zero count of parts past the end and empty
  lists of parts listed twice and of material shaders left out (older code has none of them);
- data (with --data): every part's bytes as dbpf.Package gives them (the save reader's view), or the error.
With the current code it also counts, per file, the game's loader rules the file meets (research G8), for the
report.

compare: lists every key whose hash differs, new or missing. Keys matching an --expect pattern (a regular
expression) are expected to change and are listed apart; the exit code is 1 if anything else changed.
"""
import argparse
import hashlib
import json
import os
import re
import sys

_mods = {}


def _load(code):
    root = os.path.abspath(code) if code else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    import ccscan  # noqa: E402
    import dbpf  # noqa: E402
    import face3d  # noqa: E402
    _mods.update(dbpf=dbpf, ccscan=ccscan, face3d=face3d)


def _h(obj):
    return hashlib.blake2b(json.dumps(obj, sort_keys=True, default=str).encode(), digest_size=12).hexdigest()


def _err(e):
    return f"error:{type(e).__name__}:{getattr(e, 'why', '')}"


def _stats(raw, dbpf):
    """Which of the game's loader rules (G8) this file touches: counts for the report."""
    out = {}
    if not hasattr(dbpf, "header") or len(raw) < 96 or raw[:4] != b"DBPF":
        return out
    import struct
    major, minor = struct.unpack_from("<2I", raw, 4)
    cnt, off, isize, hcnt, hoff, hsize, itype = struct.unpack_from("<7I", raw, 0x24)
    out["version"] = f"{major}.{minor}"
    out["itype"] = itype
    out["holes"] = 1 if hcnt else 0
    out["empty"] = 1 if cnt == 0 else 0
    try:
        entries, comp, wide = dbpf.read_index(lambda o, n: raw[o:o + n], len(raw), bad_entry="keep")
    except dbpf.Damaged as e:
        out["refused"] = e.why
        return out
    out["past_end"] = sum(1 for e in entries if e[4] + e[5] > len(raw))
    dirs = [e for e in entries if e[0] == dbpf.T_DIR]
    out["dir"] = 1 if any(e[:4] == dbpf.DIR_KEY for e in dirs) else 0
    out["other_dir"] = sum(1 for e in dirs if e[:4] != dbpf.DIR_KEY)
    out["compressed"] = len(comp)
    sizes = {}
    for e in entries:
        sizes.setdefault(e[:4], e[5])
    # parts the DIR lists that are stored no smaller than listed (read raw by the game)
    listed_raw = 0
    for e in dirs:
        if e[:4] != dbpf.DIR_KEY or e[4] + e[5] > len(raw):
            continue
        rs = 20 if wide else 16
        d = raw[e[4]:e[4] + e[5]]
        for q in range(0, len(d) - rs + 1, rs):
            key = struct.unpack_from("<4I", d, q) if wide else struct.unpack_from("<3I", d, q) + (0,)
            size = struct.unpack_from("<I", d, q + rs - 4)[0]
            if key in sizes and sizes[key] >= size:
                listed_raw += 1
        break
    out["listed_raw"] = listed_raw
    sig11 = mismatch = 0
    first = {}
    for e in entries:
        first.setdefault(e[:4], e)
    for key, size in comp.items():     # (the block's own size against the list: 12 bytes each, nothing unpacked)
        e = first[key]
        block = raw[e[4]:e[4] + min(e[5], 12)]
        if block[4:6] == b"\x11\xfb":
            sig11 += 1
        try:
            if dbpf.qfs_size(block)[0] != size:
                mismatch += 1
        except ValueError:
            mismatch += 1
    out["sig11fb"] = sig11
    out["size_mismatch"] = mismatch
    return out


def one(job):
    """The hashes for one file: {key: hash}, plus the rule counts."""
    path, label, rel, data = job
    dbpf, ccscan, face3d = _mods["dbpf"], _mods["ccscan"], _mods["face3d"]
    out = {}
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        return label, rel, {"read": _err(e)}, {}
    try:
        entries, comp, wide = dbpf.read_index(lambda o, n: raw[o:o + n], len(raw), bad_entry="keep")
        out["index"] = _h([entries, sorted(comp), wide])
    except Exception as e:  # noqa: BLE001 - a damaged file is a result, not a stop
        out["index"] = _err(e)
    try:
        out["faces"] = _h([[*e[:6], bool(e[6])] for e in face3d._package_index(path)])
    except Exception as e:  # noqa: BLE001
        out["faces"] = _err(e)
    try:
        rec = ccscan.read_package(path)
        if rec.get("cut") == 0:
            rec.pop("cut")
        if rec.get("twice") == []:
            rec.pop("twice")
        if rec.get("shader") == []:
            rec.pop("shader")
        out["scan"] = _h(rec)
        out["scan_state"] = rec["state"]
    except Exception as e:  # noqa: BLE001
        out["scan"] = _err(e)
    if data:
        try:
            pkg = dbpf.Package(path, raw=raw)
            h = hashlib.blake2b(digest_size=12)
            for e in pkg.entries:
                try:
                    h.update(pkg.data(e))
                except Exception as ex:  # noqa: BLE001
                    h.update(_err(ex).encode())
                h.update(b"\0|")
            out["data"] = h.hexdigest()
        except Exception as e:  # noqa: BLE001
            out["data"] = _err(e)
    return label, rel, out, _stats(raw, dbpf)


def run(out_path, roots, code, data, workers):
    jobs = []
    for spec in roots:
        label, _, folder = spec.partition("=")
        for dp, _, fn in os.walk(folder):
            for f in fn:
                if f.lower().endswith(".package"):
                    p = os.path.join(dp, f)
                    jobs.append((p, label, os.path.relpath(p, folder).replace("\\", "/"), data))
    jobs.sort(key=lambda j: -os.path.getsize(j[0]))
    hashes, stats = {}, {}
    if workers > 1:
        import concurrent.futures
        import multiprocessing
        with concurrent.futures.ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                                                    initializer=_load, initargs=(code,)) as pool:
            for k, (label, rel, got, st) in enumerate(pool.map(one, jobs, chunksize=4)):
                for key, v in got.items():
                    hashes[f"{label}/{rel}::{key}"] = v
                stats[f"{label}/{rel}"] = st
                if k % 500 == 0:
                    print(f"{k}/{len(jobs)}", flush=True)
    else:
        _load(code)
        for job in jobs:
            label, rel, got, st = one(job)
            for key, v in got.items():
                hashes[f"{label}/{rel}::{key}"] = v
            stats[f"{label}/{rel}"] = st
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"files": len(jobs), "hashes": hashes, "stats": stats}, f, indent=0, sort_keys=True)
    print(f"{len(jobs)} packages, {len(hashes)} hashes -> {out_path}")


def compare(before, after, expect):
    with open(before, encoding="utf-8") as f:
        a = json.load(f)["hashes"]
    with open(after, encoding="utf-8") as f:
        b = json.load(f)["hashes"]
    pats = [re.compile(p) for p in expect or []]
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    expected = [k for k in changed if any(p.search(k) for p in pats)]
    other = [k for k in changed if k not in expected]
    print(f"{len(a)} before, {len(b)} after: {len(changed)} differ ({len(expected)} expected, {len(other)} not)")
    for k in other[:200]:
        print(f"  CHANGED {k}: {a.get(k)} -> {b.get(k)}")
    for k in expected[:50]:
        print(f"  expected {k}: {a.get(k)} -> {b.get(k)}")
    return 1 if other else 0


def main():
    ap = argparse.ArgumentParser(description="Before-and-after checks for the package readers.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("out")
    r.add_argument("roots", nargs="+", help="label=folder")
    r.add_argument("--code")
    r.add_argument("--data", action="store_true")
    r.add_argument("--workers", type=int, default=1)
    c = sub.add_parser("compare")
    c.add_argument("before")
    c.add_argument("after")
    c.add_argument("--expect", nargs="*")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.out, a.roots, a.code, a.data, a.workers)
    else:
        sys.exit(compare(a.before, a.after, a.expect))


if __name__ == "__main__":
    main()
