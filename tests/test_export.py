"""Excel export and other small guards (v6.12)."""
import io
import unittest
import zipfile

from helpers import TempCase

import xlsx


class ExportTests(unittest.TestCase):
    def test_sheet_names_excel_refuses_are_cleaned(self):
        self.assertEqual(xlsx.sheet_title("Sims: Town [2]?"), "Sims  Town  2")
        self.assertEqual(xlsx.sheet_title("'quoted'"), "quoted")
        self.assertEqual(xlsx.sheet_title(""), "Sheet1")
        self.assertEqual(len(xlsx.sheet_title("x" * 50)), 31)

    def test_same_long_names_get_numbers_and_never_loop(self):
        """Audit FE6: a taken name of 28 or more characters made the numbering loop for ever."""
        import zipfile
        import io as _io
        import xlsx
        long = "A very long neighbourhood name here"
        data = xlsx.write_workbook([(long, [["x"]], [10]), (long, [["y"]], [10]), (long, [["z"]], [10])])
        wb = zipfile.ZipFile(_io.BytesIO(data)).read("xl/workbook.xml").decode()
        names = __import__("re").findall(r'<sheet name="([^"]+)"', wb)
        self.assertEqual(len(set(n.lower() for n in names)), 3, names)
        self.assertTrue(all(len(n) <= 31 for n in names))
        self.assertTrue(names[1].endswith(" 2") and names[2].endswith(" 3"), names)

    def test_control_characters_never_reach_the_file(self):
        blob = xlsx.write_xlsx([["Name"], ["Bad\x01Name\x1f"]], sheet_name="A/B")
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            sheet = z.read("xl/worksheets/sheet1.xml").decode()
            book = z.read("xl/workbook.xml").decode()
        self.assertIn("BadName", sheet)
        self.assertIn('name="A B"', book)


class SettingsKeyTests(TempCase):
    def test_wildcards_in_a_folder_name_dont_match_other_neighborhoods(self):
        self.store.set_hood_pref(f"{self.inst}~NX01", "turn_days", 3)
        self.assertEqual(self.store.hood_prefs(f"{self.inst}~N_01"), {})
        self.assertEqual(self.store.hood_prefs(f"{self.inst}~N%"), {})
        self.assertEqual(self.store.hood_prefs(f"{self.inst}~NX01"), {"turn_days": 3})


class SearchTests(TempCase):
    def test_find_sims_by_name_in_every_neighborhood(self):
        from test_history import sim
        other = f"{self.inst}~N002"
        for hood, sims in ((self.home, [sim(first="Rick", last="Contrary")]),
                           (other, [sim(guid="00000def", first="Ricky", last="100%_Real"), sim(guid="00000f01", first="Ricky", species="Cat")])):
            self.store.ingest({"id": hood, "stamp": 1.0, "name": hood, "families": [], "sims": sims, "rels": []})
        names = lambda q, hoods: sorted(s["first"] + " " + s["last"] for s in self.store.search(q, hoods))
        self.assertEqual(names("rick", [self.home, other]), ["Rick Contrary", "Ricky 100%_Real"], "pets are left out")
        self.assertEqual(names("rick", [other]), ["Ricky 100%_Real"])
        self.assertEqual(names("100%_", [self.home, other]), ["Ricky 100%_Real"])
        self.assertEqual(names("0_", [self.home, other]), [], "% and _ are plain characters")
        self.assertEqual(self.store.search("x", []), [])


if __name__ == "__main__":
    unittest.main()
