"""How Sims died, read from their urns on the lots (17 Dec sitting, research r62): the urn's attribute 1 names the Sim
(their neighbour id) and attribute 7 the cause; leftovers and other things are ignored, and a file that doesn't read
gives nothing rather than an error."""
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import graves  # noqa: E402
from helpers import package  # noqa: E402

MODERATE, CHAIR = 0x2ED43D0D, 0x12345678


def objt(entries):
    head = bytearray(76)
    head[64:68] = b"tjbo"
    body = b""
    for guid, idx, name in entries:
        e = bytearray(28)
        struct.pack_into("<I", e, 0, guid)
        struct.pack_into("<H", e, 24, idx)
        body += bytes(e) + bytes([len(name)]) + name + bytes(8)
    return bytes(head) + body + bytes(4)


def objm(pairs, version=173):
    head = bytearray(76)
    struct.pack_into("<I", head, 68, version)
    return bytes(head) + struct.pack("<I", len(pairs)) + b"".join(struct.pack("<II", *p) for p in pairs) \
        + struct.pack("<I", 0) + struct.pack("<I", len(pairs))


def state(attrs, version=173):
    return bytes(104 + (4 if version > 214 else 0)) + struct.pack("<h", len(attrs)) + struct.pack("<%dh" % len(attrs), *attrs) \
        + bytes(40)


def urn(nid, cause):
    return [0, nid, 0, 0, 0, 0, 0, cause, 0, 0]


class Graves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.hood = os.path.join(self.tmp, "N001")
        graves._cache.clear()

    def lot(self, n, things, version=173, leftovers=()):
        """things: [(object id, guid, attrs)]; leftovers: [(object id, attrs)] state records with no object."""
        defs = sorted({g for _, g, _ in things})
        res = [(graves.T_OBJT, 0xFFFFFFFF, 0, objt([(g, i, b"Urn/Tombstone" if g != CHAIR else b"Chair") for i, g in enumerate(defs)]), False),
               (graves.T_OBJM, 0xFFFFFFFF, 1, objm([(oid, defs.index(g)) for oid, g, _ in things], version), False)]
        res += [(graves.T_XOBJ, 0xFFFFFFFF, oid, state(a, version), True) for oid, _, a in things]
        res += [(graves.T_XOBJ, 0xFFFFFFFF, oid, state(a, version), False) for oid, a in leftovers]
        return package(os.path.join(self.hood, "Lots", "N001_Lot%d.package" % n), res)

    def test_the_cause_on_each_urn(self):
        self.lot(1, [(5, MODERATE, urn(41, 4)), (6, MODERATE, urn(44, 3)), (7, CHAIR, urn(50, 5))])
        self.lot(2, [(3, 0xF14A5922, urn(60, 0))], version=216)   # a pet's urn, a lot past version 214
        self.assertEqual(graves.causes(self.hood), {41: 4, 44: 3, 60: 0})
        self.assertEqual((graves.CAUSES[4], graves.CAUSES[3]), ("of old age", "in a fire"))

    def test_leftovers_and_odd_files_give_nothing(self):
        self.lot(1, [(5, CHAIR, [0] * 10)], leftovers=[(9, urn(41, 4))])   # an urn's state with no urn behind it
        self.lot(2, [(5, MODERATE, urn(42, 99)), (6, MODERATE, urn(-1, 4)), (7, MODERATE, [0, 43])])  # unknown, bad, short
        bad = os.path.join(self.hood, "Lots", "N001_Lot3.package")
        with open(bad, "wb") as f:
            f.write(b"DBPF" + bytes(40))
        self.assertEqual(graves.causes(self.hood), {})
        self.assertEqual(graves.causes(os.path.join(self.tmp, "nowhere")), {})

    def test_read_again_only_when_a_lot_changes(self):
        p = self.lot(1, [(5, MODERATE, urn(41, 4))])
        self.assertEqual(graves.causes(self.hood), {41: 4})
        from unittest import mock
        with mock.patch.object(graves.dbpf, "Package", side_effect=AssertionError("read again")):
            self.assertEqual(graves.causes(self.hood), {41: 4})
        st = os.stat(p)
        self.lot(1, [(5, MODERATE, urn(41, 2)), (6, MODERATE, urn(47, 4))])
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
        self.assertEqual(graves.causes(self.hood), {41: 2, 47: 4})


if __name__ == "__main__":
    unittest.main()
