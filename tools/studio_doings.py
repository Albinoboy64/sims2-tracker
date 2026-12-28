"""Studio: what the game's animations say goes with what (E8). studio/server_parts/doing_with.py's tables were made
from this.

An animation carries its own events: which thing is put where on the Sim, how it's posed, which sound plays. This
lists them for every animation whose name has the words given, from the installed game's own packages. It only reads.

    py tools/studio_doings.py <the game's folder> <part of a name> [<part of a name> ...]
    py tools/studio_doings.py "C:/.../The Sims 2 Legacy Collection" a2o-newspaper-read
"""
import glob
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import face3d
import safefile

KINDS = {1005: "thing", 1014: "sound", 8: "effect"}


def clips(folder, words):
    """{animation name: (package, offset, size, compressed)} of the game's animations with every one of the words in their name."""
    out = {}
    for p in sorted(glob.glob(os.path.join(glob.escape(folder), "**", "*.package"), recursive=True)):
        if not re.match(r"(sims0|objects\d)", os.path.basename(p).lower()):
            continue
        with safefile.open_shared(p) as fh:
            total = os.fstat(fh.fileno()).st_size
            for t, _, _, _, off, size, comp in face3d._package_index(p):
                if t != face3d.T_ANIM or size > 1 << 21:
                    continue
                name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                if name and all(w in name for w in words):
                    out.setdefault(name, (p, off, size, comp))
    return out


def main(folder, words):
    from studio import studio_server
    found = clips(folder, words)
    for name in sorted(found):
        try:
            events = studio_server.clip_events(face3d.read_res(*found[name]))
        except (OSError, ValueError, IndexError, struct.error) as e:
            print(f"{name}: {e}")
            continue
        print(f"{name}: {len(events)} event{'' if len(events) == 1 else 's'}")
        for ms, kind, fields in events:
            print(f"  {ms / 1000:6.2f} s  {KINDS.get(kind, kind)}  " + ", ".join(f"{k} {v}" for k, v in fields.items()))
    print(f"{len(found)} animation{'' if len(found) == 1 else 's'}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], [w.lower() for w in sys.argv[2:]])
