"""Sims2Pack files: the game's own way of sharing lots, Sims and custom content. One file holds a short header, a
description (the manifest, XML) and the packages themselves, one after another. The game's installer (and the
Sims2Pack Clean Installer, for the Legacy Collection, which has none of its own) puts them in place.

Layout (lot format research, section 4; checked on the game's own files, 13 Dec 2026):
- 18 bytes `Sims2 Packager 1.0`, then a little-endian int32: where the first packed file starts (22 + the
  manifest's length).
- The manifest, UTF-8 XML: `<Sims2Package type="Lot|Sim|...">` with ArchiveVersion, GameVersion (one entry per
  installed product) and CodeVersion, then one `<PackagedFile>` per file: Name, Length, Type, Identifiers (Crc,
  Guid, Version), Offset (from the end of the manifest), DisplayName and Description (CDATA).
- The packed files, each a whole DBPF package, at their offsets.

Some packs made by other tools leave out ArchiveVersion, CodeVersion, DisplayName and the Identifiers block (Crc
straight under PackagedFile). The reader takes either; the writer always writes the game's own layout, byte for
byte as the game writes it, so a pack the game made comes back out identical.

Reading checks everything against the file before anything is used: a malformed file is `Damaged` (dbpf's), with a
plain reason. Packed file names must be plain file names (Phase 6 installs them under those names). The packages'
bytes are read only when asked for, through `safefile.open_shared`, as the tracker reads the game's files.
Writing goes to a temporary file that's renamed into place, so a cut-off write never leaves a broken pack."""
import hashlib
import os
import re
import struct
import threading
import xml.etree.ElementTree as ET

import dbpf
import safefile

Damaged = dbpf.Damaged

MAGIC = b"Sims2 Packager 1.0"
HEAD = len(MAGIC) + 4                 # the magic and the int32 offset
MAX_FILES = 1000                      # far more than any shared lot carries: the tracker's limit, not the game's
MAX_MANIFEST = 4 << 20                # bytes of XML (a thousand files' entries take about 600 KB)
MAX_PACK = (1 << 31) - 1              # the header's offset is a signed int32
MAX_TEXT = 64 << 10                   # characters in one manifest value (a Description, say)
MAX_NAME = 200                        # characters in a packed file's name

# What the game wrote in its own packs on this PC (13 Dec 2026), used when a new pack doesn't say.
GAME_VERSION = "2141707388.153.1"     # the base game; one entry per product, comma-separated
ARCHIVE_VERSION = "1"
CODE_VERSION = "17"

_BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))}
_HEX32 = re.compile(r"[0-9a-fA-F]{32}")


class PackedFile:
    """One package in a pack. `data` is its bytes for a pack being made; a pack that was read gives them through
    read(). The other fields are the manifest's, as text (None when the manifest leaves them out)."""

    def __init__(self, name, type, data=None, *, crc=None, guid=None, version="0", display_name="",
                 description="", extra=()):
        self.name, self.type, self.data = name, type, data
        self.crc, self.guid, self.version = crc, guid, version
        self.display_name, self.description = display_name, description
        self.extra = list(extra)          # elements the reader didn't know, as XML text, written back as they were
        self.length = len(data) if data is not None else None
        self.offset = None                # from the end of the manifest, as read
        self._source = None               # (path, start, size of the whole pack when read)

    def read(self):
        """The package's bytes: kept ones for a pack being made, else read from the pack file now."""
        if self.data is not None:
            return self.data
        path, start, size = self._source
        with safefile.open_shared(path) as f:
            f.seek(0, os.SEEK_END)
            if f.tell() != size:
                raise Damaged(f"{os.path.basename(path)} changed since it was read")
            f.seek(start)
            got = f.read(self.length)
        if len(got) != self.length:
            raise Damaged(f"{self.name} is cut short")
        return got

    def __repr__(self):
        return f"PackedFile({self.name!r}, {self.type!r}, {self.length} bytes)"


class Pack:
    """A Sims2Pack: its kind (the root's `type`, "Lot" or "Sim" in the game's own files), the manifest's versions
    and the packed files in order."""

    def __init__(self, type, files=(), *, game_version=GAME_VERSION, archive_version=ARCHIVE_VERSION,
                 code_version=CODE_VERSION, extra=()):
        self.type = type
        self.files = list(files)
        self.game_version, self.archive_version, self.code_version = game_version, archive_version, code_version
        self.extra = list(extra)
        self.trailing = 0                 # bytes after the last packed file, as read (not written back)

    def __repr__(self):
        return f"Pack({self.type!r}, {self.files!r})"


# ---- Reading ----

def plain_name(name):
    """True for a name that's safe to use as a file name on its own: no folders, drive, device or odd characters."""
    if not name or len(name) > MAX_NAME or name != name.strip() or name.endswith("."):
        return False
    if _BAD_NAME.search(name) or name in (".", ".."):
        return False
    return name.split(".")[0].lower() not in _RESERVED and not safefile.reserved_name(name)   # ("con .x", COM\u00b9)


