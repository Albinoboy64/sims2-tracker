"""Which bottoms from Downloads belong with a top from Downloads (plan 1144): by the file they came in, by what the
files are called, and by who made them. Only for clothes that aren't for every day, where the game has no bottom of its
own to go with them (face3d.Planner.bottom_for)."""
import os
import re

import dbpf
import safefile

T_GZPS = 0xEBCF3E27
MADE_BY_TRACKER = re.compile(r"(?i)^sims 2 tracker\s+")   # (what Make for the game puts in front of every name)
# what a file's name says of the part it is, rather than of the set it's from (1216: in the other languages clothes are often shared in too)
PART_WORDS = frozenset("""top tops upper shirt shirts tshirt tee tees tank tanktop blouse jacket coat robe bra cami camisole hoodie sweater
bottom bottoms lower pant pants trouser trousers jeans shorts skirt skirts legs leggings briefs boxers trunks panties
knickers mesh recolour recolor package outfit
haut hauts bas chemise pantalon jupe arriba abajo camisa camiseta pantalones falda oberteil unterteil hemd hose rock
sopra sotto maglia pantaloni gonna broek rok""".split())
COLOURS = frozenset("""black white grey gray red green blue yellow orange pink purple brown beige cream ivory tan navy teal lilac lavender violet
turquoise mint olive peach coral gold silver maroon burgundy plum rose aqua cyan magenta khaki dark light pale""".split())
# names many sets have, which say what's worn rather than whose set it is: "Pyjama_Top" and somebody else's "Pyjama_Bottom" needn't go together
COMMON = frozenset("""pj pjs pyjama pyjamas pajama pajamas sleep sleepwear night nightwear nighty lounge loungewear underwear undies lingerie swim swimwear bikini
swimsuit formal sport sports sporty athletic gym winter summer set sets new sims sim female male women woman men man girl girls boy boys adult teen child elder
clothes clothing fashion default my the and of a""".split())
MIXED = 40   # (more bottoms than this in one of Downloads' folders: a folder for everything, not one set's)


def file_words(path):
    """The words of a file's name that say which set it's from: "SilkPJ_Top_red.package" -> ("silk", "pj", "red").
    () where nothing's left but numbers."""
    return name_words(os.path.splitext(os.path.basename(path))[0])


def name_words(name):
    stem = MADE_BY_TRACKER.sub("", name)
    words = [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+|[^\W\d_a-zA-Z]+", stem)]
    words = [w if w in PART_WORDS else re.sub(r"(?<=[a-z]{2})(?:top|bottom)s?$|(?<=[a-z]{4})(?:shirt|pants|shorts|skirt|trousers|jeans)$", "", w) for w in words]   # (1252: "silkpjshirt" and "silkpjpants")
    words = tuple(w for w in words if w not in PART_WORDS and not re.fullmatch(r"\d{5,}", w))   # (a long number is the upload's, on a sharing site)
    return words if any(not w.isdigit() for w in words) else ()


def alike(a, b):
    """0 to 1: how far two names' words (name_words) say the same set. Colours aside, unless they're all there is: a set's bottoms come in
    several. "SilkPJ" and "silkpj" are the same."""
    a, b = ([w for w in x if w not in COLOURS] or list(x) for x in (a, b))
    if not a or not b:
        return 0.0
    if "".join(a) == "".join(b):
        return 1.0
    return len(set(a) & set(b)) / len(set(a) | set(b))


def every_word(name):
    """A name's words with the part and the colour in: "Tank_Girl" and "Peach_Dream" are more than "girl" and "dream" (1252)."""
    return {w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+|[^\W\d_a-zA-Z]+", MADE_BY_TRACKER.sub("", name))}


def _nearer(a, b):
    """0 to 0.5, to choose between names that say the same set: how many of all their words they share."""
    a, b = every_word(a), every_word(b)
    return len(a & b) / len(a | b) / 2 if a and b else 0.0


def makers(path, props):
    """{"group:instance": creator's ID} of a package's Create-a-Sim parts; those with none (all noughts, as the tracker's
    own have) are left out. props reads a part's record (face3d.gz_props). {} for a damaged file, None for one that couldn't be opened just now
    (1218: another program has it), so it's asked again."""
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
    except dbpf.Damaged:
        pass
    except OSError:
        return None
    return out


def same_set(top, bottoms, path_of, maker_of, name_of=lambda key: ""):
    """Of `bottoms` (keys), those that seem to belong with `top`, [] where nothing says so. In the same file: the ones named most like it (a
    file can hold several sets). Else what's known of each file is weighed (1214 to 1216): the same maker counts most, and another maker counts
    against; then a name the same but for the part and the colour, or partly so; then being in the same folder. It takes the same maker or the
    same name to be a set at all. A name of its own that matches in full counts more than the maker (1251): a stranger may have made the bottoms to go with it. path_of(key): the file a part is in; maker_of(key): its creator's ID, or ""; name_of(key): its name in the game."""
    here = path_of(top)
    if not here:
        return []
    same = [k for k in bottoms if path_of(k) == here]
    if same:
        mine = name_words(name_of(top))
        return _best(same, {k: alike(mine, name_words(name_of(k))) + _nearer(name_of(top), name_of(k)) / 5 for k in same})
    folder, words, who, files = os.path.dirname(here), file_words(here), maker_of(top), {}
    together = [k for k in bottoms if os.path.dirname(path_of(k)) == folder]
    beside = set(together) if len(together) <= MIXED else ()
    stem, score = lambda path: os.path.splitext(os.path.basename(path))[0], {}
    own = 5 * any(not w.isdigit() and w not in COMMON and w not in COLOURS for w in words)
    for k in bottoms:
        path = path_of(k)
        if path not in files:
            files[path] = (alike(words, file_words(path)), _nearer(stem(here), stem(path)))
        (name, near), maker = files[path], maker_of(k)
        if who and maker == who or name == 1:
            score[k] = (3 if maker == who else -2 if maker else 0) * bool(who) + 3 * name + own * (name == 1) + near + 2 * (k in beside)
    return _best(list(score), score)


def _best(keys, score):
    most = max(score.values(), default=0)
    return [k for k in keys if score[k] >= most - 1e-9]
