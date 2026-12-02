"""
Literal reference transcription of the TS2 child-genetics code (see SPEC.md).

This file deliberately follows the decompiled control flow (including the
goto-style branches and the negated 'genetic' compare) rather than being
pretty. It is the oracle used to generate tests/golden.json, which the
JavaScript engine in src/core must reproduce bit-for-bit.

Pure Python 3, no dependencies.
"""
import struct

# ----------------------------------------------------------------- helpers

def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]

def f32_bits(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]

F_0_001 = f32(0.001)
F_0_0001 = f32(0.0001)
F_0_9 = struct.unpack('<f', struct.pack('<I', 0x3F666666))[0]


def guid_key(s):
    """FUN_008f8d80: GUID string -> 16-byte id. Invalid -> None (matches nothing)."""
    if not isinstance(s, str):
        return None
    h = s.strip().strip('{}').replace('-', '').lower()
    if len(h) != 32:
        return None
    try:
        int(h, 16)
    except ValueError:
        return None
    return h


# --------------------------------------------------------------------- RNG

class Rng:
    """FUN_005b8cb5 / FUN_005b8c9c."""
    def __init__(self, seed):
        self.seed = seed & 0xFFFFFFFF

    def next(self):
        v = self.seed * 0x41C64E6D + 0x3039
        self.seed = v & 0xFFFFFFFF
        return ((v & 0xFFFFFFFF) >> 16) | (((v >> 32) << 16) & 0xFFFFFFFF)

    def rand(self, n):
        if n == 0:
            return 0
        return (self.next() * n) >> 32


# --------------------------------------------------------------------- DNA

class Dna:
    def __init__(self, genes=None):
        self.genes = {int(k): [v[0], v[1]] for k, v in (genes or {}).items()}

    def has(self, g):
        return g in self.genes

    def get(self, g):
        p = self.genes.get(g)
        return [p[0], p[1]] if p else ["", ""]

    def set(self, g, pair):
        self.genes[g] = [pair[0], pair[1]]

    def to_json(self):
        return {str(k): list(self.genes[k]) for k in sorted(self.genes)}


# ------------------------------------------------------- FUN_008fa5c0 etc.

def _find_two(items, idA, idB, type_filter=None):
    """The 'search until both found' loop used by cases 1, 2 and 3."""
    kA, kB = guid_key(idA), guid_key(idB)
    mA = mB = None
    i = 0
    while True:
        if mA is not None and mB is not None:
            break
        if i == len(items):
            break
        it = items[i]
        if type_filter is not None and it.get('type', 3) != type_filter:
            i += 1
            continue
        ik = guid_key(it['id'])
        if ik is not None and ik == kA:
            mA = it
        if ik is not None and ik == kB:
            mB = it
        i += 1
    return mA, mB


