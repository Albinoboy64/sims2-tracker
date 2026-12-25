"""Building outlines from OpenStreetMap data (studio/osm_outline.py), for the Lot maker.

Samples in tests/data/osm/ (see SOURCES.txt there):
- real_*.json: Map data © OpenStreetMap contributors, ODbL. Three small areas of Cambridge, fetched from the public
  Overpass API on 13 Dec 2026 with the question fetch_area asks, and saved unchanged: houses off Mill Road
  (52.20218, 0.13344, 40 m), Newnham College's Principal's Lodge and garage (52.19950, 0.10967, 30 m) and Trinity
  College's Whewell's Court G to P (52.20755, 0.11904, 30 m).
- Everything else is hand-made in OpenStreetMap's XML and Overpass's JSON layouts, with invented ids and positions.

No test touches the network: fetch_area is never called. Skipped where the studio folder isn't present (Sims 2
Tracker Classic)."""
import os
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)

try:
    from studio import osm_outline as osm
except ImportError:
    osm = None

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "osm")


def sample(name):
    with open(os.path.join(DATA, name), "rb") as f:
        return f.read()


def area(ring):
    """Signed area of a closed ring: negative when it runs clockwise (x east, y north)."""
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:])) / 2


def by_id(found):
    return {b["id"]: b for b in found}


@unittest.skipIf(osm is None, "the studio folder isn't here")
class Samples(unittest.TestCase):
    def check_ring(self, ring, clockwise):
        self.assertEqual(ring[0], ring[-1], "a ring is closed")
        self.assertGreaterEqual(len(ring), 4)
        self.assertTrue(all(a != b for a, b in zip(ring, ring[1:])), "no repeated points next to each other")
        self.assertEqual(area(ring) < 0, clockwise)

    def test_terraced_street(self):
        found = by_id(osm.outlines(sample("terraced_street.osm")))
        self.assertEqual(sorted(found), ["way/101", "way/102", "way/103", "way/104"])   # the road isn't a building
        for b in found.values():
            self.check_ring(b["outline"], clockwise=True)
            self.assertEqual(b["holes"], [])
            self.assertEqual(b["kind"], "house")
            self.assertAlmostEqual(-area(b["outline"]), 4.79 * 8.90, delta=1.0)   # about 4.8 m by 8.9 m each
        self.assertEqual(len(found["way/103"]["outline"]), 5, "the doubled node is dropped")
        self.assertEqual((found["way/101"]["levels"], found["way/101"]["height"]), (2, 6.0))
        self.assertEqual((found["way/102"]["levels"], found["way/102"]["height"]), (None, None))
        self.assertAlmostEqual(found["way/103"]["height"], 7.32, places=2)   # 24 feet
        self.assertEqual(found["way/103"]["roof"], "gabled")
        self.assertEqual((found["way/104"]["levels"], found["way/104"]["height"]), (2, 7.5))   # height wins
        # neighbours share a wall: house 1's east side is house 2's west side
        east = max(x for x, _ in found["way/101"]["outline"])
        west = min(x for x, _ in found["way/102"]["outline"])
        self.assertEqual(east, west)

    def test_detached_house_and_garage(self):
        found = by_id(osm.outlines(sample("detached_with_garage.json")))
        self.assertEqual(sorted(found), ["way/401", "way/402"])   # not the footway, the point or building=no
        house, garage = found["way/401"], found["way/402"]
        self.assertEqual((house["kind"], house["name"], house["roof"]), ("detached", "Rose Cottage", "gabled"))
        self.assertEqual((house["levels"], house["height"]), (2, 8.0))
        self.assertEqual((garage["kind"], garage["name"], garage["roof"], garage["height"]),
                         ("garage", None, "flat", None))
        self.check_ring(house["outline"], clockwise=True)
        self.check_ring(garage["outline"], clockwise=True)   # drawn anticlockwise in the file
        self.assertEqual(house["tags"]["building:levels"], "2")
        self.assertLess(max(x for x, _ in house["outline"]), min(x for x, _ in garage["outline"]),
                        "the garage stands east of the house")

    def test_courtyard_from_a_multipolygon(self):
        [block] = osm.outlines(sample("courtyard.osm"))
        self.assertEqual((block["id"], block["kind"], block["name"]), ("relation/701", "apartments", "Courtyard House"))
        self.assertEqual(len(block["outline"]), 5, "the two halves join into one ring of four corners")
        self.check_ring(block["outline"], clockwise=True)
        [hole] = block["holes"]
        self.check_ring(hole, clockwise=False)
        self.assertAlmostEqual(-area(block["outline"]), 30.0 * 30.1, delta=5)
        self.assertAlmostEqual(area(hole), 9.6 * 10.0, delta=3)
        self.assertEqual(block["height"], 19.5)
        self.assertEqual(block["tags"]["min_height"], "3")
        # the middle of the data is the middle of the block when no centre is given
        xs = [x for x, _ in block["outline"]]
        self.assertAlmostEqual(min(xs) + max(xs), 0, delta=0.02)

    def test_levels_but_no_height(self):
        [office] = osm.outlines(sample("levels_no_height.json"))
        self.assertEqual((office["levels"], office["height"]), (4, 12.0))
        self.assertEqual(office["tags"]["building:min_level"], "1")
        self.check_ring(office["outline"], clockwise=True)

    def test_a_given_centre(self):
        [office] = osm.outlines(sample("levels_no_height.json"), centre=(52.00300, -1.00010))
        self.assertIn((0.0, 0.0), office["outline"], "the south-west corner is at the centre")
        self.assertTrue(all(x >= 0 and y >= 0 for x, y in office["outline"]))

    def test_text_gives_the_same_as_bytes(self):
        data = sample("terraced_street.osm")
        self.assertEqual(osm.outlines(data), osm.outlines(data.decode("utf-8")))


