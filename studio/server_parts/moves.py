# Sims 2 Tracker Studio's server: animations: the game's moves, carrying children and pets, dances, Sims at another age.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# ---------------------------------------------------------------- poses, dances and moves (step 7)
# The game's own animations, offered in three menus: each family a group, by the adults' names ("a-..."); a Sim of
# another age gets their own age's copy where the game has one (face3d.anim_names: teens and elders the adults').
# Loops and single poses only: the clips that start or stop one ("-start", "-stop", "-trans...") are left out.
MOVE_FAMILIES = [("poses", "Photo booth", r"a-photobooth-pose-(.+)"), ("poses", "Camera poses", r"a-camerapose-(.+)"),
                 ("poses", "Create-a-Sim", r"a-uipose-(.+)"), ("poses", "Dance practice", r"a-signatureidle-hobby-dance-practiceposes-?(.*)"),
                 ("dances", "On the spot", r"a-dance-(?:inplace-)?(.+)"), ("dances", "Goofy", r"a-solodance-goofy-(.+)"),
                 ("dances", "Rave", r"a-solodance-rave-(.+)"), ("dances", "Slap dance", r"a-slapdance-?(.*)"),
                 ("dances", "Fire dance", r"a-firedance-perform-sim-(.+)"),
                 # (8.47) the two line dances and tai chi, which children have too, and children's and toddlers' own dances
                 ("dances", "Smustle", r"a-smustle-(.+)"), ("dances", "Hula", r"a-hula-(.+)"), ("moves", "Tai chi", r"a-taichi-(.+)"),
                 ("dances", "Children's dances", r"c-solodance-(?!trans)(.+)"), ("dances", "Toddlers' dances", r"p-solodance-floor-(?!st(?:art|op)dance)(.+)"),
                 ("moves", "Cheering", r"a-react-cheer-(.+)-standing"), ("moves", "Reactions", r"a-react-(?!cheer)(.+)-standing(?:fullbody)?")]
_SKIP_CLIP = re.compile(r"-(start|stop)\b|-trans|-(start|stop)\d|tile2tile|-turn-|learningsim|-teach")
MOVES_FORMAT = 1


def _move_files(planner):
    """{animation name: (package, offset, size, compressed)} of every animation in MOVE_FAMILIES, at any age letter,
    found once in the same packages as face3d's body poses and kept in <data>/studio/moves.json (as _use_files)."""
    rx = re.compile("|".join("(?:%s)" % f[2].replace("a-", "[pctae]-", 1) for f in MOVE_FAMILIES))
    return _anim_index(planner, rx, "_moves", "moves.json", MOVES_FORMAT)


def _anim_index(planner, rx, key, filename, fmt):
    """(0.36: _move_files' search for any set of names) {animation name: (package, offset, size, compressed)} of every
    animation whose name (without "_anim") fully matches rx, kept with the planner and in <data>/studio/<filename>."""
    cache = _cache(planner)
    if key in cache:
        return cache[key]
    import face3d
    idx = planner.install.idx
    pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"(sims0|objects\d)", os.path.basename(p).lower())]
    sig = [fmt, hashlib.sha256(rx.pattern.encode()).hexdigest()[:16], face3d.Install._sig(pkgs)]
    obj = getattr(planner, "objects_file", None)
    path = os.path.join(os.path.dirname(obj), "studio", filename) if obj else None
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict) and saved.get("sig") == sig and isinstance(saved.get("index"), dict):
            out = {}
            for n, v in saved["index"].items():
                if (not isinstance(n, str) or not rx.fullmatch(n[:-5]) or not isinstance(v, list) or len(v) != 4
                        or not all(type(x) is int for x in v[:3]) or not 0 <= v[0] < len(pkgs) or v[1] < 0 or not 0 < v[2] <= 1 << 22):
                    raise ValueError("bad entry")
                out[n] = (pkgs[v[0]], *v[1:])
            cache[key] = out
            return out
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    out, whole = {}, True
    for p in pkgs:
        try:
            with safefile.open_shared(p) as fh:
                total = os.fstat(fh.fileno()).st_size
                for t, g, i, i2, off, size, comp in face3d._package_index(p):
                    if t != face3d.T_ANIM or size > 1 << 22:
                        continue
                    name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                    if name and name.endswith("_anim") and rx.fullmatch(name[:-5]):
                        out.setdefault(name, (p, off, size, comp))
        except (OSError, ValueError, struct.error):
            whole = False
            continue
    cache[key] = out
    if path and whole:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            at = {p: k for k, p in enumerate(pkgs)}
            safefile.write_json(path, {"sig": sig, "index": {n: [at[v[0]]] + list(v[1:]) for n, v in out.items()}})
        except OSError:
            pass
    return out


# Movement names: whole tokens put in plain words, then the rest split from a list of movement words (longest
# first; a stretch not on it stays whole). The game's spelling slips ("breatehloop", "morrocan") are its own.
MOVE_TOKENS = {"loopbreathe": "", "breatheloop": "", "breatehloop": "", "breathe": "", "loop": "", "inplace": "", "standingfullbody": "",
               "fullbody": "", "beg": "easy", "med": "medium", "dif": "hard", "layonfloor": "lying on the floor",
               "sitcrossleg": "sitting cross-legged", "rawkon": "rock on", "mooseears": "moose ears", "crazyarms": "crazy arms",
               "normal": "normal", "goofy": "goofy", "romantic": "romantic", "vampire": "vampire", "werewolf": "werewolf",
               "transatob": "", "transbtoa": "", "trans": "", "armswingdance": "arm swing", "hipshift": "hip shift",
               "mid": "medium", "loopgiddyup": "giddy up", "loopthriller": "thriller", "loopsnakebooty": "snake", "looplook": "look",
               "sidetosidewobble": "side to side", "headbangintense": "headbang, hard", "headbanglight": "headbang, light", "doublebounce": "double bounce",
               "turn180": "turn round", "turnleft": "turn left", "turnright": "turn right"}
MOVE_WORDS = sorted(set("""arm arms body bounce booty clap confused cross crazy double down ears fall fist floor flow foot hand hands
head hip hop kick lay lean leg legs moose muscle peace point pointy pump punch rock roll shake shift shoulder shoulders side
sit slide spin step sway swing touch turn twist up weight woohoo base bob high low medium catcall raspberry thumbs sob wail
admire annoyed sigh drop cry boo whistle wolf swoon languish hey you clear throat half above center dance hula slap
confusion embarrassed giggle laugh point scratch sniff stretch yawn angry happy sad shocked surprised hello wave wink
aspiration romance fist pump air guitar hips pose werewolf bop wiggle jump around reach""".split()), key=len, reverse=True)


def _move_words(tok):
    out, i, odd = [], 0, ""
    while i < len(tok):
        w = next((w for w in MOVE_WORDS if tok.startswith(w, i)), None)
        if w:
            if odd:
                out.append(odd); odd = ""
            out.append(w); i += len(w)
        elif tok[i].isdigit():
            if odd:
                out.append(odd); odd = ""
            j = i
            while j < len(tok) and tok[j].isdigit():
                j += 1
            out.append(str(int(tok[i:j]))); i = j
        else:
            odd += tok[i]; i += 1
    if odd:
        out.append(odd)
    return " ".join(out)


def _move_label(rest, group):
    """'goofy-01' -> 'Goofy 1', 'dif-posabodyroll' -> 'Hard: body roll': the game's name in plain words."""
    if group in ("Smustle", "Hula", "Slap dance", "Tai chi"):   # (8.47) the ones Sims learn: how well they do each part is in its name
        m = re.fullmatch(r"(?:(confused)loop|loop)([a-d]|[a-z]+?)(?:-(low|mid|med|high))?", rest or "")
        if m and m.group(1):
            return "Getting it wrong, %s" % m.group(2).upper()
        if m:
            part = "Part " + m.group(2).upper() if len(m.group(2)) == 1 else MOVE_TOKENS.get("loop" + m.group(2), _move_words(m.group(2))).capitalize()
            return part + {"low": ", learning", "mid": ", fairly well", "med": ", fairly well"}.get(m.group(3), ", well")
        if (rest or "").startswith("breathe"):
            return "Ready to start"
    out, where = [], ""
    for tok in re.split(r"[-_]+", rest or ""):
        tok = MOVE_TOKENS.get(tok, tok)
        if re.fullmatch(r"pos[abc].+", tok):   # (a rave move from one of its three starting positions: said after it)
            where, tok = tok[3], tok[4:]
        if tok.startswith("loop") and len(tok) > 4:
            tok = tok[4:]
        tok = re.sub(r"(?<=.)loop([a-d])$", r" \1", tok)   # ("confusedloopa": the slap dance's confused part A)
        tok = tok.replace("bdance", "breakdance ")
        tok = tok.replace("shouldershake", "shoulder shake").replace("switchplaces", "switch places")   # (1.00: not "shoulders hake")
        if tok:
            out.append(tok if " " in tok else _move_words(tok))
    text = " ".join(out).strip()
    if re.fullmatch(r"\d+", text):
        text = ("pose " if group == "Create-a-Sim" else "part ") + text
    if group == "Rave" and text.split(" ", 1)[0] in ("easy", "medium", "hard") and " " in text:
        text = text.replace(" ", ": ", 1)
    if where:
        text += " (" + where.upper() + ")"
    return text[:1].upper() + text[1:] if text else group


# (0.39) "Your pose packs": every animation in the game's Downloads folder (read only, as custom content is read for
# Try on), listed in the poses menu by its package's name. A name with an age letter ("a-...", "a2o-...") is offered
# at each age as the game's are; one without is tried on any Sim, and kept where it plays on their skeleton.
CC_ANIMS_MAX = 3000
CC_ANIMS_FORMAT = 1
CC_SKELETONS = {"auskel", "tuskel", "cuskel", "puskel"}   # (a Sim's: an object's or a pet's own animations aren't offered)
_CC_LOCK = threading.Lock()


def _cc_package(p, total_left):
    """One package's Sim animations: {name: [offset, size, compressed]} of those made for a Sim's skeleton."""
    import face3d
    out = {}
    with safefile.open_shared(p) as fh:
        total = os.fstat(fh.fileno()).st_size
        for t, g, i, i2, off, size, comp in face3d._package_index(p):
            if t != face3d.T_ANIM or size > 1 << 22 or len(out) >= total_left:
                continue
            try:
                an = face3d.read_anim(face3d._read_from(fh, off, size, comp, total=total))
            except (ValueError, IndexError, KeyError, struct.error):
                continue
            name = (an.get("name") or "") if isinstance(an, dict) else ""
            name = name or face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total)) or ""
            if an.get("skeleton") in CC_SKELETONS and name.endswith("_anim") and re.fullmatch(WORD[:-6] + "{1,120}", name):
                out.setdefault(name, [off, size, comp])
    return out


