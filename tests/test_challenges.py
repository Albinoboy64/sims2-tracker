"""Challenges (challenges.py): the format, its checks, scoring and the Legacy presets. Hand-made data only."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)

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
        c["friends_max"], c["mini"], c["packs"] = {"n": 12, "since": 5.0}, [{"name": "No cheats", "points": 2, "kept": True, "id": "0000abcd"}], 4
        self.assertEqual(ch.validate(copy.deepcopy(c)), c)

    def test_counts_never_below_zero(self):
        """(8.35 review A11) A count kept by hand stops at 0: one saved below 0 (− clicked too often) is kept as 0."""
        c = ch.new_challenge(1, "custom", None, 0)
        c["items"] = [item("manual_count")]
        c["manual"] = {"00000001": -3}
        self.assertEqual(ch.validate(c)["manual"], {"00000001": 0})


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
    fams = [{"id": 1, "name": "Anders", "household": True, "funds": 250_000, "members": [B, C, D, F, I], "lot": 1},
            {"id": 2, "name": "Gil", "household": True, "funds": 100, "members": [G, H], "lot": 2}]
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

    def test_every_career_want_the_game_has_is_known(self):
        """(112) Prestidigitator was missing, so a Sim at the top of Entertainment was a "check it"."""
        self.ctx.sims[B].update(ltw="Become a Prestidigitator", memories=[["Career - Top - Entertainment", ""]])
        self.ctx.changes = [r for r in self.ctx.changes if r["field"] != "memory"]
        [a] = scored(self.ctx, item("lifetime_want"))["items"][0]["awards"]
        self.assertEqual((a["sim"], a["check"]), (B, False))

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
        """(111) Only the last generation: it went to the youngest so far, and was lost at the next birth."""
        twins, gens = item("twins_final_gen", points=2), lambda n: item("generations", points=0, opts={"first": 1, "last": n})
        self.assertEqual(scored(self.ctx, twins, ended=500.0)["total"], 0)   # Fay came alone
        del self.ctx.sims[F]
        self.ctx.sims[D]["tree"]["children"] = []
        self.assertEqual(scored(self.ctx, twins)["total"], 0, "generation 3 of 10")
        self.assertEqual(scored(self.ctx, twins, ended=500.0)["total"], 2, "finished: Dan and Eve were the last")
        self.assertEqual(scored(self.ctx, twins, gens(3))["total"], 2, "a challenge of three generations")
        rules = [i for i in ch.PRESETS["advanced"] if i["kind"] == "generations"]
        self.assertEqual(ch.last_generation(challenge(*rules)), 10, "the Advanced rules count generations in three items")

    def test_the_last_generation_keeps_its_twins_when_an_eleventh_comes(self):
        twins, gens = item("twins_final_gen", points=2), item("generations", points=0, opts={"first": 1, "last": 3})
        self.assertEqual(scored(self.ctx, twins, gens)["total"], 2, "Dan and Eve, though Fay is a fourth")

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

    def test_old_age_settled_by_the_urn(self):
        """(17 Dec sitting, r62) Old age was always a manual check; the urn on the lot now settles it either way."""
        old = item("death", opts={"old_age": True})
        a = scored(self.ctx, old)["items"][0]["awards"]
        self.assertEqual([(x["sim"], x["check"]) for x in a], [(A, True)])   # no urn found: still asked
        self.ctx.sims[A].update(death="of old age", death_code=4)
        a = scored(self.ctx, old)["items"][0]["awards"]
        self.assertEqual([(x["sim"], x["check"]) for x in a], [(A, False)])
        self.assertIn("died of old age", a[0]["text"])
        self.ctx.sims[A].update(death="in a fire", death_code=3)
        self.assertEqual(scored(self.ctx, old)["items"][0]["awards"], [])

    def test_a_death_counts_when_the_same_save_moves_the_sim_out(self):
        """Audit FE3: a death shown by the save that also took the Sim out of the household wasn't scored."""
        self.ctx.changes.append({"subject": A, "stamp": 200, "field": "household", "old": "Anders", "new": "",
                                 "source": "save"})
        a = scored(self.ctx, item("death"))["items"][0]["awards"]
        self.assertEqual([x["sim"] for x in a], [A])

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
        self.assertEqual((self.find("core", "Shrink")["kind"], self.find("core", "Shrink")["points"]), ("game_event", -1))
        self.assertEqual(self.find("core", "Shrink")["opts"], {"event": "shrink"})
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
        self.assertEqual((self.find("advanced", "Shrink")["kind"], self.find("advanced", "Shrink")["opts"]), ("game_event", {"event": "shrink"}))
        self.assertEqual((self.find("advanced", "Reload")["kind"], self.find("advanced", "Reload")["opts"]), ("game_event", {"event": "reload"}))
        self.assertEqual(self.find("advanced", "Kaching")["kind"], "manual_count")   # the game's money can't be read live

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


