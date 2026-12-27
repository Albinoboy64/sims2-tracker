"""Which bottoms from Downloads belong with a top from Downloads (plan 1144): by the file they came in, by what the
files are called, and by who made them. Only for clothes that aren't for every day, where the game has no bottom of its
own to go with them (face3d.Planner.bottom_for)."""
import os
import re

import dbpf
import safefile

T_GZPS = 0xEBCF3E27
MADE_BY_TRACKER = re.compile(r"(?i)^sims 2 tracker\s+")   # (what Make for the game puts in front of every name)
# what a file's name says of the part it is, rather than of the set it's from
PART_WORDS = frozenset("""top tops upper shirt shirts tshirt blouse jacket coat robe bra cami camisole
bottom bottoms lower pant pants trouser trousers jeans shorts skirt skirts legs leggings briefs boxers trunks panties
knickers mesh recolour recolor package outfit""".split())


def file_words(path):
    """The words of a file's name that say which set it's from: "SilkPJ_Top_red.package" -> ("silk", "pj", "red").
    () where nothing's left but numbers."""
    stem = MADE_BY_TRACKER.sub("", os.path.splitext(os.path.basename(path))[0])
    words = [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+|[^\W\d_a-zA-Z]+", stem)]
    words = [re.sub(r"(?<=[a-z]{2})(?:top|bottom)s?$", "", w) for w in words]
    words = tuple(w for w in words if w not in PART_WORDS)
    return words if any(not w.isdigit() for w in words) else ()


def makers(path, props):
    """{"group:instance": creator's ID} of a package's Create-a-Sim parts; those with none (all noughts, as the tracker's
    own have) are left out. props reads a part's record (face3d.gz_props). {} for a file that can't be read."""
    out = {}
    try:
        with safefile.open_shared(path) as f:
            total = os.fstat(f.fileno()).st_size

            def read(o, n):
                f.seek(o)
                return f.read(n)
            entries, packed, _ = dbpf.read_index(read, total, bad_entry="skip")
            for t, g, i, i2, off, size in entries:
                if t != T_GZPS:
                    continue
                try:
                    d, whole = read(off, size), packed.get((t, g, i, i2))
                    who = str(props(dbpf.qfs_decompress(d, size=whole) if whole and size < whole else d).get("creator") or "").strip().lower()
                except Exception:  # noqa: BLE001 - one damaged part: the rest still say who made them
                    continue
                if re.sub(r"[0-]", "", who):
                    out["%08x:%08x" % (g, i)] = who
    except (OSError, dbpf.Damaged):
        pass
    return out


def same_set(top, bottoms, path_of, maker_of):
    """Of `bottoms` (keys), those that seem to belong with `top`: in the same file; else in files called the same but for the part
    ("Bea pyjamas top", "Bea pyjamas bottom"); else by the same maker, from the file whose name starts most like the
    top's. [] where nothing says so. path_of(key): the file a part is in; maker_of(key): its creator's ID, or ""."""
    here = path_of(top)
    if not here:
        return []
    same = [k for k in bottoms if path_of(k) == here]
    if same:
        return same
    words = file_words(here)
    same = [k for k in bottoms if words and file_words(path_of(k)) == words]
    if same:
        return same
    who = maker_of(top)
    same = [k for k in bottoms if who and maker_of(k) == who]
    if not same:
        return []
    name = os.path.basename(here).lower()
    alike = {k: len(os.path.commonprefix([name, os.path.basename(path_of(k)).lower()])) for k in same}
    return [k for k in same if alike[k] == max(alike.values())]
