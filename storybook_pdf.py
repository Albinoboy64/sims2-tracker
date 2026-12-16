"""A small PDF writer for the family story book (brief 10). No third-party modules.

    make(book, out_path) -> notes

`book` is a plain dict:

    {"title": "The Goth family", "subtitle": "Pleasantview",              # subtitle optional
     "pages": [{"heading": "1. A new house",                             # each page of the book starts a new sheet
                "paragraphs": ["Bella moved in.", "..."],
                "row": [{"data": b"...", "name": "Bella as a child", "caption": "Child"}],   # small pictures side by side
                "lists": [{"heading": "Milestones", "items": [["Day 3", "Grew up into a teen"]]}],
                "pictures": [{"path": "C:/.../house.png", "caption": "The house"}]}]}

A picture is a file ("path") or its bytes ("data", with "name" for the note if it can't be read).
A4 sheets: a title sheet, then each page's heading, paragraphs, row, lists and pictures, in that order, running on to
more sheets as needed.
Text is set in the built-in Times fonts with the WinAnsi character set; a character it hasn't got is replaced.
JPEG pictures go in as they are (turned the right way up if the camera noted it); PNG pictures are stored
compressed, see-through parts flattened onto white. A picture that can't be read is left out, with a line on the
page saying so, and listed in the returned notes. The file is written under a temporary name and renamed into place.
The same book and pictures give the same bytes."""
import itertools
import os
import struct
import threading
import unicodedata
import zlib

import safefile

PAGE_W, PAGE_H = 595.28, 841.89          # A4 in points
SIDE, TOP, BOTTOM = 68.0, 68.0, 72.0
TEXT_W = PAGE_W - 2 * SIDE
MAX_PIXELS = 40_000_000                  # a bigger picture is left out
MAX_FILE = 60 * 1024 * 1024              # bytes of one picture file
MIN_PICTURE_H = 180.0                    # less room than this left on a sheet: the picture starts the next one
ROW_CELL, ROW_GAP = 84.0, 10.0           # a row's small pictures: each in a square this size, this far apart
LABEL_W = 92.0                           # a dated list's label column

ROMAN, BOLD, ITALIC = "F1", "F2", "F3"
FONT_NAMES = {ROMAN: "Times-Roman", BOLD: "Times-Bold", ITALIC: "Times-Italic"}

# Advance widths (thousandths of the size) of codes 32 to 255 in WinAnsi, the standard Times metrics.
_ROMAN = (
    250, 333, 408, 500, 500, 833, 778, 180, 333, 333, 500, 564, 250, 333, 250, 278,
    500, 500, 500, 500, 500, 500, 500, 500, 500, 500, 278, 278, 564, 564, 564, 444,
    921, 722, 667, 667, 722, 611, 556, 722, 722, 333, 389, 722, 611, 889, 722, 722,
    556, 722, 667, 556, 611, 722, 722, 944, 722, 722, 611, 333, 278, 333, 469, 500,
    333, 444, 500, 444, 500, 444, 333, 500, 500, 278, 278, 500, 278, 778, 500, 500,
    500, 500, 333, 389, 278, 500, 500, 722, 500, 500, 444, 480, 200, 480, 541, 0,
    500, 0, 333, 500, 444, 1000, 500, 500, 333, 1000, 556, 333, 889, 0, 611, 0,
    0, 333, 333, 444, 444, 350, 500, 1000, 333, 980, 389, 333, 722, 0, 444, 722,
    250, 333, 500, 500, 500, 500, 200, 500, 333, 760, 276, 500, 564, 333, 760, 500,
    400, 549, 300, 300, 333, 576, 453, 333, 333, 300, 310, 500, 750, 750, 750, 444,
    722, 722, 722, 722, 722, 722, 889, 667, 611, 611, 611, 611, 333, 333, 333, 333,
    722, 722, 722, 722, 722, 722, 722, 564, 722, 722, 722, 722, 722, 722, 556, 500,
    444, 444, 444, 444, 444, 444, 667, 444, 444, 444, 444, 444, 278, 278, 278, 278,
    500, 500, 500, 500, 500, 500, 500, 549, 500, 500, 500, 500, 500, 500, 500, 500)
