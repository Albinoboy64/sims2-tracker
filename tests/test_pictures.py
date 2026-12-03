"""Photos and portraits as files named by their SHA-256 (audit D1, 6.98): written safely and read back before the
database copy is emptied, older databases moved over a few at a time, versions share the same files."""
import os
import sqlite3

from helpers import TempCase

import pictures

JPG = b"\xff\xd8\xff\xe0" + b"portrait" * 50
JPG2 = b"\xff\xd8\xff\xe0" + b"photo" * 80
THUMB = b"\xff\xd8\xff\xe0" + b"small"


class Pictures(TempCase):
    def test_a_picture_is_stored_once_under_its_hash(self):
        ps = self.store.pics
        name = ps.put(JPG)
        self.assertRegex(name, r"^[0-9a-f]{64}\.jpg$")
        self.assertEqual(ps.put(JPG), name, "the same picture twice is one file")
        self.assertEqual(ps.get(name), JPG)
        self.assertTrue(os.path.isfile(os.path.join(self.data, "pictures", name[:2], name)))
        with open(ps.path(name), "wb") as f:
            f.write(b"damaged")
        self.assertIsNone(ps.get(name), "a damaged file isn't passed off as the picture")
        self.assertEqual(ps.put(JPG), name)
        self.assertEqual(ps.get(name), JPG, "and putting it again mends it")
        for bad in ("../tracker.db", "x.jpg", None, "A" * 64 + ".jpg"):
            with self.assertRaises(ValueError):
                ps.path(bad)
            self.assertIsNone(ps.get(bad))

    def test_new_portraits_and_photos_go_to_files(self):
        sims = [{"guid": "00000001", "first": "Ann", "last": "Alto", "age": "Adult", "dead": False, "gone": False, "playable": True,
                 "household": "Alto", "family_id": 1, "tree": {}}]
        fams = [{"id": 1, "name": "Alto", "lot": 10, "funds": 1, "household": True, "members": ["00000001"], "lot_saved": None, "area": ""}]
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "V", "families": fams, "sims": sims, "rels": [],
                           "faces": {"00000001": {"stages": {"Adult": JPG}}}})
        with self.store.lock:
            r = self.store.conn.execute("SELECT img, img_ref FROM face_stages").fetchone()
        self.assertIsNone(r["img"])
        self.assertEqual(self.store.face(self.home, "00000001"), JPG)
        self.assertEqual(self.store.face_stage(self.home, "00000001", "Adult"), JPG)
        src = os.path.join(self.tmp, "snap.jpg")
        with open(src, "wb") as f:
            f.write(JPG2)
        tsrc = os.path.join(self.tmp, "snap_t.jpg")
        with open(tsrc, "wb") as f:
            f.write(THUMB)
        self.store.add_pictures(self.home, {"p1": {"path": src, "thumb": tsrc, "family": 1, "album": "", "lot": "", "caption": "", "taken": 1}})
        self.assertEqual(self.store.picture(self.home, "p1"), JPG2)
        self.assertEqual(self.store.picture(self.home, "p1", thumb=True), THUMB)
        self.assertEqual(self.store.pictures_left(), 0)

    def old_rows(self):
        with self.store.lock, self.store.conn:
            c = self.store.conn
            c.execute("INSERT INTO face_stages (hood, guid, stage, img, seen) VALUES (?,?,?,?,?)", (self.home, "00000001", "Adult", sqlite3.Binary(JPG), 1))
            c.execute("INSERT INTO pictures (hood, name, family, album, lot, caption, taken, seen, img, thumb) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (self.home, "p1", 1, "", "", "", 1, 1, sqlite3.Binary(JPG2), sqlite3.Binary(THUMB)))

    def test_an_older_database_moves_over_a_few_at_a_time(self):
        self.old_rows()
        self.assertEqual(self.store.face_stage(self.home, "00000001", "Adult"), JPG, "read from the database before the move")
        self.assertEqual(self.store.pictures_left(), 2)
        self.assertEqual(self.store.move_pictures_out(1), 1)
        self.assertEqual(self.store.pictures_left(), 1)
        self.assertEqual(self.store.move_pictures_out(100), 1)
        self.assertEqual(self.store.move_pictures_out(100), 0)
        with self.store.lock:
            self.assertEqual(self.store.conn.execute("SELECT COUNT(*) FROM pictures WHERE img IS NOT NULL OR thumb IS NOT NULL").fetchone()[0], 0)
            self.assertEqual(self.store.conn.execute("SELECT COUNT(*) FROM face_stages WHERE img IS NOT NULL").fetchone()[0], 0)
        self.assertEqual(self.store.face_stage(self.home, "00000001", "Adult"), JPG)
        self.assertEqual(self.store.picture(self.home, "p1"), JPG2)
        self.assertEqual(self.store.picture(self.home, "p1", thumb=True), THUMB)

    def test_a_file_that_cant_be_written_leaves_the_picture_in_the_database(self):
        self.old_rows()
        real = pictures.PictureStore.put
        pictures.PictureStore.put = lambda self, data: (_ for _ in ()).throw(OSError("disk full"))
        try:
            self.assertEqual(self.store.move_pictures_out(100), 0)
            self.assertEqual(self.store.pictures_left(), 2)
            self.assertEqual(self.store.picture(self.home, "p1"), JPG2)
            src = os.path.join(self.tmp, "snap2.jpg")
            with open(src, "wb") as f:
                f.write(JPG)
            self.store.add_pictures(self.home, {"p2": {"path": src, "family": 1, "album": "", "lot": "", "caption": "", "taken": 1}})
            self.assertEqual(self.store.picture(self.home, "p2"), JPG, "a new photo is kept in the database instead")
        finally:
            pictures.PictureStore.put = real

    def test_a_version_shares_the_files(self):
        self.old_rows()
        self.store.move_pictures_out(100)
        files = sum(len(fs) for _, _, fs in os.walk(os.path.join(self.data, "pictures")))
        self.store.copy_hood_data(self.home, self.home + "~v2")
        self.assertEqual(self.store.picture(self.home + "~v2", "p1"), JPG2)
        self.assertEqual(sum(len(fs) for _, _, fs in os.walk(os.path.join(self.data, "pictures"))), files, "no copies")
        self.store.delete_hood_data(self.home + "~v2")
        self.assertEqual(self.store.picture(self.home, "p1"), JPG2, "deleting a version never deletes a picture")
