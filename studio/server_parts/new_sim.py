# Sims 2 Tracker Studio's server: a Sim made without a photo (N1, N2, N4; 2 Jan 2027): how far each face slider goes, a face to start
# from, and a copy of a Sim in the player's game. One of the files studio/studio_server.py runs into its own namespace, in the order of
# SERVER_PARTS.

# ---------------------------------------------------------------- how far each slider goes (N4)
# A slider at 100 here is 1 in the game's units; Create-a-Sim's own go to 1.5 (FUN_00b4bec8). Each of the 57 was drawn at both ends at 1.5 and at
# 2, on children, teens, adults and elders, both sexes, with glasses, a beard and long hair, and ten at a time. Most ends hold to 2. The
# ones here stop sooner, where the next step makes the eyes, lids, lashes or glasses come through, the mouth tear, or the nose fold into
# the face: {slider less its "uumod": (lowest, highest)}.
SLIDER_REACH = {
    "broworbitshape": (-2, 1.5), "browupdown": (-2, 1.5), "browzscale": (-1.5, 2), "cheeksthinfat": (-1, 2), "chintaperflare": (-2, 1.5),
    "earsbigsmall": (-1.5, 1.5), "eyesbackfwd": (-1.5, 1), "eyesbroadnarr": (-1.5, 1.5), "eyesinout": (-1.5, 1.5), "eyesmoonshape": (-1.5, 1.5),
    "eyesrolloutin": (-1.5, 1.5), "eyessmallbig": (-1.5, 1.5), "eyessquintwide": (-1.5, 2), "eyesupdown": (-1.5, 1.5), "faceunarrwide": (-2, 1.5),
    "fat": (-2, 1), "jawsquareangle": (-2, 1.5), "lipzscale": (-1.5, 2), "mouthliprosebudl": (-1.5, 2), "mouthliprosebudu": (-1.5, 2),
    "mouthlipthickthinu": (-2, 1.5), "nosebackfwd": (-1, 2), "nosebridgenarrwide": (-1.5, 2), "noselongshort": (-2, 1.5), "nosenarrwide": (-1.5, 2),
    "nosesmallbig": (-1, 1.5), "nosetiprot": (-1.5, 2), "noseupdown": (-1.5, 1.5), "pinchorpullface": (-1.5, 2)}


def slider_reach(name):
    """[lowest, highest] a slider goes with Wider sliders ticked. One the list doesn't know (from a pack) keeps the game's own 1.5."""
    s = re.sub(r"^uumod", "", name)
    return list(SLIDER_REACH.get(s) or ((-SLIDER_LIMIT, SLIDER_LIMIT) if s in KNOWN_SLIDERS else (-GAME_LIMIT, GAME_LIMIT)))


# (the ones looked at, by name: a slider a later pack or mod adds was not)
KNOWN_SLIDERS = frozenset("""browarchstraight browbackfwd broworbitshape browrolloutin browupdown browzscale cheeksthinfat chinbackfwd chinpointflat
    chintaperflare chinupdown chkbonesfwdback chkbonesupdown chkbonesweakstrong earsbigsmall eyelashbigsmall eyesbackfwd eyesbroadnarr eyesinout
    eyesmoonshape eyesorbitupdown eyesrolloutin eyessmallbig eyessquintwide eyesupdown facelnarrwide faceshortlong faceunarrwide fat foreheadinout
    jawbackfwd jawnarrwide jawsquareangle lipzscale mouthcornersdownup mouthcornersfwdback mouthinout mouthliprosebudl mouthliprosebudu
    mouthlipthickthinl mouthlipthickthinu mouthupdown mouthwidth nosearchscaley nosebackfwd nosebridgenarrwide noseconcaveconvex noselongshort
    nosenarrwide nosenostrilsnarrwide nosesmallbig nosetiprot nosetipturnupdown nosetipupdown noseupdown pinchorpullface underneckupdown""".split())


def face_spread(gf):
    """{sex: {slider: [mean, sd]}}: how real Sims' faces are spread (face_prior.json), for a random face (N1); {} without the game's sliders."""
    if gf is None:
        return {}
    real = _face_prior()
    return {s: {k: real[s][v["name"]] for k, v in gf.sliders.items() if v.get("name") in real[s]} for s in real}


# ---------------------------------------------------------------- an outfit for each occasion (N3)
# What a photo Sim wears for other than every day, beside their everyday clothes ("outfit"): {kind: [top or whole outfit, bottom or ""]}, the game's own
# marks for the kinds. Underwear has no list of its own in face3d (WEAR_CATS), as the Baby planner never asks for it.
WEARS = {"formal": 32, "underwear": 64, "pyjamas": 16, "swimwear": 8, "athletic": 512, "outerwear": 4096}


def _photo_wears(v):
    """A photo Sim's other outfits, checked."""
    bad = Bad("that Sim is damaged")
    if not isinstance(v, dict) or set(v) - set(WEARS):
        raise bad
    out = {}
    for kind in WEARS:
        x = v.get(kind)
        if x is None:
            continue
        if not isinstance(x, list) or len(x) != 2 or not isinstance(x[0], str) or not re.fullmatch(WEAR_KEY, x[0]) or not (x[1] == "" or isinstance(x[1], str) and re.fullmatch(WEAR_KEY, x[1])):
            raise bad
        out[kind] = list(x)
    return out


def underwear_parts(planner, age, sex):
    """The tops, bottoms and full outfits marked as underwear that a Sim of this age and sex can wear, by the rules studio_outfits has for the
    other kinds: none hidden, the game's Create-a-Sim copies left out."""
    import face3d
    idx = planner.install.idx
    cc_from, bit = idx.get("cc_from", 1 << 30), 8 if age == 3 else face3d.AGE_BITS[age]
    return [k for k, v in sorted(idx.get("outfits", {}).items(), key=lambda x: (x[1][0] or "", x[0]))
            if len(v) > 6 and v[5] in (4, 8, 16) and (v[4] or 0) & WEARS["underwear"] and (v[2] or 0) & bit and (not v[3] or v[3] & face3d.GENDER_BITS[sex])
            and not (v[6] or 0) & 1 and not face3d.OUTFIT_BAD.search(v[0] or "")
            and (isinstance(v[1], int) and v[1] >= cc_from or (v[0] or "")[:1] == "pctaeb"[age])]
