"""The game-exact Baby Planner (ts2gen): the chances against the game's own code (ts2gen/reference.py, a literal
port of Sims2EP9.exe's genetics) run many times, hand-checked rules, the face blend on a tiny fake rig, and the
readers for the game's face rules and program. Nothing here needs the game installed."""
import collections
import os
import random
import struct
import tempfile
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)
from ts2gen import faceinfo, lxnr
from ts2gen import genetics as T
from ts2gen import reference as R
from ts2gen import rig as RIG

C = T.GAME_CATALOG
H = {it['name']: it['id'] for it in C['hair']}
E = {it['name']: it['id'] for it in C['eye']}
S = {it['name']: it['id'] for it in C['skin']}
ALIEN_SKIN = '6baf064a-85ad-4e37-8d81-a987e9f8da46'


def catalog():
    cat = {k: [dict(it, genetic=T._f32(it['genetic'])) for it in v] for k, v in C.items()}
    cat['skin'] = cat['skin'] + [{'id': ALIEN_SKIN, 'name': 'Alien', 'genetic': 0.0}]
    return cat


def run_game(d1, d2, n, seed):
    """n births with the game's own code from random dice: what the babies got."""
    cat = catalog()
    tally = collections.defaultdict(collections.Counter)
    rnd = random.Random(seed)
    stub = {'regionTable': T.REGION_TABLE, 'cheekbonesRegion': 'eyes', 'separator': ',',
            'ages': [], 'genders': [], 'variants': [], 'parts': {}, 'masks': {}, 'rules': []}
    for _ in range(n):
        rng = R.Rng(rnd.getrandbits(32))
        D1, D2, baby = R.Dna(d1), R.Dna(d2), R.Dna({})
        for g in range(1, 16):
            if D1.has(g) or D2.has(g):
                ok, pair = R.inherit_gene(rng, g, D1, D2, baby, cat)
                if ok:
                    baby.set(g, pair)
        _, ch, _, _ = R.build_descendant_face(rng, {'mesh': {}}, {'mesh': {}}, D1, D2, baby, True, stub, {'mesh': {}})
        tally['hair'][tuple(baby.get(1))] += 1
        tally['eyes'][tuple(baby.get(3))] += 1
        tally['skin'][(baby.get(6)[0] or None, tuple(baby.get(2)))] += 1
        for c in ch:
            r, f = c.split(',')
            tally['from1_' + r][f == '1'] += 1
        for r in T.REGION_TABLE:
            tally['dom_' + r][r in baby.get(5)[0].split(',')] += 1
    return tally, cat


CASES = [
    ({1: [H['Black'], H['Blond']], 2: [S['Medium'], S['Light']], 3: [E['Green'], E['Dark Blue']],
      5: ['brow,mouth,ears,', ''], 6: [S['Medium'], S['Medium']]},
     {1: [H['Red'], H['Blond']], 2: [S['Dark'], S['Light']], 3: [E['Grey'], E['Light Blue']],
      5: ['nose,brow,eyes,', ''], 6: [S['Dark'], S['Dark']]}),
    # grey hair (genetic 0), an eye colour the catalog hasn't got, a "pure" custom skin
    ({1: [H['Grey'], H['Brown']], 2: [ALIEN_SKIN] * 2, 3: ['deadbeef-0000-0000-0000-000000000000', E['Green']],
      6: [ALIEN_SKIN] * 2},
     {1: [H['Blond'], H['Red']], 2: [S['Light'], S['Dark']], 3: [E['Alien'], E['Green']], 5: ['jaw,', ''],
      6: [S['Light'], S['Light']]}),
]


