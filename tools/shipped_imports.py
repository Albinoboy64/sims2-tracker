"""Can the player's copy import everything its own code imports? (audit of 8.47, items 1 and 53)

The tests run from the source folder, where every module exists, so sims2pack.py was missing from every download from
7.99 to 8.47 without a test noticing: only a click on Save as a Sims2Pack found out. This reads every import in every
shipped Python file (the ones inside functions too, and Studio's server_parts, which run in one namespace) and finds
each one a home: another shipped file, or Python's standard library.

- check(files): the imports with no home, and the standard library parts the rest need. tests/test_shipped.py runs it.
- runtime_missing(python, wanted): which of those a Python can't import. The build asks the trimmed runtime it just
  made; the test asks this PC's Python with the parts the build leaves out blocked.
"""
import ast
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OTHER_PYTHON = ("studio/capture_helper/", "studio/hair_helper/")   # (each run by its helper's own Python, with its own packages)
NOT_ON_WINDOWS = {"fcntl", "termios", "pwd", "grp", "resource"}   # (always behind a try or an os.name check)

# Run by the Python being asked: argv[1] is {"wanted": [[module, name or None]], "blocked": [module]}.
_ASK = r"""
import importlib, json, sys
job = json.loads(sys.argv[1])
class Blocked:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in job["blocked"]:
            raise ModuleNotFoundError("left out of the download: " + name, name=name)
sys.meta_path.insert(0, Blocked())
bad = []
for mod, name in job["wanted"]:
    try:
        m = importlib.import_module(mod)
        if name and name != "*" and not hasattr(m, name):
            importlib.import_module(mod + "." + name)
    except ImportError as e:
        bad.append([mod + ("." + name if name else ""), str(e)])
print(json.dumps(bad))
"""


def _imports(path, rel):
    """[(module, name or None, line)] of every import in a file; "from . import x" is given its full name."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), rel)
    second = {id(n) for t in ast.walk(tree) if isinstance(t, ast.Try) for h in t.handlers
              if getattr(h.type, "id", "") in ("ImportError", "ModuleNotFoundError") for b in h.body for n in ast.walk(b)}
    for node in ast.walk(tree):
        if id(node) in second:   # the second try after "except ImportError": the first one is what the download uses
            continue
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name, None, node.lineno
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                folder = rel.split("/")[:-node.level]
                base = ".".join(folder + ([base] if base else []))
            for a in node.names:
                yield base, a.name, node.lineno


def _file_of(module, have):
    """The file (as in `have`) a module is, "" for a folder of modules with no __init__.py, or None."""
    p = module.replace(".", "/")
    for f in (p + ".py", p + "/__init__.py"):
        if f in have:
            return f
    return "" if any(f.startswith(p + "/") and f.endswith(".py") for f in have) else None


def check(files, root=ROOT):
    """(missing, wanted): "file:line imports x" for each import of the shipped `files` that isn't shipped, and the
    standard library parts they need, [(module, name or None)]."""
    have = set(files)
    missing, wanted = [], set()
    for rel in sorted(f for f in files if f.endswith(".py") and not f.startswith(OTHER_PYTHON)):
        for mod, name, line in _imports(os.path.join(root, *rel.split("/")), rel):
            top = mod.split(".")[0]
            home = _file_of(mod, have)
            in_folder = os.path.exists(os.path.join(root, *mod.split("."), (name or "?").replace("*", "?") + ".py"))
            if home == "" or home and in_folder:     # a folder: a module asked of it has to be a shipped file in it
                if name and _file_of(mod + "." + name, have) is None:
                    missing.append(f"{rel}:{line} imports {mod}.{name}")
            elif home is None:
                if top in sys.stdlib_module_names and not os.path.exists(os.path.join(root, top + ".py")):
                    if top not in NOT_ON_WINDOWS:
                        wanted.add((mod, name))
                else:
                    missing.append(f"{rel}:{line} imports {mod}")
    return missing, sorted(wanted, key=lambda w: (w[0], w[1] or ""))


def left_out(skip_dirs, skip_files):
    """The top-level modules the build leaves out of its Python, from its own lists."""
    return sorted(set(skip_dirs) | {f.rsplit(".", 1)[0] for f in skip_files if f.endswith((".py", ".pyd"))})


def runtime_missing(python, wanted, blocked=()):
    """[[what, why]] of the `wanted` parts of the standard library that `python` can't import."""
    r = subprocess.run([python, "-B", "-I", "-c", _ASK, json.dumps({"wanted": wanted, "blocked": list(blocked)})],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError("Couldn't ask the Python in the download what it can import: " + r.stderr.strip()[-600:])
    return json.loads(r.stdout)
