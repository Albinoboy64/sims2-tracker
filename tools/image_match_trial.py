"""A small trial for brief 6: which image model best ranks Mod The Sims hair previews against a crop of a real photo.

Research only, never part of the tracker. It needs numpy, Pillow, torch and timm, which the tracker's own Python
doesn't have (run it with a separate environment), and Node.js for the ONNX model, which runs on Studio's own ONNX
Runtime Web (studio/vendor/onnx) through tools/image_match_trial_ort.mjs.

    <python with torch and timm> -B tools\\image_match_trial.py <trial folder> [--out results.json] [--node node.exe]

The trial folder holds (none of it in the repo):
    dinov2-vits14/dinov2_vits14_pretrain.pth           Meta's DINOv2 ViT-S/14 backbone
    siglip2-b16-224/siglip2_b16_224.npz                Google's SigLIP 2 B/16 at 224 (big_vision checkpoint)
    nomic-embed-vision-v1.5/model.onnx                 Nomic's own ONNX export (and model_quantized.onnx)
    pictures/previews/*                                the preview pictures
    pictures/photos/*                                  the full photos
    pictures/labels.json                               what each picture shows, and where each crop is

labels.json:
    {"previews": {"00.png": {"length": "long", "colours": ["brown"], "head": [x0, y0, x1, y1]},
                  "01.png": {"length": ["short", "long"], ...}},
     "crops": {"c00": {"photo": "photo00.jpg", "box": [x0, y0, x1, y1], "length": "long", "colours": ["blonde"]}}}

"head" is optional: the Sim's head and hair as fractions of the preview, used with --head-crops.

A preview is a sensible match for a crop when it has the same length and shares a colour. For each crop every method
ranks all previews; the score is how often a sensible match is in the top five, against the chance of that with a
random order. Methods: a plain colour histogram (the baseline), each model's picture embedding (cosine similarity),
and each model plus the histogram (the two scores standardised and added)."""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image

SIDE = 224
TOP = 5
HERE = os.path.dirname(os.path.abspath(__file__))


# ---- Pictures ----

