"""Sims 2 Tracker Studio: the room labels on a floor plan picture, for the Lot maker's Find the scale (research r26, r28).

Most listing plans print each room's size beside its name ("Kitchen 4.20m x 3.10m", "KITCHEN 14'0"X10'0""), and many
a total ("Approx. Gross Internal Area 74.3 sq m"). Windows' own text recognition (Windows.Media.Ocr, on every Windows
10 and 11 PC with an English language pack; nothing to download) reads the picture at two and three times its size,
through Windows PowerShell, as the 13 Dec reading study did (tools/floorplan_ocr_trial.py). Each group of lines is read
by roomsizes.parse and kept with its box, in the picture's own pixels, so the page can measure the room round it.
The picture is written to a file of its own for the reading and deleted after; nothing leaves the PC."""
import json
import os
import re
import subprocess
import tempfile

import discovery
from studio import roomsizes

PASSES = (2, 3)            # times the picture's size each reading is made at (r28: both together read the most)
LONGEST = 4000             # pixels: a bigger picture is read at its own size or less, not two or three times it
TIMEOUT = 90               # seconds for both readings
MAX_BYTES = 40_000_000

# (the picture's path and the passes come in through the environment, so the script itself is always the same text)
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait() | Out-Null; $t.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { '{"none": true}'; exit 0 }
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:S2T_PLAN_PICTURE)) ([Windows.Storage.StorageFile])
$out = @{}
foreach ($scale in ($env:S2T_PLAN_PASSES -split ',')) {
  $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $k = [double]$scale
  $big = [Math]::Max($dec.PixelWidth, $dec.PixelHeight)
  if ($big * $k -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension) { $k = [Windows.Media.Ocr.OcrEngine]::MaxImageDimension / $big }
  $tf = [Windows.Graphics.Imaging.BitmapTransform]::new()
  $tf.ScaledWidth = [uint32]($dec.PixelWidth * $k); $tf.ScaledHeight = [uint32]($dec.PixelHeight * $k)
  $tf.InterpolationMode = 'Fant'
  $bmp = Await ($dec.GetSoftwareBitmapAsync('Bgra8', 'Premultiplied', $tf, 'IgnoreExifOrientation', 'DoNotColorManage')) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $res = Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
  $lines = @(foreach ($l in $res.Lines) {
    $r = @($l.Words | % { $_.BoundingRect })
    ,@((($r.X | measure -Min).Minimum / $k), (($r.Y | measure -Min).Minimum / $k), (($r | % { $_.X + $_.Width } | measure -Max).Maximum / $k), (($r | % { $_.Y + $_.Height } | measure -Max).Maximum / $k), $l.Text) })
  $out[$scale] = $lines
  $stream.Dispose()
}
$out | ConvertTo-Json -Depth 5 -Compress
"""

AREA = re.compile(r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:sq\.?\s*m(?:etres|eters)?\b|m2\b|m²|square\s+met(?:re|er)s)", re.I)
AREA_FT = re.compile(r"(\d{1,3}(?:,\d{3})*|\d{1,5})(?:\.\d{1,2})?\s*(?:sq\.?\s*ft\b|ft2\b|ft²|square\s+feet)", re.I)


class Unread(ValueError):
    """The picture couldn't be read, said for the player."""