@unittest.skipIf(osm is None, "the studio folder isn't here")
class RealSamples(unittest.TestCase):
    """Real OpenStreetMap data (ODbL; see the top of this file)."""

    def read(self, name, centre):
        data = sample(name)
        self.assertLess(len(data), 100_000)
        got = osm.read_area(data, centre=centre)
        self.assertEqual(got["left_out"], [])
        for b in got["buildings"]:
            self.assertEqual(b["outline"][0], b["outline"][-1])
            self.assertLess(area(b["outline"]), 0, f"{b['id']} runs clockwise")
            for hole in b["holes"]:
                self.assertGreater(area(hole), 0, f"{b['id']}'s courtyard runs anticlockwise")
        return by_id(got["buildings"])

    def test_houses_off_mill_road(self):
        found = self.read("real_cambridge_terraced.json", (52.20218, 0.13344))
        self.assertEqual(len(found), 12)
        kinds = [b["kind"] for b in found.values()]
        self.assertEqual((kinds.count("house"), kinds.count("terrace")), (8, 2))
        flats = found["way/134555065"]
        self.assertEqual((flats["name"], flats["levels"], flats["height"]), ("Petersfield Mansions", 4, 12.0))

    def test_lodge_and_garage(self):
        found = self.read("real_cambridge_lodge_and_garage.json", (52.19950, 0.10967))
        garage, lodge = found["way/160958920"], found["way/119609782"]
        self.assertEqual((garage["kind"], lodge["name"]), ("garage", "Principal's Lodge"))
        self.assertTrue(any(abs(x) < 5 and abs(y) < 5 for x, y in garage["outline"]), "the garage is at the centre")
        pightle = found["way/121517487"]   # levels but no height
        self.assertEqual((pightle["name"], pightle["levels"], pightle["height"]), ("The Pightle", 2, 6.0))
        self.assertNotIn("height", pightle["tags"])

    def test_courtyard(self):
        found = self.read("real_cambridge_courtyard.json", (52.20755, 0.11904))
        court = found["relation/2214089"]
        self.assertEqual((court["name"], court["kind"], len(court["holes"])), ("Whewell's Court G to P", "university", 1))
        hole = court["holes"][0]
        xs, ys = [x for x, _ in court["outline"]], [y for _, y in court["outline"]]
        self.assertTrue(all(min(xs) < x < max(xs) and min(ys) < y < max(ys) for x, y in hole))
        self.assertGreater(-area(court["outline"]), area(hole))
        self.assertEqual(found["way/13864475"]["height"], 12.0)   # Blue Boar I to N: 4 levels


@unittest.skipIf(osm is None, "the studio folder isn't here")
class Tags(unittest.TestCase):
    def test_heights(self):
        for text, metres in (("12", 12.0), ("12.5 m", 12.5), ("12,5", 12.5), ("40 ft", 12.19), ("40'", 12.19),
                             ("12'6\"", 3.81), ("3 metres", 3.0)):
            self.assertEqual(osm._length(text), metres, text)
        for text in (None, "", "tall", "-3", "0", "12;15", "1e9", "5000"):
            self.assertIsNone(osm._length(text), text)

    def test_levels(self):
        self.assertEqual(osm._levels("3"), 3)
        for text in (None, "", "2.5", "2;3", "-1", "0", "many", "9999"):
            self.assertIsNone(osm._levels(text), text)


