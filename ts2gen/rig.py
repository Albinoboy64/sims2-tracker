"""The game's face rig, read from a Sims 2 install (read-only): what the game uses to build a newborn's face.

For each life stage (baby, toddler, child, teen, adult, elder) and sex:
- the stage's plain face mesh (Sims3D/Sims03.package: buFace, puFace, cuFace, tm/tfFace, am/afFace, em/efFace);
- the soft region masks: Catalog/Skins/Skins.package "faceregion" property sets -> their 3IDR -> a shape in
  Sims3D/CASFace.package -> that shape's mesh (uuMask*, cuMask*). A mask's weight for a face point is the alpha
  byte of the mask mesh's colour at the same UV (within 1e-4), as the game matches them;
- the rules and height limits (Catalog/Skins/FaceInfo.package, resource 0x46414345) that shift a region up or
  down when it ends up too far from its neighbour.

The game works per triangle corner (a face point is counted once for every triangle it's in), so the engine's rig
(for_engine) holds everything per corner; the file built here keeps it per point plus the corner list, and the
masks as their alpha bytes, so one file serves both exe builds:
- Legacy Collection: weight = alpha / 255.0f (an SSE divide, read from its code);
- Ultimate Collection and the classic disc exe: weight = alpha * float32(1/255) (only this rebuilds a real
  newborn's face bit for bit).
detect_weight_rule tells them apart from the exe's bytes; nothing is ever run.
"""
import glob
import math
import os
import re
import struct

from . import faceinfo

RIG_FORMAT = 1
T_GMDC, T_SHPE, T_3IDR, T_PROP, T_FACE = 0xAC4F8687, 0xFC6EB1F7, 0xAC506764, 0x8C93BF6C, 0x46414345
T_FACEMOD = 0x0C93E3DE  # the face sliders' property sets (type=facemodifier)
E_VERT, E_UV, E_COLOR = 0x5B830781, 0xBB8307AB, 0xDB830795
# (age, sex 0 male / 1 female, stage mesh). Face-manager ages: 0 toddler, 1 child, 2 teen, 3 adult (young adults
# too), 4 elder, 5 baby. The baby stage is blended too, with only the base region masks (their age flags 255
# include the baby bit 0x20; the up/down correction masks don't), so its rules copy regions but never shift.
STAGES = [(5, 0, 'buFace'), (5, 1, 'buFace'), (0, 0, 'puFace'), (0, 1, 'puFace'), (1, 0, 'cuFace'), (1, 1, 'cuFace'),
          (2, 0, 'tmFace'), (2, 1, 'tfFace'), (3, 0, 'amFace'), (3, 1, 'afFace'), (4, 0, 'emFace'), (4, 1, 'efFace')]
AGE_FLAG = {0: 0x01, 1: 0x02, 2: 0x04, 3: 0x08, 4: 0x10, 5: 0x20}   # catalog age bit flags
GENDER_FLAG = {0: 0x02, 1: 0x01}                                     # catalog: 1 = female, 2 = male
F_EPS = 0.0001
REGION_TABLE = ['nose', 'brow', 'mouth', 'eyes', 'jaw', 'ears']


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


F_INV255 = f32(1.0 / 255.0)
WEIGHT_RULES = {'divide': lambda a: f32(a / 255.0), 'reciprocal': lambda a: f32(a * F_INV255)}


# ---------------------------------------------------------------- where the files are

def res_folder(install):
    """The base game's TSData/Res folder in an install (the Legacy Collection's Base, the Ultimate Collection's
    Double Deluxe/Base), or None."""
    for pat in (os.path.join(install, 'Base', 'TSData', 'Res'), os.path.join(install, '*', 'Base', 'TSData', 'Res'),
                os.path.join(install, 'TSData', 'Res')):
        for p in sorted(glob.glob(pat)):
            if os.path.isfile(os.path.join(p, 'Sims3D', 'Sims03.package')):
                return p
    return None


