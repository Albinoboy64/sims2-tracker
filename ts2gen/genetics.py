"""
The Sims 2 child genetics, exactly as Sims2EP9.exe does it, shaped for an app that reads saves (the Sims 2
Tracker's Baby Planner). Pure Python 3, standard library only. See SPEC.md and TRACKER_INTEGRATION.md.

Two kinds of answer:
  * CHANCES (gene_odds, skin_odds, region_odds): the exact probability of every outcome of a birth.
    The game's dice are one random stream that runs for the whole play session (SPEC 1). Its position
    can't be read from a save, so the chances are the most exact forecast possible.
  * FACES (parent_faces, child_faces): given which parent each face region comes from, the child's
    face at every life stage, the same float32 arithmetic as the game (checked on a real birth: SPEC 5c).

Parent 1 is the Sim who carried the baby (the mother; the abducted man in an alien pregnancy), parent 2
the other parent (SPEC 6b item 9). The order matters: only parent 2 gets the 67% dominance bias.

Inputs use the save's own values: GUID strings exactly as in the Sim DNA record (resource 0xEBFEE33F:
dominant allele under key "<id>", recessive under "<0x10000000 + id>"), and catalogs read from the
install (hairtone 0x8C1580B5, skintone 0x4C158081, eye overlays 0x2C1FD8A1 subtype 3), each item
{"id": guid, "genetic": float, "type": int}. GAME_CATALOG below is the base game's own values.
"""
import struct

from . import reference as R   # pure Python, no file access
from . import lxnr             # parse() needs only bytes

GENE_HAIR, GENE_SKIN_RANGE, GENE_EYES, GENE_REGIONS, GENE_SKIN_SHOWN = 1, 2, 3, 5, 6

