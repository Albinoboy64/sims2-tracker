/* Sims 2 Tracker Studio: Scene's benchmark (step 4; the quality bar's "benchmark page"). Not part of the page:
   loaded by hand on a scratch tracker, never on the owner's own copy, as it replaces the scene being worked on:
     await import("/studio/bench.js"); await StudioBench.run();
   For each group size it opens a scene with that many drawable Sims (households first, then townies; copies again
   if there aren't enough), waits for them all, then draws a fixed number of frames as fast as it can, each one
   waited for on the graphics card (one pixel read back: gl.finish alone doesn't wait in Chrome), turning a little
   each frame. It reports the load time (Sims the page has already fetched come from its cache) and the average,
   95th-percentile and worst frame times.
   The numbers go in the README's technical notes; Scene's group cap is set from them. */
"use strict";
window.StudioBench = (() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const drawable = () => {
    const ok = s => !s.dead && !s.gone && !s.species && ["Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"].includes(s.age);
    return [...data.sims.filter(s => ok(s) && s.playable), ...data.sims.filter(s => ok(s) && !s.playable)].map(s => s.guid);
  };
  async function scene(n) {
    const pool = drawable();
    if (!pool.length) throw new Error("no Sims to draw");
    const guids = [...new Set(pool)].slice(0, n);
    const t0 = performance.now();
    await Studio.scene({guids});   // (loads Scene the first time)
    const S = window.StudioScene.state;
    while (S.actors.length < guids.length || S.actors.some(a => a.busy)) {
      if (performance.now() - t0 > 600000) throw new Error("the Sims took over ten minutes to load");
      await sleep(200);
    }
    await sleep(500);   // (the last textures)
    return {loaded: S.actors.filter(a => a.sk).length, failed: S.actors.filter(a => a.err).length, ms: Math.round(performance.now() - t0)};
  }
  function frames(count) {
    const S = StudioScene.state, v = S.view, gl = v?.gl;
    if (!gl) throw new Error("Scene has no 3D view");
    const times = [], px = new Uint8Array(4);
    for (let i = 0; i < count; i++) {
      const t = performance.now();
      v.draw(v.yaw + 0.02, v.tilt, v.zoom, v.lift, v.pan);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
      times.push(performance.now() - t);
    }
    times.sort((a, b) => a - b);
    const avg = times.reduce((a, b) => a + b, 0) / times.length;
    return {avg: +avg.toFixed(2), p95: +times[Math.floor(times.length * 0.95)].toFixed(2), worst: +times.at(-1).toFixed(2), fps: Math.round(1000 / avg)};
  }
  async function run(sizes = [1, 8, 16, 24, 32], count = 60) {
    const out = [];
    for (const n of sizes) {
      const load = await scene(n);
      const S = StudioScene.state;
      const row = {sims: n, drawn: load.loaded, failed: load.failed, load_ms: load.ms, gpu: S.view.gpuSkin, ...frames(count),
                   size: `${S.view.gl.drawingBufferWidth}x${S.view.gl.drawingBufferHeight}`};
      out.push(row);
      console.log("Studio benchmark", JSON.stringify(row));
    }
    return out;
  }
  return {run, scene, frames};
})();
