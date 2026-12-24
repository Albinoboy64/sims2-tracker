"""Finding Sims (master plan, stage 7): the search across neighbourhoods. The page's half is in page_checks_finding.js."""
import unittest

from helpers import TempCase, sim

import db


class Finding(TempCase):
    def setUp(self):
        super().setUp()
        sims = [sim(guid="00000001", first="Benjamin", last="Baldwin"), sim(guid="00000002", first="Zoë", last="O’Mackey"),
                sim(guid="00000003", first="100%", last="Real_Sim"), sim(guid="00000004", first="Rex", last="Baldwin", species="dog")]
        self.store.ingest({"id": self.home, "stamp": 1000.0, "name": "Test Valley", "families": [], "sims": sims, "rels": []})

    def found(self, text, **more):
        return [s["guid"] for s in self.store.search(text, [self.home], **more)]

    def test_words_in_any_order_with_or_without_accents(self):
        for text in ("Benjamin Baldwin", "baldwin benjamin", "ben  bald", '"min bald"'):
            self.assertEqual(self.found(text), ["00000001"], text)
        self.assertEqual(self.found('"baldwin benjamin"'), [])
        self.assertEqual(self.found("zoe o'mackey"), ["00000002"])

    def test_signs_are_only_themselves(self):
        self.assertEqual(self.found("%"), ["00000003"])
        self.assertEqual(self.found("l_s"), ["00000003"])
        self.assertEqual(self.found('"'), [])
        self.assertEqual(self.found("   "), [])

    def test_no_more_than_asked_for_and_nowhere_to_look(self):
        self.assertEqual(len(self.found("a", limit=1)), 1)
        self.assertEqual(self.store.search("ben", []), [])

    def test_words(self):
        self.assertEqual(db.search_words('  Café "New  Town" x'), ["cafe", "new town", "x"])


if __name__ == "__main__":
    unittest.main()
