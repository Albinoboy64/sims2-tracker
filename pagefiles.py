"""The tracker's page put together from its parts (8.31).

index.html is kept short: where a block of the page's styles or script was, a line such as

    <!-- include page/tracker.css -->

stands for that file, whose text goes in its place exactly as it is. The tracker serves the page put back together,
so the browser still gets one page: its scripts are still inline and allowed by their hashes (server.csp_for), and
the page is the same, byte for byte, as when it was one file. Anything that reads the page's text (the phone view's
memory words, the release script, the tests and tools) reads it through page_bytes() or page_text(), never
index.html on its own.

Parts live in page/ beside index.html. A part can't include another, and a part that's missing is an error rather
than a blank, as the page would be broken without it.

Studio's Scene script works the same way (8.33): studio/web/scene.js has lines such as "// include scene/posing.js"
for its parts in studio/web/scene/, and Studio serves it put back together. The Lot maker too (8.37): lotmaker.js
includes "// include lotmaker/editing.js" from studio/web/lotmaker/, the video editor's videoedit.js its parts in
studio/web/videoedit/, and Make for the game's maker.js its parts in studio/web/maker/."""
import os
import re

_PART = rb"((?:page|scene|lotmaker|videoedit|maker)/[A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-]+)*\.(?:css|js))"
INCLUDE = re.compile(rb"^[ \t]*(?:<!-- include " + _PART + rb" -->|// include " + _PART + rb")\r?\n", re.M)


def _part(m):
    return (m.group(1) or m.group(2)).decode("ascii")


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def part_names(here, name="index.html"):
    """The parts the page file includes, in order, as written in it (like "page/tracker.css")."""
    return [_part(m) for m in INCLUDE.finditer(_read(os.path.join(here, name)))]


def stamp(here, name="index.html"):
    """A key that changes when the page file or any of its parts does (each file's change time and size)."""
    out = []
    for rel in [name] + part_names(here, name):
        st = os.stat(os.path.join(here, rel))
        out.append((rel, st.st_mtime_ns, st.st_size))
    return tuple(out)


def page_bytes(here, name="index.html"):
    """The page as the browser gets it: the page file with each include line replaced by its part."""
    body = _read(os.path.join(here, name))
    return INCLUDE.sub(lambda m: _read(os.path.join(here, _part(m))), body)


def page_text(here, name="index.html"):
    return page_bytes(here, name).decode("utf-8")


def where(here, line, name="index.html"):
    """Which file a line of the put-together page comes from: "page/x.js line 12" or "index.html line 40"."""
    body = _read(os.path.join(here, name))
    out, src, pos = 1, 1, 0   # (the put-together page's line and index.html's line at pos)
    for m in INCLUDE.finditer(body):
        before = body[pos:m.start()].count(b"\n")
        if line < out + before:
            return f"{name} line {src + line - out}"
        out, src = out + before, src + before
        part = _part(m)
        n = _read(os.path.join(here, part)).count(b"\n")
        if line < out + n:
            return f"{part} line {line - out + 1}"
        out, src, pos = out + n, src + 1, m.end()
    return f"{name} line {src + line - out}"


# (8.34) A place in a page error's stack, as Edge writes it: the tracker's page ("http://127.0.0.1:8722/:4268:13",
# inline script lines counted in the whole page) or one of Studio's scripts ("http://.../studio/scene.js:120:5").
_PLACE = re.compile(r"https?://[^\s/()]+/(?:(studio/[A-Za-z0-9_\-]+\.js)|(?:index\.html)?(?=[?#:]))(?:[?#][^\s():]*)?:(\d+):(\d+)")


def places(here, text):
    """A page error's stack with each place named by the file it's really in, so tracker.log says
    "page/table.js:25:13" rather than a line of the put-together page. Anything else is left as it is."""
    def one(m):
        try:
            if m.group(1):
                folder, name, prefix = os.path.join(here, "studio", "web"), m.group(1)[len("studio/"):], "studio/web/"
            else:
                folder, name, prefix = here, "index.html", ""
            rel, line = where(folder, int(m.group(2)), name).rsplit(" line ", 1)
            return f"{prefix}{rel}:{line}:{m.group(3)}"
        except (OSError, ValueError):
            return m.group(0)
    return _PLACE.sub(one, text)
