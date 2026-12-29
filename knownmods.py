"""Mods the tracker knows by their contents (audit TM1): the one place that recognises a mod from what's inside its
files, never from a file name, so a renamed or merged copy is still known.

Each entry says how to spot the mod (object GUIDs, or resource keys only it has), which of the game's own resources
it changes (to tell when a copy of the game doesn't have them: made for a pack that copy doesn't have), which other
mods do the same job (two of them can't both work), and plain words for the custom content check. Time mods change
what the tracker sees in saves, so `time_mod` marks them: the tracker reads such a copy's saves a little differently
(see db.py's away-from-home rules).

Decoded on 3 Dec 2026 from the mods themselves (Mod The Sims and the creators' own pages), read in memory only:
- Nopke's Community Time (core + config): its token object 0x008ED409, its own group 0x7F67E299;
- CJH's Community Time (stand-alone): its token object 0xEC191A3C;
- LD's TimeSync with CJ's Smarter EP Check and the season-sync and anti-late tokens.
Other mods (Part 3's game fixes) add entries here instead of keeping a list of their own. No mod code is ever run.

Read on 28 Dec 2026 (names and IDs only; never kept with the tracker or put in a game):
- Story Progression by LazyDuchess (the author's own link, the 29 Jan 2023 beta): 26 packages, known by its modules'
  own objects; its shared files by theirs and by the behaviours in their own group 0x7F00B9E6. TimeSync and Smarter EP
  Check come with it and were known already. Its small extras (no pop-ups, visitor and apartment fixes) only change
  behaviours of the game's, so they show as ordinary files;
- Visit Other Sims by CJH (Chris Hatch; a copy someone else uploaded, as its own site has gone): its token object
  0x0055FD72 and the address behaviour only it has.

Read on 12 Dec 2026 (owner's yes, file by file; each read once in memory and never kept, so only the hashes below are):
- Sim Shadow Fix by Nopke (Mod The Sims d/569585, 2 Jan 2025 upload): one material shader in each of its four shades;
- Abduction Reaction Fix by kestrellyn (Mod The Sims d/634378, 25 Oct 2019): a tree table and two behaviours, in two
  versions that differ in one behaviour;
- Visible Hood FX 2.1.0 by spockthewok (its GitHub release, 24 Nov 2026): the optional shaders that go with its program
  file next to the game (gamemods.PLUGINS knows that file), in three sets.
"Variants" hashes are read_package's: the first 24 hex digits of BLAKE2b over each part's stored bytes, so a copy
that's been re-saved by a tool that packs parts differently isn't recognised (it then shows as an ordinary file).
"""
MATSHAD = 0xCD7FE87A          # a material shader (ccscan.read_package keeps each one's key and hash)
EVERY = ("legacy", "ultimate", "disc")
EDITION_WORDS = {"legacy": "the Legacy Collection", "ultimate": "the Ultimate Collection", "disc": "disc copies"}
BHAV, BCON = 0x42484156, 0x42434F4E

