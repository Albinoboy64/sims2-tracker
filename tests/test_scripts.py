"""Every script in the download is read by a real browser (audit of 8.47, item 61): a slip in one that no page check
happens to load used to be found by the player. And names Python code uses but nobody defines, found without running it."""
import builtins
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import symtable
import sys
import tempfile
import threading
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)

import pagefiles
from test_page import EDGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_portable  # noqa: E402

READ = """<!DOCTYPE html><meta charset="utf-8"><body><pre id="out">waiting</pre><script type="module">
const bad = [];
for (const [name, module] of await (await fetch("list")).json()) {
  const text = await (await fetch("file?" + encodeURIComponent(name))).text();
  try {
    if (!module) { new Function(text); continue; }
    // read whole before anything in it runs, and stopped before its first line
    const at = URL.createObjectURL(new Blob(["throw new RangeError('read');\\n" + text], {type: "text/javascript"}));
    await import(at);
  } catch (e) { if (e instanceof SyntaxError) bad.push(name + ": " + e.message); }
}
document.getElementById("out").textContent = "done " + JSON.stringify(bad);
</script>"""


def read_in_edge(scripts):
    """[what's wrong] for {name: (text, is a module)}."""
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path, _, q = self.path.partition("?")
            from urllib.parse import unquote
            body, kind = (READ, "text/html") if path == "/" else (json.dumps([[n, m] for n, (_, m) in scripts.items()]), "application/json") \
                if path == "/list" else (scripts[unquote(q)][0], "text/plain") if path == "/file" else ("", "text/plain")
            body = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="s2t-edge-")
    try:
        r = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-sync",
                            f"--user-data-dir={profile}", "--virtual-time-budget=20000", "--dump-dom",
                            f"http://127.0.0.1:{srv.server_address[1]}/"], capture_output=True, timeout=90,
                           env={**os.environ, "TEMP": profile, "TMP": profile})
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(profile, ignore_errors=True)
    import html
    said = re.search(r'<pre id="out">(.*?)</pre>', r.stdout.decode("utf-8", "replace"), re.S)
    said = html.unescape(said.group(1)) if said else "nothing"
    if not said.startswith("done "):
        raise AssertionError("the scripts weren't all read: " + said[:200])
    return json.loads(said[5:])


@functools.lru_cache
def shipped_scripts():
    """{name: (text put together as it's served, is a module)}: Studio's scripts and the page's own."""
    out = {}
    for rel in build_portable.studio_files():
        if not rel.startswith("studio/web/") or not rel.endswith((".js", ".mjs")) or rel.count("/") > 2:   # (parts are read inside their whole)
            continue
        text = pagefiles.page_text(os.path.join(ROOT, "studio", "web"), rel[len("studio/web/"):])
        out[rel] = (text, bool(re.search(r"^(import|export)\b", text, re.M)))
    for i, m in enumerate(re.finditer(r"<script>(.*?)</script>", pagefiles.page_text(ROOT), re.S)):
        out[f"index.html script {i + 1}"] = (m.group(1), False)
    with open(os.path.join(ROOT, "phone.html"), encoding="utf-8") as f:
        for i, m in enumerate(re.finditer(r"<script>(.*?)</script>", f.read(), re.S)):
            out[f"phone.html script {i + 1}"] = (m.group(1), False)
    return out


class Scripts(unittest.TestCase):
    @unittest.skipUnless(EDGE, "Microsoft Edge isn't installed")
    def test_every_shipped_script_reads(self):
        got = shipped_scripts()
        self.assertGreater(len(got), 18)
        self.assertNotIn("// include ", "".join(t for t, _ in got.values()))
        self.assertEqual(read_in_edge(got), [])

    @unittest.skipUnless(EDGE, "Microsoft Edge isn't installed")
    def test_a_slip_is_found(self):
        bad = read_in_edge({"a.js": ("let x = ;", False), "b.mjs": ("import x from './y.mjs';\nexport const z = {;", True),
                            "c.mjs": ("import x from './y.mjs';\nexport const z = 1;", True), "d.js": ("window.no.such();", False)})
        self.assertEqual([b.split(":")[0] for b in bad], ["a.js", "b.mjs"])

    def test_no_function_is_named_twice(self):
        """In one script the second of two functions with the same name quietly replaces the first."""
        for name, (text, _) in shipped_scripts().items():
            seen, twice = set(), []
            for f in re.findall(r"^(?:async )?function\*? ?(\w+)", text, re.M):
                (twice.append if f in seen else seen.add)(f)
            self.assertEqual(twice, [], name)


def unknown_names(text, name, known=()):
    """Names a Python file reads that nothing in it (or in known) sets: [(name, where)]."""
    top = symtable.symtable(text, name, "exec")
    have = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__path__", "__spec__", "__package__", "__builtins__"} | set(known)
    found = []

    def walk(t):
        for s in t.get_symbols():
            if t is top and (s.is_assigned() or s.is_imported()) or t is not top and s.is_declared_global() and s.is_assigned():
                have.add(s.get_name())
            elif s.is_referenced() and (t is top or s.is_global() and not s.is_local()):   # (a comprehension's own name can be both)
                found.append((s.get_name(), t.get_name()))
        for c in t.get_children():
            walk(c)
    walk(top)
    return sorted({(n, w) for n, w in found if n not in have}), have


class Names(unittest.TestCase):
    maxDiff = None

    def test_python_names_are_all_defined(self):
        """Studio's server parts share one namespace, so a slip in a name was only found by using that part."""
        files = [f for f in build_portable.APP_FILES + build_portable.studio_files() if f.endswith(".py")]
        texts = {}
        for rel in files:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                texts[rel] = f.read()
        parts = [f for f in files if f.startswith("studio/server_parts/")]
        self.assertGreater(len(parts), 20)
        shared = set()
        for rel in parts + ["studio/studio_server.py"]:
            shared |= unknown_names(texts[rel], rel)[1]
        wrong = {rel: got for rel in files
                 if (got := unknown_names(texts[rel], rel, shared if rel in parts or rel == "studio/studio_server.py" else ())[0])}
        self.assertEqual(wrong, {}, "names nobody defines")

    def test_a_slip_in_a_name_is_found(self):
        self.assertEqual(unknown_names("import os\ndef f(a):\n    b = a\n    return oss.path, b, [c for c in a], len(a)\n", "x")[0], [("oss", "f")])


if __name__ == "__main__":
    unittest.main()