def game(subj, t, kind, detail=""):
    return {"subject": subj, "stamp": t, "field": "event", "old": kind, "new": detail, "source": "game"}


def saved(subj, t, field, old="", new=""):
    return {"subject": subj, "stamp": t, "field": field, "old": old, "new": new, "source": "save"}


class GameEventTests(unittest.TestCase):
    """Release 2: what the tracker bridge saw in the game (Sim Shrink visits, reloads, Re-Nu-You)."""
    def setUp(self):
        self.ctx = legacy_family()

    def shrink(self, **extra):
        return scored(self.ctx, item("game_event", points=-1, opts={"event": "shrink"}), **extra)

    def test_shrink_events_score(self):
        self.ctx.changes += [game("family:1", 500, "shrink", "1 Anders Way"), game("family:1", 600, "shrink"),
                             game("family:2", 550, "shrink")]
        r = self.shrink()
        aw = r["items"][0]["awards"]
        self.assertEqual([(a["when"], a["check"], a["units"]) for a in aw], [(500, False, 1), (600, False, 1)])
        self.assertIn("1 Anders Way", aw[0]["text"])
        self.assertEqual(r["total"], -2)
        self.assertTrue(r["items"][0]["auto"])

    def test_hand_count_adds_to_events(self):
        self.ctx.changes += [game("family:1", 500, "shrink")]
        r = self.shrink(manual={"00000001": 3})
        self.assertEqual(r["total"], -4)
        self.assertIn("You counted 3", [a["text"] for a in r["items"][0]["awards"]])

    def test_events_of_another_household_dont_count(self):
        self.ctx.changes += [game("family:2", 500, "shrink"), game(G, 510, "aspiration", "Knowledge → Fortune")]
        self.ctx.loads = [{"t": 1000, "family": 2, "lot": 2, "end": 1500}]
        r = scored(self.ctx, item("game_event", points=-1, opts={"event": "shrink"}),
                   item("game_event", points=-1, opts={"event": "reload"}),
                   item("game_event", points=-1, opts={"event": "aspiration"}))
        self.assertEqual(r["total"], 0)

    def test_events_hours_apart_are_different_points(self):
        """Review C1: two events a few hours apart must not share an id (unticking one would untick both)."""
        self.ctx.changes += [game("family:1", 1764700000.0, "shrink"), game("family:1", 1764703000.0, "shrink")]
        self.ctx.loads = [{"t": 1764700100.0, "family": 1, "lot": 1, "end": 1764700500.0},
                          {"t": 1764702000.0, "family": 1, "lot": 1, "end": 1764702900.0}]
        for ev in ("shrink", "reload"):
            aw = scored(self.ctx, item("game_event", points=-1, opts={"event": ev}))["items"][0]["awards"]
            self.assertEqual(len({a["id"] for a in aw}), 2, ev)
            r = scored(self.ctx, item("game_event", points=-1, opts={"event": ev}), off=[aw[0]["id"]])
            self.assertEqual(r["total"], -1, ev)

    def test_visits_to_other_lots_arent_reloads(self):
        """Review I1: a community or vacation lot visit doesn't rewrite the home lot's file: not a reload."""
        self.assertEqual(self.reload([{"t": 1000, "family": 1, "lot": 99, "end": 1500}])["total"], 0)
        self.assertEqual(self.reload([{"t": 1000, "family": 1, "lot": 1, "end": 1500}])["total"], -1)

    def test_events_after_the_end_dont_count(self):
        self.ctx.changes += [game("family:1", 500, "shrink"), game("family:1", 900, "shrink")]
        self.assertEqual(self.shrink(ended=700.0)["total"], -1)

    def reload(self, loads, plays=()):
        self.ctx.loads, self.ctx.plays = loads, list(plays)
        return scored(self.ctx, item("game_event", points=-1, opts={"event": "reload"}))

    def test_reload_found_and_saved_visit_isnt(self):
        r = self.reload([{"t": 1000, "family": 1, "lot": 1, "end": 1500}, {"t": 2000, "family": 1, "lot": 1, "end": 2600}], [(1, 2300)])
        self.assertEqual(ch.reloads(self.ctx, 1), [(1000, 1500)])
        aw = r["items"][0]["awards"]
        self.assertEqual([(a["when"], a["check"]) for a in aw], [(1000, False)])
        self.assertIn("untick if you quit for a glitch", aw[0]["text"])
        self.assertEqual(r["total"], -1)

    def test_reload_after_save_then_load_isnt(self):
        # saved just before leaving, saved as the lot was left (the file written a little after), a short visit
        loads = [{"t": 1000, "family": 1, "lot": 1, "end": 1400}, {"t": 2000, "family": 1, "lot": 1, "end": 2400},
                 {"t": 3000, "family": 1, "lot": 1, "end": 3030}]
        self.assertEqual(self.reload(loads, [(1, 1390), (1, 2500)])["total"], 0)
        self.assertEqual(ch.reloads(self.ctx, 1), [])
        # another household's save doesn't cover this one's visit
        self.assertEqual(self.reload([{"t": 1000, "family": 1, "lot": 1, "end": 1400}], [(2, 1390)])["total"], -1)

    def test_a_recorded_reload_stays(self):
        """Audit FE1: once recorded, a reload counts even after the bridge trims its file or the household moves."""
        loads = [{"t": 1000, "family": 1, "lot": 1, "end": 1500}, {"t": 2000, "family": 1, "lot": 1, "end": 2600}]
        self.reload(loads)
        self.assertEqual(ch.reload_rows(self.ctx, 1600), [], "not until a save read after the visit")
        rows = ch.reload_rows(self.ctx, 1700)
        self.assertEqual(rows, [("family:1", 1000, ch.RELOAD, "9 min")])
        self.ctx.changes += [game(*r) for r in rows]
        self.assertEqual(ch.reload_rows(self.ctx, 9999), [("family:1", 2000, ch.RELOAD, "10 min")], "the first is kept")
        self.ctx.loads = []                                    # trimmed from the session file
        self.ctx.families[0]["lot"] = 7                        # and the household moved
        r = scored(self.ctx, item("game_event", points=-1, opts={"event": "reload"}))
        self.assertEqual(([a["when"] for a in r["items"][0]["awards"]], r["total"]), ([1000], -1))
        self.assertEqual(ch.reloads(self.ctx, 1), [(1000, 1540)])

    def test_a_recorded_reload_still_undoes_renuyou(self):
        self.ctx.changes += [game("family:1", 1000, ch.RELOAD, "9 min"), game(D, 1200, "aspiration", "Knowledge → Fortune")]
        self.assertEqual(self.asp()["items"][0]["awards"], [])

    def test_still_on_the_lot_isnt_a_reload(self):
        self.assertEqual(self.reload([{"t": 1000, "family": 1, "lot": 1, "end": None}])["total"], 0)

    def asp(self, **extra):
        return scored(self.ctx, item("aspiration_change", points=-1), **extra)

    def test_renuyou_counted_once_live_and_saved(self):
        self.ctx.changes += [game(D, 500, "aspiration", "Knowledge → Fortune"),
                             saved(D, 600, "aspiration", "Knowledge", "Fortune"),     # the same change, saved later
                             saved(I, 700, "aspiration", "Family", "Romance")]       # not seen live: check it
        aw = self.asp()["items"][0]["awards"]
        self.assertEqual([(a["sim"], a["when"], a["check"]) for a in aw], [(D, 500, False), (I, 700, True)])
        live_only = scored(self.ctx, item("game_event", points=-1, opts={"event": "aspiration"}))
        self.assertEqual([(a["sim"], a["when"]) for a in live_only["items"][0]["awards"]], [(D, 500)])

    def test_renuyou_undone_by_a_reload_doesnt_count(self):
        """Review M3: a Re-Nu-You seen live in a lot visit that ended without a save was undone by the reload."""
        self.ctx.changes += [game(D, 1200, "aspiration", "Knowledge → Fortune"),     # in the unsaved visit
                             game(D, 2200, "aspiration", "Fortune → Family")]        # in the saved one
        self.ctx.loads = [{"t": 1000, "family": 1, "lot": 1, "end": 1500}, {"t": 2000, "family": 1, "lot": 1, "end": 2600}]
        self.ctx.plays = [(1, 2300)]
        self.assertEqual([a["when"] for a in self.asp()["items"][0]["awards"]], [2200])
        live_only = scored(self.ctx, item("game_event", points=-1, opts={"event": "aspiration"}))
        self.assertEqual([a["when"] for a in live_only["items"][0]["awards"]], [2200])

    def test_renuyou_teens_count_and_growing_up_doesnt(self):
        self.ctx.sims[F]["age"] = "Teen"
        self.ctx.changes += [saved(F, 500, "aspiration", "Grow Up", "Knowledge"),
                             saved(F, 600, "aspiration", "Knowledge", "Popularity")]
        aw = self.asp()["items"][0]["awards"]
        self.assertEqual([(a["sim"], a["when"]) for a in aw], [(F, 600)])

    def test_sophomore_change_not_counted(self):
        """Decided when the change was seen (review I3): still not counted after the Sim moves on to semester 5."""
        self.ctx.sims[I]["college"] = {"major": "", "semester": 5}
        self.ctx.changes += [saved(I, 700, "aspiration", "Family", "Romance"), saved(I, 700, "sophomore", "", "Yes"),
                             game(I, 650, "aspiration_free", "Family → Romance")]
        self.assertEqual(self.asp()["items"][0]["awards"], [])
        live = scored(self.ctx, item("game_event", points=-1, opts={"event": "aspiration"}))
        self.assertEqual(live["items"][0]["awards"], [])

    def test_renuyou_in_semester_3_today_still_counts(self):
        """A Re-Nu-You from before college counts even while the Sim is in semester 3 now (review I3)."""
        self.ctx.sims[I]["college"] = {"major": "", "semester": 3}
        self.ctx.changes += [saved(I, 700, "aspiration", "Family", "Romance"), game(D, 650, "aspiration", "Knowledge → Fortune")]
        self.ctx.sims[D]["college"] = {"major": "", "semester": 3}
        aw = self.asp()["items"][0]["awards"]
        self.assertEqual([(a["sim"], a["check"]) for a in aw], [(D, False), (I, True)])


