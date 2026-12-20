"""v6.14: pets are told apart from Sims (species right after the turn-offs, checked on save copies)."""
import struct
import time
import unittest

from helpers import TempCase, sim

import db
import sims2data


def record(ver, species):
    d = bytearray(0x200)
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<H", d, sims2data.O_SPECIES, species)
    return bytes(d)


class SpeciesTests(unittest.TestCase):
    def test_species_codes(self):
        self.assertEqual([sims2data.species(record(0x36, v), 0x36) for v in (0, 1, 2, 3)], ["", "Large dog", "Small dog", "Cat"])

    def test_saves_before_nightlife_have_no_species(self):
        self.assertEqual(sims2data.species(record(0x20, 3), 0x20), "")

    def test_unknown_values_are_people(self):
        self.assertEqual(sims2data.species(record(0x36, 9), 0x36), "")


class LifeStateTests(unittest.TestCase):
    def test_life_state_flags(self):
        def rec(v):
            d = bytearray(0x200)
            struct.pack_into("<H", d, sims2data.O_LIFE, v)
            return bytes(d)
        self.assertEqual(sims2data.life_states(rec(0)), [])
        self.assertEqual(sims2data.life_states(rec(0x400)), ["Witch"])          # 20 witches in save copies
        self.assertEqual(sims2data.life_states(rec(0x100)), ["PlantSim"])       # Rose and Daisy Greenman
        self.assertEqual(sims2data.life_states(rec(0x0C)), ["Vampire"])
        self.assertEqual(sims2data.life_states(rec(0x04)), ["Vampire"], "0x4 alone is a vampire with the smoke off (r86)")
        self.assertEqual(sims2data.life_states(rec(0x02)), [], "0x2 is permanent platinum, not a life state")
        self.assertEqual(sims2data.life_states(rec(0x21)), ["Werewolf", "Zombie"])
        self.assertEqual(sims2data.life_states(rec(0x10)), [], "0x10 is on hundreds of ordinary townies: not a life state")


class PetHistoryTests(TempCase):
    def save(self, sims, when, members):
        fams = [{"id": 1, "name": "Roseland", "lot": 11, "funds": 100, "household": True, "members": members,
                 "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": when, "name": "Test Valley", "families": fams, "sims": sims, "rels": []})

    def test_pets_for_sale_coming_and_going_arent_news(self):
        t = time.time()
        owner = sim(household="Roseland")
        self.save([owner], t, [owner["guid"]])
        stray = sim(guid="00000f01", first="Tigger", last="", household="", playable=False, species="Cat", group="Pet for sale")
        self.save([owner, stray], t + 10, [owner["guid"]])
        self.save([owner], t + 20, [owner["guid"]])
        self.assertEqual([r for r in self.store.history(self.home) if r["subject"] == "00000f01"], [])

    def test_a_new_household_pet_is_news(self):
        t = time.time()
        owner = sim(household="Roseland")
        self.save([owner], t, [owner["guid"]])
        dog = sim(guid="00000f02", first="Porthos", last="Roseland", household="Roseland", species="Small dog")
        self.save([owner, dog], t + 10, [owner["guid"], dog["guid"]])
        self.assertIn(("00000f02", "new"), {(r["subject"], r["field"]) for r in self.store.history(self.home)})

    def test_stats_count_pets_separately(self):
        owner = sim(household="Roseland")
        dog = sim(guid="00000f02", first="Porthos", household="Roseland", species="Small dog")
        cat = sim(guid="00000f03", first="Tigger", household="", playable=False, species="Cat")
        row = db._stats_row({"sims": [owner, dog, cat], "families": [
            {"id": 1, "household": True, "funds": 5, "members": [owner["guid"], dog["guid"]]}]})
        self.assertEqual((row["members"], row["townies"], row["pets"]), (1, 0, 1))


if __name__ == "__main__":
    unittest.main()