def _cc_anims(planner):
    """{animation name: (package, offset, size, compressed)} of the Sim animations in Downloads' packages (at most
    CC_ANIMS_MAX). Worked out once per reading of the install (face3d's Install checks Downloads every couple of
    minutes), and kept in <data>/studio/ccanims.json one package at a time by its size and time, so only a new or
    changed package is read again. Names the game's own move lists have (a replacement animation) are left to them."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner)
    got = cache.get("_cc_anims")
    if got and got[0] is idx:
        return got[1]
    with _CC_LOCK:
        got = cache.get("_cc_anims")
        if got and got[0] is idx:
            return got[1]
        pkgs = idx["pkgs"][idx.get("cc_from", len(idx["pkgs"])):]
        obj = getattr(planner, "objects_file", None)
        path = os.path.join(os.path.dirname(obj), "studio", "ccanims.json") if obj else None
        saved = {}
        try:
            with open(path, encoding="utf-8") as f:
                j = json.load(f)
            if isinstance(j, dict) and j.get("v") == CC_ANIMS_FORMAT and isinstance(j.get("pkgs"), dict):
                saved = j["pkgs"]
        except (OSError, TypeError, ValueError):
            pass
        keep, out, changed = {}, {}, False
        with _USE_LOCK:
            game = set(_move_files(planner))
        for p in pkgs:
            if len(out) >= CC_ANIMS_MAX:
                break
            try:
                st = os.stat(p)
            except OSError:
                continue
            was = saved.get(p)
            if isinstance(was, list) and len(was) == 3 and was[0] == st.st_size and was[1] == int(st.st_mtime) and isinstance(was[2], dict):
                found = was[2]
            else:
                try:
                    found = _cc_package(p, CC_ANIMS_MAX - len(out))
                except (OSError, ValueError, struct.error):
                    continue
                changed = True
            keep[p] = [st.st_size, int(st.st_mtime), found]
            for n, v in found.items():
                if (n not in game and isinstance(v, list) and len(v) == 3 and type(v[0]) is int and type(v[1]) is int and type(v[2]) in (bool, int)
                        and re.fullmatch(WORD[:-6] + "{1,120}", n)):
                    out.setdefault(n, (p, *v))
        if path and (changed or set(keep) != set(saved)):
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                safefile.write_json(path, {"v": CC_ANIMS_FORMAT, "pkgs": keep})
            except OSError:
                pass
        cache["_cc_anims"] = (idx, out)
        return out


def _cc_move_key(name):
    """'a-pose-wave_anim' -> 'cc:{a}-pose-wave' (offered by age, as the game's are); a name without an age letter
    keeps its own."""
    base = name[:-5]
    return "cc:{a}" + base[1:] if re.match(r"[pctae](2o)?-", base) else "cc:" + base


def _cc_label(rest):
    """A creator's animation name in plain words: 'pose_wave-02' -> 'Pose wave 2' (their own spelling kept: the game's
    word list is for its own names)."""
    words = [str(int(w)) if w.isdigit() else w for w in re.split(r"[-_. ]+", rest) if w]
    text = " ".join(words) or rest
    return text[:1].upper() + text[1:]


def _cc_names(key, age, sex):
    import face3d
    return face3d.anim_names([key[3:]], age, sex) if "{a}" in key else [key[3:] + "_anim"]


def moves_for(planner, age, sex):
    """[[name ("{a}-..."), menu, group, label], ...] of MOVE_FAMILIES this age and sex has an animation for."""
    import face3d
    with _USE_LOCK:
        files = _move_files(planner)
    out, seen = [], set()
    for n in sorted(files):
        base = n[:-5]
        if not n.startswith(("a-", "c-solodance-", "p-solodance-")) or _SKIP_CLIP.search(base):
            continue
        for menu, group, rx in MOVE_FAMILIES:
            m = re.fullmatch(rx, base)
            if not m:
                continue
            if group == "Create-a-Sim" and not re.match(r"[%s]" % sex, m.group(1) or ""):
                break   # (Create-a-Sim's poses are a man's or a woman's)
            key = "{a}" + base[1:]
            if key not in seen and any(x in files for x in face3d.anim_names([key], age, sex)):
                seen.add(key)
                out.append([key, menu, group, _move_label(m.group(1) if group != "Create-a-Sim" else m.group(1)[1:], group)])
            break
    cc = _cc_anims(planner)
    for n in sorted(cc):
        key = _cc_move_key(n)
        if key in seen or len(key) > 130 or not any(x in cc for x in _cc_names(key, age, sex)):
            continue
        seen.add(key)
        pack = os.path.splitext(os.path.basename(cc[n][0]))[0]
        rest = re.sub(r"^[pctae](2o)?-", "", n[:-5])
        out.append([key, "poses", "Your pose packs", ("%s: %s" % (pack, _cc_label(rest)))[:80]])
    return out


# (0.36) Two-Sim animations with children and toddlers: the game's own halves, the older Sim's first. kind says who
# plays them: "a2c" a teen or older with a child, "c2c" two children, "a2p" a teen or older with a toddler, "c2p" a
# child with a toddler, "p2p" two toddlers. dist as face3d's PAIRS (metres in front, facing; "shared": one space,
# both on the same spot), the adults' measures for the same social, scaled with the Sims as theirs are; those with a
# toddler, which the adults don't have, set by eye (each half is made standing on its own spot). "carried" (0.37):
# one space, the toddler held. Both halves of the game's carry key their hands only as second targets
# (l_/r_handcontrol1) on the other Sim, and the toddler's half stands on the floor, as the game lifts a carried
# toddler onto the carrier; so the toddler is lifted first (hips to the carrier's hips, CARRY_LIFT above), then
# pair_frames finds each hand's bone on the other within reach, as it does for a hug.
KID_PAIRS = [("joke", "Tell a joke", "a2c", 0.7, "a2c-insidejoke-accept-teller", "c2a-insidejoke-accept-listener"),
             ("cheerup", "Cheer up", "a2c", 0.7, "a2c-soc-cheerup-cheerer-accept", "c2a-soc-cheerup-cheeree-accept"),
             ("highfive", "High five", "a2c", 0.56, "a2c-greethighfive-greet", "c2a-greethighfive-greet"),
             ("hug", "Hug", "a2c", 0.42, "a2c-soc-hugfriendly-hugger-accept", "c2a-soc-hugfriendly-huggee-accept"),
             ("kissfamily", "Kiss goodnight", "a2c", 0.45, "a2c-soc-kissfamily-kisser-accept", "c2a-soc-kissfamily-kissee-accept"),
             ("tickle", "Tickle", "a2c", 0.58, "a2c-soc-play-tickle-tickler-accept", "c2a-soc-play-tickle-ticklee-accept"),
             ("danceonfeet", "Dance on their feet", "a2c", "shared", "a2c-soc-danceonfeet-dance-loop1", "c2a-soc-danceonfeet-dance-loop1"),
             ("rps", "Rock, paper, scissors", "a2c", 0.6, "a2c-soc-rps-player-rock-win", "c2a-soc-rps-playee-scissors-lose"),
             ("yell", "Yell at", "a2c", 0.7, "a2c-react-yellat-yeller", "c2a-react-yellat-yellee"),
             ("chat", "Chat", "c2c", 0.7, "c2c-soc-gossip-gossiper-accept", "c2c-soc-gossip-gossipee-accept"),
             ("joke", "Tell a joke", "c2c", 0.7, "c2c-insidejoke-accept-teller", "c2c-insidejoke-accept-listener"),
             ("cheerup", "Cheer up", "c2c", 0.7, "c2c-soc-cheerup-cheerer-accept", "c2c-soc-cheerup-cheeree-accept"),
             ("apologise", "Apologise", "c2c", 0.7, "c2c-soc-apologize-apologizer-standing", "c2c-soc-apologize-apologizee-standing"),
             ("highfive", "High five", "c2c", 0.56, "c2c-greethighfive-greet-greeter", "c2c-greethighfive-greet-greetee"),
             ("hug", "Hug", "c2c", 0.42, "c2c-soc-hugfriendly-hugger-accept", "c2c-soc-hugfriendly-huggee-accept"),
             ("tickle", "Tickle", "c2c", 0.58, "c2c-soc-play-tickle-tickler-accept", "c2c-soc-play-tickle-ticklee-accept"),
             ("marymack", "Clapping game", "c2c", 0.5, "c2c-soc-play-marymack-player-accept", "c2c-soc-play-marymack-playee-accept"),
             ("pillow", "Pillow fight", "c2c", 0.48, "c2c-pillowfight-fighter-loop1", "c2c-pillowfight-fightee-loop1"),
             ("slowdance", "Slow dance", "c2c", 0.52, "c2c-slowdance-sima-loop1", "c2c-slowdance-simb-loop1"),
             ("yell", "Yell at", "c2c", 0.7, "c2c-react-yellat-yeller", "c2c-react-yellat-yellee"),
             ("carry", "Carry them", "a2p", "carried", "a2p-carry", "p2a-carry"),
             ("snuggle", "Snuggle", "a2p", "carried", "a2p-soc-hugsnuggle-snuggler-accept", "p2a-soc-hugsnuggle-snugglee-accept"),
             ("tossup", "Toss in the air", "a2p", "carried", "a2p-soc-playhorseplay-player-looptosshigh", "p2a-soc-playhorseplay-playee-looptosshigh"),
             ("tickle", "Tickle", "a2p", 0.5, "a2p-soc-play-tickle-tickler-accept", "p2a-soc-play-tickle-ticklee-accept"),
             ("peekaboo", "Peekaboo", "a2p", 0.65, "a2p-peekaboo-loop1", "p2a-peekaboo-loop1"),
             ("peekaboo", "Peekaboo", "c2p", 0.7, "c2p-peekaboo-loop1", "p2c-peekaboo-loop1"),
             ("tickle", "Tickle", "c2p", 0.45, "c2p-soc-play-tickle-accept", "p2c-soc-play-tickle-ticklee-accept"),
             ("talk", "Talk", "c2p", 0.6, "c2p-soc-sit-talk", "p2c-soc-sit-talk"),
             # (0.38) two teens or older, beside face3d's own list: the photo booth's poses for two (made in one space,
             # as the booth's bench seats them side by side) and the playful bed cuddle, laid over relaxing in bed as
             # face3d lays its bed pairs
             ("boothn1", "Photo booth, normal 1", "a2a", "shared", "a2a-photobooth-pose-normal-01-sima", "a2a-photobooth-pose-normal-01-simb"),
             ("boothn2", "Photo booth, normal 2", "a2a", "shared", "a2a-photobooth-pose-normal-02-sima", "a2a-photobooth-pose-normal-02-simb"),
             ("boothn3", "Photo booth, normal 3", "a2a", "shared", "a2a-photobooth-pose-normal-03-sima", "a2a-photobooth-pose-normal-03-simb"),
             ("boothn4", "Photo booth, normal 4", "a2a", "shared", "a2a-photobooth-pose-normal-04-sima", "a2a-photobooth-pose-normal-04-simb"),
             ("boothg1", "Photo booth, goofy 1", "a2a", "shared", "a2a-photobooth-pose-goofy-01-sima", "a2a-photobooth-pose-goofy-01-simb"),
             ("boothg2", "Photo booth, goofy 2", "a2a", "shared", "a2a-photobooth-pose-goofy-02-sima", "a2a-photobooth-pose-goofy-02-simb"),
             ("boothg3", "Photo booth, goofy 3", "a2a", "shared", "a2a-photobooth-pose-goofy-03-sima", "a2a-photobooth-pose-goofy-03-simb"),
             ("boothg4", "Photo booth, goofy 4", "a2a", "shared", "a2a-photobooth-pose-goofy-04-sima", "a2a-photobooth-pose-goofy-04-simb"),
             ("boothr1", "Photo booth, romantic 1", "a2a", "shared", "a2a-photobooth-pose-romantic-01-sima", "a2a-photobooth-pose-romantic-01-simb"),
             ("boothr2", "Photo booth, romantic 2", "a2a", "shared", "a2a-photobooth-pose-romantic-02-sima", "a2a-photobooth-pose-romantic-02-simb"),
             ("boothr3", "Photo booth, romantic 3", "a2a", "shared", "a2a-photobooth-pose-romantic-03-sima", "a2a-photobooth-pose-romantic-03-simb"),
             ("boothr4", "Photo booth, romantic 4", "a2a", "shared", "a2a-photobooth-pose-romantic-04-sima", "a2a-photobooth-pose-romantic-04-simb"),
             ("bedplay", "Play in bed", "a2a", "bed", "a2a-bed-cuddler-playin-loop1", "a2a-bed-cuddlee-playin-loop1"),
             # (8.47) two in a hot tub: each half is made from its Sim's own corner seat, the second in the next corner round
             # (turned a quarter to the first's left). Found by trying every corner: only there do their lips meet in the kiss
             # (heads 17 to 20 cm apart, as in the standing one; a metre or more anywhere else)
             ("tubcuddle", "Cuddle, hot tub", "a2a", "tub", "a2a-hottub-cuddler-intense1-loop", "a2a-hottub-cuddlee-intense1-loop"),
             ("tubclose", "Cuddle closer, hot tub", "a2a", "tub", "a2a-hottub-cuddler-intense3-loop", "a2a-hottub-cuddlee-intense3-loop"),
             ("tubpeck", "Peck, hot tub", "a2a", "tub", "a2a-hottub-kisserpeck", "a2a-hottub-kisseepeck"),
             ("tubkiss", "Kiss, hot tub", "a2a", "tub", "a2a-hottub-kissertenderkiss", "a2a-hottub-kisseetenderkiss"),
             ("tubmakeout", "Make out, hot tub", "a2a", "tub", "a2a-hottub-cuddler-makeout-longkiss-loop", "a2a-hottub-cuddlee-makeout-longkiss-loop"),
             ("tubmassage", "Massage, hot tub", "a2a", "tub", "a2a-hottub-massager-loop1", "a2a-hottub-massagee-loop1"),
             ("tubsplash", "Splash, hot tub", "a2a", "tub", "a2a-hottub-splasher-smallsplash", "a2a-hottub-splashee-smallsplash"),
             # (0.41) the fight's loops, made on the floor and partly under it (the game hides that in its dust cloud):
             # lifted frame by frame so no one goes below the floor (KID_FLOORED); the headlock, in place of face3d's,
             # with the other Sim 25 cm nearer (KID_SHIFT), where its arms reach round them all through
             ("grapple", "Grapple", "a2a", "shared", "a2a-soc-fightattack-fighter-loopgrapple", "a2a-soc-fightattack-fightee-loopgrapple"),
             ("tackle", "Tackle", "a2a", "shared", "a2a-soc-fightattack-fighter-looptackle", "a2a-soc-fightattack-fightee-loopdodge"),
             ("headlock", "Headlock", "a2a", "shared", "a2a-soc-fightattack-fighter-loopheadlock", "a2a-soc-fightattack-fightee-loopheadlock"),
             ("hug", "Hug", "p2p", 0.32, "p2p-toddlerhug-accepter", "p2p-toddlerhug-acceptee"),
             # (0.95) a teen or older with a baby: the game's own pairs (BABY_PLACE says where the baby is held)
             ("bcarry", "Carry them", "a2b", "baby", "a-idle-carrybaby-breathe", "b-idle-carrybaby-breathe"),
             ("bbounce", "Hold and bounce", "a2b", "baby", "a2b-soc-holdbaby-loopbounce", "b2a-soc-holdbaby-loopbounce"),
             ("bnuzzle", "Nuzzle", "a2b", "baby", "a2b-soc-holdbaby-loopnuzzle", "b2a-soc-holdbaby-loopnuzzle"),
             ("bpat", "Pat their back", "a2b", "baby", "a2b-soc-holdbaby-looppat", "b2a-soc-holdbaby-looppat"),
             ("bplay", "Bounce in the air", "a2b", "baby", "a2b-soc-playwithbaby-loopbounce", "b2a-soc-playwithbaby-loopbounce"),
             ("bbite", "Nibble their tummy", "a2b", "baby", "a2b-soc-playwithbaby-loopbitetummy", "b2a-soc-playwithbaby-loopbitetummy"),   # (8.47: these
             ("bhigh", "Lift up high", "a2b", "baby", "a2b-soc-playwithbaby-loophigh", "b2a-soc-playwithbaby-loophigh"),   # and the seated ones: BABY_HUNG)
             ("bbouncesit", "Hold and bounce, sitting", "a2b", "seat", "a2b-soc-holdbaby-loopbounce-sit", "b2a-soc-holdbaby-loopbounce-sit"),
             ("bnuzzlesit", "Nuzzle, sitting", "a2b", "seat", "a2b-soc-holdbaby-loopnuzzle-sit", "b2a-soc-holdbaby-loopnuzzle-sit"),
             ("bpatsit", "Pat their back, sitting", "a2b", "seat", "a2b-soc-holdbaby-looppat-sit", "b2a-soc-holdbaby-looppat-sit"),
             ("bplaysit", "Bounce in the air, sitting", "a2b", "seat", "a2b-soc-playwithbaby-loopbounce-sit", "b2a-soc-playwithbaby-loopbounce-sit"),
             ("bbitesit", "Nibble their tummy, sitting", "a2b", "seat", "a2b-soc-playwithbaby-loopbitetummy-sit", "b2a-soc-playwithbaby-loopbitetummy-sit"),
             ("bhighsit", "Lift up high, sitting", "a2b", "seat", "a2b-soc-playwithbaby-loophigh-sit", "b2a-soc-playwithbaby-loophigh-sit"),
             ("bportl", "Portrait, left arm", "a2b", "shared", "a2b-portraitpose-holdleftarm", "b2a-portraitpose-holdleftarm"),
             ("bportr", "Portrait, right arm", "a2b", "shared", "a2b-portraitpose-holdrightarm", "b2a-portraitpose-holdrightarm"),
             # (1.05, Part 5, R5) at a crib: the carrier stands at its route_crib_0_n and the baby's half is in parts
             # (CRIB_PARTS: the first named here)
             ("cribput", "Put in the crib", "a2b", "crib", "a2b-crib-put-putter", "b2a-crib-put-puttee-inhand"),
             ("cribget", "Lift out of the crib", "a2b", "crib", "a2b-crib-get-getter", "b2a-crib-get-gettee-incrib"),
             ("cribtuck", "Tuck in", "a2b", "crib", "a2b-crib-tuckin", "b2o-crib-sleep-loopbreathe")]
CARRY_LIFT = 0.05   # (a carried toddler's hips this far above the carrier's, in metres)
# Where each held hand hangs (pair_frames' attach_to): the game's own "...target_surface" bones, the places on a body
# its animations hold, chosen by trying every bone of the other Sim for the keyed target and keeping those in reach
# and touching (0.37: the carrier's left hand on the toddler's left hip, its right on their back; the toddler's
# hands on the carrier's right shoulder and back; a toss holds both hips)
_CARRY_HOLD = {"a": {"l": ("l_hiptarget_surface",), "r": ("backtarget_surface", "r_hiptarget_surface", "l_shouldertarget_surface")},
               "b": {"l": ("r_shouldertarget_surface",), "r": ("backtarget_surface", "r_shouldertarget_surface")}}
# (0.95) A baby in arms: the game puts the baby where its slot on the carrier says, which neither half keys, so the
# baby's half is moved (forward, up; metres at adult size) to where the carrier's hand targets are within an arm's
# reach (0.42-0.5 m from the shoulder) all through and the baby is as far from the carrier's spine as in the game's
# own portrait holds, which are made in one space (0.19-0.21 m): found by trying places on every frame. The hands
# hold the baby's bottom and back (the bones each half's hand targets name: bottomtarget_surface, spine_grip). The
# carry is the game's own carrying idle; the portrait poses need no moving.
BABY_PLACE = {"bcarry": (0.32, 1.14)}
# (1.04, part D, R5) The standing holds hang from the carrier, as the game does: its containment slots hang a baby
# from one of the Sim's bones, and the baby's half keys its root as a small offset in that bone's frame (the holds
# start and end at "carry-root"; the crib hand-over lands within 2.4 cm this way, the research's check). Before, each
# was moved by a fixed amount found by trying. Carrying stays as measured: hung from the belly point ("carry-belly")
# it lay 1.23-1.36 m up, where the Legacy game shows the two-arm cradle at about 1.05-1.22 m, on the forearms at
# elbow height (4d screenshots, 11 Dec), and the measured place gives 1.09-1.28 m.
# (8.47) Playing with a baby, and everything done sitting, hangs from the carrier's left shoulder point: of every bone tried, only there is
# the baby straight in front of the carrier all through (within 4 cm of the middle), its tummy at their mouth in the nibble (hips 16 cm from
# the head) and over their head when lifted (1.98 m), with both hands in reach; the clip that starts it all ends there too. Sitting, it puts
# the baby within 5 cm of where the standing holds have it. The seated clips key no legs or hips: they're laid over sitting in an armchair.
_SHOULDER = "l_shouldertarget_surface"
BABY_HUNG = {"bbounce": "root_grip", "bnuzzle": "root_grip", "bpat": "root_grip", "bplay": _SHOULDER, "bbite": _SHOULDER, "bhigh": _SHOULDER,
             "bbouncesit": _SHOULDER, "bnuzzlesit": _SHOULDER, "bpatsit": _SHOULDER, "bplaysit": _SHOULDER, "bbitesit": _SHOULDER, "bhighsit": _SHOULDER}
_BABY_HOLD = {"a": {"l": ("bottomtarget_surface",), "r": ("spine_grip",)}}
KID_ATTACH = {"tubmassage": {"b": {"l": ("own:l_thighfronttarget_surface",), "r": ("own:r_thighfronttarget_surface",)}},   # (8.47: hands on their own knees)
              "carry": _CARRY_HOLD, "snuggle": _CARRY_HOLD,
              "tossup": {"a": {"l": ("l_hiptarget_surface",), "r": ("r_hiptarget_surface",)}},
              "pillow": {"a": ("own:r_hand",), "b": ("own:r_hand",)},   # (0.38: the pillow in their own right hand, as face3d.PAIR_ATTACH)
              "bcarry": _BABY_HOLD, "bbounce": _BABY_HOLD, "bnuzzle": _BABY_HOLD, "bpat": _BABY_HOLD,   # (0.95)
              "bbouncesit": _BABY_HOLD, "bnuzzlesit": _BABY_HOLD, "bpatsit": _BABY_HOLD,
              **{k: {"a": {"l": ("spine_grip",), "r": ("spine_grip",)}} for k in ("bplay", "bbite", "bhigh", "bplaysit", "bbitesit", "bhighsit")}}
KID_BASES = {"bedplay": "a2o-bed-relax-loop-breathe",
             **{k: "a-idle-outdoor-chairliving-deepbreath" for k in ("bbouncesit", "bnuzzlesit", "bpatsit", "bplaysit", "bbitesit", "bhighsit")}}   # (0.38: the pose a pair is laid over, as face3d.PAIR_BASES)
KID_FLOORED = {"grapple", "tackle", "headlock"}   # (0.41: kept above the floor, frame by frame)
# (0.41) the second Sim moved across the floor (metres, in the first's frame) before the hands are worked out: found by
# trying places for the headlock's other Sim until the first's hands reach a bone of theirs in every frame
KID_SHIFT = {"headlock": (0.0, -0.25)}
KID_KINDS = {"a2a": ((2, 3, 4), (2, 3, 4)), "a2c": ((2, 3, 4), (1,)), "c2c": ((1,), (1,)), "a2p": ((2, 3, 4), (0,)), "c2p": ((1,), (0,)), "p2p": ((0,), (0,)), "a2b": ((2, 3, 4), (5,))}
KID_PAIRS_FORMAT = 6   # (1.04, part D: 2, with the held pillow's own clips; 1.05: 3, the crib's; 4, the tosses' parts; 5, the carry; 8.47: 6, the hot tub's)
# (1.05, Part 5, R5) The crib's hand-overs and tuck-in. Every crib is cribCheap_cres or templateCrib_cres, the same
# nodes: the carrier stands at route_crib_0_n facing the crib, and the baby lies at slot_crib_0. The baby's half is
# the game's own parts one after the other: "hand" hung from the carrier's belly point, as the game's containment slot
# hangs it, "crib" keyed in the crib slot's frame. The research's check: at the end of the put's "inhand" part the
# baby hung from the belly point lands within 2.4 cm of the "incrib" part's first frame. The put's parts run 342 ms
# past the carrier's half (3224 + 4342 against 7224 ms): the baby's last moment lying in the crib is left off, so
# neither half is stretched. The tuck-in's baby sleeps through it, its loop going round.
CRIB_PARTS = {"cribput": (("b2a-crib-put-puttee-inhand", "hand"), ("b2a-crib-put-puttee-incrib", "crib")),
              "cribget": (("b2a-crib-get-gettee-incrib", "crib"), ("b2a-crib-get-gettee-inhand", "hand")),
              "cribtuck": (("b2o-crib-sleep-loopbreathe", "crib"),)}
CRIB_MODEL = "cribcheap"
CRIB_HOLD = "bellytarget_surface"
_PAIR_OBJECTS = ("pillow",)   # (face3d.PAIR_OBJECTS' keys: face3d is imported late)


def face3d_held_clip(name):
    import face3d
    return face3d.held_clip(name)
# (0.37) A teen or older with a pet: the game's halves by the pet's skeleton letter (face3d.pet_letter: d large dog,
# l small dog, f cat, w puppy, k kitten), "{p}" in the names; the Sim leads. dist as KID_PAIRS, set by eye.
PET_PAIRS = [("praise", "Praise", "dlfwk", 0.8, "a2{p}-soc-praise-loop1", "{p}2a-soc-praise-loop1"),
             ("scold", "Scold", "dlfwk", 1.0, "a2{p}-soc-scold-accept", "{p}2a-soc-scold-accept"),
             ("yell", "Yell at", "dlf", 1.0, "a2{p}-soc-petyellat-accept", "{p}2a-soc-petyellat-accept"),
             ("rubbelly", "Rub their belly", "dl", 0.95, "a2{p}-soc-rubbelly-loop1", "{p}2a-soc-rubbelly-loop1"),
             ("razzle", "Play rough", "dl", 0.7, "a2{p}-soc-playrazzle-loop1", "{p}2a-soc-playrazzle-loop1"),
             ("playdead", "Play dead", "dl", 1.1, "a2{p}-soc-command-succeedplaydead", "{p}2a-soc-command-succeedplaydead"),
             # (1.05: a cat's is the short one, the only one the game has for the Sim's half; before, it was offered and
             # couldn't be read)
             ("playdead", "Play dead", "f", 1.1, "a2{p}-soc-command-succeedplaydead-short", "{p}2a-soc-command-succeedplaydead-short"),
             # (0.97) the pet held (PET_HOLDS): a cat facing the Sim, as the other socials (the hands meet it where
             # they take hold within 3 cm at 0.7 m, 25 cm or more any other way); a puppy or kitten in the palm ("held")
             ("hug", "Hug", "f", 0.7, "a2{p}-soc-hug-accept", "{p}2a-soc-hug-accept"),
             ("toss", "Toss in the air", "f", 0.7, "a2{p}-soc-play-tossinair-loop1", "{p}2a-soc-play-tossinair-loop1"),
             ("hold", "Hold them", "wk", "held", "a2{p}-soc-givelove-loophold", "{p}2a-soc-givelove-loophold"),
             ("snuggle", "Snuggle", "wk", "held", "a2{p}-soc-givelove-loopsnuggle", "{p}2a-soc-givelove-loopsnuggle"),
             ("tickle", "Tickle", "wk", "held", "a2{p}-soc-playwith-looptickle", "{p}2a-soc-playwith-looptickle"),
             ("tossup", "Toss in the air", "wk", "held", "a2{p}-soc-play-tossinair-loop1", "{p}2a-soc-play-tossinair-loop1"),
             # (0.98) more of the same: stroking and shaking in the palm, and picking up and putting down, whose pet
             # half lifts itself facing the Sim (the hands meet it within 5-6 cm at 0.7 m, 11 cm or more elsewhere)
             ("stroke", "Stroke them", "wk", "held", "a2{p}-soc-givelove-looppet", "{p}2a-soc-givelove-looppet"),
             ("shake", "Shake playfully", "wk", "held", "a2{p}-soc-playwith-loopshake", "{p}2a-soc-playwith-loopshake"),
             ("pickup", "Pick up", "wk", 0.7, "a2{p}-soc-givelove-start", "{p}2a-soc-givelove-start-onfloor"),
             ("putdown", "Put down", "wk", 0.7, "a2{p}-soc-givelove-stop", "{p}2a-soc-givelove-stop-onfloor"),
             # (1.05) the animal officer's carry: a still pose, the pet against the chest, the left hand's target on
             # the Sim's own spine2 (the hands meet the pet within 4-5 cm, as the palm holds)
             ("carry", "Carry them", "wk", "held", "a2{p}-npccop-carry", "{p}2a-npccop-carry-loopbreathe")]
# (0.97) the pairs that hold the pet: each hand on the pet's own point the clip names (_hand_binds), its arm worked
# whenever either target holds (since 1.04 face3d's own reach: each hand's targets blended by their weights)
PET_HOLDS = {"hug", "toss", "hold", "snuggle", "tickle", "tossup", "stroke", "shake", "pickup", "putdown", "carry"}
# (1.05, Part 5) The tosses as the game plays them: the start, both loops and the end one after another (each part the
# same length in both halves), in place of the first loop on its own. The name in PET_PAIRS is the first loop's.
PET_SEQUENCES = {"toss": ("start", "loop1", "loop2", "stop"), "tossup": ("start", "loop1", "loop2", "stop")}


def _pet_names(entry, letter, col):
    """(1.05) The animation, or the parts in order (PET_SEQUENCES), for one half of a PET_PAIRS entry and pet letter."""
    name = entry[4 + col].format(p=letter)
    parts = PET_SEQUENCES.get(entry[0])
    return tuple(re.sub(r"-loop1$", "-" + part, name) for part in parts) if parts else name
# Where a hand touches the pet, the distance is fine-tuned so it does (face3d.pair_distance, as for a kiss): the
# Sim's joints, the pet's, and the gap when touching
PET_TOUCH = {"praise": (("r_hand", "l_hand"), ("head",), 0.1), "razzle": (("r_hand", "l_hand"), ("head",), 0.1)}
PET_LETTERS = "dlfwk"
PET_EXPR_FORMAT = 1


def kid_kind(age_a, age_b):
    """The KID_PAIRS kind for two Sims of these ages (face3d's 0 toddler to 4 elder) in this order, or None."""
    return next((k for k, (x, y) in KID_KINDS.items() if age_a in x and age_b in y), None)


def kid_pair(planner, key, age_a, sex_a, age_b, sex_b):
    """(0.36) A KID_PAIRS animation for these two, worked out as face3d's Planner.pair does (both halves scaled by one
    amount, each on its own skeleton, pair_frames) from the game's own halves; None if it can't be had. The latest
    few are kept, as the adults' are."""
    import face3d
    kind = kid_kind(age_a, age_b)
    entry = next((p for p in KID_PAIRS if p[0] == key and p[2] == kind), None)
    if not entry:
        return None
    cache = _cache(planner).setdefault("_kid_pairs", {})
    ck = (key, age_a, sex_a, age_b, sex_b)
    with _KID_LOCK:   # (two quick clicks: worked out once, as face3d's Planner.pair does)
        if ck in cache:
            cache[ck] = cache.pop(ck)
            return cache[ck]
        got = _kid_pair(planner, entry, ck)
        while len(cache) >= 12:
            cache.pop(next(iter(cache)))
        cache[ck] = got
        return got


_KID_LOCK = threading.Lock()


def _pair_names():
    """Every animation KID_PAIRS and PET_PAIRS name (the pets' for each letter they're for)."""
    pets = [_pet_names(p, x, c) for p in PET_PAIRS for x in p[2] for c in (0, 1)]
    return ([n for p in KID_PAIRS for n in p[4:6]] + [n for got in pets for n in ((got,) if isinstance(got, str) else got)] + list(KID_BASES.values())
            + [face3d_held_clip(n) for p in KID_PAIRS if p[0] in _PAIR_OBJECTS for n in p[4:6]]   # (1.04: the pillow's own clips)
            + [n for parts in CRIB_PARTS.values() for n, _ in parts])   # (1.05: the baby's parts at the crib)


def _kid_pair(planner, entry, ck):
    key, age_a, sex_a, age_b, sex_b = ck
    return _pair_of(planner, key, [(age_a, entry[4]), (age_b, entry[5])], entry[3])


def _pair_of(planner, key, specs, dist, touch=None, files=None, loop=None):
    """(0.37) Two halves [(face3d age, or a pet's letter; animation name)] worked out together (see kid_pair).
    (Plan A) files: another index to find the halves in (game_dance_pair's); loop: False for a one-off whatever the
    names say (a dance chooser's move plays once)."""
    import face3d
    if files is None:
        with _USE_LOCK:
            files = _anim_index(planner, re.compile("|".join(re.escape(n) for n in _pair_names())), "_kid_pair_files", "kidpairs.json", KID_PAIRS_FORMAT)
    halves, raw, attach_to = [], [], None
    for age, name in specs:
        skn = age + "uskel_cres" if isinstance(age, str) else face3d.SKELETONS.get(age)
        sk = planner._body_res(skn, face3d.read_skeleton) if skn else None
        names = (name,) if isinstance(name, str) else name   # (1.05: a toss's parts, played one after another)
        locs = [files.get(n + "_anim") for n in names]
        if not sk or not all(locs):
            return None
        raws = [face3d.read_res(*loc) for loc in locs]
        raw.append(raws[0])
        parts = []
        for d in raws:
            an = face3d.read_anim(d)
            if an and isinstance(age, str) and an.get("petmorphs"):   # (0.82: a pet's half keeps its face, as the game moves it)
                an = dict(an, morphs={**an["morphs"], **an["petmorphs"]})
            parts.append(an)
        if not all(parts):
            an = None
        elif len(parts) > 1:
            starts = [sum(a["ticks"] for a in parts[:i]) for i in range(len(parts))]
            an = _joined_anim(list(zip(parts, starts)), starts[-1] + parts[-1]["ticks"])
        k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5]) if an else None
        if not k:
            return None
        halves.append([sk, an, k])
    if not halves[0][1]["ticks"] and halves[1][1]["ticks"]:   # (1.05: a still pose, the animal officer's carry, held
        halves[0][1] = dict(halves[0][1], ticks=halves[1][1]["ticks"])   # for the other half's loop)
    k = (halves[0][2] + halves[1][2]) / 2
    base = None
    if key in KID_BASES and isinstance(specs[0][0], int):   # (0.38: laid over its pose, the rest of the body from it)
        loc = files.get(KID_BASES[key] + "_anim")
        if not loc:
            return None
        base = face3d.read_anim(face3d.read_res(*loc))
    for h in halves:   # (a baby's half is a whole one: only the carrier's is laid over sitting)
        h[1] = face3d.over_base(face3d.scaled_pair_anim(h[1], k, h[2]), face3d.scaled_pair_anim(base, k, h[2]) if base and not (dist == "seat" and h is halves[1]) else None)
    crib = None
    if dist == "crib":   # (1.05: the baby's parts, the carrier at the crib's route node)
        got = _crib_baby(planner, key, files, halves, k)
        if got is None:
            return None
        halves[1][1], crib = got
        dist, loop = "shared", False
    if key in KID_SHIFT and all(isinstance(a, int) for a, _ in specs):
        dx, dy = KID_SHIFT[key]
        halves[1][1] = _shifted(halves[1][1], dx * k, dy * k, 0.0, halves[1][0])
    dist = dist * k if isinstance(dist, (int, float)) else dist
    if touch and isinstance(dist, (int, float)):
        dist = face3d.pair_distance(halves[0][0], halves[0][1], halves[1][0], halves[1][1], dist, touch)
    if key in PET_HOLDS and isinstance(specs[1][0], str):   # (0.97: a pet in the Sim's arms)
        if dist == "held":
            halves[1][1] = _held_pet(halves[1][1], halves[1][0], halves[0][1], halves[0][0])
            dist = "shared"
        attach_to = {"a": {g[0]: (b,) for g, b in _hand_binds(raw[0], halves[1][0]).items()}}
    if dist in ("baby", "seat") and key in BABY_HUNG:   # (1.04: hung from the carrier's bone, frame by frame)
        hung = _hung_baby(halves[1][1], halves[1][0], halves[0][1], halves[0][0], BABY_HUNG[key])
        if hung is None:
            return None
        halves[1][1] = hung
        dist = "shared"
    elif dist == "baby":   # (0.95: held where BABY_PLACE says)
        fwd, up = BABY_PLACE[key]
        halves[1][1] = _shifted(halves[1][1], 0.0, fwd * k, up * k, halves[1][0])
        dist = "shared"
    if dist == "tub":   # (8.47: from their seats, above the floor as the soaks are)
        for h in halves:
            h[1] = _shifted(h[1], 0.0, 0.0, _seat_lift(planner, "tub"), h[0])
        dist = _tub_seats(planner)
        if dist is None:
            return None
    if dist == "carried":
        WA, WB = {}, {}
        face3d.pose_skeleton(halves[0][0], halves[0][1], 0.0, world_out=WA)
        face3d.pose_skeleton(halves[1][0], halves[1][1], 0.0, world_out=WB)
        if "pelvis" not in WA or "pelvis" not in WB:
            return None
        halves[1][1] = _lifted(halves[1][1], WA["pelvis"][1][2] - WB["pelvis"][1][2] + CARRY_LIFT, halves[1][0])
        dist = "shared"
    if key in KID_FLOORED and dist == "shared" and all(isinstance(a, int) for a, _ in specs):
        _floor_both(halves)
    objects = {}
    if key in face3d.PAIR_OBJECTS and all(isinstance(a, int) for a, _ in specs):   # (1.04, part D: the pillow, held as the game holds it)
        objects = planner.pair_objects(key, [name for _, name in specs],
                                       lambda n: face3d.read_anim(face3d.read_res(*files[n + "_anim"])) if n + "_anim" in files else None)
    out = face3d.pair_frames(halves[0][0], halves[0][1], halves[1][0], halves[1][1], dist, attach_to=attach_to or KID_ATTACH.get(key),
                             loop=any(face3d.clip_loops(name) for _, name in specs) if loop is None else loop, objects=objects)
    return dict(out, crib=crib[0], turned=crib[1]) if crib and out else out


