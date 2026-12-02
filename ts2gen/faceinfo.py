"""Reader for the game's face rules: resource 0x46414345 in Catalog/Skins/FaceInfo.package.

Layout: u32 version; u32 n rules, each four length-prefixed strings (region A, region B, the mask that moves
A up, the mask that moves it down); u32 n limits, each u32 age, u32 gender, two strings (A, B) and two float32
(the smallest and largest allowed height gap between A's and B's centres)."""
import struct


def parse(d):
    """{'version', 'rules': [{a, b, c, d}], 'limits': [{age, gender, a, b, min, max}]}. Raises ValueError on
    anything truncated or with bytes left over (the install's files are trusted less than nothing)."""
    p = 0

    def u32():
        nonlocal p
        v = struct.unpack_from('<I', d, p)[0]
        p += 4
        return v

    def f32():
        nonlocal p
        v = struct.unpack_from('<f', d, p)[0]
        p += 4
        return v

    def s():
        nonlocal p
        n = u32()
        if n > 256 or p + n > len(d):
            raise ValueError('bad string length %d' % n)
        v = d[p:p + n].decode('latin1')
        p += n
        return v

    try:
        version = u32()
        n = u32()
        if n > 1000:
            raise ValueError('too many rules: %d' % n)
        rules = [dict(a=s(), b=s(), c=s(), d=s()) for _ in range(n)]
        n = u32()
        if n > 10000:
            raise ValueError('too many limits: %d' % n)
        limits = []
        for _ in range(n):
            age, gender = u32(), u32()
            a, b = s(), s()
            lo, hi = f32(), f32()
            limits.append(dict(age=age, gender=gender, a=a, b=b, min=lo, max=hi))
    except struct.error as e:
        raise ValueError('truncated face rules: %s' % e) from None
    if p != len(d):
        raise ValueError('face rules: %d bytes left over' % (len(d) - p))
    return dict(version=version, rules=rules, limits=limits)
