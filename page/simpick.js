/* ================= finding a Sim in a long list (plan 256) ================= */
/* A box to type in above a list of Sims to choose from: while there's something in it, the list is open and shows only the
   Sims with every word in their name, age or household. Enter chooses the one marked (the arrow keys move it), a click
   chooses any, and Esc empties the box. Short lists are left as they are. */
const SIM_FIND_FROM = 25;
function simFinder(sel, label = "Find a Sim") {
  if (!sel) return;
  const few = sel.disabled || sel.options.length < SIM_FIND_FROM, was = sel.previousElementSibling;
  if (was?.classList.contains("sim-find")) { was.value = ""; was.hidden = few; sel.size = 0; return was.renew(); }   // (a list that stays on the page, filled again)
  if (few) return;
  let all = null, chosen = "";   // (the whole list, and who was chosen, while only the matches show)
  const box = document.createElement("input");
  box.renew = () => { all = null; };
  box.type = "search"; box.className = "sim-find"; box.placeholder = label; box.autocomplete = "off"; box.spellcheck = false;
  box.setAttribute("aria-label", label);
  const named = sel.closest("label")?.firstChild?.textContent.trim();
  if (named && !sel.hasAttribute("aria-label")) sel.setAttribute("aria-label", named);   // (the label's own control is now the box)
  let tall = 0;
  const fold = () => { sel.size = 0; sel.style.marginBottom = sel.style.width = ""; sel.classList.remove("sim-find-open"); tall = 0; };
  const back = () => { if (!all) return; fold(); sel.replaceChildren(...all); sel.value = chosen; all = null; };
  const show = () => {
    const words = searchWords(box.value);
    if (!words.length) return back();
    if (!all) { all = [...sel.children]; chosen = sel.value; sel.style.width = `${sel.offsetWidth}px`; }   // (624) as wide as it was, or what's beside it moves
    const out = [];
    let n = 0;
    for (const g of all) {
      if (g.tagName !== "OPTGROUP") continue;   // ("Nobody" and "Choose a Sim" aren't Sims)
      // (525, 624) the household's name is searched, not the word itself, nor headings such as "In your households"
      const home = / household$/i.test(g.label) ? foldText(g.label.replace(/ household$/i, "")) : "", hits = [...g.children].filter(o => hitsAll(foldText(o.textContent) + " " + home, words));
      if (!hits.length) continue;
      const g2 = g.cloneNode(false);
      g2.append(...hits.map(o => { const c = o.cloneNode(true); c.removeAttribute("selected"); return c; }));
      out.push(g2); n += hits.length + 1;
    }
    if (!n) { const o = document.createElement("option"); o.disabled = true; o.textContent = "No Sim here matches"; out.push(o); }
    sel.replaceChildren(...out);
    const h0 = tall || (tall = sel.offsetHeight);
    sel.size = Math.max(2, Math.min(9, n));
    sel.style.marginBottom = `${h0 - sel.offsetHeight}px`;   // (525) open over what's below, which stays where it is
    sel.classList.add("sim-find-open");
    const first = [...sel.options].findIndex(o => !o.disabled);
    sel.selectedIndex = first;
  };
  box.addEventListener("input", show);
  box.addEventListener("keydown", e => {
    if (e.key === "Escape" && box.value) { e.preventDefault(); e.stopPropagation(); box.value = ""; back(); return; }
    if (!box.value.trim()) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      sel.selectedIndex = Math.max(0, Math.min(sel.options.length - 1, sel.selectedIndex + (e.key === "ArrowDown" ? 1 : -1)));
    } else if (e.key === "Enter" && sel.value) { e.preventDefault(); choose(); }
  });
  // (the box marks the first match, so a click on that very one changes nothing for the browser to tell of)
  const choose = () => { const v = sel.value; box.value = ""; fold(); sel.replaceChildren(...all); all = null; sel.value = v; sel.focus({preventScroll: true}); sel.dispatchEvent(new Event("change", {bubbles: true}));
    // (525) what was chosen draws the panel again: the keyboard goes to the new list, not to the top of the page
    setTimeout(() => { if (sel.id && (!document.activeElement || document.activeElement === document.body)) document.getElementById(sel.id)?.focus({preventScroll: true}); }, 400); };
  sel.addEventListener("click", e => { if (sel.size > 1 && e.target.tagName === "OPTION" && !e.target.disabled) { sel.value = e.target.value; choose(); } });
  sel.addEventListener("change", e => { if (sel.size > 1) e.stopImmediatePropagation(); }, true);   // (while it's a list of matches, only choose() chooses)
  sel.addEventListener("keydown", e => { if (sel.size > 1 && e.key === "Enter" && sel.value) { e.preventDefault(); choose(); } });
  sel.before(box);
}
