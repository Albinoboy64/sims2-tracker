"""Makes studio/web/earring_looks.json: how the photo window tells earrings in a photo (P5, 30 Dec 2026).

    python -B tools/earring_looks.py <ear-reader.npz> [out.json]

The reader (made by the research chat, 30 Dec 2026) is a few sums on SigLIP 2's numbers for two cuts of an ear, the whole of it and the lobe close
up, as web/scene/earring_match.js cuts them: is there an earring, which kind (stud, drop, small hoop, large hoop) and which metal (gold, silver or
white, coloured). It was set on 1,711 ears of Open Images (labels CC BY 4.0, photos CC BY 2.0) and FairFace (CC BY 4.0) labelled by eye, 498 of them
with earrings, then checked once on 396 Pexels portraits it had never seen (STAGE_LEDGER). Those portraits are used up as a check: never set it by
them. Make a new reader whenever the model (studio/server_parts/into_the_game.py's MODEL) or the cuts change."""
import json
import math
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
KINDS, METALS = ("stud", "drop", "small", "large"), ("gold", "silver", "colour")


def array(z, name):
    """A numpy file inside the zip, read without numpy: its numbers, row after row."""
    data = z.read(name + ".npy")
    size = struct.unpack("<H", data[8:10])[0]
    kind = re.search(rb"'descr': '<f([48])'", data[10:10 + size])
    if not kind or b"'fortran_order': False" not in data[:10 + size]:
        raise ValueError(name + " isn't plain numbers")
    n = int(kind.group(1))
    return struct.unpack("<%d%s" % ((len(data) - 10 - size) // n, "f" if n == 4 else "d"), data[10 + size:])


def main():
    if not 2 <= len(sys.argv) <= 3:
        return print(__doc__)
    from hair_looks import pack
    from studio.studio_server import MODEL
    with zipfile.ZipFile(sys.argv[1]) as z:
        read = {k: array(z, k) for k in ("earring", "kind", "metal", "scale", "bar")}
    scale = read["scale"][0]

    def kept(v):
        """One sum: each cut's 768 numbers as signed bytes with their length, then what's added."""
        halves = [[x * scale for x in v[k:k + 768]] for k in (0, 768)]
        return [*([pack([h], 1), round(math.sqrt(sum(x * x for x in h)), 5)] for h in halves), round(v[1536], 5)]

    def sums(name, words):
        v, n = read[name], len(words)
        return {w: kept(v[i::n]) for i, w in enumerate(words)}

    body = {"model": MODEL["sha256"][:16], "least": read["bar"][0], "earring": kept(read["earring"]), "kind": sums("kind", KINDS), "metal": sums("metal", METALS)}
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "studio", "web", "earring_looks.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(body, f, separators=(",", ":"))
    print(os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
