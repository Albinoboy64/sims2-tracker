"""The key that signs the tracker's updates (signing.py):  py tools\\signkey.py make <folder for the spare copy>
                                                          py tools\\signkey.py show
                                                          py tools\\signkey.py restore <the spare copy>

make: a new key, kept in this Windows account only (%USERPROFILE%\\.sims2tracker\\signing.key, locked by Windows to the
account, so the file is no use on another PC), and a spare copy as plain text in the folder given: put that on a USB stick or
print it, and take it off this PC. It never replaces a key that's there. Then put the public key it prints in
signing.PUBLIC_KEYS. The secret half is never printed, sent anywhere or put in the project's folder.
show: the public key, for checking. restore: the spare copy back into this account (a new PC, or Windows installed again).

If both copies are lost, no copy of the tracker with that public key accepts another update by itself: players would have
to download the next version by hand."""
import ctypes
import hashlib
import os
import re
import secrets
import sys
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import signing  # noqa: E402

HOME = os.path.join(os.path.expanduser("~"), ".sims2tracker", "signing.key")
SPARE = "Sims 2 Tracker signing key (keep this somewhere safe).txt"


class _Blob(ctypes.Structure):
    _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]


def _windows(data, lock):
    """data locked to, or unlocked by, this Windows account (DPAPI)."""
    crypt, kernel = ctypes.WinDLL("crypt32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _Blob()
    call = crypt.CryptProtectData if lock else crypt.CryptUnprotectData
    if not call(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):   # (1: never ask anything on screen)
        raise OSError("Windows couldn't %s the signing key (error %d)" % ("lock" if lock else "unlock", ctypes.get_last_error()))
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        kernel.LocalFree(ctypes.cast(out.p, ctypes.c_void_p))


def _halves(seed):
    h = hashlib.sha512(seed).digest()
    return int.from_bytes(h[:32], "little") & ((1 << 254) - 8) | 1 << 254, h[32:]


def public(seed):
    return signing.packed(signing.times(_halves(seed)[0], signing.BASE))


def sign(seed, message):
    a, prefix = _halves(seed)
    r = signing.digest(prefix, message)
    point = signing.packed(signing.times(r, signing.BASE))
    return point + ((r + signing.digest(point, public(seed), message) * a) % signing.L).to_bytes(32, "little")


def load(path=HOME):
    with open(path, "rb") as f:
        seed = _windows(f.read(), False)
    if len(seed) != 32:
        raise OSError("the signing key's file isn't one")
    return seed


def keep(seed, path=HOME):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "xb") as f:   # (never over one that's there)
        f.write(_windows(seed, True))
    if load(path) != seed:
        raise OSError("the signing key didn't read back")


def make(folder, path=HOME):
    if os.path.lexists(path):
        sys.exit("There's a signing key already, and it's never replaced: %s" % path)
    if (os.path.realpath(folder).lower() + os.sep).startswith(os.path.realpath(ROOT).lower() + os.sep):
        sys.exit("Not in the project's folder: that goes to GitHub.")
    if not os.path.isdir(folder):
        sys.exit("That folder isn't there: %s" % folder)
    seed = secrets.token_bytes(32)
    spare = os.path.join(folder, SPARE)
    with open(spare, "x", encoding="ascii") as f:
        f.write("Sims 2 Tracker signing key. Anyone with this can sign updates: keep it off the internet and off GitHub.\n"
                "To put it back:  py tools\\signkey.py restore \"<this file>\"\n\nsecret %s\npublic %s\n" % (seed.hex(), public(seed).hex()))
    keep(seed, path)
    return public(seed).hex(), spare


def restore(spare, path=HOME):
    with open(spare, encoding="ascii") as f:
        text = f.read()
    m, p = re.search(r"^secret ([0-9a-f]{64})$", text, re.M), re.search(r"^public ([0-9a-f]{64})$", text, re.M)
    if not m or not p or public(bytes.fromhex(m.group(1))).hex() != p.group(1):
        sys.exit("That isn't the signing key's spare copy, or it's damaged.")
    keep(bytes.fromhex(m.group(1)), path)
    return p.group(1)


def release_signature(version, zip_sha256, list_sha256, path=HOME):
    """The signature file for a release, or None while the tracker has no key. Stops when it has one that isn't here."""
    if not signing.PUBLIC_KEYS:
        return None
    try:
        seed = load(path)
    except OSError as e:
        sys.exit("This version checks signatures, and the signing key couldn't be read (%s). Nothing was pushed or "
                 "published. On another PC: py tools\\signkey.py restore <the spare copy>." % e)
    mine = public(seed)
    if mine.hex() not in signing.PUBLIC_KEYS:
        sys.exit("The signing key here isn't one signing.PUBLIC_KEYS lists. Nothing was pushed or published.")
    raw = signing.signature_file(version, zip_sha256, list_sha256, mine, sign(seed, signing.statement(version, zip_sha256, list_sha256)))
    if not signing.check(raw, version, zip_sha256, list_sha256):
        sys.exit("The release's signature didn't check out. Nothing was pushed or published.")
    return raw


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "make":
        pub, where = make(args[1])
        print("The public key, for signing.PUBLIC_KEYS:\n  %s\nThe spare copy: %s\nMove it to a USB stick or print it, then delete it here." % (pub, where))
    elif args == ["show"]:
        print(public(load()).hex())
    elif len(args) == 2 and args[0] == "restore":
        print("Put back. Public key: %s" % restore(args[1]))
    else:
        sys.exit(__doc__)
