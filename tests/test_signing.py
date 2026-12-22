"""8.45: signed updates (signing.py, tools/signkey.py): the standard's own examples, a release's signature file, the
key's two copies, and an updater that has a key refusing anything it doesn't sign. Keys made up here, in temporary
folders; the owner's own is never touched."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the repo on the path)
import test_updater as tu

import signing
import updater

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import signkey  # noqa: E402

# RFC 8032, 7.1: (secret, public, message, signature)
EXAMPLES = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60", "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7", "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")]
SEED, ZIP, FILES = bytes(range(32)), "ab" * 32, "cd" * 32
PUB = signkey.public(SEED).hex()


def signed(version="9.9", z=ZIP, files=FILES, seed=SEED):
    return signing.signature_file(version, z, files, signkey.public(seed), signkey.sign(seed, signing.statement(version, z, files)))


class Signatures(unittest.TestCase):
    def test_the_standards_own_examples(self):
        for secret, public, message, signature in EXAMPLES:
            secret, public, message, signature = (bytes.fromhex(x) for x in (secret, public, message, signature))
            self.assertEqual(signkey.public(secret), public)
            self.assertEqual(signkey.sign(secret, message), signature)
            self.assertTrue(signing.good(public, message, signature))
            self.assertFalse(signing.good(public, message + b"x", signature))
            for at in (0, 31, 32, 63):
                self.assertFalse(signing.good(public, message, signature[:at] + bytes([signature[at] ^ 1]) + signature[at + 1:]))
            more = int.from_bytes(signature[32:], "little") + signing.L   # (the same signature written another way)
            self.assertFalse(signing.good(public, message, signature[:32] + more.to_bytes(32, "little")))

    def test_keys_that_would_pass_anything(self):
        for weak in ((1).to_bytes(32, "little"), (signing.P - 1).to_bytes(32, "little"), bytes(32), b"\xff" * 32):
            self.assertFalse(signing.good(weak, b"x", (1).to_bytes(32, "little") + bytes(32)))

    def test_a_releases_file(self):
        raw = signed()
        self.assertTrue(signing.check(raw, "9.9", ZIP, FILES, (PUB,)))
        self.assertTrue(signing.check(raw, "9.9", ZIP, None, ("00" * 32, PUB)), "either key will do")
        for v, z, f in (("9.8", ZIP, FILES), ("9.9", FILES, FILES), ("9.9", ZIP, ZIP)):
            self.assertFalse(signing.check(raw, v, z, f, (PUB,)))
        self.assertFalse(signing.check(raw, "9.9", ZIP, FILES, ()))
        self.assertFalse(signing.check(raw, "9.9", ZIP, FILES, (EXAMPLES[0][1],)))
        old = json.loads(signed("9.8"))   # (an old release's signature dressed up as this one's)
        self.assertFalse(signing.check(json.dumps(dict(old, version="9.9")).encode(), "9.9", ZIP, FILES, (PUB,)))
        for bad in (b"", b"{}", b"[]", b"null", b"\xff", raw[:-20], json.dumps(dict(json.loads(raw), signature=5)).encode(),
                    json.dumps(dict(json.loads(raw), signature="zz")).encode()):
            self.assertFalse(signing.check(bad, "9.9", ZIP, FILES, (PUB,)))


@unittest.skipUnless(os.name == "nt", "Windows locks the key")
class Key(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path, self.usb = os.path.join(self.tmp, "home", "signing.key"), os.path.join(self.tmp, "usb")
        os.makedirs(self.usb)

    def test_made_once_with_a_spare_that_puts_it_back(self):
        pub, spare = signkey.make(self.usb, self.path)
        seed = signkey.load(self.path)
        self.assertEqual(signkey.public(seed).hex(), pub)
        with open(self.path, "rb") as f:
            self.assertNotIn(seed, f.read(), "locked on the disk")
        with self.assertRaises(SystemExit):
            signkey.make(self.usb, self.path)
        self.assertEqual(signkey.load(self.path), seed, "never replaced")
        os.remove(self.path)
        self.assertEqual(signkey.restore(spare, self.path), pub)
        self.assertEqual(signkey.load(self.path), seed)
        with open(spare, encoding="ascii") as f:
            text = f.read()
        with open(spare, "w", encoding="ascii") as f:
            f.write(text.replace(seed.hex(), "00" * 32))
        with self.assertRaises(SystemExit):
            signkey.restore(spare, os.path.join(self.tmp, "other.key"))

    def test_the_spare_never_goes_in_the_project(self):
        with self.assertRaises(SystemExit):
            signkey.make(os.path.join(signkey.ROOT, "docs"), self.path)
        self.assertFalse(os.path.exists(self.path))

    def test_a_release_is_signed_or_stopped(self):
        self.assertIsNone(signkey.release_signature("9.9", ZIP, FILES, self.path) if not signing.PUBLIC_KEYS else None)
        signkey.keep(SEED, self.path)
        with mock.patch.object(signing, "PUBLIC_KEYS", (PUB,)):
            self.assertTrue(signing.check(signkey.release_signature("9.9", ZIP, FILES, self.path), "9.9", ZIP, FILES))
            with self.assertRaises(SystemExit):
                signkey.release_signature("9.9", ZIP, FILES, os.path.join(self.tmp, "not here"))
        with mock.patch.object(signing, "PUBLIC_KEYS", (EXAMPLES[0][1],)), self.assertRaises(SystemExit):
            signkey.release_signature("9.9", ZIP, FILES, self.path)


class SignedUpdates(tu.UpdaterTests):
    """Every updater test again with a key and a signed release, then the ones only a key brings."""
    SIG = tu.ASSET.replace("Sims.2.Tracker.zip", "Sims-2-Tracker-signature.json")

    def setUp(self):
        super().setUp()
        p = mock.patch.object(signing, "PUBLIC_KEYS", (PUB,))
        p.start()
        self.addCleanup(p.stop)

    def updater(self, blob, digest=True, raw=None):
        u = super().updater(blob, digest)
        zipped = u._get
        raw = signed(z=str(u.state["digest"] or "").removeprefix("sha256:") or ZIP) if raw is None else raw   # (what GitHub says it holds)
        u.state["signature"] = self.SIG
        self.asked = []

        def get(url, accept=None):
            self.asked.append(url)
            return tu.FakeResponse(raw) if url == self.SIG else zipped(url, accept)
        u._get = get
        return u

    def refused(self, u, words):
        ok, msg = u.install()
        self.assertFalse(ok)
        self.assertIn(words, msg)
        self.assertNotIn(tu.ASSET, self.asked, "nothing downloaded")
        self.assertEqual(self.read(self.app, "index.html"), "old")

    def test_a_release_without_a_good_signature_isnt_installed(self):
        blob = tu.release_zip()
        self.refused(self.updater(blob, raw=signed()), "isn't signed")   # (another zip's)
        self.refused(self.updater(blob, raw=signed(z=hashlib.sha256(blob).hexdigest(), seed=bytes(32))), "isn't signed")
        self.refused(self.updater(blob, raw=b"x" * 5000), "isn't signed")
        for where in (None, "https://example.com/signature.json"):
            u = self.updater(blob)
            u.state["signature"] = where
            self.refused(u, "isn't signed")

    def test_no_answer_says_try_again(self):
        u = self.updater(tu.release_zip())

        def gone(url, accept=None):
            self.asked.append(url)
            raise OSError("offline")
        u._get = gone
        self.refused(u, "Try again later")

    def test_the_release_page_gives_the_signature(self):
        u = updater.Updater("6.15", self.app, True, self.data)
        assets = [{"name": n, "browser_download_url": tu.ASSET.rsplit("/", 1)[0] + "/" + n} for n in ("Sims.2.Tracker.zip", "Sims-2-Tracker-signature.json")]
        u._get = lambda url, accept=None: tu.FakeResponse(json.dumps({"tag_name": "v9.9", "assets": assets}).encode())
        self.assertEqual(u.check()["signature"], self.SIG)


if __name__ == "__main__":
    unittest.main()