def _crib_baby(planner, key, files, halves, k):
    """(1.05, Part 5, R5) The baby's half at a crib (CRIB_PARTS), as one animation the carrier's length, its root in
    the carrier's frame (the carrier standing at route_crib_0_n), and that route node's [x, y, z, turn] in the crib's
    frame, for the page to stand the carrier there, and how far the carrier has turned by the end (radians about the
    vertical, from the hips: the put and the lift-out end turned half round, to walk away); None if anything's
    missing."""
    import face3d as F
    (csk, carrier, _), (bsk, _, kb) = halves
    st = planner.object_stage("crib", CRIB_MODEL)
    pts = (st or {}).get("points") or {}
    route, slot = pts.get("route_crib_0_n"), pts.get("slot_crib_0")
    if not route or not slot or CRIB_HOLD not in csk:
        return None
    # (the slot's frame in the carrier's: turned by the slot's turn less the route's, about the vertical)
    a = slot[3] - route[3]
    c, s = math.cos(-route[3]), math.sin(-route[3])
    d = [slot[0] - route[0], slot[1] - route[1], slot[2] - route[2]]
    sq, sp = (0.0, 0.0, math.sin(a / 2), math.cos(a / 2)), [c * d[0] - s * d[1], s * d[0] + c * d[1], d[2]]
    T, at, parts = carrier["ticks"], 0.0, []
    for name, where in CRIB_PARTS[key]:
        loc = files.get(name + "_anim")
        an = F.read_anim(F.read_res(*loc)) if loc else None
        if not an or not an.get("ticks"):
            return None
        an = F.scaled_pair_anim(an, k, kb)
        if where == "hand":   # (hung from the carrier's belly point over the carrier's same stretch of time)
            if abs(min(T, at + an["ticks"]) - at - an["ticks"]) > 1000 / F.ANIM_FPS:   # (the carrier's stretch must be
                return None   # the part's own length, or the baby would lag or be left in the air; the game's fit exactly)
            an = _hung_baby(an, bsk, _cut_anim(carrier, at, min(T, at + an["ticks"])), csk, CRIB_HOLD)
        else:
            an = _root_framed(an, bsk, sq, sp)
        if an is None:
            return None
        parts.append((an, at))
        at += an["ticks"]
    W0, W1 = {}, {}
    F.pose_skeleton(csk, carrier, 0.0, world_out=W0)
    F.pose_skeleton(csk, carrier, T, world_out=W1)
    v = F._qrot(F._qmul(W1["pelvis"][0], F._qconj(W0["pelvis"][0])), [0.0, 1.0, 0.0]) if "pelvis" in W0 and "pelvis" in W1 else [0.0, 1.0, 0.0]
    turned = math.atan2(v[1], v[0]) - math.pi / 2
    turned = round((turned + math.pi) % (2 * math.pi) - math.pi, 3)
    return _joined_anim(parts, T, loop_last=len(parts) == 1), ([round(x, 4) for x in route], turned)