class ChancesMatchTheGame(unittest.TestCase):
    N = 20000   # enough to catch a wrong rule (5 standard errors), small enough for the build's time budget

    def check(self, observed, expected, n):
        for k in set(observed) | set(expected):
            e, o = expected.get(k, 0.0), observed.get(k, 0) / n
            if e in (0.0, 1.0):
                self.assertAlmostEqual(o, e, places=12, msg=k)
            else:
                self.assertLess(abs(o - e) / (e * (1 - e) / n) ** .5, 5.0, msg=(k, o, e))

    def test_against_literal_game_code(self):
        for i, (d1, d2) in enumerate(CASES):
            tally, cat = run_game(d1, d2, self.N, i)
            self.check(tally['hair'], T.gene_odds(d1[1], d2[1], cat['hair']), self.N)
            self.check(tally['eyes'], T.gene_odds(d1[3], d2[3], cat['eye'], 3), self.N)
            self.check(tally['skin'], T.skin_odds(d1.get(2), d2.get(2), d1.get(6), d2.get(6), cat['skin']), self.N)
            for r, v in T.region_odds(d1.get(5, [''])[0], d2.get(5, [''])[0]).items():
                self.check(tally['from1_' + r], {True: v['parent1'], False: v['parent2']}, self.N)
                if v['dominant'] is not None:
                    self.check(tally['dom_' + r], {True: v['dominant'], False: 1 - v['dominant']}, self.N)


class HandChecked(unittest.TestCase):
    def test_lower_genetic_shows(self):
        odds = T.shown_odds(T.gene_odds([H['Black'], H['Black']], [H['Blond'], H['Blond']], C['hair']))
        self.assertEqual(odds, {H['Black']: 1.0})

    def test_equal_strength_is_a_coin_toss(self):
        odds = T.shown_odds(T.gene_odds([H['Blond'], H['Blond']], [H['Red'], H['Red']], C['hair']))
        self.assertEqual(odds, {H['Blond']: 0.5, H['Red']: 0.5})

    def test_unknown_colour_is_a_coin_toss(self):
        odds = T.shown_odds(T.gene_odds(['deadbeef-0000-0000-0000-000000000000'] * 2, [E['Green']] * 2, C['eye'], 3))
        self.assertEqual(odds, {'deadbeef-0000-0000-0000-000000000000': 0.5, E['Green']: 0.5})

    def test_genetic_zero_wins(self):
        odds = T.shown_odds(T.gene_odds([H['Grey']] * 2, [H['Black']] * 2, catalog()['hair']))
        self.assertEqual(odds, {H['Grey']: 1.0})

    def test_skin_comes_from_shown_tones_not_range_genes(self):
        # parent 1 SHOWS medium but carries light/light range genes; parent 2 shows and carries dark
        odds = T.skin_odds([S['Light'], S['Light']], [S['Dark'], S['Dark']],
                           [S['Medium'], S['Medium']], [S['Dark'], S['Dark']], C['skin'])
        shown = T.shown_odds(odds)
        self.assertNotIn(S['Light'], shown)
        for t in ('Medium', 'Medium-Dark', 'Dark'):
            self.assertAlmostEqual(shown[S[t]], 1 / 3)
        self.assertEqual({k[1] for k in odds}, {(S['Light'], S['Dark'])})

    def test_dominance_bias_only_for_parent_2(self):
        only2 = T.region_odds('', 'nose,')['nose']
        only1 = T.region_odds('nose,', '')['nose']
        self.assertAlmostEqual(only2['parent2'], 0.67, places=6)
        self.assertAlmostEqual(only1['parent1'], 0.5)
        self.assertAlmostEqual(only1['dominant'], 0.5)
        self.assertEqual(T.region_odds('eyes,', 'eyes,')['cheekbones']['parent1'], 0.5)

    def test_single_parent_rules(self):
        self.assertEqual(T.birth_parents(), (1, 2, None))
        self.assertEqual(T.birth_parents(no_genes2=True), (1, 1, 1))    # the other parent is a Charlatan
        self.assertEqual(T.birth_parents(no_genes1=True), (2, 2, 2))
        self.assertEqual(T.birth_parents(True, True), (1, 2, None))      # only "exactly one" counts
        self.assertEqual(T.birth_parents(same_sim=True), (1, 1, 1))

    def test_choice_strings(self):
        self.assertEqual(T.region_choices({'nose': True, 'eyes': False}),
                         ['nose,1', 'brow,1', 'mouth,1', 'cheek,1', 'eyes,0', 'cheekbones,0', 'jaw,1', 'ears,1'])


