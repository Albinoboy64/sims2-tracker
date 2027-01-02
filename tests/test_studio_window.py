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

ASKS = b"""
localStorage.setItem("s2tp.studioAsk.first1", JSON.stringify({ask: {guids: ["0000a001"]}, at: Date.now()}));
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), errors = [], checks = [], add = (name, ok, why = "") => checks.push({name, ok: !!ok, why: String(why)});
  addEventListener("error", e => errors.push(e.message)); addEventListener("unhandledrejection", e => errors.push(String(e.reason?.stack || e.reason)));
  await new Promise(r => addEventListener("load", r));
  const has = async id => { for (let i = 0; i < 1000; i++) { if (JSON.stringify(window.StudioScene?.state?.scene?.sims || []).includes(id)) return true; await wait(50); } return false; };
  add("the Sim it was opened with is in the scene", await has("0000a001"), JSON.stringify(window.StudioScene?.state?.scene).slice(0, 200));
  const other = data.sims.find(s => s.guid !== "0000a001" && f3dAble(s)).guid;
  localStorage.setItem("s2tp.studioAsk.second2", JSON.stringify({ask: {guids: [other]}, at: Date.now()}));
  location.hash = "second2";
  add("and one asked for while it was open", await has(other), JSON.stringify(window.StudioScene?.state?.scene).slice(0, 200));
  add("each taken once, and the address left plain", !Object.keys(localStorage).some(k => k.startsWith("s2tp.studioAsk.")) && !location.hash, location.href);
  await fetch("/__page_checks", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({checks, errors})});
})();
"""

# (1109) New photo Sim… and then Scene, so quickly that the second address took the first's place: Scene, with the photo box on top
ASKED_TWICE = b"""
localStorage.setItem("s2tp.studioAsk.photo1", JSON.stringify({ask: {maker: "photo"}, at: Date.now() - 100}));
localStorage.setItem("s2tp.studioAsk.scene2", JSON.stringify({ask: {guids: ["0000a001"]}, at: Date.now()}));
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), errors = [], checks = [], add = (name, ok, why = "") => checks.push({name, ok: !!ok, why: String(why)});
  addEventListener("error", e => errors.push(e.message)); addEventListener("unhandledrejection", e => errors.push(String(e.reason?.stack || e.reason)));
  await new Promise(r => addEventListener("load", r));
  const box = () => document.querySelector("#scDialog h3")?.textContent || "";
  for (let i = 0; i < 1800 && box() !== "New Sim from a photo"; i++) await wait(50);   // (it opens once the Sim has loaded: up to 67 s on a PC flat out, 28 Dec)
  add("the photo box is open", box() === "New Sim from a photo", box());
  add("and the Sim asked for is in the scene", JSON.stringify(window.StudioScene?.state?.scene?.sims || []).includes("0000a001"), JSON.stringify(window.StudioScene?.state?.scene).slice(0, 200));
  add("both taken", !Object.keys(localStorage).some(k => k.startsWith("s2tp.studioAsk.")), Object.keys(localStorage).join());
  await fetch("/__page_checks", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({checks, errors})});
})();
"""


@unittest.skipUnless(test_studio_page.studio and test_studio_page.test_page.EDGE, "the studio folder or Edge isn't here")
class StudioWindow(test_studio_page.StudioPage):
    test_studio_page = test_studio_page_2 = None   # (test_studio_page runs those)

    def _open(self, checks, ask):   # (the window opened at this address, with these checks in it; the results are in self.results)
        body = server.pagefiles.page_bytes(server.HERE)
        at = body.index(b"<script>")
        body = body[:at] + b"<script>" + checks + b"</script>\n" + body[at:]
        server.page = lambda: (body, server.csp_for(body))
        tmp = os.path.join(self.profile, "temp")
        os.makedirs(tmp, exist_ok=True)
        edge = subprocess.Popen([test_studio_page.test_page.EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                 "--disable-extensions", "--disable-sync", "--window-size=1400,900", "--lang=en-GB",
                                 f"--user-data-dir={self.profile}", f"http://127.0.0.1:{self.port}/?studio=1#{ask}"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "TEMP": tmp, "TMP": tmp})
        try:
            finished = self.got.wait(150)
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

    def test_what_it_was_opened_with(self):   # (1084)
        self._open(ASKS, "first1")

    def test_asked_for_twice_at_once(self):   # (1109)
        self._open(ASKED_TWICE, "scene2")

    def test_studio_window(self):
        asked, handler = [], self.httpd.RequestHandlerClass
        real = handler.do_GET

        def do_GET(h):
            asked.append((time.monotonic(), urlparse(h.path).path))
            return real(h)
        handler.do_GET = do_GET
        self._open(CHECKS, "%7B%22guids%22%3A%5B%220000a001%22%5D%7D")   # (as another site could link to it)
        n = collections.Counter(p for _, p in asked)
        self.assertEqual([p for p in n if p in ("/api/update", "/api/mods/pending", "/whats_new.js") or "/challenges/" in p or p.endswith(("/health", "/healthline"))],
                         [], "the tracker window's own questions")
        self.assertLessEqual(sum(v for p, v in n.items() if p.endswith("/stamp")), 4, "asked for a new save every 10 s, not every 2.5")
        self.assertLessEqual(n["/api/changes"], 2)


if __name__ == "__main__":
    unittest.main()