# rand(100) < 50 and rand(100) <= 66 with the game's generator: rand(n) = (next() * n) >> 32 over a
# uniform 32-bit next(), so P(rand(100) < k) = ceil(k * 2^32 / 100) / 2^32.
P_HALF = 0.5
P_67 = -(-67 * 2 ** 32 // 100) / 2 ** 32     # 0.67000000006..., shown as 67%
REGION_TABLE = ['nose', 'brow', 'mouth', 'eyes', 'jaw', 'ears']   # order of the dice (SPEC 6)
FOLLOWERS = {'eyes': 'cheekbones', 'mouth': 'cheek'}               # copied from the same parent

GAME_CATALOG = {
    'hair': [{'id': '00000001-0000-0000-0000-000000000000', 'name': 'Black', 'genetic': 1.0},
             {'id': '00000002-0000-0000-0000-000000000000', 'name': 'Brown', 'genetic': 1.0},
             {'id': '00000003-0000-0000-0000-000000000000', 'name': 'Blond', 'genetic': 2.0},
             {'id': '00000004-0000-0000-0000-000000000000', 'name': 'Red', 'genetic': 2.0},
             {'id': '00000005-0000-0000-0000-000000000000', 'name': 'Grey', 'genetic': 0.0},
             {'id': '00000006-0000-0000-0000-000000000000', 'name': 'Other', 'genetic': 0.0}],
    'eye': [{'id': '32dee745-b6ce-419f-9e86-ae93802d2682', 'name': 'Dark Brown', 'genetic': 1.0, 'type': 3},
            {'id': '2d6839c5-0b7c-48a1-9c55-4bd9cc873b0f', 'name': 'Dark Blue', 'genetic': 1.0, 'type': 3},
            {'id': '12d4f3e1-fdbe-4fe7-ace3-46dd9ff52b51', 'name': 'Alien', 'genetic': 1.0, 'type': 3},
            {'id': '0758508c-7111-40f9-b33b-706464626ac9', 'name': 'Grey', 'genetic': 2.0, 'type': 3},
            {'id': '51c4a750-c9f4-4cfe-801c-898efc360cb7', 'name': 'Green', 'genetic': 2.0, 'type': 3},
            {'id': 'e43f3360-3a08-4755-8b83-a0d37a6c424b', 'name': 'Light Blue', 'genetic': 2.0, 'type': 3}],
    # every skintone record counts (custom skins with a genetic value inside a range can be picked);
    # the base game's genetic ones are these four, the rest (alien, mannequin, ...) have genetic 0
    'skin': [{'id': '00000001-0000-0000-0000-000000000000', 'name': 'Light', 'genetic': 0.1},
             {'id': '00000002-0000-0000-0000-000000000000', 'name': 'Medium', 'genetic': 0.3},
             {'id': '00000003-0000-0000-0000-000000000000', 'name': 'Medium-Dark', 'genetic': 0.6},
             {'id': '00000004-0000-0000-0000-000000000000', 'name': 'Dark', 'genetic': 0.9}],
}


def _f32(x):
    return struct.unpack('<f', struct.pack('<f', float(x)))[0]


def _key(g):
    return R.guid_key(g)


def _add(d, k, p):
    if p:
        d[k] = d.get(k, 0.0) + p


def _picks(pair):
    """A parent's allele pick: rand(100) < 50 gives the dominant (first) slot."""
    return [(pair[0], P_HALF), (pair[1], 1 - P_HALF)]


def _compare(catalog, a, b, type_filter=None):
    """geneticCompare (SPEC 3.3) as outcomes [(shown, carried), p]."""
    items = [dict(it, genetic=_f32(it['genetic'])) for it in catalog]
    ia, ib = R._find_two(items, a, b, type_filter)
    na = nb = 0.0
    if ia is not None and ib is not None:
        na, nb = -ia['genetic'], -ib['genetic']
    if na <= nb:
        if nb <= na:
            return [((a, b), P_HALF), ((b, a), 1 - P_HALF)]   # equal, or not both in the catalog: coin flip
        return [((b, a), 1.0)]
    return [((a, b), 1.0)]


def gene_odds(pair1, pair2, catalog, type_filter=None):
    """Hair (gene 1, catalog['hair']) or eyes (gene 3, catalog['eye'], type_filter=3).
    pair1/pair2: [dominant, recessive] GUIDs of parent 1 / parent 2.
    Returns {(shown, carried): probability}; the baby's gene is stored as (shown, carried)."""
    out = {}
    for a, pa in _picks(pair1):
        for b, pb in _picks(pair2):
            for pair, pc in _compare(catalog, a, b, type_filter):
                _add(out, pair, pa * pb * pc)
    return out


def shown_odds(odds):
    """{shown: probability} from gene_odds/skin_odds-style {(shown, carried): p}."""
    out = {}
    for (s, _), p in odds.items():
        _add(out, s, p)
    return out


def skin_odds(range1, range2, shown1, shown2, catalog):
    """Skin (SPEC 3.4). range = gene 2 pair, shown = gene 6 pair, of parent 1 / parent 2 ([] if absent).
    Returns {(shown_tone_guid, (range_dom, range_rec)): probability}:
      * the child's SHOWN tone (its new gene 6, stored twice) is any skintone whose genetic value lies
        between the two tones picked from the parents' SHOWN genes (gene 6), each equally likely.
        (Gene 2 is only used where a gene-6 slot is empty.)
      * the child's gene 2 is one gene-2 allele from each parent, parent 1's first.
      * custom skins with genetic 0 follow the "pure" rule (SPEC 3.4).
    shown_tone None = the game leaves the baby's gene 6 untouched (a parent's tone isn't in the catalog)."""
    r1 = list(range1) if range1 else ['', '']
    r2 = list(range2) if range2 else ['', '']
    s1 = [x if x else r1[i] for i, x in enumerate(list(shown1) if shown1 else ['', ''])]
    s2 = [x if x else r2[i] for i, x in enumerate(list(shown2) if shown2 else ['', ''])]
    items = [dict(it, genetic=_f32(it['genetic'])) for it in catalog]
    out = {}
    for a, pa in _picks(r1):                 # gene-2 alleles: drawn first (SPEC 3.2)
        for b, pb in _picks(r2):
            for t1, q1 in _picks(s1):        # then one tone from each parent's gene 6
                for t2, q2 in _picks(s2):
                    p = pa * pb * q1 * q2
                    i1, i2 = R._find_two(items, t1, t2)
                    if i1 is None or i2 is None:
                        _add(out, (None, (a, b)), p * P_HALF)
                        _add(out, (None, (b, a)), p * (1 - P_HALF))
                        continue
                    g1, g2 = i1['genetic'], i2['genetic']
                    if g1 == 0.0 or g2 == 0.0:
                        pure1 = R.stricmp_eq(s1[0], s1[1]) and g1 == 0.0
                        pure2 = R.stricmp_eq(s2[0], s2[1]) and g2 == 0.0
                        if pure1 == pure2:
                            _add(out, (a, (a, b)), p * P_HALF)
                            _add(out, (b, (b, a)), p * (1 - P_HALF))
                        else:
                            pair = (a, b) if pure1 else (b, a)
                            _add(out, (pair[0], pair), p)
                        continue
                    lo, hi = min(g1, g2), max(g1, g2)
                    cands = [it['id'] for it in items if lo <= it['genetic'] <= hi]
                    if not cands:
                        _add(out, (None, ('', '')), p)
                        continue
                    for c in cands:
                        _add(out, (c, (a, b)), p / len(cands))
    return out


def region_odds(regions1, regions2, use_dominance=True, table=REGION_TABLE):
    """Dominant facial regions (SPEC 4). regions = the dominant slot of gene 5 ("nose,brow,mouth,").
    Returns {region: {"parent1": p, "parent2": p, "dominant": p}} for the 6 regions plus cheekbones
    (follows eyes) and cheek (follows mouth). "dominant" = chance the region is in the baby's gene 5.
    Births are believed to use use_dominance=True (SPEC 4: the value isn't visible in the code)."""
    out = {}
    for reg in table:
        d1 = R.ci_find(regions1 or '', reg) >= 0     # case-insensitive substring, as the game does
        d2 = R.ci_find(regions2 or '', reg) >= 0
        if (not use_dominance) or d1 or (not d2):
            p1 = P_HALF
            dom = p1 * d1 + (1 - p1) * d2
        else:                                         # only parent 2 has it: 67% from parent 2
            p1 = 1 - P_67
            dom = P_67
        out[reg] = {'parent1': p1, 'parent2': 1 - p1, 'dominant': dom}
        if reg in FOLLOWERS:
            out[FOLLOWERS[reg]] = {'parent1': p1, 'parent2': 1 - p1, 'dominant': None}
    return out


def region_choices(from_parent1):
    """{region: True if from parent 1} for the 6 regions -> the game's choice strings for the blend."""
    ch = []
    for reg in REGION_TABLE:
        f = 1 if from_parent1.get(reg, True) else 0
        ch.append(f'{reg},{f}')
        if reg in FOLLOWERS:
            ch.append(f'{FOLLOWERS[reg]},{f}')
    return ch


# ------------------------------------------------------------------ faces

STAGES = [(5, 'Baby'), (0, 'Toddler'), (1, 'Child'), (2, 'Teen'), (3, 'Adult'), (4, 'Elder')]   # young adult = adult (3)
# Every Sim stores an all-zero baby face, so all babies share the plain baby head (the blend still runs and
# only adds float rounding on a few points; Ada's stored baby face rebuilds 464/464 bit-exact).


def birth_parents(no_genes1=False, no_genes2=False, same_sim=False):
    """Who the game uses as the two genetic parents, and whose sex the baby is forced away from.
    The newborn job (FUN_00907390, Code.c:988371-988458) swaps the parents before the genetics call:
      * the same Sim twice (no valid father)           -> parent 1 twice, baby = opposite sex of parent 1
      * exactly one parent with person data 0xA5 != 0  -> the OTHER parent twice, opposite sex of them
        (SDSC offset 0x156; in saves only the Unsavory Charlatan NPCs have it: they pass on no genes)
    Returns (slot1, slot2, opposite_of) with slots 1/2 = which picked parent fills each genetics slot, and
    opposite_of = 1/2/None. Otherwise the baby's sex is 50/50 from a separate random generator."""
    if same_sim:
        return 1, 1, 1
    if not no_genes1 and no_genes2:
        return 1, 1, 1
    if no_genes1 and not no_genes2:
        return 2, 2, 2
    return 1, 2, None


def parent_faces(lxnr_bytes, rig):
    """A Sim's faces for every stage and BOTH sexes, from resource 0xCCCEF852 of their character file
    (the bytes as stored, after QFS decompression). {(age, sex): [[x, y, z] per stage vertex]},
    sex 0 male / 1 female, vertex order = rig['vertexBase'][key] (the install's <xx>Face GMDC order)."""
    shapes = lxnr.parse(lxnr_bytes)['shapes']
    out = {}
    for age, _ in STAGES:
        for sex in (0, 1):
            if f'{age}|{sex}|0|0' in rig['vertexBase']:
                v = lxnr.face_vertices(shapes, rig, age, sex)
                if v is not None:
                    out[(age, sex)] = v
    return out


def child_faces(rig, faces1, faces2, from_parent1, sex, ages=(5, 0, 1, 2, 3, 4)):
    """The child's face at each stage, exactly as the game builds it at birth (SPEC 5, 5c).
    faces1/faces2 = parent_faces() of parent 1 / parent 2; from_parent1 = {region: bool} for the 6
    regions (e.g. drawn with region_odds, or read back from a real child). Returns
    ({age: [[x, y, z] per stage vertex]}, {age: log lines}). rig = rig_game.json from extract_game_rig.py
    (it records which exe build's mask-weight rounding it used: rig['weightRule'])."""
    choices = region_choices(from_parent1)
    out, logs = {}, {}
    for age in ages:
        key = f'{age}|{sex}|0|0'
        if (age, sex) not in faces1 or (age, sex) not in faces2 or key not in rig['corners']:
            continue
        idx = rig['corners'][key]
        stage = dict(rig, ages=[age], genders=[sex], variants=[0], parts={f'{age}|{sex}|0': ['0']},
                     masks={key: {n: [R.f32(w) for w in m] for n, m in rig['masks'][key].items()}})
        f1 = {'mesh': {key: [[[R.f32(c) for c in faces1[(age, sex)][i]] for i in idx]]}}
        f2 = {'mesh': {key: [[[R.f32(c) for c in faces2[(age, sex)][i]] for i in idx]]}}
        child = {'mesh': {key: [[list(v) for v in rig['base']['mesh'][key][0]]]}}
        ok, log = R.blend_parent_faces(f1, f2, choices, stage, child)
        corners = child['mesh'][key][0]
        verts = [None] * len(rig['vertexBase'][key])
        for c, v in enumerate(idx):
            if verts[v] is None:
                verts[v] = corners[c]
        out[age] = verts
        logs[age] = log
    return out, logs


def simulate(seed, dna1, dna2, rig=None, faces1=None, faces2=None, sex=None, catalog=GAME_CATALOG,
             use_dominance=True):
    """One complete birth with the game's own dice from a given generator state (SPEC 3.1, 4): the baby's
    DNA, the region choices and (with rig + faces) the faces. dna = {gene_id: [dominant, recessive]}.
    The real game's state is unknown, so use this for 'one possible baby', not a prediction."""
    rng = R.Rng(seed)
    d1, d2, baby = R.Dna(dna1), R.Dna(dna2), R.Dna({})
    cat = {k: [dict(it, genetic=_f32(it['genetic'])) for it in v] for k, v in catalog.items()}
    for g in range(1, 16):
        if d1.has(g) or d2.has(g):
            ok, pair = R.inherit_gene(rng, g, d1, d2, baby, cat)
            if ok:
                baby.set(g, pair)
    stub = {'regionTable': REGION_TABLE, 'cheekbonesRegion': 'eyes', 'separator': ',',
            'ages': [], 'genders': [], 'variants': [], 'parts': {}, 'masks': {}, 'rules': []}
    _, choices, _, _ = R.build_descendant_face(rng, {'mesh': {}}, {'mesh': {}}, d1, d2, baby,
                                               use_dominance, stub, {'mesh': {}})
    from_p1 = {c.split(',')[0]: c.endswith(',1') for c in choices if c.split(',')[0] in REGION_TABLE}
    res = {'dna': baby.to_json(), 'from_parent1': from_p1, 'rng_state': rng.seed}
    if rig is not None and faces1 is not None and faces2 is not None and sex in (0, 1):
        res['faces'], res['log'] = child_faces(rig, faces1, faces2, from_p1, sex)
    return res
