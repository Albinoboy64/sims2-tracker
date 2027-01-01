"""Read-only neighbourhood health check.

Looks for the usual warning signs of a damaged ("corrupted") Sims 2 neighbourhood,
most often left behind by deleting Sims or households with outside tools:
household members with no character file, the same Sim twice, broken family-tree
links, leftover relationships to Sims who no longer exist, and data that can't
be read. It only reads files; it never changes anything.

Each finding: {"level": "warn" | "info", "title", "detail", "advice", "names": [...]}
"warn" = worth a look (keep a backup before playing on); "info" = usually harmless.
"""
import glob
import logging
import os
import threading

import dbpf
import sims2data as S
from dbpf import open_cached

KEY_TYPES = {S.T_SDSC: "Sim", S.T_FAMI: "household", S.T_SREL: "relationship", S.T_SWAF: "wants",
             S.T_NGBH: "memories", S.T_FAMILY_TIES: "family tree", S.T_STR: "text"}


_SAVED_BY = {}   # path -> ((mtime_ns, size), {"game", "version"} or None)
_SAVED_BY_LOCK = threading.Lock()


def _saved_by(path):
    """Which game last saved a neighbourhood file, read again only when the file changes (Part 9: the Save check
    asked after each save read every neighbourhood file in full, and pushed the save reader's packages out of
    open_cached). A file not already cached is read on its own, not through open_cached."""
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    with _SAVED_BY_LOCK:
        hit = _SAVED_BY.get(path)
    if hit and hit[0] == key:
        return hit[1]
    with dbpf._open_lock:
        cached = dbpf._open.get(path)
    who = S.saved_by(cached[1] if cached and cached[0] == key else dbpf.Package(path))
    with _SAVED_BY_LOCK:
        _SAVED_BY[path] = (key, who)
        while len(_SAVED_BY) > 500:   # a limit for a PC with very many game folders
            _SAVED_BY.pop(next(iter(_SAVED_BY)))
    return who


def _name(names, guid):
    n = names.get(guid)
    return f"{n[0]} {n[1]}".strip() if n else "a Sim (%08x)" % guid


