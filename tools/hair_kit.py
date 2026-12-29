"""Puts together the hair maker's download (studio/hairkit.py) and writes studio/hair_kit.json.

    py -3.15 -B tools\\hair_kit.py <folder with onnx\\, wheels\\ and the Python zip> <empty folder for the release's files> [--url=<release's address>]

onnx\\ is what tools/hair_model_export.py wrote; wheels\\ the libraries' own files from PyPI and the zip python.org's embeddable Python, both as downloaded (SOURCES.txt
beside them has where each came from, its hash and its licence). The libraries go in one zip without what the hair maker never uses. Nothing is uploaded here."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = [n + e for n in ("enc", "dit0", "dit1", "dit2", "dit3", "lat", "ask") for e in (".onnx", "32.onnx", ".data")] + ["face_detection_yunet_2023mar.onnx"]
LEFT_OUT = ("onnx-", "packaging-")                                   # (wheels only the libraries' own extras ask for)
SKIP = ("/tests/", "/test/", "/_pyinstaller/", "/include/", "/doc/")   # (inside a wheel: what a program running them doesn't read)
# (.pyi stays: scikit-image reads its own to find its parts)
SKIP_ENDS = (".lib", ".a", ".h", ".pxd", ".c", ".cpp")
WHEN = (2026, 1, 1, 0, 0, 0)


def libraries(wheels, out):
    """One zip of the wheels' files, the same bytes every time."""
    names = {}
    for w in sorted(os.listdir(wheels)):
        if not w.endswith(".whl") or w.startswith(LEFT_OUT):
            continue
        z = zipfile.ZipFile(os.path.join(wheels, w))
        for i in z.infolist():
            n = i.filename
            if n.endswith("/") or any(s in "/" + n for s in SKIP) or n.endswith(SKIP_ENDS) or ".data/" in n or n == "cv2/opencv_videoio_ffmpeg" or "videoio_ffmpeg" in n:
                continue
            names[n] = (z, i)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as to:
        for n in sorted(names):
            z, i = names[n]
            to.writestr(zipfile.ZipInfo(n, WHEN), z.read(i), zipfile.ZIP_DEFLATED, 9)
    return sum(i.file_size for _, i in names.values())


def entry(path, to, name=None, **more):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return {"name": name or os.path.basename(path), "size": os.path.getsize(path), "sha256": h.hexdigest(), "to": to, **more}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("made")
    a.add_argument("out")
    a.add_argument("--url", default="")
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if os.listdir(a.out):
        sys.exit("%s isn't empty" % a.out)
    py = next(n for n in sorted(os.listdir(a.made)) if n.startswith("python-") and n.endswith("-embed-amd64.zip"))
    shutil.copyfile(os.path.join(a.made, py), os.path.join(a.out, py))
    lib = os.path.join(a.out, "hair-libraries.zip")
    unpacked = libraries(os.path.join(a.made, "wheels"), lib) + sum(i.file_size for i in zipfile.ZipFile(os.path.join(a.out, py)).infolist())
    files = [entry(os.path.join(a.out, py), "py", zip=True), entry(lib, "lib", zip=True)]
    for n in MODEL:
        try:
            os.link(os.path.join(a.made, "onnx", n), os.path.join(a.out, n))   # (3.7 GB: no second copy on the same disk)
        except OSError:
            shutil.copyfile(os.path.join(a.made, "onnx", n), os.path.join(a.out, n))
        files.append(entry(os.path.join(a.out, n), "onnx"))
        unpacked += files[-1]["size"]
    with open(os.path.join(ROOT, "studio", "hair_kit.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"url": a.url, "unpacked": unpacked, "files": files}, f, indent=1)
        f.write("\n")
    print("%d files, %.2f GB to download, %.2f GB on the disk" % (len(files), sum(m["size"] for m in files)/1e9, unpacked/1e9))


if __name__ == "__main__":
    main()
