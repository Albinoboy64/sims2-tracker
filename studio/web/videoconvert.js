/* Sims 2 Tracker Studio (8.47): a video this window can't read, made into one it can by Windows' own converter (server_parts/convert.py).
   StudioConvert.offer(file, why) asks first, shows how far it's got with a Stop button, and answers a new MP4 file, or null when the player
   says no, stops it or it can't be done (that much is said here). The video never leaves the PC. */
"use strict";
(() => {
  if (window.StudioConvert) return;
  const PIECE = 2.5e6, b64 = u8 => { let s = ""; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000)); return btoa(s); };
  const could = f => /\.(mp4|mov|m4v|avi|wmv|mkv|3gp|mpg|mpeg|ts|m2ts|webm)$/i.test(f?.name || "");
  async function offer(file, why) {
    if (!could(file)) return null;
    if (!await window.ask({title: "Convert the video?", ok: "Convert it", html: `<p>${esc(why)} Windows can make a copy it can read. Your own file isn't changed, and it stays on this PC.</p>`})) return null;
    const post = b => api("/api/studio/convert", b), box = document.createElement("div");
    let off = false, id = "";
    box.className = "studio-convert"; box.setAttribute("role", "status");
    const say = (pct, text) => { box.innerHTML = progHtml(pct, text) + `<button type="button" class="btn small">Stop</button>`; box.querySelector("button").onclick = () => { off = true; }; };
    document.body.appendChild(box);
    try {
      say(0, "Reading the video");
      const got = await post({op: "start", name: file.name, size: file.size, data: b64(new Uint8Array(await file.slice(0, PIECE).arrayBuffer()))});
      if (got.error) { toast(got.error, true); return null; }
      id = got.id;
      for (let at = got.at; at < file.size && !off;) {
        at = (await post({op: "add", id, at, data: b64(new Uint8Array(await file.slice(at, at + PIECE).arrayBuffer()))})).at;
        say(20 * at / file.size, "Reading the video");
      }
      if (!off) await post({op: "go", id});
      while (!off) {
        const s = await api(`/api/studio/convert?id=${id}`);
        if (s.state === "failed" || s.state === "gone") throw new Error(s.why);
        if (s.state === "done") break;
        say(20 + 0.75 * s.pct, "Converting the video");
        await new Promise(r => setTimeout(r, 400));
      }
      if (off) return null;
      say(97, "Fetching the new video");
      const r = await fetch(`/api/studio/convert/file?id=${id}`);
      if (!r.ok) throw new Error("the new video couldn't be read");
      return new File([await r.blob()], file.name.replace(/\.[^.]*$/, "") + ".mp4", {type: "video/mp4"});
    } catch (e) {
      toast(`Couldn't convert the video: ${(errWhy(e) || e.message || "the tracker didn't answer").replace(/\.$/, "")}.`, true);
      return null;
    } finally {
      box.remove();
      if (id) post({op: "stop", id}).catch(() => {});
    }
  }
  window.StudioConvert = {offer, could};
})();