def check_neighborhood(hood_dir):
    findings = []
    pkg_paths = [S.hood_file(hood_dir)] if S.hood_file(hood_dir) else []
    if not pkg_paths:
        return [{"level": "warn", "title": "No neighbourhood file", "detail": "This folder has no neighbourhood file.",
                 "advice": "If the game can't open this neighbourhood, restore it from a backup.", "names": []}]
    try:
        p = open_cached(pkg_paths[0])
    except Exception:  # noqa: BLE001
        logging.getLogger("tracker").warning("The Save check couldn't open a neighbourhood file", exc_info=True)
        return [{"level": "warn", "title": "The neighbourhood file can't be opened",
                 "detail": "The tracker couldn't read it: it may be damaged, or another program is using it.",
                 "advice": "Don't play this neighbourhood until you've made a backup. If the game also struggles with it, restore it from a backup.",
                 "names": []}]

    # 1. data that can't be read
    bad = {}
    for e in p.entries:
        if e[0] in KEY_TYPES:
            try:
                p.data(e)
            except Exception:  # noqa: BLE001
                bad[KEY_TYPES[e[0]]] = bad.get(KEY_TYPES[e[0]], 0) + 1
    if bad:
        findings.append({"level": "warn", "title": "Some data can't be read",
                         "count": sum(bad.values()), "detail": "Unreadable records: " + ", ".join(f"{n} {k}" for k, n in bad.items()) + ".",
                         "advice": "This can mean the file is damaged. Back up the neighbourhood before playing, and watch for odd behaviour in game.",
                         "names": []})

    # character files
    char_guids = {}
    for f in glob.glob(os.path.join(hood_dir, "Characters", "*.package")):
        try:
            guid = S.CHARACTERS.who(f)[0]
        except Exception:  # noqa: BLE001
            guid = None
        if guid is not None:
            char_guids.setdefault(guid, []).append(os.path.basename(f))
    names = S._character_names(hood_dir)

    dupes = {g: fs for g, fs in char_guids.items() if len(fs) > 1}
    if dupes:
        findings.append({"level": "warn", "title": "The same Sim appears more than once", "count": len(dupes),
                         "detail": f"{len(dupes)} Sim{'s have' if len(dupes) > 1 else ' has'} more than one character file.",
                         "advice": "Duplicate Sims are a known sign of neighbourhood damage. Keep a backup and avoid moving these Sims in or out until you've checked them in game.",
                         "names": [_name(names, g) for g in dupes][:20]})

    # Sim records
    inst_to_guid, guid_to_inst = {}, {}
    versions = set()
    for e in p.of_type(S.T_SDSC):
        try:
            d = p.data(e)
        except Exception:  # noqa: BLE001
            continue
        ver = S._u32(d, 4)
        versions.add(ver)
        g = S._sim_guid(d, ver, names)
        if g is not None:
            inst_to_guid[e[2]] = g
            guid_to_inst.setdefault(g, []).append(e[2])
    sims = set(inst_to_guid)

    twice = [g for g, insts in guid_to_inst.items() if len(insts) > 1]
    if twice:
        findings.append({"level": "warn", "title": "A Sim has two records", "count": len(twice),
                         "detail": f"{len(twice)} Sim{'s have' if len(twice) > 1 else ' has'} two separate records in the neighbourhood.",
                         "advice": "This is a known corruption sign. Keep a backup of this neighbourhood before playing on.",
                         "names": [_name(names, g) for g in twice][:20]})

    # households
    member_of = {}
    missing_members, no_file = [], []
    for e in p.of_type(S.T_FAMI):
        try:
            d = p.data(e)
        except Exception:  # noqa: BLE001
            continue
        if d[:4] != b"IMAF" or not 0 < e[2] < 0x7000:
            continue
        ver = S._u32(d, 4)
        o = 0x10 + (4 if ver >= 0x4F else 0) + (4 if ver >= 0x55 else 0)
        count = S._u32(d, o + 16)
        for k in range(min(count, 64)):
            g = S._u32(d, o + 20 + 4 * k)
            member_of.setdefault(g, []).append(e[2])
            if g not in guid_to_inst:
                missing_members.append(g)
            elif g not in char_guids:
                no_file.append(g)
    # each Sim once, even when two households list them (that's its own finding below)
    missing_members, no_file = list(dict.fromkeys(missing_members)), list(dict.fromkeys(no_file))
    if missing_members:
        findings.append({"level": "warn", "title": "A household lists a Sim who doesn't exist", "count": len(missing_members),
                         "detail": f"{len(missing_members)} household member{'s are' if len(missing_members) > 1 else ' is'} missing from the neighbourhood.",
                         "advice": "Usually caused by deleting a Sim outside the game. The household may behave oddly. Back up before playing it.",
                         "names": []})
    if no_file:
        findings.append({"level": "warn", "title": "A household member has no character file", "count": len(no_file),
                         "detail": f"{len(no_file)} Sim{'s' if len(no_file) > 1 else ''} in households have no character file.",
                         "advice": "The game needs these files to load the Sim. Back up the neighbourhood and check these Sims in game.",
                         "names": [_name(names, g) for g in no_file][:20]})
    in_two = [g for g, fams in member_of.items() if len(set(fams)) > 1]
    if in_two:
        findings.append({"level": "warn", "title": "A Sim belongs to two households", "count": len(in_two),
                         "detail": f"{len(in_two)} Sim{'s are' if len(in_two) > 1 else ' is'} listed in more than one household.",
                         "advice": "This is a known corruption sign. Avoid moving these Sims until you've made a backup.",
                         "names": [_name(names, g) for g in in_two][:20]})

    # family tree links
    broken_ties = 0
    tree_unreadable = False
    for e in p.of_type(S.T_FAMILY_TIES):
        try:
            d = p.data(e)
            q = 8
            for _ in range(S._u32(d, 4)):
                if q + 10 > len(d):   # the readers give 0 past the end, so a cut-short record would look fine
                    raise ValueError("the family tree runs past the end of its record")
                me, count = S._u16(d, q), S._u32(d, q + 6)
                q += 10
                if q + 6 * count > len(d):
                    raise ValueError("the family tree runs past the end of its record")
                for _ in range(count):
                    other = S._u16(d, q + 4)
                    q += 6
                    if me not in sims or other not in sims:
                        broken_ties += 1
        except Exception:  # noqa: BLE001
            tree_unreadable = True
    if tree_unreadable and "family tree" not in bad:   # readable, but not laid out as expected
        findings.append({"level": "warn", "title": "The family tree can't be read",
                         "count": 1, "detail": "The neighbourhood's family-tree record isn't laid out the way the game normally writes it.",
                         "advice": "This can mean the file is damaged. Back up the neighbourhood before playing, and check family links in game.",
                         "names": []})
    if broken_ties:
        findings.append({"level": "warn", "title": "Broken family-tree links", "count": broken_ties,
                         "detail": f"{broken_ties} family-tree link{'s point' if broken_ties > 1 else ' points'} to Sims who no longer exist.",
                         "advice": "Common after deleting Sims outside the game. Usually harmless day to day, but it's a sign to keep good backups.",
                         "names": []})

    # leftover relationships, wants and memories
    left_rel = sum(1 for e in p.of_type(S.T_SREL) if (e[2] >> 16) not in sims or (e[2] & 0xFFFF) not in sims)
    left_wants = sum(1 for e in p.of_type(S.T_SWAF) if e[2] not in sims)
    left_mem = 0
    try:
        ng = p.of_type(S.T_NGBH)
        if ng:
            left_mem = sum(1 for inst in S._sim_tokens(p.data(ng[0])) if inst not in sims)
    except Exception as e:  # noqa: BLE001
        logging.getLogger("tracker").warning("Couldn't read the memories and inventories for the Save check: %s: %s", type(e).__name__, e)
        # Not damage as such (the game may use a layout the tracker hasn't seen), but say so rather than
        # quietly showing no memories, inventories, badges or pregnancies for anyone here.
        findings.append({"level": "info", "title": "Memories and inventories can't be read",
                         "detail": "They're laid out in a way the tracker hasn't seen before.",
                         "advice": "Nothing is wrong with your game because of this, but the tracker can't show memories, "
                                   "talent badges, secondary aspirations or pregnancies here. Report it on the "
                                   "tracker's GitHub page so it can learn this layout.",
                         "names": []})
    if left_rel or left_wants or left_mem:
        parts = [f"{n} {label}{'' if n == 1 else 's'}" for n, label in ((left_rel, "relationship"), (left_wants, "wants record"), (left_mem, "memory record")) if n]
        findings.append({"level": "info", "title": "Leftovers from Sims who are gone", "count": left_rel + left_wants + left_mem,
                         "detail": "Found " + ", ".join(parts[:-1]) + (" and " if parts[1:] else "") + parts[-1] + " belonging to Sims who are no longer in the neighbourhood.",
                         "advice": "Usually harmless. These are typically left when Sims are removed outside the game.",
                         "names": []})

    # leftover character files
    orphans = [g for g in char_guids if g not in guid_to_inst]
    if orphans:
        findings.append({"level": "info", "title": "Spare character files", "count": len(orphans),
                         "detail": f"{len(orphans)} character file{'s have' if len(orphans) > 1 else ' has'} no Sim in the neighbourhood.",
                         "advice": "Usually harmless leftovers from Sims who were removed.",
                         "names": [_name(names, g) for g in orphans][:20]})

    # size
    if len(sims) > 1200:
        findings.append({"level": "info", "title": "A very big neighbourhood", "count": len(sims),
                         "detail": f"This neighbourhood has {len(sims)} Sims.",
                         "advice": "Very large neighbourhoods can make the game slower to load and save.",
                         "names": []})
    return findings


