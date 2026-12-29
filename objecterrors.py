"""The game's object error logs (Logs\\ObjectError_<neighbourhood>_t<tick>.txt), read and explained (outstanding 45).

The game writes one when an object's or a Sim's script stops with an error, only while testingcheats is on. Layout,
from 11 real logs of 2008 (build 1.13 and 1.17) and the text the Legacy Collection's own program holds:

    Build: 1.17.0.66                       the program's build, then the date it was built (not when the error was)
    at Oct 11 2008,15:12:07
    Object id: 24
    name: N003_User00459 - Example         a Sim's name is their character file, then their first name
    Stack size: 4
    Error: Slot number out of range.       may run over several lines (a Lua script's error does)
    Iterations: 1923
      Frame 3:                             the step it stopped at comes first, then what called it, down to Frame 0
        Stack Object id: 24
        Stack Object name: ...             (left out when there isn't one)
        Node: 0
        Tree: id 280 name 'Idle' version 2
        from global                        where the tree is: "global", a semi-global's name, or the object's own name
        Prim state: 0
        Params: ...    Locals: ...

and then what the object, the Sim and the lot held, which isn't read. A shared tree's file group follows from the name
after "from": the game's globals are 0x7FD46CD0, and any other is 0x7F000000 with the name's CRC-24 (checked: of the
26 trees the real logs name, 25 are in the game's own objects.package at the place this gives, and the other is a mod's).
So each step can be looked up among the behaviours the Downloads check found in each package. Only reads, never raises.
"""
import os
import re

import ccscan
import loadorder

NAME_RE = re.compile(r"ObjectError_.{1,200}\.txt", re.I)
MAX_LOGS = 50                 # the newest ones read
READ = 64 << 10               # bytes of each: the steps come first, and a real log's take under 6 KB
MAX_FRAMES = 128
RAW_LINES = 6
GLOBALS = 0x7FD46CD0
BHAV = ccscan.T["BHAV"]
HOOD_RE = re.compile(r"ObjectError_([A-Z]\d{3})_t", re.I)   # (28 Dec 2026: seen in the Legacy Collection; the error about an object names no neighbourhood inside)
SIM_RE = re.compile(r"([A-Z]\d{3})_User\d+(?: - (.*))?", re.I)
SCRIPT_RE = re.compile(r"Problem executing script \((.{1,120}?)\)")

# What the game's own words mean, by what they start with or hold. The list of errors is the one in the Legacy
# Collection's program; one that isn't here is shown in the game's words alone.
WHY = (
    (r"Problem (executing|parsing) script", "A script stopped with an error."),
    (r"Undefined transition", "Its instructions led to a step that isn't there."),
    (r"Transition to node that does not exist", "Its instructions led to a step that isn't there."),
    (r"Too many iterations|Invalid number of loops", "It went round the same steps too many times, so the game stopped it."),
    (r"Behavior not found|Tree not found|Named tree does not exist|Bad (gosub|alert) tree number|Bad parameter to call named tree",
     "It needed instructions that aren't there. A mod with a part missing, or made for another pack, can do this."),
    (r"Tree table not found|Reference to tree table entry|NULL tree table entry", "Its menu points to something that isn't there."),
    (r"Max stack depth exceeded|Stack overflow|Stack underflow", "Its instructions called one another too many times over."),
    (r"Slot number out of range|Bad target slot|Invalid routing slot|Missing requested bone for slot|No bone on model",
     "It looked for a place on an object, such as somewhere to stand or put something, that the object doesn't have."),
    (r"No stack object present|Reference to target object when none|Reference to stack object out of range|Invalid object id|"
     r"Could not find object reference|Stack object for routing|Event Tree handler called on deleted|Target object out of world|"
     r"Trying to route while out of world",
     "It was dealing with another object or Sim that had gone."),
    (r"Object referred to must be a person|Temp0 does not point at a Sim|Cant run Reach/Drop on non Sim", "It expected a Sim and found something else."),
    (r"Career id not found|Job data not found|Missing Job Title",
     "It couldn't find a career. A custom career that has left Downloads can do this."),
    (r"Attempting to create object type that's been unlinked|You sent me a crappy GUID", "It tried to make an object that isn't in the game."),
    (r"Inventory|Bad parameter value set in Manage Inventory|Temporary token field|Trying to (save a temp|overwrite an inventory) token",
     "It looked for something in an inventory that isn't there."),
    (r"Missing neighbor|Neighborhood data index|The relationship matrix|Bad family id|Invalid Lot ID",
     "It looked for a Sim, family or lot that the neighbourhood doesn't have."),
    (r".*(animat|bone|IK target|model|Mesh Group)", "A part of a model or one of its animations is missing or doesn't suit it."),
    (r"Can't place in world", "It couldn't find room to put something down."),
    (r"Tree break encountered|Hit Break Point|Hit data break point", "A stop left in for testing was reached."),
    (r"Divide by zero|.*out of (expected )?range|Bad operator|Bad room|Random number range|Illegal owner field|Expression attempting to write",
     "It used a value the game doesn't allow."),
)


