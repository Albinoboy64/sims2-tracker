"""(Studio 0.67, B13) Writes heads.json for heads_blender.py: 48 MakeHuman heads, men and women, child, teen, adult and
elder, an average head per sex and age (equal mix, no shape targets) and five varied ones (random paired face
targets, skins and hair), each in four views: front (85 mm at 1.2 m), turned 15 and 30 degrees, and a selfie (26 mm at
0.4 m). Fixed seed, so the set is the same every run.
Usage: python make_heads.py <heads.json>"""
import json, random, sys
rnd = random.Random(1313)
BANDS = {"child": 0.13, "teen": 0.28, "adult": 0.54, "elder": 0.88}
SKIN_AGE = {"child": "young", "teen": "young", "adult": "middleage", "elder": "old"}
TONES = ["african", "asian", "caucasian"]
PAIRS = {  # (a target pair: the decrease and increase ends; l/r ones set the same both sides)
 "head-scale-horiz": ("decr", "incr"), "head-scale-vert": ("decr", "incr"), "head-fat": ("decr", "incr"), "head-angle": ("in", "out"),
 "nose-scale-horiz": ("decr", "incr"), "nose-scale-vert": ("decr", "incr"), "nose-scale-depth": ("decr", "incr"), "nose-trans": ("down", "up"),
 "nose-point-width": ("decr", "incr"), "nose-hump": ("decr", "incr"), "nose-nostrils-width": ("decr", "incr"), "nose-curve": ("concave", "convex"),
 "mouth-scale-horiz": ("decr", "incr"), "mouth-scale-vert": ("decr", "incr"), "mouth-trans": ("down", "up"), "mouth-lowerlip-volume": ("decr", "incr"),
 "mouth-upperlip-volume": ("decr", "incr"), "mouth-angles": ("down", "up"),
 "chin-width": ("decr", "incr"), "chin-height": ("decr", "incr"), "chin-prominent": ("decr", "incr"), "chin-jaw-drop": ("decr", "incr"),
 "forehead-scale-vert": ("decr", "incr"), "forehead-trans": ("backward", "forward"), "eyebrows-trans": ("down", "up"), "eyebrows-angle": ("down", "up"),
 "eye-scale": ("decr", "incr"), "eye-trans": ("down", "up"), "eye-height2": ("decr", "incr"), "eye-trans-io": ("in", "out"),
 "cheek-bones": ("decr", "incr"), "cheek-volume": ("decr", "incr"), "ear-scale": ("decr", "incr"),
}
LR = {"eye-scale", "eye-trans", "eye-height2", "eye-trans-io", "cheek-bones", "cheek-volume", "ear-scale"}
def targets():
    out = {}
    for k, (lo, hi) in PAIRS.items():
        v = max(-0.8, min(0.8, rnd.gauss(0, 0.35)))
        if abs(v) < 0.05: continue
        end = hi if v > 0 else lo
        base = "eye-trans" if k == "eye-trans-io" else k
        name = f"{base}-{end}"
        for side in (("l-", "r-") if k in LR else ("",)):
            out[side + name] = round(abs(v), 3)
    return out
VIEWS = [{"name": "front", "yaw": 0, "lens": 85, "dist": 1.2}, {"name": "turn15", "yaw": 15, "lens": 85, "dist": 1.2},
         {"name": "turn30", "yaw": 30, "lens": 85, "dist": 1.2}, {"name": "selfie", "yaw": 0, "lens": 26, "dist": 0.4}]
HAIR = {"m": ["short01", "short02", "short03", "short04"], "f": ["bob01", "bob02", "long01", "ponytail01", "braid01", "short04"]}
CLOTHES = {"m": ["male_casualsuit01", "male_casualsuit02", "male_casualsuit03", "male_casualsuit04", "male_casualsuit05", "male_casualsuit06"],
           "f": ["female_casualsuit01", "female_casualsuit02", "female_sportsuit01"]}
heads = []
for sex in "mf":
    for band, age in BANDS.items():
        for i in range(6):
            avg = i == 0
            tone = TONES[(i + (sex == "f")) % 3] if not avg else "caucasian"
            race = {t: 1 / 3 for t in TONES} if avg else {t: (0.7 if t == tone else 0.15) for t in TONES}
            g = 1.0 if sex == "m" else 0.0
            macro = {"gender": g, "age": age, "muscle": 0.5 if avg else round(rnd.uniform(0.35, 0.65), 3), "weight": 0.5 if avg else round(rnd.uniform(0.35, 0.7), 3),
                     "proportions": 0.5, "height": 0.5, "cupsize": 0.5, "firmness": 0.5, "race": race}
            skin = f"{SKIN_AGE[band]}_{tone}_{'male' if sex == 'm' else 'female'}"
            heads.append({"name": f"{sex}{band}{'avg' if avg else i}", "sex": sex, "band": band, "macro": macro, "targets": {} if avg else targets(),
                          "skin": skin, "brows": rnd.choice([f"eyebrow{n:03d}" for n in range(1, 13)]), "hair": rnd.choice(HAIR[sex]),
                          "clothes": rnd.choice(CLOTHES[sex]), "light": {"side": rnd.choice([1, -1]), "key": rnd.choice([100, 120, 150]), "warm": rnd.random() < 0.4},
                          "views": VIEWS})
json.dump(heads, open(sys.argv[1], "w"), indent=1)
print(len(heads), "heads")