def check_location(location_path):
    """Problems with neighbourhood folders themselves (e.g. an empty Pleasantview folder)."""
    import discovery
    findings = []
    nb = os.path.join(location_path, "Neighborhoods")
    try:
        entries = sorted(os.scandir(nb), key=lambda e: e.name.lower())
    except OSError:
        return findings
    for e in entries:
        if not e.is_dir():
            continue
        try:
            files = os.listdir(e.path)
        except OSError:
            continue
        has_pkg = any(discovery.is_hood_file(f) for f in files)   # (the files are listed once: the empty-folder test needs them too)
        if not has_pkg and e.name.lower() not in ("tutorial",) and (os.path.isdir(os.path.join(e.path, "Characters")) or not files):
            premade = e.name.upper() in ("N001", "N002", "N003")   # a game neighbourhood you removed: worth knowing, not a problem
            findings.append({"level": "info" if premade else "warn", "title": f"Empty neighbourhood folder: {e.name}",
                             "detail": f"The folder {e.name} has no neighbourhood file in it.",
                             # Checked in game (2026-12-01): The Sims 2 doesn't set up one removed neighborhood again by
                             # itself (only a whole new Neighborhoods folder), so moving the folder away doesn't bring it back.
                             "advice": "If you don't play this neighbourhood, the empty folder does no harm. If it's one that came with "
                                       "the game (Pleasantview is N001, Strangetown N002, Veronaville N003) and you want it back, put it "
                                       "back from a backup: the game won't set up a single missing neighbourhood again by itself. "
                                       "(The Save check only looks: it never changes your files.)",
                             "names": []})
        elif has_pkg and not os.path.isdir(os.path.join(e.path, "Characters")):
            findings.append({"level": "warn", "title": f"Missing Characters folder: {e.name}",
                             "detail": f"The neighbourhood in {e.name} has no Characters folder.",
                             "advice": "The game keeps every Sim's character file there. Restore this neighbourhood from a backup if Sims are missing.",
                             "names": []})
    games = {}
    for e in entries:
        if e.is_dir() and e.name.lower() != "tutorial":   # the tutorial is never saved: it keeps the shipped version
            pkg = S.hood_file(e.path)
            try:
                who = _saved_by(pkg) if pkg else None
            except Exception:  # noqa: BLE001
                who = None
            if who:
                games.setdefault(who["game"], []).append(e.name)
    if len(games) > 1:
        main = max(games, key=lambda g: len(games[g]))
        odd = [f"{n} ({g})" for g, ns in games.items() if g != main for n in ns]
        findings.append({"level": "warn", "title": "Neighbourhoods last saved by different games",
                         "detail": f"Most neighbourhoods here were last saved by {main}, but " + ", ".join(odd) + ".",
                         "advice": "A neighbourhood copied in from another copy of the game can be missing that game's packs "
                                   "or custom content. If you moved it on purpose and it plays fine, there's nothing to do.",
                         "names": []})
    return findings


