"""Sims 2 Tracker Studio: the game's sounds, decoded for the page (step 9).

The game keeps every sound as resource 0x2026960B in its Sound packages (Res/Sound and each pack's), in one of three
formats (research note studio-step9-research.md):
- MP3: the radio stations' and Buy/Build/Create-a-Sim music; sent as it is (the browser plays MP3).
- XA: sound effects. Maxis XA: a 24-byte header ("XA", the decoded size, then a WAVEFORMATEX: format 1, channels,
  sample rate, byte rate, block align, bits) and EA's ADPCM: blocks of 15 bytes (mono) or 30 (stereo), each a header
  byte (high nibble: the predictor pair from EA_TABLE; low nibble + 8: the shift) and 28 four-bit samples. Described
  by Valery V. Anisimovsky's 2002 notes (Mod The Sims wiki, "XA"); decoded here, ours.
- SPX1: the Sims' voices. Speex (ultra-wideband, 32,000 samples a second) in Maxis' wrapper: "SPX1", a version byte,
  the decoded size (32-bit), the Speex mode (32-bit, 2 = ultra-wideband), the samples in a frame (16-bit, 640), then
  frames, each one byte of length and that many bytes of Speex packet (as lingeringwillx's ts2-speex decoder reads
  them, Mod The Sims, 2024). Decoded with the Speex library itself (libspeex 1.2.1, BSD licence, MSYS2's 64-bit
  build, checked against MSYS2's SHA-256: studio/vendor/).
Everything comes out as 16-bit PCM in a WAV for the page. Nothing here writes to the game.
"""
import ctypes
import io
import os
import re
import struct
import array
import threading
import wave

import safefile
from winwords import why

HERE = os.path.dirname(os.path.abspath(__file__))
SPEEX_DLL = os.path.join(HERE, "vendor", "libspeex-1.dll")
SPEEX_SHA256 = "70517dd82e962c0956f0e8d3bb700cd7ecc62b8c08741b35d71f2e95d601621d"   # (as checked when it was added)

EA_TABLE = (0, 240, 460, 392, 0, 0, -208, -220, 0, 1, 3, 4, 7, 8, 10, 11, 0, -1, -3, -4)


MAX_SECONDS = 600   # (the longest sound decoded: a damaged clip can't make more than this, whatever it claims)


class SoundError(ValueError):
    """A sound that can't be decoded (its reason is shown to the player)."""


def kind(data):
    """'mp3', 'xa', 'spx' or None."""
    if data[:4] == b"SPX1":
        return "spx"
    if data[:2] == b"XA" and len(data) >= 24:
        return "xa"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    return None


def _wav(pcm, rate, channels=1):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return out.getvalue()


def decode_xa(data):
    """(16-bit PCM bytes, sample rate, channels) of a Maxis XA sound."""
    if kind(data) != "xa":
        raise SoundError("it isn't an XA sound")
    out_size, tag, channels, rate = struct.unpack_from("<IHHI", data, 4)
    if channels not in (1, 2) or not 4000 <= rate <= 96000:
        raise SoundError("its header isn't one the tracker knows")
    block = 15 * channels
    hist = [[0, 0] for _ in range(channels)]   # (current, previous) per channel, carried from block to block
    samples = array.array("h")
    most = min(out_size // 2 if out_size else 1 << 62, MAX_SECONDS * rate * channels)
    for at in range(24, len(data) - block + 1, block):
        if len(samples) >= most:
            break
        b = data[at:at + block]
        coef = []
        for c in range(channels):
            h = b[c]
            coef.append((EA_TABLE[h >> 4], EA_TABLE[(h >> 4) + 4], (h & 0x0F) + 8))
        body = b[channels:]
        for i in range(0, len(body), channels):
            for nib in (4, 0):   # (the high nibbles first, then the low)
                for c in range(channels):
                    n = (body[i + c] >> nib) & 0x0F
                    v = ((n << 28) - (1 << 32 if n & 8 else 0)) >> coef[c][2]   # (a signed 32-bit value, shifted)
                    cur, prev = hist[c]
                    s = (v + cur * coef[c][0] + prev * coef[c][1] + 0x80) >> 8
                    s = -32768 if s < -32768 else 32767 if s > 32767 else s
                    hist[c] = [s, cur]
                    samples.append(s)
    del samples[most:]
    if array.array("h", [1]).tobytes() != b"\x01\x00":
        samples.byteswap()   # (WAV is little-endian)
    return samples.tobytes(), rate, channels


_speex = {"lib": None, "lock": threading.RLock(), "why": ""}


def _lib():
    """The Speex library, loaded once after its file is checked against the hash it was added with; None if it can't be."""
    with _speex["lock"]:
        if _speex["lib"] is None and not _speex["why"]:
            import hashlib
            try:
                with open(SPEEX_DLL, "rb") as f:
                    if hashlib.sha256(f.read()).hexdigest() != SPEEX_SHA256:
                        _speex["why"] = "the Speex library in Studio's folder isn't the one it came with"
                        return None
                lib = ctypes.CDLL(SPEEX_DLL)
                lib.speex_lib_get_mode.restype = ctypes.c_void_p
                lib.speex_lib_get_mode.argtypes = [ctypes.c_int]
                lib.speex_decoder_init.restype = ctypes.c_void_p
                lib.speex_decoder_init.argtypes = [ctypes.c_void_p]
                lib.speex_decoder_destroy.argtypes = [ctypes.c_void_p]
                lib.speex_decoder_ctl.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
                lib.speex_bits_init.argtypes = [ctypes.c_void_p]
                lib.speex_bits_destroy.argtypes = [ctypes.c_void_p]
                lib.speex_bits_read_from.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
                lib.speex_decode_int.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int16)]
                lib.speex_decode_int.restype = ctypes.c_int
                _speex["lib"] = lib
            except OSError as e:
                _speex["why"] = "the Speex library couldn't be loaded (%s)" % why(e)
    return _speex["lib"]


