"""studio/roomsizes: room names and sizes from floorplan text (brief 9). Every label here is made up, in the patterns
UK listing plans use."""
import random
import time
import unittest

import helpers  # noqa: F401 - puts the repo on the path

from studio import roomsizes

# (text, name, width, depth)
LABELS = [
    ("Kitchen 4.20m x 3.10m (13'9\" x 10'2\")", "Kitchen", 4.2, 3.1),
    ("BEDROOM 1  3.45 x 2.90m", "BEDROOM 1", 3.45, 2.9),
    ("Lounge 15'2\" x 11'8\" (4.62 x 3.56m)", "Lounge", 4.62, 3.56),
    ("Bathroom 2.1m x 1.8m max", "Bathroom", 2.1, 1.8),
    ("Living/Dining Room 6.30m x 3.40m (20'8 x 11'2)", "Living/Dining Room", 6.3, 3.4),
    ("Dining Room\n3.60m x 3.00m\n11'10\" x 9'10\"", "Dining Room", 3.6, 3.0),
    ("Master Bedroom\n4.01 x 3.33m", "Master Bedroom", 4.01, 3.33),
    ("Study 2.40 x 2.10", "Study", 2.4, 2.1),
    ("Utility 1.95m x 1.60m", "Utility", 1.95, 1.6),
    ("WC 1.50m x 0.90m", "WC", 1.5, 0.9),
    ("En-suite 2.20m x 1.40m", "En-suite", 2.2, 1.4),
    ("En Suite 7'3\" x 4'7\"", "En Suite", 2.21, 1.4),
    ("Hall 4.5m x 1.2m", "Hall", 4.5, 1.2),
    ("Entrance Hall 5.10m x 1.95m", "Entrance Hall", 5.1, 1.95),
    ("Landing 3.00m x 0.95m", "Landing", 3.0, 0.95),
    ("Garage 5.20m x 2.60m (17'1\" x 8'6\")", "Garage", 5.2, 2.6),
    ("Conservatory 3.25m x 3.05m", "Conservatory", 3.25, 3.05),
    ("Kitchen/Breakfast Room 5.40m x 2.85m", "Kitchen/Breakfast Room", 5.4, 2.85),
    ("Kitchen / Diner 17'9\" x 12'0\"", "Kitchen / Diner", 5.41, 3.66),
    ("Sitting Room 16ft 4in x 12ft 1in", "Sitting Room", 4.98, 3.68),
    ("Family Room 14 ft x 11 ft", "Family Room", 4.27, 3.35),
    ("Bedroom 2 11' x 9'", "Bedroom 2", 3.35, 2.74),
    ("Bedroom 3 2.70m x 2.10m (8'10\" x 6'11\")", "Bedroom 3", 2.7, 2.1),
    ("Bedroom Four 2.55 x 2.15m", "Bedroom Four", 2.55, 2.15),
    ("Loft Room 5.80m x 3.20m", "Loft Room", 5.8, 3.2),
    ("Cellar 3.10m x 2.75m", "Cellar", 3.1, 2.75),
    ("Dressing Room 2.00m x 1.85m", "Dressing Room", 2.0, 1.85),
    ("Playroom 3.3 x 2.9m", "Playroom", 3.3, 2.9),
    ("Office 3.3m x 2.9", "Office", 3.3, 2.9),
    ("Snug 3.00 m x 2.50 m", "Snug", 3.0, 2.5),
    ("Porch 1.8 metres x 1.1 metres", "Porch", 1.8, 1.1),
    ("Pantry 150cm x 120cm", "Pantry", 1.5, 1.2),
    ("Store 1200mm x 900mm", "Store", 1.2, 0.9),
    ("Shower Room 2.10m by 1.70m", "Shower Room", 2.1, 1.7),
    ("Kitchen 4,20m x 3,10m", "Kitchen", 4.2, 3.1),
    ("Kitchen 4.2Om x 3.1Om", "Kitchen", 4.2, 3.1),
    ("Kitchen 4.O5m x 3.00m", "Kitchen", 4.05, 3.0),
    ("Kitchen 4.20m × 3.10m", "Kitchen", 4.2, 3.1),
    ("Kitchen 4.20m X 3.10m", "Kitchen", 4.2, 3.1),
    ("Lounge 15’2” x 11’8”", "Lounge", 4.62, 3.56),
    ("Lounge 15'2'' x 11'8''", "Lounge", 4.62, 3.56),
    ("Lounge 15′2″ x 11′8″", "Lounge", 4.62, 3.56),
    ("Lounge 15'-2\" x 11'-8\"", "Lounge", 4.62, 3.56),
    ("LOUNGE: 4.62m (15'2\") x 3.56m (11'8\")", "LOUNGE", 4.62, 3.56),
    ("Lounge 15'2\" (4.62m) x 11'8\" (3.56m)", "Lounge", 4.62, 3.56),
    ("Bedroom - 3.80m x 3.00m", "Bedroom", 3.8, 3.0),
    ("Bedroom: 3.80m x 3.00m", "Bedroom", 3.8, 3.0),
    ("Kitchen (4.20m x 3.10m)", "Kitchen", 4.2, 3.1),
    ("Kitchen [4.20 x 3.10]", "Kitchen", 4.2, 3.1),
    ("Kitchen 4.20m x 3.10m / 13'9\" x 10'2\"", "Kitchen", 4.2, 3.1),
    ("Kitchen 13'9\" x 10'2\" / 4.20m x 3.10m", "Kitchen", 4.2, 3.1),
    ("Kitchen 4.20m x\n3.10m", "Kitchen", 4.2, 3.1),
    ("BEDROOM\n2\n3.10m x 2.95m", "BEDROOM 2", 3.1, 2.95),
    ("Kitchen measuring 4.20m x 3.10m", "Kitchen", 4.2, 3.1),
    ("Reception Room approx 4.30m x 3.70m", "Reception Room", 4.3, 3.7),
    ("Bay Bedroom 4.55m into bay x 3.10m", "Bay Bedroom", 4.55, 3.1),
    ("Bedroom 1 4.55m max x 3.10m", "Bedroom 1", 4.55, 3.1),
    ("Sun Room 3.95m x 2.45m (13'0\" x 8'0\")", "Sun Room", 3.95, 2.45),
    ("Workshop 6.00m x 4.00m", "Workshop", 6.0, 4.0),
    ("Annexe Kitchenette 2.30m x 2.00m", "Annexe Kitchenette", 2.3, 2.0),
    ("Cloakroom 1.65m x 0.85m", "Cloakroom", 1.65, 0.85),
    ("Boot Room 6'0\" x 5'6\"", "Boot Room", 1.83, 1.68),
    ("Orangery 4.80m x 3.60m", "Orangery", 4.8, 3.6),
    ("4.20m x 3.10m", "", 4.2, 3.1),
    ("Utility\n2.61m\u00d73.48m\n(8'7\" \u00d7 11'5\")", "Utility", 2.61, 3.48),
    ("Conservatory\n3.45m\u00d7 4.16m\n(11'4\" \u00d7 13'8\")", "Conservatory", 3.45, 4.16),
    ("wc 5.65mx4.08m (18'6\"x13'5\")", "wc", 5.65, 4.08),
]