# ---------------------------------------------------------------- compare with the game's original
def _install_roots():
    """Every Sims 2 install on this PC: Ultimate Collection, Legacy Collection (Steam / EA app), disc."""
    import discovery
    return discovery.cached_installs()
_templates = {}
_templates_lock = __import__("threading").Lock()
_baseline_cache = {}


def _template_index(roots=None):
    """The game's original copies of its premade neighbourhoods in these installs (default every one):
    {folder: path, name: path}."""
    # keyed by the installs themselves, so a game found or gone since is looked at again (audit GH3)
    key = tuple(roots) if roots is not None else ("auto",) + tuple(_install_roots())
    with _templates_lock:
        if key not in _templates:
            if len(_templates) > 8:
                _templates.clear()
            _templates[key] = _find_templates(roots)
    return _templates[key]


def _own_roots(hood_dir):
    """The installs of a neighbourhood's own edition (its save folder is two folders up), so the Ultimate
    Collection's saves compare with its originals, not the Legacy Collection's."""
    import discovery
    location = discovery.user_dir_of(os.path.normpath(hood_dir))
    return discovery.own_installs(location, _install_roots())


def _find_templates(roots=None):
    # (D5: not hoodversions.find_maxis_originals, on purpose: this also takes NeighborhoodTemplate sub-neighbourhoods
    # and keys by name, first copy found, for the compare; that one wants whole neighbourhoods only, newest copy)
    _templates = {}
    import discovery
    for root in discovery.game_folders(_install_roots() if roots is None else roots):
        ts = discovery.tsdata_folders(root)   # each pack's TSData\Res holds them (7.33: not a search of every folder)
        for pattern in (("UserData", "Neighborhoods", "*", "*_Neighborhood.package"), ("NeighborhoodTemplate", "*", "*_Neighborhood.package")):
            pkgs = [p for t in ts for p in glob.glob(os.path.join(t, "Res", *pattern))]
            for pkg in pkgs or glob.glob(os.path.join(root, "**", *pattern), recursive=True):   # an odd layout: in full
                folder = os.path.dirname(pkg)
                _templates.setdefault("id:" + os.path.basename(folder).upper(), folder)
                name = S.neighborhood_name(pkg)
                if name:
                    _templates.setdefault("name:" + name.lower(), folder)
    return _templates


