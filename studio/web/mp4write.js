/* Sims 2 Tracker Studio: writing MP4 files in the page (1.07), shared by the music video maker (musicvideo.js) and
   the video editor (videoedit.js). Moved here from musicvideo.js unchanged: the ISO base media file boxes
   (ISO/IEC 14496-12), the AAC sound description, and the index (moov) written at the end.

   The file is always laid out the same way: ftyp, then one mdat holding the sound's samples (all of them, first)
   and then the pictures' samples in order, then moov. The tracker only appends the bytes it's sent, so a long write
   can stop and carry on. */
(() => {
  "use strict";
  // ISO base media file boxes (ISO/IEC 14496-12), written here: the tracker only appends the bytes it's sent
  const enc = new TextEncoder();
  const cat = list => { const n = list.reduce((s, x) => s + x.length, 0), o = new Uint8Array(n); let p = 0; for (const x of list) { o.set(x, p); p += x.length; } return o; };
  const u8 = (...x) => Uint8Array.from(x);
  const u16 = n => u8(n >>> 8 & 255, n & 255);
  const u32 = n => u8(n >>> 24 & 255, n >>> 16 & 255, n >>> 8 & 255, n & 255);
  const u64 = n => cat([u32(Math.floor(n / 2 ** 32)), u32(n >>> 0)]);
  const box = (type, ...parts) => { const b = cat(parts.flat()); return cat([u32(8 + b.length), enc.encode(type), b]); };
  const full = (type, ver, flags, ...parts) => box(type, u8(ver, flags >>> 16 & 255, flags >>> 8 & 255, flags & 255), ...parts);
  const MATRIX = cat([0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000].map(u32));
  const zeros = n => new Uint8Array(n);
  function trak(id, kind, dur, mvTs, ts, mediaDur, w, h, stsd, tab, elst) {
    const vid = kind === "vide";
    return box("trak",
      full("tkhd", 0, 3, u32(0), u32(0), u32(id), u32(0), u32(dur), zeros(8), u16(0), u16(0), u16(vid ? 0 : 0x100), u16(0), MATRIX, u32(vid ? w * 65536 : 0), u32(vid ? h * 65536 : 0)),
      elst ? box("edts", full("elst", 0, 0, u32(elst.length), elst.map(x => cat([u32(x.dur), u32(x.media), u32(0x10000)])))) : [],
      box("mdia",
        full("mdhd", 0, 0, u32(0), u32(0), u32(ts), u32(mediaDur), u16(0x55c4), u16(0)),
        full("hdlr", 0, 0, u32(0), enc.encode(kind), zeros(12), enc.encode(vid ? "Video\0" : "Sound\0")),
        box("minf",
          vid ? full("vmhd", 0, 1, zeros(8)) : full("smhd", 0, 0, zeros(4)),
          box("dinf", full("dref", 0, 0, u32(1), full("url ", 0, 1))),
          box("stbl", stsd,
            full("stts", 0, 0, u32(tab.stts.length), tab.stts.map(([c, d]) => cat([u32(c), u32(d)]))),
            tab.stss ? full("stss", 0, 0, u32(tab.stss.length), tab.stss.map(u32)) : [],
            full("stsc", 0, 0, u32(1), u32(1), u32(1), u32(1)),
            full("stsz", 0, 0, u32(0), u32(tab.sizes.length), tab.sizes.map(u32)),
            full("co64", 0, 0, u32(tab.offsets.length), tab.offsets.map(u64))))));
  }
  const runs = durs => { const out = []; for (const d of durs) { if (out.length && out.at(-1)[1] === d) out.at(-1)[0]++; else out.push([1, d]); } return out; };

  // a sound (an AudioBuffer of any rate, here at 48 kHz) encoded as AAC, two channels, 192 kbit/s, with its MPEG-4
  // audio sample description: {ts, sizes, durs, data, stsd, elst: null, copied: false}, or null where the browser
  // can't encode AAC
  async function aacFrom(pcm) {
    const cfg = {codec: "mp4a.40.2", sampleRate: 48000, numberOfChannels: 2, bitrate: 192000};
    if (typeof AudioEncoder === "undefined" || !(await AudioEncoder.isConfigSupported(cfg).catch(() => ({}))).supported) return null;
    const chunks = [];
    let desc = null, bad = null;
    const ae = new AudioEncoder({output: (c, md) => { const d = new Uint8Array(c.byteLength); c.copyTo(d); chunks.push(d); if (md?.decoderConfig?.description) desc = new Uint8Array(md.decoderConfig.description); }, error: e => { bad = e; }});
    try {
      ae.configure(cfg);
      const L = pcm.getChannelData(0), R = pcm.numberOfChannels > 1 ? pcm.getChannelData(1) : L, STEP = 4800;
      for (let i = 0; i < L.length; i += STEP) {
        const n = Math.min(STEP, L.length - i), planar = new Float32Array(2 * n);
        planar.set(L.subarray(i, i + n), 0); planar.set(R.subarray(i, i + n), n);
        const ad = new AudioData({format: "f32-planar", sampleRate: 48000, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(i * 1e6 / 48000), data: planar});
        try { ae.encode(ad); } finally { ad.close(); }
      }
      await ae.flush();
    } finally { try { ae.close(); } catch {} }
    if (bad || !desc || !chunks.length) return null;
    // an MPEG-4 audio sample description: mp4a, then its esds (ES, decoder config, the AAC's own config, SL)
    const dl = n => u8(0x80, 0x80, 0x80, n);
    const dsi = cat([u8(5), dl(desc.length), desc]), dcd = cat([u8(4), dl(13 + dsi.length), u8(0x40, 0x15, 0, 0, 0), u32(192000), u32(192000), dsi]);
    const es = cat([u8(3), dl(3 + dcd.length + 6), u16(1), u8(0), dcd, u8(6), dl(1), u8(2)]);
    const mp4a = box("mp4a", zeros(6), u16(1), zeros(8), u16(2), u16(16), u16(0), u16(0), u32(48000 * 65536), full("esds", 0, 0, es));
    return {ts: 48000, sizes: chunks.map(c => c.length), durs: chunks.map(() => 1024), data: cat(chunks), stsd: full("stsd", 0, 0, u32(1), mp4a), elst: null, copied: false};
  }

  // the index at the end: the pictures (H.264 at fps frames a second, each sample's size, the key frames, the first
  // picture's offset video0 and the encoder's avcC) and the sound (its state as kept while writing: {ts, sizes,
  // durs as runs, stsd, elst}), right after the mdat's 16-byte header at mdatAt. Answers {moov, mdatEnd}.
  function moovFor({W, H, fps, durMs, sizes, keys, video0, avcC, sound, mdatAt}) {
    const vidOffsets = [];
    let o = video0;
    for (const z of sizes) { vidOffsets.push(o); o += z; }
    const mdatEnd = o, mvDur = durMs, snd2 = sound;
    const avcBox = box("avcC", avcC);
    const avc1 = box("avc1", zeros(6), u16(1), zeros(16), u16(W), u16(H), u32(0x480000), u32(0x480000), u32(0), u16(1), zeros(32), u16(0x18), u16(0xffff), avcBox);
    const traks = [trak(1, "vide", mvDur, 1000, fps * 1000, sizes.length * 1000, W, H, full("stsd", 0, 0, u32(1), avc1),
                        {stts: [[sizes.length, 1000]], stss: keys, sizes, offsets: vidOffsets}, null)];
    if (snd2) {
      const aOff = []; let ao = mdatAt + 16;
      for (const z of snd2.sizes) { aOff.push(ao); ao += z; }
      const aDur = snd2.durs.reduce((s2, [c2, d]) => s2 + c2 * d, 0);
      traks.push(trak(2, "soun", snd2.elst ? snd2.elst.reduce((t, x) => t + x.dur, 0) : Math.round(aDur * 1000 / snd2.ts), 1000, snd2.ts, aDur, 0, 0, Uint8Array.from(snd2.stsd), {stts: snd2.durs, sizes: snd2.sizes, offsets: aOff}, snd2.elst));
    }
    const mvhd = full("mvhd", 0, 0, u32(0), u32(0), u32(1000), u32(mvDur), u32(0x10000), u16(0x100), zeros(10), MATRIX, zeros(24), u32(snd2 ? 3 : 2));
    return {moov: box("moov", mvhd, ...traks), mdatEnd};
  }
  // the file's start: ftyp, then the mdat's header with a 64-bit length put in at the end (patched at mdatAt + 8)
  const ftyp = () => box("ftyp", enc.encode("isom"), u32(0x200), enc.encode("isomiso2avc1mp41"));
  const head = () => cat([ftyp(), u32(1), enc.encode("mdat"), u64(0)]);

  // the H.264 encoder's settings at this size: High profile where the browser has it, else Baseline; null if neither
  async function h264(W, H, fps) {
    let cfg = {codec: "avc1.640028", width: W, height: H, bitrate: W >= 1920 ? 10_000_000 : 6_000_000, framerate: fps, avc: {format: "avc"}, latencyMode: "quality"};
    if (typeof VideoEncoder === "undefined") return null;
    if ((await VideoEncoder.isConfigSupported(cfg).catch(() => ({}))).supported) return cfg;
    cfg = {...cfg, codec: "avc1.42E028"};
    return (await VideoEncoder.isConfigSupported(cfg).catch(() => ({}))).supported ? cfg : null;
  }
  const b64 = u8a => { let s = ""; for (let q = 0; q < u8a.length; q += 0x8000) s += String.fromCharCode.apply(null, u8a.subarray(q, q + 0x8000)); return btoa(s); };

  window.StudioMp4 = {enc, cat, u8, u16, u32, u64, box, full, MATRIX, zeros, trak, runs, aacFrom, moovFor, ftyp, head, h264, b64};
})();
