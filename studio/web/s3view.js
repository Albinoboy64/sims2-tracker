/* Sims 2 Tracker Studio: Scene's own 3D drawing (plan R2), with WebGL 2. It draws exactly as the tracker's 3D view
   (f3dView in index.html) draws a photo studio: the same game meshes, textures (f3dTex, f3dLayers, f3dCoat), lights
   (F3D_LOOK), framing, hair layers and blend shapes. What it adds: a picture behind the Sims (the player's own, or
   a lot's), WebGL 2 for what later steps need, and 32-bit indices everywhere.
   S3View(canvas, stages, opts): stages is [stage, ...] (a Sim or a piece as the server sends it), opts.places one
   place per stage ({x, y, turn}, read at every draw), opts.gaps() any more of the floor to leave out ([[holes, place]]), opts.backdrop() gives the background: gradient stops
   (F3D_BACKDROPS) or {image} (an ImageBitmap). Returns null without WebGL 2. */
"use strict";
(() => {
  // (0.88) depth as a camera's lens gives it, between the nearest and farthest drawn (what it looks at, 1 / zr either
  // side; never nearer than 10 cm): the graphics card reads it in proportion across each triangle, which a depth in
  // proportion to the distance itself doesn't survive. A lot's roofs are triangles 15 m across, and with the old depth
  // the walls just under them showed through their middles.
  const ZCLIP = `float zclip(float depth, float dist, float zr) {
  float nr = max(0.1, dist - 1.0 / zr), fr = dist + 1.0 / zr;
  return ((fr + nr) * depth - 2.0 * fr * nr) / (fr - nr);
}
`;
  const VS = `#version 300 es
in vec3 p; in vec2 t; in vec3 n; uniform vec4 frame; uniform vec4 rot; uniform float dist; uniform vec4 place; uniform vec2 pan; uniform float zr;
uniform vec3 L[8]; uniform vec3 K[8]; uniform float gain;
// (step 4, G11) skinning on the graphics card, the same sums as f3dView's pose(): each point into its 4 bones by the
// mesh's bind pose and out to where the bones are now, mixed by its weights; bones not posed are left out
in vec4 bi; in vec4 bw; uniform int skinned; uniform vec4 B[288]; uniform float H[96];
uniform float lift;   // (8.37, item 45: a thing raised above the floor)
uniform vec4 PL[12]; uniform vec3 PC; uniform int pn;   // (8.47) a lot's lamps: where each is and how far it reaches, and their colour
uniform vec4 uvx;   // (1.05, C) a moving texture's place: its picture scaled by xy and moved by zw (1, 1, 0, 0: as made)
out vec2 vt; out vec3 vc; out float wz; out float wn; out float wu; out vec2 wxy;
vec3 xf(int b, vec3 v, float w1) { vec4 r0 = B[3 * b], r1 = B[3 * b + 1], r2 = B[3 * b + 2]; return vec3(dot(r0.xyz, v) + r0.w * w1, dot(r1.xyz, v) + r1.w * w1, dot(r2.xyz, v) + r2.w * w1); }
vec3 turn(vec3 q) { float x = q.x * rot.x - q.y * rot.y, y = q.x * rot.y + q.y * rot.x; return vec3(x, y * rot.z - q.z * rot.w, y * rot.w + q.z * rot.z); }
${ZCLIP}void main() {
  vec3 P = p, N = n;
  if (skinned == 1) {
    vec3 sp = vec3(0.0), sn = vec3(0.0); float tot = 0.0;
    for (int k = 0; k < 4; k++) {
      float w = bw[k]; int b = int(bi[k]);
      if (w <= 0.0 || b >= 96 || H[b] < 0.5) continue;
      sp += w * xf(b, p, 1.0); sn += w * xf(b, n, 0.0); tot += w;
    }
    if (tot > 0.0) { P = sp / tot; N = length(sn) > 0.0001 ? sn * (length(n) / length(sn)) : n; }   // (8.58, item 136: at its own length: turns averaged across a bent joint shorten it, and drew it darker)
  }
  vec3 pp = vec3(place.z * P.x - place.w * P.y + place.x, place.w * P.x + place.z * P.y + place.y, P.z + lift);
  vec3 nn = vec3(place.z * N.x - place.w * N.y, place.w * N.x + place.z * N.y, N.z);
  vec3 q = turn(pp - vec3(frame.x + pan.x, pan.y, frame.y)), m = turn(nn), dif = vec3(0.0);
  for (int i = 0; i < 8; i++) dif += K[i] * max(dot(m, L[i]), 0.0);
  float near = 0.0;
  vec3 un = nn / max(length(nn), 0.0001);
  for (int i = 0; i < pn; i++) {   // (through walls, as nothing here casts shadows; but not up through the floor above)
    vec3 d = PL[i].xyz - pp; float r = PL[i].w, q2 = dot(d, d);
    if (q2 >= r * r || (un.z > 0.7 && d.z < -0.6)) continue;
    float a = 1.0 - q2 / (r * r); near += a * a * (0.3 + 0.7 * max(dot(un, d) / max(sqrt(q2), 0.001), 0.0));
  }
  vc = min(gain * dif + PC * min(near, 1.3), vec3(1.0)); vt = t * uvx.xy + uvx.zw;
  wxy = pp.xy;
  wz = pp.z; wn = q.y;   // (13d: its height, and how far in front of what the camera looks at)
  wu = nn.z / max(length(nn), 0.0001);   // (phase 3.3: how much it faces up, for snow lying on it)
  float depth = dist - q.y;
  gl_Position = vec4(-q.x * frame.z, q.z * frame.z * frame.w, zclip(depth, dist, zr), depth);
}`;
  // (phase 3.3, research E4) falling rain and snow: the game starts one particle effect per strength (ep5_rainlight,
  // ep5_rain, ep5_rainheavy, ep5_raintorrential; ep5_snowfallinglight and ep5_snowfallingheavy). Ours are drops and
  // flakes drawn over the picture, a fixed number per strength (WEATHER_DROPS, halved on the Light quality setting),
  // so a slow PC keeps its frame rate; drawn into the picture itself, so pictures and videos have them too.
  const WEATHER_DROPS = {rain: [0, 160, 320, 480], snow: [0, 140, 300, 300], hail: [0, 90, 180, 240]};
  const WX_VS = `#version 300 es
in vec3 q; uniform float ps; out float a; void main() { a = q.z; gl_Position = vec4(q.xy, 0.0, 1.0); gl_PointSize = ps; }`;
  const WX_FS = `#version 300 es
precision mediump float; uniform vec3 col; uniform int round_; in float a; out vec4 o;
void main() { float f = 1.0; if (round_ == 1) { vec2 d = gl_PointCoord - 0.5; f = smoothstep(0.5, 0.25, length(d)); } o = vec4(col, a * f); }`;
  const GHOST_ALPHA = 0.55;   // how see-through a ghost is (ours)
  const WALL_LOW = 0.35;      // (13d) how high walls stay with them cut away or down (ours, as the game's look)
  const FS = `#version 300 es
precision mediump float; uniform sampler2D tex; uniform float cut; uniform float blend; uniform vec4 ghost; in vec2 vt; in vec3 vc; out vec4 o;
uniform sampler2D eyeTex; uniform sampler2D topTex; uniform int eyes; uniform vec2 eyeOff;
in float wz; in float wn; uniform vec4 clip;
uniform int terr; uniform vec2 trep; uniform vec2 tmap; uniform float tdet;
// where a floor or the ground is left out, under a sunken hot tub: where each is (x, y, the cosine and sine of its turn), its
// corners in its own space, and its height (the basin is 1.04 m deep, so the ground under a raised terrace goes too); holes: how many (0 for anything that isn't a floor)
in highp vec2 wxy; uniform int holes; uniform highp vec4 holeAt[8]; uniform vec4 holeBox[8]; uniform float holeZ[8];
uniform float holeDeck[8];   // (1592) how wide the deck is round the basin: ground lower than its edge (0.15 m deep) stays under it, and higher than its top over it
in float wu; uniform float snow;   // (phase 3.3) snow lying on a lot: 0 none, about 0.5 light, 0.9 heavy (0 on Sims)
const vec3 SNOW = vec3(0.93, 0.95, 0.98);
void main() {
  for (int i = 0; i < holes; i++) {
    highp vec2 d = wxy - holeAt[i].xy; vec2 l = vec2(holeAt[i].z * d.x + holeAt[i].w * d.y, holeAt[i].z * d.y - holeAt[i].w * d.x);
    if (wz < holeZ[i] + 0.35 && wz > holeZ[i] - 1.1 && l.x > holeBox[i].x && l.y > holeBox[i].y && l.x < holeBox[i].z && l.y < holeBox[i].w
      && (abs(wz - holeZ[i] + 0.025) < 0.075 || min(min(l.x - holeBox[i].x, holeBox[i].z - l.x), min(l.y - holeBox[i].y, holeBox[i].w - l.y)) > holeDeck[i])) discard;
  }
  // (13d) a lot's walls as the game's Walls up, Cutaway and Walls down (ours: cut where they're nearer the camera than
  // what it looks at, or everywhere, down to clip.z above the floor), roofs off (clip.x 3), and nothing above the
  // highest floor shown (clip.y)
  if (clip.x > 2.5 || wz > clip.y || (clip.x > 1.5 && wz > clip.z) || (clip.x > 0.5 && clip.x < 1.5 && wz > clip.z && wn > 0.3)) discard;
  // (0.87) a lot's ground as the game's terrain shaders lay it (terrain.matShad): vt is the lot's own metres; a
  // texture every trep.x and its detail every trep.y, laid over by the detail's own see-through; terr 2, a paint
  // layer, is see-through by its blend map (a byte a quarter tile, tmap of them), as the game's alpha test drops
  // the faintest
  if (terr > 0) {
    vec4 d = texture(eyeTex, vt * trep.y);
    vec3 col = mix(texture(tex, vt * trep.x).rgb, d.rgb, tdet * d.a);
    float a = 1.0;
    if (terr == 2) {
      vec2 m = (vt * 4.0 + 0.5) / tmap;
      a = (m.x < 0.0 || m.y < 0.0 || m.x > 1.0 || m.y > 1.0) ? 0.0 : texture(topTex, m).a;
      if (a < 10.0 / 255.0) discard;
    }
    // (phase 3.3, research E4) the game swaps the ground for its snow textures (light: paint still showing through,
    // heavy: covered); ours blends toward snow white by the amount
    col = mix(col, SNOW * 0.5, snow);
    o = vec4(min(2.0 * col * vc, vec3(1.0)), a);
    return;
  }
  vec4 c = texture(tex, vt);
  // (0.30) where the eyes look, the game's way: its face material's "eyedirection" slides the eye texture inside
  // the eye openings (Code.c:1390049, a two-number texture shift like "alphaTrans", 518090). tex is then the skin
  // alone, eyeTex the eye layer (its own see-through shows where the openings are, so they stay put while the iris
  // and white slide) and topTex everything painted over the eyes (make-up, brows), laid on last.
  if (eyes == 1) {
    vec4 m = texture(eyeTex, vt), e = texture(eyeTex, vt + eyeOff), t = texture(topTex, vt);
    vec3 ec = mix(m.rgb, e.rgb, e.a);
    c = vec4(mix(c.rgb, ec, m.a), 1.0);
    c.rgb = mix(c.rgb, t.rgb, t.a);
  }
  if (cut > 0.0 && c.a < cut) discard;
  c.rgb = mix(c.rgb, SNOW * 0.5, snow * smoothstep(0.55, 0.85, wu));   // (phase 3.3: on roofs and tops, as the game's snow layer)
  o = vec4(min(2.0 * c.rgb * vc, vec3(1.0)), blend > 0.5 ? c.a : 1.0);
  // (G3) a ghost: the Sim's own shading, washed in their ghost colour and see-through (ghost.a); ours, from how
  // the game's ghosts look, as its own ghost drawing is in its object scripts, not the engine
  if (ghost.a > 0.0) { float l = dot(o.rgb, vec3(0.3, 0.59, 0.11)); o = vec4(mix(o.rgb, ghost.rgb * (0.55 + 0.9 * l), 0.8), o.a * ghost.a); }
}`;
  // the background: a vertical gradient (as f3dView's) or a picture covering the view (cut to fit, never stretched)
  // (G16) Sims' shadows on the floor, made the way the game makes them (its settings simShadows, shadowSize,
  // shadowCameraDistance, shadowBlurRadius and shadowResolution, Code.c:585639-585760, and the "black boxes" a
  // card without support showed): each Sim drawn from straight above into a small picture, blurred, and laid on the
  // floor under them. The sizes and darkness are ours (the game's values aren't in its files).
  const SKIN = `in vec3 p; in vec4 bi; in vec4 bw; uniform int skinned; uniform vec4 B[288]; uniform float H[96];
vec3 xf(int b, vec3 v, float w1) { vec4 r0 = B[3 * b], r1 = B[3 * b + 1], r2 = B[3 * b + 2]; return vec3(dot(r0.xyz, v) + r0.w * w1, dot(r1.xyz, v) + r1.w * w1, dot(r2.xyz, v) + r2.w * w1); }
vec3 skin() {
  if (skinned != 1) return p;
  vec3 sp = vec3(0.0); float tot = 0.0;
  for (int k = 0; k < 4; k++) { float w = bw[k]; int b = int(bi[k]); if (w <= 0.0 || b >= 96 || H[b] < 0.5) continue; sp += w * xf(b, p, 1.0); tot += w; }
  return tot > 0.0 ? sp / tot : p;
}`;
  const SH_VS = `#version 300 es
${SKIN}
uniform float hsz;
void main() { vec3 P = skin(); gl_Position = vec4(P.x / hsz, P.y / hsz, 0.5, 1.0); }`;
  const SH_FS = `#version 300 es
precision mediump float; out vec4 o; void main() { o = vec4(0.0, 0.0, 0.0, 1.0); }`;
  const BLUR_VS = `#version 300 es
in vec2 q; out vec2 uv; void main() { uv = 0.5 + 0.5 * q; gl_Position = vec4(q, 0.0, 1.0); }`;
  const BLUR_FS = `#version 300 es
precision mediump float; uniform sampler2D img; uniform vec2 dir; in vec2 uv; out vec4 o;
void main() {
  float a = 0.0, w[5] = float[5](0.227, 0.194, 0.122, 0.054, 0.016);
  a += texture(img, uv).a * w[0];
  for (int i = 1; i < 5; i++) { a += texture(img, uv + dir * float(i)).a * w[i]; a += texture(img, uv - dir * float(i)).a * w[i]; }
  o = vec4(0.0, 0.0, 0.0, a);
}`;
  const FLOOR_VS = `#version 300 es
in vec2 q; uniform float hsz; uniform vec4 frame; uniform vec4 rot; uniform float dist; uniform vec4 place; uniform vec3 lies; uniform float over; uniform vec2 pan; uniform float zr; out vec2 uv;
vec3 turn(vec3 v) { float x = v.x * rot.x - v.y * rot.y, y = v.x * rot.y + v.y * rot.x; return vec3(x, y * rot.z - v.z * rot.w, y * rot.w + v.z * rot.z); }
${ZCLIP}void main() {
  uv = 0.5 + 0.5 * q;
  vec3 p = vec3(q * hsz, 0.003);
  vec3 pp = vec3(place.z * p.x - place.w * p.y + place.x, place.w * p.x + place.z * p.y + place.y, p.z);
  pp.z += lies.x + lies.y * (pp.x - place.x) + lies.z * (pp.y - place.y);   // (8.58: on the floor of a lot they stand over, sloping as it does)
  vec3 v = turn(pp - vec3(frame.x + pan.x, pan.y, frame.y));
  float depth = dist - v.y;
  gl_Position = vec4(-v.x * frame.z, v.z * frame.z * frame.w, zclip(depth, dist, zr), depth);
  gl_Position.z = zclip(depth - over, dist, zr) * depth / max(depth - over, 0.01);   // (in front of its own floor by that much, never of another)
}`;
  const FLOOR_FS = `#version 300 es
precision mediump float; uniform sampler2D img; uniform float strength; in vec2 uv; out vec4 o;
void main() { float e = smoothstep(0.0, 0.08, min(min(uv.x, uv.y), min(1.0 - uv.x, 1.0 - uv.y))); o = vec4(0.0, 0.0, 0.0, texture(img, uv).a * strength * e); }`;
  // (1946) where there's no floor, the ground round a sunken hot tub, in the depth only: what's under it isn't seen from above. (A plain scene has
  // nothing round its tub, so the basin and its slab hung in the air.) The tubs' own squares are left open, as in a floor
  const GROUND_VS = `#version 300 es
in vec2 q; uniform vec4 frame; uniform vec4 rot; uniform float dist; uniform vec3 mid; uniform vec2 pan; uniform float zr; out highp vec2 wxy;
vec3 turn(vec3 v) { float x = v.x * rot.x - v.y * rot.y, y = v.x * rot.y + v.y * rot.x; return vec3(x, y * rot.z - v.z * rot.w, y * rot.w + v.z * rot.z); }
${ZCLIP}void main() {
  vec3 p = vec3(mid.xy + q * 12.0, mid.z), v = turn(p - vec3(frame.x + pan.x, pan.y, frame.y));
  float depth = dist - v.y;
  wxy = p.xy; gl_Position = vec4(-v.x * frame.z, v.z * frame.z * frame.w, zclip(depth, dist, zr), depth);
}`;
  const GROUND_FS = `#version 300 es
precision mediump float; in highp vec2 wxy; uniform int holes; uniform highp vec4 holeAt[8]; uniform vec4 holeBox[8]; out vec4 o;
void main() {
  for (int i = 0; i < holes; i++) {
    highp vec2 d = wxy - holeAt[i].xy, p = vec2(holeAt[i].z * d.x + holeAt[i].w * d.y, holeAt[i].z * d.y - holeAt[i].w * d.x);
    if (p.x > holeBox[i].x && p.y > holeBox[i].y && p.x < holeBox[i].z && p.y < holeBox[i].w) discard;
  }
  o = vec4(0.0);
}`;
  const SHADOW_RES = 128, SHADOW_STRENGTH = 0.5;
  const BG_VS = `#version 300 es
in vec2 q; out float v; out vec2 uv; uniform vec4 fit;
void main() { v = 0.5 - 0.5 * q.y; uv = vec2(0.5 + 0.5 * q.x * fit.x, 0.5 - 0.5 * q.y * fit.y); gl_Position = vec4(q, 0.0, 1.0); }`;
  const BG_FS = `#version 300 es
precision mediump float; uniform float at[8]; uniform vec3 col[8]; uniform int n; uniform int pic; uniform sampler2D img; in float v; in vec2 uv; out vec4 o;
void main() {
  if (pic == 1) { o = vec4(texture(img, uv).rgb, 1.0); return; }
  vec3 c = col[0];
  for (int i = 1; i < 8; i++) {
    if (i >= n) break;
    float span = max(at[i] - at[i - 1], 0.0001);
    if (v >= at[i - 1]) c = mix(col[i - 1], col[i], clamp((v - at[i - 1]) / span, 0.0, 1.0));
  }
  o = vec4(c, 1.0);
}`;
  const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;
  const qmul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
  const qrot = (q, v) => {
    const [x, y, z, w] = q, tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]);
    return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)];
  };

  // (1.05, C) where a moving texture is now, as the game's materials move them (stdMatTextureCoordAnimMode): "tile",
  // a strip of nx by ny pictures shown one after another, fps a second (a candle's flame), the mesh's points spanning
  // the whole strip; or "move", slid from (x0, y0) to (x1, y1) speed times a second, sawtooth, triangular or sine.
  // s: the time in seconds (1.06 review: a video's own frame time, view.clock; the clock on the wall when live)
  const uvAt = (a, s = performance.now() / 1000) => {
    if (!a) return [1, 1, 0, 0];
    if (a.tile) { const [nx, ny, fps] = a.tile, i = Math.floor(s * fps) % Math.max(1, nx * ny); return [1 / nx, 1 / ny, (i % nx) / nx, Math.floor(i / nx) / ny]; }
    const [x0, y0, x1, y1, sp, wave] = a.move, f = ((s * sp) % 1 + 1) % 1;
    const w = wave === "triangular" ? 1 - Math.abs(2 * f - 1) : wave === "sine" ? 0.5 - 0.5 * Math.cos(2 * Math.PI * f) : f;
    return [1, 1, x0 + (x1 - x0) * w, y0 + (y1 - y0) * w];
  };
  function S3View(canvas, stages, opts = {}) {
    canvas.width = opts.size[0]; canvas.height = opts.size[1];
    const gl = canvas.getContext("webgl2", {antialias: true, alpha: false, preserveDrawingBuffer: true});
    if (!gl) return null;
    const gpuOK = !opts.cpuSkin && gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS) >= 480;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    // (the skinning arrays sized to what this card can hold: 96 bones, or 1 where skinning stays on the processor)
    const sized = src => gpuOK ? src : src.replace("B[288]", "B[3]").replace("H[96]", "H[1]").replace("b >= 96", "b >= 1");
    const program = (vs, fs) => { vs = sized(vs); const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p); return p; };
    let prog, loc, bgProg, bgLoc, bgBuf, bgTex = null, bgImage = null, shProg, shLoc, blurProg, blurLoc, floorProg, floorLoc, groundProg, groundLoc, wxProg, wxLoc, wxBuf;
    const shadows = new Map();   // actor: {tex: [a, b], fbo: [a, b], half, dirty}
    const setup = () => {
      prog = program(VS, FS);
      loc = Object.fromEntries(["frame", "rot", "cut", "place", "pan", "blend", "dist", "L", "K", "PL", "PC", "pn", "gain", "tex", "skinned", "B", "H", "ghost", "eyeTex", "topTex", "eyes", "eyeOff", "clip", "zr", "terr", "trep", "tmap", "tdet", "uvx", "snow", "lift", "holes", "holeAt", "holeBox", "holeDeck", "holeZ"].map(k => [k, gl.getUniformLocation(prog, k)]));
      Object.assign(loc, {p: gl.getAttribLocation(prog, "p"), t: gl.getAttribLocation(prog, "t"), n: gl.getAttribLocation(prog, "n"),
                          bi: gl.getAttribLocation(prog, "bi"), bw: gl.getAttribLocation(prog, "bw")});
      bgProg = program(BG_VS, BG_FS);
      bgLoc = Object.fromEntries(["at", "col", "n", "pic", "img", "fit"].map(k => [k, gl.getUniformLocation(bgProg, k)]));
      bgLoc.q = gl.getAttribLocation(bgProg, "q");
      groundProg = null; shProg = program(SH_VS, SH_FS); blurProg = program(BLUR_VS, BLUR_FS); floorProg = program(FLOOR_VS, FLOOR_FS);
      const U = (pr, names) => Object.fromEntries(names.map(k => [k, gl.getUniformLocation(pr, k)]));
      shLoc = {...U(shProg, ["hsz", "skinned", "B", "H"]), p: gl.getAttribLocation(shProg, "p"), bi: gl.getAttribLocation(shProg, "bi"), bw: gl.getAttribLocation(shProg, "bw")};
      blurLoc = {...U(blurProg, ["img", "dir"]), q: gl.getAttribLocation(blurProg, "q")};
      floorLoc = {...U(floorProg, ["hsz", "frame", "rot", "dist", "place", "lies", "over", "pan", "img", "strength", "zr"]), q: gl.getAttribLocation(floorProg, "q")};
      wxProg = program(WX_VS, WX_FS);
      wxLoc = {...U(wxProg, ["ps", "col", "round_"]), q: gl.getAttribLocation(wxProg, "q")};
      wxBuf = gl.createBuffer();
      shadows.clear();
      bgBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      bgTex = null; bgImage = null;
    };
    setup();
    // (G11) skinning on the graphics card where it has room for 96 bones' matrices (WebGL 2 promises 256 vectors;
    // most cards have thousands), else on the processor as f3dView does; opts.cpuSkin asks for the processor
    const gpu = !opts.cpuSkin && gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS) >= 480;
    const drawBackdrop = () => {
      const b = opts.backdrop?.();
      gl.useProgram(bgProg); gl.disable(gl.DEPTH_TEST); gl.depthMask(false);
      if (b?.image) {
        if (bgImage !== b.image) {   // (a new picture: onto the card once)
          if (bgTex) gl.deleteTexture(bgTex);
          bgTex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, bgTex);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, b.image);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          bgImage = b.image;
        }
        const va = canvas.width / canvas.height, ia = b.image.width / b.image.height;
        gl.uniform4f(bgLoc.fit, ia > va ? va / ia : 1, ia > va ? 1 : ia / va, 0, 0);
        gl.uniform1i(bgLoc.pic, 1); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, bgTex); gl.uniform1i(bgLoc.img, 0);
      } else {
        const stops = Array.isArray(b) && b.length ? b : [[0, "#1f2328"], [1, "#1f2328"]];
        const at = new Float32Array(8), col = new Float32Array(24);
        stops.slice(0, 8).forEach(([a, c], i) => { const h = parseInt(c.slice(1), 16); at[i] = a; col.set([(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255], 3 * i); });
        gl.uniform1fv(bgLoc.at, at); gl.uniform3fv(bgLoc.col, col); gl.uniform1i(bgLoc.n, Math.min(8, stops.length)); gl.uniform1i(bgLoc.pic, 0);
        gl.uniform4f(bgLoc.fit, 1, 1, 0, 0);
      }
      gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf); gl.enableVertexAttribArray(bgLoc.q); gl.vertexAttribPointer(bgLoc.q, 2, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      gl.disableVertexAttribArray(bgLoc.q);
      gl.depthMask(true); gl.enable(gl.DEPTH_TEST); gl.useProgram(prog);
    };
    const toCard = pt => {
      const buf = d => { const bb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bb); gl.bufferData(gl.ARRAY_BUFFER, d, gl.DYNAMIC_DRAW); return bb; };
      pt.p = buf(pt.out || pt.src || pt.pos); pt.t = buf(pt.uv); pt.n = buf(pt.nout || pt.nor);
      if (pt.skin) { pt.bi = buf(pt.skin.idx); pt.bw = buf(pt.skin.w); pt.gpu = gpu && pt.skin.joints.length / 7 <= 96; }
      pt.i = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pt.i); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, pt.tri, gl.STATIC_DRAW);
      return pt;
    };
    // (9.13) does a mesh face every way about as much as the opposite one, as leaves held twice and closed things do? A sheet held once
    // would be gone from behind, so it keeps both its sides
    const bothWays = (pos, tri) => {
      const sum = [0, 0, 0]; let all = 0;
      for (let i = 0; i < tri.length; i += 3) {
        const [a, b, c] = [tri[i] * 3, tri[i + 1] * 3, tri[i + 2] * 3];
        const e = [0, 1, 2].map(k => pos[b + k] - pos[a + k]), f = [0, 1, 2].map(k => pos[c + k] - pos[a + k]);
        const n = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]];
        all += Math.hypot(...n); for (let k = 0; k < 3; k++) sum[k] += n[k];
      }
      return Math.hypot(...sum) < 0.25 * all;
    };
    const build = m => {   // as f3dView's build: normals worked out for reshaped faces, shared across texture seams
      const pos = new Float32Array(bytes(m.pos)), uv = new Float32Array(bytes(m.uv)), tri = m.tri32 ? new Uint32Array(bytes(m.tri)) : new Uint16Array(bytes(m.tri));
      const nor = m.nor ? new Float32Array(bytes(m.nor)) : new Float32Array(pos.length);
      for (let i = 0; i < tri.length && !m.nor; i += 3) {
        const [a, b, c] = [tri[i] * 3, tri[i + 1] * 3, tri[i + 2] * 3];
        const e1 = [pos[b] - pos[a], pos[b + 1] - pos[a + 1], pos[b + 2] - pos[a + 2]], e2 = [pos[c] - pos[a], pos[c + 1] - pos[a + 1], pos[c + 2] - pos[a + 2]];
        const nx = e1[1] * e2[2] - e1[2] * e2[1], ny = e1[2] * e2[0] - e1[0] * e2[2], nz = e1[0] * e2[1] - e1[1] * e2[0];
        for (const k of [a, b, c]) { nor[k] += nx; nor[k + 1] += ny; nor[k + 2] += nz; }
      }
      if (!m.nor) {
        const same = new Map();
        for (let k = 0; k < pos.length; k += 3) {
          const key = `${Math.round(pos[k] * 2e4)},${Math.round(pos[k + 1] * 2e4)},${Math.round(pos[k + 2] * 2e4)}`;
          const g = same.get(key); if (g) g.push(k); else same.set(key, [k]);
        }
        for (const g of same.values()) {
          if (g.length < 2) continue;
          const sum = [0, 0, 0];
          for (const k of g) { sum[0] += nor[k]; sum[1] += nor[k + 1]; sum[2] += nor[k + 2]; }
          for (const k of g) { nor[k] = sum[0]; nor[k + 1] = sum[1]; nor[k + 2] = sum[2]; }
        }
      }
      const skin = m.rig ? {idx: new Uint8Array(bytes(m.rig.idx)), w: new Float32Array(bytes(m.rig.w)), joints: new Float32Array(bytes(m.rig.joints))} : null;
      return toCard({pos, uv, nor, tri, count: tri.length, tex: null, solid: m.solid, tested: m.tested, layers: m.layers, morph: m.morph,
                     light: m.light || 0.4, uvanim: m.uvanim || null, when: m.when || "", oneside: !!m.oneside, front: !!m.front && bothWays(pos, tri), skinBase: !!m.skin, ground: !!m.ground, floor: !!m.floor, opens: !!(m.ground || m.floor || m.base), wall: !!m.wall, roof: !!m.roof, repeat: !!m.repeat, terr: m.terr || null, cutAt: +m.cut || 0, type: m.tri32 ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT, size: m.tri32 ? 4 : 2, skin});
    };
    // every stage's parts: outfit, face, then hair (a piece of furniture: its "body" parts and see-through "hair")
    let parts = [];
    // one stage's parts (a Sim: outfit, face, hair; a piece: its "body" parts and see-through "hair"), as actor k
    const partsOf = (stg, k) => {
      const got = [], add = (m, kind, texIds) => { const b = m && build(m); if (b) got.push(Object.assign(b, {kind, texIds, actor: k})); };
      for (const bp of stg?.body?.parts || (stg?.body?.mesh ? [stg.body] : [])) add(bp.mesh, "body", bp.tex);
      if (stg?.face) got.push(Object.assign(build(stg.face), {kind: "face", actor: k, texIds: stg.tex}));
      for (const hp of stg?.hair?.more || []) if (!hp.after) add(hp.mesh, "hair", hp.tex);
      add(stg?.hair?.mesh, "hair", stg?.hair?.tex);
      for (const hp of stg?.hair?.more || []) if (hp.after) add(hp.mesh, "hair", hp.tex);   // (2402: strands that lie over the hair's own)
      // (8.38) a Sim's skin, clothes and hair base from their outside only, as the game draws them (none of its Sim
      // materials asks for both sides): their insides showed through the gaps in long hair from behind
      if (stg?.face && !stg.pet) for (const pt of got) pt.outside = pt.kind !== "hair" || pt.skinBase;
      // (step 4b) a room: drawn first, under the floor shadows, and left out of the framing
      if (stg?.room) for (const pt of got) pt.under = true;
      if (stg?.holes?.length && got.length) got[0].holes = stg.holes;   // (once an actor)
      return got;
    };
    stages.forEach((stg, k) => parts.push(...partsOf(stg, k)));
    const order = () => parts.sort((a, b) => (a.kind === "hair") - (b.kind === "hair"));   // (every body and face before any hair)
    order();
    let count = stages.length;
    const places = opts.places || [];
    // framed as f3dView frames a whole-body photo studio: everyone head to toe, the middle of them all
    const look = F3D_LOOK;
    let lo = 1e9, hi = -1e9, xa = 1e9, xb = -1e9;
    for (const pt of parts) {
      if (pt.under) continue;
      const pl = places[pt.actor] || {x: 0, y: 0, turn: 0}, c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0);
      for (let i = 0; i < pt.pos.length; i += 3) {
        lo = Math.min(lo, pt.pos[i + 2]); hi = Math.max(hi, pt.pos[i + 2]);
        const x = c * pt.pos[i] - sn * pt.pos[i + 1] + (pl.x || 0); xa = Math.min(xa, x); xb = Math.max(xb, x);
      }
    }
    if (!parts.some(pt => !pt.under)) { lo = 0; hi = 1.8; xa = -0.5; xb = 0.5; }
    // as f3dView's whole-body framing: everything's height range and middle (every Sim and piece), and wide enough
    // for them all; a scene of furniture only is framed at least a Sim's height. opts.frame: another view's framing,
    // kept exactly (Photo draws what the screen shows).
    const DIST = look.dist || 3.3868, anySim = stages.some(st => st?.face);
    let dist = DIST;
    let s = 1.4 * dist / (Math.max(anySim ? 0.2 : 1.8, hi - lo) * canvas.width / canvas.height);
    if (stages.length > 1) s = Math.min(s, 1.6 * dist / Math.max(0.2, xb - xa));
    let cx = (xa + xb) / 2, cz = (lo + hi) / 2;
    if (opts.frame) ({s, cx, cz} = opts.frame);
    if (opts.frame?.dist) dist = opts.frame.dist;
    const range = [lo, hi];
    const lightL = new Float32Array(24), lightK = new Float32Array(24);
    let lit = null, litWorld = false;
    const lightT = new Float32Array(24);
    // (step 3) other lights than the game's portrait ones; null: the game's again. They stay with the camera, as a
    // portrait's do; world (phase 3.3): fixed in the scene instead, as the game's lot lights are (z up), so the sun
    // stays where it is as the camera goes round
    const setLights = (list, world = false) => {
      const use = list || look.lights || [];
      if (use === lit && world === litWorld) return;
      lit = use; litWorld = !!world; lightL.fill(0); lightK.fill(0);
      use.slice(0, 8).forEach(([l, k], i) => { const len = Math.hypot(...l) || 1; for (let c = 0; c < 3; c++) { lightL[3 * i + c] = l[c] / len; lightK[3 * i + c] = k[c]; } });
    };
    // (8.47) lamps: [[x, y, z, how far it reaches]] in the scene, at most 12, all one colour
    const lamps = {at: new Float32Array(48), colour: [0, 0, 0], n: 0};
    const setLamps = (list, colour = [1, 0.8, 0.52]) => {
      lamps.n = Math.min(12, list?.length || 0); lamps.at.fill(0); lamps.colour = colour;
      for (let i = 0; i < lamps.n; i++) lamps.at.set(list[i].slice(0, 4), 4 * i);
    };
    const lightsFor = (yaw, tilt) => {   // (the shader's turn(), done once here for world lights)
      if (!litWorld) return lightL;
      const c = Math.cos(yaw), sn = Math.sin(yaw), cz = Math.cos(tilt), sz = Math.sin(tilt);
      for (let i = 0; i < 8; i++) {
        const x0 = lightL[3 * i], y0 = lightL[3 * i + 1], z0 = lightL[3 * i + 2], x = x0 * c - y0 * sn, y = x0 * sn + y0 * c;
        lightT[3 * i] = x; lightT[3 * i + 1] = y * cz - z0 * sz; lightT[3 * i + 2] = y * sz + z0 * cz;
      }
      return lightT;
    };
    // (phase 3.3) the weather: what falls ("rain", "snow", "hail" or null), how hard (1-3), snow lying (0-2), and a
    // share of the drops (1, or 0.5 on the Light quality setting)
    const wx = {fall: null, amount: 0, ground: 0, share: 1, drops: null, n: 0};
    const setWeather = w => {
      const fall = WEATHER_DROPS[w?.fall] ? w.fall : null, amount = Math.max(0, Math.min(3, Math.round(+w?.amount || 0)));
      const share = w?.share === 0.5 ? 0.5 : 1, n = fall ? Math.round(WEATHER_DROPS[fall][amount] * share) : 0;
      Object.assign(wx, {fall, amount, ground: Math.max(0, Math.min(2, Math.round(+w?.ground || 0))), share});
      if (n !== wx.n || !wx.drops) {   // (each drop: where it starts across and down, its speed and its sway, fixed per drop)
        let seed = 12345;
        const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
        wx.drops = Float32Array.from({length: n * 4}, rnd); wx.n = n;
      }
    };
    const wxData = new Float32Array(480 * 6);
    const drawWeather = t => {
      if (!wx.fall || !wx.n) return;
      const rain = wx.fall === "rain", hail = wx.fall === "hail", D = wx.drops, asp = canvas.width / canvas.height, out = wxData;
      let k = 0;
      for (let i = 0; i < wx.n; i++) {
        const sx = D[4 * i], sy = D[4 * i + 1], sp = D[4 * i + 2], sw = D[4 * i + 3];
        const speed = rain ? 1.6 + 0.8 * sp : hail ? 1.2 + 0.5 * sp : 0.12 + 0.1 * sp;   // (screen heights a second)
        const y = 1 - 2 * (((sy + t * speed) % 1 + 1) % 1), x = 2 * (((sx + (rain ? 0.04 * t : 0.03 * Math.sin(t * (0.6 + sw) + 6.3 * sw))) % 1 + 1) % 1) - 1;
        const a = rain ? 0.28 + 0.2 * sw : 0.6 + 0.35 * sw;
        if (rain) { out[k++] = x; out[k++] = y; out[k++] = a; out[k++] = x + 0.006 / asp; out[k++] = y - 0.05 - 0.03 * sp; out[k++] = 0; }
        else { out[k++] = x; out[k++] = y; out[k++] = a; }
      }
      gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.useProgram(wxProg);
      gl.bindBuffer(gl.ARRAY_BUFFER, wxBuf); gl.bufferData(gl.ARRAY_BUFFER, out.subarray(0, k), gl.STREAM_DRAW);
      gl.enableVertexAttribArray(wxLoc.q); gl.vertexAttribPointer(wxLoc.q, 3, gl.FLOAT, false, 0, 0);
      const px = Math.max(1, canvas.width / 900);
      gl.uniform1f(wxLoc.ps, rain ? 1 : (hail ? 3 : 4) * px);
      gl.uniform3f(wxLoc.col, ...(rain ? [0.78, 0.82, 0.88] : [0.97, 0.98, 1.0]));
      gl.uniform1i(wxLoc.round_, rain ? 0 : 1);
      gl.drawArrays(rain ? gl.LINES : gl.POINTS, 0, rain ? 2 * wx.n : wx.n);
      gl.disableVertexAttribArray(wxLoc.q);
      gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
      gl.useProgram(prog);
    };
    setLights(null);
    let closed = false, deadTimer = 0, waiting = 0;
    const upload = (part, src, slot = "tex") => {
      if (part.gone) return;   // (0.74: swapped or taken away while its picture loaded: nothing to keep it for)
      if (part[slot] && gl.isTexture(part[slot])) gl.deleteTexture(part[slot]);   // (a second upload replaces the first)
      part[slot] = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, part[slot]);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, src.w, src.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, src.rgba);
      const wrap = part.kind === "hair" || part.repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE;
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.generateMipmap(gl.TEXTURE_2D);   // (WebGL 2: any size)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      const an = gl.getExtension("EXT_texture_filter_anisotropic");
      if (an) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(16, gl.getParameter(an.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));   // (0.87: 16, sharper floors and ground seen low)
      if (!closed && slot === "tex") view.draw(view.yaw, view.tilt, view.zoom, view.lift, view.pan);
    };
    // (0.30) a face's eye layer: the one named as the game names eye textures (…face-eye-…, or a custom eye), not
    // brows. Its openings' size, from where it's painted, sets how far the eyes can slide.
    const eyeLayer = list => list.findIndex(id => /(^|[-_])eye([-_]|s?$)/i.test(String(id).replace(/^t-/, "")) && !/brow|lash|liner|shadow/i.test(id));
    const eyeSpan = img => {
      let x0 = img.w, x1 = -1, y0 = img.h, y1 = -1;
      for (let y = 0; y < img.h; y++) for (let x = 0; x < img.w; x++) if (img.rgba[4 * (y * img.w + x) + 3] > 128) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      return x1 < 0 ? null : {w: (x1 - x0 + 1) / img.w / 2, h: (y1 - y0 + 1) / img.h};   // (each eye about half the painted width)
    };
    // which way the eye texture has to slide for a look to the Sim's left and up, from the face's own triangles under
    // the eyes: how its points move as the texture's two directions do (the openings are painted at a slant, so a
    // slide straight across the picture moves the eye diagonally on the face). The look travels about a fifth of an
    // opening's width across and a sixth up and down, as far as an iris goes before it reaches the lids.
    const eyeAxes = (part, img, span) => {
      const P = part.pos, T = part.uv, I = part.tri, du = [0, 0, 0], dv = [0, 0, 0];
      let n = 0;
      for (let k = 0; k + 2 < I.length; k += 3) {
        const [a, b, c] = [I[k], I[k + 1], I[k + 2]], u = (T[2 * a] + T[2 * b] + T[2 * c]) / 3, v = (T[2 * a + 1] + T[2 * b + 1] + T[2 * c + 1]) / 3;
        const x = Math.floor(u * img.w), y = Math.floor(v * img.h);
        if (x < 0 || y < 0 || x >= img.w || y >= img.h || img.rgba[4 * (y * img.w + x) + 3] < 128) continue;
        const u1 = T[2 * b] - T[2 * a], v1 = T[2 * b + 1] - T[2 * a + 1], u2 = T[2 * c] - T[2 * a], v2 = T[2 * c + 1] - T[2 * a + 1], det = u1 * v2 - u2 * v1;
        if (Math.abs(det) < 1e-12) continue;
        for (let q = 0; q < 3; q++) {
          const e1 = P[3 * b + q] - P[3 * a + q], e2 = P[3 * c + q] - P[3 * a + q];
          du[q] += (e1 * v2 - e2 * v1) / det; dv[q] += (e2 * u1 - e1 * u2) / det;
        }
        n++;
      }
      if (n < 4) return null;
      for (let q = 0; q < 3; q++) { du[q] /= n; dv[q] /= n; }
      const dot = (x, y) => x[0] * y[0] + x[1] * y[1] + x[2] * y[2];
      const a11 = dot(du, du), a12 = dot(du, dv), a22 = dot(dv, dv), det = a11 * a22 - a12 * a12;
      if (det < 1e-18) return null;
      const width = span.w * Math.sqrt(a11);   // (an opening's width on the face)
      const toUV = d => { const b1 = dot(du, d), b2 = dot(dv, d); return [-(a22 * b1 - a12 * b2) / det, -(a11 * b2 - a12 * b1) / det]; };   // (minus: sliding where it's read moves the picture the other way)
      return {left: toUV([-0.2 * width, 0, 0]), up: toUV([0, 0, 0.16 * width])};
    };
    // (0.87) a lot's ground layers: its detail, then each paint's picture, detail and blend map, each on the card once
    const layerTex = (img, repeat) => {
      const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, img.w, img.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, img.rgba);
      const wrap = repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE;
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      const an = gl.getExtension("EXT_texture_filter_anisotropic");
      if (an) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(16, gl.getParameter(an.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
      return t;
    };
    const blankTex = () => blank && gl.isTexture(blank) ? blank : (blank = layerTex({w: 1, h: 1, rgba: new Uint8Array([255, 255, 255, 255])}, true));
    let blank = null;
    const terrFor = part => {
      const ids = [part.terr.detail, ...part.terr.paints.flat()];
      return Promise.all(ids.map(id => id ? f3dTex(id) : null)).then(imgs => {
        if (gl.isContextLost() || closed || part.gone) return;
        let k = 1;
        const mk = (img, rep) => img ? layerTex(img, rep) : null;
        part.terrTex = {detail: mk(imgs[0], true), paints: part.terr.paints.map(() => [mk(imgs[k++], true), mk(imgs[k++], true), mk(imgs[k++], false)])};
        view.draw(view.yaw, view.tilt, view.zoom, view.lift, view.pan);
      });
    };
    // (Part 9) a lot's ground layers are waited for too, so onReady (a music video's first frame) comes once they're on
    const texFor = (part, ids) => {
      const terr = part.terr && !part.terrTex ? terrFor(part).catch(() => {}) : null, got = texOnly(part, ids);
      return terr ? Promise.all([terr, got]) : got;
    };
    const texOnly = (part, ids) => {
      if (ids?.coat) {
        const flat = [...ids.coat.flatMap(([t, m]) => [t, m]), ids.alpha];
        return Promise.all(flat.map(id => id ? f3dTex(id) : null)).then(imgs => {
          if (!imgs[0] || gl.isContextLost() || closed) return;
          const layers = ids.coat.map((l, k) => [imgs[2 * k], imgs[2 * k + 1], l[2]]).filter(([t], k) => t || !k);
          upload(part, f3dCoat(layers, ids.alpha ? imgs[flat.length - 1] : null));
        });
      }
      const list = (Array.isArray(ids) ? ids : [ids]).filter(Boolean);
      if (!list.length) return Promise.resolve();
      return Promise.all(list.map(f3dTex)).then(imgs => {
        if (part.kind === "hair") imgs = imgs.filter(Boolean);
        if (!imgs[0] || gl.isContextLost() || closed) return;
        if (imgs.length === 1) return upload(part, imgs[0]);
        const ei = part.kind === "face" ? eyeLayer(list) : -1;
        if (ei > 0 && imgs[ei]) {   // (0.30: the eyes on their own, so they can look about)
          const span = eyeSpan(imgs[ei]), over = imgs.slice(ei + 1).filter(Boolean);
          const axes = span && eyeAxes(part, imgs[ei], span);
          if (axes) {
            const w = imgs[0].w, h = imgs[0].h, clear = {w, h, rgba: new Uint8Array(w * h * 4)};
            upload(part, imgs[ei], "eyeTex");
            upload(part, over.length ? f3dLayers([clear, ...over]) : clear, "topTex");
            part.eyeSpan = span; part.eyeAxes = axes; part.eyeOff ||= [0, 0];
            return upload(part, f3dLayers(imgs.slice(0, ei).filter(Boolean)));
          }
        }
        if (part.kind === "hair") {
          const w = Math.max(...imgs.map(m => m?.w || 0)), h = Math.max(...imgs.map(m => m?.h || 0));
          imgs = [{w, h, rgba: new Uint8Array(w * h * 4)}, ...imgs];
        }
        upload(part, f3dLayers(imgs));
      });
    };
    // (8.39) a Sim is drawn once all of them is here, not a head first and their body later. arriving: how many of each
    // new Sim's parts are still to come; whole(say): when none are, told the share done as it goes
    const arriving = new Map(), come = {all: 0, left: 0, say: null, done: []};
    const texAll = (list, hold) => {
      const sims = hold ? [...new Set(list.filter(pt => pt.kind === "face").map(pt => pt.actor))] : [];
      return Promise.all([
        ...list.filter(pt => !sims.includes(pt.actor)).map(pt => texFor(pt, pt.texIds)),
        ...sims.map(k => {
          const own = list.filter(pt => pt.actor === k), mine = {};
          arriving.set(k, mine); come.all += own.length; come.left += own.length;
          return Promise.allSettled(own.map(pt => Promise.resolve(texFor(pt, pt.texIds)).finally(() => { come.left--; come.say?.(100 * (1 - come.left / come.all)); }))).then(() => {
            if (arriving.get(k) !== mine) return;   // (taken away or swapped meanwhile)
            arriving.delete(k);
            if (!closed) view.draw(view.yaw, view.tilt, view.zoom, view.lift, view.pan);
          }).then(() => { if (!come.left) { come.all = 0; come.say = null; come.done.splice(0).forEach(f => f()); } });
        })]);
    };
    const textures = (hold = true) => texAll(parts, hold).then(() => { if (!closed) opts.onReady?.(); });
    // expressions (the face's blend shapes, as f3dView's express) and poses: a part with its bones on the graphics
    // card (G11, pt.gpu) is skinned there from the bones' matrices; any other part is skinned on the processor, as
    // f3dView's pose
    const rigOf = pt => ({pt, idx: Uint8Array.from(atob(pt.morph.idx), ch => ch.charCodeAt(0)),
                               d: new Float32Array(bytes(pt.morph.d)), names: pt.morph.names, groups: pt.morph.groups, base: pt.pos.slice(),
                               dn: pt.morph.n && !pt.skin ? new Float32Array(bytes(pt.morph.n)) : null});   // (dn: a piece's dents and ripples turn the way its points face too)
    let rigs = parts.filter(pt => pt.morph).map(rigOf);
    const lastBones = [];
    const pose = (pt, bones) => {
      if (pt.gpu) {   // (G11) only the bones' matrices; the graphics card moves the points
        const sk = pt.skin, J = sk.joints, mats = pt.mats || (pt.mats = new Float32Array(96 * 12)), have = pt.have || (pt.have = new Float32Array(96));
        have.fill(0);
        for (let b = 0; b < 96 && 7 * b + 6 < J.length; b++) {
          const W = bones[b]; if (!W) continue;
          const q = qmul(W.q, [J[7 * b], J[7 * b + 1], J[7 * b + 2], J[7 * b + 3]]), t = qrot(W.q, [J[7 * b + 4], J[7 * b + 5], J[7 * b + 6]]);
          const [x, y, z, w] = q;
          mats.set([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), t[0] + W.t[0],
                    2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), t[1] + W.t[1],
                    2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), t[2] + W.t[2]], 12 * b);
          have[b] = 1;
        }
        return;
      }
      const sk = pt.skin, n = pt.pos.length / 3, J = sk.joints, mats = new Float32Array(256 * 12), have = new Uint8Array(256);
      for (let b = 0; b < 256 && 7 * b + 6 < J.length; b++) {
        const W = bones[b]; if (!W) continue;
        const bq = [J[7 * b], J[7 * b + 1], J[7 * b + 2], J[7 * b + 3]], q = qmul(W.q, bq), t = qrot(W.q, [J[7 * b + 4], J[7 * b + 5], J[7 * b + 6]]);
        const [x, y, z, w] = q, o = 12 * b;
        mats.set([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), t[0] + W.t[0],
                  2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), t[1] + W.t[1],
                  2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), t[2] + W.t[2]], o);
        have[b] = 1;
      }
      const src = pt.src || pt.pos, ns = pt.nor, out = pt.out || (pt.out = new Float32Array(src.length)), nout = pt.nout || (pt.nout = new Float32Array(src.length));
      for (let v = 0; v < n; v++) {
        let px = 0, py = 0, pz = 0, nx = 0, ny = 0, nz = 0, tot = 0;
        const x = src[3 * v], y = src[3 * v + 1], z = src[3 * v + 2], a = ns[3 * v], bb = ns[3 * v + 1], c = ns[3 * v + 2];
        for (let k = 0; k < 4; k++) {
          const w = sk.w[4 * v + k], b = sk.idx[4 * v + k];
          if (!w || !have[b]) continue;
          const o = 12 * b;
          px += w * (mats[o] * x + mats[o + 1] * y + mats[o + 2] * z + mats[o + 3]);
          py += w * (mats[o + 4] * x + mats[o + 5] * y + mats[o + 6] * z + mats[o + 7]);
          pz += w * (mats[o + 8] * x + mats[o + 9] * y + mats[o + 10] * z + mats[o + 11]);
          nx += w * (mats[o] * a + mats[o + 1] * bb + mats[o + 2] * c);
          ny += w * (mats[o + 4] * a + mats[o + 5] * bb + mats[o + 6] * c);
          nz += w * (mats[o + 8] * a + mats[o + 9] * bb + mats[o + 10] * c);
          tot += w;
        }
        if (tot > 0) { out[3 * v] = px / tot; out[3 * v + 1] = py / tot; out[3 * v + 2] = pz / tot; const l = Math.hypot(nx, ny, nz), k = l > 1e-4 ? Math.hypot(a, bb, c) / l : 0; nout[3 * v] = k ? nx * k : a; nout[3 * v + 1] = k ? ny * k : bb; nout[3 * v + 2] = k ? nz * k : c; }   // (as the shader's)
        else { out[3 * v] = x; out[3 * v + 1] = y; out[3 * v + 2] = z; nout[3 * v] = a; nout[3 * v + 1] = bb; nout[3 * v + 2] = c; }
      }
      if (gl.isContextLost()) return;
      gl.bindBuffer(gl.ARRAY_BUFFER, pt.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, out);
      gl.bindBuffer(gl.ARRAY_BUFFER, pt.n); gl.bufferSubData(gl.ARRAY_BUFFER, 0, nout);
    };
    // (13d) the middle of an actor's body as it's drawn now (its bones' average), in the scene: what "Follow" looks at
    const centre = actor => {
      const B = lastBones[actor]; if (!B) return null;
      const s = [0, 0, 0]; let n = 0;
      for (const W of B) if (W) { s[0] += W.t[0]; s[1] += W.t[1]; s[2] += W.t[2]; n++; }
      return n ? placed([s[0] / n, s[1] / n, s[2] / n], actor) : null;
    };
    const poseActor = (actor, bones) => { lastBones[actor] = bones; for (const pt of parts) if (pt.actor === actor && pt.skin) pose(pt, bones); dirtyShadow(actor); };
    // ---- (G16) the floor shadows: made again only when that Sim or piece changes (a pose, an expression, added)
    const dirtyShadow = k => { const sh = shadows.get(k); if (sh) sh.dirty = true; };
    const shadowOf = k => {
      let sh = shadows.get(k);
      if (!sh) {
        const mk = () => {
          const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, SHADOW_RES, SHADOW_RES, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
          for (const [n, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, n, v);
          const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
          return [t, f];
        };
        const a = mk(), b = mk();
        // its square on the floor: the piece's own footprint and a little more (at least 0.6 m)
        let r = 0.3;
        for (const pt of parts) if (pt.actor === k) for (let i = 0; i < pt.pos.length; i += 3) r = Math.max(r, Math.abs(pt.pos[i]), Math.abs(pt.pos[i + 1]));
        // (a Sim's square has room for arms out, lying down or a couple pose, which reach past their unposed mesh)
        const isSim = parts.some(pt => pt.actor === k && pt.kind === "face");
        sh = {tex: [a[0], b[0]], fbo: [a[1], b[1]], half: Math.min(3, isSim ? Math.max(1.6, r * 1.25 + 0.15) : r * 1.25 + 0.15), dirty: true};
        shadows.set(k, sh);
      }
      if (sh.dirty) {
        sh.dirty = false;
        gl.bindFramebuffer(gl.FRAMEBUFFER, sh.fbo[0]); gl.viewport(0, 0, SHADOW_RES, SHADOW_RES);
        gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE);
        gl.useProgram(shProg); gl.uniform1f(shLoc.hsz, sh.half);
        for (const pt of parts) {
          if (pt.actor !== k || pt.kind === "hair") continue;   // (see-through cards would cast squares)
          gl.bindBuffer(gl.ARRAY_BUFFER, pt.p); gl.enableVertexAttribArray(shLoc.p); gl.vertexAttribPointer(shLoc.p, 3, gl.FLOAT, false, 0, 0);
          if (pt.gpu && pt.mats) {
            gl.uniform1i(shLoc.skinned, 1); gl.uniform4fv(shLoc.B, pt.mats); gl.uniform1fv(shLoc.H, pt.have);
            gl.bindBuffer(gl.ARRAY_BUFFER, pt.bi); gl.enableVertexAttribArray(shLoc.bi); gl.vertexAttribPointer(shLoc.bi, 4, gl.UNSIGNED_BYTE, false, 0, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, pt.bw); gl.enableVertexAttribArray(shLoc.bw); gl.vertexAttribPointer(shLoc.bw, 4, gl.FLOAT, false, 0, 0);
          } else { gl.uniform1i(shLoc.skinned, 0); if (shLoc.bi >= 0) gl.disableVertexAttribArray(shLoc.bi); if (shLoc.bw >= 0) gl.disableVertexAttribArray(shLoc.bw); }
          gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pt.i);
          gl.drawElements(gl.TRIANGLES, pt.count, pt.type, 0);
        }
        // blurred across, then up and down (the game's shadowBlurRadius; ours: about 4 pixels of 128)
        gl.useProgram(blurProg);
        gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf); gl.enableVertexAttribArray(blurLoc.q); gl.vertexAttribPointer(blurLoc.q, 2, gl.FLOAT, false, 0, 0);
        gl.activeTexture(gl.TEXTURE0); gl.uniform1i(blurLoc.img, 0);
        for (const [from, to, dir] of [[0, 1, [1.6 / SHADOW_RES, 0]], [1, 0, [0, 1.6 / SHADOW_RES]]]) {
          gl.bindFramebuffer(gl.FRAMEBUFFER, sh.fbo[to]); gl.clear(gl.COLOR_BUFFER_BIT);
          gl.bindTexture(gl.TEXTURE_2D, sh.tex[from]); gl.uniform2f(blurLoc.dir, dir[0], dir[1]);
          gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        }
        gl.disableVertexAttribArray(blurLoc.q);
        if (shLoc.bi >= 0) gl.disableVertexAttribArray(shLoc.bi);
        if (shLoc.bw >= 0) gl.disableVertexAttribArray(shLoc.bw);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
        gl.enable(gl.DEPTH_TEST);
      }
      return sh;
    };
    // (G3) a ghost's colour, [r, g, b] from 0 to 1, or null for a Sim drawn as in life (opts.ghost, per actor)
    const ghostOf = k => opts.ghost?.(k) || null;
    // (0.75) one left out of this picture altogether, and casting no shadow (opts.hidden, per actor: a music video's
    // performer who isn't in the shot)
    const hiddenOf = k => !!opts.hidden?.(k);
    const freeShadow = k => { const sh = shadows.get(k); if (!sh) return; if (!gl.isContextLost()) { sh.tex.forEach(t => gl.deleteTexture(t)); sh.fbo.forEach(f => gl.deleteFramebuffer(f)); } shadows.delete(k); };
    // (8.58, item 129) where an actor's shadow lies on a lot: on the highest ground or floor tile under their feet, as [height in
    // their middle, its slope along x and y]. Before, every shadow lay at height 0, whichever storey they were raised to
    const SHADOW_STEP = 0.3;   // (m a floor may be above their feet and still be the one they stand on)
    const lotParts = () => parts.filter(pt => pt.under && (pt.ground || pt.floor));
    const shadowLies = (k, top = 1e9) => {
      const under = lotParts(), pl = places[k] || {};
      if (!under.length) return null;
      const lot = places[under[0].actor] || {}, x = (pl.x || 0) - (lot.x || 0), y = (pl.y || 0) - (lot.y || 0), feet = pl.z || 0;
      const key = [x, y, feet, lot.turn || 0, top].join("|"), sh = shadows.get(k);
      if (sh?.lies && sh.liesAt === key && sh.liesOn === under[0]) return sh.lies;
      const c = Math.cos(lot.turn || 0), sn = Math.sin(lot.turn || 0), X = c * x + sn * y, Y = c * y - sn * x;
      let best = null;
      for (const pt of under) {
        const P = pt.pos, T = pt.tri;
        for (let i = 0; i < T.length; i += 3) {
          const a = 3 * T[i], b = 3 * T[i + 1], d = 3 * T[i + 2];
          const bx = P[b] - P[a], by = P[b + 1] - P[a + 1], dx = P[d] - P[a], dy = P[d + 1] - P[a + 1], den = bx * dy - by * dx;
          if (Math.abs(den) < 1e-9) continue;   // (standing on its edge)
          const u = ((X - P[a]) * dy - (Y - P[a + 1]) * dx) / den, w = (bx * (Y - P[a + 1]) - by * (X - P[a])) / den;
          if (u < -1e-4 || w < -1e-4 || u + w > 1.0002) continue;
          const bz = P[b + 2] - P[a + 2], dz = P[d + 2] - P[a + 2], z = P[a + 2] + u * bz + w * dz;
          if (z > feet + SHADOW_STEP || (!pt.ground && z > top) || (best && z <= best[0])) continue;
          const gx = (bz * dy - dz * by) / den, gy = (bx * dz - dx * bz) / den;
          best = [z, c * gx - sn * gy, sn * gx + c * gy];
        }
      }
      best = best || [0, 0, 0];
      if (sh) Object.assign(sh, {lies: best, liesAt: key, liesOn: under[0]});
      return best;
    };
    const drawShadows = (cam) => {
      const ks = [...new Set(parts.filter(pt => pt.tex && !pt.under && !arriving.has(pt.actor) && !ghostOf(pt.actor) && !hiddenOf(pt.actor)).map(pt => pt.actor))];   // (ghosts and rooms cast none)
      if (!ks.length || opts.shadows?.() === false) return;
      const made = ks.map(k => [k, shadowOf(k)]);
      gl.useProgram(floorProg);
      gl.uniform4fv(floorLoc.frame, cam.frame); gl.uniform4f(floorLoc.rot, ...cam.rot); gl.uniform1f(floorLoc.dist, cam.dist); gl.uniform1f(floorLoc.zr, cam.zr); gl.uniform2f(floorLoc.pan, cam.pan[0], cam.pan[1]);
      gl.uniform1f(floorLoc.strength, SHADOW_STRENGTH); gl.activeTexture(gl.TEXTURE0); gl.uniform1i(floorLoc.img, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf); gl.enableVertexAttribArray(floorLoc.q); gl.vertexAttribPointer(floorLoc.q, 2, gl.FLOAT, false, 0, 0);
      // (only the background and a room's floor are drawn before them: laid straight on top, as a floor's depth so
      // close to theirs can't be told apart; a room's walls come after and cover any shadow behind them)
      // (8.58, item 129) a lot's other storeys, walls and things are drawn by now, and hide a shadow behind them: it's tested
      // against them there, drawn 3 cm nearer than the floor it lies on
      const onLot = lotParts().length > 0, top = opts.lot?.()?.top ?? 1e9;
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); if (!onLot) gl.disable(gl.DEPTH_TEST);
      gl.uniform1f(floorLoc.over, onLot ? 0.03 : 0);
      for (const [k, sh] of made) {
        gl.uniform3f(floorLoc.lies, ...(onLot && shadowLies(k, top) || [0, 0, 0]));
        const pl = places[k] || {x: 0, y: 0, turn: 0};
        gl.uniform4f(floorLoc.place, pl.x || 0, pl.y || 0, Math.cos(pl.turn || 0), Math.sin(pl.turn || 0));
        gl.uniform1f(floorLoc.hsz, sh.half); gl.bindTexture(gl.TEXTURE_2D, sh.tex[0]);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      }
      gl.disableVertexAttribArray(floorLoc.q); gl.depthMask(true); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
      gl.useProgram(prog);
    };
    const drawGround = (open, cam) => {   // (1946) under each tub's own ground, nearly: feet and shoes go a little below the floor
      const {frame, rot, dist, pan} = cam;
      if (!groundProg) { groundProg = program(GROUND_VS, GROUND_FS); groundLoc = {...Object.fromEntries(["frame", "rot", "dist", "mid", "pan", "zr", "holes", "holeAt", "holeBox"].map(n => [n, gl.getUniformLocation(groundProg, n)])), q: gl.getAttribLocation(groundProg, "q")}; }
      gl.useProgram(groundProg); gl.colorMask(false, false, false, false);
      gl.uniform4fv(groundLoc.frame, frame); gl.uniform4f(groundLoc.rot, ...rot); gl.uniform1f(groundLoc.dist, dist); gl.uniform1f(groundLoc.zr, cam.zr); gl.uniform2f(groundLoc.pan, pan[0], pan[1]);
      gl.uniform1i(groundLoc.holes, open.n); gl.uniform4fv(groundLoc.holeAt, open.at); gl.uniform4fv(groundLoc.holeBox, open.box);
      gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf); gl.enableVertexAttribArray(groundLoc.q); gl.vertexAttribPointer(groundLoc.q, 2, gl.FLOAT, false, 0, 0);
      for (let i = 0; i < open.n; i++) {
        const z = open.z[i] - 0.02;
        if (frame[1] - dist * rot[3] < z + 0.05) continue;   // (seen from below it, it would hide everything)
        gl.uniform3f(groundLoc.mid, open.at[4 * i], open.at[4 * i + 1], z); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      }
      gl.disableVertexAttribArray(groundLoc.q); gl.colorMask(true, true, true, true); gl.useProgram(prog);
    };
    const express = (weights, actor) => {
      dirtyShadow(actor);
      for (const rig of rigs) {
        if (rig.pt.actor !== actor) continue;
        const w = rig.names.map((nm, k) => weights && /^(faceblends|topteethblends|botteethblends|[dlfwk]ufaceblends|chairlivingindents|blend_waterripple|foamblendshapes)$/.test(rig.groups[k]) ? weights[nm] || 0 : 0);
        const p = rig.base.slice();
        if (weights) for (let v = 0; v < p.length / 3; v++) for (let k = 0; k < 4; k++) {
          const f = w[rig.idx[4 * v + k]];
          if (f) for (let c = 0; c < 3; c++) p[3 * v + c] += f * rig.d[12 * v + 3 * k + c];
        }
        rig.pt.src = p;
        const held = rig.pt.skin && lastBones[rig.pt.actor];
        if (rig.pt.gpu) { if (!gl.isContextLost()) { gl.bindBuffer(gl.ARRAY_BUFFER, rig.pt.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, p); } }   // (the card poses it)
        else if (held) pose(rig.pt, held);
        else if (!gl.isContextLost()) { rig.pt.out = rig.pt.nout = null; gl.bindBuffer(gl.ARRAY_BUFFER, rig.pt.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, p); }
        if (rig.dn) {
          const N = rig.pt.nout = rig.pt.nor.slice();
          for (let v = 0; v < N.length / 3; v++) for (let k = 0; k < 4; k++) {
            const f = w[rig.idx[4 * v + k]];
            if (f) for (let c = 0; c < 3; c++) N[3 * v + c] += f * rig.dn[12 * v + 3 * k + c];
          }
          if (!gl.isContextLost()) { gl.bindBuffer(gl.ARRAY_BUFFER, rig.pt.n); gl.bufferSubData(gl.ARRAY_BUFFER, 0, N); }
        }
      }
    };
    const placed = (p, actor) => {
      const pl = places[actor] || {x: 0, y: 0, turn: 0}, c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0);
      return [c * p[0] - sn * p[1] + (pl.x || 0), sn * p[0] + c * p[1] + (pl.y || 0), p[2] + (pl.z || 0)];
    };
    const project = (p, actor = 0) => {
      const k = view.camera; if (!k) return null;
      const w = placed(p, actor), x = w[0] - k.cx - k.px, y = w[1] - k.py, z = w[2] - k.cz;
      const cy = Math.cos(k.yaw), sy = Math.sin(k.yaw), ct = Math.cos(k.tilt), st = Math.sin(k.tilt);
      const qx = x * cy - y * sy, y1 = x * sy + y * cy, qy = y1 * ct - z * st, qz = y1 * st + z * ct, depth = k.dist - qy;
      const nx = -qx * k.s / depth, ny = qz * k.s * k.asp / depth;
      return {x: (nx + 1) / 2 * (canvas.clientWidth || canvas.width), y: (1 - ny) / 2 * (canvas.clientHeight || canvas.height), depth};   // (1.05: a view off the page, as music videos draw in, in its own pixels)
    };
    const unproject = (dx, dy, depth, actor = 0) => {
      const k = view.camera; if (!k) return [0, 0, 0];
      const ndx = 2 * dx / canvas.clientWidth, ndy = -2 * dy / canvas.clientHeight;
      const qx = -ndx * depth / k.s, qz = ndy * depth / (k.s * k.asp);
      const cy = Math.cos(k.yaw), sy = Math.sin(k.yaw), ct = Math.cos(k.tilt), st = Math.sin(k.tilt);
      const y1 = qz * st, z = qz * ct, x = qx * cy + y1 * sy, y = -qx * sy + y1 * cy;
      const pl = places[actor] || {turn: 0}, c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0);
      return [c * x + sn * y, -sn * x + c * y, z];
    };
    // (plan 202) what's drawn at (px, py) of the picture, by its own shape: {actor, at: the point on it, in the scene},
    // the nearest, or null. With nothing just there, one within a few pixels (HIT_NEAR): a wrist, a chair's leg. The
    // room or lot behind isn't counted, nor anyone hidden or still arriving.
    const HIT_NEAR = [[0, 0], [5, 0], [-5, 0], [0, 5], [0, -5], [4, 4], [-4, 4], [4, -4], [-4, -4]];
    const posedOf = pt => {
      if (!pt.gpu || !pt.mats) return pt.out || pt.src || pt.pos;
      const P = pt.src || pt.pos, sk = pt.skin, m = pt.mats, out = new Float32Array(P.length);   // (as the graphics card poses it)
      for (let i = 0, k = 0; i < P.length; i += 3, k += 4) {
        let tot = 0;
        for (let j = 0; j < 4; j++) {
          const w = sk.w[k + j], b = sk.idx[k + j], o = 12 * b;
          if (!w || !pt.have[b]) continue;
          tot += w;
          for (let c = 0; c < 3; c++) out[i + c] += w * (m[o + 4 * c] * P[i] + m[o + 4 * c + 1] * P[i + 1] + m[o + 4 * c + 2] * P[i + 2] + m[o + 4 * c + 3]);
        }
        for (let c = 0; c < 3; c++) out[i + c] = tot > 0 ? out[i + c] / tot : P[i + c];
      }
      return out;
    };
    const used = new Set();   // (the pieces someone's using: a tub's water bubbles then, its parts marked "used" shown in place of the "idle" ones)
    const asked = pt => !pt.when || (pt.when === "used") === used.has(pt.actor);
    const shown = pt => !pt.under && asked(pt) && !hiddenOf(pt.actor) && !arriving.has(pt.actor);
    const hit = (px, py) => {
      const best = HIT_NEAR.map(() => null), near = HIT_NEAR.map(() => 1e9);
      if (!view.camera) return null;
      for (const pt of parts) {
        if (!shown(pt)) continue;
        const P = posedOf(pt), n = P.length / 3, X = new Float32Array(n), Y = new Float32Array(n), D = new Float32Array(n);
        for (let i = 0; i < n; i++) { const q = project([P[3 * i], P[3 * i + 1], P[3 * i + 2]], pt.actor); X[i] = q.x - px; Y[i] = q.y - py; D[i] = q.depth; }
        for (let t = 0; t + 2 < pt.count; t += 3) {
          const a = pt.tri[t], b = pt.tri[t + 1], c = pt.tri[t + 2];
          if (D[a] < 0.05 || D[b] < 0.05 || D[c] < 0.05) continue;
          if (Math.min(X[a], X[b], X[c]) > 5 || Math.max(X[a], X[b], X[c]) < -5 || Math.min(Y[a], Y[b], Y[c]) > 5 || Math.max(Y[a], Y[b], Y[c]) < -5) continue;
          HIT_NEAR.forEach(([ox, oy], n) => {
            if (n && best[0]) return;
            const xa = X[a] - ox, ya = Y[a] - oy, xb = X[b] - ox, yb = Y[b] - oy, xc = X[c] - ox, yc = Y[c] - oy;
            let wa = xb * yc - xc * yb, wb = xc * ya - xa * yc, wc = xa * yb - xb * ya;
            const all = wa + wb + wc;
            if (!all || wa * all < 0 || wb * all < 0 || wc * all < 0) return;
            wa /= all * D[a]; wb /= all * D[b]; wc /= all * D[c];
            const d = 1 / (wa + wb + wc);
            if (d < near[n]) { near[n] = d; best[n] = {actor: pt.actor, at: placed([0, 1, 2].map(k => d * (wa * P[3 * a + k] + wb * P[3 * b + k] + wc * P[3 * c + k])), pt.actor)}; }
          });
        }
      }
      return best.find(Boolean) || null;
    };
    const drawnNow = actor => parts.some(pt => pt.actor === actor && shown(pt));   // (has it a shape to be clicked by?)
    // (step 4) one Sim or piece added, taken away or swapped without making the rest again: its own parts, textures
    // and blend shapes only; the framing stays as it was (the camera is the player's)
    const freeParts = list => { for (const pt of list) pt.gone = true; if (gl.isContextLost()) return; for (const pt of list) { for (const b of [pt.p, pt.t, pt.n, pt.i, pt.bi, pt.bw]) if (b) gl.deleteBuffer(b); for (const t of [pt.tex, pt.eyeTex, pt.topTex, pt.terrTex?.detail, ...(pt.terrTex?.paints || []).flat()]) if (t) gl.deleteTexture(t); }
      // (1044: a slot left on with its buffer gone made the card refuse every drawing after it till the next one that filled it, the backdrop first)
      for (let i = 0, n = gl.getParameter(gl.MAX_VERTEX_ATTRIBS); i < n; i++) gl.disableVertexAttribArray(i); };
    const addStage = (stg, place, k = count, hold = true) => {   // (hold: a new Sim waits until they're whole; one changing clothes stays in view)
      const got = partsOf(stg, k);
      parts.push(...got); order();
      rigs.push(...got.filter(pt => pt.morph).map(rigOf));
      places[k] = place; count = Math.max(count, k + 1); lastBones[k] = undefined;
      texAll(got, hold).then(() => { if (!closed) view.onStageReady?.(k); });
      return k;
    };
    const dropStage = k => {
      freeShadow(k); arriving.delete(k);
      const gone = parts.filter(pt => pt.actor === k);
      parts = parts.filter(pt => pt.actor !== k); rigs = rigs.filter(r => r.pt.actor !== k);
      lastBones[k] = undefined; places[k] = undefined;
      freeParts(gone);
    };
    const swapStage = (k, stg, place) => { dropStage(k); addStage(stg, place, k, false); };
    // (0.30) where an actor's eyes look: x towards the Sim's own left, y up, each -1 to 1 (the furthest the iris goes
    // inside its opening, eyeAxes)
    const gaze = (actor, x = 0, y = 0) => {
      const cl = v => Math.max(-1, Math.min(1, +v || 0));
      for (const pt of parts) if (pt.actor === actor && pt.eyeAxes) { const L = pt.eyeAxes.left, U = pt.eyeAxes.up; pt.eyeOff = [cl(x) * L[0] + cl(y) * U[0], cl(x) * L[1] + cl(y) * U[1]]; }
    };
    // (1.06 review) usual: the usual lens's distance (lens puts it back); clock: the time moving textures are drawn at,
    // in seconds (a video sets each frame's; null, the clock on the wall)
    const view = {yaw: 0, tilt: 0, zoom: 1, lift: 0, pan: [0, 0], usual: DIST, clock: null, range, gl, poseActor, centre, express, gaze, project, unproject, hit, drawnNow, used, placed, places, webgl2: true,
      addStage, dropStage, swapStage,
      frame: {s, cx, cz}, setLights, setLamps, gpuSkin: gpu,
      // (0.72) the camera's distance from what it looks at (m): Create-a-Sim's face camera is 0.67 m away, against the
      // portrait camera's 3.39 m (a closer camera, so more perspective); null puts the usual one back. Things are
      // drawn bigger as the camera comes closer, so the caller sets the zoom it wants after.
      lens(d) { const want = d > 0.2 && d < 20 ? d : DIST; if (want !== dist) { dist = want; view.frame.dist = want === DIST ? undefined : want; } return dist; },
      draw(yaw, tilt = 0, zoom = 1, lift = 0, pan = view.pan) {
        Object.assign(view, {yaw, tilt, zoom, lift, pan});
        if (gl.isContextLost() || closed) return;
        gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);   // (the size the browser actually gave) gl.clearColor(0.122, 0.137, 0.157, 1);
        gl.enable(gl.DEPTH_TEST); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        drawBackdrop();
        // (13d) a lot to walk round (opts.wide): zoomed out, the camera steps back instead of widening its lens (so
        // nearby things aren't blown up), the picture the same size at what it looks at, and the lot drawn as far as
        // 60 m past that rather than 8 m; Sims and rooms as before
        const wide = !!opts.wide?.(), dEff = wide ? Math.min(80, Math.max(dist, dist / zoom)) : dist, sEff = s * zoom * dEff / dist, zr = wide ? 1 / (dEff + 60) : 0.125;
        gl.uniform4fv(loc.frame, [cx, cz + lift, sEff, canvas.width / canvas.height]);
        view.camera = {cx, cz: cz + lift, px: pan[0], py: pan[1], base: [cx, cz], s: sEff, asp: canvas.width / canvas.height, dist: dEff, yaw, tilt};
        gl.uniform2f(loc.pan, pan[0], pan[1]); gl.uniform1f(loc.dist, dEff); gl.uniform1f(loc.zr, zr);
        gl.uniform3fv(loc.L, lightsFor(yaw, tilt)); gl.uniform3fv(loc.K, lightK);
        gl.uniform4fv(loc.PL, lamps.at); gl.uniform3fv(loc.PC, lamps.colour); gl.uniform1i(loc.pn, lamps.n);
        gl.uniform4f(loc.rot, Math.cos(yaw), Math.sin(yaw), Math.cos(tilt), Math.sin(tilt));
        gl.activeTexture(gl.TEXTURE0); gl.uniform1i(loc.tex, 0);
        // (13d) a lot's walls, roofs and floors as the scene asks (opts.lot: {walls: "", "cut" or "down", top: the
        // highest height shown, or null}); everything else drawn whole
        const lv = opts.lot?.() || null;
        const clipOf = pt => {
          if (!pt.under || !lv || pt.ground) return [0, 1e9, 0];
          const top = lv.top ?? 1e9;
          if (pt.roof) return [lv.walls || lv.top != null ? 3 : 0, top, 0];
          if (pt.wall) return [lv.walls === "cut" ? 1 : lv.walls === "down" ? 2 : 0, top, WALL_LOW];
          return [0, top, 0];
        };
        // the floor left out under each sunken hot tub, where it stands now: the first 8
        const open = {n: 0, at: new Float32Array(32), box: new Float32Array(32), z: new Float32Array(8), deck: new Float32Array(8)};
        for (const [holes, pl] of [...parts.filter(pt => pt.holes && !hiddenOf(pt.actor)).map(pt => [pt.holes, places[pt.actor] || {}]), ...(opts.gaps?.() || [])]) {
          const c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0);
          for (const [x, y, z, turn, ...box] of holes) {
            if (open.n > 7) break;
            const w = (pl.turn || 0) + turn;
            open.at.set([c * x - sn * y + (pl.x || 0), sn * x + c * y + (pl.y || 0), Math.cos(w), Math.sin(w)], 4 * open.n);
            open.box.set(box.slice(0, 4), 4 * open.n); open.deck[open.n] = box[4] || 0; open.z[open.n++] = z + (pl.z || 0);
          }
        }
        gl.uniform4fv(loc.holeAt, open.at); gl.uniform4fv(loc.holeBox, open.box); gl.uniform1fv(loc.holeZ, open.z); gl.uniform1fv(loc.holeDeck, open.deck);
        const drawPart = (pt, ghost) => {
          gl.uniform1i(loc.holes, pt.under && pt.opens ? open.n : 0);
          const pl = places[pt.actor] || {x: 0, y: 0, turn: 0};
          gl.uniform4f(loc.uvx, ...uvAt(pt.uvanim, view.clock ?? performance.now() / 1000));
          gl.uniform4f(loc.clip, ...clipOf(pt), 0);
          gl.uniform4f(loc.place, pl.x || 0, pl.y || 0, Math.cos(pl.turn || 0), Math.sin(pl.turn || 0)); gl.uniform1f(loc.lift, pl.z || 0);
          gl.bindTexture(gl.TEXTURE_2D, pt.tex);
          if (pt.eyeTex && pt.topTex) {
            gl.uniform1i(loc.eyes, 1);
            gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, pt.eyeTex); gl.uniform1i(loc.eyeTex, 1);
            gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, pt.topTex); gl.uniform1i(loc.topTex, 2);
            gl.activeTexture(gl.TEXTURE0);
            gl.uniform2f(loc.eyeOff, pt.eyeOff[0], pt.eyeOff[1]);
          } else gl.uniform1i(loc.eyes, 0);
          gl.uniform1f(loc.gain, pt.light);
          gl.uniform1f(loc.snow, pt.under && !pt.wall ? [0, 0.5, 0.9][wx.ground] : 0);   // (snow lies on the lot, not on Sims)
          for (const [a, b, size] of [[loc.p, pt.p, 3], [loc.t, pt.t, 2], [loc.n, pt.n, 3]]) {
            gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, size, gl.FLOAT, false, 0, 0);
          }
          if (pt.gpu && pt.mats) {
            gl.uniform1i(loc.skinned, 1); gl.uniform4fv(loc.B, pt.mats); gl.uniform1fv(loc.H, pt.have);
            gl.bindBuffer(gl.ARRAY_BUFFER, pt.bi); gl.enableVertexAttribArray(loc.bi); gl.vertexAttribPointer(loc.bi, 4, gl.UNSIGNED_BYTE, false, 0, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, pt.bw); gl.enableVertexAttribArray(loc.bw); gl.vertexAttribPointer(loc.bw, 4, gl.FLOAT, false, 0, 0);
          } else {
            gl.uniform1i(loc.skinned, 0);
            if (loc.bi >= 0) gl.disableVertexAttribArray(loc.bi);
            if (loc.bw >= 0) gl.disableVertexAttribArray(loc.bw);
          }
          gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pt.i);
          if (pt.terr) {   // (0.87) a lot's ground: its base and detail, then each paint layer over it by its blend map
            const T = pt.terrTex, bind = (u, tx) => { gl.activeTexture(gl.TEXTURE0 + u); gl.bindTexture(gl.TEXTURE_2D, tx); };
            gl.uniform2f(loc.trep, pt.terr.rep[0], pt.terr.rep[1]); gl.uniform2f(loc.tmap, ...(pt.terr.map || [1, 1]));
            gl.uniform1i(loc.eyeTex, 1); gl.uniform1i(loc.topTex, 2);
            bind(1, T?.detail || blankTex()); bind(2, blankTex()); gl.uniform1f(loc.tdet, T?.detail ? 1 : 0); bind(0, pt.tex);
            gl.uniform1i(loc.terr, 1);
            gl.drawElements(gl.TRIANGLES, pt.count, pt.type, 0);
            if (T) {
              gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthFunc(gl.LEQUAL); gl.depthMask(false);
              gl.uniform1i(loc.terr, 2);
              for (const [c, d, a] of T.paints) {
                if (!c || !a) continue;
                bind(0, c); bind(1, d || blankTex()); bind(2, a); gl.uniform1f(loc.tdet, d ? 1 : 0);
                gl.drawElements(gl.TRIANGLES, pt.count, pt.type, 0);
              }
              gl.disable(gl.BLEND); gl.depthFunc(gl.LESS); gl.depthMask(true);
            }
            gl.uniform1i(loc.terr, 0); gl.activeTexture(gl.TEXTURE0);
            return;
          }
          // hair and see-through layers exactly as f3dView draws them (solid base, alpha-tested parts, blended layers)
          const solid = pt.kind === "hair" ? Math.min(pt.solid ?? 0, pt.count) : pt.count;
          if (pt.kind === "hair") { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(-1, -2); } else gl.disable(gl.POLYGON_OFFSET_FILL);
          gl.uniform1f(loc.cut, pt.cutAt); gl.uniform1f(loc.blend, 0.0);   // (cutAt: a lot's stand-in fences, see-through where their picture is)
          if (pt.under && pt.oneside) { gl.enable(gl.CULL_FACE); gl.cullFace(gl.FRONT); }   // (a room's walls: not drawn from behind; their triangles turn the other way to the game's)
          if (pt.outside || pt.front) { gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); }
          if (solid) gl.drawElements(gl.TRIANGLES, solid, pt.type, 0);
          if (pt.outside || pt.front || (pt.under && pt.oneside)) gl.disable(gl.CULL_FACE);
          const tested = pt.kind === "hair" ? pt.tested || [] : [];
          for (const [start, count, test] of tested) { gl.uniform1f(loc.cut, test / 255); gl.drawElements(gl.TRIANGLES, count, pt.type, start * pt.size); }
          const done = tested.reduce((m, [start, count]) => Math.max(m, start + count), solid);
          if (done < pt.count) {
            const layers = pt.layers?.length ? pt.layers : [[done, pt.count - done, pt.solid == null ? 127 : 0]];
            gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
            gl.uniform1f(loc.blend, 1.0); gl.enable(gl.CULL_FACE);
            const sides = pt.oneside ? [gl.BACK] : [gl.FRONT, gl.BACK];
            for (const [start, count, test, depth] of layers) for (const side of sides) {
              gl.depthMask(!!depth && !ghost); gl.uniform1f(loc.cut, (test || 0) / 255); gl.cullFace(side);
              gl.drawElements(gl.TRIANGLES, count, pt.type, start * pt.size);
            }
            gl.depthMask(!ghost); gl.disable(gl.CULL_FACE); if (!ghost) gl.disable(gl.BLEND);
          }
        };
        // everyone solid first, as before; then each ghost: its nearest surfaces into the depth only, then drawn
        // over them see-through, so a ghost shows the room behind it but not its own insides
        gl.uniform4f(loc.ghost, 0, 0, 0, 0);
        // a room's floor first, then the shadows on it, then its walls, then everyone and everything else
        for (const pt of parts) if (pt.tex && pt.under && !pt.oneside) drawPart(pt, false);
        drawShadows({frame: [cx, cz + lift, sEff, canvas.width / canvas.height], rot: [Math.cos(yaw), Math.sin(yaw), Math.cos(tilt), Math.sin(tilt)], dist: dEff, zr, pan});
        for (const pt of parts) if (pt.tex && pt.under && pt.oneside) drawPart(pt, false);
        if (open.n && !parts.some(pt => pt.under)) drawGround(open, {frame: [cx, cz + lift, sEff, canvas.width / canvas.height], rot: [Math.cos(yaw), Math.sin(yaw), Math.cos(tilt), Math.sin(tilt)], dist: dEff, zr, pan});
        const ghosts = new Map();
        for (const pt of parts) {
          if (!pt.tex || pt.under || hiddenOf(pt.actor) || arriving.has(pt.actor) || !asked(pt)) continue;
          const g = ghostOf(pt.actor);
          if (g) (ghosts.get(pt.actor) || ghosts.set(pt.actor, [g, []]).get(pt.actor))[1].push(pt);
          else drawPart(pt, false);
        }
        for (const [g, list] of ghosts.values()) {
          gl.colorMask(false, false, false, false);
          for (const pt of list) drawPart(pt, false);
          gl.colorMask(true, true, true, true);
          gl.depthFunc(gl.LEQUAL); gl.depthMask(false);
          gl.uniform4f(loc.ghost, g[0], g[1], g[2], GHOST_ALPHA);
          for (const pt of list) { gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); drawPart(pt, true); }
          gl.uniform4f(loc.ghost, 0, 0, 0, 0);
          gl.disable(gl.BLEND); gl.depthMask(true); gl.depthFunc(gl.LESS);
        }
        gl.disable(gl.POLYGON_OFFSET_FILL);
        drawWeather(view.clock ?? performance.now() / 1000);
      },
      whole: say => new Promise(ok => { if (closed || !come.left) return ok(); come.say = say || null; come.done.push(ok); }),
      setWeather, weather: () => ({fall: wx.fall, amount: wx.amount, ground: wx.ground}),
      close() {
        closed = true; clearTimeout(deadTimer); come.say = null; come.done.splice(0).forEach(f => f());
        freeParts(parts);
        gl.getExtension("WEBGL_lose_context")?.loseContext();
      }};
    textures();
    // a graphics card reset: everything back as it was (7.80's rule); taken away for good: whoever showed it makes it
    // again (7.81's onDead, with f3dRevive's limit of a few a minute)
    canvas.addEventListener("webglcontextlost", e => {
      if (closed) return;
      e.preventDefault();
      clearTimeout(deadTimer);
      deadTimer = setTimeout(() => { if (!closed && gl.isContextLost() && f3dRevive()) view.onDead?.(); }, F3D_DEAD_WAIT);
    });
    canvas.addEventListener("webglcontextrestored", () => {
      clearTimeout(deadTimer);
      if (closed) return;
      setup();
      for (const pt of parts) { toCard(pt); pt.tex = pt.eyeTex = pt.topTex = pt.terrTex = null; pt.eyeAxes = null; } blank = null;   // (0.30: the eye layers too, made again with the face's)
      textures();
      view.draw(view.yaw, view.tilt, view.zoom, view.lift, view.pan);
      view.onRestore?.();
    });
    void waiting;
    return view;
  }
  // can this window draw with WebGL 2? (asked once, on a throwaway canvas that's let go straight away)
  let able = null;
  S3View.able = () => {
    if (able === null) {
      const c = document.createElement("canvas"), gl = c.getContext("webgl2");
      able = !!gl;
      gl?.getExtension("WEBGL_lose_context")?.loseContext();
    }
    return able;
  };
  S3View.WALL_LOW = WALL_LOW;
  window.S3View = S3View;
})();