def read_lines(path, run=subprocess.run):
    """{pass: [(left, top, right, bottom, text)]} in the picture's pixels, from Windows' text recognition; {} when this
    PC has no recogniser for its languages. Raises Unread."""
    env = dict(os.environ, S2T_PLAN_PICTURE=os.path.abspath(path), S2T_PLAN_PASSES=",".join(map(str, PASSES)))
    try:
        done = run([discovery.POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", SCRIPT], capture_output=True, stdin=subprocess.DEVNULL,
                   text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT, env=env, creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        raise Unread("Windows' text reading didn't answer") from None
    if done.returncode != 0:
        raise Unread("Windows' text reading couldn't open the picture")
    try:
        got = json.loads(done.stdout.strip() or "{}", strict=False)
    except ValueError:
        raise Unread("Windows' text reading gave an answer the tracker can't read") from None
    if not isinstance(got, dict) or got.get("none"):
        return {}
    out = {}
    for k, lines in got.items():
        rows = lines if isinstance(lines, list) else []
        if rows and not isinstance(rows[0], list):       # (ConvertTo-Json flattens a single line)
            rows = [rows]
        out[k] = [tuple(r) for r in rows if isinstance(r, list) and len(r) == 5 and isinstance(r[4], str)
                  and all(isinstance(v, (int, float)) for v in r[:4])]
    return out


_FI = r"\d{1,3}'\d{1,2}\""   # (feet and inches as the fixes below leave them: 14'0")


def slips(text):
    """Text reading's usual slips in feet and inches put right (r28's real listing plan, read by Windows): the
    feet mark lost ("140\"" for 14'0\"; "1010\"" is left, as 10'0\" or 10'10\"), a space for it after the "x" ("X5 0\""), and no "x"
    between the two sides ("14'0\" 12'8\"")."""
    t = re.sub(r"(?<![\d'.])(\d{1,2})(\d)\"(?!\d)", "\\1'\\2\"", text)
    t = re.sub(r"(?<=[xX])(\d{1,2}) (\d{1,2})\"", "\\1'\\2\"", t)
    return re.sub(rf"({_FI})[ ]+(?={_FI})", r"\1X", t)


def labels(passes):
    """{"rooms": [{"name", "width", "depth" (metres), "max", "box": [left, top, right, bottom]}], "area": square metres
    or None, "text": every line read}, from read_lines' passes: each group of lines parsed on its own, the same room
    read in two passes kept once (the first), also when its name reads differently in each."""
    rooms, seen, text = [], set(), []
    for k in sorted(passes, key=str):
        for box, said in roomsizes.blocks(passes[k]):
            text.append(said)
            for r in roomsizes.parse(slips(said)):
                key = (r.name.lower(), r.width, r.depth)
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                if any(abs(cx - s[1]) < (60 if key == s[0] else 30) and abs(cy - s[2]) < (60 if key == s[0] else 30) for s in seen):   # (one label, read in two passes)
                    continue
                seen.add((key, cx, cy))
                rooms.append({"name": r.name, "width": r.width, "depth": r.depth, "max": r.max,
                              "box": [round(v, 1) for v in box]})
    joined = "\n".join(text)
    area = None
    m = AREA.search(joined)
    if m:
        area = float(m.group(1).replace(",", "."))
    else:
        m = AREA_FT.search(joined)
        if m:
            area = round(float(m.group(1).replace(",", "")) * 0.09290304, 1)
    return {"rooms": rooms, "area": area if area and 5 <= area <= 5000 else None, "text": joined[:4000]}


MAX_PIXELS = 50_000_000   # (a phone photo is about 12 million)


def picture_size(data):
    """(width, height) from a PNG, JPEG, BMP or GIF's own header, read before Windows decodes it; (0, 0) if not found."""
    import struct
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            return struct.unpack(">II", data[16:24])
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", data[6:10])
        if data[:2] == b"BM":
            w, h = struct.unpack("<ii", data[18:26])
            return abs(w), abs(h)
        if data[:3] == b"\xff\xd8\xff":
            at = 2
            while at + 9 < len(data):
                if data[at] != 0xFF:
                    return 0, 0
                marker = data[at + 1]
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    at += 2
                    continue
                size = struct.unpack(">H", data[at + 2:at + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", data[at + 5:at + 9])
                    return w, h
                at += 2 + size
    except struct.error:
        pass
    return 0, 0


def read_picture(data, folder, run=subprocess.run):
    """labels() for a picture's bytes (PNG, JPEG, BMP or GIF), written to a file of its own in `folder` and deleted
    after. {"rooms": [], "area": None, "text": "", "none": True} when Windows has no text reading here. Raises Unread."""
    if not data or len(data) > MAX_BYTES:
        raise Unread("that picture is too big")
    kind = (".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".jpg" if data[:3] == b"\xff\xd8\xff"
            else ".bmp" if data[:2] == b"BM" else ".gif" if data[:6] in (b"GIF87a", b"GIF89a") else None)
    if not kind:
        raise Unread("that file isn't a picture the tracker can read")
    w, h = picture_size(data)
    if not w or not h:
        raise Unread("that file isn't a picture the tracker can read")
    if w * h > MAX_PIXELS:   # (a small file can say it's 50,000 pixels square: readiness review)
        raise Unread("that picture is too big")
    os.makedirs(folder, exist_ok=True)
    fd, path = tempfile.mkstemp(suffix=kind, prefix="plan-", dir=folder)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        passes = read_lines(path, run)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if not passes:
        return {"rooms": [], "area": None, "text": "", "none": True}
    return labels(passes)
