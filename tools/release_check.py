"""After a release (release tooling (e), 15 Dec 2026): the zip as players get it, tried in a scratch folder.

    py -B tools\\release_check.py v7.95 [--previous v7.94] [--port 8853] [--keep]

1. Downloads the release's zip from GitHub and checks it against the SHA-256 GitHub gives for it.
2. Downloads the previous release's zip the same way (the newest published release before it, unless --previous).
3. Unpacks both in a scratch folder and starts the previous one on an empty game folder there, so it makes its data
   as a player's copy would; then closes it.
4. Starts the new one on that same data, checks it answers with the new version and settles, and closes it.
5. Updates the previous copy to the new release with the previous release's own updater, as a player's Update
   button would (tools\\update_drive.py, run with that copy's Python, downloading from GitHub). When both releases
   know about file lists (7.96 and later), it must take the changed-files way; afterwards every program file and the
   launcher must be the same as in the new release's zip, and the updated copy must start on the same data and
   answer as the new version.

Before the release, check_built starts the zip built on this PC in the same way (release.py; by hand, with
--built "dist\\Sims 2 Tracker.zip", on an empty data folder and without GitHub).

Each copy runs with its own runtime through tools\\scratch_server.py (copied in), so it never looks at the real save
folder, never checks for updates and stays off the owner's ports. The scratch folder is deleted afterwards unless
--keep. It stops with a plain message at the first problem.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from speed_check import _get, _post, _until  # noqa: E402

TOP = "Sims 2 Tracker"
APP = TOP + "/app/"
LAUNCHER = TOP + "/Sims 2 Tracker.exe"
KEEP = ("careers.json", "wants.json")   # made on each PC: carried across by the updater, not in the zip
LISTS_FROM = (7, 96)   # the first release whose updater fetches only the changed files


class AtFault(SystemExit):
    """(plan 306) The published copy itself is wrong: the only kind of failure that takes a release back at once."""


class DidntStart(SystemExit):
    """The new copy stopped or didn't answer. On a busy PC that can happen once to a good one, so it's tried again."""


# what the updater says when the release itself is wrong (updater.py), rather than the network or this PC
RELEASE_WRONG = ("didn't offer", "isn't signed", "didn't look right", "unexpectedly large")


def _gh(*args):
    r = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"gh {' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def releases(trial=None):
    """Published versions that everyone is offered, newest first, and the trial version `trial` if it's named:
    [{"tag", "zip": {"name", "digest"}}]."""
    out, rels, page = [], [], 0
    while len(rels) == page * 100:   # (27 Dec 2026: every page. The newest 30 were all trials by 8.82, so 8.52 wasn't among them)
        page += 1
        rels += json.loads(_gh("api", f"repos/{{owner}}/{{repo}}/releases?per_page=100&page={page}"))
    for rel in rels:
        if rel.get("draft") or rel.get("prerelease") and rel.get("tag_name") != trial or not str(rel.get("tag_name", "")).startswith("v"):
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


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(1 << 20), b""):
            h.update(piece)
    return h.hexdigest()


def zip_manifest(z):
    """{path inside the copy's folder: SHA-256} of what an update replaces: app\\ and the launcher."""
    return {n[len(TOP) + 1:]: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()
            if not n.endswith("/") and (n.startswith(APP) or n == LAUNCHER)}


def copy_manifest(top):
    """The same for a copy on disk (files the tracker makes on each PC, and Python's caches, left out)."""
    out = {}
    app = os.path.join(top, "app")
    for d, dirs, files in os.walk(app):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), top).replace("\\", "/")
            if rel[len("app/"):] not in KEEP:
                out[rel] = _sha(os.path.join(d, f))
    exe = os.path.join(top, os.path.basename(LAUNCHER))
    if os.path.isfile(exe):
        out[os.path.basename(LAUNCHER)] = _sha(exe)
    return out


def differences(want, got):
    """Plain lines for what differs between two manifests (at most 10), or []."""
    lines = [f"missing: {p}" for p in sorted(set(want) - set(got))] + [f"extra: {p}" for p in sorted(set(got) - set(want))]
    lines += [f"different: {p}" for p in sorted(set(want) & set(got)) if want[p] != got[p]]
    return lines[:10] + ([f"...and {len(lines) - 10} more"] if len(lines) > 10 else [])


def way_taken(steps, log):
    """How the updater got the new files: "changed" (only the changed files), "whole" (the whole zip) or None."""
    if any(re.match(r"Downloading \d+ changed file", s) for s in steps) or any("changed files," in x for x in log):
        return "changed"
    if any(s.startswith("Downloading:") for s in steps) or any("whole zip" in x for x in log):
        return "whole"
    return None


def update_with_old(old, scratch, tag, previous):
    """Step 5: the previous copy's own updater installs `tag` into that copy. Its report (update_drive.py)."""
    py = os.path.join(old, "runtime", "python.exe")
    shutil.copy2(os.path.join(ROOT, "tools", "update_drive.py"), os.path.join(old, "app", "tools"))   # (fetch made the folder)
    data = os.path.join(scratch, "data")
    r = subprocess.run([py, "-B", os.path.join(old, "app", "tools", "update_drive.py"), os.path.join(old, "app"), data, tag],
                       cwd=scratch, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    try:
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        sys.exit(f"{previous}'s updater stopped without an answer (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-500:]}")
    if not got.get("ok"):
        said = str(got.get("message") or "")
        raise (AtFault if any(w in said for w in RELEASE_WRONG) else SystemExit)(f"{previous}'s updater couldn't install {tag}: {said}")
    return got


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
        manifests[rel["tag"]] = zip_manifest(z)
    os.remove(path)
    top = os.path.join(folder, TOP)
    tools = os.path.join(top, "app", "tools")
    os.makedirs(tools, exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "tools", "scratch_server.py"), tools)
    return top