def let_go():
    """Unload the Speex library, so its folder can be renamed (an update); it's loaded again when it's next needed."""
    if not _speex["lock"].acquire(timeout=10):
        return
    try:
        lib, _speex["lib"] = _speex["lib"], None
        if lib is not None and os.name == "nt":
            k32 = ctypes.WinDLL("kernel32")
            k32.FreeLibrary.argtypes = (ctypes.c_void_p,)
            k32.FreeLibrary(lib._handle)
    finally:
        _speex["lock"].release()


class _Bits(ctypes.Structure):   # speex_bits.h: SpeexBits
    _fields_ = [("chars", ctypes.c_char_p), ("nbBits", ctypes.c_int), ("charPtr", ctypes.c_int), ("bitPtr", ctypes.c_int),
                ("owner", ctypes.c_int), ("overflow", ctypes.c_int), ("buf_size", ctypes.c_int), ("reserved1", ctypes.c_int),
                ("reserved2", ctypes.c_void_p)]


def decode_spx(data):
    """(16-bit PCM bytes, sample rate, 1) of a Sims 2 voice clip (SPX1)."""
    if kind(data) != "spx" or len(data) < 15:
        raise SoundError("it isn't a voice clip")
    size, mode, per_frame = struct.unpack_from("<IiH", data, 5)
    if mode not in (0, 1, 2) or not 0 < per_frame <= 2048:
        raise SoundError("its header isn't one the tracker knows")
    rate = (8000, 16000, 32000)[mode]
    with _speex["lock"]:   # (one decoder at a time: the library's state isn't shared between threads; nor is it let go of meanwhile)
        lib = _lib()
        if not lib:
            raise SoundError(_speex["why"] or "the Speex library isn't there")
        state = lib.speex_decoder_init(lib.speex_lib_get_mode(mode))
        if not state:
            raise SoundError("the Speex decoder didn't start")
        real = ctypes.c_int(0)   # (the decoder's own frame size, SPEEX_GET_FRAME_SIZE = 3: the buffer is made that big
        lib.speex_decoder_ctl(state, 3, ctypes.byref(real))   # whatever the clip's header says, so it can't write past it)
        if real.value != per_frame or not 0 < real.value <= 2048:
            lib.speex_decoder_destroy(state)
            raise SoundError("its header isn't one the tracker knows")
        bits = _Bits()
        lib.speex_bits_init(ctypes.byref(bits))
        frame = (ctypes.c_int16 * real.value)()
        out = bytearray()
        most = min(size or 1 << 62, MAX_SECONDS * rate * 2)
        try:
            at = 15
            while at < len(data) and len(out) < most:
                n = data[at]
                packet = data[at + 1:at + 1 + n]
                at += 1 + n
                if len(packet) < n:
                    break
                lib.speex_bits_read_from(ctypes.byref(bits), packet, n)
                if lib.speex_decode_int(state, ctypes.byref(bits), frame) != 0:
                    break
                out += bytes(frame)
        finally:
            lib.speex_bits_destroy(ctypes.byref(bits))
            lib.speex_decoder_destroy(state)
    return bytes(out[:most]), rate, 1


def to_wav(data):
    """('audio/mpeg', the MP3 as it is) or ('audio/wav', a WAV) for any of the game's sounds."""
    k = kind(data)
    if k == "mp3":
        return "audio/mpeg", data
    if k == "xa":
        return "audio/wav", _wav(*decode_xa(data))
    if k == "spx":
        return "audio/wav", _wav(*decode_spx(data))
    raise SoundError("it isn't a sound the tracker knows")