def _text(el, tag, required=False, what="the pack"):
    child = el.find(tag)
    if child is None:
        if required:
            raise Damaged(f"{what} has no {tag}")
        return None
    if len(child):
        raise Damaged(f"{what}'s {tag} isn't plain text")
    value = child.text or ""
    if len(value) > MAX_TEXT:
        raise Damaged(f"{what}'s {tag} is too long")
    return value


def _number(el, tag, what):
    value = _text(el, tag, True, what).strip()
    if not (value.isascii() and value.isdigit()) or len(value) > 10:
        raise Damaged(f"{what}'s {tag} isn't a number")
    return int(value)


KNOWN_ROOT = {"ArchiveVersion", "GameVersion", "CodeVersion", "PackagedFile"}
KNOWN_FILE = {"Name", "Length", "Type", "Identifiers", "Crc", "Guid", "Version", "Offset", "DisplayName",
              "Description"}


def parse_manifest(raw):
    """A Pack (with each file's length and offset, no bytes) from the manifest's bytes, or Damaged."""
    try:
        return _parse_manifest(raw)
    except RecursionError:   # (audit of 8.47) thousands of tags inside one another
        raise Damaged("its description isn't one a Sims2Pack could have") from None


def _parse_manifest(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Damaged("its description isn't readable text") from None
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise Damaged("its description declares a document type, which a Sims2Pack never does")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise Damaged("its description isn't valid XML") from None
    if root.tag != "Sims2Package":
        raise Damaged("its description isn't a Sims2Pack description")
    pack = Pack(root.get("type") or "", game_version=_text(root, "GameVersion"),
                archive_version=_text(root, "ArchiveVersion"), code_version=_text(root, "CodeVersion"),
                extra=[ET.tostring(c, encoding="unicode").strip() for c in root if c.tag not in KNOWN_ROOT])
    entries = root.findall("PackagedFile")
    if len(entries) > MAX_FILES:
        raise Damaged(f"it lists more than {MAX_FILES} files", "limit")
    for n, el in enumerate(entries, 1):
        what = f"packed file {n}"
        name = _text(el, "Name", True, what)
        if not plain_name(name):
            raise Damaged(f"{what}'s name isn't a plain file name")
        ids = el.find("Identifiers")
        holder = ids if ids is not None else el
        f = PackedFile(name, _text(el, "Type", True, what) or "",
                       crc=_text(holder, "Crc", what=what), guid=_text(holder, "Guid", what=what),
                       version=_text(holder, "Version", what=what), display_name=_text(el, "DisplayName", what=what),
                       description=_text(el, "Description", what=what),
                       extra=[ET.tostring(c, encoding="unicode").strip() for c in el if c.tag not in KNOWN_FILE])
        f.length = _number(el, "Length", what)
        f.offset = _number(el, "Offset", what)
        pack.files.append(f)
    if len({f.name.lower() for f in pack.files}) != len(pack.files):
        raise Damaged("two packed files have the same name")
    return pack


def read(path):
    """The Pack in a .sims2pack file, its packages checked and readable through each file's read(), or Damaged."""
    with safefile.open_shared(path) as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(0)
        if size > MAX_PACK:
            raise Damaged("it's bigger than a Sims2Pack can be", "limit")
        head = f.read(HEAD)
        if len(head) < HEAD or head[:len(MAGIC)] != MAGIC:
            raise Damaged("it isn't a Sims2Pack, or it's cut short at the start")
        start = struct.unpack_from("<i", head, len(MAGIC))[0]
        if start < HEAD or start > size:
            raise Damaged("its header points past the end of the file")
        if start - HEAD > MAX_MANIFEST:
            raise Damaged("its description is too big", "limit")
        pack = parse_manifest(f.read(start - HEAD))
        end = 0
        for pf in sorted(pack.files, key=lambda p: p.offset):
            if pf.offset < end:
                raise Damaged(f"{pf.name} overlaps the file before it")
            end = pf.offset + pf.length
            if start + end > size:
                raise Damaged(f"{pf.name} runs past the end of the file (cut short?)")
            pf._source = (path, start + pf.offset, size)
            f.seek(start + pf.offset)
            try:
                dbpf.header(f.read(min(96, pf.length)), pf.length)
            except Damaged as e:
                raise Damaged(f"{pf.name} isn't a whole package: {e}", e.why) from None
        pack.trailing = size - start - end
    return pack


# ---- Writing ----

def _escape(value):
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _cdata(value):
    # "]]>" can't sit inside one CDATA section, so it's split across two, as XML allows.
    return "<![CDATA[" + value.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def _check_value(value, what):
    if not isinstance(value, str) or len(value) > MAX_TEXT:
        raise ValueError(f"{what} must be text of at most {MAX_TEXT} characters")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value):
        raise ValueError(f"{what} has a character XML can't hold")