def _lines(path):
    """The first READ bytes of a log as lines, or None. The game puts a stray byte or two in some names, so each line
    is read as UTF-8 on its own, then as Windows-1252."""
    try:
        with open(path, "rb") as f:
            raw = f.read(READ)
            whole = not f.read(1)
    except OSError:
        return None
    if b"\x00" in raw[:4096]:
        return None
    out = []
    for x in raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n"):
        try:
            out.append(x.decode("utf-8"))
        except UnicodeDecodeError:
            out.append(x.decode("cp1252", errors="replace"))
    return out if whole else out[:-1]   # (the last line may be cut short)


def parse(lines):
    """{"name", "error" (its lines), "frames": [{"object", "name", "from", "tree", "node"}] (the step it stopped at first)} from a
    log's lines. Anything the log doesn't say is None or empty."""
    out = {"name": None, "error": [], "frames": []}
    frame, in_error = None, False
    for line in lines:
        text = line.strip()
        if frame is None and text.startswith("Iterations:"):
            in_error = False
        elif re.fullmatch(r"Frame -?\d+:", text) and line[:1] == " ":
            in_error = False
            if len(out["frames"]) >= MAX_FRAMES:
                break
            frame = {"object": None, "name": "", "from": "", "tree": None, "node": None}
            out["frames"].append(frame)
        elif frame is not None:
            if line and line[:1] != " ":            # what the object held starts here
                break
            if text.startswith("Stack Object name:"):
                frame["object"] = text[18:].strip()[:200] or None
            elif m := re.fullmatch(r"Node: (-?\d{1,9})", text):
                frame["node"] = int(m.group(1))
            elif m := re.fullmatch(r"Tree: id (-?\d{1,9}) name '(.*)' version -?\d{1,9}", text):
                frame["tree"], frame["name"] = int(m.group(1)), m.group(2)[:200]
            elif text.startswith("from ") and not frame["from"]:
                frame["from"] = text[5:].strip()[:200]
        elif text.startswith("Error:"):
            in_error = True
            out["error"] = [text[6:].strip()[:300]]
        elif in_error:
            if text and len(out["error"]) < RAW_LINES:
                out["error"].append(text[:300])
        elif text.startswith("name:") and out["name"] is None:
            out["name"] = text[5:].strip()[:200]
    return out


def tree_key(frame):
    """(group, instance) of the behaviour one step ran, or None ("No behavior" has no place)."""
    n, where = frame["tree"], frame["from"]
    if n is None or not 0 <= n <= 0xFFFF or not where:
        return None
    if where.lower() == "global":
        return GLOBALS, n
    return 0x7F000000 | ccscan.crc24(where.lower().encode("cp1252", "replace")), n


def why(error):
    """The game's error in plain words, or None when its own words are all there is."""
    for pattern, words in WHY:
        if re.match(pattern, error, re.I):
            return words
    return None


def _who(name):
    """{"name", "sim", "folder"}: a Sim by first name and neighbourhood, anything else by its own name."""
    m = SIM_RE.fullmatch(name or "")
    if m:
        return {"name": (m.group(2) or "").strip() or "A Sim", "sim": True, "folder": m.group(1).upper()}
    return {"name": name or "Something without a name", "sim": False, "folder": None}


def _found(user_dir, since):
    """[(modified time, path, name)] of the object error logs written since `since`."""
    folder = os.path.join(user_dir, "Logs") if user_dir else None
    found = []
    try:
        for e in os.scandir(folder) if folder else ():
            if NAME_RE.fullmatch(e.name) and e.is_file():
                t = e.stat().st_mtime
                if t >= since:
                    found.append((t, e.path, e.name))
    except OSError:
        return []
    return found


def any_since(user_dir, since):
    return bool(_found(user_dir, since))


