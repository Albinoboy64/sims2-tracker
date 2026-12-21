/* ================= One way to work every 3D view (8.37, item 52) ================= */
/* Faces, Scene, the map, Make for the game's preview and the Lot maker's 3D view all work the same way: drag to turn
   and tilt, the wheel and + and − zoom by one step, the arrow keys turn (left and right) and tilt (up and down), Home
   goes back to the starting view and F fits what's shown. Each view gives these functions its own turn, tilt, zoom,
   reset and fit, and shows VIEW_HINT under it. The map is flat, so it has its own line: there the arrows move it. */
const VIEW_HINT = "Drag to turn and tilt · wheel or + − to zoom · arrows turn · Home resets · F fits";
const VIEW_STEP = 1.15;   // (one zoom step, the wheel's and + and −'s alike)
/* A key on a 3D view: true when it was the view's. v: {turn(a), tilt(a), zoom(f), reset(), fit()} (fit defaults to
   reset). Shortcuts with Ctrl, Alt or Cmd are left to whatever else has them. */
function viewKey(e, v) {
  if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return false;
  const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  const go = {ArrowLeft: () => v.turn(-0.15), ArrowRight: () => v.turn(0.15), ArrowUp: () => v.tilt(-0.08), ArrowDown: () => v.tilt(0.08),
              "+": () => v.zoom(VIEW_STEP), "=": () => v.zoom(VIEW_STEP), "-": () => v.zoom(1 / VIEW_STEP), "_": () => v.zoom(1 / VIEW_STEP),
              Home: () => v.reset(), f: () => (v.fit || v.reset)()}[k];
  if (!go) return false;
  e.preventDefault(); go();
  return true;
}
/* The wheel on a 3D view: one zoom step a turn of it (a sideways scroll isn't a zoom). */
function viewWheel(e, v) {
  if (!e.deltaY || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
  e.preventDefault();
  v.zoom(e.deltaY < 0 ? VIEW_STEP : 1 / VIEW_STEP);
}
/* Drag, wheel and keys on one canvas, for a view with no controls of its own. The canvas becomes a Tab stop. */
function viewControls(cv, v) {
  let from = null;
  cv.tabIndex = 0;
  cv.addEventListener("pointerdown", e => {
    if (e.button !== 0) return;
    from = [e.clientX, e.clientY]; v.start?.();
    try { cv.setPointerCapture(e.pointerId); } catch (_) { /* (no such pointer) */ }
  });
  cv.addEventListener("pointermove", e => {
    if (!from) return;
    v.turn((e.clientX - from[0]) * 0.01); v.tilt((e.clientY - from[1]) * 0.006);
    from = [e.clientX, e.clientY];
  });
  const stop = () => { from = null; };
  cv.addEventListener("pointerup", stop); cv.addEventListener("pointercancel", stop);
  cv.addEventListener("wheel", e => viewWheel(e, v), {passive: false});
  cv.addEventListener("keydown", e => { if (viewKey(e, v)) { v.start?.(); e.stopPropagation(); } });
}