def manifest(pack, lengths, ids):
    """The manifest's bytes in the game's own layout, with each file at the offset after the one before. `ids` is
    each file's (Crc, Guid)."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', f'<Sims2Package type="{_escape(pack.type)}">']
    if pack.archive_version is not None:
        lines.append(f"  <ArchiveVersion>{_escape(pack.archive_version)}</ArchiveVersion>")
    if pack.game_version is not None:
        lines.append(f"  <GameVersion>{_escape(pack.game_version)}</GameVersion>")
    if pack.code_version is not None:
        lines.append(f"  <CodeVersion>{_escape(pack.code_version)}</CodeVersion>")
    offset = 0
    for pf, length, (crc, guid) in zip(pack.files, lengths, ids):
        lines += ["  <PackagedFile>",
                  f"    <Name>{_escape(pf.name)}</Name>",
                  f"    <Length>{length}</Length>",
                  f"    <Type>{_escape(pf.type)}</Type>",
                  "    <Identifiers>",
                  f"      <Crc>{_escape(crc)}</Crc>",
                  f"      <Guid>{_escape(guid)}</Guid>",
                  f"      <Version>{_escape(pf.version if pf.version is not None else '0')}</Version>",
                  "    </Identifiers>",
                  f"    <Offset>{offset}</Offset>",
                  f"    <DisplayName>{_cdata(pf.display_name or '')}</DisplayName>",
                  f"    <Description>{_cdata(pf.description or '')}</Description>"]
        lines += [f"    {x}" for x in pf.extra]
        lines.append("  </PackagedFile>")
        offset += length
    lines += [f"  {x}" for x in pack.extra]
    lines.append("</Sims2Package>")
    return "\n".join(lines).encode("utf-8")


def check(pack):
    """Raises ValueError if the pack can't be written as a Sims2Pack the reader (and the game) would take."""
    if not pack.files:
        raise ValueError("a Sims2Pack needs at least one file")
    if len(pack.files) > MAX_FILES:
        raise ValueError(f"a Sims2Pack can hold at most {MAX_FILES} files")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 ]{0,40}", pack.type or ""):
        raise ValueError("the pack's type must be a plain word such as Lot or Sim")
    for what, value in (("GameVersion", pack.game_version), ("ArchiveVersion", pack.archive_version),
                        ("CodeVersion", pack.code_version)):
        if value is not None:
            _check_value(value, what)
    names = set()
    for pf in pack.files:
        if not plain_name(pf.name):
            raise ValueError(f"{pf.name!r} isn't a plain file name")
        if pf.name.lower() in names:
            raise ValueError(f"two files are called {pf.name}")
        names.add(pf.name.lower())
        for what, value in (("Type", pf.type), ("DisplayName", pf.display_name or ""),
                            ("Description", pf.description or ""), ("Version", pf.version or "0")):
            _check_value(value, f"{pf.name}'s {what}")
        if not pf.type:
            raise ValueError(f"{pf.name} needs a type")
        for what, value in (("Crc", pf.crc), ("Guid", pf.guid)):
            if value is not None and not _HEX32.fullmatch(value):
                raise ValueError(f"{pf.name}'s {what} must be 32 hexadecimal digits")


def write(path, pack):
    """Write the pack to `path`: the manifest in the game's layout, then each file's bytes. A file with neither Crc
    nor Guid gets the MD5 of its bytes for both (the game's own files have the two equal, but how the game works
    them out isn't known yet), and one with only one of them uses it for both. Each package is checked as one
    first. Written to a temporary file next to `path` and renamed into place."""
    check(pack)
    datas = []
    for pf in pack.files:
        data = pf.read()
        try:
            dbpf.header(data[:96], len(data))
        except Damaged as e:
            raise ValueError(f"{pf.name} isn't a package: {e}") from None
        datas.append(data)
    lengths = [len(d) for d in datas]
    ids = []
    for pf, data in zip(pack.files, datas):
        crc = pf.crc if pf.crc is not None else pf.guid
        crc = crc if crc is not None else hashlib.md5(data).hexdigest()
        ids.append((crc, pf.guid if pf.guid is not None else crc))
    head = manifest(pack, lengths, ids)
    if len(head) > MAX_MANIFEST:
        raise ValueError("the description is too big")
    if HEAD + len(head) + sum(lengths) > MAX_PACK:
        raise ValueError("the pack would be bigger than a Sims2Pack can be")
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}{safefile.TEMP}"
    try:
        with open(tmp, "wb") as f:
            f.write(MAGIC + struct.pack("<i", HEAD + len(head)) + head)
            for data in datas:
                f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