def inherit_gene(rng, g, dna1, dna2, baby, catalog):
    """Returns (ok, pair). Literal port of FUN_008fa5c0."""
    if dna1 is None or dna2 is None or baby is None:
        return False, None
    p1 = dna1.get(g)
    p2 = dna2.get(g)
    u = rng.rand(100)
    A = p1[1] if 0x31 < u else p1[0]          # local_ac
    u = rng.rand(100)
    B = p2[1] if 0x31 < u else p2[0]          # local_8c
    local_30 = 0.0
    local_14 = 0.0
    out = [None, None]

    def caseD_7():
        if rng.rand(100) < 0x32:
            return True, [A, B]
        return True, [B, A]

    def LAB_008fb21d():
        if local_14 <= local_30:
            return caseD_7()
        return True, [B, A]

    def LAB_008fb180():
        if local_30 <= local_14:
            return LAB_008fb21d()
        return True, [A, B]

    if g == 1:
        mA, mB = _find_two(catalog.get('hair', []), A, B)
        if mA is not None and mB is not None:
            local_30 = f32(-mA['genetic'])
            local_14 = f32(-mB['genetic'])
        return LAB_008fb180()
    if g == 3:
        mA, mB = _find_two(catalog.get('eye', []), A, B, type_filter=3)
        if mA is not None and mB is not None:
            local_30 = f32(-mA['genetic'])
            local_14 = f32(-mB['genetic'])
        return LAB_008fb180()
    if g == 2:
        g6a = dna1.get(6)      # local_40 / local_3c
        g6b = dna2.get(6)      # local_38 / local_34
        g2a = dna1.get(2)      # local_6c / local_68
        g2b = dna2.get(2)      # local_64 / local_60
        if len(g6a[0]) == 0: g6a[0] = g2a[0]
        if len(g6a[1]) == 0: g6a[1] = g2a[1]
        if len(g6b[0]) == 0: g6b[0] = g2b[0]
        if len(g6b[1]) == 0: g6b[1] = g2b[1]
        u = rng.rand(100)
        s1 = g6a[1] if 0x31 < u else g6a[0]
        u = rng.rand(100)
        s2 = g6b[1] if 0x31 < u else g6b[0]
        skins = catalog.get('skin', [])
        it1, it2 = _find_two(skins, s1, s2)
        if it1 is None or it2 is None:
            return caseD_7()
        v1 = f32(it1['genetic'])
        v2 = f32(it2['genetic'])
        if v1 == 0.0 or v2 == 0.0:
            b16 = stricmp_eq(g6a[0], g6a[1]) and v1 == 0.0
            b1 = stricmp_eq(g6b[0], g6b[1]) and v2 == 0.0
            if b16:
                if b1:
                    b16 = rng.rand(100) < 0x32
            elif not b1:
                b16 = rng.rand(100) < 0x32
            pair = [A, B] if b16 else [B, A]
            baby.set(6, pair)
            return True, pair
        lo = v2
        hi = v1
        if v1 < v2:
            lo = v1
            hi = v2
        cands = [it for it in skins if lo <= f32(it['genetic']) <= hi]
        if len(cands) != 0:
            pick = cands[rng.rand(len(cands))]
            baby.set(6, [pick['id'], pick['id']])
            return True, [A, B]
        return True, ["", ""]
    if g in (4, 5, 6, 0xB):
        return False, None
    if g in (7, 8, 9, 10, 0xC, 0xD):
        return caseD_7()
    if g == 0xE:
        return LAB_008fb21d()
    if g > 0xFFF:
        return False, None
    if g < 0x400:
        return caseD_7()
    raise NotImplementedError("pet coat genes (0x400-0xFFF) are out of scope")


# ------------------------------------------------------------ FUN_008f6f00

def alower(s):
    """_strlwr / _stricmp in the C locale: ASCII A-Z only (FUN_005ad0a7, FUN_00c4171f)."""
    return ''.join(chr(ord(c) + 32) if 'A' <= c <= 'Z' else c for c in s)


def stricmp_eq(a, b):
    return alower(a) == alower(b)


def ci_find(hay, needle):
    return alower(hay).find(alower(needle))


def build_descendant_face(rng, face1, face2, dna1, dna2, baby, use_dominance, rig, child):
    if face1 is None or face2 is None:
        return False, [], [], False
    p1 = dna1.get(5)[0] if dna1 is not None else ""
    p2 = dna2.get(5)[0] if dna2 is not None else ""
    local_3c = len(p1)
    local_4c = len(p2)
    babydom = ""
    choices = []
    for region in rig['regionTable']:
        pos1 = ci_find(p1, region)
        pos2 = ci_find(p2, region)
        piVar9 = pos1 & 0xFFFFFFFF            # npos == 0xFFFFFFFF
        uVar10 = pos2 & 0xFFFFFFFF
        iVar11 = rng.rand(100)
        add = False
        if (not use_dominance) or (piVar9 < local_3c) or (local_4c <= uVar10):
            bVar3 = float(iVar11) < 50.0
            if not bVar3:
                if (not bVar3) and (uVar10 < local_4c):
                    add = True
            elif piVar9 < local_3c:
                add = True
        else:
            if float(iVar11) <= 66.0:
                bVar3 = False
                add = True
            else:
                bVar3 = True
        if add:
            babydom += region + rig.get('separator', ',')
        flag = 1 if bVar3 else 0
        choices.append("%s,%d" % (region, flag))
        if stricmp_eq(region, rig['cheekbonesRegion']):      # FUN_00c41758 = _stricmp
            choices.append("cheekbones,%d" % flag)
        elif stricmp_eq(region, "mouth"):
            choices.append("cheek,%d" % flag)
    cur = baby.get(5)
    baby.set(5, [babydom, cur[1]])
    ok, log = blend_parent_faces(face1, face2, choices, rig, child)
    return True, choices, log, ok


# ----------------------------------------------- FUN_010cf0d0 and helpers

def _skey(a, g, v, p=None):
    return "%s|%s|%s" % (a, g, v) if p is None else "%s|%s|%s|%s" % (a, g, v, p)


