/* Sims 2 Tracker Studio (audit of 8.47, item 49): ONNX Runtime Web's models in a worker, so comparing a picture (Find
   online's SigLIP 2, the face recogniser) runs off the page: Stop answers and the window goes on drawing meanwhile.
   Served with the workers' own policy, as mpworker.js is (it can talk only to this tracker).
   Messages in: {id, op: "init", model} (an address on this tracker) then {id, op: "run", data (a Float32Array, handed
   over), dims}. Out: {id, err} or {id, ok} or {id, out}: the model's first output. */
"use strict";
let ort = null, session = null;
async function start(model) {
  ort = await import("/studio/lib/ort.wasm.min.mjs");
  ort.env.wasm.numThreads = 1; ort.env.wasm.proxy = false;
  ort.env.wasm.wasmPaths = {mjs: "/studio/lib/ort-wasm-simd-threaded.mjs", wasm: "/studio/lib/ort-wasm-simd-threaded.wasm"};
  const r = await fetch(model);
  if (!r.ok) throw new Error("the model's files are missing or changed");
  session = await ort.InferenceSession.create(new Uint8Array(await r.arrayBuffer()), {executionProviders: ["wasm"]});
}
let turn = Promise.resolve();   // (one at a time: the model can't take two pictures at once)
onmessage = e => { turn = turn.then(() => answer(e.data || {})); };
async function answer({id, op, model, data, dims}) {
  try {
    if (op === "init") { await start(model); return postMessage({id, ok: true}); }
    if (op === "run") {
      const got = await session.run({[session.inputNames[0]]: new ort.Tensor("float32", data, dims)});
      const out = Float32Array.from(got[session.outputNames[0]].data);
      return postMessage({id, out}, [out.buffer]);
    }
    postMessage({id, err: "unknown request"});
  } catch (err) { postMessage({id, err: String(err?.message || err)}); }
}
