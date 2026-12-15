"""The accessibility check's own rules (tools/a11y_check.py), on made-up HTML in an invisible Edge window, and its
report. Temporary folders only; no server, no network. Skipped when Edge isn't installed."""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers  # noqa: F401  (puts the tracker on the path)
import test_page

sys.path.insert(0, os.path.join(helpers.ROOT, "tools"))
import a11y_check  # noqa: E402

# Each case: made-up HTML, and the kinds of finding the rules must give for it (none for the good ones).
CASES = {
    "button with no name": ('<button></button>', ["name"]),
    "button named by its text": ('<button>Save</button>', []),
    "icon button with aria-label": ('<button aria-label="Close"><span aria-hidden="true">x</span></button>', []),
    "icon button with only a hidden icon": ('<button><span aria-hidden="true">x</span></button>', ["name"]),
    "link named by a picture's alt": ('<a href="#a"><img src="data:," alt="Home" width="8" height="8"></a>', []),
    "input with a label": ('<label for="i1">Name</label><input id="i1">', []),
    "input inside its label": ('<label>Name <input></label>', []),
    "input with no label": ('<input>', ["name"]),
    "select named by aria-labelledby": ('<span id="l2">Game</span><select aria-labelledby="l2"><option>A</option></select>', []),
    "picture with no alt": ('<img src="data:," width="8" height="8">', ["alt"]),
    "decorative picture": ('<img src="data:," alt="" width="8" height="8">', []),
    "role img with no name": ('<div role="img" style="width:8px;height:8px"></div>', ["alt"]),
    "grey on white": ('<p style="color:#999;background:#fff">Faint text</p>', ["contrast"]),
    "dark on white": ('<p style="color:#333;background:#fff">Clear text</p>', []),
    "large grey text passes at 3 to 1": ('<p style="color:#888;background:#fff;font-size:30px">Big text</p>', []),
    "large light text fails": ('<p style="color:#bbb;background:#fff;font-size:30px">Big text</p>', ["contrast"]),
    "faded by opacity": ('<p style="color:#000;background:#fff"><span style="opacity:.3">Faded</span></p>', ["contrast"]),
    "background from a parent": ('<div style="background:#222"><p style="color:#333">Dark on dark</p></div>', ["contrast"]),
    "text over a gradient is skipped": ('<div style="background:linear-gradient(#fff,#eee)"><p style="color:#ccc">Unknown</p></div>', []),
    "clickable div": ('<div onclick="1" style="cursor:pointer">Open</div>', ["mouse"]),
    "clickable span inside a button": ('<button><span style="cursor:pointer">Open</span></button>', []),
    "container that only listens for clicks inside it": ('<div onclick="1">Nothing to press yet</div>', []),
    "backdrop over the page": ('<div onclick="1" style="cursor:pointer;position:fixed;inset:0"></div>', []),
    "shown only on hover": ('<p style="color:#eee;background:#fff;opacity:0">Hidden grip</p>', []),
    "role button that can take focus but has no key handler": ('<div role="button" tabindex="0">Go</div>', ["keys"]),
    "role button with a key handler": ('<div role="button" tabindex="0" onkeydown="1">Go</div>', []),
    "positive tabindex": ('<button tabindex="3">First</button>', ["tabindex"]),
    "headings in order": ('<h2>A</h2><h3>B</h3><h2>C</h2>', []),
    "heading skips a level": ('<h2>A</h2><h4>B</h4>', ["heading"]),
}

PAGE = """<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8"><script>%s</script></head>
<body style="background:#fff;color:#000">%s<pre id="out"></pre><script>
const got = {};
for (const s of document.querySelectorAll("section[data-case]")) got[s.dataset.case] = A11Y.audit(s).map(f => f.kind);
got["duplicate ids"] = A11Y.duplicateIds().filter(f => f.where === "#twice").map(f => f.kind);
const trap = document.getElementById("trap");
trap.addEventListener("keydown", e => { if (e.key === "Tab") e.preventDefault(); });
got["focus stuck"] = A11Y.tabbing(document.getElementById("stuckbox"), false).map(f => f.kind);
got["modal that lets Tab out"] = A11Y.tabbing(document.getElementById("loose"), true).map(f => f.kind);
const kept = document.getElementById("kept");
kept.addEventListener("keydown", e => {
  if (e.key !== "Tab") return;
  const b = [...kept.querySelectorAll("button")];
  if (!e.shiftKey && document.activeElement === b[b.length - 1]) { e.preventDefault(); b[0].focus(); }
  if (e.shiftKey && document.activeElement === b[0]) { e.preventDefault(); b[b.length - 1].focus(); }
});
got["modal that keeps Tab in"] = A11Y.tabbing(kept, true).map(f => f.kind);
document.getElementById("out").textContent = JSON.stringify(got);
</script></body></html>"""