# ---------------------------------------------------------------- the game's sound sets
# Every Sound package in every game folder the tracker knows (Base and each pack), each a "set" of clips: its
# 0x2026960B resources, by instance ID, with the format of each (read from its first bytes). Found once (a few
# seconds) and kept with each package's size and time, so it's read again only when one changes.
T_SOUND = 0x2026960B
_SET_WORDS = {"voice": "Voices", "sfx": "Sound effects", "hiphop": "Radio: hip hop", "metal": "Radio: metal", "pop": "Radio: pop",
              "rnb": "Radio: R&B", "salsa": "Radio: salsa", "techno": "Radio: techno", "neighborhood": "Music: the neighbourhood",
              "cas": "Music: Create-a-Sim", "build": "Music: Build mode", "buy": "Music: Buy mode", "splash": "Music: the opening screen",
              "misc": "Other sounds"}
_sets = {"sig": None, "sets": None, "lock": threading.Lock()}


def _pack(path):
    """(code, name) of the pack a Sound package belongs to: ("BASE", "") or ("EP6", "Bon Voyage"), from the folder
    above its TSData (the Legacy Collection's "EP6" or a disc install's "The Sims 2 Bon Voyage")."""
    import discovery
    parts = os.path.normpath(path).split(os.sep)
    i = next((k for k in range(len(parts) - 1, -1, -1) if parts[k].lower() == "tsdata"), None)
    code = (discovery.pack_id(parts[i - 1]) if i else None) or "BASE"
    return code, ("" if code == "BASE" else next((n for c, n, _ in discovery.PACKS if c == code), code))


def _words(base):
    """'Radio: college rock' from 'CollegeRock'."""
    return "Radio: " + re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base).lower()


def sound_sets(packages):
    """[{key, label, kind, count, path, clips, where}] of these Sound packages (paths): each set's clips as
    [[instance as 8 hex digits, kind]], and where each is in its package. key: a short, safe name ("base-voice1")."""
    import face3d   # (the tracker's package reader)
    sig = tuple(sorted((p, os.path.getsize(p), int(os.path.getmtime(p))) for p in packages if os.path.isfile(p)))
    with _sets["lock"]:
        if _sets["sig"] == sig:
            return _sets["sets"]
        out = []
        for p, _, _ in sig:
            base = os.path.splitext(os.path.basename(p))[0]
            clips, where = [], {}
            try:
                total = os.path.getsize(p)
                with safefile.open_shared(p) as fh:
                    for t, g, i, i2, off, size, comp in face3d._package_index(p):
                        if t != T_SOUND or size < 16:
                            continue
                        k = kind(face3d._read_from(fh, off, size, comp, 32, total)[:32])
                        if k and "%08x" % i not in where:
                            clips.append(["%08x" % i, k])
                            where["%08x" % i] = (off, size, comp)
            except (OSError, ValueError, struct.error):
                continue
            if not clips:
                continue
            kinds = [k for _, k in clips]
            kind_most = max(set(kinds), key=kinds.count)
            word = next((w for w in _SET_WORDS if base.lower().startswith(w)), None)
            num = base[len(word):] if word in ("voice", "sfx") else ""
            label = (_SET_WORDS[word] if word else _words(base) if kind_most == "mp3" else base) + (" " + num.upper() if num else "")
            code, pack = _pack(p)
            key = re.sub(r"[^a-z0-9_.-]", "", ("%s-%s" % (code, base)).lower())[:60]
            if any(x["key"] == key for x in out):
                continue   # (the same pack found twice, in two installs)
            out.append({"key": key, "label": label + (" (%s)" % pack if pack else ""),
                        "kind": kind_most, "group": {"voice": "voice", "sfx": "sfx", "misc": "other"}.get(word, "music" if kind_most == "mp3" else "other"), "count": len(clips), "path": p, "clips": clips, "where": where})
        _sets["sig"], _sets["sets"] = sig, out
        return out


def game_sound(sets, key, inst):
    """(content type, bytes) of one clip, decoded for the page."""
    import face3d
    st = next((x for x in sets if x["key"] == key), None)
    at = st and st["where"].get(inst)
    if not at:
        raise SoundError("that sound isn't in the game's files any more")
    return to_wav(face3d.read_res(st["path"], *at))


# ---------------------------------------------------------------- the player's own sounds
# A file (WAV, MP3, OGG, M4A, WebM) or a microphone recording, kept in <data>/studio/sounds by its content's hash and
# listed in sounds.json; checked by its first bytes, never run or opened by anything but the page's audio player.
MAX_OWN = 2_900_000   # (the Studio's request limit, 4 MB, carries about 3 MB once base64-encoded)
OWN_TYPES = (("wav", "audio/wav", lambda d: d[:4] == b"RIFF" and d[8:12] == b"WAVE"),
             ("mp3", "audio/mpeg", lambda d: d[:3] == b"ID3" or (d[0] == 0xFF and d[1] & 0xE0 == 0xE0)),
             ("ogg", "audio/ogg", lambda d: d[:4] == b"OggS"),
             ("m4a", "audio/mp4", lambda d: d[4:8] == b"ftyp"),
             ("webm", "audio/webm", lambda d: d[:4] == bytes((0x1A, 0x45, 0xDF, 0xA3))))
