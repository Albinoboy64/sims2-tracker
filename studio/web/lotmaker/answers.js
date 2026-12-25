  // ---------------------------------------------------------------- what the Lot maker says back (8.61)
  // A part of lotmaker.js. Check's answer, or why something couldn't be done, at the top of the right column (plan 269: it was at the
  // foot of it, out of sight), and what's wrong with a name as it's typed (plan 274).
  function answerBox(ready) {
    const c = L.check;
    if (!c && !L.err) return "";
    return `<div id="lmAnswer">` + (c ? (c.ok ? `<p class="hint" role="status" id="lmChecked"${c.next ? ` title="It would go in as ${esc(c.next)}"` : ""}>Checked: ${c.resources} parts, ${Math.max(1, Math.round(c.size / 1024))} KB.${ready ? walkLeft() ? ` It can go in the lot bin, but ${esc(walkText().replace(/^./, x => x.toLowerCase()))}` : " Ready for the lot bin." : ""}</p>`
      : errP("Not ready: " + (c.problems[0] || "it didn't pass"))) : "") + (L.err ? errP(L.err) : "") + `</div>`;
  }
  const seeAnswer = () => $l("#lmAnswer")?.scrollIntoView({block: "nearest"});
  const seeGuide = () => $l("#lmGuideSaid")?.scrollIntoView({block: "nearest"});
  // (plan 272) what Walk check still says, for the question before the lot goes in; "" when there's nothing left to do
  function walkLeft() {
    const t = walkText();
    return !anyBuilt() || t === "Sims can reach everything" ? "" : `<p>Walk check: ${esc(t.replace(/[.]?$/, "."))}</p>`;
  }
  // (as the server has it, lots.check_words: what the game's own lots use)
  const listed = cs => [...new Set(cs)].slice(0, 5).map(c => `“${c}”`).join(", ");
  function nameSay(name) {
    const v = name.trim(), odd = [...v].filter(c => !/[A-Za-z0-9 ',.&()!?-]/.test(c));
    return odd.length ? `The game's lot bin can't show ${listed(odd)}. Use plain letters, numbers and simple punctuation.`
      : v && !/^[A-Za-z0-9]/.test(v) ? "Start the name with a letter or a number." : "";
  }
  function descSay(desc) {
    const odd = [...desc].filter(c => !/[ -~\n]/.test(c));
    return odd.length ? `The game's lot bin can't show ${listed(odd)}. Use plain letters, numbers and punctuation.` : "";
  }
  const wordsBox = (id, t) => `<p class="hint sc-err" role="status" id="${id}"${t ? "" : " hidden"}>${esc(t)}</p>`;
  function wordsSay(id, t) { const p = $l("#" + id); if (p) { p.textContent = t; p.hidden = !t; } }
