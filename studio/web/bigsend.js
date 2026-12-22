/* Sims 2 Tracker Studio (audit of 8.47, item 6): a request too big to send whole (a floor plan photo, a room scan, a recolour with
   several photos in it), sent in pieces. api() in page/basics.js hands it here; server_parts/big_requests.py puts it together and
   answers as if it had come whole, or says it's too big. */
"use strict";
window.StudioBigSend = (() => {
  const PIECE = 2_000_000;   // (a request is read up to 4 MB: studio_server.py's MAX_BODY)
  async function send(path, text) {
    text = text.replace(/[\u0080-\uffff]/g, c => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));   // (counted the same on both sides)
    const id = [...crypto.getRandomValues(new Uint8Array(8))].map(b => b.toString(16).padStart(2, "0")).join("");
    let got = null;
    for (let at = 0; at < text.length;) {
      const end = Math.min(text.length, at + PIECE);
      got = await api("/api/studio/pieces", {id, path, at, total: text.length, text: text.slice(at, end)});
      at = end;
    }
    return got;
  }
  return {send};
})();
