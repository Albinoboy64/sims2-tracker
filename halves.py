"""Find the troublemaker by halves (end-of-work plan, phase 4c item 4).

When something goes wrong in the game and the Downloads check can't say which file causes it, the player can look
for it by halves: half of the suspects are set aside, the player plays, then says whether the problem still
happens. If it's gone, the troublemaker is in the half that was set aside; if not, it's in the other half. Each
round halves the suspects, so 1,000 files take about ten rounds.

This module is only the bookkeeping, kept per game folder in the tracker's settings (KEY + id). The moves go through
the change set (modchanges.Changes: put_aside, and Undo between rounds), so whatever happens the player's files come
back with one Undo, and the page's usual Undo still works. Files a neighbourhood uses are left out unless the player
says to include them: setting those aside and then saving would change the Sims and lots that use them.

One problem file is assumed. If the last suspect was never set aside in a round where the problem went away, one more
round sets it aside alone: if the problem still happens then, it isn't one of these files.
"""
import time

KEY = "halves:"
MOST = 20000            # suspects in one search (a Downloads folder bigger than this is searched in its first part)


def key(inst):
    return f"{KEY}{int(inst)}"


def start(files, left_out=0, scope="all", used=False):
    """A new search over `files` (Downloads-relative paths). left_out: files a neighbourhood uses, not searched.
    used: the player chose to search those too, so the page warns them not to save while a round is open."""
    suspects = sorted(dict.fromkeys(f for f in files if isinstance(f, str)), key=str.lower)[:MOST]
    return {"suspects": suspects, "round": 0, "aside": [], "confirmed": False, "left_out": int(left_out),
            "scope": scope, "started": round(time.time()), "set": None, "result": None, "first": len(suspects),
            "used": bool(used)}


def next_half(state):
    """The files to set aside for the next round: half of the suspects, or the last one alone to confirm it."""
    s = state["suspects"]
    if len(s) == 1:
        return list(s)
    return s[:len(s) // 2]


def answer(state, still):
    """The player's answer after a round: still=True when the problem still happens with state["aside"] set aside.
    Returns the new state; state["result"] is set once the search is over ("found" or "not_here")."""
    aside, s = state["aside"], state["suspects"]
    if not aside:
        raise ValueError("nothing was set aside in this round")
    got = dict(state, round=state["round"] + 1, aside=[])
    if still:
        rest = [f for f in s if f not in set(aside)]
        if not rest:   # gone with nothing left: the problem isn't any of these files
            return dict(got, suspects=[], result="not_here")
        got["suspects"] = rest
    else:
        got["suspects"] = list(aside)
        got["confirmed"] = len(aside) == 1
    if len(got["suspects"]) == 1 and got["confirmed"]:
        got["result"] = "found"
    return got


def rounds_left(state):
    """About how many more rounds, counting the one that confirms the last file."""
    n, k = len(state["suspects"]), 0
    while n > 1:
        n -= n // 2   # (the larger half, at worst)
        k += 1
    return k + (0 if state.get("confirmed") else 1)


def public(state):
    """What the page shows: no long lists."""
    if not state:
        return None
    return {"round": state["round"], "suspects": len(state["suspects"]), "aside": len(state["aside"]),
            "left_out": state["left_out"], "first": state["first"], "rounds_left": rounds_left(state) if state["suspects"] else 0,
            "result": state["result"], "file": state["suspects"][0] if state["result"] == "found" else None,
            "scope": state["scope"], "started": state["started"], "used": bool(state.get("used"))}