_BOLD = (
    250, 333, 555, 500, 500, 1000, 833, 278, 333, 333, 500, 570, 250, 333, 250, 278,
    500, 500, 500, 500, 500, 500, 500, 500, 500, 500, 333, 333, 570, 570, 570, 500,
    930, 722, 667, 722, 722, 667, 611, 778, 778, 389, 500, 778, 667, 944, 722, 778,
    611, 778, 722, 556, 667, 722, 722, 1000, 722, 722, 667, 333, 278, 333, 581, 500,
    333, 500, 556, 444, 556, 444, 333, 500, 556, 278, 333, 556, 278, 833, 556, 500,
    556, 556, 444, 389, 333, 556, 500, 722, 500, 500, 444, 394, 220, 394, 520, 0,
    500, 0, 333, 500, 500, 1000, 500, 500, 333, 1000, 556, 333, 1000, 0, 667, 0,
    0, 333, 333, 500, 500, 350, 500, 1000, 333, 1000, 389, 333, 722, 0, 444, 722,
    250, 333, 500, 500, 500, 500, 220, 500, 333, 747, 300, 500, 570, 333, 747, 500,
    400, 549, 300, 300, 333, 576, 540, 333, 333, 300, 330, 500, 750, 750, 750, 500,
    722, 722, 722, 722, 722, 722, 1000, 722, 667, 667, 667, 667, 389, 389, 389, 389,
    722, 722, 778, 778, 778, 778, 778, 570, 778, 722, 722, 722, 722, 722, 611, 556,
    500, 500, 500, 500, 500, 500, 722, 444, 444, 444, 444, 444, 278, 278, 278, 278,
    500, 556, 500, 500, 500, 500, 500, 549, 500, 556, 556, 556, 556, 500, 556, 500)
_ITALIC = (
    250, 333, 420, 500, 500, 833, 778, 214, 333, 333, 500, 675, 250, 333, 250, 278,
    500, 500, 500, 500, 500, 500, 500, 500, 500, 500, 333, 333, 675, 675, 675, 500,
    920, 611, 611, 667, 722, 611, 611, 722, 722, 333, 444, 667, 556, 833, 667, 722,
    611, 722, 611, 500, 556, 722, 611, 833, 611, 556, 556, 389, 278, 389, 422, 500,
    333, 500, 500, 444, 500, 444, 278, 500, 500, 278, 278, 444, 278, 722, 500, 500,
    500, 500, 389, 389, 278, 500, 444, 667, 444, 444, 389, 400, 275, 400, 541, 0,
    500, 0, 333, 500, 556, 889, 500, 500, 333, 1000, 500, 333, 944, 0, 556, 0,
    0, 333, 333, 556, 556, 350, 500, 889, 333, 980, 389, 333, 667, 0, 389, 556,
    250, 389, 500, 500, 500, 500, 275, 500, 333, 760, 276, 500, 675, 333, 760, 500,
    400, 549, 300, 300, 333, 576, 523, 250, 333, 300, 310, 500, 750, 750, 750, 500,
    611, 611, 611, 611, 611, 611, 889, 667, 611, 611, 611, 611, 333, 333, 333, 333,
    722, 667, 722, 722, 722, 722, 722, 675, 722, 722, 722, 722, 722, 556, 611, 500,
    500, 500, 500, 500, 500, 500, 667, 444, 444, 444, 444, 444, 278, 278, 278, 278,
    500, 500, 500, 500, 500, 500, 500, 549, 500, 500, 500, 500, 500, 444, 500, 444)
WIDTHS = {ROMAN: _ROMAN, BOLD: _BOLD, ITALIC: _ITALIC}


class BadPicture(Exception):
    pass


# ---------------------------------------------------------------- text