@unittest.skipIf(osm is None, "the studio folder isn't here")
class DamagedInput(unittest.TestCase):
    def refused(self, data, words, **kw):
        start = time.monotonic()
        with self.assertRaises(ValueError) as caught:
            osm.outlines(data, **kw)
        self.assertLess(time.monotonic() - start, 2.0, "damaged input fails quickly")
        self.assertIn(words, str(caught.exception))

    def left_out(self, data, words, **kw):
        """A broken building is left out, with its reason, and the rest are still given."""
        start = time.monotonic()
        got = osm.read_area(data, **kw)
        self.assertLess(time.monotonic() - start, 2.0, "damaged input is read quickly")
        self.assertTrue(got["left_out"], "something is left out")
        self.assertTrue(all(set(x) == {"id", "reason"} for x in got["left_out"]))
        self.assertIn(words, " ".join(x["reason"] for x in got["left_out"]))
        self.assertEqual(osm.outlines(data, **kw), got["buildings"])
        return got

    def test_damaged_files(self):
        self.refused(sample("damaged_cut_off.osm"), "damaged")
        self.refused(sample("damaged_entities.osm"), "DOCTYPE")

    def test_broken_buildings_are_left_out(self):
        for name, words in (("damaged_missing_node.osm", "node 999"),
                            ("damaged_crossing.json", "crosses itself"),
                            ("damaged_not_closed.osm", "isn't closed"),
                            ("damaged_bad_position.json", "isn't on the Earth")):
            with self.subTest(name):
                got = self.left_out(sample(name), words)
                self.assertEqual(got["buildings"], [])
                self.assertEqual([x["id"] for x in got["left_out"]], ["way/10"])

    def test_one_broken_building_among_good_ones(self):
        data = sample("terraced_street.osm").replace(b'<nd ref="13"/><nd ref="3"/><nd ref="2"/>',
                                                     b'<nd ref="3"/><nd ref="13"/><nd ref="2"/>')   # a bow tie
        got = self.left_out(data, "crosses itself")
        self.assertEqual(got["left_out"], [{"id": "way/102", "reason": "its outline crosses itself"}])
        self.assertEqual([b["id"] for b in got["buildings"]], ["way/101", "way/103", "way/104"])

    def test_other_odd_input(self):
        self.refused(b"", "isn't OpenStreetMap")
        self.refused(b"PK\x03\x04 a zip", "isn't OpenStreetMap")
        self.refused(b"<html><body>Busy</body></html>", "<osm>")
        self.refused(b'{"hello": 1}', "no list of elements")
        self.refused(b'{"elements": [1, 2]}', "isn't an object")
        self.refused(b'{"elements": [], "remark": "runtime error: timed out"}', "Overpass reported")
        self.refused(b"[" * 100_000 + b"]" * 100_000, "isn't OpenStreetMap")
        self.refused(b'{"elements": ' + b"[" * 100_000 + b"]" * 100_000 + b"}", "")
        self.refused(b'{"elements": [{"type": "node", "id": "x1", "lat": 1, "lon": 1}]}', "isn't a number")
        self.refused(None, "bytes or text")
        self.refused(sample("courtyard.osm"), "isn't a real latitude", centre=(200, 0))
        self.left_out(sample("courtyard.osm"), "more than 3,000 m", centre=(52.1, -1.0))   # 11 km away
        self.assertEqual(osm.read_area(b'{"elements": []}'), {"buildings": [], "left_out": []})

    def test_too_big(self):
        self.refused(b"{" + b" " * osm.MAX_BYTES + b"}", "too big")

    def test_gap_and_stray_courtyard_in_a_relation(self):
        data = sample("courtyard.osm")
        got = self.left_out(data.replace(b'<member type="way" ref="502" role="outer"/>', b""), "gap")
        self.assertEqual(got["left_out"][0]["id"], "relation/701")
        stray = data.replace(b'lat="52.00209" lon="-1.00015"', b'lat="52.00309" lon="-1.00015"')
        self.left_out(stray, "")   # the moved courtyard now pokes out of the block or crosses itself
        self.left_out(data.replace(b'ref="502" role="outer"', b'ref="599" role="outer"'), "way 599")

    def test_spike_and_flat_outlines(self):
        spike = (b'{"elements": [{"type": "way", "id": 1, "nodes": [1, 2, 3, 4, 5, 1], "geometry": ['
                 b'{"lat": 52.0, "lon": -1.0}, {"lat": 52.0, "lon": -0.9999}, {"lat": 52.0, "lon": -0.9998},'
                 b'{"lat": 52.0, "lon": -0.99985}, {"lat": 52.0001, "lon": -0.9999}, {"lat": 52.0, "lon": -1.0}],'
                 b'"tags": {"building": "yes"}}]}')
        self.left_out(spike, "crosses itself")
        flat = (b'{"elements": [{"type": "way", "id": 1, "nodes": [1, 2, 3, 1], "geometry": ['
                b'{"lat": 52.0, "lon": -1.0}, {"lat": 52.0, "lon": -0.9999}, {"lat": 52.0, "lon": -0.9998},'
                b'{"lat": 52.0, "lon": -1.0}], "tags": {"building": "yes"}}]}')
        self.left_out(flat, "crosses itself")   # a flat outline folds back on itself

    def test_many_buildings_stay_quick(self):
        """A large but valid file (about 2,000 small buildings) is read in well under the time limit."""
        parts, n = [], 0
        for i in range(45):
            for j in range(45):
                lat, lon = 52.0 + i * 0.0001, -1.0 + j * 0.00015
                corners = [(lat, lon), (lat + 0.00005, lon), (lat + 0.00005, lon + 0.0001), (lat, lon + 0.0001)]
                geom = ",".join(f'{{"lat": {a:.6f}, "lon": {b:.6f}}}' for a, b in corners + corners[:1])
                n += 1
                parts.append(f'{{"type": "way", "id": {n}, "geometry": [{geom}], "tags": {{"building": "yes"}}}}')
        data = ('{"elements": [' + ",".join(parts) + "]}").encode("ascii")
        start = time.monotonic()
        found = osm.outlines(data)
        self.assertEqual(len(found), 45 * 45)
        self.assertLess(time.monotonic() - start, 5.0)


