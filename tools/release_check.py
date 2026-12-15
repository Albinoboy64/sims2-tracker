"""After a release (release tooling (e), 15 Dec 2026): the zip as players get it, tried in a scratch folder.

    py -B tools\\release_check.py v7.95 [--previous v7.94] [--port 8853] [--keep]

1. Downloads the release's zip from GitHub and checks it against the SHA-256 GitHub gives for it.
2. Downloads the previous release's zip the same way (the newest published release before it, unless --previous).
3. Unpacks both in a scratch folder and starts the previous one on an empty game folder there, so it makes its data
   as a player's copy would; then closes it.
4. Starts the new one on that same data, checks it answers with the new version and settles, and closes it.

Each copy runs with its own runtime through tools\\scratch_server.py (copied in), so it never looks at the real save
folder, never checks for updates and stays off the owner's ports. The scratch folder is deleted afterwards unless
--keep. It stops with a plain message at the first problem.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from speed_check import _get, _post, _until  # noqa: E402

TOP = "Sims 2 Tracker"


def _gh(*args):
    r = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"gh {' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def releases():
    """Published, non-pre-release versions, newest first: [{"tag", "zip": {"name", "digest"}}]."""
    out = []
    for rel in json.loads(_gh("api", "repos/{owner}/{repo}/releases?per_page=30")):
        if rel.get("draft") or rel.get("prerelease") or not str(rel.get("tag_name", "")).startswith("v"):
            continue
        z = next((a for a in rel.get("assets", []) if a["name"].lower().endswith(".zip")), None)
        if z:
            out.append({"tag": rel["tag_name"], "zip": {"name": z["name"], "digest": z.get("digest") or ""}})
    return out


def previous_of(tag, rels):
    tags = [r["tag"] for r in rels]
    if tag not in tags:
        sys.exit(f"{tag} isn't a published release.")
    k = tags.index(tag)
    return tags[k + 1] if k + 1 < len(tags) else None


def fetch(rel, where):
    """The release's zip downloaded, checked against GitHub's SHA-256, and unpacked: the copy's folder."""
    folder = os.path.join(where, rel["tag"])
    os.makedirs(folder)
    _gh("release", "download", rel["tag"], "-p", rel["zip"]["name"], "-D", folder)
    path = os.path.join(folder, rel["zip"]["name"])
    with open(path, "rb") as f:
        got = "sha256:" + hashlib.sha256(f.read()).hexdigest()
    if rel["zip"]["digest"] and got != rel["zip"]["digest"]:
        sys.exit(f"{rel['tag']}'s zip from GitHub doesn't match GitHub's checksum ({got} vs {rel['zip']['digest']}).")
    with zipfile.ZipFile(path) as z:
        z.extractall(folder)
    os.remove(path)
    top = os.path.join(folder, TOP)
    tools = os.path.join(top, "app", "tools")
    os.makedirs(tools, exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "tools", "scratch_server.py"), tools)
    return top


def run_copy(top, scratch, port, want=None):
    """Start a copy on the scratch folder, wait until it answers and settles, close it. Its /api/status."""
    base = f"http://127.0.0.1:{port}"
    py = os.path.join(top, "runtime", "python.exe")
    with open(os.path.join(scratch, "tracker-run.log"), "a", encoding="utf-8") as log:
        proc = subprocess.Popen([py, "-B", os.path.join(top, "app", "tools", "scratch_server.py"), scratch, "--port", str(port)],
                                cwd=os.path.join(top, "app"), stdout=log, stderr=subprocess.STDOUT)
        try:
            _until("the tracker to answer", lambda: proc.poll() is None and _get(base, "/api/status", 2) or proc.poll() is not None)
            if proc.poll() is not None:
                sys.exit(f"{top} stopped as it started (exit {proc.returncode}); its output is in {scratch}\\tracker-run.log.")
            _until("it to settle", lambda: not _get(base, "/api/status", 10)["progress"].get("busy"), 0.5)
            status = _get(base, "/api/status", 10)
            if want and status.get("version") != want:
                sys.exit(f"The copy answered as {status.get('version')}, not {want}.")
        finally:
            try:
                _post(base, "/api/quit", {"instance": _get(base, "/api/status", 10)["instance"]}, 10)
            except (OSError, KeyError, TypeError, ValueError):
                pass
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    return status


def check(tag, previous=None, port=8853, keep=False):
    if 8722 <= port < 8800:
        sys.exit("Ports 8722 to 8799 are kept for the owner's tracker: use another one.")
    rels = releases()
    previous = previous or previous_of(tag, rels)
    by_tag = {r["tag"]: r for r in rels}
    where = tempfile.mkdtemp(prefix="release-check-")
    try:
        scratch = os.path.join(where, "scratch")
        os.makedirs(os.path.join(scratch, "game", "Neighborhoods"))
        new = fetch(by_tag[tag], where)
        if previous:
            old = fetch(by_tag[previous], where)
            run_copy(old, scratch, port)
            print(f"release check: {previous} made its data")
        status = run_copy(new, scratch, port, want=tag.lstrip("v"))
        print(f"release check: {tag} from GitHub started on {previous or 'fresh'} data, answered as {status.get('version')} "
              f"and closed")
    finally:
        if keep:
            print(f"kept {where}")
        else:
            shutil.rmtree(where, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description="Try a published release as players get it.")
    ap.add_argument("tag")
    ap.add_argument("--previous")
    ap.add_argument("--port", type=int, default=8853)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    check(a.tag, a.previous, a.port, a.keep)


if __name__ == "__main__":
    main()