class FakeRig(unittest.TestCase):
    """4 points, 3 triangles. Point 0 is a corner of all three triangles, so it counts three times in a centre."""
    KEY = '3|0|0|0'
    CORNERS = [0, 1, 2, 0, 2, 3, 0, 3, 1]

    def rig(self, limit=None):
        nose = [1.0 if v in (0, 1) else 0.0 for v in self.CORNERS]
        brow = [1.0 if v in (2, 3) else 0.0 for v in self.CORNERS]
        base = [[0.0, 0.0, 0.0]] * 4
        r = {'regionTable': T.REGION_TABLE, 'cheekbonesRegion': 'eyes', 'separator': ',',
             'vertexBase': {self.KEY: base}, 'corners': {self.KEY: self.CORNERS},
             'masks': {self.KEY: {'nose': nose, 'brow': brow}},
             'base': {'mesh': {self.KEY: [[list(base[v]) for v in self.CORNERS]]}},
             'rules': [{'a': 'nose', 'b': 'brow', 'c': 'brow', 'd': 'brow'}], 'enforceLimits': bool(limit), 'limits': {}}
        if limit:
            r['limits'] = {'nose|brow': {'6': limit}}   # age 3, male, variant 0
        return r

    def test_whole_regions_copied_from_the_chosen_parent(self):
        f1 = {(3, 0): [[1.0, 0, 0], [1.0, 0, 0], [1.0, 0, 0], [1.0, 0, 0]]}
        f2 = {(3, 0): [[2.0, 0, 0], [2.0, 0, 0], [2.0, 0, 0], [2.0, 0, 0]]}
        faces, _ = T.child_faces(self.rig(), f1, f2, {'nose': True, 'brow': False}, 0, ages=(3,))
        self.assertEqual([v[0] for v in faces[3]], [1.0, 1.0, 2.0, 2.0])

    def test_centres_count_triangle_corners(self):
        # the nose's centre over its 5 corners (point 0 three times, point 1 twice) is z = 2.0; per point it
        # would be 2.5. With the gap limited to 1.0 the brow moves up by 1.0 (not 1.5).
        f = {(3, 0): [[0, 0, 0.0], [0, 0, 5.0], [0, 0, 0.0], [0, 0, 0.0]]}
        faces, logs = T.child_faces(self.rig([-9999.0, 1.0]), f, f, {}, 0, ages=(3,))
        self.assertAlmostEqual(faces[3][2][2], 1.0, places=5)
        self.assertTrue(logs[3])

    def test_missing_faces_are_skipped(self):
        faces, _ = T.child_faces(self.rig(), {}, {}, {}, 0)
        self.assertEqual(faces, {})


