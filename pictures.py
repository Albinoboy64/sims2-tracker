r"""Album photos and life-stage portraits as files (audit D1, 6.98).

They used to be kept inside tracker.db, where they were most of its size, and every daily copy of the database
repeated all of them. Now each image is a file in data\pictures\, named by the SHA-256 of its bytes, and the
database keeps only that name. The same image is stored once however many versions of a neighbourhood use it,
and a file never changes once written, so a daily copy of the database still finds its pictures.

Nothing here deletes a picture: a file nobody refers to any more just stays (they're small)."""
import hashlib
import os
import re
import threading

import safefile

NAME_RE = re.compile(r"[0-9a-f]{64}\.jpg")


class PictureStore:
    def __init__(self, folder):
        self.folder = folder
        self._made = set()   # sub-folders known to exist (skips a makedirs per picture)
        self._locks = [threading.Lock() for _ in range(64)]

    def path(self, name):
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            raise ValueError("not a picture name")
        return os.path.join(self.folder, name[:2], name)

    def put(self, data):
        """Store `data` (bytes) and return its name. The file is written so a power cut never leaves half of it, then
        read back: if what's on disk isn't exactly `data`, OSError (so the caller keeps its own copy)."""
        data = bytes(data)
        name = hashlib.sha256(data).hexdigest() + ".jpg"
        path = self.path(name)
        # One writer per file at a time: two threads storing the same picture made Windows refuse the second
        # rename, or one read the file back while the other was replacing it (seen in 7.33's testing).
        with self._locks[int(name[:2], 16) % len(self._locks)]:
            self._write(path, name, data)
        return name

    def _write(self, path, name, data):
        if not self._matches(path, name):
            sub = os.path.dirname(path)
            if sub not in self._made:
                os.makedirs(sub, exist_ok=True)
                self._made.add(sub)
            try:
                safefile.write_bytes(path, data)
            except FileNotFoundError:   # the folder went (someone tidied data\pictures): make it again
                self._made.discard(sub)
                os.makedirs(sub, exist_ok=True)
                safefile.write_bytes(path, data)
            if not self._matches(path, name):
                raise OSError(f"{path} didn't read back the same")

    def get(self, name):
        """The picture's bytes, or None if its file is missing or damaged."""
        try:
            path = self.path(name)
            with open(path, "rb") as f:
                data = f.read()
        except (OSError, ValueError):
            return None
        return data if hashlib.sha256(data).hexdigest() + ".jpg" == name else None

    @staticmethod
    def _matches(path, name):
        try:
            with open(path, "rb") as f:
                return hashlib.sha256(f.read()).hexdigest() + ".jpg" == name
        except OSError:
            return False
