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


if __name__ == "__main__":
    unittest.main()
