"""Time mods (7.16, audit TM1-TM6): mods known by their contents (knownmods.py), the away-from-home token
community-time mods put on Sims, and what it changes: off-screen marks, rotation days and reloads. Made-up
packages and saves with the same keys and GUIDs as the real mods; no mod files are in the repo."""
import os

from helpers import T, TempCase, bhav, objd, package

import ccscan
import challenges
import knownmods
import sims2data
from test_anysave import sdsc
from test_moredata import ngbh

NOPKE_TOKEN, CJH_TOKEN = 0x008ED409, 0xEC191A3C
VEHICLE = 0x7F4EA230


def nopke(folder, name="simNopke-communityTime-core.package", body=b"\x01"):
    return package(os.path.join(folder, name), [
        (T["BHAV"], VEHICLE, 0x203B, bhav("Functional - Main", body), False),
        (T["BHAV"], VEHICLE, 0x2062, bhav("Main - Res - Return - Start", body), False),
        (T["BHAV"], 0x7F67E299, 0x1001, bhav("CT - Update"), False),
        (T["OBJD"], 0x7F67E299, 0x41A7, objd("Nopke - Community Time Token / Helper", NOPKE_TOKEN), False)])


def cjh(folder, name="CJH_CommTime(StandAlone).package"):
    return package(os.path.join(folder, name), [
        (T["BHAV"], VEHICLE, 0x203B, bhav("Functional - Main", b"\x02\x02"), False),
        (T["BHAV"], VEHICLE, 0x2222, bhav("Community Time Token"), False),
        (T["OBJD"], 0x7F399BFE, 0x41A7, objd("Token - Community Time", CJH_TOKEN), False)])


class Game:
    """A GameIndex stand-in: the game's own behaviour resources."""
    def __init__(self, keys):
        self.behaviour = {(t << 64) | (g << 32) | i for t, g, i in keys}
        self.scene, self.loose2 = set(), set()

    def changes(self, t, g, i):
        return ((t << 64) | (g << 32) | i) in self.behaviour

    def replaces(self, t, g, i):
        return False

    def has(self, t, i):
        return False


FULL = Game([(T["BHAV"], VEHICLE, i) for i in (0x203B, 0x2062, 0x20EC, 0x2178, 0x2031, 0x205B, 0x2158, 0x21C4)])


