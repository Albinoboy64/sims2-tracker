"""The people's likeness test (tools/likeness_test.py, Studio 0.67 B12): the page never learns which method made a
face, every answer is kept the moment it's given, a second start carries on, and the scores add up."""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import helpers  # noqa: E402,F401 (the PC's real game can't be changed from here on)
import likeness_test as lt  # noqa: E402

A, B, P, Q, R = "a" * 16, "b" * 16, "c" * 16, "d" * 16, "e" * 16


class LikenessTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="s2t-like-")
        os.makedirs(os.path.join(self.tmp, "pics"))
        for i in (A, B, P, Q, R):
            with open(os.path.join(self.tmp, "pics", i + ".jpg"), "wb") as f:
                f.write(b"\xff\xd8" + i.encode() + b"\xff\xd9")
        self.path = os.path.join(self.tmp, "trials.json")
        self.write([{"id": "p1", "kind": "pair", "who": "a1", "photo": P, "a": ["literal", A], "b": ["distinct", B]},
                    {"id": "l1", "kind": "lineup", "who": "a1", "label": "literal", "sim": A, "photos": [P, Q, R], "answer": 0}])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, trials):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"pictures": "pics", "results": "answers.jsonl", "trials": trials}, f)

    def test_load_refuses_what_it_cant_serve(self):
        self.write([{"id": "x", "kind": "pair", "who": "a", "photo": "../../secret", "a": ["l", A], "b": ["d", B]}])
        with self.assertRaises(ValueError):
            lt.load(self.path)
        self.write([{"id": "x", "kind": "lineup", "who": "a", "label": "l", "sim": A, "photos": [P], "answer": 3}])
        with self.assertRaises(ValueError):
            lt.load(self.path)

    def test_labels_stay_on_the_server_and_answers_are_kept(self):
        test = lt.Test(lt.load(self.path), seed=1)
        seen = {}
        for _ in range(2):
            q = test.next()
            self.assertNotIn("literal", json.dumps(q))
            self.assertNotIn("answer", q)
            if q["kind"] == "pair":
                pick = 0 if q["left"] == B else 1   # (the distinct one, wherever it was put)
                seen["pair"] = test.answer(q["t"], pick, 900)
            else:
                pick = q["photos"].index(P)
                seen["lineup"] = test.answer(q["t"], pick, 1200)
        self.assertTrue(test.next()["done"])
        self.assertEqual(seen["pair"]["pick"], "distinct")
        self.assertEqual(seen["lineup"]["pick"], 0)
        with self.assertRaises(ValueError):
            test.answer(q["t"], 0, 5)   # (answered already)
        lines = lt.answers(os.path.join(self.tmp, "answers.jsonl"))
        self.assertEqual(sorted(x["id"] for x in lines), ["l1", "p1"])
        self.assertTrue(lt.Test(lt.load(self.path)).next()["done"])   # (a second start carries on: nothing left)

    def test_a_set_can_ask_its_own_question(self):
        """(Studio 0.71) a set's pairs can ask their own question (round 4: the better Sims 2 version of the person)."""
        t = lt.load(self.path)
        q = lt.Test(t, seed=1)
        first = q.next()
        if first["kind"] != "pair":
            q.answer(first["t"], 0, 900)
            first = q.next()
        self.assertNotIn("question", first)
        t["question"] = "Which is the better Sims 2 version of this person?"
        q = lt.Test(t, seed=1)
        got = q.next()
        if got["kind"] != "pair":
            q.answer(got["t"], 0, 900)
            got = q.next()
        self.assertEqual(got["question"], t["question"])
        with open(self.path, encoding="utf-8") as f:
            raw = json.load(f)
        raw["question"] = "x" * 121
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(raw, f)
        with self.assertRaises(ValueError):
            lt.load(self.path)

    def test_turned_pictures(self):
        """(Round 7) a pair's Sims can have turned pictures, the same number each with the front one in the middle; the
        page gets each side's own, in order, and still no names."""
        pair = {"id": "p1", "kind": "pair", "who": "a1", "photo": P, "a": ["literal", A, [Q, A, R]], "b": ["distinct", B, [R, B, Q]]}
        self.write([pair])
        t = lt.load(self.path)
        self.assertLessEqual({A, B, P, Q, R}, t["ids"])
        for seed in range(6):
            q = lt.Test(t, seed=seed).next()
            self.assertEqual(q["leftViews"], [Q, A, R] if q["left"] == A else [R, B, Q])
            self.assertEqual(q["rightViews"], [Q, A, R] if q["right"] == A else [R, B, Q])
            self.assertNotIn("literal", json.dumps(q))
        for bad in (["distinct", B], ["distinct", B, [R, B]], ["distinct", B, [B, R, Q]]):   # (none, an even number, the front not in the middle)
            self.write([{**pair, "b": bad}])
            with self.assertRaises(ValueError):
                lt.load(self.path)

    def test_a_cut_line_is_skipped_and_the_rest_resumes(self):
        with open(os.path.join(self.tmp, "answers.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "p1", "kind": "pair", "pick": "literal"}) + "\n{\"id\": \"l1\", \"pi")
        test = lt.Test(lt.load(self.path))
        self.assertEqual(test.next()["kind"], "lineup")
        self.assertEqual(test.answered, 1)

    def test_summary_scores(self):
        t = lt.load(self.path)
        rows = [{"id": "p1", "pick": "distinct"}] * 6 + [{"id": "p1", "pick": "literal"}] * 2 + [{"id": "p1", "pick": "same"}] * 2 \
            + [{"id": "l1", "pick": 0}] * 3 + [{"id": "l1", "pick": 2}] + [{"id": "l1", "pick": "same"}]
        with open(t["results"], "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
        s = lt.summary(t)
        self.assertEqual(s["pairs"][("distinct", "literal")], [6, 2, 2])
        self.assertGreater(s["bt"]["distinct"], s["bt"]["literal"])
        self.assertAlmostEqual(sum(s["bt"].values()) / 2, 1.0)
        hit, tries, chance = s["lineup"]["literal"]
        self.assertEqual((hit, tries), (3, 4))
        self.assertAlmostEqual(chance, 1 / 3)

    def test_page_and_pictures_over_http(self):
        test = lt.Test(lt.load(self.path), seed=2)
        srv = lt.ThreadingHTTPServer(("127.0.0.1", 0), lt.handler(test))
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            def get(path):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
                c.request("GET", path)
                r = c.getresponse()
                return r.status, r.read()
            self.assertEqual(get("/")[0], 200)
            self.assertEqual(get(f"/pic/{A}.jpg"), (200, b"\xff\xd8" + A.encode() + b"\xff\xd9"))
            self.assertEqual(get("/pic/" + "f" * 16 + ".jpg")[0], 404)   # (not in the trial set)
            self.assertEqual(get("/pic/../trials.json")[0], 404)
            q = json.loads(get("/next")[1])
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
            c.request("POST", "/answer", json.dumps({"t": q["t"], "pick": "same", "ms": 10}), {"Content-Type": "application/json"})
            r = c.getresponse()
            self.assertEqual(r.status, 200)
            self.assertEqual(json.loads(r.read())["pick"], "same")
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
            c.request("POST", "/answer", json.dumps({"t": "nope", "pick": 0}), {"Content-Type": "application/json"})
            self.assertEqual(c.getresponse().status, 400)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