@unittest.skipIf(osm is None, "the studio folder isn't here")
class Fetching(unittest.TestCase):
    """Only the parts of fetch_area that don't touch the network: the question it asks and its cache names."""

    def test_query_and_cache_key(self):
        q = osm._query(52.0, -1.0, 60)
        self.assertIn('way["building"](around:60,52.0,-1.0)', q)
        self.assertIn('relation["building"]["type"="multipolygon"]', q)
        self.assertTrue(q.startswith("[out:json]"))
        self.assertEqual(osm._cache_key(52.000041, -1.000021, 60), osm._cache_key(52.000038, -1.000018, 60))
        self.assertEqual(osm.MAX_RADIUS, 150)
        self.assertNotIn("@", osm.USER_AGENT)
        self.assertIn("OpenStreetMap contributors", osm.ATTRIBUTION)

    def test_redirects_are_checked_before_they_are_followed(self):
        """Readiness review: urlopen followed a redirect anywhere, even to the player's router."""
        import urllib.request
        h, req = osm._Hops(), urllib.request.Request(osm.OVERPASS_URL)
        for bad in ("http://overpass-api.de/api/interpreter", "https://192.168.1.1/x", "https://evil.example/x"):
            with self.assertRaises(ValueError, msg=bad):
                h.redirect_request(req, None, 302, "Found", {}, bad)
        self.assertIsNotNone(h.redirect_request(req, None, 302, "Found", {}, "https://overpass-api.de/api/x"))

    def test_a_slow_answer_is_given_up_in_the_end(self):
        """Readiness review: a reply sent a byte at a time held the Lot maker for hours (the time limit was per read)."""
        import io
        now = [0.0]
        def clock():
            now[0] += 10
            return now[0]
        with self.assertRaises(TimeoutError):
            osm._read_within(io.BytesIO(b"x" * 10_000_000), osm.MAX_BYTES, osm.WHOLE_TIME, clock=clock)
        self.assertEqual(osm._read_within(io.BytesIO(b"abc"), 10, 60), b"abc")

    def test_answers_kept_in_memory_are_capped(self):
        """Readiness review: every pin position's answer stayed in memory for the whole session."""
        data, real = sample("detached_with_garage.json"), (osm._open, osm.GAP, dict(osm._memory_cache))

        import io as _io

        class Answer(_io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        osm._open, osm.GAP = (lambda request, timeout: Answer(data)), 0
        osm._memory_cache.clear()
        try:
            for i in range(osm.MEMORY_KEPT + 15):
                osm.fetch_area(52.0 + i / 1000, -1.0, 60)
            self.assertEqual(len(osm._memory_cache), osm.MEMORY_KEPT)
            self.assertIn(osm._cache_key(52.0 + (osm.MEMORY_KEPT + 14) / 1000, -1.0, 60), osm._memory_cache)
        finally:
            osm._open, osm.GAP = real[0], real[1]
            osm._memory_cache.clear()
            osm._memory_cache.update(real[2])

    def test_a_kept_answer_is_asked_for_again_in_time(self):
        """(plan 140) A building mapped after an area was first looked at never showed up: the kept answer was used for good."""
        import io as _io
        import tempfile
        import urllib.error

        class Answer(_io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        area, asked, down = sample("detached_with_garage.json"), [], []
        place = b'[{"lat": "52.1995", "lon": "0.10967", "display_name": "The Old Lodge"}]'

        def opener(data):
            def ask(request, timeout):
                asked.append(request)
                if down:
                    raise urllib.error.URLError("no connection")
                return Answer(data)
            return ask
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(osm, _open=opener(area), _open_search=opener(place), GAP=0, SEARCH_GAP=0,
                                                                     _memory_cache={}, _search_cache={}, _asked_at={}):
            for look, forget in ((lambda: osm.fetch_area(52.0, -1.0, 60, d), osm._memory_cache.clear), (lambda: osm.find_place("The Old Lodge", d), osm._search_cache.clear)):
                asked.clear()
                first = look()
                forget()
                self.assertEqual((look(), len(asked)), (first, 1), "a new answer is used again")
                later = osm.time.time() + osm.ASK_AGAIN + 60
                with mock.patch.object(osm.time, "time", lambda: later):
                    down.append(1)
                    told = {}
                    self.assertEqual((osm.fetch_area(52.0, -1.0, 60, d, told), abs(told["kept"] - osm.time.time() + osm.ASK_AGAIN + 60) < 60), (area, True), "and says when it's from (722)")
                    asked.clear()
                    asked.append(None)
                    self.assertEqual((look(), len(asked)), (first, 2), "an old one is asked for again, and used if there's no answer")
                    self.assertEqual((look(), len(asked)), (first, 3), "and still asked for the next time")
                    down.clear()
                    self.assertEqual((look(), len(asked)), (first, 4))
                    self.assertEqual((look(), len(asked)), (first, 4), "the new answer is used from then on")
                forget()

    def test_an_address_found_by_openstreetmaps_search(self):
        """(8.37, item 35) An address or postcode becomes a position through Nominatim: the text only, the app's own
        User-Agent, the answer kept (in memory and in the folder), nothing found as None, an odd answer refused."""
        import io as _io
        import tempfile

        class Answer(_io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        asked, reply = [], [b'[{"lat": "52.1995", "lon": "0.10967", "display_name": "The Old Lodge, Cambridge"}]']

        def opener(request, timeout):
            asked.append(request)
            return Answer(reply[0])
        real = (osm._open_search, osm.SEARCH_GAP, dict(osm._search_cache))
        osm._open_search, osm.SEARCH_GAP = opener, 0
        osm._search_cache.clear()
        try:
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(osm.find_place("  CB3   9AX ", d), (52.1995, 0.10967, "The Old Lodge, Cambridge"))
                self.assertEqual(len(asked), 1)
                url = asked[0].full_url
                self.assertTrue(url.startswith("https://nominatim.openstreetmap.org/search?"), url)
                self.assertIn("q=CB3+9AX", url)
                self.assertEqual(asked[0].get_header("User-agent"), osm.USER_AGENT)
                self.assertEqual(osm.find_place("cb3 9ax", d)[0], 52.1995)
                self.assertEqual(len(asked), 1, "kept in memory")
                osm._search_cache.clear()
                self.assertEqual(osm.find_place("CB3 9AX", d)[0], 52.1995)
                self.assertEqual(len(asked), 1, "kept in the folder")
                reply[0] = b"[]"
                self.assertIsNone(osm.find_place("nowhere at all", d))
                for odd in (b"{}", b"<html>", b'[{"lat": "95", "lon": "0"}]'):
                    reply[0] = odd
                    osm._search_cache.clear()
                    with self.assertRaises(ValueError):
                        osm.find_place("odd " + odd.decode(), None)
                self.assertIsNone(osm.find_place("", d))
                self.assertIsNone(osm.find_place("x" * (osm.SEARCH_MOST + 1), d))
        finally:
            osm._open_search, osm.SEARCH_GAP = real[0], real[1]
            osm._search_cache.clear()
            osm._search_cache.update(real[2])


if __name__ == "__main__":
    unittest.main()
