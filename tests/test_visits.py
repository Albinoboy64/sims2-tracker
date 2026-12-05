"""Plays when one household is played on another's lot (Visit Other Sims, Story Progression's visits) or in an
apartment: the Live link's lot visits say which household the game was really playing (bridge.lot_visits)."""
from helpers import TempCase


def sim(guid, fam, first):
    return {"guid": guid, "first": first, "last": "", "age": "Adult", "dead": False, "gone": False, "playable": True,
            "household": "", "family_id": fam, "tree": {}}


class Visits(TempCase):
    def save(self, t, saved, visits=None, ages=None, same=(), rels=()):
        """Two households: the Altos on lot 10, the Bakers on lot 20. `saved` = {lot: time its file was saved}. A
        saved lot's Sims change as they would in play (since 7.53 a lot rewritten with nothing changed isn't a play),
        except for the lots in `same`, rewritten as they were (quitting the game without saving)."""
        ages = ages or {}
        self.marks = getattr(self, "marks", {})
        for lot, when in saved.items():
            if lot not in same and when is not None:
                self.marks[lot] = when
        fams = [{"id": 1, "name": "Alto", "lot": 10, "funds": 1, "household": True, "members": ["00000001"],
                 "lot_saved": saved.get(10), "area": ""},
                {"id": 2, "name": "Baker", "lot": 20, "funds": 1, "household": True, "members": ["00000002"],
                 "lot_saved": saved.get(20), "area": ""}]
        sims = [dict(sim("00000001", 1, "Ann"), age=ages.get(1, "Adult"), played=self.marks.get(10)),
                dict(sim("00000002", 2, "Bo"), age=ages.get(2, "Adult"), played=self.marks.get(20))]
        self.store.ingest({"id": self.home, "stamp": t, "name": "V", "families": fams, "sims": sims, "rels": list(rels)}, visits=visits)

    def plays(self):
        """[(household, time)] recorded as plays (not the lots' current save times plays_of adds)."""
        return sorted(tuple(r) for r in self.store.conn.execute("SELECT fam_id, stamp FROM plays WHERE hood=?", (self.home,)))

    def test_a_lot_rewritten_with_nothing_changed_isnt_a_play(self):
        """7.53 (the Ottomas at 2:21 am, 4 Dec 2026): quitting and answering "No" rewrites the played lot as it was.
        That isn't a play, and the lot's newest save time isn't counted as one either, so the visit shows as left
        without saving."""
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 1900.0, 20: 900.0})                 # played and saved
        self.save(3000.0, {10: 2900.0, 20: 900.0}, same=(10,))     # quit without saving: rewritten, nothing changed
        self.assertEqual(self.plays(), [(1, 1900.0)])
        self.assertNotIn((1, 2900.0), self.store.plays_of(self.home), "the rewrite isn't counted from the lot either")
        self.save(4000.0, {10: 3900.0, 20: 900.0})                 # played again: counts
        self.assertEqual(self.plays(), [(1, 1900.0), (1, 3900.0)])

    def test_a_quiet_play_where_only_a_relationship_moved_counts(self):
        """Audit 7.56: a short visit, saved, where the household only talked to someone: their Sims' own data is the
        same, but a relationship moved, so it was played (when the Live link saw them played)."""
        self.save(1000.0, {10: 900.0, 20: 900.0}, rels=[["00000001", "00000002", 10, 5, 0, 0]])
        self.save(2000.0, {10: 1900.0, 20: 900.0}, rels=[["00000001", "00000002", 10, 5, 0, 0]])
        self.save(3000.0, {10: 2900.0, 20: 900.0}, same=(10,), rels=[["00000001", "00000002", 18, 5, 0, 0]],
                  visits=[{"t": 2500.0, "family": 1, "lot": 10, "end": 2950.0}])
        self.assertEqual(self.plays(), [(1, 1900.0), (1, 2900.0)])

    def test_a_lot_rewritten_because_a_neighbour_was_played_isnt_a_play(self):
        """Review after 7.56: without the Live link, a lot rewritten as it was (an apartment neighbour, or a host whose
        visitor was played) counted as played because the played Sims' talk moved this household's ties too."""
        self.save(1000.0, {10: 900.0, 20: 900.0}, rels=[["00000001", "00000002", 10, 5, 0, 0]])
        self.save(2000.0, {10: 1900.0, 20: 1900.0}, same=(10,), rels=[["00000001", "00000002", 30, 5, 0, 0]])
        self.assertEqual([f for f, _ in self.plays()], [2], "the Bakers were played; the Altos' lot was only rewritten")

    def test_without_the_live_link_a_saved_lot_is_a_play(self):
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 900.0, 20: 1900.0})
        self.assertEqual([f for f, _ in self.plays()], [2])

    def test_a_visit_counts_for_the_visitor_not_the_host(self):
        """The Altos visit the Bakers: the game saves the Bakers' lot, but it was the Altos being played."""
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 900.0, 20: 1900.0}, visits=[{"t": 1500.0, "family": 1, "lot": 20, "end": 1950.0}],
                  ages={1: "Elder", 2: "Elder"})
        self.assertEqual([f for f, _ in self.plays()], [1])
        off = dict(self.store.conn.execute("SELECT subject, offscreen FROM changes WHERE field='age'").fetchall())
        self.assertEqual(off.get("00000001"), 0, "the visitor was played: growing up is theirs")

    def test_the_host_played_at_home_still_counts(self):
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 900.0, 20: 1900.0}, visits=[{"t": 1200.0, "family": 2, "lot": 20, "end": 1300.0},
                                                           {"t": 1500.0, "family": 1, "lot": 20, "end": 1950.0}])
        self.assertEqual([f for f, _ in self.plays()], [1, 2])

    def test_an_apartment_played_when_only_the_building_was_saved(self):
        """The Altos' unit is lot 10 in building 30: only the building's file changed."""
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 900.0, 20: 900.0}, visits=[{"t": 1500.0, "family": 1, "lot": 30, "end": None}])
        self.assertEqual(self.plays(), [(1, 1500.0)])

    def test_a_visit_read_twice_still_counts_the_second_time(self):
        """Found in the owner's game (4 Dec 2026): the game wrote files as the Ottomas reached a community lot, so the
        tracker read the neighbourhood mid-visit; the next reading, with the memories made there, no longer saw the visit
        (it had started before the last reading) and marked them as changes nobody played."""
        self.save(1000.0, {10: 900.0, 20: 900.0})
        visit = [{"t": 1500.0, "family": 1, "lot": 30, "end": 1950.0}]
        self.save(1600.0, {10: 900.0, 20: 900.0}, visits=visit)
        self.save(2000.0, {10: 900.0, 20: 900.0}, visits=visit, ages={1: "Elder"})
        off = dict(self.store.conn.execute("SELECT subject, offscreen FROM changes WHERE field='age'").fetchall())
        self.assertEqual(off.get("00000001"), 0, "still the household being played")
        self.assertEqual(self.plays(), [(1, 1500.0)], "one play for one visit")

    def test_saving_an_apartment_doesnt_count_the_neighbours_unit(self):
        """Owner's game (4 Dec 2026): saving the Chos' apartment wrote every unit in the building, so the Rileys next
        door counted as played too. The Altos' unit is lot 10, the Bakers' lot 20, in one building."""
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 1900.0, 20: 1899.0}, visits=[{"t": 1500.0, "family": 1, "lot": 10, "end": None}])
        self.assertEqual(self.plays(), [(1, 1900.0)])
        self.assertNotIn((2, 1899.0), self.store.plays_of(self.home), "challenges don't count it either")
        self.assertIn((1, 1900.0), self.store.plays_of(self.home))
        self.assertNotIn("unplayed_saves", self.store.hood(self.home)["prefs"])

    def test_the_one_off_tidy_of_4_december_takes_only_its_own_entries(self):
        import db
        c, (hood, fam, saved), (ohood, stamp, subs) = self.store.conn, db.Store.TIDY_20261204["riley"], db.Store.TIDY_20261204["ottomas"]
        c.executemany("INSERT INTO plays VALUES (?,?,?)", [(hood, fam, saved), (hood, fam, saved + 1), (hood, 10, saved)])
        c.executemany("INSERT INTO changes (hood, subject, stamp, field, old, new, offscreen) VALUES (?,?,?,?,?,?,1)",
                      [(ohood, subs[0], stamp, "memory", "a", "b"), (ohood, "ad2e610c", stamp, "memory", "a", "b"),
                       (ohood, subs[1], stamp + 1, "memory", "a", "b")])
        c.execute("DELETE FROM settings WHERE key='tidy_20261204'")
        c.commit()
        self.store._tidy_20261204()
        self.assertEqual(sorted(tuple(r) for r in c.execute("SELECT fam_id, stamp FROM plays")), [(fam, saved + 1), (10, saved)])
        self.assertEqual([r[0] for r in c.execute("SELECT subject FROM changes WHERE offscreen=1 ORDER BY id")], ["ad2e610c", subs[1]])

    def test_the_second_one_off_tidy_takes_only_the_test_quit(self):
        """7.41: the Ottomas' play at 02:21 on 4 Dec (the tracker's own test quit the game) goes; their real plays stay."""
        import db
        c, (hood, fam, saved) = self.store.conn, db.Store.TIDY_20261204B
        c.executemany("INSERT INTO plays VALUES (?,?,?)", [(hood, fam, saved), (hood, fam, 1796344388.550122), ("1~E001", fam, saved)])
        c.execute("DELETE FROM settings WHERE key='tidy_20261204b'")
        c.commit()
        self.store._tidy_20261204b()
        self.assertEqual(sorted(tuple(r) for r in c.execute("SELECT hood, fam_id, stamp FROM plays")),
                         [("1~E001", fam, saved), (hood, fam, 1796344388.550122)])
        self.assertEqual(self.store.setting(f"hood:{hood}:unplayed_saves"), {str(fam): saved}, "plays_of would still count that lot save")
        c.execute("INSERT INTO plays VALUES (?,?,?)", (hood, fam, saved))
        self.store._tidy_20261204b()   # once only
        self.assertEqual(c.execute("SELECT COUNT(*) FROM plays WHERE stamp=?", (saved,)).fetchone()[0], 2)

    def test_visits_from_before_the_last_reading_are_ignored(self):
        self.save(1000.0, {10: 900.0, 20: 900.0})
        self.save(2000.0, {10: 900.0, 20: 1900.0}, visits=[{"t": 800.0, "family": 1, "lot": 20, "end": 850.0}])
        self.assertEqual([f for f, _ in self.plays()], [2])
