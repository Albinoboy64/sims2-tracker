/* Sims 2 Tracker Studio: one colour picker for Make for the game and the video editor's titles (8.37, item 48).
   A colour box with a colour code box beside it, and the last eight colours chosen as swatches. The page that uses it
   keeps its own Undo and preview: it gives `wire` what to do while a colour moves and once it's chosen.
   Nothing here talks to the tracker; the last colours are kept with the page's settings. */
(function () {
  "use strict";
  if (window.StudioColour) return;
  const KEY = "s2t-studio-colours", MOST = 8, HEX = /^#[0-9a-f]{6}$/;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const tidy = v => { v = String(v || "").trim().toLowerCase(); if (/^[0-9a-f]{6}$/.test(v)) v = "#" + v; if (/^#[0-9a-f]{3}$/.test(v)) v = "#" + [...v.slice(1)].map(c => c + c).join(""); return HEX.test(v) ? v : ""; };
  function recent() {
    // (audit of 8.47, item 39: with the page's other settings, which the tracker keeps; the old place read once more)
    try { const got = store.get("studioColours", null) || JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(got) ? got.filter(c => HEX.test(c)).slice(0, MOST) : []; }
    catch (_) { return []; }
  }
  function keep(c) {
    c = tidy(c);
    if (!c) return;
    store.set("studioColours", [c, ...recent().filter(x => x !== c)].slice(0, MOST));
  }
  // A colour box and its code box; `id` is the colour box's id, the code box is found by data-colour-code
  // (attrs: more attributes for the colour box, written by the caller)
  function field(id, value, label, extra = "", attrs = "") {
    const v = tidy(value) || "#ffffff";
    return `<span class="sc-field cp-field"><label for="${esc(id)}">${esc(label)}</label><span class="cp-row"><input type="color" id="${esc(id)}" value="${v}"${attrs ? " " + attrs : ""}>`
      + `<input type="text" class="cp-code" data-colour-code="${esc(id)}" value="${v}" maxlength="7" spellcheck="false" autocomplete="off" aria-label="${esc(label)}, as a colour code" title="A colour code such as #3a5fcd">${extra}</span></span>`;
  }
  function swatches(forId) {
    const got = recent();
    if (!got.length) return "";
    return `<span class="cp-swatches" role="group" aria-label="Colours you used last">${got.map(c => `<button type="button" class="cp-swatch" data-colour-swatch="${c}" data-colour-for="${esc(forId)}" style="background:${c}" title="${c}" aria-label="Use ${c}"></button>`).join("")}</span>`;
  }
  // A colour in a word ("dark blue"), for a part that has no name of its own (Make for the game: E16)
  function word(c) {
    const [r, g, b] = [1, 3, 5].map(k => parseInt(c.slice(k, k + 2), 16) / 255), hi = Math.max(r, g, b), lo = Math.min(r, g, b), d = hi - lo, l = (hi + lo) / 2;
    if (d < 0.07 || d / (1 - Math.abs(2 * l - 1) + 1e-6) < 0.1) return hi < 0.18 ? "black" : l < 0.35 ? "dark grey" : l < 0.62 ? "grey" : l < 0.85 ? "light grey" : "white";
    const h = 60 * (hi === r ? ((g - b) / d + 6) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4);
    if (h >= 12 && h < 48 && l < 0.42) return l < 0.16 ? "dark brown" : "brown";
    if (h >= 12 && h < 55 && l >= 0.6 && d < 0.4) return "beige";
    const n = [[12, "red"], [42, "orange"], [68, "yellow"], [165, "green"], [198, "turquoise"], [255, "blue"], [292, "purple"], [345, "pink"], [361, "red"]].find(x => h < x[0])[1];
    return hi < 0.18 ? "black" : (l < 0.25 ? "dark " : l > 0.72 ? "light " : "") + n;
  }
  // onMove(id, colour): while the colour box is moved; onSet(id, colour): once it's chosen (a code typed, a swatch,
  // or the colour box closed). Both get the colour box's id. Returns a function that takes the listeners off.
  function wire(root, onMove, onSet) {
    const box = id => root.querySelector(`#${CSS.escape(id)}`), code = id => root.querySelector(`[data-colour-code="${CSS.escape(id)}"]`);
    const input = e => {
      const t = e.target;
      if (t.type === "color" && code(t.id)) { code(t.id).value = t.value; onMove(t.id, t.value); }
      else if (t.dataset?.colourCode) {
        const c = tidy(t.value), b = box(t.dataset.colourCode);
        t.classList.toggle("bad", !!t.value && !c);
        if (c && b && b.value !== c) { b.value = c; onSet(b.id, c); keep(c); }
      }
    };
    const change = e => {
      const t = e.target;
      if (t.type === "color" && code(t.id)) { code(t.id).value = t.value; keep(t.value); onSet(t.id, t.value); }
      else if (t.dataset?.colourCode) { const b = box(t.dataset.colourCode); t.value = b ? b.value : t.value; t.classList.remove("bad"); }
    };
    const click = e => {
      const s = e.target.closest?.("[data-colour-swatch]");
      if (!s) return;
      const b = box(s.dataset.colourFor), c = s.dataset.colourSwatch;
      if (!b || !HEX.test(c)) return;
      b.value = c;
      if (code(b.id)) code(b.id).value = c;
      keep(c); onSet(b.id, c);
    };
    root.addEventListener("input", input); root.addEventListener("change", change); root.addEventListener("click", click);
    return () => { root.removeEventListener("input", input); root.removeEventListener("change", change); root.removeEventListener("click", click); };
  }
  window.StudioColour = {field, swatches, wire, recent, keep, tidy, word};
})();
