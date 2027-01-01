"""Readings from the game's own scripts (research r81-r87, 18 Dec 2026): paid days off, pension, witch titles, bought
lifetime benefits, best friends for life, pets' commands, business perks and the game's names for the life-state bits.
Each is held back by sims2data.SAVE_READINGS until its sitting; with every switch off the reader gives what it gave
before."""
import os
import struct
from unittest import mock

from helpers import TempCase, package

import sims2data as S
from test_moredata import ngbh

ALL_ON = {k: True for k in S.SAVE_READINGS}
NEW_KEYS = {"days_off", "pension", "witch_title", "benefits", "bff", "bff_soon", "commands", "shop", "ran_away",
            "habits", "pet_traits"}


def sdsc(guid, stage="Adult", life=0, pet=0, ver=0x36, **at):
    d = bytearray(S.GUID_OFFSET[ver] + 8)
    struct.pack_into("<I", d, 4, ver)
    struct.pack_into("<I", d, S.GUID_OFFSET[ver], guid)
    struct.pack_into("<H", d, S.O_AGE, next(k for k, v in S.AGES.items() if v == stage))
    struct.pack_into("<H", d, S.O_LIFE, life)
    struct.pack_into("<H", d, S.O_SPECIES, pet)
    for off, (fmt, v) in at.items():
        struct.pack_into(fmt, d, int(off[1:], 16), v)
    return bytes(d)


def value(v):
    if isinstance(v, dict):
        return b"\5" + table(v)
    if isinstance(v, str):
        return b"\4" + struct.pack("<I", len(v)) + v.encode()
    if isinstance(v, bool):
        return b"\3" + struct.pack("<I", v)
    if isinstance(v, float):
        return b"\0" + struct.pack("<f", v)
    return b"\1" + struct.pack("<i", v)


def table(t):
    return struct.pack("<i", len(t)) + b"".join(value(k) + value(v) for k, v in t.items())


def tables(ts):
    """A neighbour data record as the game writes it (cTSDataTables, r81)."""
    out = struct.pack("<ii", 1, len(ts))
    for tid, t in ts.items():
        name = S.DATA_TABLES[tid].encode()
        out += struct.pack("<iI", tid, len(name)) + name + table(t)
    return out


def rel(values):
    """A relationship record: version, value count, the values."""
    return struct.pack("<II", 2, len(values)) + struct.pack(f"<{len(values)}i", *values)


