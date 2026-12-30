"""Adds the game's necklaces to Studio's glasses and jewellery table (P7, 30 Dec 2026): studio/web/accessories.json's "necklace" menu.

    python -B tools/make_necklace_table.py "<game folder>" [accessories.json]

Run it after make_accessory_table.py, which writes the rest. It also adds a fifth number to every material that cuts its see-through parts out
(the game's alpha test, 1-255: necklaces, and the chandelier, fan and shell earrings, drawn as solid plates until 9.08). Only the necklaces Create-a-Sim lists: the others in the game's files are sold in the
holiday shops or found (the research chat's survey, 30 Dec 2026). Reads the game's files and writes only the table."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE]
AGES = {1: "c", 2: "t", 3: "u", 4: "u"}
LOOKS = {"chain_gold": "Chain, gold", "chain_silver": "Chain, silver", "choker_pearl": "Choker, pearls", "choker_pink": "Choker, pink",
         "hemp_natural": "Beads, brown", "hemp_black": "Beads, blue", "seaglass_toothlong": "Pendant, claws", "seaglass_toothlong1": "Pendant, tusk"}


def cut(found, m):
    """[the alpha test] of a material that has one, else []."""
    import face3d
    from studio import worn
    p = face3d._txmt_props(worn._read(found, worn.T_TXMT, worn._key(m, worn.T_TXMT)))
    return [int(p["stdMatAlphaRefValue"])] if p.get("stdMatAlphaTestEnabled") == "1" else []


def main():
    if not 2 <= len(sys.argv) <= 3:
        return print(__doc__)
    import face3d
    from studio import worn
    install, out = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "studio", "web", "accessories.json")
    found, looks, items = worn._game(install), {}, {}
    for key, name in LOOKS.items():
        at = {}
        for stage, letter in AGES.items():
            for sex in "fm":
                item = "%s%saccnecklace%s" % (letter, "u" if stage == 1 else sex, key)
                try:
                    got = worn.item(install, item, stage, 1 if sex == "f" else 0, found)
                except worn.Cannot:
                    continue
                mats = {}
                for group, m in got["parts"]:
                    p = face3d._txmt_props(worn._read(found, worn.T_TXMT, worn._key(m, worn.T_TXMT)))
                    mats[group] = [p["stdMatBaseTextureName"], 1 if p.get("stdMatAlphaBlendMode") == "blend" else 0, 1.0, [round(float(x), 3) for x in p["stdMatDiffCoef"].split(",")[:3]]] + cut(found, m)
                a, b = worn._name(got["mesh"])
                items[item] = {"mesh": got["mesh"][a:b].decode()[:-len("_tslocator_gmdc")], "mask": None, "mats": mats}
                at["%d%s" % (stage, sex)] = [item]
        if at:
            looks["necklace" + key] = {"name": name, "at": at}
    with open(out, encoding="utf-8") as f:
        table = json.load(f)
    table["looks"]["necklace"] = looks
    for at, name in {(at, n) for menu, v in table["looks"].items() if menu != "necklace" for x in v.values() for at, ns in x["at"].items() for n in ns}:
        for group, m in worn.item(install, name, int(at[0]), 1 if at[1] == "f" else 0, found)["parts"]:
            mat = table["items"][name]["mats"].get(group)
            if mat and mat[0]:
                mat[4:] = cut(found, m)
    table["items"] = dict(sorted({**{k: v for k, v in table["items"].items() if "accnecklace" not in k}, **items}.items()))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, separators=(",", ":"), sort_keys=False)
        f.write("\n")
    print({v["name"]: list(v["at"]) for v in looks.values()}, len(items), "items")


if __name__ == "__main__":
    main()
