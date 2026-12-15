"""Laying out a whole package, for everything the tracker writes or rewrites (end-of-work plan, phase 4c).

Moved here from studio/dbpf_write.py so the core checks and texshrink.py can lay out a package without Studio. Studio's
writer imports it from here (studio.dbpf_write.package_bytes), and the writer fingerprints (tests/test_writer_prints.py)
prove its output is unchanged. The layout is Studio's: header version 1.1, index version 7 type 2 (24-byte entries),
resources in key order with no gaps, the index last, dates and spare fields 0, so the same input always gives the same
bytes."""
import struct

MAX_PACKAGE = 64 << 20      # (studio.cc_check's limits, kept there by these names)
MAX_RESOURCES = 4096
MAX_RESOURCE = 16 << 20


def package_bytes(resources):
    """A whole package from [(type, group, instance, instance2, bytes)]."""
    seen, rows = set(), []
    for res in resources:
        if len(res) != 5:
            raise ValueError("each resource is (type, group, instance, instance2, bytes)")
        t, g, i, i2, data = res
        if not all(isinstance(x, int) and 0 <= x <= 0xFFFFFFFF for x in (t, g, i, i2)):
            raise ValueError("a resource ID isn't a 32-bit number")
        if not isinstance(data, (bytes, bytearray)) or not 1 <= len(data) <= MAX_RESOURCE:
            raise ValueError("a resource is empty, too big or not bytes")
        if (t, g, i, i2) in seen:
            raise ValueError("the same resource twice")
        seen.add((t, g, i, i2))
        rows.append((t, g, i, i2, bytes(data)))
    if not 1 <= len(rows) <= MAX_RESOURCES:
        raise ValueError("a package holds 1 to %d resources" % MAX_RESOURCES)
    rows.sort(key=lambda r: r[:4])
    body, index, at = [], [], 96
    for t, g, i, i2, data in rows:
        index.append(struct.pack("<6I", t, g, i, i2, at, len(data)))
        body.append(data)
        at += len(data)
    if at + 24 * len(rows) > MAX_PACKAGE:
        raise ValueError("the package would be too big")
    head = bytearray(96)
    head[:4] = b"DBPF"
    struct.pack_into("<2I", head, 4, 1, 1)                          # version 1.1, as the game writes
    struct.pack_into("<I", head, 0x20, 7)                           # index version 7
    struct.pack_into("<3I", head, 0x24, len(rows), at, 24 * len(rows))
    struct.pack_into("<I", head, 0x3C, 2)                           # index type 2: four IDs an entry
    return bytes(head) + b"".join(body) + b"".join(index)
