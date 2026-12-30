"""Makes studio/web/hair_looks.json: what the picture-matching model makes of each of the game's own hairstyles (637, 28 Dec 2026).

    python -B tools/hair_looks.py --page                    prints the script to run in a scratch tracker's page
    python -B tools/hair_looks.py <figures.json> [out.json] makes the file from what it gave

The page script draws every one of the game's hairstyles in brown on the plain head, as web/scene/hair_match.js does (face on and part
turned), and gives {"Age|sex|name": [768 numbers, ...]}: window.__done, once it's there. Run it on a scratch tracker with all the packs, no
Downloads and the model on it (about 20 minutes), and again whenever the model (studio/server_parts/into_the_game.py's MODEL) or how hair is drawn changes.
Each view is kept as signed bytes, the largest 127, in base64, as hairPack packs it. Pictures aren't kept."""
import base64, json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWS = 2
PAGE = r"""(async () => {
  Studio.here = true; await Studio.scene({}); for (let k = 0; k < 200 && !(window.StudioScene?.state?.open && StudioScene.state.scene); k++) await new Promise(r => setTimeout(r, 300));
  const SS = StudioScene, hood = SS.state.scene.hood, out = {};
  for (const age of ["Adult", "Teen", "Child", "Elder"]) for (const sex of ["f", "m"]) {
    const map = await SS.headMap(sex, age), all = []; let total = 1;
    for (let from = 0; from < total; from += 80) { const g = await (await fetch(`/api/studio/photo/hairs.json?hood=${hood}&age=${age}&sex=${sex}&box=-1,1,0.5,2&from=${from}&n=80`)).json(); if (g.error) throw new Error(g.error); total = g.total; all.push(...g.items); if (!g.items.length) break; }
    const groups = new Map(); for (const [key, name, file, b, colour, stamp] of all) if (b && !file) { if (!groups.has(b)) groups.set(b, []); groups.get(b).push([key, name, file, colour, stamp]); }
    for (const cs of groups.values()) { const v = await SS.hairLookOf(["", "", "", 0, cs], age, sex, map); window.__say = age + sex + cs[0][1]; if (v) out[`${age}|${sex}|${SS.hairIn(cs, "brown")[1]}`] = v; }
  }
  return out;
})().then(v => window.__done = JSON.stringify(v), e => window.__done = "ERR " + (e && e.stack || e)); "going"
"""


def pack(views, most_views=VIEWS):
    out = bytearray()
    for v in views[:most_views]:
        most = max(map(abs, v)) or 1
        out += bytes(int(x / most * 127 + (0.5 if x >= 0 else -0.5)) & 255 for x in v)
    return base64.b64encode(bytes(out)).decode()


def main():
    if sys.argv[1:] == ["--page"]:
        return print(PAGE)
    if not 2 <= len(sys.argv) <= 3:
        return print(__doc__)
    sys.path.insert(0, HERE)
    from studio.studio_server import MODEL
    with open(sys.argv[1], encoding="utf-8") as f:
        got = json.load(f)
    bad = [k for k, v in got.items() if len(v) < VIEWS or any(len(x) != 768 for x in v)]
    if bad:
        raise SystemExit("these have no numbers: " + ", ".join(bad[:10]))
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "studio", "web", "hair_looks.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"model": MODEL["sha256"][:16], "looks": {k: pack(got[k]) for k in sorted(got)}}, f, separators=(",", ":"))
    print(len(got), "hairstyles,", os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