class KnownMods(TempCase):
    """TM1: one table, matched by what's inside the files."""

    def scan(self, game=FULL):
        return ccscan.scan(os.path.join(self.tmp, "Downloads"), game)

    def kinds(self, rep):
        return sorted((f["kind"], f["level"]) for f in rep["findings"])

    def test_two_community_time_mods_are_one_plain_problem(self):
        dl = os.path.join(self.tmp, "Downloads")
        nopke(dl, "zz renamed.package")   # a renamed copy is still known
        cjh(dl)
        rep = self.scan()
        self.assertEqual(sorted(e["id"] for e in rep["known"]), ["cjh_ct", "nopke_ct"])
        self.assertTrue(all(e["time_mod"] for e in rep["known"]))
        same = [f for f in rep["findings"] if f["kind"] == "same_job"]
        self.assertEqual(len(same), 1)
        self.assertIn("do the same job", same[0]["detail"])
        self.assertIn("Community Time by Nopke", same[0]["detail"], "the one read last (zz) probably wins")
        self.assertNotIn("conflict", [f["kind"] for f in rep["findings"]], "told once, not again as a generic clash")
        self.assertNotIn("global_mod", [f["kind"] for f in rep["findings"]], "named instead")
        self.assertEqual([f["kind"] for f in rep["findings"]].count("known_mod"), 2)

    def test_one_mod_alone_is_information_only(self):
        nopke(os.path.join(self.tmp, "Downloads"))
        rep = self.scan()
        self.assertEqual(self.kinds(rep), [("known_mod", "info")])
        self.assertEqual(rep["known"][0]["missing"], [])

    def test_a_copy_without_the_parts_it_changes_is_told(self):
        """E4: worked out per copy of the game, from its own index."""
        nopke(os.path.join(self.tmp, "Downloads"))
        rep = self.scan(Game([(T["BHAV"], VEHICLE, 0x203B)]))
        known = rep["known"][0]
        self.assertEqual(sorted(known["missing"]), ["7F4EA230-2062", "7F4EA230-20EC", "7F4EA230-2178"])
        [f] = [f for f in rep["findings"] if f["kind"] == "known_mod"]
        self.assertIn("3 of the game parts it changes aren't in this copy", f["detail"])
        self.assertIn("made for a pack this copy doesn't have", f["detail"])
        self.assertEqual(self.scan(None)["known"][0]["missing"], [], "no game index: nothing guessed")

    def test_settings_without_the_mod_and_timesync_without_its_ep_check(self):
        dl = os.path.join(self.tmp, "Downloads")
        package(os.path.join(dl, "config.package"), [(T["BCON"], 0x7F67E299, 0x1001, b"Settings".ljust(64, b"\0") + b"\0\0", False)])
        package(os.path.join(dl, "ld_timesync.package"), [
            (T["OBJD"], 0xFFFFFFFF, 0x41A7, objd("Controller - LD - Time Sync", 0x8BBCB737), False)])
        rep = self.scan()
        notes = [f["detail"] for f in rep["findings"] if f["kind"] == "known_part"]
        self.assertEqual(len(notes), 2, notes)
        self.assertTrue(any("not Community Time by Nopke itself" in n for n in notes))
        self.assertTrue(any("Smarter EP Check by CJ" in n for n in notes))
        known = rep.get("known") or []
        self.assertEqual([e["name"] for e in known if e.get("time_mod")], ["TimeSync by LD"])
        self.assertTrue(any(e.get("timesync") for e in known) and not any(e.get("job") == "community time" for e in known))

    def test_story_progression_and_visit_other_sims(self):
        """(outstanding 48) Made-up packages with the real mods' object IDs: known whatever the files are called."""
        dl = os.path.join(self.tmp, "Downloads")
        put = lambda name, *res: package(os.path.join(dl, name), list(res))
        put("one.package", (T["OBJD"], 0xFFFFFFFF, 0x41A7, objd("Controller - Jobs", 0xE535A5B6), False))
        put("two.package", (T["BHAV"], 0x7F00B9E6, 0x2004, bhav("Enabled?"), False))
        put("three.package", (T["BHAV"], VEHICLE, 0x205A, bhav("Functional - Main - Ownable"), False),
            (T["BHAV"], VEHICLE, 0x230D, bhav("Visit Sim - Get Address To Visit"), False),
            (T["OBJD"], 0x7F594DBA, 0x41A7, objd("Token - Visitors Wealth", 0x0055FD72), False))
        rep = self.scan()
        self.assertEqual({e["id"]: e["files"] for e in rep["known"]},
                         {"ld_story": ["one.package"], "ld_story_common": ["two.package"], "cjh_visit": ["three.package"]})
        said = [f["detail"] for f in rep["findings"] if f["kind"] == "known_mod"]
        self.assertTrue(any(d.startswith("Visit Other Sims by CJH: ") for d in said) and any(d.startswith("Story Progression by LazyDuchess: ") for d in said), said)
        [part] = [f for f in rep["findings"] if f["kind"] == "known_part"]   # TimeSync is missing, its own shared files aren't
        self.assertIn("usually comes with TimeSync by LD, which isn't in Downloads", part["detail"])
        os.remove(os.path.join(dl, "two.package"))
        self.assertTrue(any("Story Progression's shared files and TimeSync by LD, which aren't" in f["detail"] for f in self.scan()["findings"]))
        os.remove(os.path.join(dl, "one.package"))
        put("two.package", (T["BHAV"], 0x7F00B9E6, 0x2004, bhav("Enabled?"), False))
        [part] = [f for f in self.scan()["findings"] if f["kind"] == "known_part"]
        self.assertIn("Story Progression's shared files are here, but not Story Progression by LazyDuchess itself, so they do nothing.", part["detail"])

    def test_nothing_known_means_nothing_new(self):
        package(os.path.join(self.tmp, "Downloads", "hair.package"), [(T["BHAV"], VEHICLE, 0x203B, bhav("Functional - Main"), False)])
        rep = self.scan()
        self.assertEqual(rep["known"], [])
        self.assertEqual(self.kinds(rep), [("global_mod", "info")])

    def test_a_mod_with_no_resources_of_its_own_is_known_by_most_of_its_changes(self):
        """MogHughson's Apartments and Shopping changes 15 community object behaviours: all of them (or nearly) make it
        that mod; one or two of the same, from another mod, don't."""
        keys = sorted(knownmods.BY_ID["mog_apt_shop"]["keys_most"])
        dl = os.path.join(self.tmp, "Downloads")
        package(os.path.join(dl, "apartments-and-shopping.package"),
                [(t, g, i, bhav("Shop - Test"), False) for t, g, i in keys[:13]])
        package(os.path.join(dl, "other register fix.package"), [(t, g, i, bhav("Fix"), False) for t, g, i in keys[:2]])
        rep = self.scan()
        [e] = [e for e in rep["known"] if e["id"] == "mog_apt_shop"]
        self.assertEqual(e["files"], ["apartments-and-shopping.package"])
        self.assertFalse(e["time_mod"])

    def test_every_entry_is_well_formed(self):
        for m in knownmods.KNOWN:
            self.assertTrue(m.get("guids") or m.get("keys") or m.get("keys_most") or m.get("variants"), m["id"])
            for k in ("id", "name", "kind", "what", "tracker"):
                self.assertTrue(m.get(k), (m["id"], k))
            for n in m.get("needs", []) + ([m["part_of"]] if m.get("part_of") else []):
                self.assertIn(n, knownmods.BY_ID)
        self.assertEqual(set(knownmods.AWAY_TOKENS.values()) - set(knownmods.BY_ID), set())


