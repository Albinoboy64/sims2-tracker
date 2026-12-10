"""Sims 2 Tracker Studio: the game's voices by who is speaking and the mood of the line (0.84).

The game keeps about 100,000 Simlish clips in its Voice packages with number codes only (studio/research/VOICES.md).
A voice line is named after the animation event that starts it plus a speaker code, for example
`vox_react_laugh_mild_giga_afa`: the event `vox_react_laugh_mild_gigA` in lower case, "_", then `afa` (adult woman,
voice a). The line's two instance numbers are the name's CRC-24 (OpenPGP, with 0xFF000000) and CRC-32 (MPEG-2), as
for the game's 3D resources. Each line has a hit list (type 0x7B1ACFCD, the same instance numbers): a version (0x38),
a count, then each clip's two instance numbers; the game plays one of them at random.

index() reads the event names out of the game's animations (type 0xFB00791E in every pack's Sims3D and 3D packages),
tries every speaker code on each, and keeps the lines whose hit lists are in the Voice packages, with each clip as
[sound set key, instance] so studio/sound.py plays it. The result is kept in the tracker's data folder and made again
only when a pack's files change. Nothing here writes to the game.
"""
import json
import os
import re
import struct
import threading

import safefile

T_ANIM, T_TRACK, T_HITS = 0xFB00791E, 0x0B9EB87E, 0x7B1ACFCD
INDEX_VERSION = 1
EVENT = re.compile(rb"(?<![A-Za-z0-9_])vox_[A-Za-z0-9_]{2,80}")

# Speaker codes the game adds to an event name (found by trying every short code on the Voice packages' lines).
SPEAKERS = (
    ("afa", "Adult woman, voice A"), ("afb", "Adult woman, voice B"), ("ama", "Adult man, voice A"),
    ("amb", "Adult man, voice B"), ("tfa", "Teenage girl"), ("tma", "Teenage boy"), ("efa", "Elderly woman"),
    ("ema", "Elderly man"), ("ca", "Child"), ("p", "Toddler"), ("b", "Baby"),
    ("afg", "Ghost, adult woman"), ("amg", "Ghost, adult man"), ("tfg", "Ghost, teenage girl"),
    ("tmg", "Ghost, teenage boy"), ("efg", "Ghost, elderly woman"), ("emg", "Ghost, elderly man"), ("cg", "Ghost, child"),
    ("sev", "Servo the robot"), ("nda", "Large dog"), ("nla", "Small dog"), ("nka", "Cat"), ("ndg", "Ghost large dog"),
    ("nlg", "Ghost small dog"), ("nkg", "Ghost cat"), ("sk", "Skunk"))
CODES = tuple(c for c, _ in SPEAKERS)

