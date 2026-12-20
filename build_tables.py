"""Scan the installed game and write lookup tables used by the tracker:

  careers.json  { "<guid hex>": {"name": "Science", "titles": ["Test Subject", ...]} }
  wants.json    { "<guid hex>": {"name": "Become Tycoon", "folder": "EP1Lifetime"} }

The tracker does this by itself the first time it starts. Run it again after
installing new packs:  py build_tables.py [game folder ...]
"""
import glob
import os
import re
import struct
import sys

import safefile
from dbpf import Package
from sims2data import read_strings

T_OBJD, T_STR, T_CTSS, T_XWNT = 0x4F424A44, 0x53545223, 0x43545353, 0xED7D7B4D
T_BCON = 0x42434F4E
REQ_LABELS = {"Skill Req - Cooking": "cooking", "Skill Req - Mechanical": "mechanical", "Skill Req - Body": "body",
              "Skill Req - Charisma": "charisma", "Skill Req - Creativity": "creativity", "Skill Req - Logic": "logic",
              "Skill Req - Cleaning": "cleaning", "Tuning - Family Friends": "friends"}
# Work hours and pay per level (index = level), straight from the game's career tuning.
JOB_LABELS = {"Tuning - Daily Wages": "pay", "Tuning - Start Hour": "start", "Tuning - Hours per Day": "hours",
              "Tuning - Work Day Flags": "days"}
TABLES_VERSION = 6   # bump when careers.json gains new fields, so it's read again from the game (5 = inventory names,
                     # 6 = pet careers: 4 levels, short tables, the game's level texts)
# Names of the things a Sim's inventory can hold (memories, tokens, career rewards, carried objects).
INVENTORY_PREFIXES = ("Memory - ", "Token - ", "Disease - ", "Controller - ", "Career - ", "Aspiration - ",
                      "Sculpture - ", "Painting - ", "Witch - ", "Collection - ", "Potion - ")

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOTS = [
    r"C:\Program Files\EA Games\The Sims 2 Ultimate Collection",
    r"C:\Program Files (x86)\EA Games\The Sims 2 Ultimate Collection",
    r"C:\Program Files (x86)\EA GAMES\The Sims 2",
    r"C:\Program Files\EA Games\The Sims 2 Legacy Collection",
    r"C:\Program Files\EA Games\The Sims 2 Legacy",
    r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection",
]


from sims2data import english  # noqa: E402  (one copy: US English, else the game's own language)


