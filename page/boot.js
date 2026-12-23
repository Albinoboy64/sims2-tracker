/* A small script of its own, run before the page's main one (audit of 8.47, item 41). The main script is one piece:
   a slip in any part stops all of it, and an error in its first parts came before the page's own error note
   (table.js) was set up, so the window sat on "Starting…" with nothing in tracker.log. This notes errors until then,
   and says so if the main script didn't get to its end. It uses nothing from the other parts. */
window.s2tBoot = (() => {
  let noting = true, started = false, first = "";
  const note = e => {
    if (!noting) return;
    const err = e.reason ?? e.error, message = String(err?.message ?? e.message ?? err ?? "").slice(0, 500);
    first ||= message;
    fetch("/api/clientlog", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({where: "start", message, stack: String(err?.stack || (e.lineno ? `at ${e.filename || "page"}:${e.lineno}:${e.colno || 0}` : "")).slice(0, 2000)})}).catch(() => {});
  };
  addEventListener("error", note);
  addEventListener("unhandledrejection", note);
  function check() {
    if (started) return;
    const main = document.getElementById("main"), dot = document.getElementById("dot"), status = document.getElementById("status");
    if (dot) dot.className = "dot off";
    if (status) status.textContent = "The page couldn't start";
    if (!main) return;
    main.innerHTML = `<div class="welcome" role="alert"><h2>The page couldn't start</h2><p>Your saves and notes are fine: this is a fault in the tracker's own page. It's noted in the tracker's log.</p>`
      + `<p>Close the tracker and open it again. If it happens again, download the tracker afresh from its page on GitHub, or ask for help with the line below.</p>`
      + `<p><code></code></p><p><button class="btn small" type="button">Try again</button></p></div>`;
    main.querySelector("code").textContent = first || "The page's script didn't run.";
    main.querySelector("button").onclick = () => location.reload();
  }
  document.addEventListener("DOMContentLoaded", check);   // (the main script has run to its end, or stopped, by then)
  return {ready() { noting = false; }, started() { started = true; }, check};
})();
