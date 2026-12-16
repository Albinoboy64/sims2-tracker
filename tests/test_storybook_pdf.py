"""storybook_pdf: the family story book's PDF (brief 10). Every picture is made here; nothing is read from the PC.
"""
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib

import helpers  # noqa: F401 - puts the repo on the path

import safefile
import storybook_pdf as sp


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def png(w, h, color, rows, depth=8, extra=b"", lace=0):
    """A PNG from its rows of packed bytes (filter 0), or from ready-filtered data if `rows` is bytes."""
    data = rows if isinstance(rows, bytes) else b"".join(b"\0" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, color, 0, 0, lace)) + extra
            + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b""))


def jpeg(w, h, components=3, extra=b""):
    """A flat grey baseline JPEG: the smallest real one, so a viewer can decode it."""
    def seg(marker, body):
        return bytes([0xFF, marker]) + struct.pack(">H", len(body) + 2) + body
    one_code = bytes([1] + [0] * 15 + [0])                        # one symbol (0) with a 1-bit code
    frame = struct.pack(">BHHB", 8, h, w, components) + b"".join(bytes([i + 1, 0x11, 0]) for i in range(components))
    scan = bytes([components]) + b"".join(bytes([i + 1, 0]) for i in range(components)) + b"\x00\x3f\x00"
    bits = 2 * components * ((w + 7) // 8) * ((h + 7) // 8)       # "no change" and "end of block" for each block
    data = bytearray(bits // 8)
    if bits % 8:
        data.append((1 << (8 - bits % 8)) - 1)
    return (b"\xff\xd8" + extra + seg(0xDB, b"\x00" + b"\x01" * 64) + seg(0xC0, frame)
            + seg(0xC4, b"\x00" + one_code) + seg(0xC4, b"\x10" + one_code) + seg(0xDA, scan) + bytes(data)
            + b"\xff\xd9")


def exif(turn):
    tiff = b"MM\x00\x2a" + struct.pack(">IH", 8, 1) + struct.pack(">HHIHH", 0x0112, 3, 1, turn, 0) + b"\0\0\0\0"
    body = b"Exif\0\0" + tiff
    return b"\xff\xe1" + struct.pack(">H", len(body) + 2) + body


def objects(pdf):
    """Checks the file's structure and returns {number: body}."""
    assert pdf.startswith(b"%PDF-1.4\n") and pdf.endswith(b"%%EOF\n")
    start = int(re.search(rb"startxref\n(\d+)\n%%EOF\n$", pdf).group(1))
    assert pdf[start:start + 5] == b"xref\n", "startxref points at the table"
    head = re.match(rb"xref\n0 (\d+)\n", pdf[start:])
    count = int(head.group(1))
    table = pdf[start + head.end():]
    assert table.startswith(b"0000000000 65535 f \n")
    found = {}
    for n in range(1, count):
        entry = table[20 * n:20 * n + 20]
        assert re.fullmatch(rb"\d{10} 00000 n \n", entry), entry
        at = int(entry[:10])
        opening = b"%d 0 obj\n" % n
        assert pdf[at:at + len(opening)] == opening, f"object {n} is where the table says"
        body = pdf[at + len(opening):pdf.index(b"\nendobj\n", at)]
        found[n] = body
        if b"stream\n" in body:
            length = int(re.search(rb"/Length (\d+)", body).group(1))
            data = body[body.index(b"stream\n") + 7:]
            assert data[length:] == b"\nendstream", f"object {n}'s length"
    assert int(re.search(rb"/Size (\d+)", pdf[start:]).group(1)) == count
    assert pdf.count(b"\nendobj\n") == count - 1, "as many objects as the table lists"
    return found


def stream_of(body):
    data = body[body.index(b"stream\n") + 7:-len(b"\nendstream")]
    return zlib.decompress(data) if b"/FlateDecode" in body.split(b"stream\n")[0] else data


def sheets(pdf):
    """The drawing commands of each sheet, in order."""
    objs = objects(pdf)
    tree = next(b for b in objs.values() if b.startswith(b"<< /Type /Pages"))
    kids = [int(k) for k in re.findall(rb"(\d+) 0 R", tree.split(b"/Kids")[1])]
    assert int(re.search(rb"/Count (\d+)", tree).group(1)) == len(kids)
    return [stream_of(objs[int(re.search(rb"/Contents (\d+) 0 R", objs[k]).group(1))]) for k in kids]


def words(commands):
    return [m.replace(b"\\(", b"(").replace(b"\\)", b")").replace(b"\\\\", b"\\").decode("cp1252")
            for m in re.findall(rb"\(((?:\\.|[^\\()])*)\) Tj", commands)]


class StorybookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "book.pdf")

    def put(self, name, data):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def make(self, book):
        notes = sp.make(book, self.out)
        with open(self.out, "rb") as f:
            return f.read(), notes

    def test_text_only(self):
        pdf, notes = self.make({"title": "The Goth family", "subtitle": "Pleasantview",
                                "pages": [{"heading": "A new house", "paragraphs": ["Bella (at last) moved in."]}]})
        self.assertEqual(notes, [])
        title, page = sheets(pdf)
        self.assertEqual(words(title), ["The Goth family", "Pleasantview"])
        self.assertEqual(words(page), ["A new house", "Bella (at last) moved in.", "2"])

    def test_an_empty_book_still_makes_a_sheet(self):
        pdf, _ = self.make({})
        self.assertEqual([words(s) for s in sheets(pdf)], [["Family story"]])

    def test_a_very_long_paragraph_runs_over_sheets(self):
        said = " ".join(f"word{i}" for i in range(3000))
        pdf, _ = self.make({"title": "T", "pages": [{"heading": "Long", "paragraphs": [said]}]})
        pages = sheets(pdf)[1:]
        self.assertGreater(len(pages), 2)
        lines = [line for s in pages for line in words(s)[:-1]]
        self.assertEqual(" ".join(lines[1:]), said, "every word, once, in order")
        for s in pages:
            for x, y, line in re.findall(rb"Tf ([\d.]+) ([\d.]+) Td \(([^)]*)\)", s):
                self.assertGreaterEqual(float(y), 40)
                self.assertLessEqual(float(x) + sp.width(line, sp.ROMAN, 11.5), sp.PAGE_W - sp.SIDE + 0.1)

    def test_wrapping(self):
        room = 100
        for line in sp.wrap("a " * 80 + "x" * 200 + "\n\nnext", sp.ROMAN, 12, room):
            self.assertLessEqual(sp.width(line, sp.ROMAN, 12), room + 0.01)
        self.assertEqual(sp.wrap("one\n\ntwo", sp.ROMAN, 12, room), [b"one", b"", b"two"])
        self.assertEqual(sp.width(b"A a", sp.ROMAN, 1000), 722 + 250 + 444)

    def test_accents_quotes_and_dashes(self):
        said = "Zoë said “no” – René’s café, £2"
        pdf, _ = self.make({"title": said, "pages": []})
        self.assertEqual(words(sheets(pdf)[0]), [said])
        self.assertEqual(sp.encode("ő \U0001F3E0 中 a­b c\td"), b"o ? ? ab c d")
        self.assertEqual(sp.encode("é"), b"\xe9")

    def test_jpeg_goes_in_as_it_is(self):
        data = jpeg(320, 200)
        pdf, notes = self.make({"pages": [{"pictures": [{"path": self.put("a.jpg", data), "caption": "Home"}]}]})
        self.assertEqual(notes, [])
        [image] = [b for b in objects(pdf).values() if b"/Subtype /Image" in b]
        self.assertIn(b"/DCTDecode", image)
        self.assertIn(b"/Width 320 /Height 200 /ColorSpace /DeviceRGB", image)
        self.assertEqual(stream_of(image), data)
        self.assertIn("Home", words(sheets(pdf)[1]))

    def placed(self, pdf):
        """[(a, b, c, d, e, f)] of each picture drawn."""
        return [tuple(float(v) for v in m.split()) for s in sheets(pdf)
                for m in re.findall(rb"q ((?:-?[\d.]+ ){6})cm /Im\d+ Do Q", s)]

    def test_pictures_fit_and_are_never_stretched(self):
        for w, h in ((4000, 500), (500, 4000), (60, 40), (2000, 2000)):
            pdf, _ = self.make({"pages": [{"pictures": [{"path": self.put("p.jpg", jpeg(w, h))}]}]})
            [(a, b, c, d, e, f)] = self.placed(pdf)
            self.assertAlmostEqual(a / d, w / h, delta=0.01 * w / h)
            self.assertTrue(0 < a <= sp.TEXT_W + 0.01 and 0 < d <= sp.PAGE_H - sp.TOP - sp.BOTTOM)
            self.assertLessEqual(a, w + 0.01, "a small picture isn't blown up")
            self.assertGreaterEqual(f, sp.BOTTOM - 0.01)

    def test_a_camera_that_was_held_sideways(self):
        pdf, _ = self.make({"pages": [{"pictures": [{"path": self.put("s.jpg", jpeg(400, 300, extra=exif(6)))}]}]})
        [(a, b, c, d, e, f)] = self.placed(pdf)
        self.assertEqual((a, d), (0, 0))
        self.assertAlmostEqual(c / -b, 300 / 400, delta=0.01)       # shown 3 wide by 4 high

    def image_pixels(self, data):
        picture = sp.read_png(data)
        raw = zlib.decompress(picture.data)
        if "Predictor" in picture.extra:
            n = 3 if picture.space == "DeviceRGB" else 1
            raw = b"".join(sp._unfilter(raw, picture.height, picture.width * n, n))
        return picture.space, raw

    def test_png_kinds(self):
        self.assertEqual(self.image_pixels(png(2, 1, 2, [b"\x01\x02\x03\x04\x05\x06"])),
                         ("DeviceRGB", b"\x01\x02\x03\x04\x05\x06"))
        self.assertEqual(self.image_pixels(png(2, 1, 0, [b"\x00\xff"])), ("DeviceGray", b"\x00\xff"))
        # see-through parts are flattened onto white
        self.assertEqual(self.image_pixels(png(3, 1, 6, [b"\x00\x00\x00\x00" b"\x00\x00\x00\xff" b"\x00\x00\x00\x80"])),
                         ("DeviceRGB", b"\xff\xff\xff" b"\x00\x00\x00" b"\x7f\x7f\x7f"))
        self.assertEqual(self.image_pixels(png(2, 1, 4, [b"\x10\xff\x10\x00"])), ("DeviceGray", b"\x10\xff"))
        palette = chunk(b"PLTE", b"\xff\x00\x00\x00\xff\x00") + chunk(b"tRNS", b"\xff\x00")
        # colour 1 (green, see-through: white) then colour 0 (red)
        self.assertEqual(self.image_pixels(png(2, 1, 3, [b"\x10"], depth=4, extra=palette))[1],
                         b"\xff\xff\xff" b"\xff\x00\x00")
        self.assertEqual(self.image_pixels(png(4, 1, 0, [b"\x50"], depth=1))[1], b"\x00\xff\x00\xff")
        self.assertEqual(self.image_pixels(png(1, 1, 2, [b"\xab\x00\xcd\x00\xef\x00"], depth=16))[1], b"\xab\xcd\xef")
        keyed = chunk(b"tRNS", struct.pack(">HHH", 1, 2, 3))
        self.assertEqual(self.image_pixels(png(2, 1, 2, [b"\x01\x02\x03\x09\x09\x09"], extra=keyed))[1],
                         b"\xff\xff\xff\x09\x09\x09")

    def test_every_png_row_filter(self):
        rng = random.Random(1)
        w, h, bpp = 13, 25, 4
        rows = [bytes(rng.randrange(256) for _ in range(w * bpp)) for _ in range(h)]
        filtered, prior = bytearray(), bytes(w * bpp)
        for y, row in enumerate(rows):
            kind = y % 5
            filtered.append(kind)
            for i, v in enumerate(row):
                a = row[i - bpp] if i >= bpp else 0
                b, c = prior[i], prior[i - bpp] if i >= bpp else 0
                p = a + b - c
                paeth = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
                filtered.append((v - [0, a, b, (a + b) // 2, paeth][kind]) & 255)
            prior = row
        self.assertEqual(sp._unfilter(bytes(filtered), h, w * bpp, bpp), rows)

    def test_interlaced_png(self):
        w, h = 9, 11
        pixel = lambda x, y: bytes([x * 20, y * 20, (x + y) * 10])
        data = bytearray()
        for x0, y0, dx, dy in sp.ADAM7:
            for y in range(y0, h, dy):
                row = b"".join(pixel(x, y) for x in range(x0, w, dx))
                if row:
                    data += b"\0" + row
        self.assertEqual(self.image_pixels(png(w, h, 2, bytes(data), lace=1))[1],
                         b"".join(pixel(x, y) for y in range(h) for x in range(w)))

    def test_pictures_given_as_bytes_rows_and_dated_lists(self):
        """(Phase 7) The tracker's own pictures go in as bytes; a Sim's life stages side by side; milestones as a
        dated list with the label in its own column."""
        faces = [{"data": jpeg(80, 100), "name": f"face {i}", "caption": st}
                 for i, st in enumerate(["Baby", "Toddler", "Child", "Teen", "Adult", "Elder", "Young Adult"])]
        faces.append({"data": b"not a picture", "name": "Bella as a ghost", "caption": "Ghost"})
        long = "Reached the top of the Science career and was given a big rise " * 3
        pdf, notes = self.make({"title": "The Goths", "pages": [{
            "heading": "Bella", "paragraphs": ["Adult"], "row": faces,
            "lists": [{"heading": "Family", "items": [["Brothers, sisters and half-brothers", "Cassandra"]]},
                      {"heading": "Milestones", "items": [["Day 3", "Grew up into a teen"], ["Day 40", long]]},
                      {"heading": "Memories", "items": [["", "First kiss with Mortimer"]]},
                      {"heading": "Empty", "items": []}],
            "pictures": [{"data": png(4, 4, 2, [bytes(12)] * 4), "name": "album 1", "caption": "On the beach"}]}]})
        self.assertEqual(notes, [("Bella as a ghost", "it isn't a JPEG or PNG picture")], "a bytes picture is named in the notes")
        page = sheets(pdf)[1]
        said = words(page)
        for t in ("Bella", "Adult", "Baby", "Elder", "Milestones", "Day 3", "Grew up into a teen", "Day 40", "On the beach"):
            self.assertIn(t, said)
        self.assertNotIn("Empty", said, "a list with nothing in it has no heading")
        self.assertNotIn("Ghost", said, "a row's unreadable picture is left out, caption and all")
        drawn = [p for p in self.placed(pdf)]
        self.assertEqual(len(drawn), 8, "seven faces and the album picture")
        per = int((sp.TEXT_W + sp.ROW_GAP) // (sp.ROW_CELL + sp.ROW_GAP))
        faces_at = drawn[:7]
        self.assertEqual(len({round(f) for *_, f in faces_at}), 2, f"{per} to a line, the rest on the next")
        for a, b, c, d, e, f in faces_at:
            self.assertLessEqual(max(a, d), sp.ROW_CELL + 0.01)
            self.assertAlmostEqual(a / d, 0.8, delta=0.01)
            self.assertLessEqual(e + a, sp.PAGE_W - sp.SIDE + 0.1)
        text_x = {float(x) for x, _, line in re.findall(rb"Tf ([\d.]+) ([\d.]+) Td \(([^)]*)\)", page) if line.startswith(b"Reached")}
        self.assertEqual(text_x, {sp.SIDE + sp.LABEL_W}, "the text sits in its own column")
        label = [t for t in said[said.index("Family") + 1:said.index("Milestones")] if t != "Cassandra"]
        self.assertEqual(" ".join(label), "Brothers, sisters and half-brothers", "a long label wraps in its column, not cut off")
        self.assertTrue(all(sp.width(sp.encode(t), sp.BOLD, 10) <= sp.LABEL_W - 6 for t in label))
        mem_x = {float(x) for x, _, line in re.findall(rb"Tf ([\d.]+) ([\d.]+) Td \(([^)]*)\)", page) if line.startswith(b"First kiss")}
        self.assertEqual(mem_x, {sp.SIDE}, "a list with no labels uses the whole width")
        self.assertEqual(sum(t.startswith("Reached") for t in said), 1, "a long milestone wraps")
        self.assertEqual(sp.make_bytes({"title": "The Goths", "pages": [{"paragraphs": ["x"]}]})[0],
                         sp.make_bytes({"title": "The Goths", "pages": [{"paragraphs": ["x"]}]})[0])

    def test_missing_and_damaged_pictures_get_a_note(self):
        good_png, good_jpg = png(4, 4, 2, [bytes(12)] * 4), jpeg(16, 16)
        flipped = bytearray(good_png)
        flipped[-20] ^= 0xFF
        bad = [os.path.join(self.tmp, "gone.png"), self.put("cut.png", good_png[:40]), self.put("cut.jpg", good_jpg[:60]),
               self.put("flip.png", bytes(flipped)), self.put("text.jpg", b"not a picture"), self.put("empty.png", b""),
               self.put("huge.png", png(100_000, 100_000, 2, b"")), self.put("bomb.png", png(2, 2, 2, bytes(10_000_000))),
               self.tmp, None]
        pdf, notes = self.make({"pages": [{"pictures": [{"path": p, "caption": "kept"} for p in bad]}]})
        self.assertEqual(len(notes), len(bad))
        said = [t for s in sheets(pdf) for t in words(s)]
        self.assertEqual(said.count("kept"), len(bad))
        self.assertGreaterEqual(sum("A picture is missing here" in t for t in said), len(bad))

    def test_random_damage_never_crashes(self):
        rng = random.Random(20261213)
        palette = chunk(b"PLTE", bytes(range(48)))
        good = [png(7, 5, 6, [bytes(28)] * 5), png(9, 4, 3, [bytes(5)] * 4, depth=4, extra=palette), jpeg(40, 24, extra=exif(3))]
        for case in range(900):
            d = bytearray(rng.choice(good))
            for _ in range(rng.randint(1, 8)):
                if rng.random() < 0.3:
                    del d[rng.randrange(len(d)):]
                    break
                d[rng.randrange(len(d))] = rng.randrange(256)
            if d[:2] != b"\xff\xd8" and rng.random() < 0.7:          # put the checksums right, to get further in
                o = 8
                while o + 12 <= len(d):
                    n = struct.unpack_from(">I", d, o)[0]
                    if o + 12 + n > len(d):
                        break
                    struct.pack_into(">I", d, o + 8 + n, zlib.crc32(bytes(d[o + 4:o + 8 + n])))
                    o += 12 + n
            try:
                sp.read_picture(self.put("fuzz.bin", bytes(d)))
            except sp.BadPicture:
                pass

    def test_the_same_book_gives_the_same_bytes_and_leaves_no_temporary_file(self):
        book = {"title": "T", "pages": [{"pictures": [{"path": self.put("a.jpg", jpeg(30, 30))}] * 3}]}
        first, _ = self.make(book)
        again, _ = self.make(book)
        self.assertEqual(first, again)
        self.assertEqual(len([b for b in objects(first).values() if b"/Subtype /Image" in b]), 1, "stored once")
        self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith(safefile.TEMP)])

    def test_a_failed_save_leaves_the_old_file(self):
        self.put("book.pdf", b"the old book")
        real = os.replace

        def refuse(a, b):
            raise OSError("in use")
        os.replace = refuse
        try:
            with self.assertRaises(OSError):
                sp.make({"title": "T"}, self.out)
        finally:
            os.replace = real
        with open(self.out, "rb") as f:
            self.assertEqual(f.read(), b"the old book")
        self.assertEqual(os.listdir(self.tmp), ["book.pdf"])

    def test_windows_own_pdf_reader_renders_it(self):
        """A second opinion on the file: Windows' PDF reader draws every sheet (no window is opened)."""
        self.make({"title": "Zo\u00eb", "pages": [{"heading": "H", "paragraphs": ["Text."],
                   "row": [{"data": jpeg(40, 50), "caption": "Child"}],
                   "lists": [{"heading": "Milestones", "items": [["Day 1", "Born"]]}],
                   "pictures": [{"path": self.put("a.jpg", jpeg(64, 48))},
                                {"path": self.put("b.png", png(3, 3, 2, [bytes(9)] * 3))}]}]})
        try:
            done = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", RENDER], text=True,
                                  capture_output=True, timeout=60, env=dict(os.environ, S2T_PDF=self.out),
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired):
            self.skipTest("Windows PowerShell isn't available")
        if "NOREADER" in done.stdout or not done.stdout.strip():
            self.skipTest("Windows' PDF reader isn't available")
        self.assertEqual(done.stdout.split(), ["2", "drawn", "drawn"], done.stderr)


RENDER = r"""
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
  $m = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
  $asTask = ($m | ? { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
  $asAction = ($m | ? { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
} catch { "NOREADER"; exit }
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait() | Out-Null; $t.Result }
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:S2T_PDF)) ([Windows.Storage.StorageFile])
$doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$doc.PageCount
for ($i = 0; $i -lt $doc.PageCount; $i++) {
  $page = $doc.GetPage($i)
  $mem = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]::new()
  $asAction.Invoke($null, @($page.RenderToStreamAsync($mem))).Wait() | Out-Null
  if ($mem.Size -gt 0) { "drawn" }
  $mem.Dispose(); $page.Dispose()
}
"""


if __name__ == "__main__":
    unittest.main()