def read(user_dir, since=0):
    """The object errors in a user folder's logs written since `since`, the same error at the same step told once:
    [{"error" (the game's words), "why" (plain ones or None), "count", "t" (the newest), "who": [names], "sims" (they're all Sims),
    "script" (a Lua script stopped), "folder" (its neighbourhood, "" for more than one, None when it isn't said), "frames", "logs": [{"file", "t"}], "lines" (the newest log's first lines)}],
    newest first. A log it can't make sense of is still listed, by its first lines."""
    groups = {}
    for t, path, name in sorted(_found(user_dir, since), reverse=True)[:MAX_LOGS]:
        lines = _lines(path) or []
        got = parse(lines)
        error = got["error"][0] if got["error"] else ""
        top = got["frames"][0] if got["frames"] else None
        script = SCRIPT_RE.match(error)   # (a script is at fault whichever step ran it, so it's told once)
        key = (error,) if script else (error, top["from"], top["tree"]) if error and top else (name,)
        g = groups.get(key)
        if g is None:
            words = [f"The script {script.group(1)} stopped with an error."] if script else [why(error)]
            g = groups[key] = {"error": error, "more": got["error"][1:], "why": words[0], "script": bool(script), "count": 0, "t": t, "who": [], "sims": True,
                               "folder": None, "frames": got["frames"], "logs": [],
                               "lines": [x.strip()[:200] for x in lines if x.strip()][:RAW_LINES]}
        g["count"] += 1
        g["logs"].append({"file": name, "t": t})
        w, m = _who(got["name"]), HOOD_RE.match(name)
        hood = w["folder"] or (m.group(1).upper() if m else None)
        if hood:
            g["folder"] = hood if g["folder"] in (None, hood) else ""   # ("": more than one)
        if got["name"] is not None:
            g["sims"] = g["sims"] and w["sim"]
            if w["name"] not in g["who"]:
                g["who"].append(w["name"])
    return list(groups.values())


def match(groups, cache, folder, known=None, checked=None, has=None, left=None):
    """Adds to each error the Downloads files that change what it was running: "files": [{"file", "mod", "how", "newer"}],
    where how is "stopped" (it changes the step the error stopped at), "before" (a step on the way there) or "object" (it holds
    an object of the same name), the surest first; "newer" is a file that reached Downloads, or was changed, after the
    newest of these errors. `cache` is the last Downloads check's records {file: {"rec": ccscan.read_package's}}, `known` its
    known mods (knownmods.find), `checked` whether there was a check at all (an empty Downloads has no records), `has` a
    function giving {(group, instance): is it one of the game's own behaviours} for a set of them, or None when it can't tell.
    Each step gets "files" (the one the game uses first: it reads that one last) and "own" (True, False, or None: not known).
    "gone" is a file that changed a step at that check and has left Downloads since. left (2267): files that had left by that
    check, as an earlier one read them, {file: {"rec", "t": when it was seen to be gone}}: only for errors from before that."""
    left = {r: e for r, e in (left or {}).items() if r not in (cache or {}) and isinstance(e, dict) and isinstance(e.get("t"), (int, float))}
    wanted, names = {}, {}
    for g in groups:
        for f in g["frames"]:
            k = tree_key(f)
            if k:
                wanted[k] = []
        for n in _objects(g):
            names[n] = []
    usable = damaged = 0
    if wanted or names:
        for rel, kept in [*(cache or {}).items(), *left.items()]:
            rec = kept.get("rec") if isinstance(kept, dict) else None
            if not isinstance(rec, dict):
                continue
            usable += rel not in left
            try:
                for t, grp, i, *_ in rec.get("beh") or ():
                    if t == BHAV and (grp, i) in wanted:
                        wanted[(grp, i)].append(rel)
                for _guid, n in rec.get("guids") or ():
                    if str(n).strip().lower() in names:
                        names[str(n).strip().lower()].append(rel)
            except (TypeError, ValueError):   # a damaged record: the next check writes it again
                damaged += rel not in left
                continue
    own = (has(set(wanted)) if has and wanted else None) or {}
    mods = {f: e.get("name") for e in known or () if isinstance(e, dict) for f in e.get("files") or ()}
    for g in groups:
        g["checked"] = (bool(cache) if checked is None else checked) and not (damaged or cache and not usable and (wanted or names))   # (2211: notes it can't use say nothing)
        g["gone"] = None
        found = {}
        for n, f in enumerate(g["frames"]):
            f["files"] = sorted({r for r in wanted.get(tree_key(f), ()) if r not in left or g["t"] <= left[r]["t"]}, key=loadorder.key, reverse=True)
            f["own"] = own.get(tree_key(f))
            for rel in f["files"]:
                found.setdefault(rel, "before" if n else "stopped")
        for n in _objects(g):
            for rel in names[n]:
                found.setdefault(rel, "object")
        g["files"] = []
        for how in ("stopped", "object", "before"):
            for rel in (r for r, h in found.items() if h == how):
                try:
                    st = os.stat(os.path.join(folder, rel))
                except (OSError, ValueError):   # it has left Downloads since the check
                    if how != "object":
                        g["gone"] = g["gone"] or {"file": rel, "how": how}
                    continue
                g["files"].append({"file": rel, "mod": mods.get(rel), "how": how,
                                   "newer": _arrived(st) > g["t"]})
        g["verdict"] = verdict(g)
    return groups


