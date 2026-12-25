"""Rotation's rounds: which play session belongs to which round (item 102).

The owner's rule (23 Dec 2026): a finished round stays finished, whoever moves in, moves out or is left out later.
A household that moves in joins the round being played, so that round ends once they've had a turn too; if the round is
already finished, they join the next one.

A round is finished once every household in the rotation has been played or skipped. Who is in the rotation today says
nothing about last month, so two things are kept:
- when each household was first seen on a lot (`arrivals`, from the map's states over time);
- a mark for each finished round (the tracker's own record, Store.rotation's "round_marks"):
  {"at": when the session that finished it began, "fams": the households it needed, "left": those it stopped needing
  because they were left out or moved out, if that's what finished it}.
Rounds up to the newest mark are read from the marks alone; the rule above is applied only after it. The newest mark
stands only while nothing has been played since: undoing a skip, or a play taken back, opens that round again, and so
does a household coming back whose leaving had finished it (407: Leave out, then Undo), unless it's put back with Add
back (932: came_back). For that, whom the unfinished
round needs is kept too ("open": {"at", "fams"})."""

MOST = 1000   # marks kept
SAME_SAVE = 15   # seconds: the game writes a lot, then the neighbourhood, so someone first seen that soon after a turn
                 # was there before it ended (408)


def arrivals(states):
    """{household: when it was first seen on a lot}, without those there from the first state on. `states`: hoodmap's,
    oldest first."""
    out, known = {}, set()
    for k, st in enumerate(states):
        homes = list((st.get("homes") or {}).values()) + [h for more in (st.get("homes_more") or {}).values() for h in more]
        for h in homes:
            if h[0] not in known:
                known.add(h[0])
                if k:
                    out[h[0]] = st["stamp"]
    return out


def clean(marks):
    """Stored marks that can be read, oldest first."""
    ok = [m for m in marks if isinstance(m, dict) and isinstance(m.get("at"), (int, float)) and isinstance(m.get("fams"), list)] if isinstance(marks, list) else []
    return sorted(ok, key=lambda m: m["at"])


def came_back(marks, fam):
    """The stored marks ({"main": [...], "away": [...], ...}) once a household is added back by hand: the rounds that were
    finished without them no longer wait for them (932)."""
    return {k: [{**m, "left": [f for f in m["left"] if f != fam]} if isinstance(m, dict) and isinstance(m.get("left"), list) else m for m in v]
            if isinstance(v, list) else v for k, v in marks.items()}


def _open(got):
    ok = isinstance(got, dict) and isinstance(got.get("at"), (int, float)) and isinstance(got.get("fams"), list)
    return got if ok else {"at": None, "fams": []}


def split(sessions, active, breaks, skipped, came, marks, opened=None):
    """Puts each session in its round. sessions: oldest first, each {"fam", "start", "first", "end"}; active: the
    households in the rotation now; breaks: when the player started a new round by hand; skipped(t0, t1): the households
    sitting out between two times; came: arrivals(); marks: clean(); opened: what the last call returned for it.
    Returns (rounds, marks to keep, is the last one finished, households that join at the next round, whom the round
    needs while it isn't finished: {"at", "fams"} or None). A round is
    {"n", "start", "fams": {household: [its sessions]}}; each session gets "round"."""
    def here(t):
        return {f for f in active if came.get(f, t) <= t + SAME_SAVE}

    def over(cur, need, t):
        return bool(need) and need <= set(cur["fams"]) | skipped(cur["start"], t)
    rounds, keep, began, prev = [], list(marks), None, None
    last_mark = marks[-1]["at"] if marks else None
    for ses in sessions:
        t0 = ses["start"] if ses["start"] is not None else ses["first"]
        cur = rounds[-1] if rounds else None
        forced = bool(cur) and any(cur["start"] < b <= t0 for b in breaks)
        done = bool(cur) and any(began <= m["at"] < ses["first"] for m in marks)
        if cur and not done and (last_mark is None or began > last_mark):
            need = here(prev["end"])
            done = over(cur, need, t0)
            if done:
                keep.append({"at": prev["first"], "fams": sorted(need)})
        if not cur or forced or done:
            start = max([b for b in breaks if b <= t0] + [t0]) if forced else t0
            rounds.append({"n": len(rounds) + 1, "start": start, "fams": {}})
            cur, began = rounds[-1], ses["first"]
        cur["fams"].setdefault(ses["fam"], []).append(ses)
        ses["round"] = cur["n"]
        prev = ses
    if breaks and (not rounds or breaks[-1] > rounds[-1]["start"]):   # a new round by hand, nothing played in it yet
        rounds.append({"n": len(rounds) + 1, "start": breaks[-1], "fams": {}})
    cur = rounds[-1] if rounds else {"n": 1, "start": None, "fams": {}}
    if not cur["fams"]:   # nothing played in it: finished only if everyone sits it out
        return rounds, _kept(keep, prev), over(cur, set(active), None), set(), None
    # the round now: the mark it has, if what it needed still holds, or finished just now
    own = [m for m in keep if m["at"] >= began and not set(_ids(m.get("left"))) & set(active)]
    opened = _open(opened)
    needed = set(_ids(opened["fams"])) if opened["at"] == prev["first"] else set()
    needed |= {f for m in keep if m["at"] >= began and m not in own for f in _ids(m.get("left"))}   # (515) opened again: it still needs the others who had left
    keep = [m for m in keep if m["at"] < began]
    need = next((n for n in [set(m["fams"]) & set(active) for m in own] + [here(prev["end"])] if over(cur, n, None)), None)
    if need is None:
        return rounds, _kept(keep, prev), False, set(), {"at": prev["first"], "fams": sorted(needed | here(prev["end"]))}
    left = {f for m in own for f in _ids(m.get("left"))} | needed - need - set(active)
    keep.append({"at": prev["first"], "fams": sorted(need), **({"left": sorted(left)} if left else {})})
    return rounds, _kept(keep, prev), True, set(active) - need - set(cur["fams"]) - skipped(cur["start"], None), None


def _ids(got):
    return [f for f in got if isinstance(f, int)] if isinstance(got, list) else []


def _kept(marks, last):
    return [m for m in marks if last and m["at"] <= last["first"]][-MOST:]
