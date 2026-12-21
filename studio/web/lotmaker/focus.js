  // ---------------------------------------------------------------- the lot chosen in the tracker (8.38)
  // Opened from the side bar with a house chosen on the Map, or a household's page open: its check and its history
  // are at the top. The Map's own two buttons go straight there (open's check and history).
  function focusCard() {
    if (!L.focus || L.health) return "";
    return `<section class="lm-chosen" id="lmChosen"><h3 class="mk-h">${esc(L.focus.name || "The chosen lot")}</h3>`
      + `<div class="lm-go"><button type="button" class="btn small" id="lmFocusCheck" title="Missing content, rooms out of reach, crashes">Check this lot</button>`
      + `<button type="button" class="btn small" id="lmFocusHist" title="Things added and taken away across your backups, in 3D">Lot history</button></div></section>`;
  }
  async function focusGo(history) {
    await healthCheck();
    const row = history && L.health?.lots?.find(r => r.id === L.focus?.id);
    if (row) { await historyOpen(row.id); $l("#lmHist")?.scrollIntoView({block: "start"}); }
  }