def copy_region(mask, child_groups, parent_groups):          # FUN_010d00f0
    if parent_groups is None:
        return False
    pflat = [vtx for grp in parent_groups for vtx in grp]
    i = 0
    for grp in child_groups:
        for v in grp:
            if len(mask) <= i:
                break
            w = mask[i]
            if F_0_001 <= w:
                t = f32(1.0 - w)
                p = pflat[i]
                v[0] = f32(f32(t * v[0]) + f32(w * p[0]))
                v[1] = f32(f32(w * p[1]) + f32(t * v[1]))
                v[2] = f32(f32(w * p[2]) + f32(t * v[2]))
            i += 1
    return True


def centroid(mask, thr, child_groups):                       # FUN_010d67f0
    sx = sy = sz = 0.0
    n = 0
    i = 0
    for grp in child_groups:
        for v in grp:
            if len(mask) <= i:
                break
            if thr < mask[i] or thr == mask[i]:
                sx = f32(sx + v[0]); sy = f32(sy + v[1]); sz = f32(sz + v[2])
                n += 1
            i += 1
    if n == 0:
        return None
    inv = f32(1.0 / float(n))
    return (f32(sx * inv), f32(sy * inv), f32(sz * inv))


def shift(mask, child_groups, amount, axis):                 # FUN_010ce6e0
    if not mask:
        return False
    i = 0
    for grp in child_groups:
        for v in grp:
            if len(mask) <= i:
                break
            w = mask[i]
            if F_0_0001 <= w:
                v[axis] = f32(f32(w * amount) + v[axis])
            i += 1
    return True


def c_atoi(s):
    s = s.lstrip()
    sign = 1
    if s[:1] in "+-":
        sign = -1 if s[0] == '-' else 1
        s = s[1:]
    n = 0
    for ch in s:
        if not ch.isdigit():
            break
        n = n * 10 + ord(ch) - 48
    return sign * n


def blend_parent_faces(face1, face2, choices, rig, child):
    rmap = {}
    for s in choices:
        c = s.find(',')
        key = s[:c] if c >= 0 else s
        rest = s[c + 1:] if c >= 0 else ""
        rmap[alower(key)] = (c_atoi(rest) == 1)        # map<string, ..., stricmp-less>
    log = []
    axis = rig.get('constraintAxis', 2)
    for age in rig['ages']:
        for gender in rig['genders']:
            for variant in rig['variants']:
                for part in rig['parts'].get(_skey(age, gender, variant), []):
                    k = _skey(age, gender, variant, part)
                    cgroups = child['mesh'].get(k)
                    if not cgroups:
                        continue
                    if k not in face1['mesh'] or k not in face2['mesh']:
                        continue
                    masks = rig['masks'].get(k, {})
                    processed = set()
                    for rule in rig['rules']:
                        mA = masks.get(rule['a'])
                        if not mA:
                            continue
                        mB = masks.get(rule['b'])
                        if not mB:
                            continue
                        for name, m in ((rule['a'], mA), (rule['b'], mB)):
                            if alower(name) not in processed:
                                fromP1 = rmap.get(alower(name), True)
                                src = face1 if fromP1 else face2
                                if not copy_region(m, cgroups, src['mesh'].get(k)):
                                    return False, log
                                processed.add(alower(name))
                        zA = 0.0
                        cA = centroid(mA, F_0_9, cgroups)
                        if cA is not None:
                            zA = cA[axis]
                        zB = 0.0
                        cB = centroid(mB, F_0_9, cgroups)
                        if cB is not None:
                            zB = cB[axis]
                        d = f32(zA - zB)
                        lo = -9999.0
                        hi = 9999.0
                        if rig.get('enforceLimits'):
                            lkey = ((variant & 0xFF) << 7 | age & 0x7F) * 2 | gender & 1
                            lim = {}
                            for lk, lv in rig.get('limits', {}).items():      # case-insensitive (A, B) map
                                la, lb = lk.split('|', 1)
                                lim[(alower(la), alower(lb))] = lv
                            ent = lim.get((alower(rule['a']), alower(rule['b'])), {}).get(str(lkey))
                            if ent is not None:
                                lo = f32(ent[0]); hi = f32(ent[1])
                        if lo <= d:
                            if d <= hi:
                                log.append("%d,%d,%s,%s,%d,%f" % (age, gender, rule['a'], rule['b'], 2, d))
                            else:
                                if shift(masks.get(rule['c']), cgroups, f32(d - hi), axis):
                                    log.append("%d,%d,%s,%s,%d,%f" % (age, gender, rule['a'], rule['b'], 1, d))
                        else:
                            if shift(masks.get(rule['d']), cgroups, f32(d - lo), axis):
                                log.append("%d,%d,%s,%s,%d,%f" % (age, gender, rule['a'], rule['b'], 0, d))
    return True, log


