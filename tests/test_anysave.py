"""Saves from any copy of the game (plan Part 1, B): one damaged record never sinks a neighbourhood, and record
versions the tracker hasn't seen find their Sim's ID per neighbourhood. Made-up records only."""
import os
import struct

from helpers import TempCase, package

import health
import sims2data


def sdsc(guid, ver=0x36, off=None, size=None):
    off = sims2data.GUID_OFFSET.get(ver) if off is None else off
    d = bytearray(size or off + 8)
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<I", d, off, guid)
    return bytes(d)


class AnySave(TempCase):
    def hood(self, records):
        folder = os.path.join(self.tmp, "Saves", "N900")
        package(os.path.join(folder, "N900_Neighborhood.package"),
                [(sims2data.T_SDSC, 1, i + 1, d, False) for i, d in enumerate(records)])
        return folder

    def test_a_short_sim_record_is_left_out_and_counted(self):
        good = sdsc(0x1111)
        short = good[:12]
        data = sims2data.load_neighborhood(self.hood([good, short, sdsc(0x2222)]))
        self.assertEqual(sorted(s["guid"] for s in data["sims"]), ["00001111", "00002222"])
        self.assertEqual(data["unread"]["sims"], 1)

    def test_unread_findings_say_the_rest_is_fine(self):
        self.assertEqual(health.unread_findings(None), [])
        self.assertEqual(health.unread_findings({"sims": 0, "households": 0, "sections": []}), [])
        [f] = health.unread_findings({"sims": 3, "households": 0, "sections": []})
        self.assertIn("3 Sims couldn't be read", f["text"] if "text" in f else str(f))
        self.assertIn("The rest of the neighbourhood is fine", str(f))
        got = health.unread_findings({"sims": 1, "households": 2, "sections": ["family tree"]})
        self.assertEqual(len(got), 2)
        self.assertIn("family tree", str(got))

    def test_an_unknown_version_uses_the_offset_most_records_agree_on(self):
        known = {0x1000 + i: ("A", "B") for i in range(5)}
        recs = [sdsc(0x1000 + i, ver=0x40, off=0x200, size=0x220) for i in range(5)]
        decoy = bytearray(recs[0])
        struct.pack_into("<I", decoy, 0x180, 0x1004)   # a chance match earlier in one record
        recs[0] = bytes(decoy)
        self.assertEqual(sims2data.guess_guid_offsets(recs, known), {0x40: 0x200})
        guessed = sims2data.guess_guid_offsets(recs, known)
        self.assertEqual(sims2data._sim_guid(recs[0], 0x40, known, guessed), 0x1000)
        self.assertNotIn(0x40, sims2data.GUID_OFFSET, "nothing is remembered between neighbourhoods")

    def test_too_few_agreeing_records_are_not_trusted(self):
        known = {0x1000 + i: ("A", "B") for i in range(5)}
        recs = [sdsc(0x1000 + i, ver=0x41, off=0x200 + 4 * i, size=0x240) for i in range(5)]
        self.assertEqual(sims2data.guess_guid_offsets(recs, known), {0x41: None})
        self.assertIsNone(sims2data._sim_guid(recs[0], 0x41, known, {0x41: None}))
        two = [sdsc(0x1000 + i, ver=0x42, off=0x1F0, size=0x220) for i in range(2)]
        self.assertEqual(sims2data.guess_guid_offsets(two, known), {0x42: 0x1F0}, "fewer than 3: all must agree")

    def test_known_versions_are_read_as_before(self):
        for ver, off in sims2data.GUID_OFFSET.items():
            self.assertEqual(sims2data._sim_guid(sdsc(0xABCD, ver), ver, {}, {}), 0xABCD)
        self.assertEqual(sims2data.guess_guid_offsets([sdsc(1, 0x36)], {1: ("a", "b")}), {})
