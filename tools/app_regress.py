"""A regression record of what the tracker reads and works out (Part 6 item 2 of the 3D plan), so a change can be
proved to change only what it says it does.

    py -B tools\\app_regress.py record <out.json.gz> --saves <folder> [--owner-db <tracker.db>] [--no-page]
    py -B tools\\app_regress.py compare <before.json.gz> <after.json.gz> [--expect <expected.txt>]

record
    --saves: a folder holding copies of game save folders, each with its own Neighborhoods folder (for example
    <scratch>\\uc and <scratch>\\legacy). Every neighbourhood in them is read into a fresh tracker data folder, as
    the tracker does for a first start, and a Legacy challenge is started for each one's biggest household.
    --owner-db: a copy of a tracker.db with real history in it (the Timeline, rotation, saved age bars). It is
    copied again before use and never scanned, so only the tracker's working-out is recorded for it.
    What is recorded, for each neighbourhood:
      - Sims, households and relationships as the tracker stores them (store.hood);
      - Timeline entries, "before the tracker" events, the stats rows and the save check's findings;
      - challenge and Legacy scores (the server's own scoring);
      - the phone view's data (phone.slim) and, unless --no-page, the text of the phone page's three tabs;
      - unless --no-page: the text of the main page's table, Today, Recent, Family & love, Rotation, Legacy,
        save check and lots panels, every household's and every played Sim's page (every tab but the 3D ones),
        and each household's family tree, drawn in an invisible Edge window with the clock stopped.
    The clock is stopped at one moment for the whole run (a day after the newest save it reads), so "3 days ago"
    and the Sim-day sums read the same every time.

compare
    Lists every key that differs, grouped by what it is. With --expect, a file of lines "<glob> <reason>" (one per
    expected difference, written before the change is made): differences matching a glob are listed as expected,
    anything else as unexpected, and the exit code is 1 if anything unexpected changed or an expected line matched
    nothing. A key takes the most specific (longest) glob that matches it; "*" matches "/" too.

Nothing here writes to a game folder: saves are read from the copies given, and the tracker's data goes in a
temporary folder that is deleted afterwards. The test server binds 127.0.0.1 on a free port outside 8722-8799.
"""
import argparse
import fnmatch
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