def encode(text):
    """`text` as WinAnsi bytes. Accented letters the set lacks lose the accent; anything else becomes "?"."""
    out = bytearray()
    for ch in unicodedata.normalize("NFC", str(text)):
        if ch in "\n":
            out += b"\n"
            continue
        if unicodedata.category(ch) in ("Zs", "Cc", "Zl", "Zp"):
            out += b" " if ch != "\r" else b""
            continue
        if unicodedata.category(ch) == "Cf" or unicodedata.combining(ch) or 0xFE00 <= ord(ch) <= 0xFE0F:
            continue                     # joiners, soft hyphens and stray accents
        try:
            out += ch.encode("cp1252")
        except UnicodeEncodeError:
            plain = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
            try:
                out += plain.encode("cp1252") if plain else b"?"
            except UnicodeEncodeError:
                out += b"?"
    return bytes(out)


def width(data, font, size):
    table = WIDTHS[font]
    return sum(table[b - 32] for b in data if b >= 32) * size / 1000


def wrap(text, font, size, room):
    """The text as lines (WinAnsi bytes) no wider than `room`. A line break in the text stays; a word longer than a
    line is cut."""
    lines = []
    for para in encode(text).split(b"\n"):
        line, used = [], 0.0
        space = width(b" ", font, size)
        for word in para.split():
            w = width(word, font, size)
            if line and used + space + w > room:
                lines.append(b" ".join(line))
                line, used = [], 0.0
            if w > room:                 # cut a very long word into line-sized pieces
                piece, pw = bytearray(), 0.0
                for b in word:
                    cw = width(bytes([b]), font, size)
                    if piece and pw + cw > room:
                        lines.append(bytes(piece))
                        piece, pw = bytearray(), 0.0
                    piece.append(b)
                    pw += cw
                word, w = bytes(piece), pw
            used += (space if line else 0) + w
            line.append(word)
        lines.append(b" ".join(line))
    return lines


def _escape(data):
    return data.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


# ---------------------------------------------------------------- pictures

class Picture:
    def __init__(self, width, height, space, data, filt, extra="", turn=1):
        self.width, self.height, self.space, self.data = width, height, space, data
        self.filter, self.extra, self.turn = filt, extra, turn

    def shown_size(self):
        return (self.height, self.width) if self.turn >= 5 else (self.width, self.height)


def _check_size(w, h):
    if not (0 < w and 0 < h and w * h <= MAX_PIXELS):
        raise BadPicture("its size can't be used")


def _orientation(exif):
    """The camera's "which way up" tag (1 to 8) from an EXIF block, 1 if there's none."""
    try:
        end = {b"II": "<", b"MM": ">"}[exif[:2]]
        ifd = struct.unpack_from(end + "I", exif, 4)[0]
        for i in range(struct.unpack_from(end + "H", exif, ifd)[0]):
            tag, kind = struct.unpack_from(end + "HH", exif, ifd + 2 + 12 * i)
            if tag == 0x0112 and kind == 3:
                v = struct.unpack_from(end + "H", exif, ifd + 10 + 12 * i)[0]
                return v if 1 <= v <= 8 else 1
    except (KeyError, struct.error):
        pass
    return 1


def read_jpeg(d):
    o, size, turn, adobe = 2, None, 1, False
    while True:
        if o + 4 > len(d) or d[o] != 0xFF:
            raise BadPicture("it's cut short or damaged")
        marker = d[o + 1]
        if marker == 0xFF:               # padding
            o += 1
            continue
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            o += 2
            continue
        length = struct.unpack_from(">H", d, o + 2)[0]
        body = d[o + 4:o + 2 + length]
        if length < 2 or o + 2 + length > len(d):
            raise BadPicture("it's cut short or damaged")
        if marker in (0xC0, 0xC1, 0xC2):
            if len(body) < 6 or body[0] != 8:
                raise BadPicture("it's a kind of JPEG a PDF can't hold")
            h, w, n = struct.unpack_from(">HHB", body, 1)
            size = (w, h, n)
        elif 0xC3 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            raise BadPicture("it's a kind of JPEG a PDF can't hold")
        elif marker == 0xE1 and body[:6] == b"Exif\0\0":
            turn = _orientation(body[6:])
        elif marker == 0xEE and body[:5] == b"Adobe":
            adobe = True
        elif marker == 0xDA:
            break
        o += 2 + length
    if size is None or d.find(b"\xff\xd9", o) < 0:
        raise BadPicture("it's cut short or damaged")
    w, h, n = size
    _check_size(w, h)
    spaces = {1: "DeviceGray", 3: "DeviceRGB", 4: "DeviceCMYK"}
    if n not in spaces:
        raise BadPicture("it's a kind of JPEG a PDF can't hold")
    extra = " /Decode [1 0 1 0 1 0 1 0]" if n == 4 and adobe else ""
    return Picture(w, h, spaces[n], d, "DCTDecode", extra, turn)