def game_exe(install):
    """The install's real game program, Sims2EP9.exe (the Legacy Collection's EP9/TSBin, the Ultimate
    Collection's Fun with Pets/SP9/TSBin), never a launcher next to it. None if there isn't one."""
    for pat in (os.path.join(install, '*', 'TSBin', 'Sims2EP9.exe'), os.path.join(install, '*', '*', 'TSBin', 'Sims2EP9.exe'),
                os.path.join(install, 'TSBin', 'Sims2EP9.exe')):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


def _sections(data):
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    if data[pe:pe + 4] != b'PE\0\0':
        raise ValueError('not a Windows program')
    nsec = struct.unpack_from('<H', data, pe + 6)[0]
    optsz = struct.unpack_from('<H', data, pe + 20)[0]
    base = struct.unpack_from('<I', data, pe + 52)[0]
    secs = []
    for i in range(min(nsec, 96)):
        o = pe + 24 + optsz + 40 * i
        name = data[o:o + 8].rstrip(b'\0')
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, o + 8)
        secs.append((name, base + va, max(vsize, rsize), raw))
    return secs


def detect_weight_rule(exe_path):
    """('divide' | 'reciprocal', reason) for the exe that plays the saves. Reads its bytes only; nothing is run.
    - the weight code readable (SSE divss by 255.0f, the Legacy Collection's): 'divide';
    - an EA app Ultimate Collection exe (DRM-packed, '.ooa' section; classic code): 'reciprocal';
    - a Legacy Collection exe whose code is wrapped (Steam's '.bind' section, or the EP9/TSBin layout):
      'divide', as its code was read from an unwrapped copy;
    - anything else (the classic disc exe): 'reciprocal'."""
    if not exe_path:
        return 'reciprocal', 'no Sims2EP9.exe found; assuming the Ultimate Collection rule'
    try:
        with open(exe_path, 'rb') as f:
            data = f.read(64 * 2**20)
        secs = _sections(data)
    except (OSError, ValueError, struct.error) as e:
        return 'reciprocal', '%s unreadable (%s); assuming the Ultimate Collection rule' % (exe_path, e)
    # cvtpd2ps xmm3,xmm0 ; movss xmm0,[0.0001f] ; divss xmm3,[255.0f]   (the mask weight conversion)
    for m in re.finditer(rb'\x66\x0f\x5a\xd8\xf3\x0f\x10\x05(.{4})\xf3\x0f\x5e\x1d(.{4})', data, re.S):
        addr = struct.unpack('<I', m.group(2))[0]
        for n, va, size, raw in secs:
            if va <= addr < va + size and raw + addr - va + 4 <= len(data) \
                    and struct.unpack_from('<f', data, raw + addr - va)[0] == 255.0:
                return 'divide', 'weight = alpha / 255.0f (divss found in the code)'
    if any(n == b'.ooa' for n, *_ in secs):
        return 'reciprocal', 'EA app Ultimate Collection build (classic code)'
    pack = os.path.basename(os.path.dirname(os.path.dirname(exe_path))).lower()
    if any(n == b'.bind' for n, *_ in secs) or pack == 'ep9':
        return 'divide', 'Legacy Collection build (its code divides by 255.0f)'
    return 'reciprocal', 'classic build'


# ---------------------------------------------------------------- reading (the tracker's own package readers)

class _Pkg:
    def __init__(self, path):
        import face3d   # the tracker's DBPF readers (QFS, index checks)
        self.path, self._f = path, face3d
        self.entries = face3d._package_index(path)

    def of_type(self, t):
        return [e for e in self.entries if e[0] == t]

    def read(self, e):
        return self._f.read_res(self.path, e[4], e[5], e[6])

    def name(self, e):
        return self._f._sgname(self._f.read_res(self.path, e[4], e[5], e[6], limit=400))


def _gmdc(d):
    import face3d
    return face3d.parse_gmdc(d)


def _el(g, idxs, ident):
    for k in idxs:
        if 0 <= k < len(g['els']) and g['els'][k][0] == ident:
            return g['els'][k][2]
    return None


