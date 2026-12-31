"""Decode Sims 2 neighbourhood saves into tracker rows.

Field offsets were worked out against the premade Pleasantview / Strangetown
Sims (whose values are known) and checked on game-upgraded saves (version 0x36).
"""
import functools
import glob
import json
import math
import os
import re
import struct
import threading

import discovery
from dbpf import Package, open_cached
import graves
import knownmods

T_SDSC, T_FAMI, T_SREL, T_SWAF = 0xAACE2EFB, 0x46414D49, 0xCC364C2A, 0xCD95548E
T_NGBH = 0x4E474248
T_FAMILY_TIES = 0x8C870743
O_GENDER = 0x8E  # SDSC: 0 male, 1 female
TOKEN_SECONDARY_ASP = 0x53D08989  # "Token - Secondary Aspiration" (Free Time)
T_STR, T_CTSS, T_OBJD = 0x53545223, 0x43545353, 0x4F424A44

HERE = os.path.dirname(os.path.abspath(__file__))

AGES = {0x01: "Baby", 0x02: "Toddler", 0x03: "Child", 0x10: "Teen", 0x13: "Adult", 0x33: "Elder", 0x40: "Young Adult"}
ZODIAC = ["", "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
          "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
ASPIRATIONS = {1: "Romance", 2: "Family", 4: "Fortune", 8: "Power", 16: "Popularity", 32: "Knowledge",
               64: "Grow Up", 128: "Pleasure", 256: "Grilled Cheese"}
HOBBIES = ["Cuisine", "Arts & Crafts", "Film & Literature", "Sports", "Games", "Nature",
           "Tinkering", "Fitness", "Science", "Music & Dance"]  # predestined id 0xCC + index
CAREER_ALIASES = {"Medicine": "Medical"}  # match the naming used in the tracker spreadsheets

# Sim Description (SDSC) offsets, little-endian uint16 unless noted
O_ASP = 0x68
O_LEVEL = 0x7E
O_AGE = 0x80
O_FLAGS = 0x94          # bit 0: dead / family-tree-only ancestor
O_ZODIAC = 0x98
O_CAREER = 0xBE         # uint32 career GUID
O_RETIRED_CAREER = 0x15A  # uint32
O_RETIRED_LEVEL = 0x15E
O_HOBBY = 0x1BA         # Free Time and later (version >= 0x33)
# Hobby enthusiasm (Free Time): 10 uint16 on a 0-1000 scale, in HOBBIES order, just before the
# born-to-love hobby. Checked in game (2026-12-01, Desiderata Valley): Victor Aspir Nature 200 = 2 bars,
# Luis Aspir Tinkering 600 = 6 bars, Elizabeth Aspir Arts & Crafts 400 = 4 bars.
O_HOBBY_ENTHUSIASM = 0x1A4
# Lives at college (University, version >= 0x22): 1 for a Young Adult student. The game keeps
# students' age code as Adult (0x13), so this is how a Young Adult is told apart. Checked in game
# (2026-12-01): Rick Contrary sent to Sim State University has 1 here; so do the University template's
# 74 students, and no Sim in a neighborhood without a University.
O_AT_COLLEGE = 0x16A
# College (University): the major's object GUID and the semester (1-8), only for Sims at college.
O_MAJOR, O_SEMESTER = 0x160, 0x168
# Who a Sim is attracted to: two signed scores, men then women. Above 0 means attracted; the game moves
# them as the Sim romances men or women. Maxis's premade couples all read as expected (2026-12-01).
O_PREF_MALE, O_PREF_FEMALE = 0x38, 0x3A
# Family friends sit right after the household's money in the family record; checked in game (Contrary 4).
O_GRADE = 0x7C          # school grade (children and teens)
O_JOB_PERF = 0x8A       # job performance, -100 to 100 (0 = the middle of the game's bar; checked in game)
# Interests (what a Sim likes to talk about): 18 values on a 0-1000 scale, in this order. Checked in game
# against Rick Contrary's Interests panel (2026-12-01): Politics 6, Money 9, Environment 0, Crime 3...
O_INTERESTS = 0x104
INTERESTS = ["Politics", "Money", "Environment", "Crime", "Entertainment", "Culture", "Food", "Health", "Fashion",
             "Sports", "Paranormal", "Travel", "Work", "Weather", "Animals", "School", "Toys", "Sci-Fi"]
O_FATNESS = 0xB0
# Voice Type (person data 0x58, the game's own label): a number drawn at birth or creation. Only its lowest bit is
# used: it picks between an adult's two voices (studio/voices.py; research in studio/research/VOICES.md).
O_VOICE = 0xBC
O_BODY_FLAGS = 0xAE   # person data 0x51: 0x1 fat, 0x2 / 0x4 / 0x8 pregnant (showing, half way, not yet), 0x10 fit
# Person data entry N lives at 0x0C + 2*N (entry 0x20 person type = 0x4C, 0xB2 influence = 0x170).
# 0xEA (entry 0x6F) was the hidden romance skill, but since Seasons the game uses it for a PlantSim's
# sunshine (the game's own "Motive Check - Plantsim Sunshine" routine; CtfG on ModTheSims noted the
# romance skill was reassigned), which is why only PlantSims have anything there. So no romance skill.
# Chess and yoga aren't stored at all: the chessboard uses Logic (entry 0x12) and yoga uses Body.
O_INFLUENCE = 0x170     # University influence (entry 0xB2, used by the game's "Influence Sim" social)
# Apartment Life reputation, -100 to 100: entry 0xE4, the one the game's "Script Holder - Reputation /
# Change Reputation" routine changes. In the saves only Belladonna Cove (Apartment Life's own
# neighborhood) has any, from -50 to 100; the other neighborhoods are all 0 apart from 3 townies.
O_REPUTATION = 0x1D4
# Readings from the game's own scripts and text lists (research r81-r87, 18 Dec 2026). Each is held back by its
# switch here until a sitting has compared it with the game's own panel; with a switch off the reader gives exactly
# what it gave before (tests/test_savereadings.py).
SAVE_READINGS = {"days_off": True, "pension": True, "witch_title": True, "benefits": True, "bff": True,
                 "pet_commands": True, "shop": False, "life_states": True, "pet_habits": True, "pet_traits": True}
# On after the 18 Dec sittings on the Legacy copy: pet_commands (Live link 21 reads the same table, matched with a pet's
# panel); pension (Luis Aspir's career panel "$657", the save 657); bff (Luis Aspir's six pending pairs counted down one
# a Sim hour from 48, then the game showed "Best Friends Forever" for those six and bit 0 of value 9 was set on each);
# days_off (Victor Aspir's 15 hundredths after one shift showed "Vacation Days: 0", whole days rounded down);
# benefits (18 Dec evening: Elizabeth Aspir bought "Slower Need Decay - Social and Comfort" and the save then held
# exactly that one); pet_habits and pet_traits (Porthos Roseland's Simology panel: Genius, Hyper, Friendly, Finicky,
# and three learned behaviours on the good side).
# life_states (20 Dec, Sitting C): with testing cheats, Make Vampire on Cara Cara read Vampire (and dead, after the sun
# got her), and the cheat's Bigfoot ("Ethan Bigfoot") read Bigfoot in her household; the game's Grand Vampires and
# witches read as before. shop stays off until a shop's first rank-up has been compared.
# Paid days off (person data 69, the game's "PTO", a Seasons field), in hundredths of a day: "CT - Use PTO" takes 100
# for a day used, "Sub - Accumulate PTO" adds a little each working day (more with Life of Luxury), and a new job,
# quitting or a Secret Society job set it to 0 (r87). 1300 = 13 days.
O_PTO = 0x96
# Pension (person data 123): Simoleons a day, worked out once on retiring and paid at 2 pm each day to every Sim of
# the playing household who has one (the Inheritance controller's "Sub - Handle Pensions", r87).
O_PENSION = 0x102
# A witch's title (person data 230, "Title - Post Name"): 1 + (1 for a male) + an even step by good or evil, set by
# the witch controller's "Update - Rename" and cleared on leaving witchcraft (r87). The words are the game's own
# text list 0x04D2 "Witch Names", entries 14-27 for titles 1-14, after the Sim's own name.
O_TITLE = 0x1D8
WITCH_TITLES = tuple("the %s %s" % (step, kind) if step else "the " + kind
                     for step in ("Atrociously Evil", "Evil", "Mean", "", "Nice", "Good", "Infallibly Good")
                     for kind in ("Witch", "Warlock"))
# Bought lifetime benefits (Free Time): "LTA_Superpowers - UnlockSuperpower" keeps them in a token in the Sim's own
# inventory; benefit n is bit n mod 16 of saved value n // 16 (r88, exact: the game's token property k is saved value
# k - 1, so r86/r87's "value 1 + n // 16" was one off). The names are the game's own, the "LTA
# Superpowers" controller's text list 0x95, entry n for benefit n (its own routines pass these numbers).
# The token's GUID in real saves is 0x33E355C0, not r86's 0x33E3E1C0 (which no save holds): the game gives it to
# Sims with every value 0 before anything is bought, and Elizabeth Aspir's purchase in the 18 Dec evening sitting set
# its values[1] to 0x1000, benefit 28. Values 3 and 6 also changed to 1 then; they're past the 36 benefits, so unread.
TOKEN_BENEFITS = 0x33E355C0
BENEFITS = ("Hospitality", "Slower Need Decay - Bladder and Energy", "3-Way Calling", "Fast Friends",
            "Massive Attraction", "Slower Need Decay - Hygiene and Energy", "Local Legend", "Smooth Talk",
            "Skilled Negotiator", "Slower Need Decay - Fun and Comfort", "Financial Advice for Cash", "Investing",
            "Slower Need Decay - Social and Fun", "Impart Knowledge", "Eureka!", "Summon Aliens", "Fast Metabolism",
            "Slower Need Decay - Bladder and Energy", "Write Restaurant Guide", "Rowdy Folk Song",
            "Grandma's Comfort Soup", "Slower Need Decay - Fun and Comfort", "Plead With The Social Worker",
            "Super Fertility", "Bottomless Stomach", "Slower Need Decay - Bladder", "Paint Grilled Cheese",
            "Conjure Grilled Cheese", "Slower Need Decay - Social and Comfort", "Slower Need Decay - Bladder and Hygiene",
            "Slower Need Decay - Fun and Hunger", "Slower Need Decay - Energy", "Life of Luxury", "Business Instinct",
            "Friends in High Places", "Plead For Job")
# Neighbour data tables (record 0x3053CF74, one per Sim, instance = the Sim's record number; written by the game's
# cTSDataTables). The table numbers are the game's own gNeighborDataTableID (r81, r84, r85); every one of the 1,517
# records on this PC reads to its last byte with neighbor_tables below.
T_NEIGHBOR_DATA = 0x3053CF74
DATA_TABLES = {1: "Business Rewards", 2: "Tokens", 3: "Learned Behaviors", 4: "Lycanthropy Saved Traits",
               5: "Best Friends Forever List", 6: "ModularSynthSong", 7: "WitchNames"}
# Pets' commands in table 3, by the command token's GUID (r64). A level runs from -1000 to 1000: the game writes 1000
# for a learned command, and a command with no entry counts as 0 (r85).
PET_COMMANDS = {0xD13821E5: "Come Here", 0x51359064: "Play Dead", 0xB1A6F168: "Roll Over", 0xF12C5FAC: "Shake",
                0x31343E41: "Speak", 0x71A6F11E: "Stand Up", 0xB1466F75: "Stay", 0x71AF087E: "Use Toilet"}
# Pets' habits ("Learned Behavior - Unlockable") in the same table, by GUID: (the good habit, the bad one). The names
# are the game's (the object's catalogue text and its text list 0x12D); the good one at +1000, the bad at -1000 (r92;
# the sign is inferred from the premade pets: the Critturs' dogs are Pigpens and hold Clean at -1000). 0x2FE68D19,
# held only by the game-made stray dogs, is no object at all and isn't shown.
PET_HABITS = {0xD180AA08: ("Housebroken", "Yardbroken"), 0xB180AFB0: ("Calm", "Disruptive"),
              0x5180AF7F: ("Stays Off Furniture", "Goes On"), 0x3180AF5E: ("Eat Pet Food", "Eat Sim Food"),
              0xD180AF94: ("Stays Off Beds", "Goes On Beds"), 0x7180AFA3: ("Clean", "Filthy"),
              0x5180AF36: ("Playful", "Hostile"), 0xD180AF27: ("Respectful", "Destructive")}
# A pet's personality traits: person data 199 (0x19A), bit n - 1 for the game's PetTraits entry n (r92, exact; checked
# on the 18 Dec saves: 192 pets, never both of a pair, Porthos Roseland and Danny Crittur as r92 expected). The game
# shows Gifted as "Genius" and spells Independent "Independant"; the panel's names are used, spelt right. Humans hold
# other values there, so it's read for pets only.
O_PET_TRAITS = 0x19A
PET_TRAITS = ("Genius", "Doofus", "Hyper", "Lazy", "Independent", "Friendly", "Aggressive", "Cowardly", "Pigpen",
              "Finicky")


def neighbor_tables(d):
    """{table number: {key: value}} from one neighbour data record. A value is a float, an int, text or a nested
    table. Raises ValueError for anything that doesn't read to the record's last byte."""
    def u32(o):
        if o + 4 > len(d):
            raise ValueError("cut short")
        return struct.unpack_from("<I", d, o)[0]

    def value(o, depth):
        if o >= len(d):
            raise ValueError("cut short")
        tag, o = d[o], o + 1
        if tag == 0:
            u32(o)
            return struct.unpack_from("<f", d, o)[0], o + 4
        if tag == 1:
            u32(o)
            return struct.unpack_from("<i", d, o)[0], o + 4
        if tag in (2, 3):
            return u32(o), o + 4
        if tag == 4:
            n = u32(o)
            if o + 4 + n > len(d):
                raise ValueError("cut short")
            return d[o + 4:o + 4 + n].decode("latin-1"), o + 4 + n
        if tag == 5 and depth < 8:
            return table(o, depth + 1)
        raise ValueError("unknown value kind")

    def table(o, depth):
        n = u32(o)
        if n > len(d) // 2:
            raise ValueError("bad count")
        o += 4
        out = {}
        for _ in range(n):
            k, o = value(o, depth)
            if isinstance(k, dict):
                raise ValueError("a table as a key")
            out[k], o = value(o, depth)
        return out, o

    if u32(0) != 1:
        raise ValueError("not version 1")
    count, o, out = u32(4), 8, {}
    if count > 64:
        raise ValueError("bad count")
    for _ in range(count):
        n = u32(o + 4)
        tid = struct.unpack_from("<i", d, o)[0]
        o += 8 + n
        if o > len(d):
            raise ValueError("cut short")
        out[tid], o = table(o, 0)
    if o != len(d):
        raise ValueError("bytes left over")
    return out


def bought_benefits(values):
    """The lifetime benefits a Sim has bought, by the game's names, from the benefits token's values."""
    return [name for n, name in enumerate(BENEFITS)
            if len(values) > n // 16 and values[n // 16] & (1 << (n % 16))]


def pet_commands(table):
    """{command: level -1000 to 1000} from a pet's Learned Behaviors table, for the commands it has an entry for."""
    out = {}
    for key, level in table.items():
        name = PET_COMMANDS.get(int(key) & 0xFFFFFFFF) if isinstance(key, (int, float)) else None
        if name and isinstance(level, (int, float)):
            out[name] = max(-1000, min(1000, int(level)))
    return out


def pet_habits(table):
    """{good habit: level -1000 (the bad one learned) to 1000 (the good one learned)} from a pet's Learned Behaviors
    table, for the habits it has an entry for."""
    out = {}
    for key, level in table.items():
        pair = PET_HABITS.get(int(key) & 0xFFFFFFFF) if isinstance(key, (int, float)) else None
        if pair and isinstance(level, (int, float)):
            out[pair[0]] = max(-1000, min(1000, int(level)))
    return out
# The personality a Sim was born with (what the game passes on to their children), in the same 0-1000 scale.
# The order (neat, nice, active, outgoing, playful) is the game's; it equals the current personality for most
# Sims (358 of 468 in Riverblossom Hills), as nobody changes it but Create-a-Sim and the Re-Nu-You potion.
GENETIC_PERSONALITY = [("neat", 0x6A), ("nice", 0x6C), ("active", 0x6E), ("outgoing", 0x70), ("playful", 0x72)]
O_SCHOOL = 0xE2         # uint32: the school a child or teen goes to
SCHOOLS = {0xD06788B5: "Public", 0xCC8F4C11: "Private"}
O_SUNSHINE = 0xEA       # a PlantSim's sunshine meter (only Rose and Daisy Greenman have one in the saves)
O_NPC_TYPE = 0x142      # the job of a service Sim (maid, mail carrier...), 0 for everyone else
NPC_ROLES = {1: "Bartender", 2: "Bartender", 3: "Boss", 4: "Burglar", 5: "Driver", 6: "Streaker", 7: "Coach",
             8: "Dorm Cook", 9: "Police Officer", 10: "Grocery Delivery", 11: "Exterminator", 12: "Firefighter",
             13: "Gardener", 14: "Barista", 15: "Grim Reaper", 16: "Repairman", 17: "Headmaster", 18: "Matchmaker",
             19: "Maid", 20: "Mail Carrier", 21: "Nanny", 22: "Paper Delivery", 23: "Pizza Delivery", 24: "Professor",
             25: "Mascot", 26: "Repo Man", 27: "Cheerleader", 28: "Mascot", 29: "Social Bunny", 30: "Social Worker",
             31: "Shop Clerk", 32: "Sim Shrink",   # (the game's own name for it; its object is "Therapist", 7.56)
             33: "Food Delivery", 34: "Restaurant Host", 35: "Waiter",
             36: "Chef", 37: "DJ", 38: "Mrs. CrumpleBottom", 39: "Grand Vampire", 40: "Servo", 41: "Reporter",
             42: "Hairdresser", 43: "Stray", 44: "Leader of the Pack", 45: "Skunk", 46: "Animal Control",
             47: "Pet Trainer", 48: "Masseuse", 49: "Hotel Staff", 50: "Charlatan", 51: "Tour Guide",
             52: "Wise Old Man", 53: "Ninja", 54: "Bigfoot", 55: "Housekeeper", 56: "Food Stand Chef",
             57: "Fire Dancer", 58: "Witch Doctor", 59: "Ghost Pirate", 60: "Food Judge", 61: "Genie", 62: "DJ",
             63: "Matchmaker", 64: "Witch", 65: "Breakdancer", 66: "Spectral Cat", 67: "Human Statue",
             68: "Landlord", 69: "Butler", 70: "Hot Dog Chef", 71: "Witch", 72: "Witch"}
# The game's fixed groups of Sims, by family number (checked on Desiderata Valley and Belladonna Cove:
# the sizes match, and the game's own "Goopy" family sits at 0x7FF5).
FAMILY_GROUPS = {0x7FFF: "Service Sim", 0x7FFE: "Townie", 0x7FFD: "Up for adoption", 0x7FFC: "Downtownie",
                 0x7FFA: "Stray pet", 0x7FF9: "Pet up for adoption", 0x7FF8: "Pet for sale", 0x7FF7: "Pet for sale",
                 0x7FF6: "Garden Club", 0x7FF4: "Tourist", 0x7FF3: "Local (Far East)", 0x7FF2: "Local (mountains)",
                 0x7FF1: "Local (island)", 0x7FE4: "Hobby Maven", 0x7FE3: "Gearhead", 0x7FE2: "Bohemian",
                 0x7FE1: "Jock", 0x7FE0: "Techie", 0x7FDF: "Socialite",
                 **{i: "Tourist" for i in range(0x7FE5, 0x7FF1)}}


def grade_name(v):
    """School grade letter. Checked in game (2026-12-01, Desiderata Valley): Rick Contrary 9 shows B,
    Daniel Bell 12 shows A; new children start at 6 (C). Three steps per letter."""
    if v >= 13:
        return "A+"
    return "FFFDDDCCCBBBA"[v] if 0 <= v <= 12 else ""


def _s16(d, o):
    return struct.unpack_from("<h", d, o)[0]


def attracted_to(men, women):
    """"Men", "Women", "Men and women", or "" while the game hasn't settled it (children, new Sims)."""
    return {(True, False): "Men", (False, True): "Women", (True, True): "Men and women"}.get((men > 0, women > 0), "")


def _safe_extra_fields(d, ver, career_guid, fam):
    try:
        return _extra_fields(d, ver, career_guid, fam)
    except struct.error:   # a short or damaged record: leave these details out
        return {}


def _extra_fields(d, ver, career_guid, fam):
    """Details added in 6.7: attraction, school grade, job performance, interests, college, group."""
    stage = life_stage(d, ver)
    out = {"interests": [round(min(_u16(d, O_INTERESTS + 2 * i), 1000) / 100, 1) for i in range(len(INTERESTS))]}
    if len(d) >= O_NO_GENES + 2 and _u16(d, O_NO_GENES):
        # Person data 0xA5: the newborn code makes a baby with one parent like this from the OTHER parent alone
        # (both genetic slots, opposite sex). In the saves only the Unsavory Charlatans have it set.
        out["no_genes"] = 1
    if stage in ("Teen", "Young Adult", "Adult", "Elder"):
        out["attracted_to"] = attracted_to(_s16(d, O_PREF_MALE), _s16(d, O_PREF_FEMALE))
    if stage in ("Child", "Teen"):
        out["grade"] = grade_name(_u16(d, O_GRADE))
        school = SCHOOLS.get(_u32(d, O_SCHOOL)) if len(d) >= O_SCHOOL + 4 else None
        if school:
            out["school"] = school
    if len(d) >= GENETIC_PERSONALITY[-1][1] + 2:
        born = {k: _u16(d, o) // 100 for k, o in GENETIC_PERSONALITY}
        if any(born.values()) and all(v <= 10 for v in born.values()):
            out["born_personality"] = born
    if _u16(d, O_LIFE) & 0x100 and len(d) >= O_SUNSHINE + 2:
        out["sunshine"] = min(_u16(d, O_SUNSHINE), 100)
    if career_guid and stage in ("Teen", "Young Adult", "Adult", "Elder"):
        out["performance"] = max(-100, min(100, _s16(d, O_JOB_PERF)))
        if SAVE_READINGS["days_off"] and ver >= 0x2C and 0 < _s16(d, O_PTO) <= 36500:
            out["days_off"] = _s16(d, O_PTO)   # hundredths of a day
    elif (SAVE_READINGS["pension"] and stage == "Elder" and _u32(d, O_RETIRED_CAREER)
          and 0 < _s16(d, O_PENSION) <= 30000):
        out["pension"] = _s16(d, O_PENSION)
    end = GUID_OFFSET.get(ver)
    if (SAVE_READINGS["witch_title"] and ver >= 0x36 and _u16(d, O_LIFE) & 0x400 and len(d) >= O_TITLE + 2
            and (end is None or end >= O_TITLE + 2) and 1 <= _u16(d, O_TITLE) <= len(WITCH_TITLES)):
        out["witch_title"] = WITCH_TITLES[_u16(d, O_TITLE) - 1]
    if SAVE_READINGS["life_states"] and _u16(d, O_LIFE) & PET_RAN_AWAY and species(d, ver):
        out["ran_away"] = 1
    if (SAVE_READINGS["pet_traits"] and species(d, ver) and len(d) >= O_PET_TRAITS + 2
            and (end is None or end >= O_PET_TRAITS + 2)):
        traits = [t for i, t in enumerate(PET_TRAITS) if _u16(d, O_PET_TRAITS) & (1 << i)]
        if traits:
            out["pet_traits"] = traits
    if stage == "Young Adult":
        major = MAJORS.get("%08x" % _u32(d, O_MAJOR), "")
        sem = _u16(d, O_SEMESTER)
        out["college"] = {"major": major, "semester": sem if 1 <= sem <= 8 else 0}
        out["major"] = major
    if fam:
        if fam["household"]:
            out["family_friends"] = fam["friends"]
        group = FAMILY_GROUPS.get(fam["id"], "")
        if group:
            out["group"] = group
    role = NPC_ROLES.get(_u16(d, O_NPC_TYPE))
    if role:
        out["group"] = role
    # Fitness, the game's body-shape meter on the Personality panel: 100 = as fit as can be. The save keeps
    # the opposite (fatness, 0-1000). Checked in game (Belladonna Cove, 2026-12-02): Isabel Baldwin
    # (stored 100) shows the meter about nine-tenths full, Benjamin (200) about eight-tenths, Sofia (400) six.
    if not species(d, ver):
        out["voice"] = _u16(d, O_VOICE)
        out["fitness"] = round(100 - min(_u16(d, O_FATNESS), 1000) / 10)
        # Body Flags (STUDIO_DATA.md section 21), for the 3D views: drawn fat, pregnant or fit as the game draws them.
        # Checked on the scratch saves: the 59 Sims with 0x10 read fitness 70-100; of the 41 with 0x1, 26 read 0-30, and
        # 15 premade Veronaville Sims with no character file read 100 (their fatness was never set).
        if _u16(d, O_BODY_FLAGS) & 0x1F:
            out["body"] = _u16(d, O_BODY_FLAGS) & 0x1F
        # (owner's choice, 12 Dec 2026) the aspiration meter at the save, for children and older, as Live shows it
        if (stage not in ("", "Baby", "Toddler") and len(d) >= O_ASP_METER + 2 and ASPIRATIONS.get(_u16(d, O_ASP))
                and -100 <= _s16(d, O_ASP_METER) <= 100):   # (a short record keeps its other fields: Part 9 review)
            out["asp_save"] = _s16(d, O_ASP_METER)
        if _u16(d, O_LIFE) & PERM_PLATINUM:
            out["perm_platinum"] = 1
        days = sim_days(d, ver)
        if days is not None:
            out["sim_days"] = days
    if ver >= 0x22 and stage in ("Young Adult", "Adult", "Elder") and _u16(d, O_INFLUENCE):
        out["influence"] = _u16(d, O_INFLUENCE)
    if ver >= 0x33 and not species(d, ver) and len(d) >= O_BENEFITS_SPENT + 2:
        joy = lifetime_happiness(_s16(d, O_LIFETIME_HAPPINESS))
        if joy:
            out["happiness"] = joy
            out["benefit_points"] = max(0, _s16(d, O_BENEFIT_POINTS))
            nxt = next_benefit(joy, out["benefit_points"])
            if nxt:
                out["benefit_next"] = list(nxt)
            if _s16(d, O_BENEFITS_SPENT) > 0:
                out["benefits_spent"] = _s16(d, O_BENEFITS_SPENT)
    end = GUID_OFFSET.get(ver)
    if ver >= 0x36 and len(d) >= O_REPUTATION + 2 and (end is None or end >= O_REPUTATION + 2) and _s16(d, O_REPUTATION):
        out["reputation"] = max(-100, min(100, _s16(d, O_REPUTATION)))
    return out


def life_stage(d, ver):
    age = AGES.get(_u16(d, O_AGE), "")
    if age == "Adult" and ver >= 0x22 and _u16(d, O_AT_COLLEGE) == 1:
        return "Young Adult"
    return age
# The age countdown: days left in the current life stage (person data 91, signed). The game takes 1 off at 6 pm each
# Sim day while the household is played, and a Sim grows up (an elder dies) once it drops below 0 and they're awake,
# so a Sim with N left changes after N + 1 more of those 6 pm ticks. 0 is a real value: the last day, when a birthday
# cake works. It can go below 0 (-1 while the Sim sleeps through it; -500 after the "Age NPCs" option). Each new stage
# starts it at the stage's length. Until December 2026 (Part 6 of the 3D plan) the tracker read 0x144 here, which is the
# stage's full length (person data 156), so its "days left" never went down; checked on the scratch saves (10 Dec
# 2026): 0x144 held only stage lengths in 82 saves of the owner's game, while 0xC2 reads 1 for Olive Specter and 0
# for Johnny Smith, the premade Sims every player sees near the end of their stage. Research note rules_g1_g4_g5.md.
# Checked in the game (Legacy, 11 Dec 2026): one Sim day took 0xC2 from 28/26/2 to 27/25/1 (adult, elder, baby) with
# 0x144 unchanged; after the third 6 pm the sleeping baby read -1, grew up on waking to a toddler at 3 of 3, then 2.
O_AGE_DAYS_LEFT = 0xC2
# The current stage's full length in days (person data 156, the age bar's size): baby 2, toddler 3, child 7, teen
# 14, adult 28, elder 10-19 plus an aspiration bonus taken when they became an elder. An elixir that pushes the
# countdown past it raises it to match.
O_AGE_BAR = 0x144
AGE_BAR_STAGES = ("Baby", "Toddler", "Child", "Teen", "Adult", "Elder")


def age_countdown(d, ver):
    """(days left, the stage's length) for a Sim who ages by days, else (None, None). Days left is signed: 0 is the
    last day, and below 0 means due (young adults at college age by semesters, not days)."""
    if life_stage(d, ver) not in AGE_BAR_STAGES:
        return None, None
    return _s16(d, O_AGE_DAYS_LEFT), (_u16(d, O_AGE_BAR) or None)
# Days in earlier life stages (person data 92). The game's "Sub - Set Days in Previous Ages" (Controller - Age, BHAV
# 0x1036, read from the Legacy objects.package on 12 Dec 2026) sets it to the sum of the earlier stages' bar lengths
# from its own tuning (baby 2, toddler 3, child 7, teen 14, adult 28), so a toddler holds 2, a child 5, a teen 12, an
# adult 26 and an elder 54; nothing adds the extra day each stage really lasts. In the Legacy save copies (12 Dec
# 2026) 1,874 of the 2,364 Sims who age by days hold exactly that; the rest hold 0 (many of EA's premade Sims, such
# as Pleasantview's and Veronaville's), numbers such as -100 or -180 (Strangetown's premade Sims) or a countdown out
# of range, and are left out.
O_DAYS_BEFORE = 0xC4
DAYS_BEFORE = {"Baby": 0, "Toddler": 2, "Child": 5, "Teen": 12, "Adult": 26, "Elder": 54}
BAR_LEAST = {"Baby": 2, "Toddler": 3, "Child": 7, "Teen": 14, "Adult": 28, "Elder": 10}   # the game's shortest bars


def sim_days(d, ver):
    """A Sim's whole age in Sim days as the game says it ("Is 54 days old" on the age bar), or None when the save's
    numbers can't be trusted: the earlier stages' bars and the days so far in this one (bar - days left). (323) The
    game doesn't count the extra day each stage really lasts, so it isn't added here either. Pets, young adults (they
    age by semesters) and any Sim whose numbers are out of range give None."""
    stage = life_stage(d, ver)
    if stage not in DAYS_BEFORE or species(d, ver) or len(d) < O_AGE_BAR + 2:
        return None
    left, bar = age_countdown(d, ver)
    if _s16(d, O_DAYS_BEFORE) != DAYS_BEFORE[stage] or not bar or bar < BAR_LEAST[stage] or not -1 <= left <= bar:
        return None
    return DAYS_BEFORE[stage] + bar - left
# The aspiration meter as of the save (person data 160, -100 to 100; the Live link reads the same slot while playing).
# Its levels are the game's "Aspiration - Get Level" (research note G2); the page names them with Live's own words.
O_ASP_METER = 0x14C
# Permanent platinum (person data 84, value 0x2): "CT - Handle Feedback - Lifetime Want" (BHAV 0x11A7, group
# 0x7F739728) sets flag 2 of person data 84 when the lifetime want comes true, and the hourly decay sets the meter to
# 100 while it's on. The flag's number comes from the game's constant 0x119[35] = 2 (read 12 Dec 2026), and the
# game's flag set is 1-based (Code.c: value | 1 << (flag - 1)), so it is 0x2, not 0x4: 0x4 and 0x8 are a vampire's.
# No Sim in the Legacy save copies has it yet (12 Dec 2026), so it waits for an in-game check.
PERM_PLATINUM = 0x2
# Lifetime happiness (Free Time and later): person data 216, the game's Lifetime Aspiration Meter, 0 to 30,000. Each
# Sim hour the played household's Sims gain or lose points by how full their aspiration meter is, and some life events
# pay once (the Lua script LongTermAspiration, read from the Legacy Collection's ObjectScripts.package: research G2).
# Passing 2,000, 4,000, 6,000, 9,000 and every 3,000 after it up to 30,000 raises their Aspiration Benefit Points
# (person data 217, kept at the most they've reached, never lowered) to 2, 3, 4 ... 9, 11, 13 and 16; person data 218
# is how many they've spent on Lifetime Aspiration Benefits. Checked on every save copy of both games (11 Dec 2026,
# 3,822 Sims): every value is 0-30,000 and no Sim holds fewer benefit points than their happiness gives. 903 of the
# 1,031 Legacy Sims with any hold exactly one of the script's own starting values for their age (gLTADefaultValues,
# by how full their aspiration meter was); the rest have been played (Benjamin Baldwin 10,540: 5 points).
O_LIFETIME_HAPPINESS, O_BENEFIT_POINTS, O_BENEFITS_SPENT = 0x1BC, 0x1BE, 0x1C0
HAPPINESS_MAX = 30000
BENEFIT_LEVELS = ((0, 0), (2000, 2), (4000, 3), (6000, 4), (9000, 5), (12000, 6), (15000, 7), (18000, 8),
                  (21000, 9), (24000, 11), (27000, 13), (30000, 16))


def lifetime_happiness(raw):
    """The stored value -> what the game uses: below -10,000 means full (the script's own rule), and it's kept 0-30,000."""
    if raw < -10000:
        return HAPPINESS_MAX
    return max(0, min(HAPPINESS_MAX, raw))


def next_benefit(happiness, have=0):
    """(happiness needed, the Aspiration Benefit Points they'll have then) for the next step that brings new points,
    or None once all 16 are theirs. Points once reached are kept, so a Sim whose happiness fell gains nothing until
    they pass the step beyond the most they've had."""
    for at, points in BENEFIT_LEVELS:
        if points > have and happiness < at:
            return at, points
    return None


# Aspiration reward points (spent in the Aspiration Rewards catalog), stored divided by 10.
# Checked in game: Isabel Baldwin 32,500 (stored 3,250) and Benjamin Baldwin 8,500 (850).
O_ASP_POINTS = 0x14E
# Turn-ons and turn-off (Nightlife), bit flags: 0x178 + 0x17A = turn-ons, 0x17C + 0x17E = turn-off.
# Checked in game on 10 test Sims with every one of these picked in Create-a-Sim (2026-11-30).
# Bits 0-13 follow the game's own list; from Blonde Hair on, each is 2 places further on.
# Bits 14-15 and the newer supernatural ones (31+) weren't checked, so they're left out.
O_TURN_ON, O_TURN_OFF = 0x178, 0x17C
# Species, right after the turn-offs (same Nightlife-and-later block). Checked on save copies
# (2026-12-01): all 60 pets for sale, up for adoption or stray hold 1-3 and other Sims 0; a pet's own
# character file confirms 2 = small dog ("smalldogtemplate") and 3 = cat (an Ocicat), so 1 = large dog.
O_SPECIES = 0x180
# Life states: flags at 0xB4 (SimPE's "PersonData Flags 1"; the game's own label list still calls the
# slot an unused life score). Checked on save copies (2026-12-01): 0x400 on exactly the 20 Sims with the
# game's witch token, 0x100 on Rose and Daisy Greenman, whose faces use the PlantSim skin. Vampire 0xC,
# zombie 0x1 and werewolf 0x20 are from the same ModTheSims SimPE guide (modthesims.info/t/230731) that
# gave the PlantSim value; no such Sim was in the saves, and no other Sim had those bits.
O_LIFE = 0xB4
LIFE_FLAGS = ((0x400, "Witch"), (0x100, "PlantSim"), (0x20, "Werewolf"), (0x0C, "Vampire"), (0x01, "Zombie"))
# (r86, 18 Dec 2026) The game's own names for these bits ("PersonData Flags 1" in its Lua): 0x4 is "Vampire" and 0x8
# only "Vampire Smoke On", so a vampire with the smoke off has 0x4 alone; 0x200 is "Is Bigfoot"; 0x80 "Pet - Is
# Runaway" (read as ran_away). Used once SAVE_READINGS["life_states"] is on.
LIFE_FLAGS_GAME = ((0x400, "Witch"), (0x200, "Bigfoot"), (0x100, "PlantSim"), (0x20, "Werewolf"), (0x04, "Vampire"),
                   (0x01, "Zombie"))
PET_RAN_AWAY = 0x80


def life_states(d):
    """The Sim's life states (a Sim can have more than one, e.g. a zombie werewolf). Each needs all its bits, so 0x4
    on its own isn't half a vampire. The 4 vampires in the save copies (Downtown's counts and contessas) all have 0xC
    (Part 6, item 10). The game's "permanent platinum" is 0x2 (PERM_PLATINUM: its flag 2 counts from 1)."""
    v = _u16(d, O_LIFE)
    return [name for bit, name in (LIFE_FLAGS_GAME if SAVE_READINGS["life_states"] else LIFE_FLAGS) if v & bit == bit]
SPECIES = {1: "Large dog", 2: "Small dog", 3: "Cat"}
PET_GROUPS = {"Stray pet", "Pet up for adoption", "Pet for sale"}


def species(d, ver):
    """"" for a Sim, else "Large dog" / "Small dog" / "Cat"."""
    end = GUID_OFFSET.get(ver)
    if ver < 0x29 or len(d) < O_SPECIES + 2 or (end is not None and end < O_SPECIES + 2):
        return ""
    return SPECIES.get(_u16(d, O_SPECIES), "")
TURN_BITS = {0: "Cologne", 1: "Stink", 2: "Fatness", 3: "Fitness", 4: "Formal Wear", 5: "Swim Wear",
             6: "Underwear", 7: "Vampirism", 8: "Facial Hair", 9: "Glasses", 10: "Makeup", 11: "Full Face Makeup",
             12: "Hats", 13: "Jewelry", 16: "Blonde Hair", 17: "Red Hair", 18: "Brown Hair", 19: "Black Hair",
             20: "Custom Hair", 21: "Grey Hair", 22: "Hard Worker", 23: "Unemployed", 24: "Logical",
             25: "Charismatic", 26: "Great Cook", 27: "Mechanical", 28: "Creative", 29: "Athletic",
             30: "Good at Cleaning"}
# Genes (the game's "Sim DNA" record, one per Sim in the neighborhood file): key N is the gene that
# shows, key 0x10000000 + N the hidden one. Hair and skin codes were checked by making test Sims with
# each colour; eye colours were matched to the eye texture the game draws for each Sim (about 1,100
# Sims in three neighborhoods, 2026-12-01: e43f3360 = light blue, 2d6839c5 = dark blue).
T_SDNA = 0xEBFEE33F
# Talent badges (Open for Business, Seasons, FreeTime): a token per badge in the Sim's inventory whose
# first value is progress on a 0-1000 scale; badges sit at 333 (bronze), 666 (silver) and 1000 (gold).
# Bronze checked in game (Gabe O'Mackey's fishing badge, 2026-11-30).
# Hidden skills (2026-12-02). None of these show in the game's own panels, so they can't be compared
# with the game; each is read from where the game's own objects keep it:
# - Dance skill: "Token - Dance Skill", first value 0-10 (the Music & Dance Hobby Mavens all hold 10).
# - Tai Chi (Bon Voyage), breakdancing (Apartment Life), fire dance (Bon Voyage): their own tokens.
# - "Token - Misc Skill": pairs of (skill number, value), read and raised by the game's global
#   "Misc Skill - Get/Inc" routines. The callers name the skills: the easel's painting price (0),
#   meditating (1), homework (2), the pool table (3), selling a novel (4), alien abductions (5) and
#   grilled cheese eaten (6, Free Time's Grilled Cheese aspiration), numbered in the order of the
#   constants they pass (0x5382-0x5388). Only Natasha Una, a premade
#   painter, holds one in these saves (skill 0 = 15), which fits painting being 0.
# - Witches: "Token - Witch Token", first value from -1000 (evil) to 1000 (good); the 20 NPC witches in
#   the saves split 10 and 10, matching the game's good and evil witches.
HIDDEN_TOKENS = {0x0DA265F4: "dance", 0x7332278C: "tai_chi", 0x54E2ABA5: "breakdance", 0x334600E0: "fire_dance"}
TOKEN_MISC_SKILL, TOKEN_WITCH = 0x4D8B0CC3, 0x74ACBAF4
MISC_SKILLS = {0: "painting", 1: "meditation", 2: "study", 3: "pool", 4: "writing", 5: "abductions", 6: "grilled_cheese"}
# Things a Sim has learned, from their memories (the game's Memories panel shows the same ones).
LEARNED_MEMORIES = {"Grow Up - Be Taught to Walk": "Walking", "Knowledge - Be Taught to Talk": "Talking",
                    "Grow Up - Potty Trained": "Potty trained", "Knowledge - Be Taught to Study": "How to study",
                    "EP6 - Learned to Teleport": "Teleporting", "EP6 - Learned Hula Dance": "Hula",
                    "EP6 - Learned Slap Dance": "Slap dance", "EP6 - Mastered Fire Dance": "Fire dance",
                    "EP6 - Learned Local Greeting": "A local greeting", "EP6 - Learned New Massage": "A new massage",
                    "EP8 - NPCs - Learn to Breakdance": "Breakdancing", "Knowledge - Learn Parenting": "Parenting",
                    "EP8 - Study Topics - Learn Anger Management": "Anger management",
                    "EP8 - Study Topics - Learn Couples Counseling": "Couples counselling",
                    "EP8 - Study Topics - Learn Fire Prevention": "Fire prevention",
                    "EP8 - Study Topics - Learn Lifelong Happiness": "Lifelong happiness",
                    "EP8 - Study Topics - Learn Physiology": "Physiology",
                    "EP7 - Hobby - Film and Literature - Wrote First Novel": "Wrote a novel"}


def hidden_from_tokens(tokens, names):
    """({hidden skill: value}, [learned], witch alignment or None) from a Sim's tokens."""
    hidden, learned, align = {}, [], None
    for tg, vals in tokens:
        if tg in HIDDEN_TOKENS:
            hidden[HIDDEN_TOKENS[tg]] = vals[0] if vals else 0
        elif tg == TOKEN_MISC_SKILL:
            for i in range(0, len(vals) - 1, 2):
                if vals[i] in MISC_SKILLS and vals[i + 1]:
                    hidden[MISC_SKILLS[vals[i]]] = vals[i + 1]
        elif tg == TOKEN_WITCH and vals:
            align = max(-1000, min(1000, vals[0] - 65536 if vals[0] > 32767 else vals[0]))
        else:
            n = names.get(tg, "")
            label = LEARNED_MEMORIES.get(n[9:]) if n.startswith("Memory - ") else None
            if label and label not in learned:
                learned.append(label)
    if "dance" in hidden:
        hidden["dance"] = max(0, min(10, hidden["dance"]))
    order = list(LEARNED_MEMORIES.values())
    learned.sort(key=order.index)    # walking, talking, potty... in the order a Sim learns them
    return hidden, learned, align


BADGE_TOKENS = {0x505FDC28: "Cash Register", 0x705FDC8F: "Cosmetology", 0x12297157: "Fishing",
                0x905FDBB5: "Flower Arranging", 0x1215A8C1: "Gardening", 0xF3D9B8DA: "Pottery",
                0x505FDBC6: "Robotics", 0xB05FDC1B: "Sales", 0x305FDC9F: "Security", 0xD3DB2A27: "Sewing",
                0x105FDC52: "Restocking", 0xD05FDB91: "Toy Making"}


def badge_level(value):
    return "Gold" if value >= 990 else "Silver" if value >= 660 else "Bronze" if value >= 330 else None
HAIR_GENES = {"00000001": "Black", "00000002": "Brown", "00000003": "Blond", "00000004": "Red"}
EYE_GENES = {"32dee745": "Dark Brown", "e43f3360": "Light Blue", "2d6839c5": "Dark Blue", "0758508c": "Grey",
             "51c4a750": "Green", "12d4f3e1": "Alien"}
# Skin tone names are the game's own (its "skintone" catalog records, Catalog\Skins\Skins.package).
SKIN_GENES = {"00000001": "Light", "00000002": "Medium", "00000003": "Medium-Dark", "00000004": "Dark"}
GUID_OFFSET = {0x20: 0x162, 0x2C: 0x19E, 0x33: 0x1D6, 0x36: 0x1DC}
# For record versions the tracker hasn't seen, the character ID is looked for only up to here: well past the known
# offsets above, and it keeps a damaged record size from making the search read megabytes (found by fuzzing).
GUID_SEARCH_END = 0x800
O_NO_GENES = 0x156   # person data index 0xA5 (offset 0x0C + 2 x index): "passes on no genes"

# Skills and personality, stored as 0-1000 (the game shows 0-10). Skill offsets were
# matched against the game's own career requirements (career townies are created
# with exactly the skills their level needs). Personality order was matched against
# zodiac signs, which the game picks from personality (420 of 808 Sims exact).
SKILLS = [("cooking", 0x20), ("mechanical", 0x24), ("charisma", 0x22), ("body", 0x2E),
          ("logic", 0x30), ("creativity", 0x2A), ("cleaning", 0x1E)]
PERSONALITY = [("neat", 0x1A), ("outgoing", 0x18), ("active", 0x12), ("playful", 0x16), ("nice", 0x10)]

# Relationship flag bits (SREL value[1])
R_CRUSH, R_LOVE, R_ENGAGED, R_MARRIED, R_FRIEND, R_BEST, R_STEADY, R_ENEMY = (1 << i for i in range(8))


def hobby_levels(d, ver):
    """{hobby: enthusiasm 0-10} for the hobbies a Sim has any enthusiasm for (Free Time and later)."""
    if ver < 0x33 or len(d) < O_HOBBY_ENTHUSIASM + 20:
        return {}
    out = {}
    for i, name in enumerate(HOBBIES):
        v = _u16(d, O_HOBBY_ENTHUSIASM + 2 * i)
        if 0 < v <= 1000:
            out[name] = round(v / 100, 1)
    return out


# Relationship record value 8 (Nightlife and later): the game's attraction / chemistry figure for that
# direction, 0 until the game has worked it out. Checked in game (2026-12-01): pairs with a figure show
# bolts in the Relationships panel (Victor -> Elizabeth Aspir 25: one bolt; Opal <-> Edward Contrary 42:
# one bolt; Luis -> Elizabeth Aspir -29: crossed-out bolt); pairs without one show none.
SREL_CHEMISTRY = 8


def chemistry_value(vals):
    return vals[SREL_CHEMISTRY] if len(vals) > SREL_CHEMISTRY and -200 < vals[SREL_CHEMISTRY] < 200 else 0


# Areas attached to a neighborhood each have their own file next to the main one, listing their own
# lots: N001_University001, N001_Downtown..., N001_Vacation001, and N001_Suburb001... (shopping districts
# and hidden areas such as Free Time's secret society). Households living there are still saved in the
# main file, with lot numbers shared across all areas (checked in game, 2026-12-01: a dorm at Sim State
# University was lot 63, listed in F001_University001.package, saved as F001_Lot63.package).
T_LOT_INFO = 0x0BF999E7
AREA_KINDS = (("University", "university"), ("Downtown", "downtown"), ("Vacation", "vacation"), ("Suburb", "suburb"))
# "Suburb" files are shopping districts (Open for Business), plus areas packs attach by themselves:
# Free Time's secret society ("Hobbies"), Apartment Life's magic realm ("Magic"), and background pools
# without lots ("Pets", "Weather", "Exotic Destinations"; checked on Desiderata Valley, 2026-12-01).
SUBURB_NAMED = {"hobbies": "secret", "magic": "magic"}


LOT_TYPES = {0: "House", 1: "Community lot", 2: "Dorm", 3: "Greek house", 4: "Secret society", 5: "Hotel",
             6: "Secret vacation lot", 7: "Hobby lot", 8: "Apartment building", 9: "Apartment",
             10: "Magic realm lot"}   # 0, 1, 7, 8, 9, 10 checked on save copies


def _lot(d):
    """One lot record (type 0x0BF999E7): name and description (length-prefixed text from offset 19),
    and its type at offset 12 (0 house, 1 community, 8 apartment building, 9 apartment)."""
    t = d[12] if len(d) > 12 else 0
    n = _u32(d, 19)
    name = d[23:23 + n].decode("utf-8", "replace") if 0 < n < 200 else ""
    m = _u32(d, 23 + n)
    desc = d[27 + n:27 + n + m].decode("utf-8", "replace").strip() if 0 < m < 2000 else ""
    if desc.lower().startswith("does this string"):   # EA's placeholder on apartment units
        desc = ""
    return {"type": t, "kind": LOT_TYPES.get(t, "Lot"), "name": name.strip(), "desc": desc}


def lot_records(p, areas=None):
    """[{id, name, kind, type, desc, area}] for every lot in a neighbourhood package (+ attached areas)."""
    out = []
    for e in p.of_type(T_LOT_INFO):
        try:
            out.append({"id": e[2], **_lot(p.data(e)), "area": ""})
        except Exception:  # noqa: BLE001
            continue
    for area, lots in (areas or {}).items():
        out += [{"id": i, **info, "area": area} for i, info in lots.items()]
    return out


def attached_lot_names(hood_dir, prefix):
    """{area kind: {lot id: lot}} for University, Downtown, shopping districts... next to a neighbourhood."""
    out = {}
    for a in attached_areas(hood_dir, prefix):
        out.setdefault(a["kind"], {}).update(a.get("lot_info") or {})
    return out


_AREA_CACHE = {}   # area file path -> ((mtime_ns, size), lots, title, lot info)
_AREA_LOCK = threading.Lock()
AREA_CACHE_MAX = 400   # area files kept (a few per neighbourhood); past this the oldest go first (audit D10)


def _area_info(path):
    """(lot ids, name) of an area file, read again only when the game has changed the file.
    The neighbourhood list asks every few seconds, so this must not re-read the files each time."""
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    with _AREA_LOCK:
        hit = _AREA_CACHE.get(path)
    if hit and hit[0] == key:
        return hit[1], hit[2], hit[3]
    p = Package(path)   # not open_cached: that small cache is kept for the main neighborhood file
    info = {r["id"]: {k: v for k, v in r.items() if k not in ("id", "area")} for r in lot_records(p)}
    lots = set(info)
    title = neighborhood_name(p) or ""
    with _AREA_LOCK:
        _AREA_CACHE.pop(path, None)
        _AREA_CACHE[path] = (key, lots, title, info)   # newest last, so the oldest is first to go
        while len(_AREA_CACHE) > AREA_CACHE_MAX:
            del _AREA_CACHE[next(iter(_AREA_CACHE))]
    return lots, title, info


def attached_areas(hood_dir, prefix):
    """[{kind, name, lots}] for each area attached to a neighbourhood (background pools left out)."""
    out = []
    try:
        names = sorted(os.listdir(hood_dir))
    except OSError:
        return out
    for name in names:
        m = re.fullmatch(re.escape(prefix) + r"_([A-Za-z]+?)(\d*)\.package", name, re.I)
        if not m:
            continue
        kind = next((k for word, k in AREA_KINDS if m.group(1).lower() == word.lower()), None)
        if not kind:
            continue
        try:
            lots, title, info = _area_info(os.path.join(hood_dir, name))
        except Exception:  # noqa: BLE001 - an unreadable area file never breaks the neighborhood
            continue
        if kind == "suburb":
            if not lots:
                continue   # a background pool of Sims, not a place you can visit
            kind = SUBURB_NAMED.get(title.strip().lower(), "shopping")
        out.append({"kind": kind, "name": title, "lots": sorted(lots), "lot_info": info, "file": name})
    return out


def lot_areas(hood_dir, prefix):
    """{lot id: area kind} for lots in the areas attached to a neighbourhood."""
    out = {}
    for a in attached_areas(hood_dir, prefix):
        for lot in a["lots"]:
            out.setdefault(lot, a["kind"])
    return out


def read_strings(d):
    """Parse a STR#/CTSS resource -> [(language_id, text)]."""
    fmt, cnt = struct.unpack_from("<HH", d, 64)
    p = 68
    out = []
    for _ in range(cnt):
        if fmt == 0xFFFD:
            lang = d[p]
            p += 1
            a = d.index(b"\0", p)
            v = d[p:a]
            p = a + 1
            p = d.index(b"\0", p) + 1  # skip description
        else:
            lang = 1
            a = d.index(b"\0", p)
            v = d[p:a]
            p = a + 1
        out.append((lang, _text(v)))
    return out


def _text(b):
    """Text from a save: UTF-8, or Windows-1252 where EA's premade stories use single-byte quotes and dashes
    (Riverblossom Hills' story has 0x92 for an apostrophe), so they don't show as � boxes."""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def english(entries):
    """The US English texts; a game in another language may only have its own, so fall back to those."""
    out = [v for lang, v in entries if lang == 1]
    if any(out) or not entries:
        return out
    first = entries[0][0]
    return [v for lang, v in entries if lang == first]


def _u16(d, o):
    return struct.unpack_from("<H", d, o)[0] if o + 2 <= len(d) else 0


def _u32(d, o):
    return struct.unpack_from("<I", d, o)[0] if o + 4 <= len(d) else 0


def _s32(d, o):
    return struct.unpack_from("<i", d, o)[0]


def load_table(name):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _careers():
    """careers.json, and which version of it (newer ones also hold work hours and pay)."""
    t = load_table("careers.json")
    v = t.pop("_version", 1)
    return t, v if isinstance(v, int) else 1


CAREERS, TABLES_VERSION = _careers()
TABLES_SKIPPED = CAREERS.pop("_skipped", [])   # game files that couldn't be read when the tables were made
MAJORS = CAREERS.pop("_majors", {})
TOKEN_NAMES = {int(k, 16): v for k, v in CAREERS.pop("_tokens", {}).items()}
WANTS = load_table("wants.json")


def reload_tables():
    """Pick up careers.json / wants.json after they've been (re)built."""
    global CAREERS, WANTS, TABLES_VERSION
    global MAJORS, TOKEN_NAMES, TABLES_SKIPPED
    (CAREERS, TABLES_VERSION), WANTS = _careers(), load_table("wants.json")
    TABLES_SKIPPED = CAREERS.pop("_skipped", [])
    MAJORS = CAREERS.pop("_majors", {})
    TOKEN_NAMES = {int(k, 16): v for k, v in CAREERS.pop("_tokens", {}).items()}


def neighborhood_name(package_path):
    try:
        p = package_path if isinstance(package_path, Package) else Package(package_path)
        for e in p.of_type(T_CTSS):
            s = english(read_strings(p.data(e)))
            if s and s[0]:
                return s[0]
    except Exception:
        pass
    return None


T_IMG = 0x856DDBAC  # JPEG images inside a character file
# A character file keeps one portrait per life stage; the image instance is the
# game's life-stage flag (black masks sit at flag x 0x100). Checked against the
# current age of ~1,300 Sims across six neighborhoods.
PORTRAIT_STAGES = {0x20: "Baby", 0x01: "Toddler", 0x02: "Child", 0x04: "Teen",
                   0x40: "Young Adult", 0x08: "Adult", 0x10: "Elder"}
STAGE_ORDER = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"]


def _character_names(hood_dir, faces=None, faces_since=0.0):
    """GUID -> (first, last) from the Characters folder.

    If `faces` is a dict, it is filled with GUID -> {life stage: portrait JPEG}
    for character files changed after `faces_since` (a file time; 0 = all).

    Character files are cached by (modified time, size), so a save that only
    touched a few Sims re-reads only those few files."""
    names = {}
    files = glob.glob(os.path.join(glob.escape(hood_dir), "Characters", "*.package"))   # (escaped: a "[" in a path)
    CHARACTERS.keep_only(os.path.join(hood_dir, "Characters"), files)
    for f in files:
        try:
            st = os.stat(f)
        except OSError:
            continue
        key = (st.st_mtime_ns, st.st_size)
        want_faces = faces is not None and st.st_mtime > faces_since
        hit = None if want_faces else CHARACTERS.get(f, key)
        if hit:
            (guid, nm), stages = hit, None
        else:
            guid, nm, stages = _read_character(f)
            # Portraits go into the tracker's database; the cache only remembers who each file is. A file that
            # couldn't be read isn't remembered (audit 20 Dec), so the next read tries it again.
            if guid is not None:
                CHARACTERS.put(f, key, guid, nm)
        if guid is not None and nm:
            names[guid] = nm
        if want_faces and guid is not None and stages:
            faces[guid] = stages
    return names


class CharacterCache:
    """Who each character file is (the Sim's GUID and name), remembered by the file's time and size, so a
    save that touched only a few Sims re-reads only those few files. There's one for the whole tracker (as
    dbpf has for packages): a file is the same file whoever asks. Portraits aren't kept here."""

    def __init__(self):
        self._items = {}   # path -> ((mtime_ns, size), guid, (first, last))
        self._lock = threading.Lock()

    def get(self, path, key=None):
        """(guid, (first, last)) for a file read before (and unchanged, if its key is given), or None."""
        with self._lock:
            hit = self._items.get(path)
        return hit[1:] if hit and (key is None or hit[0] == key) else None

    def put(self, path, key, guid, name):
        with self._lock:
            self._items[path] = (key, guid, name)

    def who(self, path):
        """(guid, (first, last)) of a character file: remembered, or read now."""
        return self.get(path) or _read_character(path)[:2]

    def keep_only(self, folder, paths):
        """Forget the files in one folder that aren't among `paths` any more (deleted Sims, moved folders: SR7)."""
        prefix, keep = os.path.join(folder, ""), set(paths)
        with self._lock:
            for k in [k for k in self._items if k.startswith(prefix) and k not in keep]:
                del self._items[k]

    def forget(self, prefix):
        """Drop the files under a folder (e.g. a backup unpacked for checking)."""
        with self._lock:
            for k in [k for k in self._items if k.startswith(prefix)]:
                del self._items[k]


CHARACTERS = CharacterCache()


class SimName(tuple):
    """(first, last), plus the Sim's biography from Create-a-Sim as .bio (kept with the name in the cache)."""
    bio = ""


def sim_name(first, last, bio=""):
    n = SimName((first, last))
    n.bio = bio
    return n


def _read_character(path):
    try:
        q = Package(path)
    except Exception:
        return None, None, None
    guid = None
    nm = None
    stages = {}
    for e in q.entries:
        try:
            if e[0] == T_OBJD:
                guid = _u32(q.data(e), 0x5C)
            elif e[0] == T_CTSS:
                s = english(read_strings(q.data(e)))
                if s:
                    # [0] first name, [1] the biography written in Create-a-Sim, [2] last name
                    nm = sim_name(s[0], s[2] if len(s) > 2 else "", (s[1] if len(s) > 1 else "").strip())
            elif e[0] == T_IMG and e[2] in PORTRAIT_STAGES:
                d = q.data(e)
                k = d.find(b"\xff\xd8\xff")
                if k >= 0:
                    stages[PORTRAIT_STAGES[e[2]]] = d[k:]
        except Exception:
            continue  # one damaged resource shouldn't hide the whole Sim
    return guid, nm, stages


def _current_face(stages, age):
    """The portrait for the Sim's current age, else the latest stage they have."""
    if age in stages:
        return stages[age]
    if age == "Young Adult" and "Adult" in stages:
        return stages["Adult"]
    for st in reversed(STAGE_ORDER):
        if st in stages:
            return stages[st]
    return None


def _sim_guid(d, version, known, guessed=None):
    """The Sim's character ID. Known record versions keep it at a fixed offset (GUID_OFFSET). For a version
    the tracker hasn't seen, `guessed` holds the offset worked out for this neighbourhood (guess_guid_offsets);
    without one, the first known character ID after the base block is used for this record only (never
    remembered, so one chance match can't spread to other records or neighbourhoods)."""
    off = GUID_OFFSET.get(version)
    if off is not None:
        return (_u32(d, off) or None) if off + 4 <= len(d) else None   # cut short (or zeros): no ID to read
    if guessed is not None and version in guessed:
        off = guessed[version]
        if off is None or off + 4 > len(d):
            return None
        return _u32(d, off)
    for o in range(0x160, min(len(d), GUID_SEARCH_END) - 3, 2):
        g = _u32(d, o)
        if g in known:
            return g
    return None


def guess_guid_offsets(records, known):
    """For each unknown record version among `records` (Sim description bytes), the offset that holds a known
    character ID in the most records: at least 3 of them, or all of them when there are fewer than 3. None
    when no offset is good enough (those Sims are then left out, as before)."""
    by_ver = {}
    for d in records:
        if len(d) >= 8:
            ver = _u32(d, 4)
            if ver not in GUID_OFFSET:
                by_ver.setdefault(ver, []).append(d)
    out = {}
    for ver, ds in by_ver.items():
        hits = {}
        for d in ds:
            for o in range(0x160, min(len(d), GUID_SEARCH_END) - 3, 2):
                if _u32(d, o) in known:
                    hits[o] = hits.get(o, 0) + 1
        best = max(hits.items(), key=lambda kv: (kv[1], -kv[0]), default=(None, 0))
        out[ver] = best[0] if best[1] >= min(3, len(ds)) else None
    return out


def _turns(d, ver, off):
    """Names of the turn-ons (or turn-off) set in a Sim's description.

    Turn-ons came with Nightlife (Sim description version 0x29), and later packs only add fields
    after them, so they're read from any record of that version or newer, whichever pack wrote it.
    (Each record ends with the Sim's ID, so the turn-on bytes must come before it.) Checked on
    Desiderata Valley: version 0x33 records (Free Time) hold the same turn-on bytes as after the game
    updated them to 0x36 (Apartment Life)."""
    end = GUID_OFFSET.get(ver)
    if ver < 0x29 or len(d) < off + 4 or (end is not None and end < off + 4):
        return []
    v = _u16(d, off) | _u16(d, off + 2) << 16
    return [name for bit, name in TURN_BITS.items() if v >> bit & 1]


def _genes(xml):
    """{"hair": [shows, hidden], "eyes": [...], "skin": [...], "skin_range": [...]} from a Sim DNA record.

    Key 6 is the skin tone the Sim shows (both copies are always the same: 2,065 Sims in three
    neighbourhoods). Key 2 holds the two "skin tone range" genes: a child gets one from each parent and
    its own tone falls between its two (true for all 135 children with both parents in the saves)."""
    kv = dict(re.findall(r'key="(\d+)"[^>]*>([^<]*)<', xml))
    out = {}
    for name, key, table in (("hair", 1, HAIR_GENES), ("eyes", 3, EYE_GENES), ("skin", 6, SKIN_GENES),
                             ("skin_range", 2, SKIN_GENES)):
        pair = [table.get((kv.get(str(k)) or "")[:8]) for k in (key, 0x10000000 + key)]
        if all(pair):
            out[name] = pair
    # The genes exactly as stored, for the Baby Planner's game rules (custom colours keep their own IDs, which
    # the names above leave out): 1 hair, 2 skin range, 3 eyes, 5 dominant face parts, 6 skin shown.
    raw = {}
    for k in (1, 2, 3, 5, 6):
        if str(k) in kv or str(0x10000000 + k) in kv:
            raw[str(k)] = [(kv.get(str(k)) or "").strip()[:200], (kv.get(str(0x10000000 + k)) or "").strip()[:200]]
    if raw:
        out["raw"] = raw
        out["dominant"] = [r for r in (raw.get("5", [""])[0]).lower().split(",") if r.strip()]
    return out


def career_guid_of(ver, guid, own=None):
    """The career GUID stored at 0xBE, or 0. Base-game records (version 0x20: the Legacy Collection's untouched
    premade townies) hold per-Sim running numbers there instead, so anything that isn't a known career counts
    as no career rather than "Unknown (...)" (55 such townies in N001-N003). (2365) 52 more of the game's own hold the Sim's own
    GUID there (own), in later records too: no career either, not custom content's."""
    return 0 if (ver <= 0x20 or guid == own) and "%08x" % guid not in CAREERS else guid


def _career(guid, level):
    c = CAREERS.get("%08x" % guid)
    if not c:
        return ("Unknown (%08x)" % guid, level, "")
    name = CAREER_ALIASES.get(c["name"], c["name"])
    titles = c.get("titles") or []
    title = titles[level - 1] if 1 <= level <= len(titles) else ""
    return (name, level, title)


PROPERTY_LEN = {0: 0, 1: 2, 2: 4, 3: 2, 4: 2, 5: 4}


def ltw_name(guid, value):
    w = WANTS.get("%08x" % guid)
    if not w:
        return "Unknown want (%08x)" % guid
    return re.sub(r"\$int|\bX\b", str(value), w["name"])


def _ltw(d):
    """First entry of the wants/fears record is the lifetime want -> (name, guid)."""
    if len(d) < 19 or _u32(d, 0) < 6:  # older (base game) records have no LTW list
        return "", None
    if not _u32(d, 4):
        return "", None
    guid = _u32(d, 14)
    value = _u32(d, 19 + PROPERTY_LEN.get(d[18], 0))
    return ltw_name(guid, value), guid


def want_name(guid, value=None):
    w = WANTS.get("%08x" % guid)
    if not w:
        return None
    name = w["name"]
    # A fixed amount ("Earn $5000") is money: the game's own sign, "§5,000". The general strip below took "$5000"
    # out and left "Earn" (review of b446a54).
    name = re.sub(r"\$(\d[\d,]*)", lambda m: "§{:,}".format(int(m.group(1).replace(",", ""))), name)
    # "$$int" is the amount after a "$": money in "Earn $$int" ("Earn §500"). What "Buy $category at least $$int" and
    # the like hold isn't known to be money (values such as 10045 are seen), so the owner chose (12 Dec 2026) to leave
    # their number out. The option the owner picked read "Buy something pricey", so that's what such a want says.
    pricey = bool(re.match(r"Buy \$category at least \$\$int", name))
    if isinstance(value, int) and re.match(r"Earn \$\$int$", name):
        name = name.replace("$$int", "§{:,}".format(value))
    else:
        name = re.sub(r"^Earn \$\$int$", "Earn money", name)   # "Earn $$int" with no amount read "Earn $" (Part 8, 38)
        name = re.sub(r"\$\$int\s*", "", name)                 # "$$int" goes as one, not "$int" leaving a "$"
    if value is not None:
        name = re.sub(r"\$int|\bX\b", str(value), name)
    name = re.sub(r"\$\w+\s*", "", name)          # "$skill" and similar placeholders
    name = re.sub(r"(?<!\S)\$(?!\S)", "", name)   # a "$" left on its own by "$$int" with no amount
    name = re.sub(r"\s{2,}", " ", name).strip()
    # Wants about another Sim or an amount end mid-sentence ("Flirt with"); drop the dangling word.
    # Also before a closing "(non-exclusive)": "Buy at least (non-exclusive)" with no amount.
    name = re.sub(r"\s+(of|with|by|for|to|from|at least|on)(?=(\s*\([^()]*\))?$)", "", name, flags=re.I)
    if pricey:
        name = re.sub(r"^Buy\b", "Buy something pricey", name)
    return name or None


def want_marker(inst):
    """The bytes each want/fear entry starts with: 0x0A, then the owning Sim's instance number (the wants/fears
    record's instance, the same as their SDSC's). Before v6.71 this was fixed at instance 0x18, so only one Sim
    per neighbourhood had wants (Riverblossom Hills: 1 -> 338 of 440 Sims with the fix)."""
    return b"\x0a\x00\x00\x00" + struct.pack("<H", inst & 0xFFFF)


@functools.lru_cache(maxsize=4096)
def _want_marker_re(inst16):
    """The pattern that starts one Sim's want entries (compiled once per instance, not for every Sim on every read)."""
    return re.compile(rb"[\x07-\x0b]\x00\x00\x00" + re.escape(struct.pack("<H", inst16)))


# Each lifetime want, want and fear entry: the marker (the entry's own version 7, 8 or 10, then the Sim's instance),
# the want's GUID, the kind of value it holds (a byte), the value, then the points the game pays when it comes true
# (signed; fears are negative), from version 10 the University influence it pays, and one flag byte. The value's
# size by kind, measured on every save copy of both games (11 Dec 2026, 31,000 entries): 6, 8, 10, 10, 8, 10, 10 for
# kinds 0-6, except kind 1 in a version 7 entry, which keeps 6. The points are the ones this want was offered with,
# so a want tree's own score (Benjamin Baldwin's "Ask back to my place" holds 500, the want's file 1,000) is
# already in them. Of 33,165 entries in both games' saves, 28,011 hold the want file's score and 2,817 one of its want
# trees' scores; the rest were adjusted when offered (Meet at 500 rather than 1,000), so the stored number is shown.
WANT_VALUE_LEN = {0: 6, 1: 8, 2: 10, 3: 10, 4: 8, 5: 10, 6: 10}


def _want_entry(d, pos, marker):
    """One entry at `pos` -> (guid, value or None, points, where the next one starts). ValueError if it isn't one."""
    if not marker.match(d, pos):
        raise ValueError("no want entry where one should start")
    ver, kind = d[pos], d[pos + 10] if pos + 10 < len(d) else None
    size = 6 if (kind == 1 and ver == 7) else WANT_VALUE_LEN.get(kind)
    if size is None:
        raise ValueError("a want holds a kind of value the tracker doesn't know")
    at = pos + 11 + size
    end = at + (8 if ver >= 10 else 4) + 1
    if end > len(d):
        raise ValueError("a want runs past the end of its record")
    val = _u16(d, pos + 11) if kind in (1, 3, 4) else None
    return _u32(d, pos + 6), val, _s32(d, at), end


def _want_lists(d, inst):
    """The wants/fears record of the Sim with SDSC instance `inst` -> (lifetime want, wants, fears), each entry
    (guid, value, points); the lifetime want is None when they have none. Anything that doesn't add up raises
    ValueError rather than guessing.

    The record starts with its version. From version 6 the next uint32 is how many lifetime wants follow (0 or 1:
    children, and adults who haven't been given one, have none), then two lists, each preceded by uint32
    (slots, count): wants (up to 4) then fears (up to 3). The base game's records (version 1, kept by Pleasantview,
    Strangetown and Veronaville until they're played in a newer game) have no lifetime want and give each list's
    count alone (checked 2026-12-02 on the Legacy Collection's untouched neighbourhoods). Before Part 6 of the 3D
    plan (11 Dec 2026) the reader always skipped a lifetime want, so 119 Sims without one in the Legacy saves, every
    child among them, showed no wants at all."""
    marker = _want_marker_re(inst & 0xFFFF)
    new = _u32(d, 0) >= 6
    pos, ltw = 8 if new else 4, None
    if new:
        n = _u32(d, 4)
        if n > 1:
            raise ValueError("more than one lifetime want")
        if n:
            g, v, pts, pos = _want_entry(d, pos, marker)
            ltw = (g, v, pts)
    out = []
    for limit in (4, 3):
        if new:
            pos += 4                       # the list's slots
        count = _u32(d, pos)
        pos += 4
        if count > limit:
            raise ValueError("more wants than the game has places for")
        got = []
        for _ in range(count):
            g, v, pts, pos = _want_entry(d, pos, marker)
            got.append((g, v, pts))
        out.append(got)
    return ltw, out[0], out[1]


def _named(entries):
    """[(guid, value, points)] -> ([name], [points]) for the wants the tracker can name."""
    names, points = [], []
    for g, v, pts in entries:
        n = want_name(g, v)
        if n:
            names.append(n)
            points.append(pts)
    return names, points


def _wants_fears(d, inst):
    """Current wants and fears (names) of the Sim with SDSC instance `inst`; ([], []) if the record doesn't add up."""
    try:
        _, wants, fears = _want_lists(d, inst)
    except (ValueError, struct.error, IndexError):
        return [], []
    return _named(wants)[0], _named(fears)[0]


# The record's layouts, (slot has a marker field, bytes between an item's flags and its value count). Checked
# (2026-12-02) on every neighborhood in both games: version 0xCB (saved by the later packs) has both; version 0x6F
# (the base game's, which Pleasantview, Strangetown and Veronaville keep until they are played in a newer game)
# has neither. Any other version is tried with both, and a layout only counts if it reads the whole record.
NGBH_LAYOUTS = ((True, 8), (False, 0), (True, 0), (False, 8))


def memory_day(vals):
    """The game day a memory was written on (1 = the neighbourhood's first day), or None: values 1-3 of a memory are
    the year, month and day, counted from 15 June 1997 (not the PC's clock, not the Seasons calendar). A third of
    memories carry none (0, 0, 0): the game's own ready-made ones and Sims a pack adds (H6)."""
    import datetime
    if len(vals) < 4 or not (vals[1] and vals[2] and vals[3]):
        return None
    try:
        return (datetime.date(vals[1], vals[2], vals[3]) - datetime.date(1997, 6, 15)).days + 1
    except ValueError:   # a damaged date: undated
        return None


def _sim_tokens(d):
    """Parse the neighbourhood memory/inventory block (NGBH).

    Layout: "HBGN", u32 version, then a header ending in the climate's name (u32 length + text) and 28 more
    bytes; then one neighbourhood slot and three sections (lots, families, Sims), each a u32 count of slots. A
    slot is: u32 instance, (u32 marker,) then two item lists (u32 count + items). An item is: u32 GUID, u16
    flags, (8 bytes,) u32 value count, u16 values[count].
    Returns {sim instance: [(guid, [values])]}. Raises ValueError if no layout reads the record."""
    if len(d) < 0x18 or d[:4] != b"HBGN":   # "NGBH" stored backwards
        raise ValueError("not a neighbourhood memory record")
    start = 0x18 + _u32(d, 0x14) + 28

    def parse(marker, extra):
        def items(q):
            n = _u32(d, q)
            q += 4
            # Limited by what's left of the record, not by a fixed number (audit WC5): a Sim carrying thousands of
            # things (a big custom game) once made the whole section unreadable, losing every Sim's memories. A
            # damaged record still fails here or at the end check, as before.
            if n > (len(d) - q) // (10 + extra):
                raise ValueError("bad list")
            out = []
            for _ in range(n):
                cnt = _u32(d, q + 6 + extra)
                if q + 10 + extra + 2 * cnt > len(d):
                    raise ValueError("bad item")
                out.append((_u32(d, q), list(struct.unpack_from("<%dH" % cnt, d, q + 10 + extra))))
                q += 10 + extra + 2 * cnt
            return q, out

        def slot(q):
            inst = _u32(d, q)
            q, a = items(q + (8 if marker else 4))
            q, b = items(q)
            return q, inst, a + b

        q = slot(start)[0]
        sections = []
        for _ in range(3):
            n = _u32(d, q)
            q += 4
            if n > 100000:
                raise ValueError("bad section")
            sec = {}
            for _ in range(n):
                q, inst, its = slot(q)
                sec[inst] = its
            sections.append(sec)
        if q > len(d):   # a layout that only matched by reading zeros past the end (audit SR4)
            raise ValueError("ran past the end")
        if len(d) - q > 16:   # the record ends a few bytes after the Sims (1 in version 0x6F, 5 in 0xCB)
            raise ValueError("unread data at the end")
        return sections[2]

    for marker, extra in NGBH_LAYOUTS:
        try:
            return parse(marker, extra)
        except (ValueError, struct.error):
            continue
    raise ValueError("unknown neighbourhood memory layout (version 0x%X)" % _u32(d, 4))


# What else a Sim carries in their inventory, named from the game's own object names (build_tables keeps them).
# Checked on Riverblossom Hills (2026-12-02): "Disease - Token" is on the 4 Sims who were ill, "Token - Hobby -
# Membership" holds the club's hobby (0xCC + the hobby's number, like the Sim's own hobby), "Career - <x>"
# objects are career rewards waiting in the Sim's inventory, and sculptures, paintings and witch books are
# things the Sim carries.
SKIP_PREFIXES = ("Memory - ", "Token - ", "Controller - ", "Aspiration - ", "Potion - ", "Witch - Cauldron")


def _thing_name(n):
    """'Career - Tiki' -> 'Tiki (career reward)', 'Sculpture - WishingPot' -> 'Wishing Pot sculpture'."""
    parts = [re.sub(r"(?<=[a-z])(?=[A-Z])", " ", x.strip()) for x in n.split(" - ") if x.strip()]
    if not parts:
        return ""
    head, rest = parts[0], parts[1:]
    if head == "Career" and rest:
        return " ".join(rest) + " (career reward)"
    if head == "Sculpture" and rest:
        return " ".join(reversed(rest)) + " sculpture"
    if head in ("Painting", "Collection", "Witch") and rest:
        return rest[-1]
    return " ".join(parts)


def token_status(tokens, names):
    """{"ill": True, "immune": True, "club": hobby, "carrying": [...]} from a Sim's inventory, or {}."""
    out, carrying = {}, []
    for tg, vals in tokens:
        n = names.get(tg, "")
        if not n:
            continue
        if n == "Disease - Token":
            out["ill"] = True
        elif n == "Token - Disease Immunity":
            out["immune"] = True
        elif n == "Token - Hobby - Membership" and vals and 0xCC <= vals[0] < 0xCC + len(HOBBIES):
            out["club"] = HOBBIES[vals[0] - 0xCC]
        elif not n.startswith(SKIP_PREFIXES) and not n.startswith("Disease"):
            t = _thing_name(n)
            if t and t not in carrying:
                carrying.append(t)
    if carrying:
        out["carrying"] = carrying[:20]
    return out


def neighborhood_story(p):
    """The neighbourhood's description (the text in the game's neighbourhood chooser), or ""."""
    try:
        for e in p.of_type(T_CTSS):
            s = english(read_strings(p.data(e)))
            if len(s) > 1 and s[1].strip():
                return s[1].strip()
    except Exception:  # noqa: BLE001
        pass
    return ""


T_VERS = 0xEBFEE342


def saved_by(p):
    """{"game", "version"}: the game that last saved this neighbourhood, from its version record (a list of
    (u32 kind, key, value) strings: key "0" the game's name, "1" its version, e.g. "The Sims™ 2 Legacy",
    "1.18.0.187"). None if it can't be read."""
    try:
        e = p.of_type(T_VERS)
        if not e:
            return None
        d = p.data(e[0])
        q, n, kv = 10, _u32(d, 6), {}
        for _ in range(min(n, 20)):
            klen = _u32(d, q + 4)
            key = d[q + 8:q + 8 + klen]
            q += 8 + klen
            vlen = _u32(d, q)
            if vlen > 512:
                return None
            kv[key] = _text(d[q + 4:q + 4 + vlen])
            q += 4 + vlen
        if b"0" in kv:
            return {"game": kv[b"0"], "version": kv.get(b"1", "")}
    except Exception:  # noqa: BLE001
        pass
    return None


TOKEN_PREGNANCY = 0xED4CB1A4   # "Controller - Pregnancy", in the expecting Sim's (or pet's) inventory


def pregnancy(tokens, inst_to_guid):
    """("a baby" | "twins" | "3 babies", father GUID or "") while a Sim or pet is expecting, else None.
    The token's values: [1] the father's Sim instance, [3] how many babies. Checked on a copy saved just before
    a birth: Stella Roth by Morty (instance 0x1D), 1 baby (Ada); also a townie expecting twins and a dog
    expecting 3 puppies by the dog in her household."""
    for tg, vals in tokens:
        if tg == TOKEN_PREGNANCY and len(vals) >= 4 and 1 <= vals[3] <= 8:
            n = vals[3]
            father = inst_to_guid.get(vals[1])
            return ("a baby" if n == 1 else "twins" if n == 2 else "%d babies" % n), ("%08x" % father if father else "")
    return None


def _secondary_aspiration(tokens):
    """The token's property 1 (saved value 0, r88) is a bit field in the same order as the primary aspiration (bit N-1 =
    entry N of the game's 'Aspirations' constant table). Seen in the 18 Dec evening sitting: Elizabeth Aspir picked
    Knowledge and the token held the single value 32; the reader had looked at value 1, so it found nothing."""
    for guid, values in tokens:
        if guid == TOKEN_SECONDARY_ASP:
            bits = values[0] if values else 0
            names = [ASPIRATIONS[1 << i] for i in range(9) if bits & (1 << i) and (1 << i) in ASPIRATIONS]
            return ", ".join(names), values
    return "", None


def _hood_image(pkg_path):
    """The neighbourhood's picture the game shows in its neighbourhood chooser."""
    png = pkg_path[:-len(".package")] + ".png"
    try:
        import safefile
        data = safefile.read_shared(png)
        return data if data[1:4] == b"PNG" else None  # PNG files start with 0x89 then "PNG"
    except OSError:
        return None


SNAPSHOT_RE = re.compile(r"snapshot_[0-9a-f]{8}_[0-9a-f]{8}\.jpg")


def storytelling(hood_dir):
    """Pictures from the neighbourhood's Storytelling folder.

    Each album has a webentry_<id>.xml naming its household (FamilyId), lot and
    captions, and listing its snapshot_*.jpg / thumbnail_*.jpg files.
    Returns {snapshot file name: {"family": id or 0, "album", "lot", "caption", "taken", "path", "thumb"}}."""
    import time
    import xml.etree.ElementTree as ET
    folder = os.path.join(hood_dir, "Storytelling")
    try:
        files = set(os.listdir(folder))
    except OSError:
        return {}
    out = {}
    for name in sorted(files):
        if not (name.startswith("webentry_") and name.endswith(".xml")):
            continue
        try:
            root = ET.parse(os.path.join(folder, name)).getroot()
        except (ET.ParseError, OSError):
            continue
        for album in root.iter("Album"):
            fam = (album.findtext("FamilyId") or "0").strip()
            # (147) a number no household can have (too long for the tracker's data, or not plain digits) is no household:
            # one such album used to lose every picture
            info = {"family": int(fam) if re.fullmatch(r"[0-9]{1,9}", fam) else 0, "album": (album.findtext("Title") or "").strip(),
                    "lot": (album.findtext("LotName") or "").strip()}
            for ent in album.iter("Entry"):
                snap = (ent.findtext("Snapshot") or "").strip()
                if not SNAPSHOT_RE.fullmatch(snap) or snap not in files:
                    continue
                taken = None
                try:
                    taken = time.mktime(time.strptime((ent.findtext("TimeStamp") or "").strip(), "%m/%d/%Y %H:%M:%S"))
                except (ValueError, OverflowError):
                    pass
                caption = " ".join(t for t in ((ent.findtext("Title") or "").strip(), (ent.findtext("Text") or "").strip()) if t)
                thumb = (ent.findtext("ThumbnailFilename") or "").strip()
                out[snap] = {**info, "caption": caption, "taken": taken, "path": os.path.join(folder, snap),
                             "thumb": os.path.join(folder, thumb) if thumb in files else None}
    for name in files:   # pictures without an album description
        if SNAPSHOT_RE.fullmatch(name) and name not in out:
            thumb = "thumbnail_" + name[len("snapshot_"):]
            out[name] = {"family": 0, "album": "", "lot": "", "caption": "", "taken": None,
                         "path": os.path.join(folder, name), "thumb": os.path.join(folder, thumb) if thumb in files else None}
    for v in out.values():
        if v["taken"] is None:
            try:
                v["taken"] = os.path.getmtime(v["path"])
            except OSError:
                v["taken"] = 0
    return out


# Memories too common to tell in a life story (counted on three neighborhoods: "Met Someone" is one in five).
PAST_NOISE = {"Reputation - Met Someone", "Love - Kissed Sim"}


def file_prefix(hood_dir):
    """The prefix the neighbourhood's own files start with ("N001" in N001_Neighborhood.package and
    Lots\\N001_Lot12.package), from its real file (audit WC3): a folder renamed by hand or by another tool keeps
    the old prefix inside. The folder's name when there's no file yet."""
    f = hood_file(hood_dir)
    if f:
        return os.path.basename(f)[:-len("_Neighborhood.package")]
    return os.path.basename(os.path.normpath(hood_dir))


def hood_file(hood_dir):
    """The neighbourhood file in a folder, or None. With more than one (a stray "Copy of ..." beside it), the one
    named after the folder, else the one saved last (audit SR8)."""
    try:   # any letter case (audit WC2): Mac and zip copies can have "n001_neighborhood.package"
        found = [os.path.join(hood_dir, f) for f in sorted(os.listdir(hood_dir)) if discovery.is_hood_file(f)]
    except OSError:
        found = []
    if len(found) <= 1:
        return found[0] if found else None
    own = os.path.basename(os.path.normpath(hood_dir)).lower() + "_neighborhood.package"
    for f in found:
        if os.path.basename(f).lower() == own:
            return f

    def saved(f):
        try:
            return os.path.getmtime(f)
        except OSError:
            return 0
    return max(found, key=saved)


def load_neighborhood(hood_dir, with_faces=False, faces_since=0.0):
    """Return {"families": [...], "sims": [...]} for one neighbourhood folder."""
    pkg_path = hood_file(hood_dir)
    if not pkg_path:
        raise ValueError("That folder has no neighbourhood file in it.")
    p = open_cached(pkg_path)
    faces = {} if with_faces else None
    names = _character_names(hood_dir, faces, faces_since)

    strings = {}
    for e in p.of_type(T_STR):
        strings[e[2]] = e

    skipped = [0]
    unread = {"sims": 0, "households": 0, "sections": []}   # records that couldn't be read, and parts left out

    def safe_data(e):
        """A record's bytes, or None if it's damaged (counted, so one bad record never hides the rest)."""
        try:
            return p.data(e)
        except Exception:  # noqa: BLE001
            skipped[0] += 1
            return None

    def family_text(inst):
        """(name, description): the household's STR# record holds both, as the game's Family Bin shows them."""
        e = strings.get(inst)
        d = safe_data(e) if e else None
        try:
            s = english(read_strings(d)) if d else []
        except Exception:  # noqa: BLE001
            skipped[0] += 1
            s = []
        return (s[0] if s else ""), (s[1].strip() if len(s) > 1 else "")

    families = {}
    member_of = {}
    for e in p.of_type(T_FAMI):
        d = safe_data(e)
        if d is None or d[:4] != b"IMAF":
            continue
        try:   # one damaged household record is left out (and counted), never the whole neighbourhood
            ver = _u32(d, 4)
            lot = _u32(d, 0x0C)
            o = 0x10
            if ver >= 0x4F:
                o += 4  # business lot
            if ver >= 0x55:  # Bon Voyage added a vacation lot (0x54 Seasons saves have none; checked on Riverblossom Hills)
                o += 4  # vacation lot
            funds = _u32(d, o + 4)
            friends = _u32(d, o + 8)
            count = _u32(d, o + 16)
            # (145) every member there's room for in the record: the game's townie pools hold 100 to 200, and a limit of 64
            # left the rest without a household
            members = [_u32(d, o + 20 + 4 * k) for k in range(max(0, min(count, (len(d) - o - 20) // 4)))]
            # Instance 0 is a placeholder; 0x7000+ are the game's townie / NPC pools.
            household = 0 < e[2] < 0x7000
            fname, fdesc = family_text(e[2])
            fam = {"id": e[2], "name": fname, "about": fdesc if household else "", "lot": lot, "funds": funds, "friends": friends,
                   "household": household, "members": members}
            families[e[2]] = fam
            for g in members:
                member_of[g] = fam
        except (struct.error, IndexError, ValueError, KeyError, TypeError):
            unread["households"] += 1

    sims = {}
    inst_to_guid = {}
    sim_records = [(e, safe_data(e)) for e in p.of_type(T_SDSC)]
    guessed = guess_guid_offsets([d for _, d in sim_records if d is not None], names)
    for e, d in sim_records:
        if d is None:
            continue
        guid = None
        try:   # one damaged Sim record is left out (and counted), never the whole neighbourhood
            ver = _u32(d, 4)
            guid = _sim_guid(d, ver, names, guessed)
            if guid is None:
                if ver in GUID_OFFSET:   # a known version cut short: damaged, so counted
                    unread["sims"] += 1
                continue
            nm = names.get(guid, ("", ""))
            first, last = nm
            career_guid = career_guid_of(ver, _u32(d, O_CAREER), guid)
            level = _u16(d, O_LEVEL)
            career = job = ""
            lvl = ""
            if career_guid:
                career, lvl, job = _career(career_guid, level)
            else:
                rc = _u32(d, O_RETIRED_CAREER)
                if rc and (ver > 0x20 or "%08x" % rc in CAREERS):
                    career, lvl, _ = _career(rc, _u16(d, O_RETIRED_LEVEL))
                    job = "Retired"
            hobby = ""
            if ver >= 0x33:
                h = _u16(d, O_HOBBY)
                if 0xCC <= h < 0xCC + len(HOBBIES):
                    hobby = HOBBIES[h - 0xCC]
            fam = member_of.get(guid)
            sims[guid] = {
                "guid": "%08x" % guid,
                "instance": e[2],
                "first": first,
                "last": last,
                "age": life_stage(d, ver),
                "zodiac": ZODIAC[_u16(d, O_ZODIAC)] if _u16(d, O_ZODIAC) < 13 else "",
                "aspiration": ASPIRATIONS.get(_u16(d, O_ASP), ""),
                "ltw": "",
                "career": career,
                "career_id": "%08x" % career_guid if career_guid else "",
                "level": lvl,
                "job": job,
                "hobby": hobby,
                "hobbies": hobby_levels(d, ver),
                "funds": fam["funds"] if fam and fam["household"] else None,
                "household": fam["name"] if fam and fam["household"] else "",
                "family_id": fam["id"] if fam else None,
                "playable": bool(fam and fam["household"]),
                "family_bin": bool(fam and fam["household"] and not fam["lot"]),
                "dead": bool(_u16(d, O_FLAGS) & 1),
                "partner": "",
                "version": ver,
                "gender": "Female" if _u16(d, O_GENDER) == 1 else "Male",
                # Young Adults don't age by days (they graduate after their semesters), so no age bar for them.
                **dict(zip(("age_days_left", "age_bar"), age_countdown(d, ver))),
                "tree": {"parents": [], "spouses": [], "siblings": [], "children": []},
                "skills": {k: round(_u16(d, o) / 100, 2) for k, o in SKILLS},
                "personality": {k: _u16(d, o) // 100 for k, o in PERSONALITY},
                "asp_points": _u16(d, O_ASP_POINTS) * 10,
                "turn_ons": _turns(d, ver, O_TURN_ON),
                "turn_offs": _turns(d, ver, O_TURN_OFF),
                "species": species(d, ver),
                "life": " and ".join(life_states(d)),
                "wants": [],
                "fears": [],
                "expecting": "",   # "a baby" / "twins" / "3 babies" while pregnant (see pregnancy())
                "bio": getattr(nm, "bio", ""),
                **_safe_extra_fields(d, ver, career_guid, fam),
            }
            if not sims[guid]["species"] and sims[guid].get("group") in PET_GROUPS:
                sims[guid]["species"] = "Pet"   # an older save without the species field
            inst_to_guid[e[2]] = guid
        except (struct.error, IndexError, ValueError, KeyError, TypeError):
            unread["sims"] += 1
            sims.pop(guid, None)

    for e in p.of_type(T_SWAF):
        g = inst_to_guid.get(e[2])
        if g in sims:
            try:
                swaf = p.data(e)
                sims[g]["ltw"] = _ltw(swaf)[0]
                try:
                    ltw, wants, fears = _want_lists(swaf, e[2])
                except (ValueError, struct.error, IndexError):
                    ltw, wants, fears = None, [], []
                for key, entries in (("want", wants), ("fear", fears)):
                    names, points = _named(entries)
                    sims[g][key + "s"] = names
                    if names:
                        sims[g][key + "_points"] = points   # the points each one pays, in the same order
                if ltw and sims[g]["ltw"]:
                    sims[g]["ltw_points"] = ltw[2]
            except Exception:  # noqa: BLE001 - counted, and the stored wants are kept (db.Store.ingest)
                sims[g]["ltw"], sims[g]["wants"], sims[g]["fears"] = "", [], []
                unread.setdefault("wants_of", []).append(g)

    genes_unread = 0
    for e in p.of_type(T_SDNA):
        g = inst_to_guid.get(e[2])
        if g in sims:
            try:
                sims[g]["genes"] = _genes(p.data(e).decode("latin-1"))
            except Exception:  # noqa: BLE001 - genes are a bonus; never break the rest, but count it
                genes_unread += 1
    if unread.get("wants_of"):
        n = len(unread["wants_of"])
        unread["sections"].append(f"wants and fears of {n} Sim{'s' if n != 1 else ''}")
    if genes_unread:
        unread["sections"].append(f"genes of {genes_unread} Sim{'s' if genes_unread != 1 else ''}")

    for s in sims.values():
        s["asp2"] = ""
    past = {}   # guid -> every memory worth telling, in the game's order (for life stories; see db.Store.ingest)
    time_mods = set()   # known time mods whose tokens Sims carry in this save (audit TM2, TM6)
    try:
        ngbh = p.of_type(T_NGBH)
        by_inst = _sim_tokens(p.data(ngbh[0])) if ngbh else {}
        for inst, tokens in by_inst.items():
            g = inst_to_guid.get(inst)
            if g in sims:
                badges = {}
                for tg, vals in tokens:
                    if tg in BADGE_TOKENS and vals and badge_level(vals[0]):
                        badges[BADGE_TOKENS[tg]] = badge_level(vals[0])
                if badges:
                    sims[g]["badges"] = badges
                hidden, learned, align = hidden_from_tokens(tokens, TOKEN_NAMES)
                if hidden:
                    sims[g]["hidden"] = {**sims[g].get("hidden", {}), **hidden}
                if learned:
                    sims[g]["learned"] = learned
                if align is not None:
                    sims[g]["witch_alignment"] = align
                if SAVE_READINGS["benefits"]:
                    bought = next((bought_benefits(vals) for tg, vals in tokens if tg == TOKEN_BENEFITS), [])
                    if bought:
                        sims[g]["benefits"] = bought
                # Memories (in the order the game keeps them) and who each was with; checked on
                # Belladonna Cove: "Very First Kiss" with the Sim GUID in values 5 and 6.
                mems, told = [], []
                for tg, vals in tokens:
                    n = TOKEN_NAMES.get(tg, "")
                    if n == "Token - Witch Token" and "Witch" not in sims[g]["life"]:
                        sims[g]["life"] = " and ".join(x for x in (sims[g]["life"], "Witch") if x)
                    elif n.startswith("Memory - "):
                        other = (vals[6] << 16) | vals[5] if len(vals) > 6 else 0
                        # EA's own backstory carries the date 15 June 1997. With a Sim who isn't in the save,
                        # it's filler the game gives generated townies (1,320 of them in Belladonna Cove): left out.
                        # With a real Sim it's a ready-made family's story: kept, marked "*" in the life story.
                        ea = len(vals) > 1 and vals[1] == 1997
                        if ea and other not in sims:
                            continue
                        mems.append([n[9:], "%08x" % other if other else ""])
                        if n[9:] not in PAST_NOISE:
                            told.append([("*" if ea else "") + n[9:], "%08x" % other if other else "", memory_day(vals)])
                if mems:
                    sims[g]["memories"] = mems[-60:]
                if told:
                    past[g] = told
                preg = pregnancy(tokens, inst_to_guid)
                if preg:
                    sims[g]["expecting"], sims[g]["expecting_by"] = preg
                status = token_status(tokens, TOKEN_NAMES)
                if status:
                    sims[g]["status"] = status
                # Away from home with a community-time mod (audit TM2): the mod's token is on the Sim while they're
                # out. Only "away" and which mod: the token's values aren't decoded (no game test proves their order).
                for tg, _vals in tokens:
                    if tg in knownmods.AWAY_TOKENS:
                        sims[g]["away"] = knownmods.AWAY_TOKENS[tg]
                        time_mods.add(knownmods.AWAY_TOKENS[tg])
                    elif tg in knownmods.TIMESYNC_TOKENS:
                        time_mods.add("ld_timesync")
                name, raw = _secondary_aspiration(tokens)
                sims[g]["asp2"] = name
                if raw is not None:
                    sims[g]["asp2_raw"] = raw  # kept for checking the decoding
    except Exception:  # noqa: BLE001 - never let this break the rest of the tracker, but say it's missing
        unread["sections"].append("memories, badges and inventories")

    # Family tree: u32 version, u32 count, then per Sim: u16 instance, u32 (unused),
    # u32 tie count, ties of (u32 type, u16 other Sim). Types 0/1 = parent,
    # 2 = spouse, 3 = sibling, 4 = child.
    try:
        ft = p.of_type(T_FAMILY_TIES)
        if ft:
            d = p.data(ft[0])
            q = 8
            kinds = {0: "parents", 1: "parents", 2: "spouses", 3: "siblings", 4: "children"}
            for _ in range(min(_u32(d, 4), 100000)):
                if q + 10 > len(d):   # a damaged count: stop at the record's end instead of spinning
                    raise ValueError("family tree record ends early")
                inst, count = _u16(d, q), _u32(d, q + 6)
                q += 10
                me = sims.get(inst_to_guid.get(inst))
                for _ in range(count):
                    if q + 6 > len(d):
                        raise ValueError("family tree record ends early")
                    t, other = _u32(d, q), _u16(d, q + 4)
                    q += 6
                    og = inst_to_guid.get(other)
                    if me and og in sims and t in kinds and "%08x" % og not in me["tree"][kinds[t]]:
                        me["tree"][kinds[t]].append("%08x" % og)
    except Exception:  # noqa: BLE001 - the tree is optional; never break the rest, but say it's missing
        unread["sections"].append("family tree")

    # Relationships. SREL: uint32, uint32 value count, then int32 values:
    # [0] daily, [1] flags, [2] lifetime, ... One record per direction (A's view of B).
    # Partner: strongest romantic tie (married > engaged > going steady)
    rank = {}
    rels = []
    bff = {}   # guid -> the Sims they're best friends for life with
    for e in p.of_type(T_SREL):
        a, b = e[2] >> 16, e[2] & 0xFFFF
        ga, gb = inst_to_guid.get(a), inst_to_guid.get(b)
        if ga not in sims or gb not in sims or ga == gb:
            continue
        d = safe_data(e)
        if d is None or len(d) < 16:
            continue
        flags = _u32(d, 12) & 0xFFFF
        # Best friends for life (Free Time): bit 0 of relationship value 9, the game's RelVars.Flags2 with
        # RelFlags2.BFF = 1 (its Relationships Lua; r84). Separate from the best-friend flag in value 1.
        if SAVE_READINGS["bff"] and len(d) >= 48 and _u32(d, 4) > 9 and _u32(d, 44) & 1 and not sims[gb]["dead"]:
            bff.setdefault(ga, []).append("%08x" % gb)
        if len(d) >= 20 and (sims[ga]["playable"] or sims[gb]["playable"]):
            daily, life = struct.unpack_from("<i", d, 8)[0], struct.unpack_from("<i", d, 16)[0]
            n = min(_u32(d, 4), (len(d) - 8) // 4)
            chem = chemistry_value(struct.unpack_from(f"<{n}i", d, 8)) if n > SREL_CHEMISTRY else 0
            if flags & 0xFF or abs(life) >= 25 or abs(daily) >= 25 or chem:
                rels.append(["%08x" % ga, "%08x" % gb, daily, life, flags & 0xFF, chem])
        if flags & R_MARRIED:
            r, label = 3, "Married"
        elif flags & R_ENGAGED:
            r, label = 2, "Engaged"
        elif flags & R_STEADY:
            r, label = 1, "Steady"
        else:
            continue
        if sims[gb]["dead"]:
            continue
        if r > rank.get(ga, (0,))[0]:
            rank[ga] = (r, label, gb)
    for g, (r, label, other) in rank.items():
        o = sims[other]
        sims[g]["partner"] = f"{o['first']} {o['last']}".strip() + ("" if label == "Married" else f" ({label})")
    for g, others in bff.items():
        sims[g]["bff"] = sorted(set(others))

    # Neighbour data tables (r81, r84, r85): pets' commands (3), business perks and reward points (1), and pairs on
    # their way to becoming, or stopping being, best friends for life (5).
    if SAVE_READINGS["pet_commands"] or SAVE_READINGS["shop"] or SAVE_READINGS["bff"]:
        try:
            for e in p.of_type(T_NEIGHBOR_DATA):
                g = inst_to_guid.get(e[2])
                d = safe_data(e) if g in sims else None
                if d is None:
                    continue
                try:
                    tables = neighbor_tables(d)
                except (ValueError, struct.error):
                    skipped[0] += 1
                    continue
                s = sims[g]
                if SAVE_READINGS["pet_commands"] and s["species"] and pet_commands(tables.get(3, {})):
                    s["commands"] = pet_commands(tables[3])
                if SAVE_READINGS["pet_habits"] and s["species"] and pet_habits(tables.get(3, {})):
                    s["habits"] = pet_habits(tables[3])
                shop = tables.get(1, {})
                if SAVE_READINGS["shop"] and shop:
                    points = shop.get("Reward Points", 0)
                    perks = [k for k, v in shop.items() if isinstance(k, str) and k != "Reward Points" and v is not None
                             and not isinstance(v, (dict, str)) and v]
                    if not (isinstance(points, (int, float)) and math.isfinite(points)):
                        points = 0   # (a damaged NaN or infinity is no points, not the whole section lost: audit 20 Dec)
                    if perks or points > 0:
                        s["shop"] = {"points": int(points), "perks": perks}
                soon = []
                for key, entry in (tables.get(5, {}).items() if SAVE_READINGS["bff"] else ()):
                    og = inst_to_guid.get(int(key)) if isinstance(key, (int, float)) and math.isfinite(key) else None
                    if (og in sims and og != g and isinstance(entry, dict) and isinstance(entry.get(2), (int, float))
                            and math.isfinite(entry[2])):
                        adding = entry.get(1) == 1
                        if adding != ("%08x" % og in s.get("bff", [])):
                            soon.append(["%08x" % og, max(0, int(entry[2])), 1 if adding else 0])
                if soon:
                    s["bff_soon"] = sorted(soon)
        except Exception:  # noqa: BLE001 - optional details: never break the rest, but say they're missing
            unread["sections"].append("pets' commands and business perks")

    # When each household's lot was last saved by the game (i.e. last played).
    lots_dir = os.path.join(hood_dir, "Lots")
    prefix = os.path.basename(pkg_path)[:-len("_Neighborhood.package")]
    areas = lot_areas(hood_dir, prefix)
    for f in families.values():
        f["area"] = areas.get(f["lot"], "") if f["lot"] else ""
        f["lot_saved"] = None
        if f["household"] and f["lot"]:
            try:
                f["lot_saved"] = os.path.getmtime(os.path.join(lots_dir, f"{prefix}_Lot{f['lot']}.package"))
            except OSError:
                pass

    if any(s["dead"] for s in sims.values()):   # (17 Dec sitting, r62) how each died, from their urns on the lots
        try:
            died = graves.causes(hood_dir)
        except Exception:  # noqa: BLE001 - the cause is a nicety: never the reason a neighbourhood doesn't read
            died = {}
        for s in sims.values():
            if s["dead"] and s["instance"] in died:
                s["death"], s["death_code"] = graves.CAUSES[died[s["instance"]]], died[s["instance"]]

    fam_list = sorted(families.values(), key=lambda f: (not f["household"], not f["lot"], f["name"].lower()))
    age_rank = {"Elder": 0, "Adult": 1, "Young Adult": 2, "Teen": 3, "Child": 4, "Toddler": 5, "Baby": 6}
    for f in fam_list:
        present = [g for g in f["members"] if g in sims]
        present.sort(key=lambda g: age_rank.get(sims[g]["age"], 9))  # stable: keeps game order within an age
        f["members"] = ["%08x" % g for g in present]
    return {
        "id": os.path.basename(hood_dir),
        "name": neighborhood_name(p) or os.path.basename(hood_dir),
        "about": neighborhood_story(p),
        "saved_by": saved_by(p),
        "mtime": os.path.getmtime(pkg_path),
        "families": fam_list,
        "sims": list(sims.values()),
        "rels": rels,
        "past": {"%08x" % g: v for g, v in past.items()},
        "time_mods": sorted(time_mods),   # known time mods seen in this save (their tokens on Sims): knownmods.py
        "lots": lot_records(p, areas=attached_lot_names(hood_dir, prefix)),
        "skipped": skipped[0],   # damaged records left out
        "unread": unread,        # Sim and household records that couldn't be read, and parts left out
        # guid -> {"current": jpeg, "stages": {life stage: jpeg}}; only when with_faces=True
        "image": _hood_image(pkg_path) if with_faces else None,
        "faces": {"%08x" % g: {"current": _current_face(st, sims[g]["age"] if g in sims else ""), "stages": st}
                  for g, st in (faces or {}).items()},
    }
