"""(8.47, OUTSTANDING 37) A video the window can't read, converted by Windows (studio/videoconvert.py) and the server's part of it
(server_parts/convert.py). Windows' converter itself is a stand-in here."""
import base64
import io
import os
import unittest
from unittest import mock

from helpers import TempCase

try:
    from studio import studio_server, videoconvert
except ImportError:   # (a copy without Studio)
    videoconvert = None


class Proc:
    def __init__(self, target, lines, write=5000):
        self.stdout, self._target, self._write, self.killed = io.StringIO("\n".join(lines) + "\n"), target, write, False

    def wait(self):
        if self._write:
            with open(self._target, "wb") as f:
                f.write(bytes(self._write))

    def kill(self):
        self.killed = True


@unittest.skipIf(videoconvert is None, "Studio isn't part of this copy")
class Convert(TempCase):
    def job(self, *lines, write=5000):
        target = os.path.join(self.tmp, "out.mp4")
        env = {}

        def start(cmd, **kw):
            env.update(kw["env"])
            return Proc(target, lines, write)
        j = videoconvert.Job(os.path.join(self.tmp, "in.wmv"), target, start)
        j.wait(5)
        return j, env, target

    def test_what_windows_says(self):
        j, env, target = self.job("PCT 12", "PCT 80", "DONE")
        self.assertEqual((j.state, j.pct), ("done", 100))
        self.assertTrue(env["S2T_VIDEO_FROM"].endswith("in.wmv") and env["S2T_VIDEO_TO"] == target, "the paths go in the environment, never the script")
        j, _, target = self.job("CANT CodecNotFound")
        self.assertEqual(j.state, "failed")
        self.assertIn("Microsoft Store", j.why)
        self.assertFalse(os.path.exists(target), "nothing half made left behind")
        for lines, write in ((("FAIL odd",), 5000), (("DONE",), 0), ((), 5000)):
            self.assertEqual(self.job(*lines, write=write)[0].state, "failed")
        with mock.patch.object(videoconvert.threading.Thread, "start"):
            j = videoconvert.Job("a", os.path.join(self.tmp, "x"), None)
        j.stop()
        j._start = lambda *a, **k: Proc(j.target, ["DONE"])
        j._run()
        self.assertEqual(j.state, "stopped")

    def test_the_servers_part(self):
        class Sc:
            root = os.path.join(self.tmp, "studio")
        b, sc = lambda d: base64.b64encode(d).decode(), Sc()
        ask = lambda **k: studio_server.video_convert(sc, k)
        made = []

        class Job:
            def __init__(self, source, target):
                self.source, self.target, self.pct, self.state, self.why = source, target, 50, "busy", ""
                made.append(self)

            def stop(self):
                self.state = "stopped"

            def wait(self, seconds=None):
                pass
        with mock.patch.object(videoconvert, "Job", Job):
            self.assertIn("isn't a kind", ask(op="start", name="a.exe", size=4, data=b(b"abcd"))["error"])
            self.assertIn("over 4 GB", ask(op="start", name="a.mov", size=5 * 10**9, data=b(b"abcd"))["error"])
            got = ask(op="start", name="../../holiday.avi", size=20, data=b(b"\0\0\0\x14ftypisom"))
            self.assertEqual(got["at"], 12)
            for bad in ({"op": "add", "at": 3, "data": b(b"x")}, {"op": "add", "at": 12, "data": b(b"x" * 9)}, {"op": "go"}, {"op": "what"}):
                with self.assertRaises(studio_server.Bad, msg=str(bad)):
                    ask(id=got["id"], **bad)
            with self.assertRaises(studio_server.Bad):
                ask(op="add", id="0" * 16, at=12, data=b(b"x"))
            ask(op="add", id=got["id"], at=12, data=b(b"12345678"))
            ask(op="go", id=got["id"])
            self.assertEqual((os.path.dirname(made[0].source), os.path.splitext(made[0].source)[1]), (os.path.join(Sc.root, "convert"), ".mp4"), "named by what it holds")
            state = lambda i: studio_server.video_convert_state({"id": [i]})
            self.assertEqual((state(got["id"])["state"], state("x")["state"]), ("busy", "gone"))
            ask(op="stop", id=got["id"])
            self.assertEqual((made[0].state, os.listdir(os.path.join(Sc.root, "convert"))), ("stopped", []))
            self.assertEqual(state(got["id"])["state"], "gone")


if __name__ == "__main__":
    unittest.main()