class AwayToken(TempCase):
    """TM2: a Sim carrying a community-time mod's token is away from home; read from the save in either layout (E3)."""

    def test_read_in_both_layouts(self):
        for new in (True, False):
            folder = os.path.join(self.tmp, "Saves", "N90%d" % new)
            tokens = {1: [(NOPKE_TOKEN, [1, 2, 3])], 2: [(0x500D3795, [0])]}
            package(os.path.join(folder, os.path.basename(folder) + "_Neighborhood.package"),
                    [(sims2data.T_SDSC, 1, 1, sdsc(0x1111), False), (sims2data.T_SDSC, 1, 2, sdsc(0x2222), False),
                     (sims2data.T_NGBH, 0, 1, ngbh(new, tokens), False)])
            data = sims2data.load_neighborhood(folder)
            by = {s["guid"]: s for s in data["sims"]}
            self.assertEqual(by["00001111"].get("away"), "nopke_ct", new)
            self.assertNotIn("away", by["00002222"])
            self.assertEqual(data["time_mods"], ["ld_timesync", "nopke_ct"])


def sim(guid, first, fam, age="Adult", **extra):
    s = {"guid": guid, "first": first, "last": "Alto" if fam == 1 else "Bell", "age": age, "dead": False, "gone": False,
         "playable": True, "gender": "Female", "career": "", "job": "", "household": "Alto" if fam == 1 else "Bell",
         "family_id": fam, "aspiration": "", "ltw": "", "tree": {}, "age_days_left": 20}
    s.update(extra)
    return s


class Saves(TempCase):
    def setUp(self):
        super().setUp()
        self.lots = {1: 100.0, 2: 100.0}
        self.sims = [sim("00000001", "Ann", 1), sim("00000002", "Bea", 2)]

    def save(self, t, played=(), **extra):
        for f in played:
            self.lots[f] = t
        fams = [{"id": f, "name": "Alto" if f == 1 else "Bell", "lot": 10 * f, "funds": 100, "household": True,
                 "members": [s["guid"] for s in self.sims if s["family_id"] == f], "lot_saved": self.lots[f], "area": ""}
                for f in (1, 2)]
        self.store.ingest({"id": self.home, "stamp": t, "name": "Test Valley", "families": fams,
                           "sims": [dict(s) for s in self.sims], "rels": [], **extra})

    def rows(self):
        with self.store.lock:
            return {(r["subject"], r["field"]): r["offscreen"] for r in self.store.conn.execute(
                "SELECT subject, field, offscreen FROM changes WHERE hood=? AND source='save'", (self.home,))}