class Parts(TempCase):
    def test_neighbour_tables(self):
        rec = {1: {"Reward Points": 3, "Wholesale 1": True}, 3: {0x31343E41: 1000, -0x4E590E98: 400},
               5: {2: {1: 1.0, 2: 48.0}}, 7: {1: "Joanne", 2: "Lee"}}
        got = S.neighbor_tables(tables(rec))
        self.assertEqual(got[1], {"Reward Points": 3, "Wholesale 1": 1})
        self.assertEqual(got[5], {2: {1: 1.0, 2: 48.0}})
        self.assertEqual(S.pet_commands(got[3]), {"Speak": 1000, "Roll Over": 400}, "keys are signed in the record")
        good = tables(rec)
        for bad, why in ((good + b"\0", "bytes left over"), (good[:-3], "cut short"),
                         (struct.pack("<i", 2) + good[4:], "another version"),
                         (good.replace(b"\4\6\0\0\0Joanne", b"\x09\6\0\0\0Joanne"), "unknown value kind")):
            with self.assertRaises(ValueError, msg=why):
                S.neighbor_tables(bad)

    def test_benefits_by_the_games_numbers(self):
        """Benefit n is bit n mod 16 of saved value n // 16 (r88: the game's token property k is saved value k - 1);
        14 is Eureka!, 23 Super Fertility, 32 Life of Luxury, as the game's own routines number them (r87)."""
        vals = [(1 << 0) | (1 << 14), 1 << (23 - 16), 1 << (32 - 32), 0, 0, 0, 0]
        self.assertEqual(S.bought_benefits(vals), ["Hospitality", "Eureka!", "Super Fertility", "Life of Luxury"])
        self.assertEqual(S.bought_benefits([0] * 7), [])
        # (r88's sitting step: Slower Need Decay - Social and Comfort, n = 28, is values[1] = 0x1000)
        self.assertEqual(S.bought_benefits([0, 0x1000, 0, 0, 0, 0, 0]), [S.BENEFITS[28]])
        self.assertEqual(len(S.BENEFITS), 36)

    def test_witch_titles(self):
        """The game's text list 0x04D2: title 1 is entry 14, "the Atrociously Evil Witch"; odd for a witch, even for a
        warlock; 13 "the Infallibly Good Witch" (the 16 good witches in the saves)."""
        self.assertEqual([S.WITCH_TITLES[t - 1] for t in (1, 2, 7, 8, 13, 14)],
                         ["the Atrociously Evil Witch", "the Atrociously Evil Warlock", "the Witch", "the Warlock",
                          "the Infallibly Good Witch", "the Infallibly Good Warlock"])
        with mock.patch.dict(S.SAVE_READINGS, ALL_ON):
            title = {"x%03X" % S.O_TITLE: ("<H", 13)}
            self.assertEqual(S._extra_fields(sdsc(1, life=0x400, **title), 0x36, 0, None)["witch_title"],
                             "the Infallibly Good Witch")
            self.assertNotIn("witch_title", S._extra_fields(sdsc(1, **title), 0x36, 0, None), "not a witch (any more)")
            self.assertNotIn("witch_title", S._extra_fields(sdsc(1, life=0x400, ver=0x33), 0x33, 0, None), "no such field")

    def test_days_off_and_pension(self):
        pto, pension = {"x%03X" % S.O_PTO: ("<h", 1300)}, {"x%03X" % S.O_PENSION: ("<h", 657)}
        with mock.patch.dict(S.SAVE_READINGS, ALL_ON):
            self.assertEqual(S._extra_fields(sdsc(1, **pto), 0x36, 0x12345678, None)["days_off"], 1300)
            self.assertNotIn("days_off", S._extra_fields(sdsc(1, **pto), 0x36, 0, None), "no job")
            retired = {"x%03X" % S.O_RETIRED_CAREER: ("<I", 0x12345678)}
            self.assertEqual(S._extra_fields(sdsc(1, "Elder", **pension, **retired), 0x36, 0, None)["pension"], 657)
            self.assertNotIn("pension", S._extra_fields(sdsc(1, "Elder", **pension), 0x36, 0, None), "never worked")

    def test_pet_habits_and_traits(self):
        """r92: habits share the commands' table, by GUID, good at +1000 and bad at -1000; 0x2FE68D19 (the game's own
        strays) is left out. Traits are bits of 0x19A, pets only (humans hold other values there)."""
        table = {0xD180AA08: 1000, -(2 ** 32 - 0x7180AFA3): -1000, 0x5180AF36: 412.0, 0x2FE68D19: 1000, 0x31343E41: 1000}
        self.assertEqual(S.pet_habits(table), {"Housebroken": 1000, "Clean": -1000, "Playful": 412})
        porthos = sdsc(1, pet=3, **{"x19a": ("<H", 0b1000100101)})       # (Porthos Roseland in Belladonna Cove)
        with mock.patch.dict(S.SAVE_READINGS, {k: False for k in S.SAVE_READINGS}):
            self.assertNotIn("pet_traits", S._extra_fields(porthos, 0x36, 0, None), "switched off: as before")
        with mock.patch.dict(S.SAVE_READINGS, ALL_ON):
            self.assertEqual(S._extra_fields(porthos, 0x36, 0, None)["pet_traits"], ["Genius", "Hyper", "Friendly", "Finicky"])
            self.assertNotIn("pet_traits", S._extra_fields(sdsc(1, **{"x19a": ("<H", 5)}), 0x36, 0, None), "pets only")

    def test_life_states_by_the_games_names(self):
        """r86: 0x4 alone is a vampire (0x8 is only the smoke), 0x200 Bigfoot, 0x80 a pet that ran away. The old rule
        needed all of 0xC, so a vampire with the smoke off read as nothing."""
        with mock.patch.dict(S.SAVE_READINGS, {k: False for k in S.SAVE_READINGS}):
            self.assertEqual(S.life_states(sdsc(1, life=0x4)), [], "switched off: as before")
        with mock.patch.dict(S.SAVE_READINGS, ALL_ON):
            self.assertEqual(S.life_states(sdsc(1, life=0x4)), ["Vampire"])
            self.assertEqual(S.life_states(sdsc(1, life=0xC)), ["Vampire"])
            self.assertEqual(S.life_states(sdsc(1, life=0x201)), ["Bigfoot", "Zombie"])
            self.assertEqual(S.life_states(sdsc(1, life=0x2)), [], "permanent platinum isn't a life state")
            self.assertEqual(S._extra_fields(sdsc(1, life=0x80, pet=3), 0x36, 0, None).get("ran_away"), 1)
            self.assertNotIn("ran_away", S._extra_fields(sdsc(1, life=0x80), 0x36, 0, None), "only pets run away")


