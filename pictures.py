r"""Album photos and life-stage portraits as files (audit D1, 6.98).

They used to be kept inside tracker.db, where they were most of its size, and every daily copy of the database
repeated all of them. Now each image is a file in data\pictures\, named by the SHA-256 of its bytes, and the
database keeps only that name. The same image is stored once however many versions of a neighbourhood use it,
and a file never changes once written, so a daily copy of the database still finds its pictures.

Nothing here deletes a picture: a file nobody refers to any more just stays (they're small)."""
import hashlib
import os
import re

import safefile

NAME_RE = re.compile(r"[0-9a-f]{64}\.jpg")


class PictureStore:
    def __init__(self, folder):
        self.folder = folder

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
        if not self._matches(path, name):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            safefile.write_bytes(path, data)
            if not self._matches(path, name):
                raise OSError(f"{path} didn't read back the same")
        return name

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
