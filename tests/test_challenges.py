"""Challenges (challenges.py): the format, its checks, scoring and the Legacy presets. Hand-made data only."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import challenges as ch  # noqa: E402


def item(kind, **over):
    it = {"id": "00000001", "kind": kind, "label": "An item", "mode": "points", "points": 1, "cap": None, "round": None,
          "category": None, "on": True, "opts": {}}
    it.update(over)
    return it


class FormatTests(unittest.TestCase):
    def test_new_custom_is_empty(self):
        c = ch.new_challenge(3, "custom", None, 100.0)
        self.assertEqual((c["v"], c["preset"], c["fam"], c["founder"], c["started"], c["ended"], c["items"]),
                         (1, "custom", 3, None, 100.0, None, []))
        self.assertEqual(ch.validate(c), c)

    def test_new_core_copies_preset(self):
        c = ch.new_challenge(3, "core", "0000a001", 100.0)
        self.assertEqual(c["items"], ch.PRESETS["core"])
        if c["items"]:
            self.assertIsNot(c["items"][0], ch.PRESETS["core"][0])
        with self.assertRaises(ValueError):
            ch.new_challenge(3, "pinstar", None, 0)

    def test_validate_refuses(self):
        good = ch.new_challenge(1, "custom", None, 0)
        bad = [
            dict(good, items=[item("format_c")]),
            dict(good, items=[item("memory", points=1e9)]),
            dict(good, items=[item("memory", label="x" * 81)]),
            dict(good, items=[item("manual_count", id="%08x" % i) for i in range(121)]),
            dict(good, fam="1"),
            dict(good, items=[item("memory", opts={"kinds": "Family - Social Worker"})]),
            dict(good, items=[item("generations", opts={"first": "one"})]),
            dict(good, items=[item("memory", opts={"nonsense": True})]),
            dict(good, items=[item("memory", mode="maybe")]),
            dict(good, founder="Mortimer"),
            dict(good, manual={"00000001": "lots"}),
            dict(good, off=["x"] * 2001),
            dict(good, mini=[{"name": "No cheats", "points": 11, "kept": True}]),
            "not a dict",
        ]
        for b in bad:
            with self.assertRaises(ValueError, msg=str(b)[:120]):
                ch.validate(b)

    def test_validate_keeps_good(self):
        c = ch.new_challenge(1, "custom", "0000a001", 5.0)
        c["items"] = [item("memory", opts={"kinds": ["Family - Social Worker"], "once_per_sim": False}, points=-1),
                      item("family_friends", id="00000002", points=1 / 3, round="down", opts={"highest": True}),
                      item("manual_check", id="00000003", mode="goal", category="Master")]
        c["manual"], c["checks"], c["off"], c["confirm"] = {"00000001": 2}, {"00000003": True}, ["00000001:x"], ["00000002:y"]
        c["friends_max"], c["mini"], c["packs"] = {"n": 12, "since": 5.0}, [{"name": "No cheats", "points": 2, "kept": True}], 4
        self.assertEqual(ch.validate(copy.deepcopy(c)), c)


# ---------- a small made-up legacy family ----------
#   Ann (founder, died at 200) -> Bob (heir) + Cat (a townie) -> twins Dan and Eve (born together at 100)
#   Ann -> Gil (moved out, his own household) + Hal (a townie) -> Ivy, who moved in with the Anders at 250
#   Dan + Ivy (cousins) -> Fay (born at 400)
#   Eve moved out at 300. Bob: "Max X Skills" at 150 (his lifetime want). Eve: social worker at 350 (after moving out).
#   Ann: alien abduction before the tracker.
A, B, C, D, E, F, G, H, I = ("0000a00%d" % n for n in range(1, 10))


def sim(g, first, parents=(), children=(), spouses=(), **extra):
    s = {"guid": g, "first": first, "last": "Anders", "household": "Anders", "family_id": 1, "dead": False, "age": "Adult",
         "aspiration": "Knowledge", "asp2": "", "ltw": "", "memories": [], "life": "", "group": None, "genes": {},
         "hobbies": {}, "hobby": "", "badges": {}, "playable": True, "family_friends": 8, "career": "", "job": "",
         "tree": {"parents": list(parents), "children": list(children), "spouses": list(spouses), "siblings": []}}
    s.update(extra)
    return s


def legacy_family():
    sims = {
        A: sim(A, "Ann", children=[B, G], dead=True, memories=[["Knowledge - Alien Abduction", ""]], hobby="Nature"),
        B: sim(B, "Bob", parents=[A], children=[D, E], spouses=[C], ltw="Max 7 Skills",
               memories=[["Lifetime - Max X Skills", ""], ["Lifetime - Max X Skills", ""]]),
        C: sim(C, "Cat", children=[D, E], spouses=[B], group="Townie"),
        D: sim(D, "Dan", parents=[B, C], children=[F], spouses=[I], age="Young Adult"),
        E: sim(E, "Eve", parents=[B, C], household="", family_id=None, memories=[["Family - Social Worker", ""]], age="Young Adult"),
        F: sim(F, "Fay", parents=[D, I], age="Baby"),
        G: sim(G, "Gil", parents=[A], children=[I], spouses=[H], household="Gil", family_id=2),
        H: sim(H, "Hal", children=[I], spouses=[G], household="Gil", family_id=2, group="Townie"),
        I: sim(I, "Ivy", parents=[G, H], children=[F], spouses=[D], age="Young Adult"),
    }
    row = lambda subj, t, field, old="", new="", source="save": {"subject": subj, "stamp": t, "field": field, "old": old, "new": new, "source": source}
    changes = [
        row(A, 0, "past", "Knowledge - Alien Abduction", "", "past"),
        row(D, 100, "new", "", "Dan Anders"), row(E, 100, "new", "", "Eve Anders"),
        row(B, 150, "memory", "Lifetime - Max X Skills", ""),
        row(A, 200, "dead", "", "Yes"),
        row(I, 250, "household", "Gil", "Anders"),
        row(E, 300, "household", "Anders", ""),
        row(E, 350, "memory", "Family - Social Worker", ""),
        row(F, 400, "new", "", "Fay Anders"),
    ]
    fams = [{"id": 1, "name": "Anders", "household": True, "funds": 250_000, "members": [B, C, D, F, I]},
            {"id": 2, "name": "Gil", "household": True, "funds": 100, "members": [G, H]}]
    notes = {B: {"heir": "Yes"}, D: {"heir": "Yes"}}
    return ch.Ctx(sims=sims, changes=changes, families=fams, notes=notes, packs=0, now=1000.0)


def challenge(*items, founder=A, preset="custom", **extra):
    c = ch.new_challenge(1, preset, founder, 50.0)
    c["items"] = [dict(it, id="%08x" % (n + 1)) for n, it in enumerate(items)]
    c.update(extra)
    return ch.validate(c)


def scored(ctx, *items, **extra):
    return ch.score(ctx, challenge(*items, **extra))


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.ctx = legacy_family()

    def test_generations(self):
        r = scored(self.ctx, item("generations", points=0.5, opts={"first": 1, "last": 1}),
                   item("generations", points=0.5, opts={"first": 2, "last": 9}),
                   item("generations", points=1, opts={"first": 10, "last": 10}))
        self.assertEqual([i["score"] for i in r["items"]], [0.5, 1.5, 0])
        self.assertEqual(r["total"], 2.0)

    def test_lifetime_want_once_per_sim_and_dated(self):
        r = scored(self.ctx, item("lifetime_want"))
        aw = r["items"][0]["awards"]
        self.assertEqual([(a["sim"], a["when"]) for a in aw], [(B, 150)])
        self.assertEqual(r["total"], 1)

    def test_moved_out_doesnt_count(self):
        r = scored(self.ctx, item("memory", points=-1, opts={"kinds": ["Family - Social Worker"]}))
        self.assertEqual(r["items"][0]["awards"], [])

    def test_undated_past_award_says_before_tracker(self):
        r = scored(self.ctx, item("memory", opts={"kinds": ["Knowledge - Alien Abduction"]}))
        self.assertEqual([(a["sim"], a["when"]) for a in r["items"][0]["awards"]], [(A, None)])

    def test_inbred_birth(self):
        r = scored(self.ctx, item("inbred_birth", points=-2))
        self.assertEqual([(a["sim"], a["when"]) for a in r["items"][0]["awards"]], [(F, 400)])
        self.assertEqual(r["total"], -2)

    def test_twins_final_gen(self):
        self.assertEqual(scored(self.ctx, item("twins_final_gen", points=2))["total"], 0)   # Fay came alone
        del self.ctx.sims[F]
        self.ctx.sims[D]["tree"]["children"] = []
        self.assertEqual(scored(self.ctx, item("twins_final_gen", points=2))["total"], 2)   # Dan and Eve

    def test_npc_partner_types(self):
        r = scored(self.ctx, item("npc_partner_types"))
        self.assertEqual(r["total"], 1)   # Cat, a townie (Hal is Gil's, and Gil never lived with the Anders as a parent)

    def test_off_and_confirm(self):
        it = item("lifetime_want")
        award = scored(self.ctx, it)["items"][0]["awards"][0]
        self.assertEqual(scored(self.ctx, it, off=[award["id"]])["total"], 0)
        dead = item("death", opts={"platinum": True})
        a = scored(self.ctx, dead)["items"][0]["awards"]
        self.assertEqual([(x["sim"], x["check"]) for x in a], [(A, True)])
        self.assertEqual(scored(self.ctx, dead)["total"], 0)
        self.assertEqual(scored(self.ctx, dead, confirm=[a[0]["id"]])["total"], 1)

    def test_funds_per(self):
        self.assertEqual(scored(self.ctx, item("funds_per", opts={"step": 100_000}))["total"], 3)
        self.ctx.packs = 4
        r = scored(self.ctx, item("funds_per", opts={"step": 100_000, "per_pack": 50_000, "max_step": 300_000}))
        self.assertEqual(r["total"], 1)
        self.assertIn("lot value", r["items"][0]["awards"][0]["text"])

    def test_family_friends_core_thirds(self):
        self.assertEqual(scored(self.ctx, item("family_friends", points=1 / 3, round="down"))["total"], 2)
        r = scored(self.ctx, item("family_friends", points=0.25, opts={"highest": True}), friends_max={"n": 20, "since": 5.0})
        self.assertEqual(r["total"], 5)

    def test_goal_and_manual(self):
        r = scored(self.ctx, item("manual_count", points=-1), item("manual_check", mode="goal", points=2),
                   manual={"00000001": 3}, checks={"00000002": True})
        self.assertEqual([i["score"] for i in r["items"]], [-3, 2])
        self.assertTrue(r["items"][1]["done"])

    def test_cap_and_off_item(self):
        r = scored(self.ctx, item("manual_count", points=1, cap=2), item("manual_count", on=False), manual={"00000001": 5, "00000002": 5})
        self.assertEqual([i["score"] for i in r["items"]], [2, 0])

    def test_advanced_overflow(self):
        c = challenge(item("manual_count", points=1, category="Legacy"), item("manual_count", points=-1, category="Overflow"),
                      item("manual_count", points=1, category="Ghosts"), preset="advanced",
                      manual={"00000001": 12, "00000002": 1, "00000003": 14})
        r = ch.score(self.ctx, c)
        cats = {x["name"]: x for x in r["categories"]}
        self.assertEqual((cats["Legacy"]["score"], cats["Ghosts"]["score"]), (10, 10))
        self.assertEqual(r["overflow"], 1)           # 2 over in Legacy, minus a penalty; Ghosts has no overflow
        self.assertEqual(r["max"], 30)               # Legacy, Ghosts and Overflow
        self.assertEqual(r["total"], 21)
        self.assertAlmostEqual(r["percent"], 70.0)

    def test_renamed_household(self):
        for s in self.ctx.sims.values():
            if s["household"] == "Anders":
                s["household"] = "Anders-Goth"
        self.ctx.families[0]["name"] = "Anders-Goth"
        for m in (B, C, D, F, I):
            self.ctx.changes.append({"subject": m, "stamp": 500, "field": "household", "old": "Anders", "new": "Anders-Goth", "source": "save"})
        self.assertEqual([(a["sim"], a["when"]) for a in scored(self.ctx, item("lifetime_want"))["items"][0]["awards"]], [(B, 150)])
        self.assertEqual(scored(self.ctx, item("inbred_birth"))["total"], 1)

    def test_founder_gone(self):
        del self.ctx.sims[A]
        r = scored(self.ctx, item("generations", opts={"first": 1, "last": 10}))
        self.assertEqual(r["total"], 0)       # no founder in the save: nothing to count from, and no error

    def test_no_founder_is_zero(self):
        r = scored(self.ctx, item("generations", opts={"first": 1, "last": 10}), item("lifetime_want"), founder=None)
        self.assertEqual(r["items"][0]["score"], 0)
        self.assertEqual(r["items"][1]["score"], 1)   # the household's own Sims still count

    def test_legacy_roles(self):
        roles = ch.legacy_roles(self.ctx.sims, A, self.ctx.notes)
        self.assertEqual(roles[A], ("Founder", 1))
        self.assertEqual(roles[B], ("Heir", 2))
        self.assertEqual(roles[C], ("Spouse", 2))
        self.assertEqual(roles[F], ("Spare", 4))


class ReviewFixTests(unittest.TestCase):
    """The final review's findings (v6.76)."""
    def setUp(self):
        self.ctx = legacy_family()

    def test_same_name_household_elsewhere_isnt_this_one(self):
        K = "0000a00a"
        self.ctx.sims[K] = sim(K, "Kim", parents=[B], family_id=3, memories=[["Family - Social Worker", ""]])
        self.ctx.sims[B]["tree"]["children"].append(K)
        self.ctx.families.append({"id": 3, "name": "Anders", "household": True, "funds": 0, "members": [K]})
        self.ctx.changes.append({"subject": K, "stamp": 500, "field": "memory", "old": "Family - Social Worker", "new": "", "source": "save"})
        r = scored(self.ctx, item("memory", points=-1, opts={"kinds": ["Family - Social Worker"]}))
        self.assertEqual(r["items"][0]["awards"], [])

    def test_rename_with_a_spouse_moving_in_the_same_save(self):
        S = "0000a00b"
        self.ctx.sims[S] = sim(S, "Sam", household="Anders-Goth")
        for g, x in self.ctx.sims.items():
            if x["household"] == "Anders":
                x["household"] = "Anders-Goth"
        self.ctx.families[0]["name"] = "Anders-Goth"
        self.ctx.families[0]["members"].append(S)
        row = lambda g, old: {"subject": g, "stamp": 500, "field": "household", "old": old, "new": "Anders-Goth", "source": "save"}
        self.ctx.changes += [row(m, "Anders") for m in (B, C, D, F, I)] + [row(S, "Brown")]
        self.assertEqual([(a["sim"], a["when"]) for a in scored(self.ctx, item("lifetime_want"))["items"][0]["awards"]], [(B, 150)])

    def test_sims_who_lived_elsewhere_need_checking(self):
        self.ctx.sims[G]["life"] = "Vampire"          # Gil: the founder's son, in his own household since before the tracker
        r = scored(self.ctx, item("life_state"))
        self.assertEqual([(a["sim"], a["check"]) for a in r["items"][0]["awards"]], [(G, True)])
        self.assertEqual(r["total"], 0)

    def test_hobby_max_is_blood_only(self):
        self.ctx.sims[C]["hobbies"] = {"Nature": 10}   # Cat married in
        self.ctx.sims[B]["hobbies"] = {"Nature": 10}
        r = scored(self.ctx, item("hobby_max", opts={"hobby": "Nature"}))
        self.assertEqual([a["sim"] for a in r["items"][0]["awards"]], [B])

    def test_switched_off_award_keeps_its_id(self):
        self.ctx.sims[B]["memories"].append(["Family - Social Worker", ""])     # from before History kept memories
        it = item("memory", points=-1, opts={"kinds": ["Family - Social Worker"]})
        [old] = scored(self.ctx, it)["items"][0]["awards"]
        self.ctx.sims[B]["memories"].append(["Family - Social Worker", ""])     # a new visit, logged
        self.ctx.changes.append({"subject": B, "stamp": 500, "field": "memory", "old": "Family - Social Worker", "new": "", "source": "save"})
        aw = {a["id"]: a for a in scored(self.ctx, it, off=[old["id"]])["items"][0]["awards"]}
        self.assertIsNone(aw[old["id"]]["when"])
        self.assertTrue(aw[old["id"]]["off"])

    def test_bad_mini_is_refused(self):
        for bad in (["x"], [5], [None]):
            with self.assertRaises(ValueError):
                ch.validate(dict(ch.new_challenge(1, "advanced", None, 0), mini=bad))


