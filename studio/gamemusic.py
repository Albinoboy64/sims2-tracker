"""Sims 2 Tracker Studio: the player's own songs put into the game's radio stations (0.76).

The game keeps its music in the user folder's Music\\<station> folders (Legacy: Music\\pop, Music\\jazz and so on,
each with a `settings` file the game writes). A song file the player puts in a station's folder is offered by the
game on that station and listed with the station's songs in its Options, Audio (seen in the Legacy game, 10 Dec). The game's own
music is MP3 at 44.1 kHz, 128 kbps; free-format MP3s aren't played, and PCM WAV at 44.1 kHz is.

check_song reads a song whole and lets through only what the game's own music is like:
- MP3: MPEG-1 Layer III frames from the first byte after any ID3v2 tag to the end, every frame at 44.1 kHz with a
  standard bit rate (a variable bit rate is fine, free format isn't), the frames back to back, and nothing after
  them but an ID3v1 or APE tag;
- WAV: RIFF/WAVE with one PCM format chunk (16-bit, mono or stereo, 44.1 kHz) and one data chunk, every chunk
  inside the file.
At least 1 second and at most 15 minutes. Nothing here writes anything; MadeFolder.save_song does, with the same
temporary name, read back, record and Undo as every file the tracker makes.
"""
import re
import struct

MAX_SONG = 60_000_000          # (15 minutes at 320 kbps is 36 MB; a 10-minute WAV is 106 MB, so long WAVs are refused)
MIN_SECONDS, MAX_SECONDS = 1, 15 * 60
RATE = 44100

# The game's stations as the Legacy user folder has them, with the names its Music options show. Only these folders
# are offered, and only when the game made them (the tracker never makes a station).
STATIONS = (
    ("pop", "Pop"), ("rnb", "R&B"), ("hiphop", "Hip hop"), ("rock", "Rock"), ("collegerock", "College rock"),
    ("indiewave", "Indie wave"), ("newwave", "New wave"), ("metal", "Metal"), ("techno", "Techno"),
    ("housemix", "House mix"), ("jambands", "Jam bands"), ("country", "Country"), ("classical", "Classical"),
    ("jazz", "Jazz"), ("bigband", "Big band"), ("oldies", "Oldies"), ("reggae", "Reggae"), ("salsa", "Salsa"),
    ("latin", "Latin"), ("surf", "Surf"), ("world", "World"), ("newage", "New age"), ("kids", "Kids"),
    ("cas", "Create-a-Sim"), ("buy", "Buy mode"), ("build", "Build mode"), ("nhood", "Neighbourhood"),
    ("shopping", "Shopping"))
STATION = re.compile(r"[a-z]{2,20}")

_BITRATES = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)   # MPEG-1 Layer III, kbit/s


class SongError(ValueError):
    """Why the song can't go into the game (shown after "Couldn't put it in the game: ")."""


def _mp3(raw):
    o = 0
    if raw[:3] == b"ID3":
        if len(raw) < 10 or raw[3] not in (2, 3, 4) or any(b & 0x80 for b in raw[6:10]):
            raise SongError("its ID3 tag is damaged")
        size = (raw[6] << 21) | (raw[7] << 14) | (raw[8] << 7) | raw[9]
        o = 10 + size + (10 if raw[5] & 0x10 else 0)
        if o >= len(raw):
            raise SongError("it has a tag but no sound")
    end = len(raw)
    if end - o >= 128 and raw[end - 128:end - 125] == b"TAG":      # ID3v1 at the very end
        end -= 128
    if end - o >= 32 and raw[end - 32:end - 24] == b"APETAGEX":     # an APEv2 footer before it
        tag_size = struct.unpack_from("<I", raw, end - 20)[0]
        has_header = struct.unpack_from("<I", raw, end - 12)[0] & 0x80000000
        end -= tag_size + (32 if has_header else 0)
        if end <= o:
            raise SongError("its APE tag is damaged")
    frames, samples = 0, 0
    while o < end:
        if end - o < 4:
            raise SongError("it ends part of the way through a piece of sound")
        h = struct.unpack_from(">I", raw, o)[0]
        if h >> 21 != 0x7FF:
            raise SongError("it has damaged or unusual data between its pieces of sound" if frames else
                            "it isn't an MP3 the game can play")
        version, layer, br, sr, pad = (h >> 19) & 3, (h >> 17) & 3, (h >> 12) & 15, (h >> 10) & 3, (h >> 9) & 1
        if version != 3 or layer != 1:
            raise SongError("it isn't MPEG-1 Layer III, the kind of MP3 the game's own music is")
        if br == 0:
            raise SongError("it's a free-format MP3, which the game can't play")
        if br == 15 or sr == 3:
            raise SongError("it has damaged pieces of sound in it")
        if sr != 0:
            raise SongError("its sample rate isn't 44.1 kHz, the game's own")
        size = 144000 * _BITRATES[br] // RATE + pad
        if o + size > end:
            raise SongError("it ends part of the way through a piece of sound")
        o += size
        frames += 1
        samples += 1152
    if not frames:
        raise SongError("it has no sound in it")
    return samples / RATE


def _wav(raw):
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise SongError("it isn't a WAV the game can play")
    if struct.unpack_from("<I", raw, 4)[0] + 8 != len(raw):
        raise SongError("its size doesn't match what it says")
    o, fmt, data = 12, None, None
    while o < len(raw):
        if len(raw) - o < 8:
            raise SongError("it ends part of the way through a chunk")
        cid, size = raw[o:o + 4], struct.unpack_from("<I", raw, o + 4)[0]
        if o + 8 + size > len(raw):
            raise SongError("a chunk in it goes past its end")
        if cid == b"fmt ":
            if fmt is not None or size < 16:
                raise SongError("its format is damaged")
            fmt = struct.unpack_from("<HHIIHH", raw, o + 8)
        elif cid == b"data":
            if data is not None:
                raise SongError("it has more than one block of sound")
            data = size
        o += 8 + size + (size & 1)
    if fmt is None or data is None:
        raise SongError("it has no sound in it")
    tag, channels, rate, byte_rate, align, bits = fmt
    if tag != 1 or bits != 16 or channels not in (1, 2):
        raise SongError("it isn't plain 16-bit WAV sound, the kind the game plays")
    if rate != RATE:
        raise SongError("its sample rate isn't 44.1 kHz, the game's own")
    if align != channels * 2 or byte_rate != RATE * align or data % align:
        raise SongError("its format is damaged")
    return data / byte_rate


def check_song(raw):
    """(kind 'mp3' or 'wav', length in seconds) of a song the game can play; SongError otherwise."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) < 16:
        raise SongError("it isn't a song")
    if len(raw) > MAX_SONG:
        raise SongError("it's bigger than 60 MB")
    if raw[:4] in (b"RIFX", b"RF64", b"BW64"):   # (big-endian and 64-bit WAVs: not the kind the game plays)
        raise SongError("it isn't a WAV the game can play")
    if raw[:4] == b"RIFF":
        kind, seconds = "wav", _wav(raw)
    else:
        kind, seconds = "mp3", _mp3(raw)
    if seconds < MIN_SECONDS:
        raise SongError("it's shorter than a second")
    if seconds > MAX_SECONDS:
        raise SongError("it's longer than 15 minutes")
    return kind, seconds


def stations(music_folder):
    """[(folder, name)] of the stations whose folders the game made in `music_folder`, in the list's order."""
    import os
    try:
        have = {n.lower() for n in os.listdir(music_folder) if os.path.isdir(os.path.join(music_folder, n))}
    except OSError:
        return []
    return [(k, t) for k, t in STATIONS if k in have]