# How to spot each part: "guids" are OBJD GUIDs (offset 0x5C), "keys" are (type, group, instance) only that part has,
# "keys_most" game resources it changes, of which a file must have at least four in five (a mod with none of its own).
# "changes" are the game's own resources it replaces (checked against the Legacy Collection with every pack: the rest
# of each mod's resources in the game's groups are new ones), with a few words when one belongs to a single pack.
KNOWN = [
    {"id": "nopke_ct", "name": "Community Time by Nopke", "kind": "time mod", "time_mod": True, "job": "community time",
     "guids": {0x008ED409}, "keys": {(BHAV, 0x7F67E299, 0x1001)},
     "changes": {(BHAV, 0x7F4EA230, 0x203B): "", (BHAV, 0x7F4EA230, 0x2062): "", (BHAV, 0x7F4EA230, 0x20EC): "",
                 (BHAV, 0x7F4EA230, 0x2178): ""},
     "what": "Time spent on community lots counts: Sims come home at the hour they left the community lot, not the hour they left home.",
     "tracker": "Sims away from home carry its token in the save. The tracker uses it so ageing or a baby while they were out isn't put down to a story mod, and counts that time towards their household's days."},
    {"id": "nopke_ct_config", "name": "Community Time settings by Nopke", "kind": "time mod settings", "part_of": "nopke_ct",
     "keys": {(BCON, 0x7F67E299, 0x1001)},
     "what": "The settings file for Nopke's Community Time.",
     "tracker": "Nothing to do: it's only read by Nopke's Community Time."},
    {"id": "cjh_ct", "name": "Community Time by CJH (stand-alone)", "kind": "time mod", "time_mod": True, "job": "community time",
     "guids": {0xEC191A3C}, "keys": {(BHAV, 0x7F4EA230, 0x2222)},
     "changes": {(BHAV, 0x7F4EA230, 0x203B): "", (BHAV, 0x7F4EA230, 0x2031): "", (BHAV, 0x7F4EA230, 0x205B): "",
                 (BHAV, 0x7F4EA230, 0x2158): "", (BHAV, 0x7F4EA230, 0x21C4): ""},
     "what": "Time spent on community lots counts: Sims come home at the hour they left the community lot, not the hour they left home.",
     "tracker": "Sims away from home carry its token in the save. The tracker uses it so ageing or a baby while they were out isn't put down to a story mod, and counts that time towards their household's days."},
    {"id": "ld_timesync", "name": "TimeSync by LD", "kind": "time mod", "time_mod": True, "timesync": True,
     "guids": {0x8BBCB737, 0x0BAD7310, 0xA0511C3C, 0x6DD03315, 0x500D3795},
     "changes": {**{(BHAV, 0x7F8F4EB6, i): "" for i in (0x2001, 0x2009, 0x200E, 0x201C, 0x2028, 0x2075, 0x2099)},
                 **{(BHAV, 0x7FBE051B, i): "" for i in (0x200A, 0x200B, 0x201A, 0x2049)},
                 (BHAV, 0x7F2DCBC6, 0x1001): "", (BHAV, 0x7F647BAD, 0x1001): "", (BHAV, 0x7FD46CD0, 0x0634): ""},
     "needs": ["cj_ep_check"],
     "what": "Keeps the time, date, season and weather the same on every lot. Sims who miss work while you play another household are paid or docked, can take time off, and can be fired.",
     "tracker": "A job lost or a jump in money while the household wasn't being played may be TimeSync's doing: the Timeline says so."},
    {"id": "ld_timesync_season", "name": "TimeSync's season sync token", "kind": "time mod part", "part_of": "ld_timesync",
     "guids": {0x98E62FA5},
     "what": "Keeps seasons in step between lots, for TimeSync.", "tracker": "Nothing to do."},
    {"id": "ld_timesync_antilate", "name": "TimeSync's anti-late token", "kind": "time mod part", "part_of": "ld_timesync",
     "guids": {0xF42AC646},
     "what": "Stops Sims being marked late for work after a lot loads, for TimeSync.", "tracker": "Nothing to do."},
    {"id": "cj_ep_check", "name": "Smarter EP Check by CJ", "kind": "game fix", "keys": {(BHAV, 0x7FD46CD0, 0x0808)},
     "what": "Makes the game's check for which packs are installed work with any set of packs. TimeSync comes with it.",
     "tracker": "Nothing to do."},
    # MogHughson's "Apartments and Shopping, on the same Lot!" (2009-06-15; read 3 Dec 2026 from Mod The Sims, d/352602):
    # 15 changed behaviours of community objects, none of its own, so it's known by most of those together.
    {"id": "mog_apt_shop", "name": "Apartments and Shopping on the Same Lot by MogHughson", "kind": "gameplay mod",
     "keys_most": {(BHAV, g, i) for g, i in ((0x7F35AEAD, 0x1001), (0x7F35AEAD, 0x1002), (0x7F2C536A, 0x1001),
                                             (0x7F2C536A, 0x1002), (0x7FE10572, 0x200F), (0x7FA083E3, 0x2001),
                                             (0x7FA083E3, 0x2022), (0x7FE94D23, 0x1001), (0x7FA77411, 0x100D),
                                             (0x7F157590, 0x1001), (0x7F157590, 0x1002), (0x7FDFFE55, 0x20A4),
                                             (0x7F67FE05, 0x2026), (0x7F67FE05, 0x2035), (0x7F2C2FB1, 0x100D))},
     "what": "Lets shop objects such as cash registers and clothes racks work on apartment lots, with their staff.",
     "tracker": "Nothing to do: the lot stays an apartment lot in the save, and the tracker shows it that way."},
    {"id": "ld_story", "name": "Story Progression by LazyDuchess", "kind": "gameplay mod",
     "guids": {0xE68A85BC, 0xB5A19FED, 0x0F33667C, 0xC3BB5F82,       # ageing, pregnancies in progress and holidays
               0x7686F286, 0x58F49664, 0x4A92FE87, 0xCD4F5FFD,       # newborn calls, alien pregnancies
               0xBB8B9347, 0xE7F1C134, 0xF8EE81FB, 0xF0826F9F,       # aspiration, gender preference, motives
               0xE535A5B6, 0x651E1138, 0x8E1E5742, 0xC7F5A2E8, 0x6E10416A,   # jobs, pet adoption
               0x48515AB3, 0x5736D17F, 0xDBAAA723, 0xCA12F1CF,       # pregnancies
               0xB2598E3C, 0x48EFAAD0, 0x02BCEC43, 0x3209F3B1, 0x6EF3E455,   # relationships
               0x3424F37E, 0xA8AB8E27,                               # university
               0xA193075A, 0x0A6384D7, 0xAA1C126A, 0xFB69698A, 0xAAEB0D88, 0xA272BB7E},   # travel
     "needs": ["ld_story_common", "ld_timesync"],
     "what": "Sims you aren't playing carry on with their lives. Each of its files adds a part: ageing, jobs, relationships, "
             "pregnancies, pets, university, or visits to other Sims.",
     "tracker": "The Timeline marks what changed while nobody was playing a household, and the Save check has a switch for "
                "leaving births there out of challenge scores."},
    {"id": "ld_story_common", "name": "Story Progression's shared files", "kind": "gameplay mod part", "part_of": "ld_story",
     "guids": {0x0A55DFC3, 0xD2F4C88F, 0x22339B7C, 0xF949432F, 0xE90D9275, 0x3AA5C6EB, 0x3E617A44, 0xC593ADB2,
               0xA7C8E9B7, 0x7E9A9CD0, 0xBBCF94A4, 0xA3DA0BB2, 0xB0AB55C9, 0xEAF94E6D, 0xA8C6A2CD, 0x1C9D3A55},
     "keys": {(BHAV, 0x7F00B9E6, 0x2000), (BHAV, 0x7F00B9E6, 0x2004)}, "plural": True,
     "what": "What Story Progression's parts share, and its settings menu.", "tracker": "Nothing to do."},
    {"id": "cjh_visit", "name": "Visit Other Sims by CJH", "kind": "gameplay mod",
     "guids": {0x0055FD72}, "keys": {(BHAV, 0x7F4EA230, 0x230D)},
     "changes": {**{(BHAV, 0x7F4EA230, i): "" for i in (
                     0x202B, 0x2046, 0x205A, 0x206A, 0x206D, 0x2072, 0x207A, 0x207C, 0x207D, 0x2091, 0x2099, 0x209A, 0x209F,
                     0x20A0, 0x20A9, 0x20AB, 0x20AF, 0x20B0, 0x20DC, 0x20DD, 0x20DE, 0x20F8, 0x2103, 0x210C, 0x210E, 0x214B,
                     0x214D, 0x2175, 0x21BD, 0x21D2, 0x21D4)},
                 **{(BHAV, 0x7F0136DC, i): "" for i in (0x2014, 0x2016, 0x2025, 0x2028)},
                 (BHAV, 0x7F805A61, 0x1000): "", (BHAV, 0x7F8F4EB6, 0x2009): ""},
     "what": "Lets a household drive to another household's home and visit. Its maker's site has gone, so only copies other "
             "people uploaded are left.",
     "tracker": "With the Live link in, the household you were playing counts as played, not the one whose home it was."},
    # Recommended fixes (gamemods.RECOMMENDED) in Downloads, known by their exact parts (I-GF2), and the editions each
    # suits (I-CC9: the masterlist says to skip Sim Shadow Fix "if playing with DXVK or Legacy Edition").
    {"id": "nopke_shadow", "name": "Sim Shadow Fix by Nopke", "kind": "game fix", "recommended": "shadow",
     "editions": ("ultimate", "disc"), "one_choice": True,
     "variants": {"Maxis match": {"a77a7c8b84a879f161f7d655"}, "dark": {"0d1aeb2eff049c1eafac8c99"},
                  "medium": {"cdd00c56bea7331d05ac832c"}, "light": {"47d4288038e36965cc341442"}},
     "what": "Sims' and pets' shadows indoors show properly on newer graphics cards, instead of as black boxes.",
     "not_for": {"legacy": "The Legacy Collection doesn't need it: its shadows already show properly. It replaces the game's "
                           "own shadow shader, so you get its shadows instead of the game's."},
     "action_not_for": "Nothing has to change. Put it aside (with the game closed) if you'd rather have the game's own shadows.",
     "tracker": "Nothing to do."},
    {"id": "kestrellyn_abduction", "name": "Abduction Reaction Fix by kestrellyn", "kind": "game fix", "recommended": "abduction",
     "editions": EVERY, "one_choice": True,
     "variants": {"everyone awake comes to watch": {"627e5c9c1ae9973aaafc48a0", "74b610f2c51607d10aa3d17e", "d69dd149fdd2d1b697458921"},
                  "Sims who are awake finish what they're doing": {"627e5c9c1ae9973aaafc48a0", "ede7fc19721c326ae23548f5",
                                                                  "d69dd149fdd2d1b697458921"}},
     "what": "After an alien abduction the household isn't woken and left standing about: Sims who are awake go to the "
             "telescope, and sleepers stay asleep.",
     "tracker": "Nothing to do."},
    # Visible Hood FX (gameplay mods by name) is a program file next to the game (gamemods.PLUGINS "vhfx"); these are
    # its optional shaders: an edited lot edge shader so its decals don't draw over roads. One set, by the sky mod used.
    {"id": "spock_vhfx_shaders", "name": "Visible Hood FX shaders by spockthewok", "kind": "gameplay mod part",
     "editions": ("ultimate", "disc"), "one_choice": True, "program": "vhfx", "program_file": "TS2VisibleHoodFX.asi",
     "variants": {"for the game's own sky": {"fd215b1fa27bdd195823a1e7", "2e6cbe873fb36e9312ec01e1"},
                  "for Sky Fix": {"38fee6157429a3e1e8638049", "c8ff143240e1151681d967a6"},
                  "for Dreadpirate's shader fixes": {"1a3a6d6535e95e036cc446a3", "c8ff143240e1151681d967a6"}},
     "what": "Optional shaders for Visible Hood FX, which shows the neighbourhood's bridges, effects and decals around a lot. "
             "They stop its decals drawing over roads.",
     "plural": True,
     "not_for": {"legacy": "Its program file doesn't work on the Legacy Collection, so these shaders do nothing useful here."},
     "action_not_for": "Put them aside, with the game closed.",
     "tracker": "Nothing to do."},
]
BY_ID = {m["id"]: m for m in KNOWN}