CANT_READ = {"level": "warn", "title": "The latest save can't be read", "names": [],
             "detail": "The neighbourhood file looks damaged or cut short.",
             "advice": "Don't save over it. See whether the game still opens it; if it doesn't, restore the neighbourhood from a "
                       "backup in Versions & backups."}


def unreadable(hood_dir):
    """(2364) The Save check of a neighbourhood whose newest save couldn't be read: that comes first, whatever else is found."""
    try:
        found = check_neighborhood(hood_dir)
    except Exception:  # noqa: BLE001
        found = []
    return [dict(CANT_READ)] + [f for f in found if f["title"] != "The neighbourhood file can't be opened"]


def unreadable_finding(folders):
    """(2364) The Save check's line for neighbourhoods never read even once, by folder: there's nothing else of them to show."""
    n = len(folders)
    return {"level": "warn", "title": f"{'A neighbourhood' if n == 1 else f'{n} neighbourhoods'} can't be read", "count": n,
            "detail": f"The neighbourhood file in {', '.join(folders[:8])} looks damaged, so {'it is' if n == 1 else 'they are'} missing from your list.",
            "advice": "See whether the game still opens it. If it doesn't, put back a copy of that folder if you have one.", "names": []}


def data_copy_finding(when):
    """Health check: the tracker's last daily copy of its own data failed SQLite's check (I-DB1)."""
    return {"level": "warn", "title": "A daily data copy failed its check",
            "count": 1, "when": when,
            "detail": "The newest daily copy of the tracker's data turned out to be damaged, so it "
                      "was set aside and the older copies were left in place.",
            "advice": "Your saves aren't affected. If this shows again tomorrow, the tracker's data itself may be "
                      "damaged: in Settings, put back one of the older daily data copies.",
            "names": []}


def time_mod_finding(names):
    """The Health check's line for a copy of the game with a known time mod (audit TM1; knownmods.py)."""
    return {"level": "info", "title": "A time mod is installed", "count": len(names),
            "detail": f"This game has {', '.join(names)}. Sims can age, have babies or change jobs while you're "
                      "playing another household or they're out on a community lot.",
            "advice": "Nothing to do. The tracker counts time Sims spend out with a community-time mod as their "
                      "household's own, and the Timeline says when a change may be the mod's doing.",
            "names": []}


def unread_findings(unread):
    """Health Check info for the records the last read had to leave out (an unusual or damaged save)."""
    if not unread:
        return []
    out = []
    sims, fams, parts = unread.get("sims") or 0, unread.get("households") or 0, unread.get("sections") or []
    if sims or fams:
        what = " and ".join(x for x in (f"{sims} Sim{'s' if sims != 1 else ''}" if sims else "",
                                         f"{fams} household{'s' if fams != 1 else ''}" if fams else "") if x)
        out.append({"level": "info", "title": "Some Sims or households couldn't be read",
                    "detail": f"{what} couldn't be read. The rest of the neighbourhood is fine.",
                    "advice": "This can happen with a damaged save or one changed by a mod. Playing and saving in the game "
                              "often fixes it; if not, the tracker leaves those out.", "names": []})
    if parts:
        out.append({"level": "info", "title": "Some details couldn't be read",
                    "detail": "Left out this time: " + ", ".join(parts) + ".",
                    "advice": "Everything else was read as usual. The tracker tries again at the next save.", "names": []})
    return out