class WholeNeighbourhood(TempCase):
    """Three Sims and a cat: 1 and 2 are best friends for life, 1 and 3 on their way (48 Sim hours left), the cat knows
    Speak and is part-way to Shake, 2 has bought a lifetime benefit (the token as the 18 Dec sitting's save held it) and owns
    a business with two perks."""

    def hood(self):
        folder = os.path.join(self.tmp, "Saves", "N901")
        guids = [0x1111, 0x2222, 0x3333, 0x4444]
        res = [(S.T_SDSC, 1, i + 1, sdsc(g, pet=3 if g == 0x4444 else 0), False) for i, g in enumerate(guids)]
        bff = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1]   # value 9 bit 0: RelFlags2.BFF
        res += [(S.T_SREL, 1, (1 << 16) | 2, rel(bff), False), (S.T_SREL, 1, (2 << 16) | 1, rel(bff), False),
                (S.T_SREL, 1, (1 << 16) | 3, rel([0] * 10), False)]
        res += [(S.T_NEIGHBOR_DATA, 0xFFFFFFFF, 1, tables({5: {3: {1: 1.0, 2: 48.0}, 2: {1: 1.0, 2: 10.0}}}), False),
                (S.T_NEIGHBOR_DATA, 0xFFFFFFFF, 4, tables({3: {0x31343E41: 1000, -0x0ED3A054: 300, -0x2E7F55F8: -1000}}), False),
                (S.T_NEIGHBOR_DATA, 0xFFFFFFFF, 2, tables({1: {"Reward Points": 2, "Wholesale 1": True,
                                                               "Head For Numbers": True}}), False),
                (S.T_NGBH, 1, 1, ngbh(True, {2: [(0x33E355C0, [0, 0x1000, 0, 1, 0, 0, 1, 0])]}), False)]
        package(os.path.join(folder, "N901_Neighborhood.package"), res)
        os.makedirs(os.path.join(folder, "Characters"), exist_ok=True)
        return folder

    def load(self, on):
        names = {g: ("Sim", "%x" % g) for g in (0x1111, 0x2222, 0x3333, 0x4444)}
        with mock.patch.object(S, "_character_names", lambda *a, **k: names), \
                mock.patch.dict(S.SAVE_READINGS, ALL_ON if on else {k: False for k in S.SAVE_READINGS}):
            return {s["guid"]: s for s in S.load_neighborhood(self.hood())["sims"]}

    def test_read(self):
        got = self.load(True)
        self.assertEqual(got["00004444"]["habits"], {"Housebroken": -1000})     # (signed key 0xD180AA08: Yardbroken)
        self.assertEqual(got["00001111"]["bff"], ["00002222"])
        self.assertEqual(got["00002222"]["bff"], ["00001111"])
        self.assertEqual(got["00001111"]["bff_soon"], [["00003333", 48, 1]], "2 is already a best friend for life")
        self.assertEqual(got["00004444"]["commands"], {"Speak": 1000, "Shake": 300})
        self.assertNotIn("commands", got["00001111"])
        self.assertEqual(got["00002222"]["shop"], {"points": 2, "perks": ["Wholesale 1", "Head For Numbers"]})
        self.assertEqual(got["00002222"]["benefits"], ["Slower Need Decay - Social and Comfort"])

    def test_switched_off_reads_as_before(self):
        off, on = self.load(False), self.load(True)
        for g, s in off.items():
            self.assertFalse(NEW_KEYS & set(s), g)
            self.assertEqual(s, {k: v for k, v in on[g].items() if k not in NEW_KEYS}, g)


class Shipped(TempCase):
    def test_which_are_on(self):
        """On after the 18 Dec sittings: pets' commands, pension, best friends for life, vacation days, bought benefits,
        pets' habits and traits, and witch titles; life states after Sitting C (20 Dec). The shop waits for its sitting
        (docs/HISTORY.md, "Readings from the game's scripts")."""
        self.assertEqual({k for k, v in S.SAVE_READINGS.items() if v},
                         {"pet_commands", "pension", "bff", "days_off", "benefits", "pet_habits", "pet_traits",
                          "witch_title", "life_states"})

    def test_life_states_as_shipped(self):
        """Sitting C (20 Dec): Make Vampire gave Cara 0x4 without the smoke bit and the game showed her as a vampire;
        the cheat's Bigfoot carried 0x200. As shipped, both read by the game's own names."""
        self.assertEqual(S.life_states(sdsc(1, life=0x4)), ["Vampire"])
        self.assertEqual(S.life_states(sdsc(1, life=0x200)), ["Bigfoot"])
        self.assertEqual(S._extra_fields(sdsc(1, life=0x80, pet=3), 0x36, 0, None).get("ran_away"), 1)

    def test_secondary_aspiration_is_value_0(self):
        """The 18 Dec evening sitting: Elizabeth Aspir picked Knowledge and her token held the single value 32."""
        self.assertEqual(S._secondary_aspiration([(S.TOKEN_SECONDARY_ASP, [32])]), ("Knowledge", [32]))
        self.assertEqual(S._secondary_aspiration([(S.TOKEN_SECONDARY_ASP, [])]), ("", []))
        self.assertEqual(S._secondary_aspiration([]), ("", None))
