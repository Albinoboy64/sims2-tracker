"""A suggested load order for Downloads: which files to rename so each clash goes the way the player wants.

The game reads Downloads in the order Windows lists each folder (see key), and where files hold the same part, the one
read last wins (research G8 follow-up 2, from the game's code). The custom content check groups clashing files by the exact set of files sharing a part,
so each clash is settled by one rule: its winner must come after the other files in it. Files that share nothing can be
in any order, so only the clashes matter.

The plan only renames files to load later (z_ in front of the name, as Load last does), never earlier: files are
settled one at a time, each after the files it must follow, and a file is only renamed if it doesn't already come
after them (as they'll be named by then). Clashes the player hasn't chosen for keep today's winner, so a plan never quietly changes one.

Some choices can't all hold: two clashes between the same files with opposite winners (A over B on one part, B over A
on another), or a circle (A after B, B after C, C after A). The order can't fix that: those clashes are reported as
"stuck", and need an updated version of a mod, a merged file, or one of the files put aside.
"""
import os

MAX_Z = 8   # z_, z_z_ ... up to eight times before giving up on a name


def _upper(name):
    """A name as NTFS compares it: each character in capitals on its own (never two for one, as upper() makes SS of ß)."""
    return "".join(u if len(u := c.upper()) == 1 else c for c in name)


def key(rel):
    """The game's reading order (research G8 follow-up 2). The game takes each folder's files and subfolders in the
    order Windows lists them, with no sorting of its own, and goes into a subfolder when its name comes up. On NTFS
    drives Windows lists names compared in capitals, so _ [ ] ^ and ~ come after the letters, and spaces, digits
    and - before them (10 before 9: numbers aren't read as numbers). So the key is the path's parts, each in
    capitals (a folder's name and a file's name are compared as names, then the folder's contents follow)."""
    return tuple(_upper(part) for part in rel.replace("/", "\\").split("\\"))


def later_name(rel, after, exists=lambda r: False, taken=()):
    """A new name for `rel` (a path inside Downloads) that the game reads after every path in `after`: z_ in front of
    the file name, then z_z_ and so on, in its own folder if that sorts late enough, otherwise in Downloads itself.
    (Not zz_: _ comes after the letters, so zz_ sorts before z_, while z_z_ comes after any z_ name.) Names that
    start with [ or another sign after Z (creator tags such as [Pfeil]) come after every z_ name, so then ~ goes in
    front too. None if there's none (more than MAX_Z would be needed)."""
    last = max(key(a) for a in after)
    taken = {key(t) for t in taken}
    folder, name = os.path.split(rel.replace("/", "\\"))
    for lead in ("", "~"):
        for base in dict.fromkeys([folder, ""]):
            for n in range(1, MAX_Z + 1):
                cand = os.path.join(base, lead + "z_" * n + name) if base else lead + "z_" * n + name
                if key(cand) > last and key(cand) not in taken and not exists(cand):
                    return cand
    return None


def _reaches(edges, a, b):
    """True if b can be reached from a following the 'must come after' edges."""
    seen, todo = {a}, [a]
    while todo:
        x = todo.pop()
        if x == b:
            return True
        for y in edges.get(x, ()):
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return False


def plan(clashes, exists=lambda r: False):
    """clashes: [{"files": [paths], "win": path or None, "chosen": bool}], in the order the check lists them (the
    most serious first). "win" is the file the player wants; without "chosen", today's winner (the last read) stays.

    Returns {"renames": [[old, new], ...] in the order to do them, "clashes": [{"win_now", "win_after", "state"}]}
    with one entry per clash. state: "ok" (already goes this way), "fixed" (the renames make it go this way),
    "stuck" (a choice that can't hold with the others) or "changed" (one the player didn't choose whose winner
    changes because of their choices). Raises ValueError if no free name loads late enough (very unlikely)."""
    files_of, win_of = [], []
    for c in clashes:
        fs = list(dict.fromkeys(c["files"]))
        files_of.append(fs)
        now = max(fs, key=key)
        win_of.append(c.get("win") if c.get("chosen") and c.get("win") in fs else now)
    # Rules, the player's choices first, then today's winners of the rest; a rule that would close a circle with the
    # ones already taken can't hold, so it's left out (and that clash reported).
    edges, accepted = {}, set()
    first = sorted(range(len(clashes)), key=lambda i: (not clashes[i].get("chosen"), i))
    for i in first:
        w = win_of[i]
        losers = [f for f in files_of[i] if f != w]
        if any(_reaches(edges, w, lo) for lo in losers):
            continue
        for lo in losers:
            edges.setdefault(lo, set()).add(w)
        accepted.add(i)
    # Settle the files one at a time, each only after every file it must follow (ties by today's order), so those
    # names are final by then. A file keeps its name if it already comes after them all; otherwise it gets z_.
    nodes = set(edges) | {w for ws in edges.values() for w in ws}
    before = {f: {lo for lo, ws in edges.items() if f in ws} for f in nodes}
    final, renames, done = {}, [], set()
    while len(done) < len(nodes):
        f = min((f for f in nodes if f not in done and before[f] <= done), key=key)   # always one: no circles
        after = [final.get(lo, lo) for lo in before[f]]
        if after and key(f) <= max(key(a) for a in after):
            new = later_name(f, after, exists, taken=list(final.values()))
            if not new:
                raise ValueError(f"There's no free name that loads {f} late enough.")
            final[f] = new
            renames.append([f, new])
        done.add(f)
    out = []
    for i, fs in enumerate(files_of):
        now, after = max(fs, key=key), max(fs, key=lambda f: key(final.get(f, f)))
        if i not in accepted:
            state = "stuck" if clashes[i].get("chosen") else ("changed" if after != now else "ok")
        else:
            state = "ok" if after == now else "fixed"
        out.append({"win_now": now, "win_after": after, "state": state})
    return {"renames": renames, "clashes": out}
