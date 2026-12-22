"""(8.46) A made lot brought up to the newest lot version the game writes (216), so it can take things copied from the game's
newest bin lots: a record goes only into a lot of its own version or a later one (lotthings.fits), and the lot templates are
171 to 190.

What a later version changes, from the game's own readers (22 Dec 2026; the object list's FUN_0082e340 and FUN_0082e760, a state
record's FUN_0093adb0 and FUN_0093bda0) and its own files:

- the object list, ObjM 1: its version, and from 196 a count (0 here) at its very end;
- each live object's state record, XOBJ or XMTO, read with that version: more data fields (zeros), zero bytes near the start of its
  thread, one more f32 (0) from 215, and data field 57 set to 255 where the lot is older than 177, as the game sets it on reading;
- nothing else: every other record carries a version of its own, and the lot's value record (SIMI) is read with its own too.

Checked against the game itself: 251 objects in lots the game shipped at 173 and the Legacy copy later saved at 216 came out the
length the game wrote, their threads the same byte for byte but for the numbers the game gives its definitions afresh.

A record no live object has (a deleted one's leftover, r101) is left as it is: the game never reads it. A template with two
records for one live object isn't raised, since which one the game reads isn't sure."""
import struct

from studio import lotthings
from studio.lotthings import Bad

NEWEST = 216
TAIL_FROM = 196       # (the version the object list's last count came with)
F_SET, F_SET_TO, F_SET_BEFORE = 57, 255, 177
G = 0xFFFFFFFF
K_OBJM = (lotthings.T_OBJM, G, 1, 0)
WHY = "the game's lot template can't be brought up to the version that thing needs"


def _data_at(d, version):
    """Where a state record's data fields start: after its head, two counted lists and 8 temps."""
    o = 104 + (4 if version > 214 else 0)
    for _ in range(2):
        n, = struct.unpack_from("<h", d, o)
        if not 0 <= n <= 64:
            raise Bad(WHY)
        o += 2 + 2 * n
    return o + 16


def _live(src, pairs):
    """The state records of the lot's live objects, one each; Bad where one has two or none."""
    out = []
    for oid, _ in pairs:
        have = [k for k in ((t, G, oid, 0) for t in lotthings.STATES) if k in src]
        if len(have) != 1:
            raise Bad(WHY)
        out += have
    return out


def raised(src):
    """{(type, group, instance, instance-high): bytes} of a lot template at version NEWEST; the same if it's there already."""
    if K_OBJM not in src:
        raise Bad(WHY)
    om = lotthings.read_objm(src[K_OBJM])
    v = om["version"]
    if v == NEWEST:
        return dict(src)
    if not lotthings.fits(v, NEWEST) or om["rest"] != bytes(9 if v < TAIL_FROM else 13):
        raise Bad(WHY)
    out = dict(src)
    more = 2 * (lotthings.fields_of(NEWEST) - lotthings.fields_of(v))
    pad = lotthings.thread_pad(NEWEST) - lotthings.thread_pad(v)
    try:
        for k in _live(src, om["pairs"]):
            b = bytearray(src[k])
            at = _data_at(b, v)
            if v < F_SET_BEFORE:
                if struct.unpack_from("<h", b, at + 2 * F_SET)[0]:
                    raise Bad(WHY)
                struct.pack_into("<h", b, at + 2 * F_SET, F_SET_TO)
            end = at + 2 * lotthings.fields_of(v)
            b[end + 16 + lotthings.THREAD_AT:end + 16 + lotthings.THREAD_AT] = bytes(pad)
            b[end:end] = bytes(more)
            if v <= 214:
                b[104:104] = bytes(4)
            out[k] = bytes(b)
    except struct.error:
        raise Bad(WHY) from None
    om["head"] = om["head"][:68] + struct.pack("<I", NEWEST) + om["head"][72:]
    om["rest"] = bytes(13)
    out[K_OBJM] = lotthings.objm_bytes(om)
    return out


def raised_parts(parts):
    """raised, for a lot's parts as [(type, group, instance, instance-high, bytes)], in their order."""
    got = raised({tuple(p[:4]): p[4] for p in parts})
    return [tuple(p[:4]) + (got[tuple(p[:4])],) for p in parts]


def can_raise(parts):
    try:
        raised_parts(parts)
    except Bad:
        return False
    return True


# ---------------------------------------------------------------- the checker's side
FIELDS_216, PAD_216 = 114, 8
WAS = {171: (88, 0), 172: (88, 0), 173: (88, 0), 177: (88, 0), 187: (102, 4), 189: (103, 4), 190: (103, 4)}   # (fields, pad)


def source_for(got, src):
    """(cc_check._check_lot) The template a made lot (got) is to be compared with: src itself where both are of one version, else
    src raised to 216, once that has been taken down again here, on this function's own numbers, to the template's own bytes.
    Bad if the lot is of any other version than its template's or 216."""
    if K_OBJM not in got or K_OBJM not in src:
        return src
    mine, = struct.unpack_from("<I", got[K_OBJM], 68)
    v, = struct.unpack_from("<I", src[K_OBJM], 68)
    if mine == v:
        return src
    if mine != 216 or v not in WAS:
        raise Bad("the lot isn't of a version the tracker writes")
    up, bad = raised(src), Bad("the lot's own objects aren't the template's, brought up to the game's newest version")
    fields, pad = WAS[v]
    n, = struct.unpack_from("<I", up[K_OBJM], 76)
    live = {struct.unpack_from("<I", up[K_OBJM], 80 + 8 * k)[0] for k in range(n)}
    for k, d in up.items():
        if k == K_OBJM:
            back = d[:68] + struct.pack("<I", v) + d[72:-4]
            zeros = d[-4:]
        elif k[0] in (0x584F424A, 0x584D544F) and k[2] in live:
            zeros, b = d[104:108], d[:104] + d[108:]
            o = 104
            for _ in range(2):
                o += 2 + 2 * struct.unpack_from("<H", b, o)[0]
            o += 16
            end = o + 2 * fields
            head = end + 2 * (FIELDS_216 - fields) + 16 + 4
            zeros += b[end:end + 2 * (FIELDS_216 - fields)] + b[head:head + PAD_216 - pad]
            b = b[:end] + b[end + 2 * (FIELDS_216 - fields):head] + b[head + PAD_216 - pad:]
            if v < 177:
                if b[o + 114:o + 116] != b"\xff\0":
                    raise bad
                b = b[:o + 114] + bytes(2) + b[o + 116:]
            back = b
        else:
            zeros, back = b"", d
        if back != src.get(k) or any(zeros):
            raise bad
    if set(up) != set(src):
        raise bad
    return up