def run_copy(top, scratch, port, want=None):
    """Start a copy on the scratch folder, wait until it answers and settles, close it. Its /api/status.
    want: the version it must answer as, given for the new copy only."""
    base = f"http://127.0.0.1:{port}"
    py = os.path.join(top, "runtime", "pythonw.exe")   # (what the launcher uses; audit of 8.47, item 57)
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
                raise AtFault(f"The copy answered as {status.get('version')}, not {want}.")
        except AtFault:
            raise
        except (SystemExit, OSError) as e:
            raise (DidntStart if want else SystemExit)(str(e)) from None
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


def unpack_built(zpath, folder):
    """The zip as built here, unpacked with the scratch server added: the copy's folder."""
    with zipfile.ZipFile(zpath) as z:
        z.extractall(folder)
    top = os.path.join(folder, TOP)
    tools = os.path.join(top, "app", "tools")
    os.makedirs(tools, exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "tools", "scratch_server.py"), tools)
    return top


def check_built(zpath, ver, previous=True, port=8853):
    """(audit of 8.47, item 54) Before anything is published: the zip built here, started on the data the newest
    release made (previous=False: on an empty folder, without GitHub), answers with its version and settles."""
    where = tempfile.mkdtemp(prefix="release-check-")
    try:
        scratch = os.path.join(where, "scratch")
        os.makedirs(os.path.join(scratch, "game", "Neighborhoods"))
        old = next(iter(releases()), None) if previous else None
        if old:
            run_copy(fetch(old, where), scratch, port)
        status = run_copy(unpack_built(zpath, os.path.join(where, "built")), scratch, port, want=ver)
        print(f"release check: the built copy started on {old['tag'] + chr(39) + 's' if old else 'fresh'} data, answered as "
              f"{status.get('version')} and closed")
    finally:
        shutil.rmtree(where, ignore_errors=True)


def version_of(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag)[:3])


manifests = {}   # tag -> zip_manifest of its zip, kept by fetch


def check(tag, previous=None, port=8853, keep=False):
    if 8722 <= port < 8800:
        sys.exit("Ports 8722 to 8799 are kept for the owner's tracker: use another one.")
    rels = releases(tag)
    previous = previous or previous_of(tag, rels)
    if not previous:   # (it used to try the new version on an empty folder, and say nothing of the update)
        sys.exit(f"No release from before {tag} that everyone has was found on GitHub, so updating to it couldn't be tried.")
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
        if previous:   # 5. the previous release's own updater, as a player's Update button
            got = update_with_old(old, scratch, tag, previous)
            way = way_taken(got["steps"], got["log"])
            both = version_of(previous) >= LISTS_FROM and version_of(tag) >= LISTS_FROM
            if both and (not got.get("list") or way != "changed"):
                why = next((x for x in got["log"] if "whole zip" in x), "") or ("no file list offered" if not got.get("list") else "")
                sys.exit(f"{previous}'s updater didn't take only the changed files of {tag} ({way or 'way not known'}"
                         f"{': ' + why if why else ''}).")
            diff = differences(manifests[tag], copy_manifest(old))
            if diff:
                raise AtFault(f"After {previous}'s updater installed {tag}, the copy isn't the same as {tag}'s zip:\n  " + "\n  ".join(diff))
            os.makedirs(os.path.join(old, "app", "tools"), exist_ok=True)   # (the zip has no tools folder)
            shutil.copy2(os.path.join(ROOT, "tools", "scratch_server.py"), os.path.join(old, "app", "tools"))
            status = run_copy(old, scratch, port, want=tag.lstrip("v"))
            fetched = next((s for s in reversed(got["steps"]) if s.startswith("Downloading")), "")
            print(f"release check: {previous}'s updater installed {tag} ({'only the changed files' if way == 'changed' else 'the whole zip'}"
                  f"{': ' + fetched if fetched else ''}); every program file matches {tag}'s zip, and it started on the same "
                  f"data as {status.get('version')}")
    finally:
        if keep:
            print(f"kept {where}")
        else:
            shutil.rmtree(where, ignore_errors=True)


def check_twice(tag, one=None):
    """(plan 306) check(), and once more if it fails for a reason that may be the network or a busy PC. Returns None when it
    passed, or (at_fault, why): at_fault only when the published copy itself is wrong, or didn't start either time."""
    one = one or check
    first = None
    for go in (1, 2):
        try:
            one(tag)
            return None
        except AtFault as e:
            return True, str(e)
        except Exception as e:  # noqa: BLE001
            now = e
        except SystemExit as e:
            now = e
        if go == 1:
            first = now
            print(f"The check after the release stopped: {now}\nTrying it once more.")
    return isinstance(first, DidntStart) and isinstance(now, DidntStart), str(now)


def main():
    ap = argparse.ArgumentParser(description="Try a published release as players get it.")
    ap.add_argument("tag", nargs="?")
    ap.add_argument("--built", metavar="ZIP")
    ap.add_argument("--previous")
    ap.add_argument("--port", type=int, default=8853)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    if a.built:
        with zipfile.ZipFile(a.built) as z:
            ver = re.search(rb'^VERSION = "([^"]+)"', z.read(APP + "server.py"), re.M).group(1).decode()
        return check_built(a.built, ver, previous=False, port=a.port)
    if not a.tag:
        ap.error("name a release, or --built and a zip")
    check(a.tag, a.previous, a.port, a.keep)


if __name__ == "__main__":
    main()