class Readers(unittest.TestCase):
    def test_face_shape_parser_rejects_damaged_data(self):
        good = (struct.pack('<II', 5, 1) + struct.pack('<I', 5) + struct.pack('<I', lxnr.TAG_KEYE)
                + struct.pack('<H', 1) + struct.pack('<3f', 0, 0, 0) + struct.pack('<I', lxnr.TAG_MSTR)
                + struct.pack('<H', 2) + struct.pack('<2H', 0, 0) + struct.pack('<I', lxnr.TAG_DATA))
        self.assertEqual(len(lxnr.parse(good)['shapes'][5]), 2)
        for bad in (good[:-3], good[:20], good.replace(struct.pack('<2H', 0, 0), struct.pack('<2H', 0, 9)),
                    struct.pack('<II', 5, 10 ** 6)):
            with self.assertRaises(ValueError):
                lxnr.parse(bad)

    def test_face_shape_writer(self):
        # (Studio 0.73b) parse then build gives the same bytes: the game's merge (first pool vector within 1e-4 on
        # every axis) and layout. Checked on every stored face in the Legacy copy on 10 Dec 2026.
        good = (struct.pack('<II', 5, 1) + struct.pack('<I', 5) + struct.pack('<I', lxnr.TAG_KEYE)
                + struct.pack('<H', 1) + struct.pack('<3f', 0, 0, 0) + struct.pack('<I', lxnr.TAG_MSTR)
                + struct.pack('<H', 2) + struct.pack('<2H', 0, 0) + struct.pack('<I', lxnr.TAG_DATA))
        r = lxnr.parse(good)
        self.assertEqual(lxnr.build(r['version'], [5], r['shapes']), good)
        rng = random.Random(7)
        shapes = {k: [(rng.choice((0.0, 0.01, 0.01004)), rng.uniform(-1, 1), 0.0) for _ in range(300)] for k in (0x103, 0x5)}
        d = lxnr.build(5, [0x103, 0x5], shapes)
        back = lxnr.parse(d)
        self.assertEqual(lxnr.build(5, [0x103, 0x5], back['shapes']), d)
        for k, vs in shapes.items():   # every vector kept within the merge distance
            for v, w in zip(vs, back['shapes'][k]):
                self.assertTrue(all(abs(a - b) < 1e-4 for a, b in zip(v, w)))
        pool = struct.unpack_from('<H', d, 16 + 4)[0]
        self.assertLess(pool, 600)   # 0.01 and 0.01004 joined
        for keys, sh in (([1, 1], {1: []}), ([1], {1: [(float('nan'), 0, 0)]})):
            with self.assertRaises(ValueError):
                lxnr.build(5, keys, sh)

    def test_face_rules(self):
        s = lambda t: struct.pack('<I', len(t)) + t
        d = (struct.pack('<II', 1, 1) + s(b'nose') + s(b'brow') + s(b'up') + s(b'down')
             + struct.pack('<I', 1) + struct.pack('<II', 3, 0) + s(b'nose') + s(b'brow') + struct.pack('<2f', -1.0, 2.0))
        got = faceinfo.parse(d)
        self.assertEqual(got['rules'], [{'a': 'nose', 'b': 'brow', 'c': 'up', 'd': 'down'}])
        self.assertEqual(len(got['limits']), 1)
        for bad in (d[:-2], d + b'x', struct.pack('<II', 1, 10 ** 6)):
            with self.assertRaises(ValueError):
                faceinfo.parse(bad)


def fake_exe(folder, sections, pattern_to=None):
    """A tiny Windows program: section headers only, plus (optionally) the game's mask-weight code pointing at
    a stored 255.0f."""
    base, pe, opt = 0x400000, 0x80, 0xE0
    data = bytearray(0x800)
    struct.pack_into('<I', data, 0x3C, pe)
    data[pe:pe + 4] = b'PE\0\0'
    struct.pack_into('<H', data, pe + 6, len(sections))
    struct.pack_into('<H', data, pe + 20, opt)
    struct.pack_into('<I', data, pe + 52, base)
    for i, name in enumerate(sections):
        o = pe + 24 + opt + 40 * i
        data[o:o + 8] = name.ljust(8, b'\0')
        struct.pack_into('<IIII', data, o + 8, 0x100, 0x1000 * (i + 1), 0x100, 0x400 + 0x100 * i if i < 4 else 0)
    if pattern_to is not None:
        struct.pack_into('<f', data, 0x400 + 0x80, pattern_to)
        code = b'\x66\x0f\x5a\xd8\xf3\x0f\x10\x05' + struct.pack('<I', 0) + b'\xf3\x0f\x5e\x1d' + struct.pack('<I', base + 0x1000 + 0x80)
        data[0x400:0x400 + len(code)] = code
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'Sims2EP9.exe')
    with open(path, 'wb') as f:
        f.write(bytes(data))
    return path


