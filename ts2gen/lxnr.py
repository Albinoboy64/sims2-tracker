"""
Reader for a Sim's stored face shapes: resource type 0xCCCEF852 in each character package.

Format (version 5, written by the function at Code.c:2492300, read by the one at Code.c:2486990):
    u32 version (5)
    u32 n
    n x u32 key          byte 0 = face age code (0 toddler .. 4 elder, 5 baby), byte 1 = gender (0 m, 1 f),
                         byte 2 = LOD (0 or 15)
    u32 'keye' (0x6B657965)
    u16 k
    k x float32[3]       shared pool of vectors; the writer merges vectors within 1e-4 on every axis
    u32 'mstr' (0x6D737472)
    n x { u16 c; c x u16 pool index }
    u32 'data' (0x64617461)

Each key's vector list holds one (offset, uv) pair per triangle corner of that stage's face mesh, in the
mesh's index order: offset = vertex position minus the stage base face position, uv = (u, v, 0).
A face at (age, gender) is rebuilt as float32(base + offset), the base vertex chosen by UV match.
This rebuild reproduces the Sim's own stored face GMDCs bit for bit. The resource holds every age and
BOTH genders, which is where the game gets a parent's face for a baby of the other gender.
"""
import struct

TAG_KEYE, TAG_MSTR, TAG_DATA = 0x6B657965, 0x6D737472, 0x64617461
T_LXNR = 0xCCCEF852


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


MAX_KEYS = 64   # the game writes 24 (ages 0-5, two sexes, LOD 0 and 15)


def parse(d):
    """{'version', 'shapes': {key: [(x, y, z), ...]}}. Save data is untrusted: anything truncated, out of
    range or not in this layout raises ValueError (never IndexError/struct.error)."""
    try:
        ver, n = struct.unpack_from('<II', d, 0)
        if n > MAX_KEYS:
            raise ValueError('too many keys: %d' % n)
        o = 8
        keys = struct.unpack_from('<%dI' % n, d, o)
        o += 4 * n
        if struct.unpack_from('<I', d, o)[0] != TAG_KEYE:
            raise ValueError('not a face-shape resource (no keye tag)')
        o += 4
        k, = struct.unpack_from('<H', d, o)
        o += 2
        pool = [struct.unpack_from('<3f', d, o + 12 * i) for i in range(k)]
        o += 12 * k
        if struct.unpack_from('<I', d, o)[0] != TAG_MSTR:
            raise ValueError('no mstr tag')
        o += 4
        out = {}
        for key in keys:
            c, = struct.unpack_from('<H', d, o)
            o += 2
            idx = struct.unpack_from('<%dH' % c, d, o)
            o += 2 * c
            if idx and max(idx) >= k:
                raise ValueError('pool index out of range')
            out[key] = [pool[i] for i in idx]
        if struct.unpack_from('<I', d, o)[0] != TAG_DATA:
            raise ValueError('no data tag')
    except struct.error as e:
        raise ValueError('truncated face-shape resource: %s' % e) from None
    return {'version': ver, 'shapes': out}


def key_of(age, gender, lod=0):
    return (age & 0xFF) | (gender & 0xFF) << 8 | (lod & 0xFF) << 16


def face_vertices(shapes, rig, age, gender):
    """Positions in the rig's stage vertex order (one per stage vertex), or None if the key is absent.

    The game writes one (offset, uv) pair per triangle corner in the stage mesh's index order (checked on
    1,200 of 1,200 stored faces), so corner c belongs to vertex rig['corners'][key][c]. That direct mapping
    is used when the corner count and every corner's UV agree; otherwise each vertex is matched by UV
    within 1e-4, as the game does when it loads faces."""
    key = f'{age}|{gender}|0|0'
    arr = shapes.get(key_of(age, gender))
    if arr is None:
        return None
    base = rig['vertexBase'][key] if 'vertexBase' in rig else rig['base']['mesh'][key][0]
    uv = rig['vertexUv'][key] if 'vertexUv' in rig else rig['uv'][key]
    offs, uvs = arr[0::2], arr[1::2]
    pick = [None] * len(base)
    corners = rig.get('corners', {}).get(key)
    if corners and len(corners) == len(uvs):
        for c, v in enumerate(corners):
            q, t = uvs[c], uv[v]
            if abs(q[0] - t[0]) >= 1e-4 or abs(q[1] - t[1]) >= 1e-4:
                pick = None
                break
            if pick[v] is None:
                pick[v] = c
    if pick is None or None in pick:
        pick = [next((i for i, q in enumerate(uvs) if abs(q[0] - u) < 1e-4 and abs(q[1] - v) < 1e-4), None)
                for (u, v) in uv]
    out = []
    for j, i in enumerate(pick):
        if i is None:
            out.append(list(base[j]))
        else:
            out.append([f32(f32(base[j][a]) + f32(offs[i][a])) for a in range(3)])
    return out
