r"""The people's likeness test (Studio 0.67, B12): a blind page asking which of two Sims looks more like the person in a
photo, and which of five photos a Sim was made from. Measuring only; not part of the tracker.

    py tools\likeness_test.py serve <trials.json> [--port 8802] [--seed N]
    py tools\likeness_test.py summary <trials.json>

trials.json (made from bench runs):

    {"pictures": "<folder of <id>.jpg>", "results": "<answers file>", "question": "<the pairs' question, optional>", "trials": [
      {"id": "p1", "kind": "pair", "who": "a1", "photo": "<id>", "a": ["literal", "<id>"], "b": ["distinct", "<id>"]},
      {"id": "l1", "kind": "lineup", "who": "a1", "label": "literal", "sim": "<id>", "photos": ["<id>", ...],
       "answer": 0}]}

A pair's Sim can have turned pictures too, a list after its own one, from its far left to its far right with the front
in the middle: "a": ["literal", "<id>", ["<id>", ...]]. Both Sims of the pair need the same number, and the page then
turns the two together.

The page never sees the labels or which photo is right: the server keeps them, shuffles the order, the sides and the
photos, and appends each answer to the results file (one JSON line each) the moment it's given, so stopping half way
loses nothing and starting again carries on where it left off. Pictures are served only if the trial set names them.

summary: for each pair of methods, how often each was picked; a Bradley-Terry score per method (a tie counts half to
each); line-up hits per method against chance.

Binds 127.0.0.1 only. Use a port outside 8722-8799 (the owner's tracker can use those).
"""
import argparse
import json
import os
import random
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PIC = re.compile(r"[0-9a-f]{16}")


