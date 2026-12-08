// (Studio 0.67, B13) Run in the scratch Studio page (?studio=1, after GET /api/face3d/status) with
// window.__ids = {render name: picture id} from upload.py: MediaPipe's face points on every head render, and the plain
// Sim head's own map per sex (the face points on a 512 px drawing, each matched to the nearest seen vertex within
// 6 px). Saved as bench/heads-read.json for analyse.py. Progress in window.__b13.
// It makes its own face model rather than using the page's shared one: after many calls in one page the shared one
// (findFaces, headMap) returned the same stale face for every picture (found here, 8 Dec).
window.__b13 = {n: 0, err: null, done: false, dup: 0};
(async () => {
  try {
    const lm = await StudioScene.faceModel();
    const maps = {};
    for (const sx of ["m", "f"]) {
      const spec = {name: "", sex: sx, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown"};
      const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent("1~N002")}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
      const h = await StudioScene.drawHead(got.face, 512, {});
      const L = lm.detect(h.cv).faceLandmarks[0];
      const vert = [];
      for (let k = 0; k < 468; k++) {
        const px = L[k].x * 512, py = L[k].y * 512;
        let best = -1, bd = 36;
        for (let v = 0; v < h.n; v++) {
          if (!h.seen[v]) continue;
          const d = (h.sx[v] - px) ** 2 + (h.sy[v] - py) ** 2;
          if (d < bd) { bd = d; best = v; }
        }
        vert.push(best);
      }
      maps[sx] = {L: L.map(p => [p.x * 512, p.y * 512, p.z * 512]), vert, S: h.S, flip: h.flip};
    }
    const reads = {}, seen = new Set();
    const save = () => fetch("/api/studio/bench", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({name: "heads-read", data: JSON.stringify({ids: window.__ids, maps, reads})})});
    for (const [name, id] of Object.entries(window.__ids)) {
      const img = new Image();
      img.src = "/api/studio/picture?id=" + id;
      await img.decode();
      const cv = document.createElement("canvas");
      cv.width = img.naturalWidth; cv.height = img.naturalHeight;
      cv.getContext("2d").drawImage(img, 0, 0);
      const L = lm.detect(cv).faceLandmarks?.[0];
      reads[name] = L ? L.map(p => [+(p.x).toFixed(6), +(p.y).toFixed(6), +(p.z).toFixed(6)]) : null;
      const key = L ? L[1].x.toFixed(5) + L[1].y.toFixed(5) : "none";   // (a repeat means a stale reading)
      if (seen.has(key)) window.__b13.dup++;
      seen.add(key);
      window.__b13.n++;
      if (window.__b13.n % 48 === 0) await save();
    }
    await save();
    window.__b13.done = true;
  } catch (e) { window.__b13.err = String(e && e.stack || e); }
})();
"started";