class OffScreen(Saves):
    """TM3: a household out with a community-time mod (in this save or the one before) was being played."""

    def test_ageing_while_out_is_not_a_story_mod(self):
        self.save(1000.0)
        self.sims[1]["away"] = "nopke_ct"
        self.save(2000.0, played=[1], time_mods=["nopke_ct"])          # Bea goes out: her lot isn't saved
        self.sims[1].pop("away")
        self.sims[1]["age"] = "Elder"
        self.sims.append(sim("00000003", "Cat", 2, age="Baby"))
        self.save(3000.0, played=[1])                                   # back home, still not saved there
        self.assertEqual(self.rows(), {("00000002", "age"): 0, ("00000003", "new"): 0})
        self.assertIsNone(self.store.hood_prefs(self.home).get("offscreen_seen"))
        self.assertEqual(self.store.hood(self.home)["time_mods_seen"], {"nopke_ct": 2000.0})
        self.assertNotIn("time_mods", self.store.hood(self.home)["prefs"], "a tracker flag, not a setting")

    def test_without_the_token_nothing_changes(self):
        """S3: the same saves without the mod are marked exactly as before."""
        self.save(1000.0)
        self.save(2000.0, played=[1])
        self.sims[1]["age"] = "Elder"
        self.save(3000.0, played=[1])
        self.assertEqual(self.rows(), {("00000002", "age"): 1})
        self.assertEqual(self.store.hood_prefs(self.home).get("offscreen_seen"), 3000.0)
        self.assertEqual(self.store.hood(self.home)["time_mods_seen"], {})


class RotationDays(Saves):
    """TM4: the age-bar drop while a household was out counts towards its next session at home."""

    def play(self, with_mod):
        self.save(1000.0, played=[1, 2])
        self.sims[0]["age_days_left"] = 18
        self.save(2000.0, played=[1])                    # Ann plays two days at home
        self.sims[0]["age_days_left"] = 15
        if with_mod:
            self.sims[0]["away"] = "cjh_ct"
        self.save(3000.0)                                # three days out on a community lot: her lot isn't saved
        self.sims[0].pop("away", None)
        self.sims[0]["age_days_left"] = 14
        self.save(4000.0, played=[1])                    # home again, one more day
        return self.store._rotation(self.home, self.store.hood(self.home)["sims"], {})

    def test_time_out_counts_with_a_community_time_mod(self):
        got = self.play(True)
        mine = [s for s in self.store.sessions() if s["hood"] == self.home and s["fam"] == 1]
        self.assertEqual(len(mine), 2)
        days = self.days_of(got)
        self.assertEqual(days, [2, 4], "the three days out belong to the session after")

    def test_without_the_mod_the_days_are_as_before(self):
        self.assertEqual(self.days_of(self.play(False)), [2, 1])

    def days_of(self, rot):
        found = []

        def walk(x):
            if isinstance(x, dict):
                if x.get("fam") == 1 and "days" in x and "secs" in x:
                    found.append((x.get("end"), x["days"]))
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(rot)
        return [d for _, d in sorted(dict(found).items())]


class Reloads(TempCase):
    """TM5: a visit to the household's own lot while its Sims were out isn't a reload, in a game with such a mod."""

    def ctx(self, away):
        fams = [{"id": 1, "lot": 10, "members": ["00000001"], "household": True, "name": "Alto"}]
        loads = [{"t": 2100.0, "family": 1, "lot": 10, "end": 2400.0}]
        return challenges.Ctx(sims={}, changes=[], families=fams, notes={}, packs=0, now=5000.0, plays=[(1, 1000.0)],
                              loads=loads, away=away)

    def test_a_visit_while_out_is_not_a_reload(self):
        self.assertEqual(challenges.reloads(self.ctx([]), 1), [(2100.0, 2400.0)], "without a mod: as before (FE1)")
        out = [(1000.0, frozenset()), (2000.0, frozenset({"00000001"})), (3000.0, frozenset())]
        self.assertEqual(challenges.reloads(self.ctx(out), 1), [], "out with the mod at the save before the visit")
        home = [(1000.0, frozenset()), (2000.0, frozenset({"00000009"})), (3000.0, frozenset())]
        self.assertEqual(challenges.reloads(self.ctx(home), 1), [(2100.0, 2400.0)], "someone else was out")