def square(img, fill=(128, 128, 128)):
    """Pads a picture to a square (nothing cut off: previews often show several Sims side by side), then 224 px."""
    img = img.convert("RGB")
    w, h = img.size
    side = max(w, h)
    canvas = Image.new("RGB", (side, side), fill)
    canvas.paste(img, ((side - w) // 2, (side - h) // 2))
    return canvas.resize((SIDE, SIDE), Image.BICUBIC)


def load_previews(folder, labels, heads=False):
    """With heads, each preview is cut to its "head" box (fractions of its width and height, drawn by hand), the way
    a Sim-head finder would cut it before comparing."""
    names = sorted(labels["previews"])
    out = []
    for n in names:
        img = Image.open(os.path.join(folder, "previews", n)).convert("RGB")
        if heads:
            w, h = img.size
            x0, y0, x1, y1 = labels["previews"][n]["head"]
            img = img.crop((round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h)))
        out.append(img)
    return names, out


def load_crops(folder, labels):
    names = sorted(labels["crops"])
    out = []
    for n in names:
        c = labels["crops"][n]
        img = Image.open(os.path.join(folder, "photos", c["photo"])).convert("RGB")
        out.append(img.crop(tuple(c["box"])))
    return names, out


def tensor(imgs, mean, std):
    x = np.stack([np.asarray(square(i), dtype=np.float32) / 255.0 for i in imgs])   # N, H, W, 3
    x = (x - np.array(mean, np.float32)) / np.array(std, np.float32)
    return np.ascontiguousarray(x.transpose(0, 3, 1, 2))


def unit(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


# ---- Methods ----

def histogram(imgs):
    """Hue (18) x saturation (3) x value (3) counts on a 64 px copy, as fractions. Compared by intersection."""
    out = []
    for img in imgs:
        hsv = np.asarray(square(img).resize((64, 64)).convert("HSV"), dtype=np.int32)
        h, s, v = hsv[..., 0] * 18 // 256, hsv[..., 1] * 3 // 256, hsv[..., 2] * 3 // 256
        counts = np.bincount((h * 9 + s * 3 + v).ravel(), minlength=162).astype(np.float64)
        out.append(counts / counts.sum())
    return np.array(out)


def histogram_scores(crop_h, prev_h):
    return np.minimum(crop_h[:, None, :], prev_h[None, :, :]).sum(axis=2)


def timed_torch(model, x, threads):
    import torch
    torch.set_num_threads(threads)
    times, outs = [], []
    with torch.inference_mode():
        model(torch.from_numpy(x[:1]))   # warm-up
        for i in range(len(x)):
            t = time.perf_counter()
            outs.append(model(torch.from_numpy(x[i:i + 1])).numpy()[0])
            times.append((time.perf_counter() - t) * 1000)
    return np.array(outs), times


def dinov2(folder):
    import timm
    import torch
    from timm.models import vision_transformer as vt
    model = timm.create_model("vit_small_patch14_dinov2", pretrained=False, img_size=SIDE, num_classes=0)
    sd = torch.load(os.path.join(folder, "dinov2-vits14", "dinov2_vits14_pretrain.pth"), map_location="cpu",
                    weights_only=True)
    model.load_state_dict(vt.checkpoint_filter_fn(sd, model))
    return model.eval(), (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def siglip2(folder):
    import timm
    model = timm.create_model("vit_base_patch16_siglip_224", pretrained=False, num_classes=0)
    model.load_pretrained(os.path.join(folder, "siglip2-b16-224", "siglip2_b16_224.npz"), prefix="params/img/")
    return model.eval(), (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)


def nomic(folder, x, node, model_file, threads):
    with tempfile.TemporaryDirectory(prefix="imt-") as tmp:
        src, dst = os.path.join(tmp, "in.bin"), os.path.join(tmp, "out.bin")
        x.astype(np.float32).tofile(src)
        model = os.path.join(folder, "nomic-embed-vision-v1.5", model_file)
        r = subprocess.run([node, os.path.join(HERE, "image_match_trial_ort.mjs"), model, src, str(len(x)), dst,
                            str(threads)], capture_output=True, text=True, timeout=1800)
        if r.returncode:
            sys.exit(f"The ONNX helper failed:\n{r.stderr[-2000:]}")
        info = json.loads(r.stdout.strip().splitlines()[-1])
        emb = np.fromfile(dst, dtype=np.float32).reshape(len(x), info["dim"])
    return emb, info


# ---- Scoring ----

def _set(value):
    return {value} if isinstance(value, str) else set(value)


def sensible(crop, preview):
    """Same length and a shared colour. A preview showing several Sims lists each length and colour it shows."""
    return same_length(crop, preview) and same_colour(crop, preview)


def chance_top(n, k, top=TOP):
    """The chance a random order puts at least one of k sensible matches among the first `top` of n."""
    if k == 0:
        return 0.0
    return 1.0 - math.comb(n - k, top) / math.comb(n, top) if n - k >= top else 1.0


def zscore(m):
    return (m - m.mean(axis=1, keepdims=True)) / np.maximum(m.std(axis=1, keepdims=True), 1e-12)


def same_length(crop, preview):
    return bool(_set(crop["length"]) & _set(preview["length"]))


def same_colour(crop, preview):
    return bool(_set(crop["colours"]) & _set(preview["colours"]))


def evaluate(scores, crop_names, prev_names, labels):
    """scores: crops x previews, higher is closer. Gives the hit rate, the share of each top five that's sensible
    (and that has the right length, or a shared colour), and each crop's top five."""
    hits, first_ranks, per_crop = 0, [], {}
    shares = {"sensible": [], "length": [], "colour": []}
    for i, cn in enumerate(crop_names):
        crop = labels["crops"][cn]
        order = np.argsort(-scores[i], kind="stable")
        top = [labels["previews"][prev_names[j]] for j in order[:TOP]]
        good = [sensible(crop, labels["previews"][prev_names[j]]) for j in order]
        hit = any(good[:TOP])
        hits += hit
        first = next((r + 1 for r, g in enumerate(good) if g), None)
        first_ranks.append(first)
        shares["sensible"].append(sum(good[:TOP]) / TOP)
        shares["length"].append(sum(same_length(crop, p) for p in top) / TOP)
        shares["colour"].append(sum(same_colour(crop, p) for p in top) / TOP)
        per_crop[cn] = {"top": [prev_names[j] for j in order[:TOP]], "hit": hit, "first_sensible": first}
    n = len(crop_names)
    mrr = sum(1.0 / r for r in first_ranks if r) / n
    return {"top5_hits": hits, "of": n, "mrr": round(mrr, 3),
            **{f"top5_{k}_share": round(sum(v) / n, 3) for k, v in shares.items()}, "per_crop": per_crop}


def base_rates(crop_names, prev_names, labels):
    """What a random order gives for each share: the fraction of all previews that qualify, averaged over crops."""
    out = {}
    for key, test in (("sensible", sensible), ("length", same_length), ("colour", same_colour)):
        rates = [sum(test(labels["crops"][c], labels["previews"][p]) for p in prev_names) / len(prev_names)
                 for c in crop_names]
        out[f"top5_{key}_share"] = round(sum(rates) / len(rates), 3)
    return out


def fixed_list(result, crop_names, prev_names, labels):
    """A method that shows the same five previews for every photo can still score: these are the five this method
    puts in its top fives most often, scored as if shown for every crop. A method has to beat its own list to show
    it's matching anything. Also how many different previews its top fives use."""
    counts = {}
    for d in result["per_crop"].values():
        for p in d["top"]:
            counts[p] = counts.get(p, 0) + 1
    five = sorted(counts, key=lambda p: (-counts[p], p))[:TOP]
    scores = np.array([[1.0 if p in five else 0.0 for p in prev_names] for _ in crop_names])
    r = evaluate(scores, crop_names, prev_names, labels)
    return {"previews": five, "top5_hits": r["top5_hits"], "top5_sensible_share": r["top5_sensible_share"],
            "distinct_in_top5s": len(counts)}


def summary_ms(times):
    t = sorted(times)
    return {"median_ms": round(t[len(t) // 2], 1), "min_ms": round(t[0], 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--out", default="image_match_results.json")
    ap.add_argument("--node", default="node")
    ap.add_argument("--head-crops", action="store_true", help="cut each preview to its hand-drawn head box first")
    ap.add_argument("--only", nargs="*", help="methods to run (histogram, dinov2, siglip2, nomic, nomic_q)")
    a = ap.parse_args()

    with open(os.path.join(a.folder, "pictures", "labels.json"), encoding="utf-8") as f:
        labels = json.load(f)
    prev_names, prevs = load_previews(os.path.join(a.folder, "pictures"), labels, a.head_crops)
    crop_names, crops = load_crops(os.path.join(a.folder, "pictures"), labels)
    want = set(a.only or ["histogram", "dinov2", "siglip2", "nomic", "nomic_q"])

    results = {"previews": len(prevs), "crops": len(crops), "chance": {}, "methods": {}, "speed": {}}
    for cn in crop_names:
        k = sum(sensible(labels["crops"][cn], labels["previews"][p]) for p in prev_names)
        results["chance"][cn] = {"sensible_previews": k, "chance_top5": round(chance_top(len(prevs), k), 3)}
    results["chance_expected_hits"] = round(sum(c["chance_top5"] for c in results["chance"].values()), 2)
    results["chance_shares"] = base_rates(crop_names, prev_names, labels)

    hist = histogram_scores(histogram(crops), histogram(prevs))
    results["methods"]["histogram"] = evaluate(hist, crop_names, prev_names, labels)
    results["methods"]["histogram"]["fixed_list"] = fixed_list(results["methods"]["histogram"], crop_names,
                                                               prev_names, labels)

    def add(name, crop_emb, prev_emb):
        sim = unit(crop_emb) @ unit(prev_emb).T
        # Photos and game pictures sit in different parts of a model's space, so a few previews come out close to
        # every photo ("hubs"). Taking each side's average away first is the usual cure.
        centred = unit(crop_emb - crop_emb.mean(axis=0)) @ unit(prev_emb - prev_emb.mean(axis=0)).T
        for label, scores in ((name, sim), (name + " centred", centred),
                              (name + "+histogram", zscore(sim) + zscore(hist))):
            results["methods"][label] = evaluate(scores, crop_names, prev_names, labels)
            results["methods"][label]["fixed_list"] = fixed_list(results["methods"][label], crop_names, prev_names,
                                                                 labels)

    for name, make in (("dinov2", dinov2), ("siglip2", siglip2)):
        if name not in want:
            continue
        model, mean, std = make(a.folder)
        xc, xp = tensor(crops, mean, std), tensor(prevs, mean, std)
        ec, tc = timed_torch(model, xc, os.cpu_count() or 1)
        ep, _ = timed_torch(model, xp, os.cpu_count() or 1)
        _, t1 = timed_torch(model, xc, 1)
        add(name, ec, ep)
        results["speed"][name] = {"torch_all_threads": summary_ms(tc), "torch_1_thread": summary_ms(t1)}
        print(name, "done", flush=True)

    clip_mean, clip_std = (0.48145466, 0.4578275, 0.40821073), (0.26862954, 0.26130258, 0.27577711)
    for name, file in (("nomic", "model.onnx"), ("nomic_q", "model_quantized.onnx")):
        if name not in want:
            continue
        xc, xp = tensor(crops, clip_mean, clip_std), tensor(prevs, clip_mean, clip_std)
        # One thread, as Studio's page runs ONNX (its policy allows no workers).
        ec, info = nomic(a.folder, xc, a.node, file, 1)
        ep, _ = nomic(a.folder, xp, a.node, file, 1)
        add(name, ec, ep)
        results["speed"][name] = {"ort_web_wasm_1_thread": summary_ms(info["per_image_ms"][1:]),
                                  "load_ms": round(info["load_ms"]), "node_rss_mb": info.get("rss_mb")}
        print(name, "done", flush=True)

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1)
    shares = results["chance_shares"]
    print(f"\nchance: {results['chance_expected_hits']} of {len(crops)} expected in the top five by luck; shares "
          f"sensible {shares['top5_sensible_share']:.2f}, length {shares['top5_length_share']:.2f}, "
          f"colour {shares['top5_colour_share']:.2f}")
    for name, r in results["methods"].items():
        f = r["fixed_list"]
        print(f"{name:26s} top-5 {r['top5_hits']:2d}/{r['of']}  MRR {r['mrr']:.3f}  shares sensible "
              f"{r['top5_sensible_share']:.2f}, length {r['top5_length_share']:.2f}, "
              f"colour {r['top5_colour_share']:.2f}"
              f"  | fixed list {f['top5_hits']}/{r['of']}, {f['distinct_in_top5s']} previews used")
    for name, s in results["speed"].items():
        print(name, s)


if __name__ == "__main__":
    main()
