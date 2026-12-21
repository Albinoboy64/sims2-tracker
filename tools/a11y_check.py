r"""Accessibility check: goes through the tracker's page and reports what may be hard to use with a screen reader or
the keyboard, or hard to read. It reports only and changes nothing (end-of-work plan, phase 7).

    py -B tools\a11y_check.py [--studio] [--json out.json]

It uses the page test's own set-up (tests\test_page.py): a test tracker on a free port with the made-up
neighbourhood, in an invisible Microsoft Edge window. Nothing touches real saves or the network. With --studio, Studio
is switched on (tests\test_studio_page.py's set-up) and its pages are gone through too.

On the main page, then each tool on the side bar, each tab in it, a few Sims' and every household's pages, the
toolbar's menus and the finder (Ctrl+K), it looks for:
- buttons, links and form controls with no name a screen reader can read;
- pictures with no alt text (decorative ones should have alt="");
- text below 4.5:1 contrast with its background (3:1 for large text);
- things that look clickable but can't be reached with the Tab key, Tab order changed with a positive tabindex, and
  places where Tab stops moving;
- windows that don't move focus into themselves, let Tab leave them, or don't close with Escape;
- headings that skip a level, and IDs used more than once.

Each finding is listed once, under the first place it was seen. It always exits 0: a report, not a gate.

Since Phase 7 it also builds a lot in the Lot maker (with Studio), and looks at the main page, Today, the Save check,
the Downloads check, Settings, Make for the game and the Lot maker again in the dark and high-contrast themes.

What it can't see: contrast over pictures and gradients (skipped, and counted), and what a screen reader really says
(names are worked out the way browsers do, in short). A finding is worth a look, not always a fault.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")
RUN_LIMIT = 600     # seconds for the whole walk through the page

# What each kind of finding is called and why it matters. {detail} is filled in from the page where there is one.
KINDS = {
    "name": ("No name", "A screen reader can only say what kind of control this is, not what it does."),
    "alt": ("No alt text", "A screen reader can't describe the picture. A picture that's only decoration should have "
                           "alt=\"\" so it's passed over."),
    "contrast": ("Low contrast", "{detail}: hard to read for anyone with low vision, or on a dim screen."),
    "mouse": ("Mouse only", "It looks clickable but the Tab key never reaches it, so it can't be used without a mouse."),
    "keys": ("No Enter or Space", "It can take focus, but nothing listens for Enter or Space on it, so a keyboard user "
                                  "may not be able to press it."),
    "tabindex": ("Tab order changed", "A tabindex above 0 moves it ahead of everything else, so Tab jumps around the page."),
    "stuck": ("Tab stops here", "Tab doesn't move on from here, so a keyboard user is stuck."),
    "focus_in": ("Focus left behind", "Opening this window leaves focus on {detail}, so a keyboard or screen reader "
                                      "user stays on the page underneath."),
    "focus_out": ("Tab leaves the window", "{detail} can move out of this window while it's open, onto the page "
                                           "underneath."),
    "escape": ("No Escape", "Escape doesn't close it, so a keyboard user has to find the close button."),
    "heading": ("Heading skips a level", "{detail}: screen reader users move by headings and may think something is "
                                         "missing."),
    "dup_id": ("ID used twice", "{detail}: labels and links that point at it may find the wrong one."),
}
ORDER = list(KINDS)


# ---------------------------------------------------------------- the rules (run in the page)

RULES_JS = r"""
"use strict";
window.A11Y = (() => {
  // Elements with their own click or key listeners, noted as the page adds them (this runs before the page's code).
  const clicky = new WeakSet(), keyed = new WeakSet();
  const add = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (type, fn, opts) {
    const on = this ?? window;   // a bare addEventListener(...) is the window's, and `this` is undefined here (strict)
    if (/^(click|mousedown|mouseup|pointerdown|pointerup|dblclick)$/.test(type)) clicky.add(on);
    if (/^(keydown|keyup|keypress)$/.test(type)) keyed.add(on);
    return add.call(on, type, fn, opts);
  };
  const txt = s => String(s || "").replace(/\s+/g, " ").trim();
  const css = el => getComputedStyle(el);
  function shown(el) {
    if (!el.isConnected || !el.getClientRects().length) return false;
    const s = css(el);
    if (s.visibility === "hidden" || s.display === "none") return false;
    for (let e = el, o = 1; e; e = e.parentElement) { o *= parseFloat(css(e).opacity); if (o < 0.05) return false; }   // (shown on hover)
    const r = el.getBoundingClientRect();
    return r.width > 1 || r.height > 1;     // (a visually hidden ".sr" text is 1 by 1)
  }
  const hiddenFromAt = el => !!el.closest('[aria-hidden="true"], [inert]');
  function textOf(node) {
    let out = "";
    for (const n of node.childNodes) {
      if (n.nodeType === 3) { out += n.textContent; continue; }
      if (n.nodeType !== 1 || n.getAttribute("aria-hidden") === "true") continue;
      const s = css(n);
      if (s.display === "none" || s.visibility === "hidden") continue;
      if (n.tagName === "IMG") out += " " + (n.getAttribute("alt") || "");
      else if (n.getAttribute("aria-label")) out += " " + n.getAttribute("aria-label");
      else if (n.tagName.toLowerCase() === "svg") out += " " + (n.querySelector("title")?.textContent || "");
      else out += " " + textOf(n);
    }
    return out;
  }
  // The name a screen reader reads, worked out as browsers do, in short (accname 1.2: labelled by, label, label
  // element or content, then title or placeholder).
  function name(el) {
    const by = el.getAttribute("aria-labelledby");
    if (by) {
      const s = txt(by.split(/\s+/).map(id => { const t = document.getElementById(id); return t ? textOf(t) : ""; }).join(" "));
      if (s) return s;
    }
    const label = txt(el.getAttribute("aria-label"));
    if (label) return label;
    const tag = el.tagName;
    if (tag === "INPUT" && /^(button|submit|reset)$/.test(el.type)) return txt(el.value) || (el.type === "button" ? "" : el.type);
    if (tag === "INPUT" && el.type === "image") return txt(el.getAttribute("alt"));
    if (/^(INPUT|SELECT|TEXTAREA|METER|PROGRESS|OUTPUT)$/.test(tag)) {
      const l = txt([...(el.labels || [])].map(textOf).join(" "));
      if (l) return l;
    } else {
      const c = txt(textOf(el));
      if (c) return c;
    }
    return txt(el.getAttribute("title")) || (/^(INPUT|TEXTAREA)$/.test(tag) ? txt(el.getAttribute("placeholder")) : "");
  }
  function where(el) {
    const part = e => e.id ? "#" + e.id : e.tagName.toLowerCase() + [...e.classList].slice(0, 2).map(c => "." + c).join("");
    if (el.id) return part(el);
    let up = el.parentElement;
    while (up && !up.id) up = up.parentElement;
    return (up ? part(up) + " " : "") + part(el);
  }
  const words = el => txt(name(el) || el.textContent).slice(0, 60);
  const CONTROL = "button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=link], [role=tab], "
    + "[role=checkbox], [role=switch], [role=menuitem], [role=menuitemcheckbox], [role=menuitemradio], [role=option], [role=radio], "
    + "[role=combobox], [role=slider], [role=spinbutton], [role=textbox], [role=searchbox], [role=listbox]";
  const NATIVE = /^(A|BUTTON|INPUT|SELECT|TEXTAREA|SUMMARY|OPTION|LABEL|AUDIO|VIDEO|IFRAME)$/;
  const focusable = el => el.tabIndex >= 0 && !el.disabled && !el.closest("[inert]");

  // ---- colours
  function rgba(s) {
    const m = /^rgba?\(([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.]+%?))?\)$/.exec(String(s).trim());
    if (!m) return null;
    let a = m[4] === undefined ? 1 : m[4].endsWith("%") ? parseFloat(m[4]) / 100 : parseFloat(m[4]);
    return [+m[1], +m[2], +m[3], a];
  }
  const over = (top, under) => [0, 1, 2].map(i => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
  function lum(c) {
    const f = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  }
  function ratio(a, b) { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
  // The colour behind an element: its own and its parents' backgrounds, laid over white. null over a picture or a
  // gradient (it can't be told from the styles alone).
  function behind(el) {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = css(e);
      if (s.backgroundImage && s.backgroundImage !== "none") return null;
      const c = rgba(s.backgroundColor);
      if (c === null) return null;
      if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    let colour = [255, 255, 255, 1];
    for (const c of layers.reverse()) colour = over(c, colour);
    return colour;
  }
  function opacity(el) { let o = 1; for (let e = el; e; e = e.parentElement) o *= parseFloat(css(e).opacity); return o; }

  // ---- the rules: findings [{kind, where, text, detail}] for the elements inside root, but not inside `skip`
  function audit(root, skip = [], stats = {contrast_skipped: 0}) {
    const out = [];
    const mine = el => !skip.some(s => s !== root && s.contains(el) && !s.contains(root));
    const all = [...root.querySelectorAll("*")].filter(mine);
    const note = (kind, el, detail = "") => out.push({kind, where: where(el), text: words(el), detail});
    for (const el of all) {
      if (!shown(el)) continue;
      const atHidden = hiddenFromAt(el);
      // names
      if (el.matches(CONTROL) && !atHidden && !name(el)) note("name", el);
      // pictures
      if (!atHidden && el.tagName === "IMG" && !el.hasAttribute("alt") && !/^(presentation|none)$/.test(el.getAttribute("role") || "")) note("alt", el);
      if (!atHidden && el.getAttribute("role") === "img" && !name(el)) note("alt", el);
      // keyboard
      if (el.tabIndex > 0) note("tabindex", el, String(el.tabIndex));
      // Looks clickable: a pointer of its own (not one it inherits). A container that only listens for clicks on what's
      // inside it shows no pointer; a backdrop over the page (closed by Escape too) is passed over.
      const r = el.getBoundingClientRect();
      const looksClickable = css(el).cursor === "pointer" && css(el).pointerEvents !== "none"
        && (!el.parentElement || css(el.parentElement).cursor !== "pointer" || clicky.has(el) || typeof el.onclick === "function")
        && !(r.width * r.height > innerWidth * innerHeight / 2 && !txt(el.textContent));
      if (looksClickable && !focusable(el) && !NATIVE.test(el.tagName) && !el.closest("label")
          && el.getAttribute("role") !== "option" && !el.disabled
          && !(el.parentElement && el.parentElement.closest(CONTROL + ", [tabindex]:not([tabindex='-1'])"))
          && !el.querySelector(CONTROL + ", [tabindex]:not([tabindex='-1'])")) note("mouse", el);
      if (focusable(el) && !NATIVE.test(el.tagName) && /^(button|link|tab|checkbox|switch|menuitem|radio)$/.test(el.getAttribute("role") || "")) {
        let heard = false;
        for (let e = el; e && e !== document.body; e = e.parentElement) if (keyed.has(e) || typeof e.onkeydown === "function") { heard = true; break; }
        if (!heard) note("keys", el);
      }
      // contrast: elements with text of their own
      const own = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      if (own && !el.closest(":disabled, option, select, [aria-disabled='true']")) {
        const s = css(el), fg = rgba(s.color), bg = behind(el);
        if (!fg || !bg) { stats.contrast_skipped++; continue; }
        const text = over([fg[0], fg[1], fg[2], fg[3] * opacity(el)], bg);
        const size = parseFloat(s.fontSize), large = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight) >= 700);
        const need = large ? 3 : 4.5, got = ratio(text, bg);
        if (got < need) note("contrast", el, `${got.toFixed(1)}:1 where ${need}:1 is needed`);
      }
    }
    // headings
    let last = 0;
    for (const h of all.filter(e => /^H[1-6]$/.test(e.tagName) || e.getAttribute("role") === "heading")) {
      if (!shown(h) || hiddenFromAt(h)) continue;
      const level = /^H[1-6]$/.test(h.tagName) ? +h.tagName[1] : +(h.getAttribute("aria-level") || 2);
      if (last && level > last + 1) note("heading", h, `an h${level} straight after an h${last}`);
      last = level;
    }
    return out;
  }
  function duplicateIds() {
    const seen = new Map(), out = [];
    for (const el of document.querySelectorAll("[id]")) {
      if (!el.id) continue;
      if (seen.has(el.id)) {
        if (seen.get(el.id) === 1) out.push({kind: "dup_id", where: "#" + el.id, text: words(el), detail: `id "${el.id}" is on more than one element`});
        seen.set(el.id, 2);
      } else seen.set(el.id, 1);
    }
    return out;
  }
  // Tab from each place it can stop: a key handler that swallows Tab without moving focus leaves the user stuck.
  // `modal`: inside a window that should keep focus in, Tab from the last place must come back round inside it.
  function tabbing(root, modal, limit = 250) {
    const out = [];
    const stops = [...root.querySelectorAll("*")].filter(e => focusable(e) && shown(e)).slice(0, limit);
    const tab = (el, back) => { const ev = new KeyboardEvent("keydown", {key: "Tab", shiftKey: back, bubbles: true, cancelable: true}); el.dispatchEvent(ev); return ev.defaultPrevented; };
    const before = document.activeElement;
    for (const el of stops) {
      el.focus({preventScroll: true});
      if (document.activeElement !== el) continue;
      if (tab(el, false) && document.activeElement === el && stops.length > 1)
        out.push({kind: "stuck", where: where(el), text: words(el), detail: ""});
    }
    if (modal && stops.length && !root.matches(":modal")) {
      const lastStop = stops[stops.length - 1], firstStop = stops[0];
      lastStop.focus({preventScroll: true});
      const kept = tab(lastStop, false) && root.contains(document.activeElement);
      firstStop.focus({preventScroll: true});
      const keptBack = tab(firstStop, true) && root.contains(document.activeElement);
      if (!kept || !keptBack)
        out.push({kind: "focus_out", where: where(root), text: words(root),
                  detail: !kept ? `Tab from its last control (${where(lastStop)})` : `Shift+Tab from its first control (${where(firstStop)})`});
    }
    before?.focus?.({preventScroll: true});
    return out;
  }
  return {audit, duplicateIds, tabbing, name, where, words, shown};
})();
"""

# ---------------------------------------------------------------- the walk through the page

WALK_JS = r"""
"use strict";
(() => {
  const STUDIO = /studio=1/.test(location.hash);
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  const errors = [];
  const txt = s => String(s || "").replace(/\s+/g, " ").trim();
  addEventListener("error", e => errors.push(`${e.message} (line ${e.lineno})`));
  addEventListener("unhandledrejection", e => errors.push("unhandled: " + (e.reason && (e.reason.stack || e.reason))));
  window.confirm = () => true;
  async function until(test, ms = 8000) {
    const end = Date.now() + ms;
    for (;;) {
      let v; try { v = test(); } catch { v = false; }
      if (v || Date.now() > end) return v;
      await sleep(40);
    }
  }
  const key = (k, el, more = {}) => (el || document.activeElement || document.body).dispatchEvent(
    new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true, ...more}));
  // Everything that can sit over the page: panels, full views, dialogs, Studio's windows.
  const LAYERS = "#drawer, .fullview, .treeview, dialog, #lightbox, [role=dialog], [aria-modal=true], #studioScene, #studioMaker, #tourCard, .menu-panel, [role=menu]";
  const layers = () => qa(LAYERS);
  const open = () => layers().filter(e => A11Y.shown(e) && !layers().some(o => o !== e && o.contains(e) && A11Y.shown(o)) && !e.matches(".menu-panel, [role=menu]"));
  const dialogish = e => e.matches("dialog, [role=dialog], [aria-modal=true]") && e.getAttribute("aria-modal") !== "false";
  const modal = e => e.getAttribute("aria-modal") === "true" || e.matches("dialog:modal");   // (keeps focus inside)
  const settle = async () => { await sleep(150); await until(() => !open().some(e => /Loading…|Reading…/.test(e.textContent)), 4000); await sleep(100); };

  const findings = [], visited = [], seen = new Set(), stats = {contrast_skipped: 0}, notes = [];
  function record(list, place) {
    for (const f of list) {
      const k = [f.kind, f.where, f.text].join("|");
      if (seen.has(k)) continue;
      seen.add(k);
      findings.push({...f, place});
    }
  }
  function look(place) {
    visited.push(place);
    const roots = open();
    if (!roots.length) record(A11Y.audit(document.body, layers(), stats), place);
    for (const r of roots) record(A11Y.audit(r, layers(), stats), place);
    record(A11Y.duplicateIds(), place);
  }
  async function closeAll(place) {
    for (const r of open()) {
      if (r.tagName === "DIALOG" && r.matches(":modal")) {     // (the browser closes it on Escape; a synthetic key can't)
        const ev = new Event("cancel", {cancelable: true});
        r.dispatchEvent(ev);
        if (ev.defaultPrevented) record([{kind: "escape", where: A11Y.where(r), text: A11Y.words(r), detail: ""}], place);
        r.close();
        await sleep(150);
        continue;
      }
      for (let i = 0; i < 5 && A11Y.shown(r); i++) {
        key("Escape", r.contains(document.activeElement) ? document.activeElement : (r.querySelector("canvas") || r));
        await sleep(250);
      }
      if (A11Y.shown(r)) {
        record([{kind: "escape", where: A11Y.where(r), text: A11Y.words(r), detail: ""}], place);
        if (r.tagName === "DIALOG") r.close();
        else if (r.id === "drawer") closePanel(true);
        else r.querySelector("[id$=Close], .x, [aria-label=Close]")?.click();
        await sleep(250);
      }
    }
    for (let i = 0; i < 4 && open().length; i++) { key("Escape", document.body); await sleep(200); }
    if (typeof closePanel === "function" && document.body.classList.contains("panel-open")) closePanel(true);
    await sleep(100);
  }
  // A window just opened: focus inside it, Tab kept inside, then every tab in it.
  async function visit(place) {
    await settle();
    let roots = open();
    if (!roots.length) { notes.push(`${place}: nothing opened`); return; }
    // (a window that loads its code first, such as Scene, moves focus in when it's ready)
    await until(() => open().every(r => !dialogish(r) || r.contains(document.activeElement)), 3000);
    await sleep(150);
    roots = open();
    for (const r of roots)
      if (dialogish(r) && !r.contains(document.activeElement))
        record([{kind: "focus_in", where: A11Y.where(r), text: A11Y.words(r),
                 detail: document.activeElement && document.activeElement !== document.body ? A11Y.where(document.activeElement) : "the page itself"}], place);
    look(place);
    for (const r of roots) record(A11Y.tabbing(r, modal(r)), place);
    const done = new Set();
    for (let i = 0; i < 24; i++) {
      const tab = open().flatMap(r => [...r.querySelectorAll("[role=tab]")]).find(t => A11Y.shown(t) && !done.has(A11Y.words(t)) && t.getAttribute("aria-selected") !== "true");
      if (!tab) break;
      done.add(A11Y.words(tab));
      tab.click();
      await settle();
      const p = `${place}, ${A11Y.words(tab)} tab`;
      look(p);
      for (const r of open()) record(A11Y.tabbing(r, false), p);
    }
  }

  async function run() {
    await until(() => qa("#grid .simlink").length, 15000);
    if (await until(() => q("#tourCard"), 5000)) {
      await until(() => q("#tourNext"));
      look("Welcome tour");
      for (let i = 0; i < 30 && q("#tourCard"); i++) { await until(() => q("#tourNext"), 3000); q("#tourNext")?.click(); await sleep(80); }
    }
    if (STUDIO) { await until(() => window.Studio && q("#sceneBtn"), 10000); if (window.Studio) Studio.here = true; }
    await closeAll("Welcome tour");
    look("Main page");
    record(A11Y.tabbing(document.body, false), "Main page");

    for (const d of qa("details.menu")) {
      const label = A11Y.words(d.querySelector("summary")).replace(/[▾▴]/g, "").trim();
      d.open = true; await sleep(150);
      record(A11Y.audit(d, [], stats), `Main page, ${label} menu`); visited.push(`Main page, ${label} menu`);
      d.open = false;
    }
    if (q("#exportBtn")) {
      q("#exportBtn").click(); await sleep(200);
      const menu = q("#exportMenu");
      if (menu && A11Y.shown(menu)) { record(A11Y.audit(menu, [], stats), "Main page, Export menu"); visited.push("Main page, Export menu"); }
      key("Escape"); await sleep(150);
      if (menu && A11Y.shown(menu)) { record([{kind: "escape", where: "#exportMenu", text: "Export", detail: ""}], "Main page, Export menu"); q("#exportBtn").click(); }
    }

    // (Phase 5) a new copy keeps the extra tools under More tools: every tool is shown, so each is looked at
    if (typeof store !== "undefined" && window.applyLook) { store.set("railAll", true); applyLook(); window.railMoreSync?.(); await sleep(100); }
    const tools = qa("#settingsBtn, #helpBtn, #rail .rail-item, #helpDetBtn").filter(b => !/^(homeBtn|railFold|moreBtn)$/.test(b.id) && A11Y.shown(b));
    for (const b of [...new Set(tools)]) {
      const label = txt(b.getAttribute("aria-label") || b.querySelector(".lbl")?.textContent || A11Y.words(b));
      b.focus(); b.click();
      await until(() => open().length, 4000);
      await visit(label);
      await closeAll(label);
    }

    const simIds = [...new Set(qa("#grid .simlink").map(s => s.dataset.sim))].slice(0, 3);
    for (const id of simIds) {
      const s = q(`#grid .simlink[data-sim="${id}"]`);
      const label = `Sim's page (${A11Y.words(s)})`;
      s.focus(); s.click();
      await until(() => open().length, 4000);
      await visit(label);
      await closeAll(label);
    }
    for (const h of qa("#grid .hh-name")) {
      const label = `Household page (${A11Y.words(h)})`;
      h.focus(); h.click();
      await until(() => open().length, 4000);
      await visit(label);
      await closeAll(label);
    }
    key("k", document.body, {ctrlKey: true});
    await until(() => open().length, 3000);
    await visit("Finder");
    await closeAll("Finder");

    // (Phase 7) the Lot maker's builder, with sizes and coverings given by hand (the test game has no lot templates)
    if (STUDIO && window.Studio?.lots) {
      await Studio.lots({});
      await until(() => window.StudioLots?.state.loaded, 5000);
      Object.assign(StudioLots.state, {sizes: [{kind: "home", width: 30, depth: 30}], walls: [{guid: "2cd905d3", name: "Paint"}],
                                       floors: [{guid: "8d5b8978", name: "Carpet"}], wall: "2cd905d3", floor: "8d5b8978", roofCovers: [{guid: "0cdcc049", name: "Slate"}]});
      q('#studioLots [data-lm-start="empty"]')?.click();
      if (await until(() => q("#lmPlan"), 3000)) await visit("Lot maker, building a lot");
      else notes.push("Lot maker, building a lot: the builder didn't open");
      await closeAll("Lot maker, building a lot");
    }
    // (Phase 7) the dark and high-contrast themes: the main page and the screens used most, looked at again in each
    if (typeof store !== "undefined" && window.applyLook) {
      const was = store.get("theme", "auto");
      for (const [theme, name] of [["dark", "dark theme"], ["contrast", "high-contrast theme"]]) {
        store.set("theme", theme); applyLook(); await sleep(150);
        look(`Main page (${name})`);
        for (const id of ["todayBtn", "healthBtn", "ccBtn", "settingsBtn", "makerBtn", "lotMakerBtn"]) {
          const b = q("#" + id);
          if (!b || !A11Y.shown(b)) continue;
          const label = `${txt(b.getAttribute("aria-label") || b.querySelector(".lbl")?.textContent || A11Y.words(b))} (${name})`;
          b.click();
          await until(() => open().length, 4000);
          await settle();
          look(label);
          await closeAll(label);
        }
      }
      store.set("theme", was); applyLook();
    }
  }
  addEventListener("load", () => setTimeout(async () => {
    try { await run(); } catch (e) { errors.push("the walk stopped: " + ((e && e.stack) || e)); }
    await fetch("/__page_checks", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({findings, visited, stats, notes, errors})});
  }, 300));
})();
"""


# ---------------------------------------------------------------- running it

def _page_with(body, script):
    """index.html with `script` added before its first script, as the page test adds its checks."""
    assert b"</script>" not in script
    at = body.index(b"<script>")
    return body[:at] + b"<script>" + script + b"</script>\n" + body[at:]


def walk(studio=False):
    """Run the walk on a test tracker: the page's report {findings, visited, stats, notes, errors}."""
    if TESTS not in sys.path:
        sys.path.insert(0, TESTS)
    import test_page
    import pagefiles
    import server
    if not test_page.EDGE:
        raise RuntimeError("Microsoft Edge isn't installed")
    base = test_page.PageTests
    if studio:
        import test_studio_page
        if not test_studio_page.studio:
            raise RuntimeError("the studio folder isn't part of this copy")
        base = test_studio_page.StudioPage
    got = {}

    class Walk(base):
        PARTS = 1

        def setUp(self):
            super().setUp()
            body = pagefiles.page_bytes(server.HERE)   # (8.31: index.html with its parts in page/)
            page = _page_with(body, (RULES_JS + WALK_JS).encode("utf-8"))
            server.page = lambda: (page, server.csp_for(page))

        def runTest(self):
            tmp = os.path.join(self.profile, "temp")
            os.makedirs(tmp, exist_ok=True)
            hash_ = "#studio=1" if studio else ""
            # (as test_page.run_part starts Edge: its temp folder inside the profile, which tearDown removes)
            edge = subprocess.Popen([test_page.EDGE, "--headless=new", "--disable-gpu", "--no-first-run",
                                     "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                                     "--window-size=1400,900", "--lang=en-GB", f"--user-data-dir={self.profile}",
                                     f"http://127.0.0.1:{self.port}/{hash_}"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    env={**os.environ, "TEMP": tmp, "TMP": tmp})
            try:
                finished = self.got.wait(RUN_LIMIT)
            finally:
                edge.terminate()
                try:
                    edge.wait(15)
                except subprocess.TimeoutExpired:
                    edge.kill()
            got.update(self.results if finished else {"errors": [f"the walk didn't finish within {RUN_LIMIT} s"]})
            got["blocked"] = list(self.blocked)

    result = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(Walk())
    for _test, trace in result.errors + result.failures:
        got.setdefault("errors", []).append(trace.strip().splitlines()[-1])
    return got


# ---------------------------------------------------------------- the report

def why(f):
    title, text = KINDS.get(f["kind"], (f["kind"], ""))
    return title, text.format(detail=f.get("detail") or "")


def counts(findings):
    by_kind, by_place = {}, {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        by_place[f["place"]] = by_place.get(f["place"], 0) + 1
    return by_kind, by_place


def report(got):
    """The plain list: a summary, counts per kind and per place, then each place's findings."""
    findings, visited = got.get("findings", []), got.get("visited", [])
    by_kind, by_place = counts(findings)
    places = [p for p in dict.fromkeys(visited) if p in by_place]          # in the order the walk went
    places += [p for p in dict.fromkeys(f["place"] for f in findings) if p not in places]
    lines = [f"Accessibility check: {len(findings)} finding{'s' * (len(findings) != 1)} in {len(places)} of the "
             f"{len(dict.fromkeys(visited))} places looked at."]
    skipped = got.get("stats", {}).get("contrast_skipped", 0)
    if skipped:
        lines.append(f"Contrast not checked for {skipped} pieces of text over a picture or gradient.")
    if findings:
        lines += ["", "By kind"]
        for k in sorted(by_kind, key=lambda k: (ORDER.index(k) if k in ORDER else 99)):
            lines.append(f"  {KINDS.get(k, (k,))[0]:<24}{by_kind[k]:>5}")
        lines += ["", "By place"]
        for p in places:
            lines.append(f"  {p:<52}{by_place[p]:>5}")
    for p in places:
        lines += ["", f"{p} ({by_place[p]})"]
        here = sorted((f for f in findings if f["place"] == p), key=lambda f: (ORDER.index(f["kind"]) if f["kind"] in ORDER else 99, f["where"]))
        for f in here:
            title, text = why(f)
            shown = f' "{f["text"]}"' if f.get("text") else ""
            lines.append(f"  - {title}: {f['where']}{shown}. {text}")
    for n in got.get("notes", []):
        lines.append(f"Note: {n}.")
    for e in got.get("errors", []):
        lines.append(f"Problem while checking: {e}")
    if got.get("blocked"):
        lines.append("The page asked for something the test tracker doesn't allow: " + ", ".join(got["blocked"]))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report accessibility problems on the tracker's pages (changes nothing).")
    ap.add_argument("--studio", action="store_true", help="switch Studio on and go through its pages too")
    ap.add_argument("--json", metavar="FILE", help="also save the findings as JSON")
    args = ap.parse_args(argv)
    start = time.monotonic()
    try:
        got = walk(args.studio)
    except Exception as e:      # a report, not a gate: say what went wrong and still exit 0
        got = {"errors": [f"couldn't run the check: {e}"]}
    got["seconds"] = round(time.monotonic() - start, 1)
    text = report(got)
    sys.stdout.buffer.write((text + "\n").encode(sys.stdout.encoding or "utf-8", "backslashreplace"))
    if args.json:
        by_kind, by_place = counts(got.get("findings", []))
        out = {"findings": [dict(f, title=why(f)[0], why=why(f)[1]) for f in got.get("findings", [])],
               "by_kind": by_kind, "by_place": by_place, "visited": got.get("visited", []),
               "contrast_skipped": got.get("stats", {}).get("contrast_skipped", 0), "notes": got.get("notes", []),
               "errors": got.get("errors", []), "studio": args.studio, "seconds": got["seconds"]}
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