EDGE = next((p for p in (os.path.join(os.environ.get(v, ""), "Microsoft", "Edge", "Application", "msedge.exe")
                         for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")) if os.path.isfile(p)), None)
FORMAT = 1


def _canon(v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def digest(v):
    return hashlib.sha256(_canon(v).encode()).hexdigest()[:16]


def _split_hood(prefix, hood, out):
    """store.hood's answer, one key per Sim and household so a change shows where it is."""
    hood = json.loads(_canon(hood))
    for s in hood.pop("sims", []) or []:
        out[f"{prefix}/sim/{s.get('guid')}"] = s
    for f in hood.pop("families", []) or []:
        out[f"{prefix}/family/{f.get('id')}"] = f
    rels = hood.pop("rels", None) or []
    by = {}
    for r in rels:
        if isinstance(r, list) and r:
            by.setdefault(r[0], []).append(r)
    for g, rows in by.items():
        out[f"{prefix}/rels/{g}"] = sorted(rows, key=_canon)
    rot = hood.pop("rotation", None)
    if rot is not None:
        out[f"{prefix}/rotation"] = rot
    for k, v in hood.items():
        if k in ("stamp_read", "genetics_catalog"):
            continue
        out[f"{prefix}/hood.{k}"] = v


def _py_part(app, store, key, prefix, out, legacy=True):
    import db
    import phone
    data = store.hood(key)
    if data is None:
        out[f"{prefix}/missing"] = True
        return
    hist = store.history(key, None, 2000)
    _split_hood(prefix, data, out)
    out[f"{prefix}/history"] = hist
    out[f"{prefix}/past_events"] = store.past_events(key)
    out[f"{prefix}/stats"] = store.stats(key)
    out[f"{prefix}/health"] = store.health(key)
    out[f"{prefix}/phone"] = phone.slim(store.hood(key), store.history(key, None, phone.HISTORY), db.LABELS)
    h = _handler(app)
    if legacy and not store.challenges(key):
        fams = [f for f in data["families"] if f.get("household") and f.get("members")]
        if fams:
            fam = max(fams, key=lambda f: (len(f["members"]), -f["id"]))
            sims = {s["guid"]: s for s in data["sims"]}
            members = [sims[g] for g in fam["members"] if g in sims and not sims[g].get("species")]
            order = {"Elder": 0, "Adult": 1, "Young Adult": 2, "Teen": 3, "Child": 4, "Toddler": 5, "Baby": 6}
            founder = min(members, key=lambda s: (order.get(s["age"], 9), s["guid"]))["guid"] if members else None
            code, _ = h._challenge_post(key, {"action": "create", "fam": fam["id"], "founder": founder, "preset": "core"})
            out[f"{prefix}/challenge_made"] = code
    got = h._challenges(key)
    out[f"{prefix}/challenges"] = [{k: c[k] for k in ("fam_id", "family", "ended", "data", "score")} for c in got["challenges"]]


def _handler(app):
    """A request handler with no request, for calling the server's own working-out (_challenges and friends)."""
    import server
    import types
    h = server.Handler.__new__(server.Handler)
    h.server = types.SimpleNamespace(app=app)
    return h


def _fixed_clock(stamp):
    now = float(stamp)
    time.time = lambda: now
    return now


def _page_part(app, store, hoods, fixed, out, prefix_of):
    """Every page panel's text, from an invisible Edge window (see tools/app_regress.js)."""
    import server
    import phone
    import db
    if not EDGE:
        print("Edge isn't installed: the page part is left out.")
        return
    with open(os.path.join(ROOT, "tools", "app_regress.js"), "r", encoding="utf-8") as f:
        script = f.read()
    got, done = {}, threading.Event()

    import pagefiles

    def page_with(html_path, mode):
        body = pagefiles.page_bytes(os.path.dirname(html_path), os.path.basename(html_path))   # (8.31: with its parts)
        js = (script.replace("__FIXED__", str(int(fixed))).replace("__HOODS__", json.dumps(hoods))
              .replace("__MODE__", json.dumps(mode))).encode()
        at = body.index(b"<script>")
        return body[:at] + b"<script>" + js + b"</script>\n" + body[at:]

    tracker_page = page_with(os.path.join(ROOT, "index.html"), "tracker")
    phone_page = page_with(os.path.join(ROOT, "phone.html"), "phone")
    blocked = []

    class Handler(server.Handler):
        def do_GET(self):
            path = urlparse(self.path).path
            if path.startswith("/__phone/"):
                rest = path[len("/__phone/"):]
                if rest in ("", "index.html"):
                    return self._send(200, phone_page, "text/html; charset=utf-8", {"Content-Security-Policy": server.csp_for(phone_page)})
                if rest == "api/hoods":
                    shown = store.hoods()
                    lab = phone.hood_labels(shown)
                    return self._send(200, {"hoods": [{"id": h["id"], "name": h["name"], "label": lab[h["id"]]} for h in shown]})
                if rest.startswith("api/hood/"):
                    key = unquote(rest[len("api/hood/"):])
                    return self._send(200, phone.slim(store.hood(key), store.history(key, None, phone.HISTORY), db.LABELS))
                return self._send(404, {"error": "not found"})
            return super().do_GET()

        def do_POST(self):
            path = urlparse(self.path).path
            if path == "/__regress":
                n = int(self.headers.get("Content-Length") or 0)
                msg = json.loads(self.rfile.read(n) or b"{}")
                got.setdefault(self._mode, {})[msg["part"]] = msg["body"]
                if msg["part"] == "done":
                    done.set()
                return self._send(200, {"ok": True})
            if path == "/api/clientlog":
                return super().do_POST()
            self.rfile.read(int(self.headers.get("Content-Length") or 0))   # (2422) left unread, it was taken for the start of the next request
            blocked.append(path)
            return self._send(403, {"error": "not in the regression record"})

    old_page = server.page
    profile = tempfile.mkdtemp(prefix="s2t-regress-edge-")
    try:
        for mode, page_body, url_path in (("tracker", tracker_page, "/"), ("phone", phone_page, "/__phone/")):
            Handler._mode = mode
            server.page = lambda b=page_body: (b, server.csp_for(b))
            done.clear()
            httpd = server.Server(("127.0.0.1", 0), Handler, app)
            app.server = httpd
            threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
            port = httpd.server_address[1]
            edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                     "--disable-extensions", "--disable-sync", "--window-size=1400,900", "--lang=en-GB",
                                     f"--user-data-dir={profile}", f"http://127.0.0.1:{port}{url_path}"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            t0 = time.monotonic()
            try:
                while not done.wait(5):
                    if time.monotonic() - t0 > 3600:
                        print(f"The {mode} page didn't finish within an hour.")
                        break
                    print(f"  {mode} page: {len(got.get(mode, {}))} of {len(hoods)} neighbourhoods", flush=True)
            finally:
                edge.terminate()
                try:
                    edge.wait(15)
                except subprocess.TimeoutExpired:
                    edge.kill()
                httpd.shutdown()
                httpd.server_close()
            res = got.get(mode, {})
            for hood in hoods:
                for k, v in (res.get(hood) or {"missing": True}).items():
                    out[f"{prefix_of[hood]}/page.{mode}/{k}"] = v
            out[f"_page_errors/{mode}"] = (res.get("done") or {}).get("errors")
    finally:
        server.page = old_page
        for _ in range(20):
            shutil.rmtree(profile, ignore_errors=True)
            if not os.path.exists(profile):
                break
            time.sleep(0.25)
    out["_page_blocked"] = sorted(set(blocked))


def _newest_stamp(saves, owner_db):
    import server
    newest = 0.0
    for game in sorted(os.listdir(saves)) if saves else []:
        nb = os.path.join(saves, game, "Neighborhoods")
        if not os.path.isdir(nb):
            continue
        for h in os.listdir(nb):
            p = os.path.join(nb, h)
            if os.path.isdir(p):
                try:
                    newest = max(newest, server.hood_stamp(p))
                except (OSError, ValueError):
                    pass
    if owner_db:
        c = sqlite3.connect(f"file:{owner_db}?mode=ro", uri=True)
        try:
            newest = max(newest, c.execute("SELECT MAX(stamp) FROM hoods").fetchone()[0] or 0)
        finally:
            c.close()
    return (int(newest) // 86400 + 2) * 86400   # midnight (UTC) at least a day after the newest save


def _app(store, data_dir):
    import hoodversions
    import server
    watcher = server.Watcher(store, data_dir, [])
    watcher.versions = hoodversions.Manager(store, data_dir, watcher, lambda: False, find_originals=lambda installs=None: {})
    app = server.App(store, watcher)
    watcher.app = app
    app.server = None
    return app, watcher


def record(out_path, saves=None, owner_db=None, page=True, only=None):
    import db
    import server
    real_time = time.time
    fixed = _fixed_clock(_newest_stamp(saves, owner_db))
    out = {"_format": FORMAT, "_fixed_clock": fixed, "_inputs": {"saves": bool(saves), "owner_db": bool(owner_db), "page": page}}
    tmp = tempfile.mkdtemp(prefix="s2t-regress-")
    t0 = real_time()
    stores = []
    try:
        jobs = []
        if saves:
            data = os.path.join(tmp, "scratch-data")
            os.makedirs(data)
            store = db.Store(os.path.join(data, "tracker.db"))
            stores.append(store)
            names = {}
            for game in sorted(os.listdir(saves)):
                if os.path.isdir(os.path.join(saves, game, "Neighborhoods")):
                    inst, _ = store.add_instance(os.path.join(saves, game), "manual")
                    names[inst] = game
            app, watcher = _app(store, data)
            server.SETTLE_SECONDS = 0
            print("Reading the scratch saves...", flush=True)
            watcher.scan_once()
            for key, _folder, _path in watcher._hood_dirs():
                with watcher.scan_lock:
                    watcher._after_save(key, _path, key, store.stamp(key))
            keys = sorted(h["id"] for h in store.hoods())
            if only:
                keys = [k for k in keys if any(fnmatch.fnmatch(k, o) or fnmatch.fnmatch(f"{names[int(k.split('~')[0])]}/{k.split('~')[1]}", o) for o in only)]
            prefix_of = {k: f"saves:{names[int(k.split('~')[0])]}/{k.split('~')[1]}" for k in keys}
            jobs.append((app, store, keys, prefix_of, True))
        if owner_db:
            data = os.path.join(tmp, "owner-data")
            os.makedirs(data)
            src = sqlite3.connect(f"file:{owner_db}?mode=ro", uri=True)
            dst = sqlite3.connect(os.path.join(data, "tracker.db"))
            src.backup(dst)
            src.close()
            dst.close()
            store = db.Store(os.path.join(data, "tracker.db"))
            stores.append(store)
            app, watcher = _app(store, data)
            keys = sorted(h["id"] for h in store.hoods())
            if only:
                keys = [k for k in keys if any(fnmatch.fnmatch(f"owner:{k}", o) for o in only)]
            prefix_of = {k: f"owner:{k}" for k in keys}
            jobs.append((app, store, keys, prefix_of, False))
        for app, store, keys, prefix_of, legacy in jobs:
            for k in keys:
                print(f"Working out {prefix_of[k]}...", flush=True)
                _py_part(app, store, k, prefix_of[k], out, legacy=legacy)
            if page and keys:
                _page_part(app, store, keys, fixed, out, prefix_of)
    finally:
        for s in stores:
            try:
                s.conn.close()
            except Exception:  # noqa: BLE001
                pass
        time.time = real_time
        shutil.rmtree(tmp, ignore_errors=True)
    out = json.loads(_canon(out))
    with gzip.open(out_path, "wt", encoding="utf-8") as f:
        json.dump(out, f, sort_keys=True, ensure_ascii=False)
    print(f"Recorded {len(out)} items in {real_time() - t0:.0f} s to {out_path} (fingerprint {digest(out)}).")
    return out


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _kind(key):
    """'saves:uc/E001/sim/0000a001' -> 'sim'; 'owner:1~N002/page.tracker/sim/ab/overview' -> 'page.tracker/sim/overview'."""
    parts = key.split("/")
    if key.startswith("_"):
        return parts[0]
    rest = parts[2:] if key.startswith("saves:") else parts[1:]
    if not rest:
        return "?"
    if rest[0].startswith("page."):
        return "/".join([rest[0]] + [p for p in rest[1:] if not all(c in "0123456789abcdef-" for c in p) and not p.isdigit()][:2])
    return rest[0]


def _short(v, n=300):
    s = _canon(v)
    return s if len(s) <= n else s[:n] + f"... ({len(s)} chars)"


def _first_diff(a, b):
    """Where two values first differ, as a short path, for the listing."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                return f".{k}" + _first_diff(a.get(k), b.get(k)) if k in a and k in b else f".{k} ({'added' if k not in a else 'removed'})"
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f" (length {len(a)} -> {len(b)})"
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return f"[{i}]" + _first_diff(x, y)
    if isinstance(a, str) and isinstance(b, str):
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        return f" at {i}: {a[max(0, i - 40):i + 60]!r} -> {b[max(0, i - 40):i + 60]!r}"
    return f": {_short(a, 120)} -> {_short(b, 120)}"


def compare(before, after, expect=None, show=6):
    a, b = load(before), load(after)
    exp = []
    if expect:
        with open(expect, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    glob, _, why = line.partition(" ")
                    exp.append([glob, why.strip(), 0])
    keys = sorted((set(a) | set(b)) - {"_fixed_clock", "_inputs"})
    diff = [k for k in keys if a.get(k) != b.get(k)]
    groups = {}
    for k in diff:   # the most specific line that matches (the longest glob), so "*/sim/*" doesn't take page keys
        hit = max((e for e in exp if fnmatch.fnmatch(k, e[0])), key=lambda e: len(e[0]), default=None)
        if hit:
            hit[2] += 1
        groups.setdefault((hit[0] if hit else None, _kind(k)), []).append(k)
    print(f"{len(keys)} items, {len(diff)} differ. Clocks: {a.get('_fixed_clock')} / {b.get('_fixed_clock')}.")
    bad = 0
    for (glob, kind), ks in sorted(groups.items(), key=lambda x: (x[0][0] is not None, x[0][1])):
        label = f"expected ({glob})" if glob else "UNEXPECTED"
        bad += 0 if glob else len(ks)
        print(f"\n{label}: {kind}: {len(ks)}")
        for k in ks[:show]:
            if k not in a:
                print(f"  {k}: added {_short(b[k], 160)}")
            elif k not in b:
                print(f"  {k}: removed")
            else:
                print(f"  {k}{_first_diff(a[k], b[k])}"[:400])
    unused = [e for e in exp if not e[2]]
    for e in unused:
        print(f"\nExpected but not seen: {e[0]} ({e[1]})")
    print(f"\n{'OK: only the expected differences.' if not bad and not unused else f'{bad} unexpected difference(s), {len(unused)} expected line(s) unmatched.'}")
    return 0 if not bad and not unused else 1


def main():
    sys.stdout.reconfigure(errors="replace")   # page text has arrows and emoji; a Windows console can't show them all
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("out")
    r.add_argument("--saves")
    r.add_argument("--owner-db")
    r.add_argument("--no-page", action="store_true")
    r.add_argument("--only", nargs="*", help="neighbourhood globs, e.g. uc/E001 owner:1~N002")
    c = sub.add_parser("compare")
    c.add_argument("before")
    c.add_argument("after")
    c.add_argument("--expect")
    c.add_argument("--show", type=int, default=6)
    a = ap.parse_args()
    if a.cmd == "record":
        if not a.saves and not a.owner_db:
            ap.error("give --saves, --owner-db or both")
        record(a.out, a.saves, a.owner_db, page=not a.no_page, only=a.only)
        return 0
    return compare(a.before, a.after, a.expect, a.show)


if __name__ == "__main__":
    sys.exit(main())