# ------------------------------------------------------------ FUN_008f7a50

def _f32_face(face):
    if face is None:
        return None
    return {'mesh': {k: [[[f32(c) for c in v] for v in grp] for grp in groups]
                     for k, groups in face['mesh'].items()}}


def _f32_rig(rig):
    r = dict(rig)
    r['masks'] = {k: {n: [f32(w) for w in m] for n, m in ms.items()} for k, ms in rig['masks'].items()}
    r['base'] = _f32_face(rig.get('base'))
    return r


def expand_corners(face, rig):
    """Per-vertex face -> the face manager's per-corner layout (SPEC 5c). Meshes already per corner,
    and keys without rig['corners'], pass through unchanged."""
    if face is None or not rig.get('corners'):
        return face
    out = {'mesh': {}}
    for k, groups in face['mesh'].items():
        idx = rig['corners'].get(k)
        if idx is not None and len(groups) == 1 and len(groups[0]) != len(idx):
            out['mesh'][k] = [[list(groups[0][i]) for i in idx]]
        else:
            out['mesh'][k] = groups
    return out


def collapse_corners(face, rig):
    """Per-corner face -> one position per stage vertex (every corner of a vertex holds the same value)."""
    out = {'mesh': {}}
    for k, groups in face['mesh'].items():
        idx = rig.get('corners', {}).get(k)
        if idx is None or len(groups[0]) != len(idx):
            out['mesh'][k] = groups
            continue
        n = max(idx) + 1
        verts = [None] * n
        for c, i in enumerate(idx):
            if verts[i] is None:
                verts[i] = groups[0][c]
        out['mesh'][k] = [verts]
    return out


def make_child(seed, species, dna1, dna2, baby, face1, face2, rig, catalog, use_dominance):
    """All float inputs are float32 in the game, so round them on entry."""
    face1 = _f32_face(expand_corners(face1, rig))
    face2 = _f32_face(expand_corners(face2, rig))
    rig = _f32_rig(rig)
    rng = Rng(seed)
    child = {'mesh': {}}
    base = rig.get('base')                       # FUN_010d1670 rebuilds from the stage mesh
    if base is not None:
        for k, groups in base['mesh'].items():
            child['mesh'][k] = [[[f32(c) for c in v] for v in grp] for grp in groups]
    for g in range(1, 0x10):
        if dna1.has(g) or dna2.has(g):
            ok, pair = inherit_gene(rng, g, dna1, dna2, baby, catalog)
            if ok:
                baby.set(g, pair)
    result = {'choices': [], 'log': [], 'blendOk': False, 'faceOk': False}
    if species == 1:
        faceOk, choices, log, blendOk = build_descendant_face(
            rng, face1, face2, dna1, dna2, baby, use_dominance, rig, child)
        result.update(choices=choices, log=log, blendOk=blendOk, faceOk=faceOk)
    result['dna'] = baby.to_json()
    result['rngState'] = rng.seed
    result['child'] = {k: [[[f32_bits(c) for c in v] for v in grp] for grp in groups]
                       for k, groups in sorted(child['mesh'].items())}
    return result


# ------------------------------------------------------------ FUN_008fd490

REGION_TABLE_8 = ["nose", "brow", "mouth", "cheek", "cheekbones", "eyes", "jaw", "ears"]   # 0x013FDF44
GAME_DOMINANCE_THRESHOLDS = [[66, 50], [66, 50], [50, 66], [50, 50], [50, 66], [50, 66], [66, 50], [50, 50]]  # 0x013FDF68


def assign_dominant_regions(rng, dna, gender, thresholds, separator=","):
    """Literal port of FUN_008fd490: random dominant facial regions for a new Sim.
    thresholds: 8 pairs [male, female] (float32 table at 0x013FDF68).
    gender: person data 0x41; the female column is used only when gender == 1."""
    col = 1 if gender == 1 else 0          # (sVar6 == 0) || (sVar6 != 1) -> male column
    s = ""
    for i, region in enumerate(REGION_TABLE_8):
        iVar8 = rng.rand(100)
        if f32(thresholds[i][col]) <= f32(float(iVar8)):
            s += region + separator
    cur = dna.get(5)
    dna.set(5, [s, cur[1]])
    return s
