"""(0.76) The player's songs into the game's stations: studio.gamemusic.check_song and MadeFolder.save_song/undo.
Temporary folders only; the songs are made here (silent MP3 frames, a WAV of silence)."""
import json
import os
import random
import shutil
import struct
import tempfile
import unittest

import helpers  # noqa: F401  (puts the repo on the path)
from studio import dbpf_write, gamemusic


def mp3(seconds=3, bitrate_index=9, sr_index=0, header=0xFFFB, tags=b""):
    """Silent MPEG-1 Layer III frames (128 kbps, 44.1 kHz unless told otherwise)."""
    rate = (44100, 48000, 32000, 0)[sr_index]
    br = gamemusic._BITRATES[bitrate_index] if bitrate_index not in (0, 15) else 128
    size = 144000 * br // (rate or 44100)
    h = struct.pack(">HBB", header, (bitrate_index << 4) | (sr_index << 2), 0x44)
    n = int(seconds * 44100 / 1152) + 1
    return tags + (h + bytes(size - 4)) * n


def wav(seconds=2, rate=44100, channels=2, bits=16):
    data = bytes(int(seconds * rate) * channels * bits // 8)
    fmt = struct.pack("<HHIIHH", 1, channels, rate, rate * channels * bits // 8, channels * bits // 8, bits)
    body = b"WAVE" + b"fmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(data)) + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


class CheckSong(unittest.TestCase):
    def test_the_game_s_kinds_pass(self):
        self.assertEqual(gamemusic.check_song(mp3())[0], "mp3")
        self.assertAlmostEqual(gamemusic.check_song(mp3(3))[1], 3, delta=0.1)
        self.assertEqual(gamemusic.check_song(wav())[0], "wav")
        self.assertAlmostEqual(gamemusic.check_song(wav(2))[1], 2, delta=0.01)
        self.assertEqual(gamemusic.check_song(wav(channels=1))[0], "wav")

    def test_tags_pass(self):
        id3 = b"ID3\x03\x00\x00\x00\x00\x00\x14" + bytes(20)
        self.assertEqual(gamemusic.check_song(mp3(tags=id3))[0], "mp3")
        self.assertEqual(gamemusic.check_song(mp3() + b"TAG" + bytes(125))[0], "mp3")
        ape = b"APETAGEX" + struct.pack("<IIII", 2000, 32, 0, 0) + bytes(8)
        self.assertEqual(gamemusic.check_song(mp3() + ape + b"TAG" + bytes(125))[0], "mp3")

    def test_variable_bit_rate_passes(self):
        self.assertEqual(gamemusic.check_song(mp3(1, 9) + mp3(1, 14) + mp3(1, 1))[0], "mp3")

    def refused(self, raw, words):
        with self.assertRaises(gamemusic.SongError) as c:
            gamemusic.check_song(raw)
        self.assertIn(words, str(c.exception))

    def test_what_the_game_can_t_play_is_refused(self):
        self.refused(mp3(bitrate_index=0), "free-format")
        self.refused(mp3(sr_index=1), "44.1 kHz")
        self.refused(mp3(header=0xFFF3), "MPEG-1 Layer III")          # MPEG-2
        self.refused(mp3(header=0xFFFD), "MPEG-1 Layer III")          # Layer II
        self.refused(wav(rate=48000), "44.1 kHz")
        self.refused(wav(bits=8), "16-bit")
        self.refused(b"OggS" + bytes(5000), "isn't an MP3")
        self.refused(b"RIFX" + wav()[4:], "isn't a WAV")
        self.refused(bytes(10), "isn't a song")
        self.refused(mp3(0.5), "shorter than a second")

    def test_damage_is_refused(self):
        good = mp3(3)
        self.refused(good[:-10], "part of the way")
        self.refused(good[:2000] + b"junk" + good[2000:], "damaged or unusual")
        w = wav()
        self.refused(w[:-2], "size doesn't match")
        self.refused(w[:4] + struct.pack("<I", len(w) - 8) + w[8:40] + struct.pack("<I", 10 ** 9) + w[44:], "goes past its end")

    def test_random_damage_never_crashes(self):
        rnd = random.Random(7)
        for base in (mp3(2), wav(1), mp3(2, tags=b"ID3\x03\x00\x00\x00\x00\x00\x14" + bytes(20))):
            for _ in range(300):
                raw = bytearray(base)
                for _ in range(rnd.randint(1, 4)):
                    raw[rnd.randrange(len(raw))] = rnd.randrange(256)
                if rnd.random() < 0.3:
                    raw = raw[:rnd.randrange(len(raw))]
                try:
                    gamemusic.check_song(bytes(raw))
                except gamemusic.SongError:
                    pass

    def test_too_long_is_refused(self):
        self.refused(mp3(15 * 60 + 5, bitrate_index=1), "longer than 15 minutes")


class SaveSong(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.user = os.path.join(self.tmp, "The Sims 2")
        for d in ("Downloads", "Music/pop", "Music/jazz", "Music/cas"):
            os.makedirs(os.path.join(self.user, d))
        with open(os.path.join(self.user, "Music", "pop", "settings"), "wb") as f:
            f.write(b"game's own")
        self.data = os.path.join(self.tmp, "data")
        self.open = False
        self.made = dbpf_write.MadeFolder(os.path.join(self.user, "Downloads"), self.data, lambda: self.open)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_saved_recorded_and_undone(self):
        raw = mp3(3)
        rec = self.made.save_song("Sims 2 Tracker My song.mp3", raw, "pop")
        final = os.path.join(self.user, "Music", "pop", "Sims 2 Tracker My song.mp3")
        with open(final, "rb") as f:
            self.assertEqual(f.read(), raw)
        self.assertEqual((rec["state"], rec["place"], rec["station"]), ("saved", "music", "pop"))
        self.assertEqual(sorted(os.listdir(os.path.dirname(final))), ["Sims 2 Tracker My song.mp3", "settings"])
        with open(os.path.join(self.data, "made", "manifest.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["made"][0]["file"], "Sims 2 Tracker My song.mp3")
        self.assertEqual(self.made.manifest()["made"][0]["station"], "pop")   # (a music record reads back as good)
        with self.assertRaises(dbpf_write.Refused):                            # (not as a package in Downloads)
            self.made.undo("Sims 2 Tracker My song.mp3")
        self.made.undo("Sims 2 Tracker My song.mp3", "music")
        self.assertFalse(os.path.exists(final))
        kept = self.made.manifest()["made"][0]["undone"]["kept"]
        with open(os.path.join(self.data, "made", kept), "rb") as f:
            self.assertEqual(f.read(), raw)
        with open(os.path.join(self.user, "Music", "pop", "settings"), "rb") as f:
            self.assertEqual(f.read(), b"game's own")   # (the game's own file is never touched)

    def test_the_same_song_in_two_stations_is_undone_from_the_one_chosen(self):
        """(end plan 1.4) Undo took the newest record with the name, whichever station it was in."""
        self.made.save_song("Sims 2 Tracker Foo.mp3", mp3(), "pop")
        self.made.save_song("Sims 2 Tracker Foo.mp3", mp3(), "jazz")
        self.made.undo("Sims 2 Tracker Foo.mp3", "music", "pop")
        self.assertFalse(os.path.exists(os.path.join(self.user, "Music", "pop", "Sims 2 Tracker Foo.mp3")))
        self.assertTrue(os.path.exists(os.path.join(self.user, "Music", "jazz", "Sims 2 Tracker Foo.mp3")))

    def test_a_song_taken_out_by_hand_leaves_the_list(self):
        """(end plan 1.4) A file already gone is recorded as undone ("gone") instead of refusing for ever."""
        self.made.save_song("Sims 2 Tracker Gone.mp3", mp3(), "pop")
        os.remove(os.path.join(self.user, "Music", "pop", "Sims 2 Tracker Gone.mp3"))
        rec = self.made.undo("Sims 2 Tracker Gone.mp3", "music")
        self.assertTrue(rec["undone"]["gone"])
        self.assertTrue(self.made.manifest()["made"][0]["undone"]["gone"])

    def test_a_wav_too(self):
        self.made.save_song("Sims 2 Tracker Quiet.wav", wav(), "jazz")
        self.assertTrue(os.path.isfile(os.path.join(self.user, "Music", "jazz", "Sims 2 Tracker Quiet.wav")))

    def refused(self, words, *args):
        with self.assertRaises(dbpf_write.Refused) as c:
            self.made.save_song(*args)
        self.assertIn(words, str(c.exception))

    def test_refusals(self):
        self.refused("no station", "Sims 2 Tracker A.mp3", mp3(), "rock")               # (no folder the game made)
        self.refused("no station", "Sims 2 Tracker A.mp3", mp3(), "../pop")
        self.refused("file name", "..\\A.mp3", mp3(), "pop")
        self.refused("file name", "A.package", mp3(), "pop")
        self.refused("file name", "con.mp3", mp3(), "pop")
        self.refused("must end .wav", "Sims 2 Tracker A.mp3", wav(), "pop")
        self.refused("free-format", "Sims 2 Tracker A.mp3", mp3(bitrate_index=0), "pop")
        self.open = True
        self.refused("The Sims 2 is open", "Sims 2 Tracker A.mp3", mp3(), "pop")
        self.open = False
        with open(os.path.join(self.user, "Music", "pop", "Sims 2 Tracker B.mp3"), "wb") as f:
            f.write(b"theirs")
        self.refused("never replaces", "Sims 2 Tracker B.mp3", mp3(), "pop")
        with open(os.path.join(self.user, "Music", "pop", "Sims 2 Tracker B.mp3"), "rb") as f:
            self.assertEqual(f.read(), b"theirs")
        self.assertEqual(self.made.manifest()["made"], [])
        self.assertEqual(sorted(os.listdir(os.path.join(self.user, "Music", "pop"))), ["Sims 2 Tracker B.mp3", "settings"])

    def test_undo_leaves_a_changed_song_alone(self):
        self.made.save_song("Sims 2 Tracker C.mp3", mp3(), "pop")
        path = os.path.join(self.user, "Music", "pop", "Sims 2 Tracker C.mp3")
        with open(path, "ab") as f:
            f.write(b"x")
        with self.assertRaises(dbpf_write.Refused):
            self.made.undo("Sims 2 Tracker C.mp3", "music")
        self.assertTrue(os.path.isfile(path))

    def test_bad_music_records_damage_the_manifest(self):
        self.made.save_song("Sims 2 Tracker D.mp3", mp3(), "pop")
        path = os.path.join(self.data, "made", "manifest.json")
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        for bad in ({"station": "../x"}, {"station": None}, {"file": "..\\D.mp3"}, {"file": "D.package"}):
            m2 = json.loads(json.dumps(m))
            m2["made"][0].update(bad)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(m2, f)
            with self.assertRaises(dbpf_write.Refused):
                self.made.manifest()

    def test_packages_can_t_go_to_music(self):
        with self.assertRaises(dbpf_write.Refused):
            self.made.save("x", b"", None, place="music")

    def test_stations_listed_in_order(self):
        self.assertEqual(gamemusic.stations(os.path.join(self.user, "Music")),
                         [("pop", "Pop"), ("jazz", "Jazz"), ("cas", "Create-a-Sim")])
        self.assertEqual(gamemusic.stations(os.path.join(self.tmp, "nowhere")), [])


if __name__ == "__main__":
    unittest.main()