def _cut_anim(anim, t0, t1):
    """(1.05) The part of an animation from t0 to t1 ms, both ends kept, its keys sampled ANIM_FPS a second (and at
    t1), starting at 0: the carrier's stretch of time a baby's part is hung over."""
    import face3d as F
    n = max(1, int((t1 - t0) * F.ANIM_FPS / 1000))
    times = sorted({min(t1 - t0, i * 1000 / F.ANIM_FPS) for i in range(n + 1)} | {t1 - t0})

    def cut(keys):
        return [(t, F._key_at(keys, t0 + t)) for t in times] if keys else keys
    return dict(anim, ticks=t1 - t0, bones={b: {kind: [cut(x) for x in comps] for kind, comps in ch.items()} for b, ch in anim["bones"].items()},
                ik={n: cut(v) for n, v in (anim.get("ik") or {}).items()}, morphs={n: cut(v) for n, v in (anim.get("morphs") or {}).items()},
                reach={n: cut(v) for n, v in (anim.get("reach") or {}).items()})


def _root_framed(baby, bsk, fq, fp):
    """(1.05) A baby's half with its keyed root (turn and place) taken in a fixed frame (turn fq, place fp), written
    back as its root: the crib's slot in the carrier's frame, as the game keys the in-crib clips from the slot."""
    import face3d as F
    rt = baby["bones"].get("root_trans", {})
    base_q, base_t = bsk["root_trans"]["q"], list(bsk["root_trans"]["t"])
    orient = bsk["root_trans"].get("orient")
    T = baby["ticks"]
    n = max(2, int(round(T * F.ANIM_FPS / 1000)) + 1)
    pos, rot, last = [[], [], []], [[], [], []], None
    for t in (T * i / (n - 1) for i in range(n)):
        lq = F._euler_q(*(F._key_at(c, t) for c in rt["rot"])) if "rot" in rt else base_q
        if "rot" in rt and orient:
            lq = F._qmul(orient, lq)
        lt = [F._key_at(c, t) for c in rt["pos"]] if "pos" in rt else base_t
        q = F._qmul(fq, lq)
        p = [a + b for a, b in zip(F._qrot(fq, lt), fp)]
        e = list(F._q_euler(F._qmul(F._qconj(orient), q) if orient else q))
        if last:
            e = [v + 360.0 * round((w - v) / 360.0) for v, w in zip(e, last)]
        last = e
        for c in range(3):
            pos[c].append((t, p[c]))
            rot[c].append((t, e[c]))
    return dict(baby, bones={**baby["bones"], "root_trans": {**rt, "pos": pos, "rot": rot}})