def views(side):
    """The turned pictures of one Sim of a pair, or none."""
    got = side[2] if len(side) > 2 else []
    if got and (len(got) % 2 == 0 or got[len(got) // 2] != side[1]):
        raise ValueError("a Sim's turned pictures need its front one in the middle")
    return got


def load(path):
    with open(path, encoding="utf-8") as f:
        t = json.load(f)
    base = os.path.dirname(os.path.abspath(path))
    t["pictures"] = os.path.join(base, t.get("pictures", "."))
    t["results"] = os.path.join(base, t.get("results", os.path.splitext(os.path.basename(path))[0] + "-answers.jsonl"))
    ids, seen = set(), set()
    for tr in t["trials"]:
        if tr.get("id") in seen:   # (0.72c: answers are matched by trial id)
            raise ValueError(f"trial {tr.get('id')}: the same id twice")
        seen.add(tr.get("id"))
        if tr["kind"] == "pair":
            va, vb = views(tr["a"]), views(tr["b"])
            if len(va) != len(vb):
                raise ValueError(f"pair {tr['id']}: its two Sims have different numbers of turned pictures")
            ids.update([tr["photo"], tr["a"][1], tr["b"][1], *va, *vb])
        elif tr["kind"] == "lineup":
            ids.update([tr["sim"], *tr["photos"]])
            if not 0 <= tr["answer"] < len(tr["photos"]):
                raise ValueError(f"line-up {tr['id']}: its answer isn't one of its photos")
        else:
            raise ValueError(f"trial {tr['id']}: unknown kind {tr['kind']!r}")
    bad = [i for i in ids if not PIC.fullmatch(i)]
    if bad:
        raise ValueError(f"picture names must be 16 hex characters: {bad[:3]}")
    if not isinstance(t.get("question", ""), str) or len(t.get("question", "")) > 120:
        raise ValueError("the question must be text of 120 characters or fewer")
    t["ids"] = ids
    return t


def answers(path):
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass   # (a line cut short by a crash is skipped, the rest still count)
    return out


def summary(t):
    """{"pairs": {(a, b): [a picked, b picked, ties]}, "bt": {label: score}, "lineup": {label: [hits, tries, chance]}}"""
    byid = {tr["id"]: tr for tr in t["trials"]}
    pairs, lineup = {}, {}
    for a in answers(t["results"]):
        tr = byid.get(a.get("id"))
        if not tr or a.get("pick") == "skip":
            continue
        if tr["kind"] == "pair":
            la, lb = tr["a"][0], tr["b"][0]
            key = tuple(sorted((la, lb)))
            row = pairs.setdefault(key, [0, 0, 0])
            if a["pick"] == "same":
                row[2] += 1
            else:
                row[0 if a["pick"] == key[0] else 1] += 1
        else:
            row = lineup.setdefault(tr["label"], [0, 0, 1.0 / len(tr["photos"])])
            if a["pick"] != "same":
                row[1] += 1
                row[0] += a["pick"] == tr["answer"]
    return {"pairs": pairs, "bt": bradley_terry(pairs), "lineup": lineup}


def bradley_terry(pairs, rounds=500):
    """Strength per method from pair counts (ties half each), by the usual minorise-maximise steps; scaled to mean 1.
    Each method gets half a win against every other, so one that never wins still has a finite score."""
    labels = sorted({x for k in pairs for x in k})
    if not labels:
        return {}
    w = {(a, b): 0.5 for a in labels for b in labels if a != b}
    for (a, b), (wa, wb, ties) in pairs.items():
        w[(a, b)] += wa + ties / 2
        w[(b, a)] += wb + ties / 2
    s = {x: 1.0 for x in labels}
    for _ in range(rounds):
        new = {}
        for i in labels:
            wins = sum(w[(i, j)] for j in labels if j != i)
            den = sum((w[(i, j)] + w[(j, i)]) / (s[i] + s[j]) for j in labels if j != i)
            new[i] = wins / den if den else s[i]
        m = sum(new.values()) / len(new)
        s = {k: v / m for k, v in new.items()}
    return s


PAGE = """<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><title>Which looks more like them?</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{font:16px/1.45 "Segoe UI",system-ui,sans-serif;margin:0;background:#f4f4f2;color:#222}
main{max-width:1440px;margin:0 auto;padding:20px}
h1{font-size:22px;font-weight:600;margin:0 0 4px}
p.hint{margin:0 0 16px;color:#555}
.row{display:flex;gap:18px;justify-content:center;align-items:flex-start;flex-wrap:wrap}
figure{margin:0;text-align:center}
img{display:block;background:#ddd;border-radius:6px}
.photo img{max-width:360px;max-height:360px}
.sim img{width:300px;height:300px;object-fit:contain}
.pick img{width:180px;height:180px;object-fit:cover}
.turns .sim img{width:440px;height:440px;touch-action:none;cursor:ew-resize;user-select:none}
.turns .photo img{max-width:440px;max-height:440px}
.turn{display:flex;gap:12px;justify-content:center;align-items:center;margin-top:14px}
.turn input{width:min(440px,60vw)}
button{font:inherit;padding:8px 16px;margin-top:8px;border:1px solid #888;border-radius:6px;background:#fff;cursor:pointer}
button:hover,button:focus-visible{border-color:#235;outline:2px solid #9bd}
.pick button{width:180px}
.bar{display:flex;justify-content:space-between;align-items:center;margin-top:18px;color:#555}
#err{color:#a00;margin-top:12px}
</style></head><body><main>
<h1 id="q">Loading...</h1><p class="hint" id="hint"></p>
<div id="stage"></div>
<div class="bar"><span id="prog"></span><button id="same" type="button">Can't tell</button></div>
<div id="err" role="alert"></div>
</main><script>
const $ = s => document.querySelector(s);
let cur = null, shown = 0, at = 0, drag = null;
const pic = id => `/pic/${id}.jpg`;
async function next() {
  const r = await fetch("/next"); cur = await r.json(); shown = performance.now();
  $("#err").textContent = "";
  if (cur.done) { $("#q").textContent = "That's all of them"; $("#hint").textContent = "Thank you. Every answer is saved, so you can close this tab."; $("#stage").innerHTML = ""; $("#same").hidden = true; $("#prog").textContent = `${cur.total} of ${cur.total}`; return; }
  $("#prog").textContent = `${cur.n} of ${cur.total} · answers are saved as you go`;
  if (cur.kind === "pair") {
    $("#q").textContent = cur.question || "Which Sim looks more like this person?";
    $("#hint").textContent = "Go with your first impression. Keys: 1 for the left Sim, 2 for the right, 0 if you can't tell.";
    if (cur.leftViews) { turning(); return; }
    $("#stage").innerHTML = `<div class="row"><figure class="photo"><img alt="The photo" src="${pic(cur.photo)}"></figure></div>
      <div class="row" style="margin-top:14px"><figure class="sim"><img alt="The left Sim" src="${pic(cur.left)}"><button type="button" data-p="0">This one (1)</button></figure>
      <figure class="sim"><img alt="The right Sim" src="${pic(cur.right)}"><button type="button" data-p="1">This one (2)</button></figure></div>`;
  } else {
    $("#q").textContent = "Which person was this Sim made from?";
    $("#hint").textContent = "Pick one of the photos below. Keys 1 to " + cur.photos.length + ", or 0 if you can't tell.";
    $("#stage").innerHTML = `<div class="row"><figure class="sim"><img alt="The Sim" src="${pic(cur.sim)}"></figure></div>
      <div class="row" style="margin-top:14px">${cur.photos.map((p, i) => `<figure class="pick"><img alt="Photo ${i + 1}" src="${pic(p)}"><button type="button" data-p="${i}">This person (${i + 1})</button></figure>`).join("")}</div>`;
  }
}
// both Sims turned together, the photo between them; every picture is fetched first, so turning never blinks
function turning() {
  const n = cur.leftViews.length, side = (w, k) => `<figure class="sim" data-side="${w}"><img draggable="false" alt="The ${w} Sim"><button type="button" data-p="${k}">This one (${k + 1})</button></figure>`;
  cur.pics = [cur.leftViews, cur.rightViews].map(v => v.map(id => { const i = new Image(); i.src = pic(id); return i; }));
  $("#hint").textContent = "Turn both Sims with the slider, by dragging one, or with the left and right arrow keys. Keys: 1 for the left Sim, 2 for the right, 0 if you can't tell.";
  $("#stage").innerHTML = `<div class="row turns">${side("left", 0)}<figure class="photo"><img alt="The photo" src="${pic(cur.photo)}"></figure>${side("right", 1)}</div>
    <div class="turn"><label for="turn">Turn both</label><input id="turn" type="range" min="0" max="${n - 1}" step="1"><button type="button" id="front" style="margin:0">Front</button></div>`;
  $("#turn").oninput = e => turnTo(+e.target.value);
  $("#front").onclick = () => turnTo((n - 1) / 2);
  turnTo((n - 1) / 2);
}
function turnTo(k) {
  if (!cur || !cur.leftViews) return;
  at = Math.max(0, Math.min(cur.leftViews.length - 1, k));
  $('[data-side="left"] img').src = cur.pics[0][at].src; $('[data-side="right"] img').src = cur.pics[1][at].src;
  $("#turn").value = at;
}
document.addEventListener("pointerdown", e => { if (cur?.leftViews && e.target.closest(".turns .sim img")) { drag = {x: e.clientX, at}; e.preventDefault(); } });
document.addEventListener("pointermove", e => { if (drag) turnTo(drag.at + Math.round((e.clientX - drag.x) / 35)); });
for (const w of ["pointerup", "pointercancel"]) document.addEventListener(w, () => { drag = null; });
async function answer(p) {
  if (!cur || cur.done) return;
  const t = cur.t; cur = null;
  try {
    const r = await fetch("/answer", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({t, pick: p, ms: Math.round(performance.now() - shown)})});
    if (!r.ok) throw new Error((await r.json()).error || "the test didn't answer");
    next();
  } catch (e) { $("#err").textContent = `Couldn't save that answer: ${e.message}. Try again.`; setTimeout(next, 1500); }
}
document.addEventListener("click", e => { const b = e.target.closest("[data-p]"); if (b) answer(+b.dataset.p); });
$("#same").onclick = () => answer("same");
document.addEventListener("keydown", e => {
  if (!cur || cur.done) return;
  if (cur.leftViews && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { e.preventDefault(); turnTo(at + (e.key === "ArrowLeft" ? -1 : 1)); return; }
  if (e.key === "0") answer("same");
  const k = +e.key, most = cur.kind === "pair" ? 2 : cur.photos.length;
  if (k >= 1 && k <= most) answer(k - 1);
});
next();
</script></body></html>
"""


class Test:
    def __init__(self, t, seed=None):
        self.t, self.lock = t, threading.Lock()
        self.rng = random.Random(seed)
        done = {a.get("id") for a in answers(t["results"])}
        self.order = [tr for tr in t["trials"] if tr["id"] not in done]
        self.rng.shuffle(self.order)
        self.total = len(t["trials"])
        self.answered = len(t["trials"]) - len(self.order)
        self.out = {}   # token -> (trial, how the page saw it)

    def next(self):
        with self.lock:
            if not self.order:
                return {"done": True, "total": self.total}
            tr = self.order[0]
            tok = "%x" % self.rng.getrandbits(64)
            if tr["kind"] == "pair":
                flip = self.rng.random() < 0.5
                left, right = (tr["b"], tr["a"]) if flip else (tr["a"], tr["b"])
                self.out[tok] = (tr, [left[0], right[0]])
                return {"t": tok, "kind": "pair", "n": self.answered + 1, "total": self.total, "photo": tr["photo"], "left": left[1], "right": right[1],
                        **({"leftViews": views(left), "rightViews": views(right)} if views(left) else {}),
                        **({"question": self.t["question"]} if self.t.get("question") else {})}
            idx = list(range(len(tr["photos"])))
            self.rng.shuffle(idx)
            self.out[tok] = (tr, idx)
            return {"t": tok, "kind": "lineup", "n": self.answered + 1, "total": self.total, "sim": tr["sim"], "photos": [tr["photos"][i] for i in idx]}

    def answer(self, tok, pick, ms):
        with self.lock:
            if tok not in self.out:
                raise ValueError("that question has already been answered")
            tr, seen = self.out.pop(tok)
            if pick == "same":
                got = "same"
            elif isinstance(pick, int) and 0 <= pick < len(seen):
                got = seen[pick]   # (pairs: the method's label; line-ups: the photo's place in the trial)
            else:
                raise ValueError("that isn't one of the choices")
            rec = {"id": tr["id"], "kind": tr["kind"], "who": tr.get("who"), "pick": got, "ms": ms if isinstance(ms, int) else None,
                   "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            with open(self.t["results"], "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec) + "\n")
                f.flush()
                os.fsync(f.fileno())
            if self.order and self.order[0] is tr:
                self.order.pop(0)
                self.answered += 1
            return rec


def handler(test):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, kind="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                return self.send(200, PAGE, "text/html; charset=utf-8")
            if self.path == "/next":
                return self.send(200, test.next())
            m = re.fullmatch(r"/pic/([0-9a-f]{16})\.jpg", self.path)
            if m and m.group(1) in test.t["ids"]:
                try:
                    with open(os.path.join(test.t["pictures"], m.group(1) + ".jpg"), "rb") as f:
                        return self.send(200, f.read(), "image/jpeg")
                except OSError:
                    pass
            self.send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/answer":
                return self.send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 < n < 10000:
                    raise ValueError("that answer wasn't readable")
                body = json.loads(self.rfile.read(n))
                self.send(200, test.answer(str(body.get("t")), body.get("pick"), body.get("ms")))
            except (ValueError, TypeError) as e:
                self.send(400, {"error": str(e)})
    return H


def main(argv=None):
    ap = argparse.ArgumentParser(description="The people's likeness test (Studio 0.67, B12).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("trials")
    s.add_argument("--port", type=int, default=8802)
    s.add_argument("--seed", type=int, default=None)
    m = sub.add_parser("summary")
    m.add_argument("trials")
    a = ap.parse_args(argv)
    t = load(a.trials)
    if a.cmd == "summary":
        r = summary(t)
        n = len(answers(t["results"]))
        print(f"{n} answers")
        for (x, y), (wx, wy, ties) in sorted(r["pairs"].items()):
            print(f"  {x} against {y}: {wx} to {wy}, {ties} can't tell")
        for k, v in sorted(r["bt"].items(), key=lambda kv: -kv[1]):
            print(f"  Bradley-Terry {k}: {v:.2f}")
        for k, (hit, tries, chance) in sorted(r["lineup"].items()):
            print(f"  line-up {k}: {hit} of {tries} right ({hit / tries:.0%} against {chance:.0%} by chance)" if tries else f"  line-up {k}: none answered")
        return 0
    if 8722 <= a.port <= 8799:
        print("Ports 8722-8799 are kept for the owner's tracker: pick another.", file=sys.stderr)
        return 2
    test = Test(t, a.seed)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), handler(test))
    print(f"The likeness test: http://127.0.0.1:{a.port}/ ({test.answered} of {test.total} answered so far)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
