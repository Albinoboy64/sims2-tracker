"""Names the page's scripts use that nothing declares: a leftover of something taken out stops the page only when that
line runs, so the checks can miss it (8.89: photos couldn't be made into Sims for an afternoon).

    py tools/undeclared.py [node.exe]

Needs Node, which the tracker doesn't use otherwise (its own script reader does the reading; nothing is installed). It's
looked for on PATH, then in ../downloads/nodejs. Prints each name with where it's used, and ends 1 when there are any.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import pagefiles   # noqa: E402

# the browser's own names, which Node hasn't
BROWSER = ("Audio AudioData AudioEncoder CSS DataTransfer DOMMatrix Element EncodedVideoChunk FileReader HTMLCanvasElement Image ImageData IntersectionObserver KeyboardEvent "
           "MediaRecorder MediaStream MutationObserver OfflineAudioContext OffscreenCanvas ResizeObserver VideoDecoder VideoEncoder VideoFrame Worker addEventListener "
           "createImageBitmap devicePixelRatio dispatchEvent document getComputedStyle getSelection history indexedDB innerHeight innerWidth location matchMedia onmessage "
           "outerHeight outerWidth postMessage removeEventListener screen self window").split()


def node():
    found = sys.argv[1:2] or [shutil.which("node")] + sorted(glob.glob(os.path.join(ROOT, "..", "downloads", "nodejs", "*", "node.exe")))
    return next((x for x in found if x and os.path.isfile(x)), None)


def main():
    exe = node()
    if not exe:
        print("Node wasn't found, so nothing was checked.")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        web = os.path.join(ROOT, "studio", "web")
        for f in glob.glob(os.path.join(web, "*.js")):
            with open(os.path.join(tmp, "studio_" + os.path.basename(f)), "w", encoding="utf-8") as out:
                out.write(pagefiles.page_text(web, os.path.basename(f)))   # (with its parts)
        with open(os.path.join(tmp, "page.js"), "w", encoding="utf-8") as out:
            for f in sorted(glob.glob(os.path.join(ROOT, "page", "*.js"))):
                with open(f, encoding="utf-8") as x:
                    out.write(x.read() + "\n")
        r = subprocess.run([exe, "--expose-internals", os.path.join(ROOT, "tools", "undeclared.js"), tmp], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        print(r.stderr[-2000:])
        return 2
    bad = [x for x in r.stdout.splitlines() if x.split(" ")[0] not in BROWSER]
    print("\n".join(bad) or "Every name is declared.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
