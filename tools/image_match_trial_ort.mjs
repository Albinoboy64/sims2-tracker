// Helper for tools/image_match_trial.py: runs an ONNX image model with the same ONNX Runtime Web that Studio's page
// uses (studio/vendor/onnx, WebAssembly), so the times are close to what the page would see.
//
// node tools/image_match_trial_ort.mjs <model.onnx> <input.bin> <count> <output.bin> [threads]
//   input.bin: <count> images as float32 1x3x224x224 each, one after another (already normalised).
//   output.bin: the first token of the model's first output for each image, float32, one after another.
// Prints one line of JSON: {"dim": ..., "load_ms": ..., "per_image_ms": [...], "input": ..., "output": ...}.

import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const vendor = join(here, "..", "studio", "vendor", "onnx");
const ort = await import(pathToFileURL(join(vendor, "ort.wasm.min.mjs")).href);

const [modelPath, inputPath, countText, outputPath, threadsText] = process.argv.slice(2);
const count = Number(countText);
ort.env.wasm.numThreads = Number(threadsText || 1);   // Studio's page uses 1 (its policy allows no workers)
ort.env.wasm.proxy = false;
ort.env.wasm.wasmPaths = pathToFileURL(vendor + "/").href;

const started = performance.now();
const session = await ort.InferenceSession.create(readFileSync(modelPath), { executionProviders: ["wasm"] });
const loadMs = performance.now() - started;

const size = 3 * 224 * 224;
const all = new Float32Array(readFileSync(inputPath).buffer.slice(0));
let dim = 0;
let out = null;
const times = [];
for (let i = 0; i < count; i++) {
  const input = new ort.Tensor("float32", all.subarray(i * size, (i + 1) * size), [1, 3, 224, 224]);
  const t = performance.now();
  const result = await session.run({ [session.inputNames[0]]: input });
  times.push(performance.now() - t);
  const first = result[session.outputNames[0]];
  // (1, tokens, dim): take the first token; (1, dim): as it is.
  dim = first.dims[first.dims.length - 1];
  if (!out) out = new Float32Array(count * dim);
  out.set(first.data.subarray(0, dim), i * dim);
}
writeFileSync(outputPath, Buffer.from(out.buffer));
console.log(JSON.stringify({
  dim, load_ms: loadMs, per_image_ms: times, input: session.inputNames[0], output: session.outputNames[0],
  rss_mb: Math.round(process.memoryUsage().rss / 1048576),
}));