def _joined_anim(parts, total, loop_last=False):
    """(1.05) Animations played one after another [(animation, its start in ms)] as one, total ms long, keyed ANIM_FPS
    a second: each moment from the part playing then (the last one cut at total, or going round if loop_last), a turn
    kept within half a turn of the moment before, so a join doesn't spin the long way round."""
    import face3d as F
    n = max(1, int(total * F.ANIM_FPS / 1000))
    times = sorted({min(total, i * 1000 / F.ANIM_FPS) for i in range(n + 1)} | {total})

    def part_at(t):
        i = max(j for j, (_, st) in enumerate(parts) if st <= t + 1e-6 or j == 0)
        an, st = parts[i]
        u = t - st
        if i == len(parts) - 1 and loop_last and an["ticks"]:
            u %= an["ticks"]
        return an, min(max(u, 0.0), an["ticks"])

    def joined(get, turn=False, missing=None):
        out, last = [], None
        for t in times:
            an, u = part_at(t)
            keys = get(an)
            if not keys and missing is not None:   # (a weight a part doesn't key: what face3d takes it as there)
                v = missing(an)
                out.append((t, v))
                last = v
                continue
            if not keys:   # (a bone a part doesn't key holds where the part before left it, or the next one starts)
                i = next(j for j, (a, _) in enumerate(parts) if a is an)
                before = [a for a, _ in parts[:i] if get(a)]
                after = [a for a, _ in parts[i + 1:] if get(a)]
                if before:
                    keys, u = get(before[-1]), before[-1]["ticks"]
                elif after:
                    keys, u = get(after[0]), 0.0
            if not keys:
                return keys
            v = F._key_at(keys, u)
            if turn and last is not None:
                v += 360.0 * round((last - v) / 360.0)
            last = v
            out.append((t, v))
        return out
    first = parts[0][0]
    names = list(dict.fromkeys(b for an, _ in parts for b in an["bones"]))
    bones = {}
    for b in names:
        kinds = list(dict.fromkeys(kd for an, _ in parts for kd in an["bones"].get(b, {})))
        bones[b] = {kd: [joined(lambda an, b=b, kd=kd, c=c: (an["bones"].get(b, {}).get(kd) or [[], [], []])[c] if len((an["bones"].get(b, {}).get(kd) or [])) > c else [], turn=kd == "rot")
                         for c in range(max(len(an["bones"].get(b, {}).get(kd) or []) for an, _ in parts))] for kd in kinds}
    def joined_map(field, missing=None, more=()):
        keys = list(dict.fromkeys([m for an, _ in parts for m in (an.get(field) or {})] + list(more)))
        return {m: joined(lambda an, m=m: (an.get(field) or {}).get(m), missing=missing and (lambda an, m=m: missing(an, m))) for m in keys}
    # A hand target's weight a part doesn't key is what face3d.hand_weights takes it as: held (1) where the part keys
    # the target's place, not held (0) where it doesn't (its place is carried over from a neighbouring part, so it
    # mustn't count as held). A target some part doesn't key gets its weight written out for that reason. The plain
    # reach weight a part doesn't key is 1, the arm reaching as far as its targets say (_hand_aim's no cap).
    # (1.06 review: only a first target, _handcontrol0, counts as held without a weight, as hand_weights has it)
    held = lambda an, m: 1.0 if m[:-2].endswith("_handcontrol0") and "pos" in an["bones"].get(m[:-2], {}) else 0.0   # noqa: E731
    targets = {b for an, _ in parts for b in an["bones"] if re.fullmatch(r"[lr]_handcontrol\d", b)}
    patchy = [b + "_a" for b in sorted(targets) if any("pos" not in an["bones"].get(b, {}) for an, _ in parts)]
    # (The reach chains are the first part's, as the parts' own are today: the tosses' start names every target the
    # loops do, plus its free ones.)
    return dict(first, ticks=total, bones=bones, ik=joined_map("ik", held, patchy), morphs=joined_map("morphs"),
                reach=joined_map("reach", lambda an, m: 1.0))


def pair_prop(planner, key, age, sex, who):
    """(1.04, part D; owner, 11 Dec: draw it) The thing a Sim holds in a two-Sim clip (face3d.PAIR_OBJECTS: the
    pillow in a pillow fight), for one half: {"pieces": [{"parts", "more", "bone"}], "label"}, its meshes posed by its
    own clip's first moment and placed in the hand bone's space (as USE_PROPS' pieces are), so the page ties it to
    that bone; None if there's none or it can't be had. who: "a" or "b", the half. Children (age 1) hold it in the
    children's pillow fight (KID_PAIRS), teens and older in the adults' (face3d.PAIRS)."""
    import face3d
    if key not in face3d.PAIR_OBJECTS or who not in ("a", "b") or sex not in ("f", "m"):
        return None
    grip, model = face3d.PAIR_OBJECTS[key]
    col = 0 if who == "a" else 1
    if age == 1:
        entry = next((p for p in KID_PAIRS if p[0] == key and p[2] == "c2c"), None)
        name = entry and entry[4 + col]
    elif age in (2, 3, 4):
        entry = next((p for p in face3d.PAIRS if p[0] == key), None)
        name = entry and face3d.PAIR_SEXED.get(entry[3 + col], {}).get(sex, entry[3 + col])
    else:
        return None
    sk = planner._body_res(face3d.SKELETONS.get(age, ""), face3d.read_skeleton)
    d = planner._obj_res("cres", model + "_cres")
    if not name or not sk or not d:
        return None
    if age == 1:
        with _USE_LOCK:
            files = _anim_index(planner, re.compile("|".join(re.escape(n) for n in _pair_names())), "_kid_pair_files", "kidpairs.json", KID_PAIRS_FORMAT)
        loc = files.get(face3d.held_clip(name) + "_anim")
        oan = face3d.read_anim(face3d.read_res(*loc)) if loc else None
    else:
        oan = planner._body_res(face3d.held_clip(name) + "_anim", face3d.read_anim)
    if not oan:
        return None
    try:
        osk = object_skeleton(d)
    except ValueError:
        return None
    S = {}
    face3d.pose_skeleton(sk, {"ticks": 0, "bones": {}, "ik": {}}, 0.0, world_out=S)
    if grip not in S or "r_hand" not in S:
        return None
    W = {}
    face3d.pose_skeleton(osk, oan, 0.0, world_out=W)
    gq, gt = S[grip]
    W = {n: (face3d._qmul(gq, q), [a + b for a, b in zip(face3d._qrot(gq, t), gt)]) for n, (q, t) in W.items()}
    got = _posed_prop(planner, model, osk, W, S["r_hand"])
    return got and {"pieces": [dict(got, bone="r_hand")], "label": "Pillow"}


def pair_prop_route(h, qs):
    """/api/studio/pairprop.json?pair=<key>&who=<a|b>&age=<face3d age>&sex=<f|m>: pair_prop."""
    try:
        age = int(qs.get("age", [""])[0])
    except ValueError:
        return h._send(400, {"error": "bad request"})
    key, who, sex = (qs.get(n, [""])[0] for n in ("pair", "who", "sex"))
    import face3d
    if key not in face3d.PAIR_OBJECTS or who not in ("a", "b") or sex not in ("f", "m") or age not in (1, 2, 3, 4):
        return h._send(400, {"error": "bad request"})
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        got = pair_prop(planner, key, age, sex, who)
    except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
        log.info("Studio: the pillow couldn't be drawn", exc_info=True)
        got = None
    return h._send(200, got or {"error": "The tracker couldn't read that from the game."})


def pet_pair(planner, key, age_a, sex_a, letter):
    """(0.37) A PET_PAIRS animation for a teen or older (face3d age 2 to 4) and a pet (its letter), kept as kid_pair's are."""
    entry = next((p for p in PET_PAIRS if p[0] == key and letter in p[2]), None)
    if not entry or age_a not in (2, 3, 4):
        return None
    cache = _cache(planner).setdefault("_kid_pairs", {})
    ck = ("pet", key, age_a, sex_a, letter)
    with _KID_LOCK:
        if ck in cache:
            cache[ck] = cache.pop(ck)
            return cache[ck]
        got = _pair_of(planner, key, [(age_a, _pet_names(entry, letter, 0)), (letter, _pet_names(entry, letter, 1))], entry[3], PET_TOUCH.get(key),
                       loop=False if key in PET_SEQUENCES else None)
        while len(cache) >= 12:
            cache.pop(next(iter(cache)))
        cache[ck] = got
        return got


PALM_FLOOR = 0.25   # (0.97: a pet's half whose root stays under this height is made on the floor, to be carried)


def _hung_baby(baby, bsk, carrier, csk, bone):
    """(1.04, part D, R5) A baby's half hung from a bone of the carrier, as the game's containment slots hang it: the
    baby's keyed root (its turn and place) is taken in that bone's frame as the carrier moves, frame by frame, and
    written back as the baby's root in the room. None if the carrier has no such bone."""
    import face3d as F
    if bone not in csk:
        return None
    rt = baby["bones"].get("root_trans", {})
    base_q, base_t = bsk["root_trans"]["q"], list(bsk["root_trans"]["t"])
    T = carrier["ticks"]
    n = max(2, int(round(T * F.ANIM_FPS / 1000)) + 1)
    ticks = [T * i / (n - 1) for i in range(n)]
    tb = baby["ticks"] or T
    pos, rot, last = [[], [], []], [[], [], []], None
    for t in ticks:
        W = {}
        F.pose_skeleton(csk, carrier, t, world_out=W)
        bq, bt = W[bone]
        u = t * tb / T if T else 0.0   # (the baby's half follows the carrier's clock, as pair_frames stretches it)
        lq = F._euler_q(*(F._key_at(c, u) for c in rt["rot"])) if "rot" in rt else base_q
        if "rot" in rt and bsk["root_trans"].get("orient"):
            lq = F._qmul(bsk["root_trans"]["orient"], lq)
        lt = [F._key_at(c, u) for c in rt["pos"]] if "pos" in rt else base_t
        q = F._qmul(bq, lq)
        p = [a + b for a, b in zip(F._qrot(bq, lt), bt)]
        orient = bsk["root_trans"].get("orient")   # (pose_skeleton puts the joint's orientation before keyed turns)
        e = list(F._q_euler(F._qmul(F._qconj(orient), q) if orient else q))
        if last:   # (each angle kept within half a turn of the last, so the keys between turn the short way)
            e = [v + 360.0 * round((w - v) / 360.0) for v, w in zip(e, last)]
        last = e
        for c in range(3):
            pos[c].append((u, p[c]))
            rot[c].append((u, e[c]))
    return dict(baby, bones={**baby["bones"], "root_trans": {**rt, "pos": pos, "rot": rot}})