# The away-from-home tokens Sims carry while a community-time mod has them out (TM2): GUID -> mod id.
AWAY_TOKENS = {0x008ED409: "nopke_ct", 0xEC191A3C: "cjh_ct"}
# TimeSync's own tokens on a Sim: proof it's in that copy even without a custom content check (TM6).
TIMESYNC_TOKENS = {0x6DD03315, 0x500D3795, 0x98E62FA5, 0xF42AC646}


def _variants(m, digests):
    """Which of a mod's versions one file holds: ([versions it holds whole], edited) where edited means it holds at
    least half of some version's parts but no version whole (an edited copy, or one put together from two)."""
    whole, half = [], False
    for name, parts in m.get("variants", {}).items():
        n = len(parts & digests)
        if n == len(parts):
            whole.append(name)
        elif n * 2 >= len(parts) and n >= 2:   # (end plan 1.4: one shared part of a two-part set isn't a copy)
            half = True
    return whole, half and not whole


def _split(m, files, hit, versions, edited):
    """Versions of `m` no single file holds whole but several files do together (a set split over two files):
    each of those files is counted as holding that version, and none of them as an edited copy."""
    for name, parts in m["variants"].items():
        if any(name in v for v in versions.values()):
            continue
        holders = {f: parts & (rec[2] if len(rec) > 2 else set()) for f, rec in files.items()}
        holders = {f: d for f, d in holders.items() if d}
        if len(holders) < 2 or set().union(*holders.values()) != parts:
            continue
        for f in sorted(holders):
            if f not in hit:
                hit.append(f)
            if name not in versions.setdefault(f, []):
                versions[f].append(name)
            if f in edited:
                edited.remove(f)


