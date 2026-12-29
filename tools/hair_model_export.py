"""Turns the hair maker's model into the files the tracker runs (29 Dec 2026): TripoSG (VAST AI, MIT licence) and its DINOv2 picture reader (Meta, Apache 2.0) as
half-precision ONNX files, and beside each a small *32.onnx that works the same weights in ordinary precision, for a processor.

    python -B tools/hair_model_export.py <TripoSG code> <models> <out> [enc] [dit] [lat] [ask]

<TripoSG code> is a copy of github.com/VAST-AI-Research/TripoSG, <models> a folder with huggingface.co/VAST-AI/TripoSG in TripoSG\\. It needs PyTorch, diffusers,
transformers and onnx, and a graphics card; nobody but whoever makes the download runs it. Norms and the RMS sums stay in single precision, as the model's own code
keeps them. Each part's answers are kept beside it (check_*.npz) with PyTorch's own, to hold the ONNX files against. tools/hair_kit.py then lists the files."""
import sys, os, time, math
CODE, MODELS = sys.argv[1:3] if len(sys.argv) > 3 else sys.exit(__doc__)
sys.dont_write_bytecode = True
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", DIFFUSERS_OFFLINE="1"); sys.path[:0] = [CODE]
import torch, torch.nn as nn, torch.nn.functional as F
torch.set_grad_enabled(False); O = sys.argv[3]; what = sys.argv[4:] or ["enc", "dit", "lat", "ask"]; os.makedirs(O, exist_ok=True); dev = "cuda"
def n32(m, x): return F.layer_norm(x.float(), m.normalized_shape, None if m.weight is None else m.weight.float(), None if m.bias is None else m.bias.float(), m.eps).to(x.dtype)
def rms(m, x):
    y = x.float(); y = y*torch.rsqrt((y*y).mean(-1, keepdim=True) + m.eps); return (y*m.weight.float() if m.weight is not None else y).to(x.dtype)
class Mha(torch.autograd.Function):   # exported as the runtime's own attention, which each card has a quick way to do
    @staticmethod
    def forward(ctx, q, k, v, h): f = lambda t: t.unflatten(-1, (h, -1)).transpose(1, 2); q, k, v = f(q), f(k), f(v); return (torch.softmax((q/math.sqrt(q.shape[-1])) @ k.transpose(-1, -2), -1) @ v).transpose(1, 2).flatten(2)
    @staticmethod
    def symbolic(g, q, k, v, h): r = g.op("com.microsoft::MultiHeadAttention", q, k, v, num_heads_i=h); r.setType(q.type()); return r
def attend(a, x, c=None):
    c = x if c is None else (n32(a.norm_cross, c) if getattr(a, "norm_cross", None) is not None else c); h = a.heads; q, k, v = a.to_q(x), a.to_k(c), a.to_v(c); f = lambda m, t: rms(m, t.unflatten(-1, (h, -1))).flatten(2)
    if a.norm_q is not None: q = f(a.norm_q, q)
    if a.norm_k is not None: k = f(a.norm_k, k)
    return a.to_out[0](Mha.apply(q, k, v, h))
def plain(m):   # the model splits the joined q, k, v into heads, so each head's rows are gathered into plain q, k and v once here
    from diffusers.models.attention_processor import Attention
    for a in m.modules():
        if not isinstance(a, Attention): continue
        L = [a.to_k, a.to_v] if a.is_cross_attention else [a.to_q, a.to_k, a.to_v]; W = torch.cat([l.weight for l in L]); assert all(l.bias is None for l in L); r = torch.arange(len(W), device=W.device).view(a.heads, len(L), -1)
        for i, l in enumerate(L): l.weight = nn.Parameter(W[r[:, i].flatten()].clone())
def ff(m, x): p = m.net[0]; return m.net[2](F.gelu(p.proj(x), approximate=p.approximate))
def block(b, x, ctx=None, skip=None):
    if b.skip_linear is not None: x = n32(b.skip_norm, b.skip_linear(torch.cat([skip, x] if b.skip_concat_front else [x, skip], -1)))
    if b.use_self_attention: x = x + attend(b.attn1, n32(b.norm1, x))
    if b.use_cross_attention: x = x + attend(b.attn2, n32(b.norm2, x), ctx)
    return x + ff(b.ff, n32(b.norm3, x))
