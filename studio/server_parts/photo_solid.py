# Sims 2 Tracker Studio's server: a photo Sim's solid beard (P9, 30 Dec 2026), for one too thick or long to paint.
# One part of studio_server.py, run in its namespace (see SERVER_PARTS there).
#
# The game's own full beard has a mesh, which moves with the mouth, and comes in its four hair colours and grey for elders. A photo Sim keeps the
# photo's outline ("solid", studio/beardshape.py) beside the nearest painted one ("beard", as before). It's worn as their glasses are
# (studio/worn.py), as a menu of its own that the window doesn't list under Glasses and jewellery. The game's longer one (amfacebeardlong) has
# no catalogue entry in any pack, so the full one is stretched instead.

SOLID_MENU = "beard"
SOLID_COLOURS = ("black", "brown", "blond", "red")
# Into the game: off until a sitting on the Legacy copy sees it on the Sim, moving with the mouth and against the chest. Until then they go in with
# the game's nearest painted one, and the page says so.
SOLID_IN_GAME = False


def solid_looks():
    """photo_accessories()'s looks for it: by hair colour, adults', and grey for elders."""
    return {"beardfull_" + c: {"name": "Full beard, " + c, "at": {"4m" if c == "grey" else "3m": ["amfacebeardfull_" + c]}} for c in SOLID_COLOURS + ("grey",)}


def solid_items():
    return {"amfacebeardfull_" + c: {"mesh": "amfacebeardfull", "mask": None, "solid": True, "mats": {"beard": ["amfacebeardfull-" + c, 0, 1.0, [1, 1, 1]]}} for c in SOLID_COLOURS + ("grey",)}


def solid_worn(spec, stage):
    """{"beard": look} for a photo Sim's solid beard at a life stage (men, adults and elders only), or {}."""
    if not spec.get("solid") or spec.get("sex") != "m" or stage not in (3, 4):
        return {}
    return {SOLID_MENU: "beardfull_" + ("grey" if stage == 4 else spec["hair"])}
