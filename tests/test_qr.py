"""v6.53: QR codes for the phone view's link, made in the tracker (the link holds the private key)."""
import unittest

import helpers  # noqa: F401 - puts the app's folder on the path

import qr


def read_back(rows):
    """Decode a QR code made by qr.make: the format information (both copies, checked against the standard's
    error-correcting code), the mask undone, every block's error correction checked, then the text."""
    n = len(rows)
    version = (n - 17) // 4
    bit = lambda x, y: 1 if rows[y][x] else 0
    first = [bit(8, i) for i in range(6)] + [bit(8, 7), bit(8, 8), bit(7, 8)] + [bit(14 - i, 8) for i in range(9, 15)]
    second = [bit(n - 1 - i, 8) for i in range(8)] + [bit(8, n - 15 + i) for i in range(8, 15)]
    assert first == second, "the two copies of the format information differ"
    fmt = sum(b << i for i, b in enumerate(first))
    mask = next(m for m in range(8) if qr._format_bits(m) == fmt)   # valid codewords only (BCH)
    assert (fmt ^ 0x5412) >> 13 == qr._LEVEL_M, "not level M"
    assert rows[n - 8][8], "the dark module is missing"
    sym = qr._Symbol(version)
    sym.function_patterns(version)
    for y in range(n):   # every function pattern is where the standard puts it
        for x in range(n):
            if sym.fixed[y][x] and not (x == 8 or y == 8):
                assert rows[y][x] == sym.dark[y][x], f"function pattern wrong at {x},{y}"
    bits = [int(rows[y][x] != qr._MASKS[mask](x, y)) for x, y in sym.cells()]
    total, ec, blocks = qr._VERSIONS[version]
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, total * 8, 8)]
    data_len = total - ec * blocks
    short, longer = data_len // blocks, data_len % blocks
    lens = [short + (1 if b >= blocks - longer else 0) for b in range(blocks)]
    parts, k = [[] for _ in range(blocks)], 0
    for i in range(short + 1):
        for b in range(blocks):
            if i < lens[b]:
                parts[b].append(words[k]); k += 1
    eccs = [[] for _ in range(blocks)]
    for i in range(ec):
        for b in range(blocks):
            eccs[b].append(words[k]); k += 1
    for p, e in zip(parts, eccs):
        assert qr.rs_ecc(p, ec) == e, "error correction doesn't match"
    data = [w for p in parts for w in p]
    stream = "".join(f"{w:08b}" for w in data)
    assert stream[:4] == "0100", "not byte mode"
    length = int(stream[4:12], 2)
    return bytes(int(stream[12 + 8 * i:20 + 8 * i], 2) for i in range(length)).decode("utf-8")


class QRTests(unittest.TestCase):
    def test_error_correction_matches_the_standards_example(self):
        # "HELLO WORLD" at version 1-M (as worked through in the QR standard's tutorials)
        data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr.rs_ecc(data, 10), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])

    def test_format_information_matches_the_standard(self):
        # the standard's table of format information for level M, masks 0 to 7
        table = ["101010000010010", "101000100100101", "101111001111100", "101101101001011",
                 "100010111111001", "100000011001110", "100111110010111", "100101010100000"]
        self.assertEqual([f"{qr._format_bits(m):015b}" for m in range(8)], table)

    def test_links_of_every_length_read_back(self):
        for text in ("http://192.168.1.23:8780/abcdefghjkmn/", "http://10.0.0.5:8781/k7w8dpgp42ty/", "x", "a" * 14, "b" * 26,
                     "c" * 42, "d" * 62, "e" * 84, "f" * 106, "http://MY-PC:8780/abcdefghjkmn/"):
            rows = qr.make(text)
            self.assertEqual(read_back(rows), text)
            self.assertEqual(len(rows) % 4, 1)

    def test_too_long_is_refused(self):
        with self.assertRaises(ValueError):
            qr.make("x" * 107)

    def test_svg_has_a_quiet_zone(self):
        s = qr.svg("http://192.168.1.23:8780/abcdefghjkmn/")
        self.assertTrue(s.startswith("<svg") and 'viewBox="0 0 37 37"' in s)   # 29 modules + 4 on each side


if __name__ == "__main__":
    unittest.main()