def _stage_mesh(g):
    """(points, uvs, corners) of a stage face: the populated element set (link 0), groups' corners joined."""
    link = g['links'][0][0]
    v, uv = _el(g, link, E_VERT), _el(g, link, E_UV)
    verts = [tuple(f32(c) for c in x) for x in struct.iter_unpack('<3f', v)]
    uvs = [tuple(f32(c) for c in x) for x in struct.iter_unpack('<2f', uv)]
    corners = []
    for _li, _name, faces, _bones in g['groups']:
        corners += faces
    if not corners or max(corners) >= len(verts) or len(uvs) != len(verts):
        raise ValueError('a stage face with corners outside its points')
    return verts, uvs, corners


def read_props(d):
    """A property set's {name: value} (binary, or the XML form). None if it isn't one."""
    if d[:4] == b'\xe0\x50\xe7\xcb':
        try:
            p, out = 10, {}
            for _ in range(min(struct.unpack_from('<I', d, 6)[0], 4096)):
                t, ln = struct.unpack_from('<II', d, p)
                name = d[p + 8:p + 8 + ln].decode('latin1')
                p += 8 + ln
                if t == 0x0B8BEA18:
                    n = struct.unpack_from('<I', d, p)[0]
                    out[name] = d[p + 4:p + 4 + n].decode('latin1')
                    p += 4 + n
                elif t == 0xABC78708:
                    out[name] = struct.unpack_from('<f', d, p)[0]; p += 4
                elif t == 0xCBA908E1:
                    out[name] = bool(d[p]); p += 1
                else:
                    out[name] = struct.unpack_from('<I', d, p)[0]; p += 4
            return out
        except (struct.error, IndexError):
            return None
    s = d.decode('latin1', 'replace')
    if '<' not in s:
        return None
    return {m.group(1): m.group(2) for m in re.finditer(r'<Any\w+\s+key="([^"]+)"[^>]*>([^<]*)</Any\w+>', s)}


def _refs_3idr(d):
    magic, ver, cnt = struct.unpack_from('<III', d, 0)
    sz = 16 if ver == 2 else 12
    out = []
    for i in range(min(cnt, 4096)):
        if 12 + i * sz + sz > len(d):
            break
        t, gr, ins = struct.unpack_from('<III', d, 12 + i * sz)
        ih = struct.unpack_from('<I', d, 12 + i * sz + 12)[0] if sz == 16 else 0
        out.append((t, gr, ins, ih))
    return out


