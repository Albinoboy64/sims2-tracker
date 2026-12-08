r"""Makes studio\face_prior.json: how real Sims' adult faces use each Create-a-Sim slider, for the photo fit's prior.

    py tools\make_face_prior.py <TS2Anthropometry data folder>

Source: TS2Anthropometry's slider_faces.json (the corrected re-run of 8 Dec 2026): every saved adult face of the
owner's and the premade neighbourhoods, fitted with the game's own formula (templates and sliders, STUDIO_DATA.md
section 7). Faces the formula can't make (R^2 below 0.6) are left out, and on Nostril Width, Upper Lip Pinch and Eye
Closeness values past +-1 are left out as noise (section 1 and 22). Values are on the game's -1.5..+1.5 range.
Written per sex: each slider's mean and standard deviation, keyed by the slider's name as the game's property sets
give it.
"""
import json
import os
import statistics
import sys

NOISY = ("Nostril Width", "Upper Lip Pinch", "Eye Closeness")


def main():
    src = os.path.join(sys.argv[1], "slider_faces.json")
    d = json.load(open(src, encoding="utf-8"))
    out = {"source": "TS2Anthropometry data/slider_faces.json (8 Dec 2026), adult faces with R^2 >= 0.6",
           "units": "slider value on the game's -1.5..+1.5 range", "sexes": {}}
    for sex, band in (("m", "adult_male"), ("f", "adult_female")):
        faces = [f for f in d["bands"][band] if f["r2"] >= 0.6]
        names = sorted(k for k in faces[0]["values"] if not k.startswith("template:"))
        row = {}
        for k in names:
            xs = [f["values"][k] for f in faces if k in f["values"]]
            if k in NOISY:
                xs = [x for x in xs if abs(x) <= 1]
            row[k] = [round(statistics.fmean(xs), 4), round(statistics.pstdev(xs), 4)]
        out["sexes"][sex] = {"faces": len(faces), "sliders": row}
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", "face_prior.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print("wrote", path, {s: v["faces"] for s, v in out["sexes"].items()})


if __name__ == "__main__":
    main()