class FinishedTests(unittest.TestCase):
    """Audit FE2: a finished challenge keeps the awards it had when it ended."""
    def setUp(self):
        self.ctx = legacy_family()
        self.ctx.changes += [game("family:1", 500, "shrink")]

    def test_later_play_doesnt_change_a_finished_score(self):
        its = (item("game_event", points=-1, opts={"event": "shrink"}), item("manual_count", id="x", points=2))
        c = challenge(*its, ended=700.0, manual={"00000002": 1})
        c["frozen"] = ch.freeze(self.ctx, c)
        c = ch.validate(c)
        self.assertEqual(ch.score(self.ctx, c)["total"], 1)
        self.ctx.changes += [game("family:1", 650, "shrink")]      # arrives late, dated before the end
        self.assertEqual(ch.score(self.ctx, c)["total"], 1)
        self.assertEqual(ch.score(self.ctx, dict(c, frozen=None))["total"], 0, "unfrozen it would have changed")
        aw = ch.score(self.ctx, c)["items"][0]["awards"][0]["id"]
        self.assertEqual(ch.score(self.ctx, dict(c, off=[aw]))["total"], 2, "points can still be switched off")
        self.assertEqual(ch.score(self.ctx, dict(c, manual={"00000002": 3}))["total"], 5, "hand counts stay editable")

    def test_awards_after_the_end_are_left_out(self):
        self.ctx.changes += [game("family:1", 900, "shrink")]
        c = challenge(item("game_event", points=-1, opts={"event": "shrink"}), ended=700.0)
        self.assertEqual([a["when"] for a in ch.freeze(self.ctx, c)["00000001"]], [500])

    def test_a_bad_frozen_score_is_refused(self):
        c = challenge(ended=700.0)
        for bad in ("x", {"00000001": "x"}, {"00000001": [{"id": "a", "sim": 3, "text": "", "when": None, "units": 1, "check": False}]}):
            with self.assertRaises(ValueError):
                ch.validate(dict(c, frozen=bad))