# Moods, from words in the event names (checked by hand on the matched lines; the first rule that fits wins).
MOODS = (
    ("laugh", "Laughing", r"laugh|giggle|chuckle|guffaw|cackle|tickle|joke_resp|hah"),
    ("cry", "Crying", r"cry|sob|wail|weep|tantrum|bawl"),
    ("angry", "Angry", r"angry|anger|mad(?![a-z])|yell|argue|fight|furious|rage|insult|growl|grr|shout|stomp|scold|(?<!h)slap|shove|(?<![a-z])poke(?!r)|annoy|thumbsdown|frustrat|curse"),
    ("scared", "Scared", r"scream|scare|fear|afraid|terror|panic|frighten|ghost|cower|horror"),
    ("surprised", "Surprised", r"shock|surpris|gasp|startle|whoa|wow|amaze|stunned"),
    ("disgusted", "Disgusted", r"gross|(?<!st)retch|disgust|yuck|ew(?![a-z])|vomit|puke|stink|smell"),
    ("sad", "Sad or let down", r"sad|sigh|mope|sorrow|grief|griev|depress|lonely|sulk|disappoint|whine|whimper|mourn|rej(?![a-z]*ect_?acc)|fail|boo(?![a-z])|lose|lost|plead|sorry|apolog"),
    ("flirt", "Flirting", r"flirt|kiss|romance|romantic|love|smooch|woohoo|cuddle|hug|seduc|wink|admire|compliment|charm|sweet"),
    ("greet", "Greeting", r"greet|hello|(?<![a-z])hi(?![a-z])|wave|bye|goodbye|introduc|welcome|farewell"),
    ("happy", "Happy", r"happy|cheer|woo(?!hoo)|yay|hooray|excite|celebrat|victory|win(?![a-z])|joy|clap|dance|hi(gh)?_?five|delight|proud|glee|succe|thumbs(?!down)|acc(?![a-z])|accept"),
    ("sing", "Singing", r"(?<![a-z])sing|song|karaoke|serenade|openmic|chant"),
    ("tired", "Tired", r"tired|yawn|sleepy|exhaust|stretch"),
    ("talk", "Chatting", r"talk|chat|gossip|tell|story|speech|conver|discuss|listen|explain|ask|answer|phone|comment|soc_|sales|teach|gossip|pitch|offer|bargain|haggle"),
)
MOOD_NAMES = dict((k, t) for k, t, _ in MOODS) | {"other": "Everything else"}
_MOOD_RE = [(k, re.compile(r)) for k, _, r in MOODS]


def mood(event):
    """The mood of a line from its event name ("other" when no word fits)."""
    e = event.lower()[4:]   # (after "vox_")
    for k, rx in _MOOD_RE:
        if rx.search(e):
            return k
    return "other"


def label(event):
    """A line's name in plainer words: "vox_react_laugh_mild_gigA" -> "React, laugh, mild, gig"."""
    e = re.sub(r"[A-Z]$", "", event[4:]) if event[-1:].isupper() else event[4:]
    words = [w for w in e.lower().split("_") if w]
    return (", ".join(words) or event).capitalize()[:80]


# ---- the two checksums, table-driven (the same results as ccscan.crc24 and ccscan.crc32_mpeg2)
_T24 = []
for _n in range(256):
    _c = _n << 16
    for _ in range(8):
        _c = (_c << 1) ^ 0x1864CFB if _c & 0x800000 else _c << 1
    _T24.append(_c & 0xFFFFFF)
_T32 = []
for _n in range(256):
    _c = _n << 24
    for _ in range(8):
        _c = ((_c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if _c & 0x80000000 else (_c << 1) & 0xFFFFFFFF
    _T32.append(_c)


def _crc24(data, crc=0xB704CE):
    for b in data:
        crc = ((crc << 8) & 0xFFFFFF) ^ _T24[((crc >> 16) ^ b) & 0xFF]
    return crc


def _crc32(data, crc=0xFFFFFFFF):
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _T32[((crc >> 24) ^ b) & 0xFF]
    return crc


def line_key(name):
    """(instance, second instance) of a voice line called `name` (lower-cased first, as the game does)."""
    s = name.lower().encode("ascii", "replace")
    return 0xFF000000 | _crc24(s), _crc32(s)


# ---- reading
def _res_dirs(voice_paths):
    """Each pack's Res folder, from its Voice packages' paths (...\\TSData\\Res\\Sound\\Voice1.package)."""
    out = []
    for p in voice_paths:
        d = os.path.dirname(os.path.dirname(p))
        if d not in out:
            out.append(d)
    return out


def _anim_packages(res_dirs):
    out = []
    for d in res_dirs:
        for sub in ("Sims3D", "3D"):
            folder = os.path.join(d, sub)
            try:
                out += sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".package"))
            except OSError:
                pass
    return out


def _sig(paths):
    out = []
    for p in sorted(set(paths)):
        try:
            out.append([p, os.path.getsize(p), int(os.path.getmtime(p))])
        except OSError:
            pass
    return out