def _add_rows(a, b):
    """Byte-by-byte sum of two rows, each byte modulo 256, done on whole numbers for speed."""
    n = len(a)
    x, y = int.from_bytes(a, "little"), int.from_bytes(b, "little")
    low = int.from_bytes(b"\x7f" * n, "little")
    high = int.from_bytes(b"\x80" * n, "little")
    return (((x & low) + (y & low)) ^ ((x ^ y) & high)).to_bytes(n, "little")


def _unfilter(data, rows, stride, bpp):
    """The PNG rows with their filters undone."""
    out, prior, o = [], bytes(stride), 0
    for _ in range(rows):
        kind, row = data[o], data[o + 1:o + 1 + stride]
        o += 1 + stride
        if kind == 1:
            row = bytearray(row)
            for c in range(bpp):
                row[c::bpp] = bytes(map((255).__and__, itertools.accumulate(row[c::bpp])))
            row = bytes(row)
        elif kind == 2:
            row = _add_rows(row, prior)
        elif kind == 3:
            row = bytearray(row)
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prior[i]) >> 1)) & 255
            row = bytes(row)
        elif kind == 4:
            row = bytearray(row)
            for i in range(bpp):
                row[i] = (row[i] + prior[i]) & 255
            for i in range(bpp, stride):
                a, b, c = row[i - bpp], prior[i], prior[i - bpp]
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - c - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
            row = bytes(row)
        elif kind:
            raise BadPicture("it's cut short or damaged")
        out.append(row)
        prior = row
    return out


def _chunks(d):
    o = 8
    while o + 12 <= len(d):
        length = struct.unpack_from(">I", d, o)[0]
        kind, body = d[o + 4:o + 8], d[o + 8:o + 8 + length]
        if o + 12 + length > len(d) or zlib.crc32(body, zlib.crc32(kind)) != struct.unpack_from(">I", d, o + 8 + length)[0]:
            raise BadPicture("it's cut short or damaged")
        yield kind, body
        if kind == b"IEND":
            return
        o += 12 + length
    raise BadPicture("it's cut short or damaged")