class PresetTests(unittest.TestCase):
    def labels(self, p):
        return [i["label"] for i in ch.PRESETS[p]]

    def find(self, p, word):
        hits = [i for i in ch.PRESETS[p] if word.lower() in i["label"].lower()]
        self.assertTrue(hits, f"{p} has no item about {word}")
        return hits[0]

    def test_core_preset_covers_the_rules(self):
        for word in ("Generations", "Money", "Platinum graves", "Family friends", "Impossible wants", "Shrink",
                     "close relatives", "career rewards", "NPC types", "Ghost colours", "Visitor deaths", "Aliens born",
                     "twins", "Social bunnies", "ghosts can reach", "Every ghost type"):
            self.find("core", word)
        self.assertEqual((self.find("core", "Shrink")["kind"], self.find("core", "Shrink")["points"]), ("manual_count", -1))
        self.assertEqual((self.find("core", "close relatives")["kind"], self.find("core", "close relatives")["points"]), ("inbred_birth", -2))
        ff = self.find("core", "Family friends")
        self.assertEqual((ff["kind"], ff["points"], ff["round"]), ("family_friends", 1 / 3, "down"))
        g = self.find("core", "Generations")
        self.assertEqual((g["kind"], g["opts"], g["cap"]), ("generations", {"first": 1, "last": 10}, 10))
        self.assertTrue(all(i["category"] is None for i in ch.PRESETS["core"]))

    def test_advanced_categories(self):
        cats = {i["category"] for i in ch.PRESETS["advanced"]}
        self.assertEqual(cats, {"Legacy", "Money", "Family Friends", "Impossible Wants", "Platinum Graves", "Ghosts",
                                "Business", "Family Breed", "Seasons", "Bon Voyage", "Free Time", "Collections",
                                "Master", "Overflow"})
        self.assertEqual(len(cats - {"Overflow"}) + 1, len(ch.ADVANCED_EXTRA) + 13)   # + Mini-challenges = 15 with Overflow
        pens = [i for i in ch.PRESETS["advanced"] if i["category"] == "Overflow" and i["points"] < 0]
        for word in ("Kaching", "Shrink", "Social worker", "Repo man", "Expelled", "Dropped out", "Visitor death",
                     "Diva or Mr. Big", "Reload", "Re-Nu-You", "police", "ran away", "Bad vacation"):
            hit = [i for i in pens if word.lower() in i["label"].lower()]
            self.assertTrue(hit, word)
            self.assertEqual(hit[0]["points"], -1, word)
        self.assertEqual(self.find("advanced", "Social worker")["opts"], {"kinds": ["Family - Social Worker"]})
        self.assertEqual(self.find("advanced", "Re-Nu-You")["kind"], "aspiration_change")

    def test_presets_validate(self):
        for p in ("core", "advanced"):
            c = ch.new_challenge(1, p, "0000a001", 0)
            self.assertEqual(ch.validate(c), c)
            self.assertEqual(len({i["id"] for i in c["items"]}), len(c["items"]))
            self.assertIn(p, ch.PRESET_NAMES)
            self.assertTrue(ch.RULES_URL[p].startswith("https://simslegacychallenge.com/"))

    def test_presets_score_on_legacy_family(self):
        ctx = legacy_family()
        core = ch.score(ctx, ch.validate(ch.new_challenge(1, "core", A, 0)))
        # 4 generations, $250,000 -> 3, 8 friends -> 2 (thirds dropped), Bob's want 1, Fay -2, Cat (a townie) 1
        self.assertEqual(core["total"], 4 + 3 + 2 + 1 - 2 + 1)
        adv = ch.score(ctx, ch.validate(ch.new_challenge(1, "advanced", A, 0)))
        # Legacy 0.5 + 1.5; Money 1 (0 packs: $100,000 a point -> 3); friends 8 x 1/4 = 2; Bob's want matches his
        # aspiration 1; Overflow: Fay isn't a penalty in Advanced -> 0
        self.assertEqual(adv["total"], 2 + 3 + 2 + 1)
        self.assertEqual(adv["max"], 10 * 13 + 10)
        self.assertAlmostEqual(adv["percent"], 100 * 8 / 140)

    def test_mini_challenges_are_a_category(self):
        c = ch.new_challenge(1, "advanced", A, 0)
        c["mini"] = [{"name": "No cheats", "points": 8, "kept": True}, {"name": "Rags to riches", "points": 5, "kept": True}]
        r = ch.score(legacy_family(), ch.validate(c))
        mini = [x for x in r["categories"] if x["name"] == "Mini-challenges"][0]
        self.assertEqual((mini["score"], mini["overflow"]), (10, 3))
        self.assertEqual(r["max"], 10 * 14 + 10)


if __name__ == "__main__":
    unittest.main()
