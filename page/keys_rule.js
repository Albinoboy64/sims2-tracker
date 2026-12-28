/* ================= Esc in a box (8.37, item 51) ================= */
/* One rule everywhere, the tracker and Studio alike: Esc in a box puts back the text it had when you went into it and
   leaves the box. Nothing else hears that Esc, so it never closes the panel or window round the box (a second Esc
   does, where Esc closes it at all). In a search box with something in it, Esc empties the box and stays there (245);
   the search at the top closes its list first (1551: left to the browser, the table stayed searched with the box empty). A question or the finder (a dialog) closes
   as usual. Enter saves, as each box already does. */
const ESC_BOX = "input:not([type]), input[type=text], input[type=number], input[type=url], input[type=email], textarea";
const escBox = t => !!t?.matches?.(ESC_BOX) && !t.closest("dialog") && !t.readOnly && !t.disabled;
document.addEventListener("focusin", e => { if (escBox(e.target)) e.target.dataset.escWas = e.target.value; }, true);
window.addEventListener("keydown", e => {
  const t = e.target;
  if (e.key === "Escape" && !e.isComposing && t?.matches?.("input[type=search]") && (t.id !== "q" || $("#qList").hidden) && t.value && !t.closest("dialog")) {
    e.preventDefault(); e.stopImmediatePropagation();
    t.value = "";
    t.dispatchEvent(new Event("input", {bubbles: true}));
    if (t.id === "q") searchNow();
    return;
  }
  if (e.key !== "Escape" || e.isComposing || !escBox(t)) return;
  e.preventDefault(); e.stopImmediatePropagation();
  const was = t.dataset.escWas;
  if (was != null && t.value !== was) {
    t.value = was;
    t.dispatchEvent(new Event("input", {bubbles: true}));   // (a box that changes things as you type puts them back too)
  }
  delete t.dataset.escWas;
  const home = t.closest("#studioScene") ? document.querySelector("#scCv") : t.closest("#studioLots, #studioMaker, #studioVideos");
  t.blur();
  t.closest("#dBody [data-note]")?.querySelector('[data-note-act="cancel"]')?.click();   // (plan 221) a note's edit is left too, as Cancel does
  home?.focus?.({preventScroll: true});   // (a Studio window keeps the keyboard, so its keys still work)
}, true);
