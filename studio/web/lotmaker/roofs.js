  // ---------------------------------------------------------------- sheds and mansards on the plan (8.45)
  // A part of lotmaker.js. A shed slopes up across its shorter side to one long high edge, which can only be at the back
  // or front of a roof wider than it's deep, and at the left or right of one deeper than it's wide (lotwalls.gable_ends).
  const SHED_SHAPES = [["shed", "Shed, high at the back or left"], ["shed2", "Shed, high at the front or right"],
                       ["hipshed", "Shed with sloping ends, high at the back or left"], ["hipshed2", "Shed with sloping ends, high at the front or right"],
                       ["mansard", "Mansard: steep sides, flat top"]];
  const MANSARD_LEAST = 7;   // (lotwalls.MANSARD_LEAST: the game makes one only from 7 tiles each way)
  ROOF_SHAPES.push(...SHED_SHAPES);
  const newRoof = shape => SHED_SHAPES.some(x => x[0] === shape);
  const roofFits = ([x0, y0, x1, y1, shape]) => shape !== "mansard" || Math.min(x1 - x0, y1 - y0) + 1 >= MANSARD_LEAST;
  const roofShapes = r => ROOF_SHAPES.map(x => x[0]).filter(s => roofFits([...r.slice(0, 4), s]));   // (what R goes round)
  function shedLines([x0, y0, x1, y1, shape]) {   // (the lines drawn on the plan's tiles, [from, to, heavy])
    const A = [x0, y0], B = [x1 + 1, y1 + 1], w = B[0] - A[0], h = B[1] - A[1];
    if (shape === "mansard") {
      const a = [x0 + 3, y0 + 3], b = [B[0] - 3, B[1] - 3];
      return [[a, [b[0], a[1]]], [[b[0], a[1]], b], [b, [a[0], b[1]]], [[a[0], b[1]], a], [A, a], [[B[0], A[1]], [b[0], a[1]]], [B, b], [[A[0], B[1]], [a[0], b[1]]]];
    }
    const across = w > h, second = shape.endsWith("2"), len = across ? w : h, deep = across ? h : w;
    const at = (along, up) => across ? [A[0] + along, second ? A[1] + up : B[1] - up] : [second ? A[0] + up : B[0] - up, A[1] + along];   // (up: tiles from the low edge)
    if (!shape.startsWith("hip")) return [[at(0, deep), at(len, deep), true]];
    const n = Math.min(deep, len / 2);
    return [[at(0, deep), at(len, deep), true], [at(0, 0), at(n, n)], [at(len, 0), at(len - n, n)], ...(n < deep ? [[at(n, n), at(n, deep)]] : [])];
  }
