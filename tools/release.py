"""Release the committed version in one step:  py tools\\release.py --notes "What's new, in plain words."
                                          or:  py tools\\release.py --bump [--notes "..."]
                                          or:  py tools\\release.py --everyone v8.51

A release goes out as a trial version (a GitHub pre-release): only trackers with Try new versions first (Settings,
Updates) are offered it. --everyone gives it to every tracker, once the owner says so.

1. Checks nothing is left uncommitted and the branch is main, sets this clone's commit name and email once, and
   brings in anything GitHub's main has that this one lacks (another session may have pushed), replaying this
   clone's own commits on top; a clash stops it with nothing changed. With --bump it then raises VERSION by one,
   moves the lines waiting in docs\\PARKED.md's "What's new, ready" list into WHATS_NEW in page/whats_new.js, empties that
   list and commits (the build's wording test checks the lines); a bump whose build failed is used again.
   vVERSION (from server.py) mustn't be released yet.
2. Builds (tools\\build_portable.py: source checks, every test, the app and its zip).
3. Checks the zip: every app file is in it, no tests or data, and its server.py says the same version. Windows
   Defender then scans it (Phase 7 item 8): a threat, or an answer it can't read, stops the release. Without
   Defender on the PC it stops too, unless S2T_NO_AV_SCAN=1 says the zip was scanned another way.
   A skipped test that isn't on the build's short list stops it, and the built copy is started on the last release's
   data (release_check.check_built).
4. Pushes main to GitHub (only now: a build or test that fails leaves nothing pushed).
5. Uploads the zip to a draft release (no tracker sees a draft), checks GitHub's copy is byte-for-byte the one
   built here (the SHA-256 GitHub reports, which the tracker's updater also checks), and only then publishes it.

6. Afterwards, tools\\release_check.py downloads the published zip, starts it on the data the previous release left
   in a scratch folder, checks it answers with the new version, and closes it. A release that is itself at fault goes back
   to a draft, which no tracker is offered; a check the network or a busy PC stopped, twice, only says so.

Built-in limits within 10% (the updater's largest download) are warned about before anything is pushed. A test group
that stalled once and passed when tried again is listed at the end.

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
FILE_LIST = os.path.join(ROOT, "dist", "Sims 2 Tracker files.json")   # (phase 5 step 8) for updates of changed files only
SIGNATURE = os.path.join(ROOT, "dist", "Sims 2 Tracker signature.json")   # (8.44: signing.py, once the tracker has a key)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_portable  # noqa: E402
sys.path.insert(0, ROOT)


def run(*cmd, check=True):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        sys.exit(f"{' '.join(cmd[:3])} failed:\n{(r.stderr or r.stdout).strip()}")
    return r


def version():
    with open(os.path.join(ROOT, "server.py"), encoding="utf-8") as f:
        return re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)


IDENTITY = {"user.name": "Albinoboy64", "user.email": "358524009+Albinoboy64@users.noreply.github.com"}


def use_hooks():
    """(audit of 8.47, item 61) tools\\hooks\\pre-push in this clone: a push to main needs a build that passed."""
    if run("git", "config", "--local", "core.hooksPath", check=False).stdout.strip() != "tools/hooks":
        run("git", "config", "--local", "core.hooksPath", "tools/hooks")


def set_identity():
    """The project's commit name and email in this clone, once (never the owner's own email)."""
    for key, value in IDENTITY.items():
        if run("git", "config", "--local", key, check=False).stdout.strip() != value:
            run("git", "config", "--local", key, value)


def catch_up():
    """Bring in what GitHub's main has that this one lacks; this clone's own commits are replayed on top."""
    run("git", "fetch", "-q", "origin")
    behind = run("git", "rev-list", "--count", "main..origin/main").stdout.strip()
    if behind == "0":
        return
    ahead = run("git", "rev-list", "--count", "origin/main..main").stdout.strip()
    if ahead == "0":
        run("git", "merge", "-q", "--ff-only", "origin/main")
        print(f"brought in {behind} commit(s) from GitHub's main")
        return
    if run("git", "rebase", "-q", "origin/main", check=False).returncode:
        run("git", "rebase", "--abort", check=False)
        sys.exit(f"GitHub's main has {behind} commit(s) that clash with this clone's {ahead}. Nothing was changed: "
                 "rebase by hand (git rebase origin/main), settle the clash, and run this again.")
    print(f"replayed {ahead} commit(s) on top of {behind} new one(s) from GitHub's main")


def tools_changed(before):
    """Whether catching up changed anything under tools/ since the commit before."""
    return bool(run("git", "diff", "--name-only", before, "HEAD", "--", "tools").stdout.strip())


def next_version(ver):
    """7.94 -> 7.95; 7.99 -> 8.00."""
    major, minor = ver.split(".")
    n = int(minor) + 1
    return f"{int(major) + 1}.{0:0{len(minor)}d}" if n >= 10 ** len(minor) else f"{major}.{n:0{len(minor)}d}"


READY = "## What's new, ready for the next release"


def take_ready(parked, ver, when):
    """(the lines waiting in PARKED's ready list, PARKED with the list emptied). Lines may be quoted JS strings or
    plain text; a closing tag such as "(Phase 5 step 7)" is left out."""
    start = parked.index(READY)
    end = parked.find("\n## ", start + len(READY))
    end = len(parked) if end < 0 else end
    body = parked[start + len(READY):end]
    lines = []
    items = []   # each bullet with its wrapped lines joined on
    for line in body.split("\n"):
        bullet = re.match(r"\s*- (.+)$", line)
        if bullet:
            items.append(bullet.group(1).strip())
        elif items and line[:1].isspace() and line.strip():
            items[-1] += " " + line.strip()
        elif not line.strip() and items:
            items.append(None)   # a blank line ends the bullet
    for item in filter(None, items):
        quoted = re.fullmatch(r'"(.+)"\s*', item)
        if quoted:   # written as a JS string: back to plain text, add_whats_new quotes it again
            lines.append(re.sub(r'\\(["\\])', r"\1", quoted.group(1)))
        elif not item.rstrip().endswith(":"):   # a plain line; "- Group:" headings are skipped
            lines.append(re.sub(r"\s*\((?:Phase|Part|Step|Group)\b[^()]*\)\s*$", "", item).strip())
    keep = [line for line in body.strip("\n").split("\n") if line.startswith("Lines for ")]
    first = re.search(r"went out in ([0-9.]+) to", body)
    gone = f"Everything waiting here went out in {first.group(1) if first else ver} to {ver} ({when})."
    return lines, parked[:start] + READY + "\n\n" + "\n".join(keep + [gone]) + "\n" + parked[end:]


def whats_new_file():
    """The file that holds the WHATS_NEW list, which the page fetches when it's opened."""
    rel = "page/whats_new.js"
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        if "const WHATS_NEW = [" in f.read():
            return rel
    sys.exit("The page's What's new list (const WHATS_NEW) wasn't found, so nothing was bumped.")


def add_whats_new(html, ver, lines):
    """The page text with a WHATS_NEW entry for ver at the top."""
    at = html.index("const WHATS_NEW = [")
    at = html.index("\n", at) + 1
    quoted = ",\n            ".join('"' + line.replace("\\", "\\\\").replace('"', '\\"') + '"' for line in lines)
    return html[:at] + f'  ["{ver}", [{quoted}],\n    []],\n' + html[at:]


def whats_new_notes(html, ver):
    """(8.35) The release notes for ver from its WHATS_NEW entry, one "- " line each, or "" when the top entry isn't
    ver's. A --bump without --notes used to publish only "See What's new in the tracker..."."""
    at = html.index("const WHATS_NEW = [")
    top = re.compile(r'\[\s*"([^"]+)",\s*\[').search(html, html.index("\n", at))
    if not top or top.group(1) != ver:
        return ""
    lines, _end = json.JSONDecoder().raw_decode(html, top.end() - 1)
    return "\n".join("- " + str(x) for x in lines if str(x).strip())


def _edit(rel, change):
    path = os.path.join(ROOT, rel)
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    crlf = "\r\n" in text
    text = change(text.replace("\r\n", "\n"))
    with open(path, "wb") as f:
        f.write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def bump():
    """The next version with PARKED's waiting What's new lines, committed. Returns (version, lines)."""
    ver = next_version(version())
    when = time.strftime("%d %b %Y").lstrip("0")
    got = {}

    def parked(text):
        got["lines"], new = take_ready(text, ver, when)
        return new
    _edit(os.path.join("docs", "PARKED.md"), parked)
    if not got["lines"]:
        run("git", "checkout", "--", os.path.join("docs", "PARKED.md"))
        sys.exit("Nothing is waiting in PARKED's What's new list, so there's nothing to bump for.")
    page = whats_new_file()
    _edit(page, lambda t: add_whats_new(t, ver, got["lines"]))
    _edit("server.py", lambda t: re.sub(r'^VERSION = "[^"]+"', f'VERSION = "{ver}"', t, count=1, flags=re.M))
    run("git", "add", "server.py", page, os.path.join("docs", "PARKED.md"))
    run("git", "commit", "-q", "-m", f"{ver}: What's new from PARKED\n\nCo-Authored-By: Claude Code <noreply@anthropic.com>")
    print(f"version {ver}, {len(got['lines'])} What's new line(s)")
    return ver, got["lines"]


def near_limits(zip_bytes):
    """Warnings for anything within 10% of a built-in limit."""
    sys.path.insert(0, ROOT)
    import updater
    out = []
    if zip_bytes >= 0.9 * updater.MAX_DOWNLOAD:
        out.append(f"The zip is {zip_bytes / 1e6:.0f} MB, within 10% of the updater's largest download "
                   f"({updater.MAX_DOWNLOAD / 1e6:.0f} MB, updater.MAX_DOWNLOAD): players couldn't update past it.")
    return out


def check_zip(ver):
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        top = "Sims 2 Tracker/"
        missing = [f for f in build_portable.APP_FILES + build_portable.studio_files() + [build_portable.STUDIO_ON]
                   if top + "app/" + f not in names]
        ignored = {top + "app/" + f for f in build_portable.ignored_files()}   # not in git, so not in the commit (audit Part 9)
        stray = [n for n in names if n.startswith(top + "data/") or "/tests/" in n or "__pycache__" in n or n.endswith(".pyc") and "/app/" in n
                 or n in ignored]
        for needed in ("Sims 2 Tracker.exe", "Read me.txt", "Licence.txt", "runtime/python.exe", "runtime/pythonw.exe"):
            if top + needed not in names:
                missing.append(needed)
        inside = re.search(rb'^VERSION = "([^"]+)"', z.read(top + "app/server.py"), re.M).group(1).decode()
    if missing or stray or inside != ver:
        sys.exit(f"The zip isn't right: missing {missing}, shouldn't have {stray[:5]}, version {inside} (wanted {ver}).")
    print(f"zip: ok ({len(names)} files, version {ver})")


DEFENDER = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Windows Defender", "MpCmdRun.exe")


def virus_scan(path, exe=None, runner=subprocess.run):
    """(Phase 7 item 8) Windows Defender's own scan of the zip, nothing removed or moved. Returns a line to print;
    stops the release on a threat, or on an answer it can't read (fail closed: CLAUDE.md, output of Windows programs)."""
    exe = exe or DEFENDER
    if not os.path.isfile(exe):
        if os.environ.get("S2T_NO_AV_SCAN") == "1":
            return "Defender scan: skipped (S2T_NO_AV_SCAN=1)"
        sys.exit(f"Windows Defender's scanner isn't at {exe}: scan the zip another way, then set S2T_NO_AV_SCAN=1. "
                 "Nothing was pushed or published.")
    r = runner([exe, "-Scan", "-ScanType", "3", "-File", os.path.abspath(path), "-DisableRemediation"],
               capture_output=True, text=True, errors="replace", timeout=1800)
    out = (r.stdout or "").replace("\r\n", "\n")
    if r.returncode == 0 and re.search(r"^Scanning .+ found no threats\.$", out, re.M):
        return "Defender scan: no threats"
    found = re.search(r"found (\d+) threats?", out)
    if found:
        sys.exit(f"Windows Defender found {found.group(1)} threat(s) in the zip. Nothing was pushed or published.\n{out.strip()}")
    sys.exit(f"Couldn't read Windows Defender's answer (exit {r.returncode}). Nothing was pushed or published.\n{out.strip()}")


def main():
    if "--everyone" in sys.argv:
        return everyone((sys.argv + [""])[sys.argv.index("--everyone") + 1])
    has_notes = "--notes" in sys.argv and sys.argv.index("--notes") + 1 < len(sys.argv)
    if not has_notes and "--bump" not in sys.argv:
        sys.exit(__doc__)
    notes = sys.argv[sys.argv.index("--notes") + 1].strip() if has_notes else ""
    if run("git", "status", "--porcelain").stdout.strip():
        sys.exit("Commit (or put aside) your changes first: the release must match a commit.")
    if run("git", "branch", "--show-current").stdout.strip() != "main":
        sys.exit("Release from main.")
    set_identity()
    use_hooks()
    before = run("git", "rev-parse", "HEAD").stdout.strip()
    catch_up()
    if tools_changed(before) and not os.environ.get("S2T_RELEASE_AGAIN"):
        # this run loaded the old release and build code before catching up (7.96 went out without its file list
        # that way), so start again with the new code; the child runs under this run's heavy run lock
        print("The release tools changed on GitHub's main, so starting again with the new ones.")
        os.environ["S2T_RELEASE_AGAIN"] = "1"
        sys.exit(subprocess.call([sys.executable, "-B", os.path.abspath(__file__)] + sys.argv[1:]))
    if "--bump" in sys.argv:
        last = run("git", "log", "-1", "--format=%s").stdout.strip()
        unpushed = run("git", "rev-list", "--count", "origin/main..main").stdout.strip() != "0"
        if unpushed and last == f"{version()}: What's new from PARKED":   # a bump whose build failed: used again
            print(f"using the version already bumped ({version()})")
        else:
            bump()
        if not notes:   # (8.35) the version's own What's new lines
            with open(os.path.join(ROOT, whats_new_file()), encoding="utf-8") as f:
                notes = whats_new_notes(f.read(), version())
            notes = notes or "See What's new in the tracker for everything in this version."
    ver = version()
    tag = f"v{ver}"
    if run("gh", "release", "view", tag, check=False).returncode == 0:
        sys.exit(f"{tag} is already released: raise VERSION in server.py (or use --bump).")
    sys.argv = [sys.argv[0]]
    build_portable.main()
    skipped = [f"{n} - {why}" for why, n in build_portable.SKIPPED.items() if not build_portable.skip_allowed(why)]
    if skipped:   # (audit of 8.47, item 55)
        sys.exit("Some tests were skipped, so nothing was pushed or published:\n  " + "\n  ".join(skipped))
    check_zip(ver)
    print(virus_scan(ZIP))
    import release_check
    release_check.check_built(ZIP, ver)   # (item 54) started as a player's copy before anyone can download it
    for line in near_limits(os.path.getsize(ZIP)):
        print("Warning: " + line)
    with open(ZIP, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(FILE_LIST, "rb") as f:   # the file list must be this zip's
        list_raw = f.read()
    listing = json.loads(list_raw)
    if listing.get("zip_sha256") != digest or listing.get("version") != ver:
        sys.exit("The file list beside the zip isn't this zip's. Nothing was pushed or published.")
    list_digest = hashlib.sha256(list_raw).hexdigest()
    import signkey
    signature, signed = signkey.release_signature(ver, digest, list_digest), []   # (8.44: before the push, so a missing key stops it here)
    if signature:
        with open(SIGNATURE, "wb") as f:
            f.write(signature)
        signed = [f"{SIGNATURE}#Sims-2-Tracker-signature.json"]
        print("signed")
    run("git", "push", "-q", "origin", "main")
    print("pushed main")
    head = run("git", "rev-parse", "HEAD").stdout.strip()
    run("gh", "release", "create", tag, f"{ZIP}#Sims-2-Tracker.zip", f"{FILE_LIST}#Sims-2-Tracker-files.json", *signed, "--notes", notes,
        "--draft", "--target", head)
    rel, got, got_list = None, "", ""
    for _ in range(15):   # GitHub works the digest out a moment after the upload
        drafts = json.loads(run("gh", "api", "repos/{owner}/{repo}/releases?per_page=20").stdout)
        rel = next((r for r in drafts if r.get("tag_name") == tag and r.get("draft")), None)
        got = next((a.get("digest") or "" for a in (rel or {}).get("assets", []) if a["name"].lower() in ("sims.2.tracker.zip", "sims 2 tracker.zip")), "")
        got_list = next((a.get("digest") or "" for a in (rel or {}).get("assets", []) if re.fullmatch(r"sims[ ._-]2[ ._-]tracker[ ._-]files\.json", a["name"].lower())), "")   # (as the updater finds it)
        if got and got_list:
            break
        time.sleep(2)
    if not rel or got != "sha256:" + digest:
        sys.exit(f"The draft release's copy doesn't match the zip built here ({got or 'no digest'} vs sha256:{digest}). "
                 f"Nothing was published. Delete the draft (gh release delete {tag}) and run this again.")
    if got_list != "sha256:" + list_digest:
        sys.exit(f"The draft release's file list doesn't match the one built here ({got_list or 'no digest'}). "
                 f"Nothing was published. Delete the draft (gh release delete {tag}) and run this again.")
    if signature and not any(re.fullmatch(r"sims[ ._-]2[ ._-]tracker[ ._-]signature\.json", a["name"].lower())
                             and a.get("digest") == "sha256:" + hashlib.sha256(signature).hexdigest() for a in rel.get("assets", [])):
        sys.exit(f"The draft release's signature isn't the one made here. Nothing was published. Delete the draft (gh release delete {tag}) and run this again.")
    pub = json.loads(run("gh", "api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/releases/{rel['id']}", "-F", "draft=false", "-F", "prerelease=true").stdout)   # (item 56: a trial version until the owner says so)
    print(f"released {tag}: {pub.get('html_url')} (GitHub's copy matches, sha256:{digest[:16]}...)")
    for line in build_portable.RETRIED:
        print("Retried test group: " + line)
    after_check(tag)


def after_check(tag):
    """The published trial version tried as players get it. (audit of 8.47, item 54; plan 306) One whose own copy is at fault
    goes back to a draft, which no tracker sees; nothing is deleted. A check that couldn't be finished (the network, a busy
    PC) leaves it out and says so."""
    import release_check
    failed = release_check.check_twice(tag)
    if not failed:
        print(f"{tag} is out as a trial version: only trackers with Try new versions first are offered it. "
              f"When the owner says so: py tools\\release.py --everyone {tag}")
        return
    at_fault, why = failed
    if not at_fault:
        sys.exit(f"The check after the release couldn't be finished, twice: {why}\n{tag} is out as a trial version and wasn't taken back, since "
                 f"nothing showed the release itself is wrong. Try the check again: py -B tools\\release_check.py {tag}")
    back = run("gh", "release", "edit", tag, "--draft=true", check=False)
    sys.exit(f"The check after the release failed: {why}\n{tag} " + ("is a draft again, so no tracker is offered it. To put it back: "
             f"gh release edit {tag} --draft=false" if back.returncode == 0 else
             "is still out as a trial version: couldn't make it a draft again. " + (back.stderr or "").strip()))


def everyone(tag):
    """(item 56) A trial version to everyone, only on the owner's own word: GitHub's latest release from now on."""
    if not re.fullmatch(r"v\d+\.\d+", tag):
        sys.exit("Name the version, such as: py tools\\release.py --everyone v8.51")
    rel = json.loads(run("gh", "release", "view", tag, "--json", "isDraft,isPrerelease").stdout)
    if rel.get("isDraft") or not rel.get("isPrerelease"):
        sys.exit(f"{tag} isn't a trial version ({'a draft' if rel.get('isDraft') else 'everyone has it already'}). Nothing was changed.")
    run("gh", "release", "edit", tag, "--prerelease=false", "--latest")
    print(f"{tag} is out to everyone.")


if __name__ == "__main__":
    import heavylock
    with heavylock.heavy_run("release", "EXCLUSIVE"):   # the build inside runs under the same hold
        main()
