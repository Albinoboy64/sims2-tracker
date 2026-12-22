  // ---------------------------------------------------------------- (8.45) cutting to the beat
  // A part of videoedit.js. A piece of music's beats, found by the music video maker's own beat finder (musicvideo.js), are marked on its
  // bar while the editor is open; clips and titles snap to them, and one button puts every cut under the music on its nearest beat.
  const beatsOn = () => (V.beats ||= new Map());   // (what a sound plays -> {bpm, beats: [seconds into it]}, or null when it has none)
  const beatTimes = s => { const b = beatsOn().get(s.src); return b ? b.beats.filter(m => m >= s.in - 1e-6 && m <= s.in + s.dur + 1e-6).map(m => r3(s.at + m - s.in)) : []; };
  const allBeats = () => [...new Set(P().sounds.filter(s => s.row === "music").flatMap(beatTimes))].sort((a, b) => a - b);
  function beatField(s) {
    if (s.row !== "music") return "";
    const b = beatsOn().get(s.src), n = beatTimes(s).length;
    if (b === undefined) return `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="beatfind" title="Marks the beats, for cuts to land on"${V.beating ? " disabled" : ""}>${V.beating ? "Finding the beat…" : "Find the beat"}</button></div>`;
    if (!b) return `<p class="hint">No steady beat found in this one.</p>`;
    return `<p class="hint">${Math.round(b.bpm)} beats a minute. What you drag snaps to the marks.</p><div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="beatcut" title="Each cut goes to its nearest beat"${n ? "" : " disabled"}>Put the cuts on the beat</button></div>`;
  }
  async function beatFind() {
    const s = selItem();
    if (V.sel?.k !== "sound" || !s || V.beating) return;
    V.beating = true; panel();
    let got = null, why = "";
    try {
      if (!window.StudioMusicVideo?.beatsOf) await new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/musicvideo.js", onload: ok, onerror: () => no(new Error("its files didn't load"))})));
      got = await StudioMusicVideo.beatsOf(soundSrcUrl(s.src));
    } catch (e) { why = String(e?.message || e).replace(/\.$/, ""); }
    V.beating = false;
    if (why) toast(`Couldn't find the beat: ${why}. Try again.`, true); else beatsOn().set(s.src, got?.beats?.length ? got : null);
    if (V.open) { drawTl(); panel(); }
  }
  // each cut under the music moved to the beat nearest it, by the clip before it lasting a little longer or less; one whose clip
  // can't (too short, or no more of its video) stays where it is
  function beatCut() {
    const beats = allBeats();
    if (!beats.length) return;
    let moved = 0, stuck = 0;
    change(p => {
      const cuts = layout(p).clips.map(x => x.start + x.inO / 2);   // (where each was: moving one doesn't push the next off its own beat)
      for (let i = 0; i < p.clips.length - 1; i++) {
        const L = layout(p), x = L.clips[i], c = x.c, next = L.clips[i + 1], cut = next.start + next.inO / 2;   // (a cross-fade: its middle)
        if (cut < beats[0] - 0.5 || cut > beats.at(-1) + 0.5) continue;
        const was0 = cuts[i + 1], to = beats.reduce((a, b) => Math.abs(b - was0) < Math.abs(a - was0) ? b : a), by = to - cut;
        if (Math.abs(by) < 0.02) continue;
        const was = [c.in, c.out], len = x.len + by;
        if (moving(c)) c.out = r3(c.in + len * rateOf(c)); else { c.in = 0; c.out = r3(len); }
        if (len < 0.5 || c.out > c.len + 1e-6) { [c.in, c.out] = was; stuck++; } else moved++;
      }
    });
    toast(moved ? `${moved} ${moved === 1 ? "cut" : "cuts"} put on the beat${stuck ? `; ${stuck} left, with no more of the clip to show` : ""}.` : stuck ? "Those clips have no more video to reach a beat." : "The cuts are on the beat already.");
  }
  const beatMarks = s => beatTimes(s).map(t => `<i class="ve-beat" style="left:${((t - s.at) * V.pps).toFixed(1)}px"></i>`).join("");
