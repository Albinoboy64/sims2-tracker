"""Upload the B13 head renders to the scratch Studio (port 8801) and keep their IDs named in bench/heads-pics.json, so
the picture tidy-up keeps them."""
import base64, glob, json, os, sys, urllib.request
out, port = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8801
assert port >= 8801


def post(path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


ids = {}
for f in sorted(glob.glob(os.path.join(out, "*.jpg"))):
    with open(f, "rb") as fh:
        got = post("/api/studio/picture", {"data": base64.b64encode(fh.read()).decode()})
    ids[os.path.basename(f)[:-4]] = got["id"]
    post("/api/studio/bench", {"name": "heads-pics", "data": json.dumps({"ids": ids})})
print(len(ids), "uploaded")
