"""(8.45, OUTSTANDING 12) What a made lot is worth, in its SIMI record, so the lot bin and moving in show and charge its real price.

The game prices a lot as its land + furnishings + build-mode things + 80% of what its walls, floors and foundation cost
(research r39). It reads these from the file and never works them out for a lot it didn't see built (r55, r67), and the templates hold
the land alone. The record, from the game's own reader (FUN_00880... in the Legacy code, checked against the 57 lot templates and bin
lots of 14 versions, 22 Dec 2026): a 64-byte name, "SIMI", a version, a spare, 60 i16 globals (48 and 49 the things' value in
thousands and the rest), a few fields that vary by version, then the land, the furnishings, from version 173 the build-mode things on
their own (before it they count in the furnishings), the building, and six groups of numbers, each a count of 1 (8 numbers) or
2 (10). Only those totals and globals 48 and 49 are written; everything else is the template's.

A placed thing keeps its own value in data field 41, on its lead (r56), which is what the game gives back when it's sold."""
import struct

from studio import lots

T_SIMI = 0x53494D49
KEY = (T_SIMI, lots.GROUP, 1, 0)
G_THINGS = 76 + 2 * 48
F_VALUE = 41
SPLIT_FROM = 173          # (the version build-mode things got a total of their own)
VALUE_MOST = 32767        # (a data field's most)
TOTAL_MOST = 50_000_000
WALL, FOUNDATION, STEP = 70, 4, 40   # (r17; a step is what the game took for its own, 22 Dec 2026: §160 a flight, four pieces)


class Bad(lots.LotError):
    pass


def read(raw):
    """{"version", "at" (where the land is), "land", "furnishings", "fixtures" (None before version 173), "building"}."""
    if len(raw) < 300 or raw[64:68] != struct.pack("<I", T_SIMI):
        raise Bad("the lot's value isn't kept in a way the tracker knows")
    version = struct.unpack_from("<I", raw, 68)[0]
    for groups, size in ((1, 8), (2, 10)):
        end = len(raw) - 6 * (4 + 4 * size)
        if end > 212 and all(struct.unpack_from("<i", raw, end + k * (4 + 4 * size))[0] == groups for k in range(6)):
            break
    else:
        raise Bad("the lot's value isn't kept in a way the tracker knows")
    split = version >= SPLIT_FROM
    at = end - (16 if split else 12)
    v = struct.unpack_from("<%di" % (4 if split else 3), raw, at)
    return {"version": version, "at": at, "land": v[0], "furnishings": v[1], "fixtures": v[2] if split else None, "building": v[-1]}


def worth(raw):
    """What the game asks for the lot: its bin card and the cost of moving in."""
    r = read(raw)
    return r["land"] + r["furnishings"] + (r["fixtures"] or 0) + r["building"] * 4 // 5


def written(raw, furnishings, fixtures, building):
    """The template's record with these added to its things' values and its building's worth set."""
    r = read(raw)
    if any(type(v) is not int or not 0 <= v <= TOTAL_MOST for v in (furnishings, fixtures, building)):
        raise Bad("the lot is worth more than the game can keep")
    b, split = bytearray(raw), r["fixtures"] is not None
    a = r["furnishings"] + furnishings + (0 if split else fixtures)
    new = [r["land"], a] + ([r["fixtures"] + fixtures] if split else []) + [building]
    struct.pack_into("<%di" % len(new), b, r["at"], *new)
    things = sum(new[1:-1])
    struct.pack_into("<2h", b, G_THINGS, things // 1000, things % 1000)
    return bytes(b)


def value(cost):
    """A thing's value as its record keeps it."""
    return max(0, min(VALUE_MOST, int(cost or 0)))


def building(walls, floors, cost, raised=0, sides=None, side_cost=0):
    """What the walls, floors and foundation cost (r17: exact on 20 of the 64 bin lots): walls [(right, left)] and floors [covering];
    cost: covering GUID -> §; raised: how many tiles stand on a foundation; sides: its edge walls."""
    of = lambda g: cost.get(g, 0) or 0
    return WALL * len(walls) + sum(of(r) + of(l) for r, l in walls) + sum(4 * of(g) for g in floors) // 4 + FOUNDATION * raised + (sides or 0) * side_cost


def check(mine, theirs, values, walls, tiles):
    """Raises Bad unless mine is the template's record (theirs) with only its totals written, the things' as the lot's own copied
    things (values: each lead's field 41) add up to, and the building within what its walls and floors could cost."""
    a, b = read(mine), read(theirs)
    more = a["furnishings"] + (a["fixtures"] or 0) - b["furnishings"] - (b["fixtures"] or 0)
    added = (a["furnishings"] - b["furnishings"], (a["fixtures"] or 0) - (b["fixtures"] or 0))
    if len(mine) != len(theirs) or a["at"] != b["at"] or a["land"] != b["land"] or min(added) < 0 or more != sum(values):
        raise Bad("its value isn't what's on it")
    if not WALL * walls <= a["building"] <= (WALL + 2 * 2000) * walls + (2000 + FOUNDATION) * tiles + 2000 * walls:
        raise Bad("its building's value isn't one its walls and floors could have")
    if written(theirs, added[0], added[1], a["building"]) != mine:
        raise Bad("its value record changes more than its totals")