class FollowUpTests(unittest.TestCase):
    """The follow-ups left open after Challenges release 2 (tracker v6.78)."""
    def setUp(self):
        self.ctx = legacy_family()

    def test_a_memory_from_before_recording_counts_from_the_move_in_to_check(self):
        """Ivy moved in at 250 with a memory the tracker never saw arrive (from before v6.76 recorded them, or a
        Sim first stored without memories): it counts from her move-in, marked to check."""
        self.ctx.sims[I]["memories"] = [["Knowledge - Alien Abduction", ""]]
        aw = scored(self.ctx, item("memory", opts={"kinds": ["Knowledge - Alien Abduction"]}))["items"][0]["awards"]
        self.assertEqual([(a["sim"], a["when"], a["check"]) for a in aw], [(A, None, False), (I, 250, True)])
        self.assertIn("from before the tracker", aw[1]["text"])

    def test_a_past_memory_of_a_sim_who_moved_in_later_still_doesnt_count(self):
        """A "past" row is from before the tracker began, when Ivy lived with the Gils: not this household's."""
        self.ctx.changes.append({"subject": I, "stamp": 0, "field": "past", "old": "Knowledge - Alien Abduction",
                                 "new": "", "source": "past"})
        self.ctx.sims[I]["memories"] = [["Knowledge - Alien Abduction", ""]]
        aw = scored(self.ctx, item("memory", opts={"kinds": ["Knowledge - Alien Abduction"]}))["items"][0]["awards"]
        self.assertEqual([a["sim"] for a in aw], [A])

    def test_the_story_of_a_sim_first_seen_later_scores_as_before(self):
        """H1: Ivy's life so far, told when the tracker first saw her (stamped 250), scores just as her untold
        memory did: from her move-in, to check. Her finished points keep the same keys."""
        self.ctx.sims[I]["memories"] = [["Knowledge - Alien Abduction", ""]]
        it = item("memory", opts={"kinds": ["Knowledge - Alien Abduction"]})
        before = scored(self.ctx, it)["items"][0]["awards"]
        self.ctx.changes += [{"subject": I, "stamp": 250, "field": "past", "old": "Born", "new": "", "source": "past"},
                             {"subject": I, "stamp": 250, "field": "past", "old": "Knowledge - Alien Abduction", "new": "", "source": "past"}]
        self.assertEqual(scored(self.ctx, it)["items"][0]["awards"], before)

    def test_a_memory_from_before_the_tracker_shows_its_game_day(self):
        """H8: an undated memory row with a game day: the award says the day; points and keys are as before."""
        self.ctx.changes.append({"subject": A, "stamp": 0, "field": "past", "old": "Knowledge - Alien Abduction", "new": "", "source": "past"})
        it = item("memory", opts={"kinds": ["Knowledge - Alien Abduction"]})
        before = scored(self.ctx, it)
        self.ctx.changes[-1]["day"] = 6
        after = scored(self.ctx, it)
        aw = after["items"][0]["awards"]
        self.assertEqual([(a["sim"], a["when"], a.get("day")) for a in aw], [(A, None, None), (A, None, 6)], "hers from the fixture, then this one")
        self.assertEqual([{k: v for k, v in a.items() if k != "day"} for a in aw], before["items"][0]["awards"])
        self.assertEqual(after["total"], before["total"])

    def test_a_change_shown_by_the_move_out_save_counts(self):
        """Eve moved out at 300: what the same save showed (her memory, her Re-Nu-You) happened before she left."""
        self.ctx.changes.append(saved(E, 300, "memory", "Family - Social Worker"))
        r = scored(self.ctx, item("memory", opts={"kinds": ["Family - Social Worker"]}))
        self.assertEqual([(a["sim"], a["when"]) for a in r["items"][0]["awards"]], [(E, 300)])
        self.ctx.changes += [saved(E, 300, "aspiration", "Knowledge", "Fortune"), saved(E, 360, "aspiration", "Fortune", "Family")]
        aw = scored(self.ctx, item("aspiration_change", points=-1))["items"][0]["awards"]
        self.assertEqual([a["when"] for a in aw], [300])

    def test_a_game_event_before_the_move_out_save_counts(self):
        self.ctx.changes += [game(E, 290, "aspiration", "Knowledge → Fortune"), game(E, 310, "aspiration", "Fortune → Family")]
        aw = scored(self.ctx, item("game_event", points=-1, opts={"event": "aspiration"}))["items"][0]["awards"]
        self.assertEqual([a["when"] for a in aw], [290])

    def test_advanced_money_is_at_least_one_point(self):
        """Official Advanced rules: round up "so you always start with at least 1 legacy point for money"."""
        money = [i for i in ch.PRESETS["advanced"] if i["kind"] == "funds_per"][0]
        for funds, want in ((0, 1), (-50, 1), (1, 1), (100_000, 1), (100_001, 2)):
            self.ctx.families[0]["funds"] = funds
            self.assertEqual(scored(self.ctx, dict(money))["total"], want, funds)
        core = [i for i in ch.PRESETS["core"] if i["kind"] == "funds_per"][0]
        self.ctx.families[0]["funds"] = 0
        self.assertEqual(scored(self.ctx, dict(core))["total"], 0)    # Core states no minimum

    def test_mini_challenges_have_ids_that_stay(self):
        """v6.78: ✕ and "kept" used the place in the list, so a double-click removed the next one too."""
        c = challenge(founder=A)
        c["mini"] = [{"name": "No cheats", "points": 2, "kept": False}, {"name": "No cheats", "points": 1, "kept": False}]
        ids = [m["id"] for m in ch.validate(copy.deepcopy(c))["mini"]]
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(ids, [m["id"] for m in ch.validate(copy.deepcopy(c))["mini"]], "worked out the same each time")
        saved = ch.validate(copy.deepcopy(c))
        saved["mini"] = saved["mini"][1:]           # the first removed: the second keeps its id
        self.assertEqual([m["id"] for m in ch.validate(saved)["mini"]], ids[1:])

    def test_a_score_is_quick_with_90000_history_rows(self):
        """memories_of went through every History row for every Sim: about 0.6 s a score with 90,000 rows."""
        import time
        ctx = legacy_family()
        extra = [f"{n:08x}" for n in range(0xb000, 0xb000 + 300)]
        for g in extra:
            ctx.sims[g] = sim(g, "Townie", household="", family_id=None, group="Townie")
        kinds = ["memory", "aspiration", "career", "job", "funds", "skill"]
        ctx.changes += [{"subject": extra[n % len(extra)], "stamp": 1000 + n // 50, "field": kinds[n % len(kinds)],
                         "old": "Family - Social Worker", "new": "", "source": "save"} for n in range(90_000)]
        c = challenge(founder=A, preset="advanced")
        c["items"] = copy.deepcopy(ch.PRESETS["advanced"])
        c = ch.validate(c)
        ch.score(ctx, c)                       # the first score builds the index (once per History load)
        times = []
        for _ in range(3):   # the quickest of three: one can be held up by whatever else the PC is doing
            t = time.perf_counter()
            ch.score(ctx, c)
            times.append(time.perf_counter() - t)
        took = min(times)
        self.assertLess(took, 0.05, f"one score took {took * 1000:.0f} ms")

    def test_indexes_built_at_once_on_several_threads(self):
        """Part 9: two requests building indexes at once could both evict the same one (KeyError, a 500)."""
        import threading
        errors, go = [], threading.Barrier(8)

        def build():
            go.wait()
            try:
                for _ in range(1000):
                    rows = [{"subject": "a", "stamp": 1, "field": "memory", "old": "", "new": "", "source": "save"}]
                    ch.Ctx(sims={}, changes=rows, families=[], notes={}, packs=0, now=0).save_stamps()
            except Exception as e:  # noqa: BLE001
                errors.append(e)
        was = sys.getswitchinterval()
        sys.setswitchinterval(1e-6)   # threads swap often, so the old race showed every time
        try:
            ts = [threading.Thread(target=build) for _ in range(8)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
        finally:
            sys.setswitchinterval(was)
        self.assertEqual(errors, [])
        self.assertLessEqual(len(ch._INDEXES), 4)


class UpgradeTests(unittest.TestCase):
    def test_upgrade_keeps_counts_and_renamed_items(self):
        c = ch.new_challenge(1, "advanced", A, 0)
        for it in c["items"]:     # as v6.76 made them
            if it["label"] in ("Sim Shrink visits", "Reloads (not for a glitch)"):
                it["kind"], it["opts"] = "manual_count", {}
        shrink = next(i for i in c["items"] if i["label"] == "Sim Shrink visits")
        reload = next(i for i in c["items"] if i["label"] == "Reloads (not for a glitch)")
        reload["label"] = "My reloads"           # renamed by the player: left alone
        c["manual"] = {shrink["id"]: 2, reload["id"]: 4}
        c = ch.validate(c)
        up = ch.upgrade(copy.deepcopy(c))
        s2 = next(i for i in up["items"] if i["id"] == shrink["id"])
        r2 = next(i for i in up["items"] if i["id"] == reload["id"])
        self.assertEqual((s2["kind"], s2["opts"], s2["label"]), ("game_event", {"event": "shrink"}, "Sim Shrink visits"))
        self.assertEqual(r2["kind"], "manual_count")
        self.assertEqual(up["manual"], c["manual"])
        self.assertEqual(ch.validate(up), up)
        self.assertEqual(ch.upgrade(copy.deepcopy(up)), up, "a second upgrade changes nothing")
        ctx = legacy_family()
        it = next(i for i in ch.score(ctx, up)["items"] if i["id"] == shrink["id"])
        self.assertEqual(it["score"], -2, "the hand count still counts")

    def test_validate_refuses_an_unknown_event(self):
        c = ch.new_challenge(1, "custom", None, 0)
        c["items"] = [item("game_event", opts={"event": "teleport"})]
        with self.assertRaises(ValueError):
            ch.validate(c)


if __name__ == "__main__":
    unittest.main()
