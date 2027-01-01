  // ---------- a photo's skin tone, asked about when it's hard to tell (9.13) ----------
  // The tone is the whole face's (wholeGuess). The colour of the pixels alone is two or more tones out on 17 of 100 labelled photos and the
  // whole face on 3, so the pixels never overrule it; where they read the skin two or more tones LIGHTER, the player is shown the Sim in
  // both and may click the closer. Measured on the 1,983 labelled FairFace photos, each with a rule fitted without it: that asks about 1
  // photo in 28, and the pixels' tone is the closer one in 1 of 5 of those. Two or more tones darker isn't asked about: it would be another
  // 1 photo in 8 (dim ones), and the pixels are the closer in only 1 of 14 of them. A tone chosen by hand is never asked about.
  const toneOther = (whole, pixels) => whole && pixels && whole - pixels >= 2 ? pixels : 0;
  // called once a photo has been read: col is photoColours' answer
  function toneAskFor(ph, col) {
    ph.toneAsk = col.other && !ph.chose?.has("tone") && ph.spec.tone === col.tone && !ph.spec.skin ? {tone: col.other} : null;
    return !!ph.toneAsk;
  }
  const toneAskHtml = (ph, sp) => !ph.toneAsk ? "" : `<div class="sc-toneask" id="scPhToneAsk" role="group" aria-label="Which skin is closer to the photo?"><p>Which skin is closer to the photo?</p><div>`
    + [sp.tone, ph.toneAsk.tone].map((t, k) => { const nm = TONES.find(q => q[0] === t)?.[1] || ""; return `<button type="button" class="sc-pick" data-ph-tone="${t}"><canvas width="240" height="240" aria-hidden="true"></canvas><b>${nm}</b>${k ? "" : "<small>As now</small>"}</button>`; }).join("")
    + `</div><p class="hint">The light in this photo makes it hard to tell. ${esc(TONES.find(q => q[0] === sp.tone)?.[1] || "")} stays unless you choose.</p></div>`;
  // their Sim's face in each, drawn once for what they look like now
  async function paintToneAsk(set, ph) {
    const ask = ph.toneAsk, sp = ph.spec, host = set.querySelector("#scPhToneAsk");
    if (!ask || !host) return;
    const key = JSON.stringify([ph.age, {...sp, name: "", tone: 0}]);
    if (ask.key !== key) { ask.key = key; ask.pics = {}; }
    try {
      const map = await headMap(sp.sex, ph.age || "Adult").catch(() => null) || {opts: {}};
      for (const b of host.querySelectorAll("[data-ph-tone]")) {
        const t = +b.dataset.phTone;
        const pic = ask.pics[t] ||= api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${ph.age || "Adult"}&spec=${encodeURIComponent(JSON.stringify({...sp, tone: t}))}`)
          .then(async got => { if (got?.error || !got?.face) throw new Error(got?.error || "the tracker didn't send it"); return (await drawHead(got.face, 240, {...map.opts, hair: true, asSeen: true})).cv; });
        const cv = await pic;
        if (b.isConnected) b.querySelector("canvas").getContext("2d").drawImage(cv, 0, 0, 240, 240);
      }
    } catch (e) { ask.pics = {}; console.warn("the two skin tones:", e); }   // (the buttons still say which is which)
  }
  // the one they click: theirs from then on, as if chosen in the menu
  function toneAskClick(e, ph) {
    const b = e.target.closest("[data-ph-tone]");
    if (!b || !ph.toneAsk) return "";
    ph.spec.tone = +b.dataset.phTone; delete ph.spec.skin; ph.toneAsk = null;
    return TONES.find(q => q[0] === ph.spec.tone)?.[1] || "";
  }