def _events(anim_pkgs, progress=None):
    import face3d
    found = set()
    for n, p in enumerate(anim_pkgs):
        if progress:
            progress(n / max(1, len(anim_pkgs)))
        try:
            entries = [e for e in face3d._package_index(p) if e[0] == T_ANIM]
            if not entries:
                continue
            total = os.path.getsize(p)
            with safefile.open_shared(p) as fh:
                for t, g, i, i2, off, size, comp in entries:
                    try:
                        data = face3d._read_from(fh, off, size, comp, None, total)
                    except (OSError, ValueError, struct.error, IndexError):
                        continue
                    if b"vox_" in data:
                        found.update(m.group().decode("ascii") for m in EVENT.finditer(data))
        except (OSError, ValueError, struct.error):
            continue
    return found


def _hit_lists(voice_sets):
    """{(inst, inst2): [[set key, clip instance as 8 hex digits], ...]} from the voice sets' packages, later packs
    over earlier ones (the order the sets come in), each clip found in the sets' clips."""
    import face3d
    where = {}
    for st in voice_sets:
        for inst, _ in st["clips"]:
            where.setdefault(inst, st["key"])
    hits = {}
    for st in voice_sets:
        p = st["path"]
        try:
            entries = [e for e in face3d._package_index(p) if e[0] == T_HITS]
            total = os.path.getsize(p)
            with safefile.open_shared(p) as fh:
                for t, g, i, i2, off, size, comp in entries:
                    try:
                        d = face3d._read_from(fh, off, size, comp, 4096, total)
                    except (OSError, ValueError, struct.error, IndexError):
                        continue
                    if len(d) < 8:
                        continue
                    count = struct.unpack_from("<I", d, 4)[0]
                    if not 0 < count <= 64 or len(d) < 8 + 8 * count:
                        continue
                    clips = []
                    for k in range(count):
                        a, b = struct.unpack_from("<II", d, 8 + 8 * k)
                        for c in (a, b):
                            key = where.get("%08x" % c)
                            if key:
                                clips.append([key, "%08x" % c])
                                break
                    if clips:
                        hits[(i, i2)] = clips
        except (OSError, ValueError, struct.error):
            continue
    return hits


def build(voice_sets, progress=None):
    """The voice index: {"v", "sig", "lines": {code: [[event, mood, [[set, inst], ...]], ...]}}."""
    paths = [st["path"] for st in voice_sets]
    anims = _anim_packages(_res_dirs(paths))
    events = _events(anims, (lambda f: progress(0.8 * f)) if progress else None)
    if progress:
        progress(0.8)
    hits = _hit_lists(voice_sets)
    lines = {c: [] for c in CODES}
    seen = set()
    for ev in sorted(events, key=str.lower):
        stem = ev.lower().encode("ascii", "replace") + b"_"
        c24, c32 = _crc24(stem), _crc32(stem)
        for code in CODES:
            s = code.encode()
            key = (0xFF000000 | _crc24(s, c24), _crc32(s, c32))
            if key in hits and key not in seen:
                seen.add(key)
                lines[code].append([ev, mood(ev), hits[key]])
    if progress:
        progress(1.0)
    return {"v": INDEX_VERSION, "sig": _sig(paths + anims), "lines": lines}


_kept = {"path": None, "index": None, "lock": threading.Lock()}


def index(voice_sets, folder, progress=None):
    """The voice index, kept as voices.json in `folder` and made again when a pack's files change."""
    path = os.path.join(folder, "voices.json")
    paths = [st["path"] for st in voice_sets]
    with _kept["lock"]:
        have = _kept["index"] if _kept["path"] == path else None
        if have is None and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    have = json.load(f)
            except (OSError, ValueError):
                have = None
        if isinstance(have, dict) and have.get("v") == INDEX_VERSION and \
                have.get("sig") == _sig(paths + _anim_packages(_res_dirs(paths))):
            _kept.update(path=path, index=have)
            return have
        built = build(voice_sets, progress)
        try:
            os.makedirs(folder, exist_ok=True)
            safefile.write_json(path, built)
        except OSError:
            pass   # (kept in memory for this run)
        _kept.update(path=path, index=built)
        return built