EXTRA = """<div id="twice">one</div><div id="twice">two</div>
<div id="stuckbox"><button>Before</button><button id="trap">Trap</button><button>After</button></div>
<div id="loose" role="dialog" aria-modal="true"><button>One</button><button>Two</button></div>
<div id="kept" role="dialog" aria-modal="true"><button>One</button><button>Two</button></div>"""

WANT_EXTRA = {"duplicate ids": ["dup_id"], "focus stuck": ["stuck"], "modal that lets Tab out": ["focus_out"],
              "modal that keeps Tab in": []}


def run_rules():
    """Every case's finding kinds, from the rules run in Edge on one made-up page."""
    tmp = tempfile.mkdtemp(prefix="s2t-a11y-")
    try:
        body = "".join(f'<section data-case="{html.escape(k)}">{v[0]}</section>' for k, v in CASES.items()) + EXTRA
        page = os.path.join(tmp, "page.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(PAGE % (a11y_check.RULES_JS, body))
        profile, temp = os.path.join(tmp, "profile"), os.path.join(tmp, "temp")
        os.makedirs(temp)
        out = subprocess.run([test_page.EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                              "--disable-extensions", "--disable-sync", "--window-size=1400,900", f"--user-data-dir={profile}",
                              "--dump-dom", "file:///" + page.replace("\\", "/")],
                             capture_output=True, timeout=90, env={**os.environ, "TEMP": temp, "TMP": temp})
        m = re.search(r'<pre id="out">(.*?)</pre>', out.stdout.decode("utf-8", "replace"), re.S)
        if not m:
            raise AssertionError("Edge gave no results: " + out.stderr.decode("utf-8", "replace")[-500:])
        return json.loads(html.unescape(m.group(1)))
    finally:
        for _ in range(20):     # Edge lets go of its profile a moment after it closes
            shutil.rmtree(tmp, ignore_errors=True)
            if not os.path.exists(tmp):
                break
            import time
            time.sleep(0.25)


@unittest.skipUnless(test_page.EDGE, "Microsoft Edge isn't installed")
class RuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = run_rules()

    def test_each_case(self):
        for case, (_html, want) in CASES.items():
            with self.subTest(case):
                self.assertEqual(sorted(self.got.get(case, ["(not run)"])), sorted(want))

    def test_page_wide_rules(self):
        for case, want in WANT_EXTRA.items():
            with self.subTest(case):
                self.assertEqual(self.got.get(case), want)


class ReportTests(unittest.TestCase):
    GOT = {"findings": [{"kind": "contrast", "where": "#dBody p.hint", "text": "Faint", "detail": "2.8:1 where 4.5:1 is needed", "place": "Lots"},
                        {"kind": "name", "where": "#mapIn", "text": "", "detail": "", "place": "Main page"},
                        {"kind": "name", "where": "#x", "text": "", "detail": "", "place": "Lots"}],
           "visited": ["Main page", "Lots", "Guides"], "stats": {"contrast_skipped": 4}, "notes": [], "errors": []}

    def test_report_groups_by_place_with_counts(self):
        text = a11y_check.report(self.GOT)
        self.assertTrue(text.startswith("Accessibility check: 3 findings in 2 of the 3 places looked at."))
        self.assertIn("Contrast not checked for 4 pieces of text", text)
        self.assertIn("  No name                     2", text)
        self.assertIn("Lots (2)", text)
        self.assertIn('- Low contrast: #dBody p.hint "Faint". 2.8:1 where 4.5:1 is needed: hard to read', text)
        self.assertLess(text.index("Main page (1)"), text.index("Lots (2)"))   # places in the order the walk went

    def test_every_kind_has_words(self):
        for kind, (title, why) in a11y_check.KINDS.items():
            self.assertEqual(title[0], title[0].upper(), kind)
            self.assertNotIn("!", title + why)
            self.assertTrue(why.endswith("."), kind)

    def test_a_run_that_fails_still_reports_and_exits_0(self):
        real = a11y_check.walk
        a11y_check.walk = lambda studio: (_ for _ in ()).throw(RuntimeError("no Edge here"))
        try:
            import io
            from unittest import mock
            buf = io.BytesIO()
            with mock.patch.object(sys, "stdout", mock.Mock(buffer=buf, encoding="utf-8")):
                self.assertEqual(a11y_check.main([]), 0)
        finally:
            a11y_check.walk = real
        self.assertIn(b"couldn't run the check: no Edge here", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
