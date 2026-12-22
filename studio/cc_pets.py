"""(8.47) The checker's side of petcoats.py: a pet's coat colour, as the game's own shown ones have it."""
from studio import cc_check

T, Bad = cc_check.T, cc_check.Bad
# every value the game's 578 coat colour overlays use (the Legacy copy, 22 Dec 2026)
FIELDS = {"age", "bin", "category", "coatcolor", "creator", "family", "flags", "gender", "genetic", "hairtone", "layer", "materialkeyidx", "name", "parts",
          "skintone", "species", "subtype", "type"}
MORE = {"petcoats", "priority"}
VALUES = {"species": {6, 8}, "subtype": {10}, "age": {24, 56}, "gender": {3}, "category": {7}, "flags": {0}, "layer": {0}, "bin": {0}, "genetic": {0.0},
          "materialkeyidx": {0}, "type": {"textureoverlay"}, "parts": {2, 8, 320, 328, 512, 4416, 9216, 11264}, "petcoats": {1, 2, 4, 8, 16, 31}, "priority": {0},
          "coatcolor": set(range(1, 22)), "creator": {cc_check.ZERO_GUID}, "hairtone": {cc_check.ZERO_GUID}, "skintone": {cc_check.ZERO_GUID}}
TEXT = {"type", "name", "family", "creator", "hairtone", "skintone"}
MOST_PARTS = 32


def check_overlay(props, raw, entries, g, i, mine):
    """One overlay of a coat, for cc_check.check_xtol: exactly the game's fields and values, and a list naming only its own material."""
    what = "pet coat"
    if not FIELDS <= set(props) <= FIELDS | MORE:
        raise Bad(f"The {what} doesn't have the fields the game's own have.")
    for k, v in props.items():
        if type(v) is not (float if k == "genetic" else str if k in TEXT else int):
            raise Bad(f"The {what} holds a value of a kind the game's own don't use.")
        if k in VALUES and v not in VALUES[k]:
            raise Bad(f"The {what} has a setting the game's own never use.")
    cc_check.printable(props["name"], what)
    if not props["name"].lower().startswith("s2t_"):
        raise Bad(f"The {what} “{props['name']}” isn't named the way the tracker names things.")
    if not cc_check.GUID.fullmatch(props["family"]):
        raise Bad(f"The {what} has no family ID.")
    idr = [e for e in entries if e[:3] == (T["3IDR"], g, i)]
    refs = [tuple(r) for r in cc_check.read_idr(raw[idr[0][4]:idr[0][4] + idr[0][5]])] if idr else []
    if not 1 <= len(refs) <= cc_check.MAX_XTOL_REFS or len(set(refs)) != 1 or refs[0][0] != T["TXMT"] or refs[0] not in mine:
        raise Bad(f"The {what}'s list of parts isn't just a material of its own.")
    return what


def check_package(parsed, mine):
    """The whole package once each part has passed: one coat and nothing else, every overlay of it listed for Create-a-Pet."""
    coats = [p for k, p in parsed.items() if k[0] == T["XTOL"]]
    if len({(p["family"], p["species"], p["coatcolor"]) for p in coats}) != 1 or not 2 <= len(coats) <= MOST_PARTS:
        raise Bad("The package holds more than one pet coat, or only part of one.")
    if len({(p["parts"], p.get("petcoats")) for p in coats}) != len(coats):
        raise Bad("The pet coat has two pictures for the same part.")
    kinds = [k[0] for k in mine]
    if set(kinds) - {T["XTOL"], T["3IDR"], T["BINX"], T["TXMT"], T["TXTR"]} or kinds.count(T["BINX"]) != len(coats) or kinds.count(T["TXMT"]) != len(coats) \
            or kinds.count(T["3IDR"]) != 2 * len(coats):
        raise Bad("The pet coat's package holds something more than its pictures, materials and entries.")
