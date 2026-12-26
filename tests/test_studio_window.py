"""Studio's own window ("/?studio=1", audit of 8.47, item 44): the same page, opened by itself in an invisible Edge
window. Scene opens in it, the table isn't drawn, and the tracker is asked for much less than by its own window."""
import collections
import os
import subprocess
import time
import unittest
from urllib.parse import urlparse

import helpers  # noqa: F401 - puts the tracker's folder on the path
import server
import test_studio_page

CHECKS = b"""
(async () => {
  const q = s => document.querySelector(s), wait = ms => new Promise(r => setTimeout(r, ms));
  const errors = [], checks = [], add = (name, ok, why = "") => checks.push({name, ok: !!ok, why: String(why)});
  addEventListener("error", e => errors.push(e.message)); addEventListener("unhandledrejection", e => errors.push(String(e.reason?.stack || e.reason)));
  window.close = () => { window.closedIt = true; };
  await new Promise(r => addEventListener("load", r));
  for (let i = 0; i < 400 && !window.StudioScene?.state?.open; i++) await wait(50);
  add("Scene opened by itself", window.StudioScene?.state?.open);
  await wait(12000);
  add("a link's own words open nothing", !JSON.stringify(window.StudioScene?.state?.scene?.sims || []).includes("0000a001"), JSON.stringify(window.StudioScene?.state?.scene).slice(0, 200));
  add("no table", !q("#grid") && q("#studioWait"), q("#main").innerHTML.slice(0, 200));
  add("no welcome tour, What's new or notice", !q("#tourCard") && !q("#ask").open && !q("#toast .toast.show"), q("#toast").textContent);
  add("the neighbourhood is read", data?.sims?.length > 1 && hoods.length > 0);
  await StudioScene.close();
  await wait(900);
  add("closing Scene closes the window, or says it can be closed", window.closedIt && /You can close this window/.test(q("#studioWait").textContent), q("#studioWait")?.textContent);
  await fetch("/__page_checks", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({checks, errors})});
})();
"""


@unittest.skipUnless(test_studio_page.studio and test_studio_page.test_page.EDGE, "the studio folder or Edge isn't here")
class StudioWindow(test_studio_page.StudioPage):
    test_studio_page = None

    def test_studio_window(self):
        body = server.pagefiles.page_bytes(server.HERE)
        at = body.index(b"<script>")
        body = body[:at] + b"<script>" + CHECKS + b"</script>\n" + body[at:]
        server.page = lambda: (body, server.csp_for(body))
        asked, handler = [], self.httpd.RequestHandlerClass
        real = handler.do_GET

        def do_GET(h):
            asked.append((time.monotonic(), urlparse(h.path).path))
            return real(h)
        handler.do_GET = do_GET
        tmp = os.path.join(self.profile, "temp")
        os.makedirs(tmp, exist_ok=True)
        edge = subprocess.Popen([test_studio_page.test_page.EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                 "--disable-extensions", "--disable-sync", "--window-size=1400,900", "--lang=en-GB",
                                 f"--user-data-dir={self.profile}", f"http://127.0.0.1:{self.port}/?studio=1#%7B%22guids%22%3A%5B%220000a001%22%5D%7D"],   # (as another site could link to it)
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "TEMP": tmp, "TMP": tmp})
        try:
            finished = self.got.wait(90)
        finally:
            edge.terminate()
            try:
                edge.wait(15)
            except subprocess.TimeoutExpired:
                edge.kill()
        self.assertTrue(finished, "the window's checks didn't finish")
        for c in self.results["checks"]:
            with self.subTest(c["name"]):
                self.assertTrue(c["ok"], c["why"])
        self.assertEqual(self.results["errors"], [])
        n = collections.Counter(p for _, p in asked)
        self.assertEqual([p for p in n if p in ("/api/update", "/api/mods/pending", "/whats_new.js") or "/challenges/" in p or p.endswith(("/health", "/healthline"))],
                         [], "the tracker window's own questions")
        self.assertLessEqual(sum(v for p, v in n.items() if p.endswith("/stamp")), 4, "asked for a new save every 10 s, not every 2.5")
        self.assertLessEqual(n["/api/changes"], 2)


if __name__ == "__main__":
    unittest.main()