def _sim_guids(hood_dir):
    """The GUIDs of every Sim record in a neighbourhood file (empty if it can't be read)."""
    out = set()
    try:
        p = open_cached(S.hood_file(hood_dir))
        for e in p.of_type(S.T_SDSC):
            try:
                d = p.data(e)
                g = S._sim_guid(d, S._u32(d, 4), {})
            except Exception:  # noqa: BLE001
                continue
            if g is not None:
                out.add(g)
    except Exception:  # noqa: BLE001
        pass
    return out


def _household_guids(hood_dir):
    """The GUIDs of the Sims living in a household with a home (not townies, NPCs or the packs' added pools)."""
    out = set()
    try:
        p = open_cached(S.hood_file(hood_dir))
        for e in p.of_type(S.T_FAMI):
            try:
                d = p.data(e)
                if d[:4] != b"IMAF" or not 0 < e[2] < 0x7000 or not S._u32(d, 0x0C):
                    continue
                ver, o = S._u32(d, 4), 0x10
                o += 4 if ver >= 0x4F else 0
                o += 4 if ver >= 0x55 else 0
                out.update(S._u32(d, o + 20 + 4 * k) for k in range(min(S._u32(d, o + 16), 64)))
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    return out


_same_cache = {}   # (hood file stamp, template folder) -> is the neighbourhood a copy of it


def _copy_of(hood_dir, tpl):
    """Is this neighbourhood, found only by its name, really a copy of the game's own? Most Sims living in its
    households must come from it (townies don't count: every expansion pack adds its own to each neighbourhood). A
    neighbourhood made by someone else under a premade's name (Uber-Megahood is "Pleasantview" with every other
    premade's families added) isn't the game's copy, so it has no "since new"."""
    f = S.hood_file(hood_dir)
    try:
        st = os.stat(f)
        key = (os.path.normcase(f), st.st_mtime_ns, st.st_size, tpl)
    except (OSError, TypeError):
        return False
    if key not in _same_cache:
        if len(_same_cache) > 50:
            _same_cache.clear()
        mine, theirs = _household_guids(hood_dir), _sim_guids(tpl)
        _same_cache[key] = bool(mine and theirs) and len(mine & theirs) * 2 >= len(mine)
    return _same_cache[key]


def template_for(hood_dir, name=None):
    """The game's own original copy of this neighbourhood (its folder), or None for one the player made."""
    idx = _template_index(_own_roots(hood_dir))
    folder = os.path.basename(os.path.normpath(hood_dir)).upper()
    tpl = idx.get("id:" + folder)
    # (244: the game's Tutorial has no name of its own, so both it and the player's copy go by their folder's)
    if tpl and name and (S.neighborhood_name(S.hood_file(tpl)) or os.path.basename(tpl)) != name:
        tpl = None  # same folder id but a different neighborhood (custom or replaced)
    if not tpl and name:   # in another folder: only if it really is that premade, not one named after it
        tpl = idx.get("name:" + name.lower())
        if tpl and not _copy_of(hood_dir, tpl):
            tpl = None
    if not tpl or os.path.normcase(os.path.abspath(tpl)) == os.path.normcase(os.path.abspath(hood_dir)):
        return None
    return tpl


def check_with_baseline(hood_dir, name=None):
    """Findings for a neighbourhood, marking anything the game's own original copy
    already had as "came with the game" (EA's premades ship with some leftovers)."""
    findings = check_neighborhood(hood_dir)
    tpl = template_for(hood_dir, name)
    if not tpl:
        return findings
    if tpl not in _baseline_cache:
        if len(_baseline_cache) > 100:
            _baseline_cache.clear()
        try:
            _baseline_cache[tpl] = {f["title"]: f.get("count", 1) for f in check_neighborhood(tpl)}
        except Exception:  # noqa: BLE001
            _baseline_cache[tpl] = {}
    base = _baseline_cache[tpl]
    for f in findings:
        had = base.get(f["title"])
        if had is None:
            continue
        if f.get("count", 1) <= had:
            f["level"] = "info"
            f["shipped"] = True
            f["advice"] = ("The game's own copy of this neighbourhood already has this, so it came with the game and "
                           "isn't something you did. It's normal and safe to ignore.")
        else:
            f["detail"] += f" (The game's original copy has {had}; this one has {f.get('count')}.)"
    return findings
