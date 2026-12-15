"""Run a release copy's own updater once, the way the tracker's Update button does (for tools/release_check.py).

    <copy>\\runtime\\python.exe -B update_drive.py <copy's app folder> <data folder> <tag>

It is copied into the copy's app\\tools by release_check.py and run with that copy's own Python, so the updater that
runs is the one players of that release have, unchanged. It asks GitHub for the release <tag> (not "latest", so an
older tag can be tried too), installs it into the copy's own folder and prints one line of JSON:
{"from", "ok", "message", "list": the release offered a file list the updater saw, "steps": its progress texts,
"log": its log lines}. It writes nothing outside the copy's folder and the data folder given.
"""
import json
import logging
import os
import re
import sys


def main():
    app, data, tag = sys.argv[1:4]
    os.chdir(data)
    sys.path.insert(0, app)
    lines = []

    class Keep(logging.Handler):
        def emit(self, record):
            lines.append(record.getMessage())
    logging.getLogger().addHandler(Keep())
    logging.getLogger().setLevel(logging.INFO)
    import updater
    with open(os.path.join(app, "server.py"), encoding="utf-8") as f:
        version = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)
    updater.API_LATEST = f"https://api.github.com/repos/{updater.REPO}/releases/tags/{tag}"
    u = updater.Updater(version, app, True, data)
    st = u.check()
    out = {"from": version, "list": bool(st.get("list_asset")), "steps": [], "log": lines}
    if st.get("error") or not st.get("available"):
        out.update(ok=False, message=st.get("error") or f"{version}'s updater didn't offer {tag} as an update.")
    else:
        ok, message = u.install(lambda pct, text: out["steps"].append(text))
        out.update(ok=ok, message=message)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