def find(files, game=None, copy=None):
    """The known mods in a Downloads folder. `files` is {file: (behaviour keys {(type, group, instance)}, object GUIDs
    [, part hashes])} for every package the scan read; `game` a ready ccscan.GameIndex (or None); `copy` what's known
    about the copy of the game: {"edition": "legacy" | "ultimate" | "disc" | other, "programs": {gamemods.PLUGINS ids
    next to the game} or None when the program folder wasn't found}. Returns one entry per known mod found:
    {id, name, kind, files, time_mod, job, missing (game parts it changes that this copy hasn't got), lacking (parts it
    comes with that aren't there), alone (a settings file without its mod), versions ({file: [versions]}), edited
    (files holding an edited copy), other_edition (this copy's edition, when the mod isn't made for it), no_program
    (its program file isn't next to the game)}."""
    copy = copy or {}
    edition = copy.get("edition")
    out = []
    for m in KNOWN:
        hit, versions, edited = [], {}, []
        for f, rec in files.items():
            keys, guids = rec[0], rec[1]
            digests = rec[2] if len(rec) > 2 else set()
            if m.get("variants"):
                whole, half = _variants(m, digests)
                if whole or half:
                    hit.append(f)
                    versions[f] = whole
                    if half:
                        edited.append(f)
                continue
            if ((m.get("guids") and guids & m["guids"]) or (m.get("keys") and keys & m["keys"])
                    or (m.get("keys_most") and len(keys & m["keys_most"]) * 5 >= len(m["keys_most"]) * 4)):
                hit.append(f)
        if m.get("variants"):   # (phase 4c) a version split over several files, each holding some of its parts
            _split(m, files, hit, versions, edited)
        if not hit:
            continue
        e = {"id": m["id"], "name": m["name"], "kind": m["kind"], "files": hit, "time_mod": bool(m.get("time_mod")),
             "timesync": bool(m.get("timesync")), "job": m.get("job", ""), "missing": [], "missing_named": [], "lacking": [],
             "alone": False, "versions": versions, "edited": edited, "other_edition": None, "no_program": False}
        if game is not None and getattr(game, "behaviour", None) is not None:
            gone = [(g, i, what) for (t, g, i), what in m.get("changes", {}).items() if not game.changes(t, g, i)]
            e["missing"] = ["%08X-%04X" % (g, i) for g, i, _ in gone]
            e["missing_named"] = [what for _, _, what in gone if what]
        if edition in EVERY and m.get("editions") and edition not in m["editions"]:
            e["other_edition"] = edition
        elif m.get("program") and copy.get("programs") is not None and m["program"] not in copy["programs"]:
            e["no_program"] = True
        out.append(e)
    found = {e["id"] for e in out}
    for e in out:
        m = BY_ID[e["id"]]
        e["lacking"] = [BY_ID[n]["name"] for n in m.get("needs", []) if n not in found]
        e["alone"] = bool(m.get("part_of")) and m["part_of"] not in found
    return out