def _arrived(st):
    """When a file was last changed or reached this folder, whichever is later."""
    return max(st.st_mtime, getattr(st, "st_birthtime", st.st_ctime))


def _objects(g):
    """The names, in small letters, of the things that aren't Sims in one error: the one it's about, and what it was using."""
    got = [] if g["sims"] else list(g["who"])
    if g["frames"] and g["frames"][0]["object"]:
        got.append(g["frames"][0]["object"])
    return {n.strip().lower() for n in got if n and not SIM_RE.fullmatch(n) and len(n.strip()) > 3}


def verdict(g):
    """What to make of it, in a sentence or two. It never says more than the match shows."""
    if not g["frames"] and not g["lines"]:
        return "This log is empty, or isn't written in a way the tracker can read."
    if not g["frames"]:
        return "The tracker couldn't follow this log, so only its first lines are here."
    if not g["files"] and not any(tree_key(f) for f in g["frames"]):
        return "This log stops before it says which steps were running, so the tracker can't tell what was behind it."
    if not g["files"] and g["gone"]:
        return (f"{os.path.basename(g['gone']['file'].replace(chr(92), '/'))} changed {'the very step it stopped at' if g['gone']['how'] == 'stopped' else 'a step it ran on the way there'}, "
                "and it has left Downloads since, so it may already be put right.")
    if not g["files"] and not g["checked"]:
        return "Check Downloads, and the tracker can say whether one of your files is involved."
    if not g["files"]:
        other = next((f for f in g["frames"] if f["own"] is False and not f["files"]), None)
        if other:   # a tree the game doesn't have, that no package in a shared group has either
            return (f"One of the steps it ran, “{other['name']}”, isn't the game's own, so a mod or a custom object is behind it. "
                    "The tracker couldn't find which file: it may have left Downloads since.")
        if g["script"]:
            return "At the last check, nothing in Downloads changed the steps that ran this script. The tracker can't tell which file a script itself came from."
        return "At the last check, nothing in Downloads changed the steps it was running, so the fault may be the game's own, or a file's that had left by then."
    first = g["files"][0]
    same = [f for f in g["files"] if f["how"] == first["how"]]
    n = len(same)
    name = os.path.basename(first["file"].replace("\\", "/"))
    of = f", part of {first['mod']}," if first["mod"] else ""
    who = name + of if n == 1 else f"{name}{of} and {n - 1} other file{'' if n == 2 else 's'}"
    s = "s" if n == 1 else ""
    if first["how"] == "stopped" and n > 1:   # (2212: all of them change the same step, and the last one read is the one that counts)
        out = f"{n} of your files change the very step it stopped at. The game reads {name}{of} last, so it uses that one: look there first."
    elif first["how"] == "stopped":
        out = f"{who} change{s} the very step it stopped at, so look there first."
    elif first["how"] == "object":
        out = f"{who} hold{s} an object with this name, so that may be the one."
    else:
        out = f"{who} change{s} a step it ran on the way there, so {'it' if n == 1 else 'they'} may be involved."
    if first["how"] == "stopped" and g["gone"] and g["gone"]["how"] == "stopped" and loadorder.key(g["gone"]["file"]) > loadorder.key(first["file"]):
        out += f" The one the game was using, {os.path.basename(g['gone']['file'].replace(chr(92), '/'))}, has left Downloads since."
    if all(f["newer"] for f in same):
        out += f" {'That file has' if n == 1 else 'Those files have'} been added or changed since, so it may already be put right."
    return out


def explain(user_dir, since, cache, folder, known=None, checked=None, has=None, left=None):
    """read() and match() together, ready for the page: each step with its files, and no more of them than are worth
    showing."""
    out = match(read(user_dir, since), cache, folder, known, checked, has, left)
    for g in out:
        g["steps"] = len(g["frames"])
        g["frames"] = [{k: f[k] for k in ("name", "from", "object", "files", "own")} for f in g["frames"][:20]]
        g["files"], g["who"], g["people"] = g["files"][:6], g["who"][:4], len(g["who"])
        g["logs"] = g["logs"][:20]
    return out