def speaker(age, sex, voice_type=None, species=None, ghost=False):
    """The game's speaker code for a Sim, as the game builds it (Legacy's sound event modifier, read from the running
    program on 10 Dec 2026; VOICES.md "How the game picks"): babies "b", toddlers "p"; otherwise an age letter (c
    child, t teen and University students, a adult, e elder; n pet), a sex letter (f, m; pets d large dog, l small
    dog, k cat) and a voice letter: g for ghosts, a for pets, students, children, teens and elders, and for adults
    "a" plus Voice Type mod 2 (even A, odd B). age as the tracker names it ("Young Adult" for students)."""
    tail = "g" if ghost else "a"
    if species:
        kind = {"large dog": "d", "small dog": "l", "cat": "k"}.get(str(species).lower())
        return "n%s%s" % (kind, tail) if kind else None
    sex = "f" if sex == "f" else "m"
    if age == "Baby":
        return "b"
    if age == "Toddler":
        return "p"
    if age == "Child":
        return "c" + tail
    if age in ("Teen", "Young Adult"):
        return "t%s%s" % (sex, tail)
    if age == "Elder":
        return "e%s%s" % (sex, tail)
    if not ghost and isinstance(voice_type, int) and not isinstance(voice_type, bool):
        tail = "a" if voice_type % 2 == 0 else "b"
    return "a%s%s" % (sex, tail)


# ---- a Sim talking for a while: clips of one mood one after another, as the page's sound "voice:<code>:<mood>:<secs>:<seed>"
SOURCE = re.compile(r"voice:([a-z]{1,3}):([a-z]{2,10}):([0-9]{1,2}):([0-9]{1,9})")
RATE = 32000
MAX_RUN = 60


def lines_for(idx, code, mood_key=None):
    """The index's lines for one speaker (and one mood: "any" for all of them)."""
    got = (idx.get("lines") or {}).get(code) or []
    return [l for l in got if mood_key in (None, "any") or l[1] == mood_key]


def run(sets, idx, code, mood_key, secs, seed):
    """A WAV of `secs` seconds (1-60) of one speaker's lines in one mood, picked at random from `seed` as the game
    picks (a line, then one of its clips), never the same clip twice running, with short pauses between."""
    import random
    from studio import sound
    import face3d
    if code not in CODES or (mood_key not in MOOD_NAMES and mood_key != "any") or not 1 <= secs <= MAX_RUN:
        raise sound.SoundError("that voice isn't one the tracker knows")
    pool = lines_for(idx, code, mood_key)
    if not pool:
        raise sound.SoundError("the game has no lines like that for this voice")
    by_key = {st["key"]: st for st in sets}
    rnd = random.Random(seed)
    want, out, last, tries = secs * RATE, bytearray(), None, 0
    while len(out) // 2 < want and tries < 200:
        tries += 1
        line = rnd.choice(pool)
        clip = rnd.choice(line[2])
        if clip == last and (len(pool) > 1 or len(line[2]) > 1):
            continue
        st = by_key.get(clip[0])
        at = st and st["where"].get(clip[1])
        if not at:
            continue
        try:
            pcm, rate, ch = sound.decode_spx(face3d.read_res(st["path"], *at))
        except (sound.SoundError, OSError, ValueError, struct.error, IndexError):
            continue
        if rate != RATE or ch != 1 or not pcm:
            continue
        last = clip
        if out:
            out += bytes(2 * int(RATE * rnd.uniform(0.15, 0.45)))
        out += pcm
    if not out:
        raise sound.SoundError("the game's voice files couldn't be read")
    return sound._wav(bytes(out[:want * 2]), RATE)
