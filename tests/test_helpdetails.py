"""Copy details for help (phase 4.1): the redactor hides user names, folder paths and neighbourhood, Sim and file
names, keeps the game's own names, and the report carries what it says it does."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
import helpdetails  # noqa: E402

GAME = r"C:\Users\Annabel\Documents\EA Games\The Sims 2 Ultimate Collection"


def red(**kw):
    names = kw.pop("names", {"Sim": ["Anna Smith", "Bob Newbie"], "household": ["Newbie"], "neighbourhood": ["Sunny Vale"],
                             "name": ["Anna"], "user": ["Annabel"]})
    return helpdetails.Redactor(names, kw.pop("roots", {"game folder": GAME, "tracker data": r"D:\Tracker\data"}))


class RedactorTests(unittest.TestCase):
    def test_paths_and_roots(self):
        r = red()
        out = r.text(GAME + r"\Neighborhoods\N001\N001_Neighborhood.package")
        self.assertEqual(out, r"<game folder>\Neighborhoods\N001\N001_Neighborhood.package")
        out = r.text(r"Couldn't read C:\Users\Annabel\Downloads\Hair by Me\long hair.package: damaged")
        self.assertEqual(out, r"Couldn't read <user folder>\Downloads\<folder 1>\<file 1>.package: damaged")
        self.assertNotIn("Annabel", out)

    def test_any_account_name_hidden(self):
        out = red().text(r"C:\Users\SomeoneElse\Desktop\thing.txt")
        self.assertNotIn("SomeoneElse", out)
        self.assertTrue(out.startswith("<user folder>"))

    def test_other_drives_and_network(self):
        r = red()
        out = r.text(r"saved to E:\My Stuff\Sims Backup\x.zip, and \\nas\share\Ann\y.zip")
        self.assertNotIn("My Stuff", out)
        self.assertNotIn("Ann", out)
        self.assertIn(r"E:\<folder 1>", out)
        self.assertIn("<network folder>", out)

    def test_folders_with_a_dash_in_their_name(self):
        """Readiness review: " - " ended a path, so "OneDrive - Contoso Ltd" and "Games - Ann Smith" were sent in the
        clear (OneDrive for work names its folder after the employer)."""
        r = red()
        out = r.text(r"Couldn't read C:\Users\Ann\OneDrive - Contoso Ltd\Documents\Downloads\Jane Smith Hair\x.package")
        for word in ("Contoso", "Jane", "Smith"):
            self.assertNotIn(word, out)
        out = r.text(r"D:\Games - Ann Smith\Sims\y.package - damaged")
        self.assertNotIn("Smith", out)
        self.assertTrue(out.endswith(".package - damaged"), out)
        self.assertEqual(r.text(r"Moved C:\Users\Ann\Desktop - done"), r"Moved <user folder>\Desktop - done")   # still ends there

    def test_forward_slashes_and_quotes(self):
        out = red().text('File "C:/Users/Annabel/AppData/Local/Tracker/app/server.py", line 3')
        self.assertNotIn("Annabel", out)
        self.assertIn("server.py", out.replace("<file 1>.py", "server.py"))   # (a file name the game doesn't make: hidden)

    def test_same_thing_same_stand_in(self):
        r = red()
        a = r.text(r"E:\Mine\one.package")
        b = r.text(r"E:\Mine\one.package and E:\Mine\two.package")
        self.assertEqual(a, r"E:\<folder 1>\<file 1>.package")
        self.assertIn(r"E:\<folder 1>\<file 2>.package", b)

    def test_names(self):
        out = red().text("Reading Sunny Vale: Anna Smith's memories, Bob Newbie and the Newbie household, Anna alone")
        for n in ("Sunny Vale", "Anna", "Bob", "Newbie"):
            self.assertNotIn(n, out)
        self.assertIn("<neighbourhood 1>", out)
        self.assertIn("<Sim 1>", out)
        self.assertIn("<household 1>", out)

    def test_names_whole_words_only(self):
        out = red().text("Annabelle and Annapolis")   # (not "Anna" inside a longer word)
        self.assertIn("Annabelle", out)
        self.assertIn("Annapolis", out)

    def test_user_name_and_email(self):
        out = red().text("Signed in as Annabel (annabel.x@example.co.uk)")
        self.assertEqual(out, "Signed in as <user> (<email>)")

    def test_file_names_outside_paths(self):
        out = red().text('Skipped "my best hair.package" and cool_sofa.package, kept N001_Lot12.package and Sims2EP9.exe')
        self.assertNotIn("my best hair", out)
        self.assertNotIn("cool_sofa", out)
        self.assertIn("N001_Lot12.package", out)
        self.assertIn("Sims2EP9.exe", out)

    def test_game_names_kept(self):
        out = red().text(r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection\EP9\TSBin\Sims2EP9.exe")
        self.assertEqual(out, r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 2 Legacy Collection\EP9\TSBin\Sims2EP9.exe")

    def test_program_parts_kept(self):
        """(17 Dec sitting) DLL names in a crash's "loaded alongside" list said nothing personal and are kept."""
        out = red().text("Alongside: steamclient.dll, WININET.dll, tier0_s.dll, ld_TS2Extender.asi, "
                         r"C:\Users\Annabel\AppData\Local\Discord\DiscordHook64.dll and cool_sofa.package")
        for n in ("steamclient.dll", "WININET.dll", "tier0_s.dll", "ld_TS2Extender.asi", "DiscordHook64.dll"):
            self.assertIn(n, out)
        self.assertNotIn("Annabel", out)
        self.assertNotIn("cool_sofa", out)

    def test_the_games_title_survives_a_sim_called_sims(self):
        """(17 Dec sitting) A household called Sims turned "The Sims 2" into "The <name 1> 2"."""
        r = red(names={"household": ["Sims"], "Sim": ["Tom Sims"]})
        out = r.text("The Sims 2 stopped while the Sims household and Tom Sims were on the lot; Sims 2 Tracker saw it")
        self.assertTrue(out.startswith("The Sims 2 stopped while the <household 1> household and <Sim 1>"), out)
        self.assertIn("Sims 2 Tracker saw it", out)
        self.assertEqual(r.text("the sims2 folder"), "the sims2 folder")

    def test_odd_input(self):
        self.assertEqual(red().text(""), "")
        self.assertEqual(red().text(None), "")
        r = helpdetails.Redactor({"Sim": ["x", "12", None, "A" * 300]}, {"bad": None})
        self.assertEqual(r.text("x 12 C:\\"), "x 12 C:\\")
        self.assertTrue(r.text("a" * 10000))

    def test_many_names_quick(self):
        names = {"Sim": ["Sim%05d Family%05d" % (i, i) for i in range(5000)]}
        r = helpdetails.Redactor(names, {})
        self.assertIn("<Sim 1>", r.text("hello Sim04999 Family04999 there"))