def _int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def build_rig(res_dir, progress=None):
    """The rig file's contents for one install's base Res folder (see the module notes). progress(0..1)."""
    tell = progress or (lambda x: None)
    sims03 = _Pkg(os.path.join(res_dir, 'Sims3D', 'Sims03.package'))
    casface = _Pkg(os.path.join(res_dir, 'Sims3D', 'CASFace.package'))
    skins = _Pkg(os.path.join(res_dir, 'Catalog', 'Skins', 'Skins.package'))
    fi = _Pkg(os.path.join(res_dir, 'Catalog', 'Skins', 'FaceInfo.package'))

    want = {stem.lower() for _a, _g, stem in STAGES}
    stage_gmdc = {}
    for e in sims03.of_type(T_GMDC):
        m = re.match(r'^([a-z]{2}face)_tslocator_gmdc', sims03.name(e) or '')
        if m and m.group(1) in want and m.group(1) not in stage_gmdc:
            stage_gmdc[m.group(1)] = _gmdc(sims03.read(e))
    tell(0.1)
    cas = {}
    for e in casface.of_type(T_GMDC):
        n = re.sub(r'_tslocator_gmdc.*$', '', casface.name(e) or '')
        if 'mask' in n and n not in cas:
            cas[n] = e
    shpe = {(e[1], e[2], e[3]): e for e in casface.of_type(T_SHPE)}
    idr = {(e[1], e[2], e[3]): e for e in skins.of_type(T_3IDR)}
    regions = []   # (name, age flags, gender flags, mask mesh)
    for e in skins.of_type(T_PROP):
        pr = read_props(skins.read(e))
        if not pr or pr.get('type') != 'faceregion' or _int(pr.get('species', 1), 1) != 1:
            continue
        ie = idr.get((e[1], e[2], e[3]))
        if ie is None:
            continue
        refs = _refs_3idr(skins.read(ie))
        k = _int(pr.get('shapekeyidx', 0))
        if not 0 <= k < len(refs):
            continue
        t = refs[k]
        se = shpe.get((t[1], t[2], t[3])) or next((x for kk, x in shpe.items() if kk[1] == t[2]), None)
        if se is None:
            continue
        m = re.search(rb'([a-zA-Z]{2}Mask[A-Za-z]+)_tslocator_gmnd', casface.read(se))
        stem = m.group(1).decode().lower() if m else None
        if stem not in cas:
            continue
        regions.append((pr['name'], _int(pr.get('age')), _int(pr.get('gender')), stem))
    tell(0.25)
    mask_mesh = {}
    for _n, _a, _g, stem in regions:
        if stem not in mask_mesh:
            mask_mesh[stem] = _gmdc(casface.read(cas[stem]))

    stages = {}
    for n, (age, gender, stem) in enumerate(STAGES):
        verts, uvs, corners = _stage_mesh(stage_gmdc[stem.lower()])
        grid = {}
        for j, (tu, tv) in enumerate(uvs):
            grid.setdefault((math.floor(tu / F_EPS), math.floor(tv / F_EPS)), []).append(j)
        alpha, srcs = {}, {}
        for name, aflag, gflag, mstem in regions:
            if not (aflag & AGE_FLAG[age]) or not (gflag & GENDER_FLAG[gender]):
                continue
            mg = mask_mesh[mstem]
            a = [0] * len(verts)
            used = False
            for li, _gname, _faces, _bones in mg['groups']:   # the game walks every group
                if not 0 <= li < len(mg['links']):
                    continue
                link = mg['links'][li][0]
                uv_d, col_d = _el(mg, link, E_UV), _el(mg, link, E_COLOR)
                if not uv_d or not col_d:
                    continue
                used = True
                muv = list(struct.iter_unpack('<2f', uv_d))
                mc = [x[0] for x in struct.iter_unpack('<I', col_d[:len(col_d) // 4 * 4])]
                for i in range(min(len(muv), len(mc))):
                    al = mc[i] >> 24
                    if not al:          # below the game's 0.0001 cut-off: no weight
                        continue
                    u, v = f32(muv[i][0]), f32(muv[i][1])
                    cu, cv = math.floor(u / F_EPS), math.floor(v / F_EPS)
                    for du in (-1, 0, 1):
                        for dv in (-1, 0, 1):
                            for j in grid.get((cu + du, cv + dv), ()):
                                tu, tv = uvs[j]
                                if abs(f32(tu - u)) < F_EPS and abs(f32(tv - v)) < F_EPS:
                                    a[j] = al
            if used:
                alpha[name] = a
                srcs[name] = mstem
        stages['%d|%d|0|0' % (age, gender)] = {'mesh': stem, 'v': [list(x) for x in verts], 'uv': [list(x) for x in uvs],
                                               'corners': corners, 'alpha': alpha, 'src': srcs}
        tell(0.25 + 0.7 * (n + 1) / len(STAGES))

    fe = fi.of_type(T_FACE)
    if not fe:
        raise ValueError('no face rules in FaceInfo.package')
    info = faceinfo.parse(fi.read(fe[0]))
    limits = {}
    for rec in info['limits']:
        age = 3 if rec['age'] == 7 else rec['age']
        key = ((0 & 0xFF) << 7 | age & 0x7F) * 2 | rec['gender'] & 1     # variant 0, as the game keys them
        limits.setdefault('%s|%s' % (rec['a'], rec['b']), {})[str(key)] = [f32(rec['min']), f32(rec['max'])]
    tell(1.0)
    return {'format': RIG_FORMAT, 'stages': stages, 'rules': info['rules'], 'limits': limits}


def read_sliders(res_dir):
    """The human face sliders' own settings from Catalog/Skins/Skins.package's "facemodifier" property sets:
    {slider mesh name (lower case, e.g. "uumodnosesize"): {"name", "scale": {stage age: (positive, negative)},
    "limits": (negative, positive)}}. The scale is what the game multiplies a slider value by at each age before
    adding its delta (TS2Anthropometry STUDIO_DATA.md, section 7: one value list for every age, each age's own
    scales); a scale of 0 switches that side off (babies). The mesh is found as the face regions' masks are:
    property set -> its 3IDR -> a shape in CASFace.package -> the uuMod mesh it names. Read only."""
    skins = _Pkg(os.path.join(res_dir, 'Catalog', 'Skins', 'Skins.package'))
    casface = _Pkg(os.path.join(res_dir, 'Sims3D', 'CASFace.package'))
    shpe = {(e[1], e[2], e[3]): e for e in casface.of_type(T_SHPE)}
    idr = {(e[1], e[2], e[3]): e for e in skins.of_type(T_3IDR)}
    out = {}
    for e in skins.of_type(T_FACEMOD):
        pr = read_props(skins.read(e))
        if not pr or pr.get('type') != 'facemodifier' or _int(pr.get('species', 1), 1) != 1:
            continue
        ie = idr.get((e[1], e[2], e[3]))
        if ie is None:
            continue
        refs = _refs_3idr(skins.read(ie))
        k = _int(pr.get('shapekeyidx', 0))
        if not 0 <= k < len(refs):
            continue
        t = refs[k]
        se = shpe.get((t[1], t[2], t[3])) or next((x for kk, x in shpe.items() if kk[1] == t[2]), None)
        if se is None:
            continue
        m = re.search(rb'(uuMod[A-Za-z0-9_\-]+?)_tslocator_gmnd', casface.read(se), re.I)
        if not m:
            continue
        stem = m.group(1).decode().lower()

        def num(key, default):
            try:
                return f32(float(pr.get(key, default)))
            except (TypeError, ValueError):
                return default
        s = out.setdefault(stem, {'name': pr.get('name') or stem, 'scale': {},
                                  'limits': (num('negativelimit', -1.5), num('positivelimit', 1.5))})
        age = _int(pr.get('age'))
        for a, bit in AGE_FLAG.items():
            if age & bit:
                s['scale'][a] = (num('positivescale', 1.0), num('negativescale', 1.0))
    return out


def for_engine(raw, rule):
    """The engine's rig (genetics.child_faces / reference.blend_parent_faces) from build_rig's contents, with
    one exe build's mask weight rule ('divide' or 'reciprocal')."""
    conv = WEIGHT_RULES[rule]
    rig = {'ages': [5, 0, 1, 2, 3, 4], 'genders': [0, 1], 'variants': [0], 'parts': {}, 'masks': {},
           'base': {'mesh': {}}, 'uv': {}, 'corners': {}, 'vertexBase': {}, 'vertexUv': {}, 'weightRule': rule,
           'regionTable': list(REGION_TABLE), 'cheekbonesRegion': 'eyes', 'separator': ',', 'constraintAxis': 2,
           'enforceLimits': True, 'layout': 'corners', 'rules': raw['rules'], 'limits': raw['limits']}
    table = {a: conv(a) for a in range(256)}
    for key, st in raw['stages'].items():
        idx, vb, vu = st['corners'], st['v'], st['uv']
        rig['parts'][key.rsplit('|', 1)[0]] = ['0']
        rig['vertexBase'][key] = vb
        rig['vertexUv'][key] = vu
        rig['corners'][key] = idx
        rig['base']['mesh'][key] = [[list(vb[i]) for i in idx]]
        rig['uv'][key] = [vu[i] for i in idx]
        rig['masks'][key] = {n: [table[a[i]] for i in idx] for n, a in st['alpha'].items()}
    return rig
