  // ---------------------------------------------------------------- sunken hot tubs
  // A sunken tub's seats are below the floor, and the soaks and the interactions in one are made at the raised tub's height, so its stage
  // says how far down a Sim in it goes ("sink", studio_server.sunken_tub; pieceUp adds it as they sit down). However they leave it, they
  // come up again by as much, or they'd stand with only their head above the floor. The floor left out under it is s3view.js's ("holes").
  const sinkOf = r => S.items[r.seat?.item]?.stage?.sink || 0;
  // up out of the one they're in, as they stand up (nobody raised or lowered by hand since)
  function upFrom(r) {
    const it = S.items[r.seat?.item];
    if (sinkOf(r) && Math.abs((r.place.z || 0) - pieceUp(it)) < 0.002) putUp(r, r.place.z - sinkOf(r));
  }
  // who's in one before a change, and after it each who isn't any more (or whose tub is another style now) put at the height they should be
  const inTubs = () => S.scene.sims.filter(sinkOf).map(r => ({r, z: r.place.z, sink: sinkOf(r)}));
  function outOfTubs(was) {
    const moved = was.filter(w => sinkOf(w.r) !== w.sink && w.r.place.z === w.z && S.scene.sims.includes(w.r));
    for (const w of moved) putUp(w.r, w.z - w.sink + sinkOf(w.r));
    if (moved.length) draw();
  }