class Dit(nn.Module):
    def __init__(s, m): super().__init__(); s.m = m
    def forward(s, x, t, ctx):
        m = s.m; h = m.inner_dim//2; e = torch.exp(-math.log(10000)*torch.arange(h, dtype=torch.float32, device=x.device)/h); a = t.float()[:, None]*e[None]; te = m.time_proj(torch.cat([a.sin(), a.cos()], -1).to(x.dtype))[:, None]; N = x.shape[1]; x = torch.cat([te, m.proj_in(x)], 1); keep = []; L = len(m.blocks)
        for i, b in enumerate(m.blocks):
            x = block(b, x, ctx, None if i <= L//2 else keep.pop())
            if i < L//2: keep.append(x)
        return m.proj_out(n32(m.norm_out, x))[:, -N:]
CUT = [(0, 5), (5, 11), (11, 16), (16, 21)]   # (the blocks of each quarter: one long piece of work can make Windows think the card has hung)
class Quarter(nn.Module):   # blocks a to b; the first ten hand something on to the last ten, the last of them first
    def __init__(s, m, k): super().__init__(); s.k = k; a, b = CUT[k]; s.blocks = nn.ModuleList(list(m.blocks)[a:b]); s.a = a; s.h = m.inner_dim//2; s.ends = nn.ModuleList([m.time_proj, m.proj_in] if k == 0 else [m.norm_out, m.proj_out] if k == 3 else [])
    def forward(s, *g):
        if s.k == 0:
            x, t, ctx = g; e = torch.exp(-math.log(10000)*torch.arange(s.h, dtype=torch.float32, device=x.device)/s.h); a = t.float()[:, None]*e[None]; x = torch.cat([s.ends[0](torch.cat([a.sin(), a.cos()], -1).to(x.dtype))[:, None], s.ends[1](x)], 1); old = []
        else: x, ctx, *old = g
        keep = []
        for i, b in enumerate(s.blocks, s.a):
            x = block(b, x, ctx, old.pop() if i > 10 else None)
            if i < 10: keep.append(x)
        return s.ends[1](n32(s.ends[0], x))[:, 1:] if s.k == 3 else (x, *keep)
class Lat(nn.Module):
    def __init__(s, v): super().__init__(); s.v = v
    def forward(s, z):
        x = s.v.post_quant(z)
        for b in s.v.decoder.blocks[:-1]: x = block(b, x)
        return x
class Ask(nn.Module):
    def __init__(s, v): super().__init__(); s.v = v
    def forward(s, p, kv): d = s.v.decoder; e = s.v.embedder(p.float()).to(kv.dtype); return -d.proj_out(n32(d.norm_out, block(d.blocks[-1], d.proj_query(e), kv)))[..., 0].float()
class Enc(nn.Module):
    def __init__(s, m, pos): super().__init__(); s.m = m; s.register_buffer("pos", pos)
    def forward(s, px):
        m = s.m; x = m.embeddings.patch_embeddings.projection(px).flatten(2).transpose(1, 2); x = torch.cat([m.embeddings.cls_token.expand(x.shape[0], -1, -1), x], 1) + s.pos
        for l in m.encoder.layer:
            a = l.attention.attention; y = n32(l.norm1, x); f = lambda t: t.unflatten(-1, (a.num_attention_heads, -1)); x = x + l.layer_scale1.lambda1*l.attention.output.dense(Mha.apply(a.query(y), a.key(y), a.value(y), a.num_attention_heads)); y = n32(l.norm2, x); x = x + l.layer_scale2.lambda1*l.mlp.fc2(F.gelu(l.mlp.fc1(y)))
        return n32(m.layernorm, x)
def out(mod, args, name, ins, outs, dyn=None):
    t = time.time(); d = f"{O}/raw_{name}"; os.makedirs(d, exist_ok=True); torch.onnx.export(mod, args, f"{d}/{name}.onnx", input_names=ins, output_names=outs, opset_version=17, dynamic_axes=dyn, do_constant_folding=False, custom_opsets={"com.microsoft": 1})
    import onnx, shutil; m = onnx.load(f"{d}/{name}.onnx"); [os.remove(q) for q in (f"{O}/{name}.data",) if os.path.exists(q)]; onnx.save_model(m, f"{O}/{name}.onnx", save_as_external_data=True, all_tensors_to_one_file=True, location=name + ".data", size_threshold=1024); shutil.rmtree(d); print(name, "nodes", len(m.graph.node), round(os.path.getsize(f"{O}/{name}.data")/2**20), "MB", round(time.time()-t), "s", flush=True)
def full(mod, args, name, ins, outs, dyn=None):
    """The same part worked in ordinary precision: name32.onnx, its weights read from name.data (half precision) and widened as it's loaded."""
    import onnx, shutil, numpy as np, hashlib; from onnx import helper, TensorProto as TP, numpy_helper as nh; d = f"{O}/raw_{name}"; os.makedirs(d, exist_ok=True); torch.onnx.export(mod, args, f"{d}/{name}.onnx", input_names=ins, output_names=outs, opset_version=17, dynamic_axes=dyn, do_constant_folding=False, custom_opsets={"com.microsoft": 1}); m = onnx.load(f"{d}/{name}.onnx"); shutil.rmtree(d)
    half = onnx.load(f"{O}/{name}.onnx", load_external_data=False); at = {}; blob = np.memmap(f"{O}/{name}.data", np.uint8, "r")
    for i in half.graph.initializer:
        e = {x.key: x.value for x in i.external_data}
        if e: o, l = int(e.get("offset", 0)), int(e["length"]); at[hashlib.sha256(blob[o:o+l]).digest()] = (o, l)
    keep, casts, miss = [], [], 0
    for i in m.graph.initializer:
        a = nh.to_array(i)
        if a.dtype == np.float32 and a.nbytes >= 2048:
            b = a.astype(np.float16); k = at.get(hashlib.sha256(b.tobytes()).digest())
            if k is None: miss += 1; keep.append(i); continue
            n = TP(name=i.name + "_half", data_type=TP.FLOAT16, dims=i.dims, data_location=TP.EXTERNAL); [n.external_data.add(key=x, value=y) for x, y in (("location", name + ".data"), ("offset", str(k[0])), ("length", str(k[1])))]; keep.append(n); casts.append(helper.make_node("Cast", [n.name], [i.name], to=TP.FLOAT))
        else: keep.append(i)
    del m.graph.initializer[:]; m.graph.initializer.extend(keep); nodes = casts + list(m.graph.node); del m.graph.node[:]; m.graph.node.extend(nodes); open(f"{O}/{name}32.onnx", "wb").write(m.SerializeToString()); print(name + "32", "weights shared", len(casts), "not found", miss, os.path.getsize(f"{O}/{name}32.onnx")//1024, "KB", flush=True)
def save(name, **k): import numpy as np; np.savez(f"{O}/check_{name}.npz", **{a: b.float().cpu().numpy() for a, b in k.items()})
G = torch.Generator(dev).manual_seed(1)
if "enc" in what:
    from transformers import Dinov2Model; m = Dinov2Model.from_pretrained(MODELS+"/TripoSG/image_encoder_dinov2").eval().to(dev); px = torch.randn(1, 3, 224, 224, generator=G, device=dev); ref = m(px).last_hidden_state; pos = m.embeddings.interpolate_pos_encoding(torch.zeros(1, 257, 1024, device=dev), 224, 224); m = m.half(); w = Enc(m, pos.half()).to(dev); r = w(px.half()); print("enc off", float((r.float()-ref).abs().max()), float(ref.abs().max())); save("enc", px=px, ref=ref); out(w, (px.half(),), "enc", ["px"], ["ctx"]); w = w.float(); full(w, (px,), "enc", ["px"], ["ctx"]); del m, w; torch.cuda.empty_cache()
if "dit" in what:
    from triposg.models.transformers import TripoSGDiTModel; m = TripoSGDiTModel.from_pretrained(MODELS+"/TripoSG/transformer", torch_dtype=torch.float32).eval(); m = m.to(dev); x, t, c = torch.randn(2, 2048, 64, generator=G, device=dev), torch.tensor([700., 700.], device=dev), torch.randn(2, 257, 1024, generator=G, device=dev); c[0] = 0; ref = m(x, t, encoder_hidden_states=c, return_dict=False)[0]; m = m.half(); plain(m); torch.cuda.empty_cache(); w = Dit(m); r = w(x.half(), t, c.half()); print("dit off", float((r.float()-ref).abs().mean()), "of", float(ref.abs().mean()), "finite", bool(torch.isfinite(r).all())); save("dit", x=x, t=t, c=c, ref=ref); cc = c[1:].half(); q = [Quarter(m, k) for k in range(4)]; x0, *s0 = q[0](x[1:].half(), t[1:], cc); x1, *s1 = q[1](x0, cc); x2 = q[2](x1, cc, *s1)[0]; r = q[3](x2, cc, *s0); print("in quarters off", float((r.float()-ref[1:]).abs().mean()))
    out(q[0], (x[1:].half(), t[1:], cc), "dit0", ["x", "t", "ctx"], ["h"] + ["s%d" % k for k in range(5)]); out(q[1], (x0, cc), "dit1", ["h", "ctx"], ["o"] + ["s%d" % k for k in range(5, 10)]); out(q[2], (x1, cc, *s1), "dit2", ["h", "ctx"] + ["s%d" % k for k in range(5, 10)], ["o"]); out(q[3], (x2, cc, *s0), "dit3", ["h", "ctx"] + ["s%d" % k for k in range(5)], ["v"]); del q, x0, s0, x1, s1, x2, r, w
    m = m.float(); xx, c1 = x[1:].float(), c[1:].float(); q = [Quarter(m, k) for k in range(4)]; x0, *s0 = q[0](xx, t[1:], c1); x1, *s1 = q[1](x0, c1); x2 = q[2](x1, c1, *s1)[0]
    full(q[0], (xx, t[1:], c1), "dit0", ["x", "t", "ctx"], ["h"] + ["s%d" % k for k in range(5)]); full(q[1], (x0, c1), "dit1", ["h", "ctx"], ["o"] + ["s%d" % k for k in range(5, 10)]); full(q[2], (x1, c1, *s1), "dit2", ["h", "ctx"] + ["s%d" % k for k in range(5, 10)], ["o"]); full(q[3], (x2, c1, *s0), "dit3", ["h", "ctx"] + ["s%d" % k for k in range(5)], ["v"]); del m, q; torch.cuda.empty_cache()
if "lat" in what or "ask" in what:
    from triposg.models.autoencoders import TripoSGVAEModel; v = TripoSGVAEModel.from_pretrained(MODELS+"/TripoSG/vae", torch_dtype=torch.float32).eval().to(dev); z = torch.randn(1, 2048, 64, generator=G, device=dev); p = torch.rand(1, 8192, 3, generator=G, device=dev)*2 - 1; ref = v.decode(z, p).sample; v.encoder = None; v = v.half(); plain(v); L_, A_ = Lat(v), Ask(v); kv = L_(z.half()); r = A_(p, kv); print("dec off", float((r-ref[..., 0]).abs().mean()), "of", float(ref.abs().mean())); save("dec", z=z, p=p, ref=ref, kv=kv); out(L_, (z.half(),), "lat", ["z"], ["kv"]); out(A_, (p, kv), "ask", ["p", "kv"], ["f"], {"p": {1: "n"}, "f": {1: "n"}}); v = v.float(); L_, A_ = Lat(v), Ask(v); full(L_, (z,), "lat", ["z"], ["kv"]); full(A_, (p, kv.float()), "ask", ["p", "kv"], ["f"], {"p": {1: "n"}, "f": {1: "n"}})
