"""Release the committed version in one step:  py tools\\release.py --notes "What's new, in plain words."

1. Checks nothing is left uncommitted, the branch is main, GitHub's main has nothing this one lacks (another
   session may have released: the push would be refused after a whole build), and vVERSION (from server.py)
   isn't released yet.
2. Builds (tools\\build_portable.py: source checks, every test, the app and its zip).
3. Checks the zip: every app file is in it, no tests or data, and its server.py says the same version.
4. Pushes main to GitHub (only now: a build or test that fails leaves nothing pushed).
5. Uploads the zip to a draft release (no tracker sees a draft), checks GitHub's copy is byte-for-byte the one
   built here (the SHA-256 GitHub reports, which the tracker's updater also checks), and only then publishes it.

It stops at the first problem, before anything is published. A problem after step 4 (the upload or GitHub's
checksum) leaves main pushed but nothing published: delete the draft if there is one and run this again (audit
Part 9). Commit first (with the usual name and email)."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP = os.path.join(ROOT, "dist", "Sims 2 Tracker.zip")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_portable  # noqa: E402


def run(*cmd, check=True):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        sys.exit(f"{' '.join(cmd[:3])} failed:\n{(r.stderr or r.stdout).strip()}")
    return r


def version():
    with open(os.path.join(ROOT, "server.py"), encoding="utf-8") as f:
        return re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)


def check_zip(ver):
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        top = "Sims 2 Tracker/"
        missing = [f for f in build_portable.APP_FILES + build_portable.studio_files() + [build_portable.STUDIO_ON]
                   if top + "app/" + f not in names]
        ignored = {top + "app/" + f for f in build_portable.ignored_files()}   # not in git, so not in the commit (audit Part 9)
        stray = [n for n in names if n.startswith(top + "data/") or "/tests/" in n or "__pycache__" in n or n.endswith(".pyc") and "/app/" in n
                 or n in ignored]
        for needed in ("Sims 2 Tracker.exe", "Read me.txt"):
            if top + needed not in names:
                missing.append(needed)
        inside = re.search(rb'^VERSION = "([^"]+)"', z.read(top + "app/server.py"), re.M).group(1).decode()
    if missing or stray or inside != ver:
        sys.exit(f"The zip isn't right: missing {missing}, shouldn't have {stray[:5]}, version {inside} (wanted {ver}).")
    print(f"zip: ok ({len(names)} files, version {ver})")


def main():
    if "--notes" not in sys.argv or sys.argv.index("--notes") + 1 >= len(sys.argv):
        sys.exit(__doc__)
    notes = sys.argv[sys.argv.index("--notes") + 1].strip()
    ver = version()
    tag = f"v{ver}"
    if run("git", "status", "--porcelain").stdout.strip():
        sys.exit("Commit (or put aside) your changes first: the release must match a commit.")
    if run("git", "branch", "--show-current").stdout.strip() != "main":
        sys.exit("Release from main.")
    run("git", "fetch", "-q", "origin")
    behind = run("git", "rev-list", "--count", "main..origin/main").stdout.strip()
    if behind != "0":
        sys.exit(f"GitHub's main has {behind} commit(s) this main doesn't. Merge them first (git pull --ff-only), "
                 "pick the next free version, and build again. Nothing was built or pushed.")
    if run("gh", "release", "view", tag, check=False).returncode == 0:
        sys.exit(f"{tag} is already released: raise VERSION in server.py.")
    sys.argv = [sys.argv[0]]
    build_portable.main()
    check_zip(ver)
    with open(ZIP, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    run("git", "push", "-q", "origin", "main")
    print("pushed main")
    head = run("git", "rev-parse", "HEAD").stdout.strip()
    run("gh", "release", "create", tag, f"{ZIP}#Sims-2-Tracker.zip", "--notes", notes, "--draft", "--target", head)
    rel, got = None, ""
    for _ in range(15):   # GitHub works the digest out a moment after the upload
        drafts = json.loads(run("gh", "api", "repos/{owner}/{repo}/releases?per_page=20").stdout)
        rel = next((r for r in drafts if r.get("tag_name") == tag and r.get("draft")), None)
        got = next((a.get("digest") or "" for a in (rel or {}).get("assets", []) if a["name"].lower() in ("sims.2.tracker.zip", "sims 2 tracker.zip")), "")
        if got:
            break
        time.sleep(2)
    if not rel or got != "sha256:" + digest:
        sys.exit(f"The draft release's copy doesn't match the zip built here ({got or 'no digest'} vs sha256:{digest}). "
                 f"Nothing was published. Delete the draft (gh release delete {tag}) and run this again.")
    pub = json.loads(run("gh", "api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/releases/{rel['id']}", "-F", "draft=false").stdout)
    print(f"released {tag}: {pub.get('html_url')} (GitHub's copy matches, sha256:{digest[:16]}...)")


if __name__ == "__main__":
    import heavylock
    with heavylock.heavy_run("release", "EXCLUSIVE"):   # the build inside runs under the same hold
        main()