class ReportTests(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            logp = os.path.join(d, "tracker.log")
            with open(logp, "w", encoding="utf-8") as f:
                for i in range(80):
                    f.write("2026-12-13 10:00:%02d,000 INFO line %d\n" % (i % 60, i))
                f.write("2026-12-13 10:01:00,000 ERROR Couldn't read " + GAME + "\\Downloads\\x y.package\n")
                f.write("Traceback (most recent call last):\n  File \"C:\\Users\\Annabel\\t.py\", line 1\nValueError: bad\n")
                f.write("2026-12-13 10:02:00,000 INFO Anna Smith moved in\n")
            txt = helpdetails.report("7.92", ["Ultimate Collection", "Legacy Collection"], True, red(), logp,
                                     error="Couldn't read Sunny Vale. Try again.")
        self.assertIn("Sims 2 Tracker 7.92", txt)
        self.assertIn("Windows", txt)
        self.assertIn("Editions found: Ultimate Collection, Legacy Collection", txt)
        self.assertIn("Studio: on", txt)
        self.assertIn("Error shown: Couldn't read <neighbourhood 1>. Try again.", txt)
        self.assertIn("Last error in the log: 2026-12-13 10:01:00,000 ERROR", txt)
        self.assertIn("ValueError: bad", txt)
        self.assertIn("Recent log lines (40):", txt)
        for bad in ("Annabel", "Anna Smith", "Sunny Vale", "x y.package"):
            self.assertNotIn(bad, txt)

    def test_report_without_log(self):
        txt = helpdetails.report("7.92", [], False, red(), os.path.join(tempfile.gettempdir(), "no-such-tracker.log"), with_log=False)
        self.assertIn("Editions found: none", txt)
        self.assertIn("Studio: off", txt)
        self.assertIn("Last error in the log: none", txt)
        self.assertNotIn("Recent log lines", txt)


if __name__ == "__main__":
    unittest.main()
