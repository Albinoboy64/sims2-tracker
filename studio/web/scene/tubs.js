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
  // (1823) one whose pose in it couldn't be read, so they stand instead: seen to once the furniture's here, as a saved scene's comes after its Sims
  function upFromLost(a) {
    const {it, z} = a.lostSeat || {}, sink = it?.stage?.sink;
    delete a.lostSeat;
    if (sink && !a.rec.seat && a.rec.place.z === z && Math.abs((z || 0) - pieceUp(it)) < 0.002) putUp(a.rec, z - sink);
  }
  // who's sat down before a change, and after it each who isn't in a sunken tub any more, or whose tub has been made a sunken one or a
  // raised one, put at the height they should be (into one from another seat, they were put down in it as they sat)
  const inTubs = () => S.scene.sims.filter(r => r.seat).map(r => ({r, z: r.place.z, sink: sinkOf(r), it: S.items[r.seat.item]}));
  function outOfTubs(was) {
    const moved = was.filter(w => sinkOf(w.r) !== w.sink && w.r.place.z === w.z && S.scene.sims.includes(w.r) && (w.sink || S.items[w.r.seat?.item] === w.it));
    for (const w of moved) putUp(w.r, (w.z || 0) - w.sink + sinkOf(w.r));
    if (moved.length) draw();
  }
  // (1822) one that's hidden with Sims still in it: its floor stays open, or it would close over them
  const hiddenTubs = () => S.items.filter((it, n) => it.stage?.holes && it.rec.hidden && onPiece(n).length).map(it => [it.stage.holes, it.rec.place]);
  // the ground a lot's own sunken tubs take up, near this height, for finding a clear place: what's drawn of one is too low to be met at the knee
  function lotTubs(z) {
    const pl = S.room?.stage && S.view?.places?.[S.room.slot];
    return !pl ? [] : (S.room.stage.holes || []).filter(h => Math.abs(h[2] - z) < 1.5).map(([x, y, , turn, ...box]) => {
      const [at] = turnedBox({x: pl.x || 0, y: pl.y || 0, turn: pl.turn}, [x, y, x, y]);
      return turnedBox({x: at[0], y: at[1], turn: (pl.turn || 0) + turn}, box);
    });
  }
