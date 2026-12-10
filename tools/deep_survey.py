r"""Run Studio's deep check (studio/cc_deep.py) over every package in a game install and count what it finds.

    py -B tools\deep_survey.py "<game folder>"

The game's own files must give nothing: a reader that finds a problem in them would warn players about good
custom content. Reads only; prints counts by kind and the first few problems found."""
import collections
import os
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def one(path):
    import dbpf
    from studio import cc_deep
    seen, found = collections.Counter(), []
    try:
        pkg = dbpf.Package(path)
    except (OSError, ValueError):
        return seen, found
    for e in pkg.entries:
        read = cc_deep.READERS.get(e[0])
        if read is None:
            continue
        seen[cc_deep.KINDS[e[0]]] += 1
        try:
            read(pkg.data(e))
        except cc_deep.CAUGHT as ex:
            found.append((path, "%08X:%08X:%08X" % e[:3], type(ex).__name__, str(ex)[:200]))
    return seen, found


def main(folder):
    paths = [os.path.join(dp, f) for dp, _, fs in os.walk(folder) for f in fs if f.lower().endswith(".package")]
    seen, found = collections.Counter(), []
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as ex:
        for s, f in ex.map(one, paths, chunksize=8):
            seen.update(s)
            found += f
    print(f"{len(paths):,} packages: " + ", ".join(f"{n:,} {k}{'es' if k.endswith('sh') else 's'}" for k, n in sorted(seen.items())))
    print(f"{len(found):,} problems found")
    for why, n in collections.Counter(f[3] for f in found).most_common(20):
        print(f"  {n:,}  {why}")
    for f in found[:10]:
        print("   ", *f)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
