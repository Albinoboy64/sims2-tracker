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

    def test_many_portraits_are_written_together_and_outside_the_lock(self):
        """7.33: a first reading's thousand portraits were written one by one with the database locked (4.5 s)."""
        import shutil
        import threading
        n = 40
        sims = [{"guid": "%08x" % k, "first": "S%d" % k, "last": "X", "age": "Adult", "dead": False, "gone": False,
                 "playable": True, "household": "X", "family_id": 1, "tree": {}} for k in range(1, n + 1)]
        fams = [{"id": 1, "name": "X", "lot": 10, "funds": 1, "household": True, "members": [s["guid"] for s in sims],
                 "lot_saved": None, "area": ""}]
        faces = {s["guid"]: {"stages": {"Adult": JPG + s["guid"].encode(), "Child": JPG2}} for s in sims}   # one shared, one each
        real, locked = self.store.pics.put, []
        lock = self.store.lock

        def put(data):
            got = lock.acquire(blocking=False)   # the store's lock is free while files are written
            if got:
                lock.release()
            else:
                locked.append(threading.current_thread().name)
            return real(data)
        self.store.pics.put = put
        shutil.rmtree(os.path.join(self.data, "pictures"), ignore_errors=True)
        self.store.pics._made.add(os.path.join(self.data, "pictures", "ab"))   # remembered, but gone: made again
        self.store.ingest({"id": self.home, "stamp": 1.0, "name": "V", "families": fams, "sims": sims, "rels": [], "faces": faces})
        self.assertEqual(locked, [])
        for s in sims:
            for stage in ("Adult", "Child"):
                with self.store.lock:
                    r = self.store.conn.execute("SELECT img, img_ref FROM face_stages WHERE guid=? AND stage=?",
                                                (s["guid"], stage)).fetchone()
                self.assertIsNone(r["img"])
                self.assertEqual(self.store.pics.get(r["img_ref"]), faces[s["guid"]]["stages"][stage], "each row has its own picture")

    def test_the_same_picture_stored_by_many_threads_at_once(self):
        """7.33's testing: two threads writing one file made Windows refuse a rename, and the picture went to the database."""
        import threading
        ps, got, errors = self.store.pics, [], []
        start = threading.Barrier(16)

        def one(k):
            start.wait()
            try:
                got.append(ps.put(JPG2 + bytes([k % 2])))
            except OSError as e:
                errors.append(e)
        threads = [threading.Thread(target=one, args=(k,)) for k in range(16)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(set(got)), 2)
        self.assertEqual(sorted(ps.get(n) for n in set(got)), sorted([JPG2 + b"\x00", JPG2 + b"\x01"]))

    def test_a_picture_folder_deleted_meanwhile_is_made_again(self):
        ps = self.store.pics
        name = ps.put(JPG)
        import shutil
        shutil.rmtree(os.path.dirname(ps.path(name)))
        self.assertEqual(ps.put(JPG), name)
        self.assertEqual(ps.get(name), JPG)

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