JUNK = [
    "", " ", "\n\n", "Ground Floor", "First Floor", "Not to scale", "For illustrative purposes only",
    "Total area: approx. 84.5 sq m (909 sq ft)", "Approximate gross internal floor area 1,020 sq. ft. / 94.8 sq. m.",
    "Gross internal area 95.2m2", "Screen 1920 x 1080", "10 x 8", "Flat 2 x 4", "Call 01223 456789",
    "Plot 3.5 x 2", "Photo 6x4 inches", "A4 210 x 297", "Scale 1:100", "EPC rating C", "Offers over 450,000",
    "3 bedrooms 2 bathrooms", "Version 1.5 x 2.0", "4.20 x 3.10 inches", "Garden 120m x 90m", "Tile 0.1m x 0.1m",
    "13'14\" x 10'2\"", "x", "m x m", "' x '", "Kitchen m x 3m", "Built in 1930", "N 52.2 x E 0.12", "2024 x 2025",
]


class RoomSizeTests(unittest.TestCase):
    def test_labels(self):
        self.assertGreaterEqual(len(LABELS), 60)
        for text, name, width, depth in LABELS:
            with self.subTest(text):
                got = roomsizes.parse(text)
                self.assertEqual([(r.name, r.width, r.depth) for r in got], [(name, width, depth)])

    def test_junk_finds_nothing(self):
        for text in JUNK:
            with self.subTest(text):
                self.assertEqual(roomsizes.parse(text), [])

    def test_max_and_approximate(self):
        def marks(text):
            [r] = roomsizes.parse(text)
            return r.max, r.approx
        self.assertEqual(marks("Bathroom 2.1m x 1.8m max"), (True, False))
        self.assertEqual(marks("Bathroom 2.1m x 1.8m (max)"), (True, False))
        self.assertEqual(marks("Bathroom 2.1m max x 1.8m"), (True, False))
        self.assertEqual(marks("Bedroom 4.55m into bay x 3.10m"), (True, False))
        self.assertEqual(marks("Lounge 4.5m x 3.6m into bay"), (True, False))
        self.assertEqual(marks("Lounge 4.5m x 3.6m\n(maximum)"), (True, False))
        self.assertEqual(marks("Study approx. 2.40m x 2.10m"), (False, True))
        self.assertEqual(marks("Study 2.40m x 2.10m approximately"), (False, True))
        self.assertEqual(marks("Study 2.40m x 2.10m"), (False, False))

    def test_a_whole_plan_of_text(self):
        text = ("GROUND FLOOR\n"
                "Lounge\n4.62m x 3.56m\n15'2\" x 11'8\"\n"
                "Kitchen/Diner\n5.40m x 2.85m max\n"
                "WC\n1.50m x 0.90m\n"
                "FIRST FLOOR\n"
                "Bedroom 1 3.45 x 2.90m Bedroom 2 3.10 x 2.95m\n"
                "Total area: approx. 84.5 sq m\n"
                "Not to scale. Approximate measurements.")
        got = roomsizes.parse(text)
        self.assertEqual([(r.name, r.width, r.depth, r.max) for r in got],
                         [("Lounge", 4.62, 3.56, False), ("Kitchen/Diner", 5.4, 2.85, True), ("WC", 1.5, 0.9, False),
                          ("Bedroom 1", 3.45, 2.9, False), ("Bedroom 2", 3.1, 2.95, False)])
        self.assertIn("4.62m x 3.56m", got[0].text)
        self.assertIn("15'2\"", got[0].text)
        self.assertNotIn("Kitchen", got[0].text)

    def test_the_text_is_as_given(self):
        [r] = roomsizes.parse("Kitchen 4,2Om × 3.10m")
        self.assertEqual(r.text, "Kitchen 4,2Om × 3.10m")

    def test_a_size_in_a_sentence_has_no_name(self):
        [r] = roomsizes.parse("This lovely home has a very large kitchen which the owners have fitted 4.20m x 3.10m")
        self.assertEqual((r.name, r.width), ("", 4.2))

    def test_read_order_keeps_each_rooms_label_together(self):
        boxes = [(300, 100, 380, 120, "Kitchen"), (20, 101, 90, 121, "Lounge"),
                 (20, 124, 160, 144, "4.62m x 3.56m"), (300, 123, 440, 143, "5.40m x"), (450, 124, 500, 143, "2.85m"),
                 (25, 147, 150, 167, "15'2\" x 11'8\""), (20, 600, 200, 620, "Not to scale")]
        text = roomsizes.read_order(boxes)
        self.assertEqual(sorted((r.name, r.width, r.depth) for r in roomsizes.parse(text)),
                         [("Kitchen", 5.4, 2.85), ("Lounge", 4.62, 3.56)])
        self.assertEqual(roomsizes.read_order([]), "")

    def test_not_a_string(self):
        for bad in (None, 5, b"Kitchen 4m x 3m", ["x"]):
            self.assertEqual(roomsizes.parse(bad), [])

    def test_random_damage_never_crashes(self):
        rng = random.Random(20261213)
        bits = [t for t, *_ in LABELS] + JUNK
        alphabet = "0123456789.,'\" xXm()[]/-\n×’” by ft in max approx Oo\x00\U0001F3E0"
        for case in range(3000):
            text = list("\n".join(rng.sample(bits, rng.randint(1, 4))))
            for _ in range(rng.randint(1, 30)):
                i = rng.randrange(len(text) + 1)
                what = rng.random()
                if what < 0.4 and text:
                    del text[min(i, len(text) - 1)]
                elif what < 0.7:
                    text.insert(i, rng.choice(alphabet))
                elif text:
                    text[min(i, len(text) - 1)] = rng.choice(alphabet)
            got = roomsizes.parse("".join(text))
            for r in got:
                self.assertTrue(roomsizes.SIDE_MIN <= r.width <= roomsizes.SIDE_MAX, (case, r))
                self.assertTrue(roomsizes.SIDE_MIN <= r.depth <= roomsizes.SIDE_MAX, (case, r))
                self.assertLessEqual(len(r.name), roomsizes.NAME_MAX)

    def test_long_hostile_text_is_quick(self):
        began = time.perf_counter()
        for text in ("1' " * 100_000, "4.20m x " * 30_000, "(" * 200_000, "max " * 50_000, "1" * 200_000,
                     "4.20m x 3.10m\n" * 5_000):
            roomsizes.parse(text)
        self.assertLess(time.perf_counter() - began, 20)


if __name__ == "__main__":
    unittest.main()