def _held_pet(pet, psk, carrier, csk, side="l"):
    """(0.97) A pet's half carried in the Sim's palm, as the game holds a puppy or kitten: neither half says where the
    pet goes (the game hangs it from a point on the Sim), and the pet's own half stays on the floor even while the
    Sim lifts it overhead. Measured on the game's clips: of the carrier's hand, its grip, and the left hand's first
    target with and without its turn, only the target with its turn (the hand's own frame, as pose_skeleton turns
    the hand) keeps the other hand on the pet's rump within an arm's reach in every clip (0.13-0.49 m from the
    shoulder; 0.61-0.64 m in the toss, past reach, by its place alone). The pet's root is keyed frame by frame in
    that frame. A half made lifted already (the cat's hug and toss) is left as it is."""
    import face3d as F
    rt = pet["bones"].get("root_trans", {})
    base_q, base_t = psk["root_trans"]["q"], list(psk["root_trans"]["t"])
    T = min(pet["ticks"], carrier["ticks"]) or pet["ticks"]   # (a carrier's still pose holds through the pet's loop)
    n = max(2, int(round(T * F.ANIM_FPS / 1000)) + 1)
    ticks = [T * i / (n - 1) for i in range(n)]
    at = lambda t: [F._key_at(k, t) for k in rt["pos"]] if "pos" in rt else base_t   # noqa: E731
    if max(at(t)[2] for t in ticks) >= PALM_FLOOR:
        return pet
    goal, turn = carrier["bones"].get(side + "_handcontrol0", {}), carrier["bones"].get(side + "_handcontrol0rot", {})
    if "pos" not in goal:
        return pet
    first = next(iter(((carrier.get("chains") or {}).get(side + "_hand") or {}).get("targets", [])), {})
    on = (first.get("bone") or F._crc_lookup(first.get("bone_h"))) if first.get("type") == 1 else None   # (1.05: held against the Sim's own bone, the animal
    # officer's carry: the target is keyed in that bone's frame, which moves with the Sim)

    def node(ch, name, t, rest):
        if "rot" in ch:
            q = F._euler_q(*(F._key_at(k, t) for k in ch["rot"]))
            return F._qmul(csk[name]["orient"], q) if name in csk and csk[name].get("orient") else q
        return csk[name]["q"] if name in csk else rest
    pos, rot, last = [[], [], []], [[], [], []], None
    for t in ticks:
        pq = F._qmul(node(goal, side + "_handcontrol0", t, (0.0, 0.0, 0.0, 1.0)), node(turn, side + "_handcontrol0rot", t, F._HAND_ROT))
        pt = [F._key_at(k, t) for k in goal["pos"]]
        if on:
            W = {}
            F.pose_skeleton(csk, carrier, t, world_out=W)
            if on not in W:
                return pet
            bq, bt = W[on]
            pq, pt = F._qmul(bq, pq), [a + b for a, b in zip(F._qrot(bq, pt), bt)]
        q = F._qmul(pq, base_q)
        p = [a + b for a, b in zip(F._qrot(pq, at(t)), pt)]
        e = list(F._q_euler(q))
        if last:   # (each angle kept within half a turn of the last, so the keys between turn the short way)
            e = [v + 360.0 * round((w - v) / 360.0) for v, w in zip(e, last)]
        last = e
        for c in range(3):
            pos[c].append((t, p[c]))
            rot[c].append((t, e[c]))
    return dict(pet, bones={**pet["bones"], "root_trans": {**rt, "pos": pos, "rot": rot}})


def _tub_seats(planner):
    """(8.47) (turn, x, y): the second of a hot tub's two seats for two in the first's frame, or None. The first is its first seat, the
    other the next corner round, turned a quarter to its left (as the page's tubSeats)."""
    try:
        slots = (planner.object_stage("hottub") or {}).get("slots") or []
    except Exception:  # noqa: BLE001 - an unreadable tub: no interactions in one
        return None
    if not slots:
        return None
    x0, y0, _, t0 = slots[0]
    for x, y, _, t in slots[1:]:
        if abs((t - t0 - math.pi / 2 + math.pi) % (2 * math.pi) - math.pi) < 0.01:
            c, s = math.cos(t0), math.sin(t0)
            return math.pi / 2, c * (x - x0) + s * (y - y0), c * (y - y0) - s * (x - x0)
    return None


def _shifted(anim, dx, dy, dz, sk):
    """(0.41) An animation moved by (dx, dy, dz): its root and its targets made where the Sim stands (feet, poles,
    first hand targets), as _lifted raises one."""
    import face3d
    rest = list((sk.get("root_trans") or {}).get("t") or [0.0, 0.0, 0.0])
    d = (dx, dy, dz)
    bones = {}
    for name, ch in anim["bones"].items():
        ch = dict(ch)
        if "pos" in ch and len(ch["pos"]) == 3 and (name == "root_trans" or re.search(r"ikctr|ikpole|handcontrol0$", name)):
            ch["pos"] = [face3d.keys_mapped(ch["pos"][c], add=d[c]) or [(0, (rest[c] if name == "root_trans" else 0.0) + d[c])] for c in range(3)]
        bones[name] = ch
    if "pos" not in bones.get("root_trans", {}):
        bones["root_trans"] = dict(bones.get("root_trans", {}), pos=[[(0, rest[c] + d[c])] for c in range(3)])
    return dict(anim, bones=bones)


TRUNK_DEPTH = 0.1   # (0.41: the hips', back's and head's joints this far above the floor, as they sit inside the body)
FLOOR_HOLD = 5   # (frames either way the lift is held for, so it doesn't bob)


def _floor_both(halves, fps=None):
    """(0.41) Both halves raised together, frame by frame, by however far the lowest bone of either is below the floor
    (their root's height keyed at every frame), so a fight made partly under the floor plays on it."""
    import face3d
    fps = fps or face3d.ANIM_FPS
    ticks = [f * 1000 / fps for f in range(max(1, int(round(min(h[1]["ticks"] for h in halves) * fps / 1000))))]
    # (the body's own joints, not its helper bones, and not the hands or forearms: a hand held on the other Sim is drawn
    # there by pair_frames, not where it's posed here. The legs no lower than a standing toe; the hips, back and head
    # TRUNK_DEPTH above the floor, as those joints sit inside the body)
    legs = ("l_toe", "r_toe", "l_foot", "r_foot", "l_calf", "r_calf", "l_thigh", "r_thigh")
    trunk = ("pelvis", "spine0", "spine1", "spine2", "neck", "head")
    rest = min(p[2] for sk, _, _ in halves for n, (q, p) in face3d._skeleton_world(sk, {m: (b["q"], b["t"]) for m, b in sk.items()}).items() if n in legs)
    ups = []
    for t in ticks:
        need = 0.0
        for sk, an, _ in halves:
            W = {}
            face3d.pose_skeleton(sk, an, t, world_out=W)
            need = max([need] + [rest - p[2] for n, (q, p) in W.items() if n in legs] + [TRUNK_DEPTH - p[2] for n, (q, p) in W.items() if n in trunk])
        ups.append(need)
    # (smoothed round the loop, the most needed within FLOOR_HOLD frames either way, so no one bobs up and down with
    # each dip of a foot and the loop starts again where it ended)
    n = len(ups)
    ups = [max(ups[(f + d) % n] for d in range(-FLOOR_HOLD, FLOOR_HOLD + 1)) for f in range(n)]
    if not any(u > 1e-3 for u in ups):
        return
    for h in halves:
        sk, an, _ = h
        rest = list((sk.get("root_trans") or {}).get("t") or [0.0, 0.0, 0.0])
        ch = dict(an["bones"].get("root_trans", {}))
        pos = ch.get("pos") if isinstance(ch.get("pos"), list) and len(ch.get("pos")) == 3 else [[(0, rest[0])], [(0, rest[1])], [(0, rest[2])]]
        z = [(t, (face3d._key_at(pos[2], t) if pos[2] else rest[2]) + u) for t, u in zip(ticks, ups)]
        bones = dict(an["bones"])
        bones["root_trans"] = dict(ch, pos=[pos[0] or [(0, rest[0])], pos[1] or [(0, rest[1])], z])
        for name, c in an["bones"].items():   # (its feet's targets with it, or the legs would stay down)
            if name != "root_trans" and "pos" in c and len(c["pos"]) == 3 and re.search(r"ikctr|ikpole|handcontrol0$", name):
                bones[name] = dict(c, pos=[c["pos"][0], c["pos"][1], [(t, face3d._key_at(c["pos"][2], t) + u if c["pos"][2] else u) for t, u in zip(ticks, ups)]])
        h[1] = dict(an, bones=bones)


def _lifted(anim, up, sk):
    """(0.37) An animation raised by up metres: its root, its foot and hand pole targets and its first hand targets
    (made where the Sim stands), not its second targets (on the other Sim). A root or height the animation doesn't
    key is given one: the skeleton's resting place, raised."""
    import face3d
    rest = list((sk.get("root_trans") or {}).get("t") or [0.0, 0.0, 0.0])
    bones = {}
    for name, ch in anim["bones"].items():
        ch = dict(ch)
        if "pos" in ch and len(ch["pos"]) == 3 and (name == "root_trans" or re.search(r"ikctr|ikpole|handcontrol0$", name)):
            ch["pos"] = [ch["pos"][0], ch["pos"][1], face3d.keys_mapped(ch["pos"][2], add=up) or [(0, (rest[2] if name == "root_trans" else 0.0) + up)]]
        bones[name] = ch
    if "pos" not in bones.get("root_trans", {}):
        bones["root_trans"] = dict(bones.get("root_trans", {}), pos=[[(0, rest[0])], [(0, rest[1])], [(0, rest[2] + up)]])
    return dict(anim, bones=bones)


def kid_pair_route(h, qs):
    """/api/studio/kidpair.json?pair=<key>&aa=<age>&sa=<f|m>&ab=<age>&sb=<f|m> (ages as face3d's, 0 toddler to 4
    elder): only ages and sexes count, so a possible child from Babies plays as a neighbourhood child does."""
    planner = h._get_planner()
    pet = qs.get("pet", [""])[0]
    if pet:   # (0.37: ...&pet=<letter> in place of ab and sb: a teen or older with a pet)
        try:
            age = int(qs.get("aa", [""])[0])
        except ValueError:
            return h._send(400, {"error": "bad request"})
        key = qs.get("pair", [""])[0]
        if pet not in PET_LETTERS or len(pet) != 1 or qs.get("sa", [""])[0] not in ("f", "m") or age not in (2, 3, 4) or not any(p[0] == key and pet in p[2] for p in PET_PAIRS):
            return h._send(400, {"error": "bad request"})
        if not h._planner_ready(planner):
            return h._send(200, {"error": "The game's 3D files aren't read yet."})
        try:
            got = pet_pair(planner, key, age, qs["sa"][0], pet)
        except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
            got = None
        return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})
    try:
        ages = [int(qs.get(n, [""])[0]) for n in ("aa", "ab")]
    except ValueError:
        return h._send(400, {"error": "bad request"})
    sexes = [qs.get(n, [""])[0] for n in ("sa", "sb")]
    key = qs.get("pair", [""])[0]
    if not all(s in ("f", "m") for s in sexes) or not kid_kind(*ages) or not any(p[0] == key and p[2] == kid_kind(*ages) for p in KID_PAIRS):
        return h._send(400, {"error": "bad request"})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        got = kid_pair(planner, key, ages[0], sexes[0], ages[1], sexes[1])
    except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
        got = None
    return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})


def stance_still(planner, age, sex, key):
    """{"studio": the skeleton in one of the body poses (face3d.STANCES)}, or None if this age hasn't got it."""
    import face3d
    pose = planner._stance(age, sex, key) if key in face3d.STANCE_KEYS and age != 5 else None
    made = getattr(pose, "made", None)
    if not made:
        return None
    sk, an, tick = made
    local = {}
    face3d.pose_skeleton(sk, an, tick, None, local)
    return {"studio": face3d.studio_json(sk, local)}


def move_anim(planner, age, sex, key, tick=None):
    """The Sim's own skeleton playing one of moves_for's animations: {"anim": face3d.anim_frames, "ticks"} or, with
    tick (milliseconds), {"studio": the skeleton at that moment (face3d.studio_json)}; None if it can't be had."""
    import face3d
    skn = face3d.SKELETONS.get(age)
    sk = planner._body_res(skn, face3d.read_skeleton) if skn and age != 5 else None
    if key.startswith("cc:"):
        files = _cc_anims(planner)
    else:
        with _USE_LOCK:
            files = _move_files(planner)
    for name in (_cc_names(key, age, sex) if key.startswith("cc:") else face3d.anim_names([key], age, sex)) if sk else []:
        loc = files.get(name)
        if not loc:
            continue
        try:
            an = face3d.read_anim(face3d.read_res(*loc))
            k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            if not k:
                continue
            an = face3d.scaled_anim(an, k)
            if tick is None:
                return {"anim": face3d.anim_frames(sk, an, loop=face3d.clip_loops(name)), "ticks": an["ticks"]}
            local = {}
            face3d.pose_skeleton(sk, an, max(0.0, min(float(an["ticks"]), tick)), None, local)
            return {"studio": face3d.studio_json(sk, local)}
        except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, struct.error):
            continue
    return None


# (0.91) The game's own dances as a library for "Move like a Sims 2 animation": a copied dance's moves are matched to
# the nearest stretch of one of these and blended towards it (scene.js gameMoves). Only the upper body's turns: the
# legs and hips stay as copied, so planted feet stay put.
DANCE_BONES = ("spine0", "spine1", "spine2", "neck", "head", "l_clavicle", "r_clavicle", "l_upperarm", "r_upperarm",
               "l_forearm", "r_forearm", "l_hand", "r_hand")
DANCE_FPS = 15   # (scene.js MOTION_FPS: a copied movement's frames a second)
# (0.95) the partner dances' moves, each Sim's half (sima/simb): couples rave's moves at each level (a2a-couplesdance-
# rave-beg-sima-posaheadbob; 1.00, before only the slow and close dances were found), and the slow and close dances'
# loops; not the joining, accepting, turning, stepping or ending clips
PAIR_DANCES = re.compile(r"a2a-(?:couplesdance-rave-(?:beg|med|dif)-sim[ab]-(?!.*(?:join|start|accept|reject))[a-z0-9-]+"
                         r"|(?:slowdance|closedance)-sim[ab]-loop\d+)", re.I)
