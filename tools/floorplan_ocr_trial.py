"""Try text recognition on floorplans, for docs/research/floorplan-reading.md (brief 9). A research script, not part
of the app: it needs RapidOCR and Tesseract.js installed outside the repo.

    <venv with rapidocr>\\Scripts\\python.exe -B tools\\floorplan_ocr_trial.py --node <node.exe> \\
        --tesseract <folder holding node_modules> --work <scratch folder> [--plans <folder of real plans>]

It draws made-up plans with known room sizes (several text heights, plain and coloured, one saved as a poor JPEG),
reads each with them and with Windows' own recognition, puts the text through studio\\roomsizes and counts the rooms read right."""
import argparse
import json
import os
import random
import subprocess
import sys
import time

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from studio import roomsizes  # noqa: E402

NAMES = ["Lounge", "Kitchen", "Dining Room", "Bedroom 1", "Bedroom 2", "Bedroom 3", "Bathroom", "Study", "Utility",
         "En Suite", "Garage", "Conservatory", "Hall", "WC", "Kitchen/Diner", "Sitting Room"]
FONTS = ["arial.ttf", "calibri.ttf", "verdana.ttf"]


def feet(m):
    inches = round(m / 0.0254)
    return f"{inches // 12}'{inches % 12}\""


def draw_plan(path, size_px, seed, coloured, quality=None, imperial=False):
    """A 3 x 2 grid of rooms, each labelled. -> [(name, width, depth)]"""
    rng = random.Random(seed)
    im = Image.new("RGB", (1500, 1000), "white")
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(rng.choice(FONTS), size_px)
    truth = []
    names = rng.sample(NAMES, 6)
    for k, name in enumerate(names):
        x, y = 30 + (k % 3) * 480, 30 + (k // 3) * 470
        if coloured:
            d.rectangle([x, y, x + 480, y + 470], fill=rng.choice(["#e8c9a0", "#d7e3ee", "#e5e5e5", "#cfe0c8"]))
        d.rectangle([x, y, x + 480, y + 470], outline="black", width=10)
        w, h = round(rng.uniform(1.5, 6.5), 2), round(rng.uniform(1.2, 4.5), 2)
        if imperial:      # feet and inches only: the reader gives these back in metres, to 2 places
            w, h = (round(round(v / 0.0254) * 0.0254, 2) for v in (w, h))
            lines = [name, f"{feet(w)} x {feet(h)}"]
        else:
            lines = [name, f"{w:.2f}m x {h:.2f}m", f"({feet(w)} x {feet(h)})"]
        truth.append((name, w, h))
        for i, line in enumerate(lines):
            d.text((x + 240, y + 190 + i * size_px * 1.35), line, font=font, fill="black", anchor="ma")
    im.save(path, quality=quality) if quality else im.save(path)
    return truth


def score(truth, text):
    got = roomsizes.parse(text)
    sizes = {(r.width, r.depth): r.name for r in got}
    right = sum((w, h) in sizes for _, w, h in truth)
    named = sum(sizes.get((w, h), "").replace(" ", "").lower() == n.replace(" ", "").lower() for n, w, h in truth)
    wrong = sum((r.width, r.depth) not in {(w, h) for _, w, h in truth} for r in got)
    return right, named, wrong


def rapid(paths):
    from rapidocr import RapidOCR
    engine = RapidOCR()
    out = {}
    for path in paths:
        began = time.perf_counter()
        res = engine(path)
        took = time.perf_counter() - began
        boxes = res.boxes if res.boxes is not None else []
        items = [(min(p[0] for p in b), min(p[1] for p in b), max(p[0] for p in b), max(p[1] for p in b), t)
                 for b, t in zip(boxes, res.txts or [])]
        out[path] = (roomsizes.read_order(items), took)
    return out


NODE = r"""
const path = require('path'), fs = require('fs');
const [mods, psm, list] = process.argv.slice(2);
const { createWorker } = require(path.join(mods, 'node_modules', 'tesseract.js'));
(async () => {
  const lang = path.join(mods, 'node_modules', '@tesseract.js-data', 'eng', '4.0.0_best_int');
  const w = await createWorker('eng', 1, { langPath: lang, cacheMethod: 'none' });
  await w.setParameters({ tessedit_pageseg_mode: psm, preserve_interword_spaces: '1' });
  const out = {};
  for (const p of JSON.parse(fs.readFileSync(list, 'utf8'))) {
    const t0 = performance.now();
    const { data } = await w.recognize(p, {}, { blocks: true });
    const items = [];
    for (const b of data.blocks || []) for (const g of b.paragraphs) for (const l of g.lines)
      items.push([l.bbox.x0, l.bbox.y0, l.bbox.x1, l.bbox.y1, l.text.trim()]);
    out[p] = [items, (performance.now() - t0) / 1000];
  }
  await w.terminate();
  process.stdout.write(JSON.stringify(out));
})();
"""


def tesseract(paths, node, mods, work, psm, scale):
    script, listing = os.path.join(work, "tess.js"), os.path.join(work, "list.json")
    with open(script, "w", encoding="utf-8") as f:
        f.write(NODE)
    scaled = {}
    for p in paths:
        q = p
        if scale != 1:
            im = Image.open(p).convert("RGB")
            q = os.path.join(work, f"x{scale}_" + os.path.splitext(os.path.basename(p))[0] + ".png")
            im.resize((im.width * scale, im.height * scale), Image.LANCZOS).save(q)
        scaled[q] = p
    with open(listing, "w", encoding="utf-8") as f:
        json.dump(list(scaled), f)
    done = subprocess.run([node, script, mods, str(psm), listing], capture_output=True, check=True, encoding="utf-8")
    return {scaled[q]: (roomsizes.read_order([tuple(i) for i in items]), took)
            for q, (items, took) in json.loads(done.stdout).items()}


WINDOWS = r"""
param([string]$Folder, [int]$Scale = 1)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait() | Out-Null; $t.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { throw "no OCR language installed" }
$out = @{}
foreach ($p in Get-ChildItem $Folder -File | ? { $_.Name -match '^(plan|imp|real)_.*\.(png|jpg)$' }) {
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p.FullName)) ([Windows.Storage.StorageFile])
  $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $tf = [Windows.Graphics.Imaging.BitmapTransform]::new()
  $tf.ScaledWidth = $dec.PixelWidth * $Scale; $tf.ScaledHeight = $dec.PixelHeight * $Scale
  $tf.InterpolationMode = 'Fant'
  $bmp = Await ($dec.GetSoftwareBitmapAsync('Bgra8', 'Premultiplied', $tf, 'IgnoreExifOrientation', 'DoNotColorManage')) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $res = Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
  $lines = @(foreach ($l in $res.Lines) {
    $r = @($l.Words | % { $_.BoundingRect })
    ,@(($r.X | measure -Min).Minimum, ($r.Y | measure -Min).Minimum, ($r | % { $_.X + $_.Width } | measure -Max).Maximum, ($r | % { $_.Y + $_.Height } | measure -Max).Maximum, $l.Text) })
  $out[$p.FullName] = @($lines, $sw.Elapsed.TotalSeconds)
  $stream.Dispose()
}
$out | ConvertTo-Json -Depth 5 -Compress
"""


def windows(paths, work, scale):
    """Windows' own text recognition (Windows.Media.Ocr), through Windows PowerShell. Reads copies named
    plan_*, imp_* or real_* in a folder of their own."""
    folder, script = os.path.join(work, f"win{scale}"), os.path.join(work, "winocr.ps1")
    os.makedirs(folder, exist_ok=True)
    copies = {}
    for p in paths:
        name = os.path.basename(p)
        if not name.startswith(("plan_", "imp_")):
            name = "real_" + name
        copies[os.path.join(folder, name)] = p
        with open(p, "rb") as src, open(os.path.join(folder, name), "wb") as dst:
            dst.write(src.read())
    with open(script, "w", encoding="utf-8") as f:
        f.write(WINDOWS)
    done = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, folder,
                           str(scale)], capture_output=True, check=True, encoding="utf-8", errors="replace")
    got = {os.path.basename(k): v for k, v in json.loads(done.stdout, strict=False).items()}
    return {p: (roomsizes.read_order([tuple(i) for i in got[os.path.basename(q)][0]]), got[os.path.basename(q)][1])
            for q, p in copies.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("--node", "--tesseract", "--work"):
        ap.add_argument(name, required=True)
    ap.add_argument("--plans", help="a folder of real plans: their text is printed, not scored")
    a = ap.parse_args(argv)
    os.makedirs(a.work, exist_ok=True)
    cases = {}
    for size in (28, 18, 13, 10):
        for n, (coloured, quality) in enumerate(((False, None), (True, None), (True, 55))):
            path = os.path.join(a.work, f"plan_{size}_{n}." + ("jpg" if quality else "png"))
            cases[path] = (size, draw_plan(path, size, size * 10 + n, coloured, quality))
    for size in (28, 18, 13, 10):
        for n, coloured in enumerate((False, True)):
            path = os.path.join(a.work, f"imp_{size}_{n}.png")
            cases[path] = (size, draw_plan(path, size, size * 10 + 5 + n, coloured, imperial=True))
    runs = {"RapidOCR (PP-OCRv6 small)": rapid(list(cases))}
    for scale in (1, 2, 3):
        runs[f"Windows OCR, {scale}x"] = windows(list(cases), a.work, scale)
    for label, psm, scale in (("Tesseract, default layout", 3, 1), ("Tesseract, sparse text", 11, 1),
                              ("Tesseract, sparse text, 2x", 11, 2)):
        runs[label] = tesseract(list(cases), a.node, a.tesseract, a.work, psm, scale)
    for label, got in runs.items():
        print(f"\n{label}")
        for kind, prefix in (("metric and imperial", "plan_"), ("imperial only", "imp_")):
            total = [0, 0, 0, 0]
            by_size = []
            for size in (28, 18, 13, 10):
                these = [p for p in cases if cases[p][0] == size and os.path.basename(p).startswith(prefix)]
                r, n, w = (sum(v) for v in zip(*(score(cases[p][1], got[p][0]) for p in these)))
                of = sum(len(cases[p][1]) for p in these)
                total = [total[0] + r, total[1] + n, total[2] + w, total[3] + of]
                by_size.append(f"{size} px {r}/{of}")
            print(f"  {kind}: sizes {total[0]}/{total[3]}, with name {total[1]}/{total[3]}, wrong {total[2]} "
                  f"({', '.join(by_size)})")
        secs = sorted(t for _, t in got.values())
        print(f"  median {secs[len(secs) // 2]:.2f} s a plan")
    if a.plans:
        real = [os.path.join(a.plans, n) for n in sorted(os.listdir(a.plans)) if n.lower().endswith((".jpg", ".png"))]
        for label, got in (("RapidOCR", rapid(real)),
                           ("Tesseract sparse", tesseract(real, a.node, a.tesseract, a.work, 11, 1))):
            for p, (text, took) in got.items():
                print(f"\n== {label}: {os.path.basename(p)} ({took:.1f} s)\n{text[:700]!r}")


if __name__ == "__main__":
    main()
