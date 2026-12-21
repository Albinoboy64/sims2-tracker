/* Sims 2 Tracker Studio: a number beside every slider, and a double-click on a slider to put it back (8.37, item 49).
   Works on every Studio tool's sliders, however they're drawn: each slider gets a small number after it, kept up to
   date as it moves. Its "back to" value is data-reset when the slider has one, else the value it first showed. A
   reset is told to the tool as an ordinary move (input, then change), so its own Undo and preview follow.
   A slider with data-no-number is left alone. Nothing here talks to the tracker. */
(function () {
  "use strict";
  if (window.StudioSliders) return;
  const first = new Map();   // (a slider's id, or its place, -> the value it first showed)
  const keyOf = el => el.id || (el.dataset.f ? "f:" + el.dataset.f : "") || (el.name ? "n:" + el.name : "");
  const decimals = el => { const s = String(el.step || "1"); return s === "any" ? 2 : s.includes(".") ? Math.min(3, s.split(".")[1].length) : 0; };
  const shown = el => { const v = +el.value; return Number.isFinite(v) ? v.toFixed(decimals(el)) + (el.dataset.unit || "") : ""; };
  const STUDIO = '#studioScene, #studioMaker, #studioLots, #studioVideos, [id^="sc"], [id^="studio"]';   // (Studio's tools only, not the tracker's own page)
  function mark(el) {
    if (el.dataset.numbered || el.hasAttribute("data-no-number") || !el.closest(STUDIO)) return;
    el.dataset.numbered = "1";
    const k = keyOf(el);
    if (k && !first.has(k)) first.set(k, el.getAttribute("value") ?? el.value);
    const out = document.createElement("output");
    out.className = "sl-num"; out.setAttribute("aria-hidden", "true");   // (the slider itself says its value to a screen reader)
    out.textContent = shown(el);
    el.insertAdjacentElement("afterend", out);
    if (!el.title) el.title = "Double-click to put it back";
  }
  const numOf = el => el.nextElementSibling?.classList.contains("sl-num") ? el.nextElementSibling : null;
  function sweep(root) {
    for (const el of root.querySelectorAll('input[type="range"]:not([data-numbered]):not([data-no-number])')) mark(el);
    for (const el of root.querySelectorAll('input[type="range"][data-numbered]')) { const o = numOf(el); if (o) o.textContent = shown(el); }
  }
  function reset(el) {
    const back = el.dataset.reset ?? first.get(keyOf(el));
    if (back == null || el.disabled || String(+el.value) === String(+back)) return;
    el.value = back;
    el.dispatchEvent(new Event("input", {bubbles: true}));
    el.dispatchEvent(new Event("change", {bubbles: true}));
    const o = numOf(el);
    if (o) o.textContent = shown(el);
  }
  function watch(root = document.body) {
    if (!root || root.dataset?.slidersWatched) return;
    if (root.dataset) root.dataset.slidersWatched = "1";
    let queued = false;
    new MutationObserver(() => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; sweep(root); });
    }).observe(root, {childList: true, subtree: true});
    root.addEventListener("input", e => { const el = e.target; if (el.type === "range") { const o = numOf(el); if (o) o.textContent = shown(el); } }, true);
    root.addEventListener("dblclick", e => { if (e.target.type === "range" && e.target.dataset.numbered) { e.preventDefault(); reset(e.target); } }, true);
    sweep(root);
  }
  window.StudioSliders = {watch, reset, sweep};
})();