_PAIR_NAME = re.compile(r"a2a-(couplesdance-rave-(?:beg|med|dif)|slowdance|closedance)-sim([ab])-(.+)")


def dance_library(planner, age, sex):
    """Every dance in the Dances menu (moves_for) this age and sex has, as the Sim's own skeleton plays it: {"fps",
    "bones": DANCE_BONES, "clips": [{"key", "group", "label", "frames", "q": base64 float32, per frame per bone
    (qx, qy, qz, qw) relative to its parent, as a copied movement's}]}. Worked out once per age and sex, kept with
    the planner."""
    import face3d
    cache = _cache(planner).setdefault("_dances", {})
    if (age, sex) in cache:
        return cache[(age, sex)]
    skn = face3d.SKELETONS.get(age)
    sk = planner._body_res(skn, face3d.read_skeleton) if skn and age != 5 else None
    clips = []
    if sk and all(b in sk for b in DANCE_BONES):
        with _USE_LOCK:
            files = dict(_move_files(planner))
            # (0.95) one half of each of the game's partner dances too (couples rave, slow dance, close dance: Base and
            # Nightlife), so a dancer holding a partner has moves to match; teens and elders take the adults' (scaled)
            pairs = _anim_index(planner, PAIR_DANCES, "_pairdances", "pairdances.json", 1) if age in (2, 3, 4) else {}
        files.update(pairs)
        wanted = [(key, group, label) for key, menu, group, label in moves_for(planner, age, sex) if menu == "dances" and not key.startswith("cc:")]
        for n in sorted(pairs):
            m = _PAIR_NAME.fullmatch(n[:-5].lower())
            if m:
                kind = {"slowdance": "Slow dance", "closedance": "Close dance"}.get(m.group(1)) or "Couples rave, " + {"beg": "easy", "med": "medium", "dif": "hard"}[m.group(1)[-3:]]
                wanted.append((n[:-5], "Partner dances", "%s: %s (%s)" % (kind, _move_label(re.sub(r"^pos[abc]", "", m.group(3)), "Partner dances").lower(), m.group(2).upper())))
        for key, group, label in wanted:
            for name in ([key + "_anim"] if key.startswith("a2a-") else face3d.anim_names([key], age, sex)):
                loc = files.get(name)
                if not loc:
                    continue
                try:
                    an = face3d.read_anim(face3d.read_res(*loc))
                    k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
                    if not k:
                        continue
                    an = face3d.scaled_anim(an, k)
                    n = max(2, int(round(an["ticks"] * DANCE_FPS / 1000)))
                    data = []
                    for f in range(n):
                        local = {}
                        face3d.pose_skeleton(sk, an, f * 1000 / DANCE_FPS, None, local)
                        for b in DANCE_BONES:
                            data += list(local[b][0])
                    clips.append({"key": key, "group": group, "label": label, "frames": n, "q": face3d._b64("f", data)})
                    break
                except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, struct.error):
                    continue
    out = {"fps": DANCE_FPS, "bones": list(DANCE_BONES), "clips": clips}
    if clips:   # (1.05: an empty library, from files that couldn't be read just then, isn't kept, so it's tried again)
        cache[(age, sex)] = out
    return out


# (Plan A) "Dance as the game does": every clip the game's own dance choosers play (the research's R14 and list D,
# TS2Anthropometry dance_chooser.json), for the page's chooser (studio/web/gamedance.js), which decides what plays
# next. One Sim's clips: solo rave (moves, pose changes, shy loops, the turn and step specials), goofy, slap, the
# fire dance, poplocking's performer, streaking's hula and the hobby practice poses; teens and elders take the adults'
# (scaled), as the game does. Partner dances (both halves at once, game_dance_pair): couples rave (its join and its
# moves), Nightlife's slow and close dance and Apartment Life's (the same clips, with the dip kiss). The patterns are
# families, not the chooser's lists: which clips it picks (and the ones it never does) is gamedance.js's.
GAME_DANCES_FORMAT = 1
_GD_SOLO = (r"(?:solodance-(?:rave|goofy)-[a-z0-9-]+|dance-(?:shy-loop[a-z]+|hula)|slapdance-[a-z0-9-]+|firedance-[a-z0-9-]+"
            r"|signatureidle-hobby-dance-practiceposes-[a-z0-9]+)")
GAME_DANCE_SOLO = re.compile(r"a-%s|a2a-poplocking-dancer-[a-z0-9-]+|a2a-couplesdance-rave-(?:med|join)-sim[ab]-[a-z0-9-]+" % _GD_SOLO)   # (the last: four of streaking's six, one Sim's half danced alone)
GAME_DANCE_PAIR = re.compile(r"a2a-(?:couplesdance-rave-(?:beg|med|dif|join)-sim[ab]-[a-z0-9-]+|slowdance-(?:sim[ab]-[a-z0-9]+|dipkiss-loop-dipp(?:er|ee))"
                             r"|closedance-sims?[ab]-[a-z0-9]+|slowdance-transtoclosedance-sim[ab]|closedance-transtoslowdance-sim[ab])")
# (where the second Sim stands for each partner dance: each half was made at its own spot facing forward (both start
# at the middle of their own space), so the second faces the first the game's social distance away (face3d's
# SOCIAL_DISTANCE, 0.7 tiles), as the social that starts them routes them; the slow dance's start then brings them
# together. Checked on the clips: the slow dance's turn ends exactly where the next loop starts in a frame turned a
# quarter round about the middle of that gap, for both halves at once (STAGE_LEDGER, plan A))
GAME_DANCE_DIST = {"couplesdance": 0.7, "slowdance": 0.7, "closedance": 0.7}


def _game_dance_files(planner):
    rx = re.compile(r"[pctae]-%s|%s" % (_GD_SOLO, GAME_DANCE_PAIR.pattern.replace("a2a-(?:", "a2a-(?:poplocking-dancer-[a-z0-9-]+|", 1)))
    with _USE_LOCK:
        return _anim_index(planner, rx, "_game_dances", "gamedances.json", GAME_DANCES_FORMAT)


def _mirrored_frames(sk, fr):
    """face3d.anim_frames' frames mirrored across the Sim's middle (x is to their right), left and right swapped: each
    bone's turn from its resting turn, in the Sim's space, reflected (y and z change sign) onto the other side's
    bone, its place mirrored. A special's turn to the left is the turn to the right played so (the game's mirror
    flag on Animate Sim, R14)."""
    import face3d
    name_of = {b["bone"]: n for n, b in sk.items() if b["bone"] is not None}
    rest = face3d._skeleton_world(sk, {n: (b["q"], b["t"]) for n, b in sk.items()})
    nums = fr["bones"]
    at = {n: k for k, n in enumerate(nums)}
    swap = lambda n: ("r_" + n[2:]) if n.startswith("l_") else ("l_" + n[2:]) if n.startswith("r_") else n
    other = [at.get(sk.get(swap(name_of[n]), {}).get("bone"), k) for k, n in enumerate(nums)]
    d = list(struct.unpack("<%df" % (len(nums) * 7 * fr["frames"]), base64.b64decode(fr["data"])))
    out = d[:]
    nb = len(nums)
    for f in range(fr["frames"]):
        for k, n in enumerate(nums):
            o, j = 7 * (f * nb + k), other[k]
            q = d[o:o + 4]
            r0 = rest[name_of[n]][0]
            c = face3d._qmul(q, (-r0[0], -r0[1], -r0[2], r0[3]))
            q2 = face3d._qmul((c[0], -c[1], -c[2], c[3]), rest[name_of[nums[j]]][0])
            p = 7 * (f * nb + j)
            out[p:p + 7] = list(q2) + [-d[o + 4], d[o + 5], d[o + 6]]
    m = fr.get("morph")
    if m:
        m = dict(m, names=[swap(x) for x in m["names"]])
    return dict(fr, data=face3d._b64("f", out), morph=m)


def game_dance_anim(planner, age, sex, name, mirror=False):
    """One clip a dance chooser plays (GAME_DANCE_SOLO), on this age and sex's own skeleton: {"anim":
    face3d.anim_frames, played once (the chooser picks the next as it ends), "ticks"}, or None. mirror: played
    mirrored (_mirrored_frames)."""
    import face3d
    if age not in (2, 3, 4) or not GAME_DANCE_SOLO.fullmatch(name):
        return None
    skn = face3d.SKELETONS.get(age)
    sk = planner._body_res(skn, face3d.read_skeleton) if skn else None
    files = _game_dance_files(planner)
    for n in ([name + "_anim"] if name.startswith("a2a-") else face3d.anim_names(["{a}" + name[1:]], age, sex)) if sk else []:
        loc = files.get(n)
        if not loc:
            continue
        try:
            an = face3d.read_anim(face3d.read_res(*loc))
            k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            if not k:
                continue
            an = face3d.scaled_anim(an, k)
            fr = face3d.anim_frames(sk, an, loop=False)
            return {"anim": _mirrored_frames(sk, fr) if mirror else fr, "ticks": an["ticks"]}
        except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, struct.error):
            continue
    return None


def game_dance_pair(planner, age_a, sex_a, age_b, sex_b, na, nb):
    """Both halves of one partner-dance clip (GAME_DANCE_PAIR), worked out together as the adults' interactions are
    (one size for both, the second half locked to the first's length): {"a", "b"} as face3d.pair_frames gives them,
    played once, or None. Teens and older; kept as kid_pair's are."""
    if not (age_a in (2, 3, 4) and age_b in (2, 3, 4) and GAME_DANCE_PAIR.fullmatch(na) and GAME_DANCE_PAIR.fullmatch(nb)):
        return None
    family = na.split("-")[1]
    cache = _cache(planner).setdefault("_game_dance_pairs", {})
    ck = (na, nb, age_a, sex_a, age_b, sex_b)
    with _KID_LOCK:
        if ck in cache:
            cache[ck] = cache.pop(ck)
            return cache[ck]
        got = _pair_of(planner, "", [(age_a, na), (age_b, nb)], GAME_DANCE_DIST.get(family, "shared"), files=_game_dance_files(planner), loop=False)
        while len(cache) >= 24:
            cache.pop(next(iter(cache)))
        cache[ck] = got
        return got


def game_dance_pair_route(h, qs):
    """/api/studio/gamedancepair.json?a=<clip>&b=<clip>&aa=<age>&sa=<f|m>&ab=<age>&sb=<f|m> (ages as face3d's: 2 teen
    to 4 elder): a partner dance's two halves (game_dance_pair). Only ages and sexes count, so photo Sims dance too."""
    planner = h._get_planner()
    try:
        ages = [int(qs.get(n, [""])[0]) for n in ("aa", "ab")]
    except ValueError:
        return h._send(400, {"error": "bad request"})
    sexes, names = [qs.get(n, [""])[0] for n in ("sa", "sb")], [qs.get(n, [""])[0] for n in ("a", "b")]
    if not all(s in ("f", "m") for s in sexes) or not all(a in (2, 3, 4) for a in ages) or not all(GAME_DANCE_PAIR.fullmatch(n) for n in names):
        return h._send(400, {"error": "bad request"})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        got = game_dance_pair(planner, ages[0], sexes[0], ages[1], sexes[1], *names)
    except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
        got = None
    return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})


# ---------------------------------------------------------------- any life stage (G5)
# A Sim drawn at another life stage than their own: the game keeps every Sim's face shapes for every age (in their
# character file, read by face3d.Planner._shape) and the face textures saved for each age. face3d.Planner.sim_face
# draws the age asked for; other_age=True (added for the Studio, off everywhere else) gives them the game's clothes
# and hair for that age when they had none saved for it, instead of their current ones. Toddler up (no babies).
AGES = {"Toddler": 0, "Child": 1, "Teen": 2, "Adult": 3, "Elder": 4}