def _editions(eds):
    words = [EDITION_WORDS[x] for x in EVERY if x in eds]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def findings(known, order):
    """The custom content check's findings for the known mods: (kind, level, files, detail, what, extra) tuples.
    `order` is {file: load position}. Two mods doing the same job make one problem; each mod gets an info line."""
    out = []
    jobs = {}
    for e in known:
        if e["job"]:
            jobs.setdefault(e["job"], []).append(e)
    for job, mods in jobs.items():
        if len(mods) > 1:
            files = sorted({f for e in mods for f in e["files"]}, key=lambda f: order.get(f, 0))
            last = max(mods, key=lambda e: max(order.get(f, 0) for f in e["files"]))
            out.append(("same_job", "problem", files,
                        f"{' and '.join(e['name'] for e in mods)} do the same job ({job}), so they can't both work: you probably get {last['name']}, "
                        "and the two together can leave Sims stuck or travelling at the wrong time.",
                        "Load last picks which one you get, but the two together can still cause trouble, so put the other's files aside "
                        "(with the game closed).", {"items": [e["name"] for e in mods]}))
    for e in known:
        m = BY_ID[e["id"]]
        if e["alone"]:
            out.append(("known_part", "note", e["files"], f"{e['name']} {'are' if m.get('plural') else 'is'} here, but not {BY_ID[m['part_of']]['name']} itself, so {'they do' if m.get('plural') else 'it does'} nothing.",
                        f"Add {BY_ID[m['part_of']]['name']}, or remove {'these files' if len(e['files']) > 1 else 'this file'}.", {}))
            continue
        if e["lacking"]:
            out.append(("known_part", "note", e["files"], f"{e['name']} usually comes with {' and '.join(e['lacking'])}, which {'aren' if len(e['lacking']) > 1 else 'isn'}'t in Downloads.",
                        "It may still work, but it was made to be used with it: add it back from the same download if things go wrong.", {}))
        if e.get("other_edition"):
            out.append(("other_edition", "note", e["files"],
                        f"{e['name']} {'are' if m.get('plural') else 'is'} made for {_editions(m['editions'])}, and this copy is {EDITION_WORDS[e['other_edition']]}. "
                        + m.get("not_for", {}).get(e["other_edition"], ""), m.get("action_not_for", "Put it aside, with the game closed."), {}))
        elif e.get("no_program"):
            out.append(("known_part", "note", e["files"],
                        f"{e['name']} are here, but its program file ({m['program_file']}) isn't next to the game, so they do nothing useful.",
                        f"Add {m['program_file']} from the same download next to the game (Game mods in Live lists what's there), "
                        "or put these aside.", {}))
        vers = e.get("versions") or {}
        chosen = sorted({v for f in e["files"] for v in vers.get(f, [])})
        if m.get("one_choice") and len(chosen) > 1:
            files = sorted(e["files"], key=lambda f: order.get(f, 0))
            last = next((vers[f][-1] for f in reversed(files) if vers.get(f)), chosen[-1])
            out.append(("known_choice", "note", files,
                        f"{len(chosen)} versions of {e['name']} are in Downloads ({', '.join(chosen)}), and only one can work: "
                        f"you get “{last}”, the one the game reads last.",
                        "Keep the one you want and put the others aside, with the game closed.",
                        {"items": [f"{', '.join(vers.get(f) or ['edited copy'])}: {f}" for f in files][:12]}))
        if e.get("edited"):
            out.append(("known_part", "note", e["edited"],
                        f"This looks like an edited copy of {e['name']}: it has most of its parts, but not all of them as they came.",
                        "If the fix doesn't seem to work, download it again from its own page.", {}))
        if m.get("part_of"):
            continue
        detail = f"{e['name']}" + (f" ({', '.join(chosen)})" if len(chosen) == 1 else "") + f": {m['what']}"
        if e["missing"]:
            named = e.get("missing_named") or []
            n = len(e["missing"])
            detail += (f" {n} of the game parts it changes {'aren' if n > 1 else 'isn'}'t in this copy"
                       + (f" ({', '.join(named)})" if named else "") + ", so it was made for a pack this copy doesn't have. That part of it does nothing here.")
        out.append(("known_mod", "info", e["files"], detail, m["tracker"], {"items": ["Game part " + x for x in e["missing"][:12]]} if e["missing"] else {}))
    return out
