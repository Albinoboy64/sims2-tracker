"""Makes studio/web/clothes_looks.json: what the picture-matching model makes of each of the game's own everyday clothes (P1, 30 Dec 2026).

    python -B tools/clothes_looks.py --page [Adult-f ...]           prints the script to run in a scratch tracker's page, for everyone or these
    python -B tools/clothes_looks.py <figures.json> [... out.json]  makes the file from what it gave

The page script draws one colour of each shape in grey on the plain figure, as web/scene/clothes_match.js does (the top half, the legs, all
of it), and gives {"looks": {"Age|sex|shape": [768 numbers, ...]}}: window.__done, once it's there. Run it on a scratch tracker with all the packs, no
Downloads and the model on it, and again whenever the model (studio/server_parts/into_the_game.py's MODEL) or how clothes are drawn changes.
"photo", what photos of people share in each view ({"up", "low", "whole": numbers}), is the mean of StudioScene.shapeOfPhoto over photos that may
be used for setting a rule (the 64 of Fashionpedia's tuning half under CC BY or BY-SA, none of the non-commercial ones; STAGE_LEDGER); without it the file's own is kept."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
VIEWS = ("up", "low", "whole")
PAGE = r"""(async () => {
  Studio.here = true; await Studio.scene({}); for (let k = 0; k < 200 && !(window.StudioScene?.state?.open && StudioScene.state.scene); k++) await new Promise(r => setTimeout(r, 300));
  const SS = StudioScene, hood = SS.state.scene.hood, looks = {}, bright = c => c ? Math.abs(150 - (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])) : 0;
  for (const who of WHO) for (const part of ["", "&part=bottom"]) {
    const [age, sex] = who.split("-");
    const all = []; let total = 1;
    for (let from = 0; from < total; from += 80) { const g = await (await fetch(`/api/studio/photo/outfits.json?hood=${hood}&age=${age}&sex=${sex}&from=${from}&n=80${part}`)).json(); if (g.error) throw new Error(g.error); total = g.total; all.push(...g.items); if (!g.items.length) break; }
    const groups = new Map(); for (const x of all) if (!x[2] && x[3]) { const k = SS.shapeStem(x); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(x); }
    for (const xs of groups.values()) {   // (the colour that shows the most: neither dark nor white)
      const x = xs.sort((a, b) => bright(a[3].top) + bright(a[3].low) - bright(b[3].top) - bright(b[3].low))[0], v = await SS.shapeLookOf(x, age, sex);
      window.__say = age + sex + x[1]; if (v) looks[SS.shapeId(x, age, sex)] = v;
    }
  }
  return {looks};
})().then(v => window.__done = JSON.stringify(v), e => window.__done = "ERR " + (e && e.stack || e)); "going"
"""


def main():
    everyone = [a + "-" + s for a in ("Adult", "Teen", "Child", "Elder") for s in "fm"]
    if sys.argv[1:2] == ["--page"]:
        return print(PAGE.replace("WHO", json.dumps([x for x in everyone if x in sys.argv[2:] or not sys.argv[2:]])))
    if len(sys.argv) < 2:
        return print(__doc__)
    from hair_looks import pack
    from studio.studio_server import MODEL
    files = sys.argv[1:]
    out = files.pop() if len(files) > 1 else os.path.join(HERE, "studio", "web", "clothes_looks.json")
    got = {"looks": {}}
    for name in files:
        with open(name, encoding="utf-8") as f:
            more = json.load(f)
        got = {**got, **more, "looks": {**got["looks"], **more.get("looks", {})}}
    bad = [k for k, v in got["looks"].items() if len(v) != len(VIEWS) or any(len(x) != 768 for x in v)]
    if bad:
        raise SystemExit("these have no numbers: " + ", ".join(bad[:10]))
    if got.get("photo"):
        photo = {**{v: pack([got["photo"][v]], 1) for v in VIEWS}, "size": {v: round(math.sqrt(sum(x * x for x in got["photo"][v])), 4) for v in VIEWS}}
    else:
        with open(out, encoding="utf-8") as f:
            photo = json.load(f)["photo"]
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"model": MODEL["sha256"][:16], "photo": photo, "looks": {k: pack(got["looks"][k], len(VIEWS)) for k in sorted(got["looks"])}}, f, separators=(",", ":"))
    print(len(got["looks"]), "shapes,", os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