def _inflate(data, want):
    z = zlib.decompressobj()
    try:
        out = z.decompress(data, want + 1)
    except zlib.error:
        raise BadPicture("it's cut short or damaged") from None
    if len(out) != want or not z.eof:
        raise BadPicture("it's cut short or damaged")
    return out


ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def _samples(row, depth, count):
    """A row's samples, one byte each (16-bit ones by their top byte; smaller ones unpacked, not scaled)."""
    if depth == 8:
        return row[:count]
    if depth == 16:
        return row[:2 * count:2]
    per, mask = 8 // depth, (1 << depth) - 1
    return bytes((row[i // per] >> (8 - depth * (i % per + 1))) & mask for i in range(count))


def read_png(d):
    header, palette, trns, idat = None, b"", None, []
    for kind, body in _chunks(d):
        if kind == b"IHDR" and len(body) == 13:
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
    if header is None or not idat:
        raise BadPicture("it's cut short or damaged")
    w, h, depth, color, compression, filtering, lace = header
    _check_size(w, h)
    allowed = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    if color not in allowed or depth not in allowed[color] or compression or filtering or lace > 1:
        raise BadPicture("it isn't a PNG this can read")
    if color == 3 and (not palette or len(palette) % 3):
        raise BadPicture("its colour table is missing")
    n = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]        # samples a pixel
    bpp = max(1, n * depth // 8)
    stride_of = lambda cols: (cols * n * depth + 7) // 8
    passes = ADAM7 if lace else ((0, 0, 1, 1),)
    sizes = [((w - x0 + dx - 1) // dx, (h - y0 + dy - 1) // dy) for x0, y0, dx, dy in passes]
    want = sum((1 + stride_of(cols)) * rows for cols, rows in sizes if cols and rows)
    raw = _inflate(b"".join(idat), want)
    space = "DeviceGray" if color in (0, 4) else "DeviceRGB"

    if depth == 8 and color in (0, 2) and trns is None and not lace:
        # The file's own compressed rows are already what a PDF takes: only check the filter bytes.
        if max(raw[::1 + stride_of(w)]) > 4:
            raise BadPicture("it's cut short or damaged")
        parms = f" /DecodeParms << /Predictor 15 /Colors {n} /BitsPerComponent 8 /Columns {w} >>"
        return Picture(w, h, space, b"".join(idat), "FlateDecode", parms)

    plane = bytearray(w * h * n)         # every pixel's samples, in reading order
    o = 0
    for (x0, y0, dx, dy), (cols, rows) in zip(passes, sizes):
        if not cols or not rows:
            continue
        stride = stride_of(cols)
        for y, row in enumerate(_unfilter(raw[o:o + (1 + stride) * rows], rows, stride, bpp)):
            line = _samples(row, depth, cols * n)
            at = ((y0 + y * dy) * w + x0) * n
            if dx == 1:
                plane[at:at + cols * n] = line
            else:
                for c in range(n):
                    plane[at + c:at + c + cols * dx * n:dx * n] = line[c::n]
        o += (1 + stride) * rows
    return Picture(w, h, space, zlib.compress(_flatten(plane, w * h, color, depth, palette, trns), 6), "FlateDecode")


def _over_white(colour, alpha, count, channels):
    """`colour` (count x channels bytes) blended onto white by `alpha` (count bytes)."""
    if alpha.count(255) == count:
        return bytes(colour)
    out = bytearray(colour)
    for i, a in enumerate(alpha):
        if a != 255:
            for k in range(i * channels, i * channels + channels):
                out[k] = 255 - ((255 - out[k]) * a + 127) // 255
    return bytes(out)


def _flatten(plane, count, color, depth, palette, trns):
    """The samples as 8-bit grey or RGB with any transparency flattened onto white."""
    if color == 3:
        entries = len(palette) // 3
        if plane and max(plane) >= entries:
            raise BadPicture("it's cut short or damaged")
        alphas = (trns or b"")[:entries]
        table = [_over_white(palette[3 * i:3 * i + 3], bytes([alphas[i] if i < len(alphas) else 255]), 1, 3)
                 for i in range(entries)]
        out = bytearray(count * 3)
        for c in range(3):
            out[c::3] = plane.translate(bytes(t[c] for t in table).ljust(256, b"\0"))
        return bytes(out)
    if color in (4, 6):
        n = 2 if color == 4 else 4
        alpha = bytes(plane[n - 1::n])
        colour = bytearray(count * (n - 1))
        for c in range(n - 1):
            colour[c::n - 1] = plane[c::n]
        return _over_white(colour, alpha, count, n - 1)
    out = bytearray(plane)
    if depth < 8:
        out = out.translate(bytes(min(255, i * 255 // ((1 << depth) - 1)) for i in range(256)))
    if trns is not None:                 # one colour marked see-through
        channels = 3 if color == 2 else 1
        if len(trns) < 2 * channels:
            raise BadPicture("it's cut short or damaged")
        values = struct.unpack(f">{channels}H", trns[:2 * channels])
        if depth == 16:
            values = [v >> 8 for v in values]
        elif depth < 8:
            values = [v * 255 // ((1 << depth) - 1) for v in values]
        key = bytes(v & 255 for v in values)
        for i in range(0, len(out), channels):
            if out[i:i + channels] == key:
                out[i:i + channels] = b"\xff" * channels
    return bytes(out)


def read_picture(path):
    try:
        data = safefile.read_shared(path, MAX_FILE + 1)
    except (OSError, ValueError, TypeError):
        raise BadPicture("the file couldn't be opened") from None
    return read_picture_data(data)


def read_picture_data(data):
    if not isinstance(data, (bytes, bytearray)):
        raise BadPicture("no picture was given")
    if len(data) > MAX_FILE:
        raise BadPicture("the file is too big")
    try:
        if data[:2] == b"\xff\xd8":
            return read_jpeg(data)
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return read_png(data)
    except (IndexError, struct.error, ValueError, MemoryError):
        raise BadPicture("it's cut short or damaged") from None
    raise BadPicture("it isn't a JPEG or PNG picture")


# ---------------------------------------------------------------- layout

class _Book:
    def __init__(self):
        self.sheets = []                 # [[drawing commands], {picture names}]
        self.pictures = {}               # path -> (name, Picture) or BadPicture
        self.y = 0.0                     # the next free height, measured down from the top
        self.notes = []

    def new_sheet(self):
        self.sheets.append([[], set()])
        self.y = TOP

    def room(self):
        return PAGE_H - BOTTOM - self.y

    def line(self, data, font, size, x=SIDE, centre=False):
        """One line of text, its top at the current height."""
        if centre:
            x = (PAGE_W - width(data, font, size)) / 2
        base = PAGE_H - self.y - size * 0.8
        self.sheets[-1][0].append(b"BT /%s %g Tf %.2f %.2f Td (%s) Tj ET" % (
            font.encode(), size, x, base, _escape(data)))

    def text(self, text, font, size, leading, centre=False, keep=0):
        """Wrapped lines, running on to new sheets. `keep` points must still be free after the first line."""
        for i, data in enumerate(wrap(text, font, size, TEXT_W)):
            if self.room() < leading + (keep if i == 0 else 0):
                self.new_sheet()
            self.line(data, font, size, centre=centre)
            self.y += leading

    def _read(self, item):
        """(key, label, (name, Picture) or BadPicture) for a picture item: a file, or bytes given in the book."""
        item = item if isinstance(item, dict) else {}
        data, path = item.get("data"), item.get("path")
        if data is not None:
            key = "data:%s:%d:%08x" % (item.get("name") or "", len(data) if isinstance(data, (bytes, bytearray)) else -1,
                                       zlib.crc32(data) if isinstance(data, (bytes, bytearray)) else 0)
            label = str(item.get("name") or "")
        else:
            key, label = str(path), os.path.basename(str(path)) if path else ""
        if key not in self.pictures:
            try:
                if data is not None:
                    self.pictures[key] = (f"Im{len(self.pictures) + 1}", read_picture_data(data))
                elif not path:
                    raise BadPicture("no file was given")
                else:
                    self.pictures[key] = (f"Im{len(self.pictures) + 1}", read_picture(path))
            except BadPicture as e:
                self.pictures[key] = e
        return key, label, self.pictures[key]

    def _draw(self, name, pic, x, top, w, h):
        """The picture in the box (x, top, w, h), `top` measured down from the top of the sheet."""
        y = PAGE_H - top - h
        # PDF draws a picture in a unit square; these matrices also turn it the way the camera noted.
        a, b, c, d, e, f = {1: (w, 0, 0, h, x, y), 2: (-w, 0, 0, h, x + w, y), 3: (-w, 0, 0, -h, x + w, y + h),
                            4: (w, 0, 0, -h, x, y + h), 5: (0, -h, -w, 0, x + w, y + h), 6: (0, -h, w, 0, x, y + h),
                            7: (0, h, w, 0, x, y), 8: (0, h, -w, 0, x + w, y)}[pic.turn]
        self.sheets[-1][0].append(b"q %.2f %.2f %.2f %.2f %.2f %.2f cm /%s Do Q" % (a, b, c, d, e, f, name.encode()))
        self.sheets[-1][1].add(name)

    def row(self, items, cell=ROW_CELL):
        """Small pictures side by side (a Sim at each life stage), each in a `cell`-point square with its caption
        under it; as many to a line as fit, more lines as needed. One that can't be read is left out with a note."""
        got = []
        for item in items:
            key, label, pic = self._read(item)
            if isinstance(pic, BadPicture):
                self.notes.append((label if key.startswith("data:") else key, str(pic)))
                continue
            got.append((pic, str(item.get("caption") or "") if isinstance(item, dict) else ""))
        per = max(1, int((TEXT_W + ROW_GAP) // (cell + ROW_GAP)))
        for at in range(0, len(got), per):
            line = got[at:at + per]
            high = cell + 16
            if self.room() < high:
                self.new_sheet()
            for i, ((name, pic), caption) in enumerate(line):
                pw, ph = pic.shown_size()
                scale = min(cell / pw, cell / ph)
                w, h = pw * scale, ph * scale
                x = SIDE + i * (cell + ROW_GAP) + (cell - w) / 2
                self._draw(name, pic, x, self.y + (cell - h), w, h)
                cap = wrap(caption, ITALIC, 9, cell)[:1]
                if cap:
                    save = self.y
                    self.y += cell + 3
                    self.line(cap[0], ITALIC, 9, x=SIDE + i * (cell + ROW_GAP) + (cell - width(cap[0], ITALIC, 9)) / 2)
                    self.y = save
            self.y += high + 6

    def items(self, rows):
        """A dated list: each label in bold in a narrow column, its text wrapped beside it. A list with no labels
        at all uses the whole width."""
        indent = LABEL_W if any(label for label, _ in rows) else 0.0
        for label, text in rows:
            heads = wrap(label, BOLD, 10, LABEL_W - 6) if label else []
            lines = wrap(text, ROMAN, 11, TEXT_W - indent) or [b""]
            for i in range(max(len(heads), len(lines))):
                if self.room() < 14.5:
                    self.new_sheet()
                if i < len(heads):
                    self.line(heads[i], BOLD, 10)
                if i < len(lines):
                    self.line(lines[i], ROMAN, 11, x=SIDE + indent)
                self.y += 14.5
            self.y += 2

    def picture(self, item):
        caption = str(item.get("caption") or "") if isinstance(item, dict) else ""
        key, name, got = self._read(item)
        if isinstance(got, BadPicture):
            self.notes.append((name if key.startswith("data:") else key, str(got)))
            self.y += 6
            self.text(f"A picture is missing here{': ' + name if name else ''} ({got}).", ITALIC, 10, 14, centre=True)
            if caption:
                self.text(caption, ITALIC, 9.5, 13, centre=True)
            self.y += 8
            return
        name, pic = got
        caption_lines = wrap(caption, ITALIC, 9.5, TEXT_W) if caption.strip() else []
        below = 13 * len(caption_lines[:12]) + 20
        pw, ph = pic.shown_size()
        scale = min(TEXT_W / pw, (PAGE_H - TOP - BOTTOM) * 0.6 / ph, 1.0)
        if ph * scale + below > self.room():
            if self.room() - below < min(MIN_PICTURE_H, ph * scale):
                self.new_sheet()
            scale = min(scale, (self.room() - below) / ph)
        w, h = pw * scale, ph * scale
        self._draw(name, pic, (PAGE_W - w) / 2, self.y + 6, w, h)
        self.y += h + 12
        for data in caption_lines[:12]:
            self.line(data, ITALIC, 9.5, centre=True)
            self.y += 13
        self.y += 8


def _lay_out(book):
    out = _Book()
    out.new_sheet()
    out.y = PAGE_H * 0.32
    out.text(book.get("title") or "Family story", BOLD, 30, 36, centre=True)
    if book.get("subtitle"):
        out.y += 10
        out.text(book["subtitle"], ITALIC, 15, 20, centre=True)
    for page in book.get("pages") or []:
        out.new_sheet()
        if page.get("heading"):
            out.text(page["heading"], BOLD, 18, 23, keep=46)
            out.y += 10
        for para in page.get("paragraphs") or []:
            out.text(para, ROMAN, 11.5, 15.5)
            out.y += 7
        if page.get("row"):
            out.y += 4
            out.row(page["row"])
        for part in page.get("lists") or []:
            rows = [(str(r[0] or ""), str(r[1] or "")) for r in part.get("items") or [] if isinstance(r, (list, tuple)) and len(r) == 2]
            if not rows:
                continue
            out.y += 6
            if part.get("heading"):
                out.text(part["heading"], BOLD, 13, 18, keep=30)
                out.y += 3
            out.items(rows)
        for item in page.get("pictures") or []:
            out.picture(item)
    for number, (commands, _) in enumerate(out.sheets[1:], 2):        # numbers on every sheet but the title
        data = str(number).encode()
        commands.append(b"BT /F1 10 Tf %.2f %.2f Td (%s) Tj ET" % ((PAGE_W - width(data, ROMAN, 10)) / 2, 40, data))
    return out


# ---------------------------------------------------------------- the file

def _file_bytes(out, title):
    objects = []                                     # the body of object n is objects[n - 1]

    def add(body):
        objects.append(body)
        return len(objects)

    def stream(entries, data):
        return b"<< %s /Length %d >>\nstream\n%s\nendstream" % (entries, len(data), data)

    catalog = add(None)
    pages = add(None)
    info = add(b"<< /Title <%s> >>" % ("\ufeff" + str(title)).encode("utf-16-be", "replace").hex().encode())
    fonts = b" ".join(b"/%s %d 0 R" % (key.encode(), add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>" % name.encode()))
        for key, name in FONT_NAMES.items())
    images = {}
    for got in out.pictures.values():
        if not isinstance(got, BadPicture):
            name, p = got
            entries = (f"/Type /XObject /Subtype /Image /Width {p.width} /Height {p.height} /ColorSpace /{p.space}"
                       f" /BitsPerComponent 8 /Filter /{p.filter}{p.extra}")
            images[name] = add(stream(entries.encode(), p.data))
    kids = []
    for commands, used in out.sheets:
        content = add(stream(b"/Filter /FlateDecode", zlib.compress(b"\n".join(commands), 9)))
        xobjects = b" ".join(b"/%s %d 0 R" % (n.encode(), images[n]) for n in sorted(used) if n in images)
        kids.append(add(b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %.2f %.2f] /Contents %d 0 R "
                        b"/Resources << /Font << %s >> /XObject << %s >> >> >>"
                        % (pages, PAGE_W, PAGE_H, content, fonts, xobjects)))
    objects[catalog - 1] = b"<< /Type /Catalog /Pages %d 0 R >>" % pages
    objects[pages - 1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (
        len(kids), b" ".join(b"%d 0 R" % k for k in kids))

    parts, offsets, at = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"], [], 15
    for number, body in enumerate(objects, 1):
        offsets.append(at)
        parts.append(b"%d 0 obj\n%s\nendobj\n" % (number, body))
        at += len(parts[-1])
    xref = b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    xref += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    parts.append(xref + b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                 % (len(objects) + 1, catalog, info, at))
    return b"".join(parts)


def make_bytes(book):
    """The PDF of `book` as bytes, and [(picture, why it was left out)]."""
    out = _lay_out(book)
    return _file_bytes(out, book.get("title") or "Family story"), out.notes


def make(book, out_path):
    """Writes `book` as a PDF at `out_path`. Returns [(picture path, why it was left out)]."""
    data, notes = make_bytes(book)
    tmp = f"{out_path}.{os.getpid()}.{threading.get_ident()}{safefile.TEMP}"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, out_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return notes
