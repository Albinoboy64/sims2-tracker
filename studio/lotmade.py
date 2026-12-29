"""(8.47, OUTSTANDING 15) A table or decor the player made (measured.py) on a made lot. It's a copy of one of the game's own objects, code and
all, so a placed one is the game's placed one with three names changed, and lotthings copies, places and checks it as any other:

- the lot's definitions list (objt): the entry's GUID, which it holds twice;
- the object's record (cObject): its model's name, which it holds twice, and the materials on the model's parts;
- nothing in its state record, which holds numbers, not names.

The placed one it starts from is the same game object in a shipped bin lot (source_of finds which game object that is)."""
import struct

from studio import cc_check, lotthings, measured
from studio.dbpf_write import PREFIX
from studio.lotthings import Bad

W_TILE = 0x0B      # (an object record's tile in its piece, 0xFFFF on the one for the whole)


def _blank(objd):
    """An OBJD without what a made copy changes: its name, GUID, proxy GUID and price."""
    b = bytearray(objd)
    b[:64] = bytes(64)
    for word, n in ((measured.W_GUID, 2), (measured.W_PRICE, 1), (measured.W_PROXY, 2)):
        if len(b) >= 64 + 2 * (word + n):
            b[64 + 2 * word:64 + 2 * (word + n)] = bytes(2 * n)
    return bytes(b)


def read(package):
    """{"guid", "name", "cost", "model" (its scene name), "materials": [(material, part)], "objects": {an object record without what a copy
    changes: its GUID}} of a made table, decor or piece of furniture (a dbpf.Package), or Bad. A piece on several tiles has a record for each
    and one for the whole, which has its name and price."""
    objds = [package.data(e) for e in package.of_type(measured.T_OBJD)]
    shapes = [package.data(e) for e in package.of_type(cc_check.T["SHPE"])]
    lists = [package.data(e) for e in package.of_type(measured.T_STR) if e[2] == measured.MODEL_LIST]
    bad = Bad("it isn't a table or decor the tracker made")
    if not objds or len(shapes) != 1 or len(lists) != 1:
        raise bad
    try:
        models = {text for _, text, _ in measured.text_list(lists[0])[1] if text.startswith(PREFIX)}   # (the game's list has unused names in it)
        materials = [(m, part) for part, m in measured.shape_parts(shapes[0])]
        whole = [d for d in objds if len(objds) == 1 or struct.unpack_from("<H", d, 64 + 2 * W_TILE)[0] == 0xFFFF]
    except (measured.MeasuredError, struct.error, ValueError, IndexError):
        raise bad from None
    if len(models) != 1 or not materials or len(whole) != 1:
        raise bad
    d = whole[0]
    return {"guid": measured.guid_of(d), "name": d[:64].split(b"\0")[0].decode("latin1"), "cost": struct.unpack_from("<H", d, 64 + 2 * measured.W_PRICE)[0],
            "model": models.pop(), "materials": materials, "objects": {_blank(x): measured.guid_of(x) for x in objds}}


def clickable(package):
    """(8.47) Whether a made table, decor or piece of furniture has the shape the game finds things under the pointer by: those made before
    8.47 have none, so they can be placed but never clicked on, moved or sold. One mesh with it is enough (2298): a bed's second is only its shadows."""
    try:
        blocks = [cc_check.read_rcol(package.data(e), e[0])["block"] for e in package.of_type(cc_check.T["GMDC"])]
        return any(b["shape"] or any(b["bone_shapes"]) for b in blocks)   # (one with parts that move has its bones' own)
    except (cc_check.Bad, ValueError):
        return False


def sources(objds):
    """[{an object record without what a copy changes: its GUID}] of the game objects made ones are copied from, [(group, record)] of the game's."""
    names = {k["source"] for k in measured.KINDS.values()}
    groups = {g for g, d in objds if d[:64].split(b"\0")[0].decode("latin1", "replace") in names}
    out = {}
    for g, d in objds:
        if g in groups:
            out.setdefault(g, {})[_blank(d)] = measured.guid_of(d)
    return list(out.values())


def swaps(made, games):
    """{the game's GUID: the made one's} for each of its records, from sources; {} when it's a copy of none of them."""
    game = next((g for g in games if set(g) == set(made["objects"])), None)
    return {game[b]: guid for b, guid in made["objects"].items()} if game else {}


def _s7(text):
    b = text.encode("latin1")
    if len(b) > 127:
        raise Bad("one of its names is too long")
    return bytes([len(b)]) + b


def _object(d, made):
    """The placed object's record with the made one's model and materials."""
    at = d.find(b"\x07cObject") + 8
    if at < 8:
        raise Bad("its object record isn't one the tracker knows")
    o = lotthings._s7_skip(d, at)
    n, = struct.unpack_from("<I", d, o)
    if n != 1:
        raise Bad("its object record isn't one the tracker knows")
    o = lotthings._s7_skip(d, o + 4)
    kept = d[o:o + 4]                          # (a number after the models, the same on all of them)
    pairs, = struct.unpack_from("<I", d, o + 4)
    o += 8
    for _ in range(2 * pairs):
        o = lotthings._s7_skip(d, o)
    if o != lotthings.object_places(d)[0]:
        raise Bad("its object record isn't one the tracker knows")
    return d[:at] + _s7(made["model"]) + struct.pack("<I", 1) + _s7(made["model"]) + kept + struct.pack("<I", len(made["materials"])) \
        + b"".join(_s7(m) + _s7(part) for m, part in made["materials"]) + d[o:]


def as_made(parts, lead, made):
    """A shipped bin lot's parts with the object `lead` (the game's own) turned into the made one, for lotthings.place_things. made: read's, with
    "swaps"."""
    out = []
    for t, g, i, i2, d in parts:
        if t == lotthings.T_OBJT:
            ot = lotthings.read_objt(d)
            rows = []
            for guid, k, raw in ot["entries"]:
                if guid in made["swaps"]:
                    if raw[-4:] != raw[:4]:
                        raise Bad("the lot's definitions list isn't one the tracker knows")
                    guid = made["swaps"][guid]
                    raw = struct.pack("<I", guid) + raw[4:-4] + struct.pack("<I", guid)
                rows.append((guid, k, raw))
            d = lotthings.objt_bytes(dict(ot, entries=rows))
        elif t == lotthings.T_OBJECT and i & 0xFFFF == lead:
            d = _object(d, made)
        out.append((t, g, i, i2, d))
    return out