class WeightRule(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, self.tmp, True)

    def test_rules(self):
        t = lambda *p: os.path.join(self.tmp, *p)
        self.assertEqual(RIG.detect_weight_rule(fake_exe(t('a', 'X', 'TSBin'), [b'.text'], 255.0))[0], 'divide')
        self.assertEqual(RIG.detect_weight_rule(fake_exe(t('b', 'X', 'TSBin'), [b'.text'], 254.0))[0], 'reciprocal')
        self.assertEqual(RIG.detect_weight_rule(fake_exe(t('c', 'SP9', 'TSBin'), [b'.text', b'.ooa']))[0], 'reciprocal')
        self.assertEqual(RIG.detect_weight_rule(fake_exe(t('d', 'X', 'TSBin'), [b'.text', b'.bind']))[0], 'divide')
        self.assertEqual(RIG.detect_weight_rule(fake_exe(t('e', 'EP9', 'TSBin'), [b'.text']))[0], 'divide')
        self.assertEqual(RIG.detect_weight_rule(fake_exe(t('f', 'Disc', 'TSBin'), [b'.text']))[0], 'reciprocal')
        self.assertEqual(RIG.detect_weight_rule(None)[0], 'reciprocal')
        bad = t('g.exe')
        with open(bad, 'wb') as f:
            f.write(b'not a program')
        self.assertEqual(RIG.detect_weight_rule(bad)[0], 'reciprocal')

    def test_game_exe_found_in_either_layout(self):
        legacy = os.path.join(self.tmp, 'Legacy')
        fake_exe(os.path.join(legacy, 'EP9', 'TSBin'), [b'.text'])
        uc = os.path.join(self.tmp, 'UC')
        fake_exe(os.path.join(uc, 'Fun with Pets', 'SP9', 'TSBin'), [b'.text'])
        self.assertTrue(RIG.game_exe(legacy).endswith(os.path.join('EP9', 'TSBin', 'Sims2EP9.exe')))
        self.assertTrue(RIG.game_exe(uc).endswith(os.path.join('SP9', 'TSBin', 'Sims2EP9.exe')))
        self.assertIsNone(RIG.game_exe(os.path.join(self.tmp, 'nothing')))


# The real birth the engine was checked on (SPEC 5c): only on a PC that has it; saves are never committed.
REAL_RIG = os.environ.get('TS2_RIG', '')   # the rig's rig_game.json, given with TS2_REAL_BIRTH (audit T1: no path in the code)
REAL_HOOD = os.path.join(os.path.expanduser('~'), 'Documents', 'EA Games', 'The Sims™ 2 Ultimate Collection',
                         'Neighborhoods', 'G001', 'Characters')


@unittest.skipUnless(os.environ.get('TS2_REAL_BIRTH') and os.path.exists(REAL_RIG)
                     and os.path.exists(os.path.join(REAL_HOOD, 'G001_User00446.package')),
                     'needs TS2_REAL_BIRTH=1, TS2_RIG=<rig_game.json> and the real-birth save (SPEC 5c)')
class RealBirth(unittest.TestCase):
    def test_ada(self):
        import json
        import face3d
        rig = json.load(open(REAL_RIG))

        def lx(f):
            path = os.path.join(REAL_HOOD, f)
            for t, g, i, i2, off, size, comp in face3d._package_index(path):
                if t == face3d.T_LXNR:
                    return face3d.read_res(path, off, size, comp)
        f1, f2 = T.parent_faces(lx('G001_User00008.package'), rig), T.parent_faces(lx('G001_User00007.package'), rig)
        faces, _ = T.child_faces(rig, f1, f2, dict(nose=True, brow=False, mouth=True, eyes=False, jaw=False, ears=True), 1)
        path, seen = os.path.join(REAL_HOOD, 'G001_User00446.package'), set()
        for t, g, i, i2, off, size, comp in face3d._package_index(path):   # Ada's own face meshes, as the game made them
            if t != face3d.T_GMDC:
                continue
            data = face3d.read_res(path, off, size, comp)
            m = __import__('re').search(rb'!age(\d)_0_gmdc', data[:400])
            if not m or int(m.group(1)) not in (5, 0, 1):
                continue
            want = face3d.Mesh(data).v
            self.assertEqual([struct.pack('<3f', *x) for x in faces[int(m.group(1))]], [struct.pack('<3f', *x) for x in want])
            seen.add(int(m.group(1)))
        self.assertEqual(seen, {5, 0, 1})


if __name__ == '__main__':
    unittest.main()