def sim_at_age(h, hood_key, guid, qs):
    """The tracker's /api/face3d/<hood>/<guid>.json for the photo studio (studio=1, whole body), at the age asked for.
    Everything but the age is checked as the tracker's own route checks it."""
    import face3d
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    hood = h._hood(hood_key)
    if not hood:
        return h._send(404, {"error": "no such neighbourhood"})
    age = AGES.get(qs.get("age", [""])[0])
    outfit = qs.get("outfit", ["everyday"])[0] or "everyday"
    stance = qs.get("stance", [""])[0]
    try:
        oseed = int(qs.get("oseed", ["0"])[0] or 0) % 2_000_000_000
    except ValueError:
        return h._send(400, {"error": "bad request"})
    if age is None or outfit not in face3d.OUTFIT_CATS or stance not in [""] + face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS:
        return h._send(400, {"error": "bad request"})
    sim = next((x for x in (h.store.hood(hood) or {}).get("sims", []) if x["guid"] == guid), None)
    if not sim:
        return h._send(404, {"error": "That Sim isn't in this neighbourhood any more."})
    if sim.get("species"):
        return h._send(200, {"error": "Pets can't be shown at another age."})
    hood_dir = h.watcher.hood_path(hood)
    f = face3d.character_file(hood_dir, guid) if hood_dir else None
    if not f:
        return h._send(200, {"error": "The game hasn't saved a 3D face for this Sim yet."})
    own = AGES.get("Adult" if sim.get("age") == "Young Adult" else sim.get("age"))
    try:
        wear, whair, low = _wear_args(qs)
    except Bad:
        return h._send(400, {"error": "bad request"})
    try:
        out = planner.sim_face(f, dict(sim.get("genes") or {}, body=face3d.body_flags(sim)), outfit, oseed, "", whole=True, stance=stance, studio=True,
                               age=None if age == own and age in (3, 4) else age, other_age=age != own)
        if wear or whair:
            sex = {"Female": "f", "Male": "m"}.get(sim.get("gender"), "f")
            m = re.search(r"face-s(\d)", ((out.get("face") or {}).get("tex") or [""])[0] or "")
            tone = int(m.group(1)) if m else face3d.SKIN_NUM.get(((sim.get("genes") or {}).get("skin") or ["Medium"])[0], 2)
            # (809) a chosen bottom that's gone, or isn't made for this age: their top with one picked for it, or their own clothes
            # where that top is only known with its bottom (O1); the page says so
            for o, lo in [(wear, low)] + ([(wear, None), (None, None)] if low else []):
                try:
                    got = wear_on(planner, discovery.user_dir_of(hood_dir), out, age, sex, stance, o, whair,
                                  tone=tone, skin_guid=face3d.character_info(f).get("skin_guid", ""), shape=face3d.body_shape(face3d.body_flags(sim)) if age == own else None, bottom=lo)
                except Bad:
                    if not low or o is None:
                        raise
                    continue
                # (912) which of the two it is: the top, unless that could still be worn
                out = dict(got, lost="bottom" if o or part_made_for(planner, wear, 4, age, sex) else "top") if low and lo is None else got
                break
    except Bad as e:
        return h._send(200, {"error": "Couldn't put that on them: %s. Try another." % e})
    except ValueError as e:
        return h._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't draw this Sim at that age: part of their saved face couldn't be read."})
    except Exception:  # noqa: BLE001 - one odd save or pack file shouldn't break the Studio
        return h._send(200, {"error": "Couldn't draw this Sim at that age: part of their saved face couldn't be read."})
    return h._send(200, out)


def _sim_in(h, hood_key, guid):
    """(hood, its folder, the Sim) for a Sim of any neighbourhood, or None."""
    import server   # (the key already decoded from the query: checked as the tracker's _hood does, without decoding again)
    hood = hood_key if isinstance(hood_key, str) and server.HOOD_KEY_RE.fullmatch(hood_key) and h.store.stamp(hood_key) is not None else None
    if not hood or not re.fullmatch(r"[0-9a-f]{8}", guid or ""):
        return None
    sim = next((x for x in (h.store.hood(hood) or {}).get("sims", []) if x["guid"] == guid), None)
    return (hood, h.watcher.hood_path(hood), sim) if sim else None


def kids_across(h, ga, gb, qs):
    """(0.22) /api/studio/kids/<a>/<b>.json?ha=<hood>&hb=<hood>&seed=...: two Sims' possible children when the parents
    live in different neighbourhoods (Scene, every face with its skeleton, as the tracker's own child route sends them
    with studio=1). The same roll as that route: face3d.Planner.children takes the two character files, so face3d is
    unchanged. No First-Born mode (a first child is one of both of them, in one neighbourhood).
    (0.68) Either parent may be a photo Sim, "p<id>": its faces made by the game's formula (photo_parent) and its
    genes from its colours (photo_genes); its ha or hb is the scene's neighbourhood, for the game folder."""
    planner = h._get_planner()

    def side(g, hood_key):
        if g[0] == "p":
            try:
                spec = _scenes(h).photo_sim(g[1:])
            except Bad:
                return None
            game = _game_of(h, hood_key)
            if not spec or not game:
                return None
            if PHOTO_GAME_MODEL and spec.get("v") != PHOTO_SPEC:   # (a photo Sim saved before 0.64: moved to the game's model first)
                _scenes(h).migrate_photo_sims(planner)
                spec = _scenes(h).photo_sim(g[1:]) or spec
            return ("photo", spec, game)
        got = _sim_in(h, hood_key, g)
        return got if got and got[1] else None
    A, B = side(ga, qs.get("ha", [""])[0]), side(gb, qs.get("hb", [""])[0])
    if not A or not B:
        return h._send(404, {"error": "Those Sims aren't in their neighbourhoods or your photo Sims any more."})
    one = lambda k, d="": qs.get(k, [d])[0]
    try:
        seed = int(one("seed", "1")) % 2_000_000_000
        oseed = int(one("oseed", "0") or 0) % 2_000_000_000
    except ValueError:
        return h._send(400, {"error": "bad request"})
    import face3d
    sex, style, outfit, pin, carrier, twins, stance = one("sex"), one("style"), one("outfit", "everyday") or "everyday", one("pin"), one("carrier"), one("twins", "0"), one("stance")
    if sex not in ("", "m", "f") or not re.fullmatch(r"[a-z]{0,40}", style) or outfit not in face3d.OUTFIT_CATS \
            or not re.fullmatch(r"(?:[12-]{6})?", pin) or carrier not in ("", ga, gb) or twins not in ("0", "1") \
            or stance not in [""] + face3d.STANCE_KEYS:
        return h._send(400, {"error": "bad request"})
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    try:
        parents, game = [], None
        for X, g in ((A, ga), (B, gb)):
            if X[0] == "photo":
                parents.append((photo_parent(X[1], planner=planner), photo_genes(X[1], g[1:])))
                game = game or X[2]
            else:
                f = face3d.character_file(X[1], g)
                if not f:
                    return h._send(200, {"error": "The game hasn't saved a 3D face for one of these Sims yet."})
                parents.append((f, dict(X[2].get("genes") or {}, no_genes=X[2].get("no_genes", 0), body=face3d.body_flags(X[2]))))
        (fa, gna), (fb, gnb) = parents
        out = planner.children(fa, fb, gna, gnb, seed, sex or None, style or None, outfit, oseed, "",
                               carrier="a" if carrier == ga else "b" if carrier == gb else None,
                               pin=pin, twins=twins == "1", copy_of=None, whole=True, stance=stance, anim="", only="", studio=True,
                               game=None if isinstance(fa, str) or isinstance(fb, str) else game)
    except ValueError as e:
        return h._send(200, {"error": str(e) if str(e)[:1].isupper() else "Couldn't make 3D faces for these two Sims: part of their saved faces couldn't be read."})
    except Exception:  # noqa: BLE001 - one odd save or pack file shouldn't break the Studio
        return h._send(200, {"error": "Couldn't make 3D faces for these two Sims: part of their saved faces couldn't be read."})
    return h._send(200, out)


def pair_across(h, qs):
    """(0.22) /api/studio/pair.json?pair=<key>&a=<guid>&ha=<hood>&b=<guid>&hb=<hood>: two Sims' animation together when
    they're from different neighbourhoods (only their ages and sexes matter, as the tracker's own pair route).
    (1571) ?pair=<key>&aa=<age>&sa=<f|m>&ab=<age>&sb=<f|m> says those instead, where one is a photo Sim, who's in no
    neighbourhood: the tracker's own route refused them."""
    import face3d
    planner = h._get_planner()
    key = qs.get("pair", [""])[0]
    if key not in face3d.PAIR_KEYS:
        return h._send(400, {"error": "bad request"})
    if "aa" in qs:
        who = [(int(a) if re.fullmatch(r"[0-5]", a) else None, s) for a, s in ((qs.get("a" + x, [""])[0], qs.get("s" + x, [""])[0]) for x in "ab")]
        if any(a is None or s not in ("f", "m") for a, s in who):
            return h._send(400, {"error": "bad request"})
    else:
        A, B = _sim_in(h, qs.get("ha", [""])[0], qs.get("a", [""])[0]), _sim_in(h, qs.get("hb", [""])[0], qs.get("b", [""])[0])
        if not A or not B:
            return h._send(404, {"error": "Those Sims aren't in their neighbourhoods any more."})
        who = [(h.FACE3D_STAGE.get(x[2].get("age")), "f" if x[2].get("gender") == "Female" else "m") for x in (A, B)]
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    if any(age not in (2, 3, 4) for age, _ in who):
        return h._send(200, {"error": "Interactions are for teens and older."})
    try:
        got = planner.pair(who[0][0], who[0][1], who[1][0], who[1][1], key)
    except Exception:  # noqa: BLE001 - one odd animation shouldn't break the Studio
        got = None
    return h._send(200, got if got else {"error": "The game's animation for that couldn't be read."})


def sim_use(h, what, hood_key, guid, qs):
    """/api/studio/uses/<hood>/<guid>.json: the USES this Sim can do ({"uses": [[key, label, use]]});
    /api/studio/use/<hood>/<guid>.json?use=<key>: their skeleton in that pose. ?age= as sim_at_age's."""
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return h._send(200, {"error": "The game's 3D files aren't read yet."})
    hood = h._hood(hood_key)
    sim = next((x for x in (h.store.hood(hood) or {}).get("sims", []) if x["guid"] == guid), None) if hood else None
    ps = None
    if not sim and hood and re.fullmatch(r"[0-9a-f]{16}", guid):   # (a photo Sim: an adult of their sex, at any age asked for)
        ps = next((x for x in _scenes(h).photo_sims()["sims"] if x["id"] == guid), None)
        sim = ps and {"age": "Adult", "gender": "Female" if ps["sex"] == "f" else "Male"}
    if not sim and hood and re.fullmatch(r"c[0-9a-f]{1,8}[de]\d{1,2}", guid) and qs.get("sex", [""])[0] in ("f", "m"):
        # (0.37: a possible child from Babies, not a Sim in the neighbourhood: only the age (?age=) and sex count)
        sim = {"age": "Child", "gender": "Female" if qs["sex"][0] == "f" else "Male"}
    if not sim or sim.get("species"):
        return h._send(404, {"error": "That Sim isn't in this neighbourhood any more."})
    own = AGES.get("Adult" if sim.get("age") == "Young Adult" else sim.get("age"))
    if sim.get("age") == "Baby" and what in ("uses", "use"):   # (1.04, part D: a baby's crib uses)
        own = 5
    want = qs.get("age", [""])[0]
    age = AGES.get(want) if want else own
    sex = {"Female": "f", "Male": "m"}.get(sim.get("gender"))
    if age is None or sex is None:
        return h._send(200, {"uses": []} if what == "uses" else {"moves": []} if what == "moves" else {"error": "This Sim can't be posed like that."})
    try:
        if what == "moves":
            return h._send(200, {"moves": moves_for(planner, age, sex)})
        if what == "move" and qs.get("dances", [""])[0] == "1":   # (0.91: the game's dances, for matching)
            return h._send(200, dance_library(planner, age, sex))
        if what == "move" and qs.get("game", [""])[0] == "1":   # (Plan A: one clip of "Dance as the game does")
            name = qs.get("name", [""])[0]
            if not GAME_DANCE_SOLO.fullmatch(name):
                return h._send(400, {"error": "bad request"})
            got = game_dance_anim(planner, age, sex, name, qs.get("mirror", [""])[0] == "1")
            return h._send(200, got or {"error": "The game's animation for that couldn't be read."})
        if what == "move" and qs.get("stance", [""])[0]:   # (E11: a body pose's skeleton, for its small picture)
            got = stance_still(planner, age, sex, qs["stance"][0])
            return h._send(200, got or {"error": "The game's animation for that couldn't be read."})
        if what == "move":
            key, tick = qs.get("name", [""])[0], qs.get("tick", [""])[0]
            if key not in {x[0] for x in moves_for(planner, age, sex)} or not re.fullmatch(r"(\d{1,6}(\.\d{1,3})?)?", tick):
                return h._send(400, {"error": "bad request"})
            got = move_anim(planner, age, sex, key, float(tick) if tick else None)
            return h._send(200, got or {"error": "That animation couldn't be read." if key.startswith("cc:") else "The game's animation for that couldn't be read."})
        if what == "uses":
            return h._send(200, {"uses": uses_for(planner, age, sex), **doings(planner, age, sex)})
        import face3d
        key, play = qs.get("use", [""])[0], qs.get("play", [""])[0] == "1"   # (E7: play=1, the game's loop of it)
        if key not in USE_KEYS and not (play and key in face3d.OBJECT_POSE_KEYS):
            return h._send(400, {"error": "bad request"})
        # (0.99) their body points as fat or pregnant where their body is drawn so: a saved Sim at their own age, a
        # photo Sim (fat or not, never pregnant) from teen to elder, as sim_at_age and photo_face draw them
        flags = (PHOTO_BODIES.get(ps.get("body"), 0) if age in (2, 3, 4) else 0) if ps else face3d.body_flags(sim) if age == own else 0
        if play:
            tick = qs.get("tick", [""])[0]
            if not re.fullmatch(r"(\d{1,6}(\.\d{1,3})?)?", tick):
                return h._send(400, {"error": "bad request"})
            got = use_anim(planner, age, sex, key, face3d.body_shape(flags)[:2], float(tick) if tick else None)
        else:
            got = use_pose(planner, age, sex, key, face3d.body_shape(flags)[:2])
    except Exception:  # noqa: BLE001 - one odd game file shouldn't break the Studio
        got = None
    return h._send(200, got or {"error": "The game hasn't got that pose for this Sim."})