def scan_careers(path, careers, majors=None, tokens=None):
    p = Package(path)
    objd = {}
    for e in p.of_type(T_OBJD):
        d = p.data(e)
        name = d[:64].split(b"\0")[0].decode("latin-1")
        if name.startswith("Major - ") and majors is not None:
            majors["%08x" % struct.unpack_from("<I", d, 0x5C)[0]] = name[8:].strip()
        if tokens is not None and name.startswith(INVENTORY_PREFIXES):
            tokens["%08x" % struct.unpack_from("<I", d, 0x5C)[0]] = name   # what can be in each Sim's inventory
        if name.startswith("JobData"):
            objd[e[1]] = (struct.unpack_from("<I", d, 0x5C)[0], name)
    found = 0
    for e in p.entries:
        if e[1] not in objd:
            continue
        guid, objname = objd[e[1]]
        c = careers.setdefault("%08x" % guid, {"name": objname.split(" - ")[-1], "titles": [], "object": objname})
        if e[0] == T_BCON:
            # Promotion requirements: "Skill Req - Logic" etc., one value per level (index = level).
            d = p.data(e)
            label = d[:64].split(b"\0")[0].decode("latin-1")
            # Byte 64 holds how many values follow. Most tables have 11 (index = level), the pet careers'
            # 9 or 10: read what's there and fill up with 0 (Part 6, research note G5).
            n = min(d[64] or 11, 11, max(0, (len(d) - 66) // 2)) if len(d) > 66 else 0
            key = REQ_LABELS.get(label)
            if key and n:
                vals = list(struct.unpack_from("<%dh" % n, d, 66)) + [0] * (11 - n)
                if any(vals):
                    c.setdefault("req", {})[key] = vals
            job = JOB_LABELS.get(label)
            if job and n:
                vals = list(struct.unpack_from("<%dH" % n, d, 66)) + [0] * (11 - n)
                if job == "days":
                    vals = [bin(v & 0x7F).count("1") for v in vals]   # one bit per weekday: count them
                c.setdefault("job", {})[job] = vals
        elif e[0] == T_CTSS:
            s = english(read_strings(p.data(e)))
            if s and s[0]:
                c["name"] = s[0]
        elif e[0] == T_STR and e[2] == 0x93:
            s = english(read_strings(p.data(e)))
            # [0]="Unemployed", then (title, description) pairs per level
            titles = [s[2 * lvl - 1] for lvl in range(1, 11) if 2 * lvl - 1 < len(s) and s[2 * lvl - 1]]
            texts = [s[2 * lvl] if 2 * lvl < len(s) else "" for lvl in range(1, len(titles) + 1)]
            half = len(titles) // 2
            if half and len(titles) % 2 == 0 and titles[:half] == titles[half:]:
                # The pet careers list their 4 levels twice (dogs, then cats): 4 levels, not 8.
                titles, texts = titles[:half], texts[:half]
            if titles:
                c["titles"] = titles
                found += 1
                if objname.startswith("JobData - Pet"):
                    # Pets are promoted for the commands they're taught; each level's text names the next one.
                    c["texts"] = texts
    return found


def scan_wants(path, wants):
    p = Package(path)
    n = 0
    for e in p.of_type(T_XWNT):
        x = p.data(e).decode("latin-1", "replace")
        m = re.search(r'key="nodeText"[^>]*>([^<]*)<', x)
        f = re.search(r'key="folder"[^>]*>([^<]*)<', x)
        if m:
            wants["%08x" % e[2]] = {"name": m.group(1).strip(), "folder": f.group(1) if f else ""}
            n += 1
    return n


def build(roots=None, say=print, progress=None):
    """Read career and want names from the installed game(s) and write careers.json and
    wants.json next to this file. Returns True if anything was found. These come from each
    player's own game, so they match their packs (and EA's text isn't shipped with the tracker).
    progress(fraction) is told how far it has got, by the size of the files read (about 20 s on a first start
    with every pack, so the start screen shows a real percentage: Part 6, item 9)."""
    import discovery
    roots = discovery.game_folders(roots or discovery.game_installs()) or [r for r in DEFAULT_ROOTS if os.path.isdir(r)]
    if not roots:
        say("Couldn't find the game folder.")
        return False
    careers, wants, majors, tokens = {}, {}, {}, {}
    skipped = []   # files that couldn't be read this time: the tables are read again later (SR5)
    files = []
    for root in roots:
        files += [("careers", p) for p in sorted(glob.glob(os.path.join(glob.escape(root), "**", "objects.package"), recursive=True))
                  if "Locale" not in p]
        files += [("wants", p) for p in sorted(glob.glob(os.path.join(glob.escape(root), "**", "Wants", "Wants.package"), recursive=True))]

    def size(p):
        try:
            return os.path.getsize(p)
        except OSError:
            return 0
    total, done = sum(size(p) for _, p in files) or 1, 0
    for kind, path in files:
        try:
            if kind == "careers":
                say(f"{scan_careers(path, careers, majors, tokens):4d} careers  {path}")
            else:
                say(f"{scan_wants(path, wants):4d} wants    {path}")
        except Exception as e:  # noqa: BLE001  one damaged file shouldn't stop the rest
            say(f"skipped {path}: {e}")
            skipped.append(path)
        done += size(path)
        if progress:
            progress(min(done / total, 1.0))
    if not careers and not wants:
        return False
    careers["_version"] = TABLES_VERSION
    careers["_majors"] = majors   # college majors, {guid: "Biology"}
    careers["_tokens"] = tokens   # {guid: "Memory - Love - Very First Kiss", "Disease - Token", ...}
    if skipped:
        careers["_skipped"] = skipped   # partly read: read again at a later start (server.ensure_tables)
    for name, table in (("careers.json", careers), ("wants.json", wants)):
        safefile.write_json(os.path.join(HERE, name), table, indent=1, ensure_ascii=False, sort_keys=True)
        say(f"wrote {len(table)} entries to {name}")
    return True


def main():
    if not build(sys.argv[1:] or None):
        sys.exit("Couldn't find the game folder; pass it as an argument.")


if __name__ == "__main__":
    main()
