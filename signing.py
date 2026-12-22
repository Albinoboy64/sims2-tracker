"""(8.44, OUTSTANDING 50) Signed updates: whether a release was made by whoever holds the tracker's signing key.

The updater already checks each download against the checksum GitHub gives, which only proves GitHub sent what it holds.
Someone who got into the GitHub account could put up a release of their own with a matching checksum. So each release also
carries a small signature file, made on the owner's PC with a key that's never sent to GitHub (tools/signkey.py), over the
version and the checksums of the zip and its file list. PUBLIC_KEYS below can only check a signature, never make one.

With no key here the updater works as it did. With one, an update without a good signature isn't installed. Two keys can
be listed, so a spare kept somewhere else can sign if the first is lost.

Ed25519 (RFC 8032) in plain Python, as the player's copy has only the standard library: one check takes a few hundredths
of a second."""
import hashlib
import json
import re

PUBLIC_KEYS = ()            # (the owner's, as 64 hex digits each: made once with tools/signkey.py, on the owner's yes)
NAME = "Sims 2 Tracker signature.json"
MAX_FILE = 4096

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT = pow(2, (P - 1) // 4, P)


def _add(p, q):
    a, b = (p[1] - p[0]) * (q[1] - q[0]) % P, (p[1] + p[0]) * (q[1] + q[0]) % P
    c, d = 2 * p[3] * q[3] * D % P, 2 * p[2] * q[2] % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % P, g * h % P, f * g % P, e * h % P


def times(n, p):
    q = (0, 1, 1, 0)
    while n:
        if n & 1:
            q = _add(q, p)
        p = _add(p, p)
        n >>= 1
    return q


def _x(y, sign):
    """The x of the curve point at y, or None when there isn't one."""
    if y >= P:
        return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P:
        x = x * ROOT % P
    if (x * x - x2) % P or not x and sign:
        return None
    return P - x if x & 1 != sign else x


BASE_Y = 4 * pow(5, P - 2, P) % P
BASE = (_x(BASE_Y, 0), BASE_Y, 1, _x(BASE_Y, 0) * BASE_Y % P)


def packed(p):
    z = pow(p[2], P - 2, P)
    x, y = p[0] * z % P, p[1] * z % P
    return (y | (x & 1) << 255).to_bytes(32, "little")


def _point(raw):
    n = int.from_bytes(raw, "little")
    y = n & ((1 << 255) - 1)
    x = _x(y, n >> 255)
    return None if x is None else (x, y, 1, x * y % P)


def digest(*parts):
    return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little") % L


def good(public, message, signature):
    """Whether signature (64 bytes) is public's (32 bytes) on message."""
    if len(public) != 32 or len(signature) != 64:
        return False
    a, r, s = _point(public), _point(signature[:32]), int.from_bytes(signature[32:], "little")
    if a is None or r is None or s >= L:
        return False
    if times(8, a)[0] == 0:   # (a key of small order would pass anything)
        return False
    left, right = times(s, BASE), _add(r, times(digest(signature[:32], public, message), a))
    return (left[0] * right[2] - right[0] * left[2]) % P == 0 and (left[1] * right[2] - right[1] * left[2]) % P == 0


def statement(version, zip_sha256, list_sha256):
    """What's signed: a release's version and its two downloads' checksums, in words of its own so it can't be taken
    for anything else."""
    if not re.fullmatch(r"\d+(\.\d+){1,2}", str(version)) or not all(re.fullmatch(r"[0-9a-f]{64}", str(x)) for x in (zip_sha256, list_sha256)):
        raise ValueError("that isn't a release")
    return ("Sims 2 Tracker release 1\nversion %s\nzip %s\nfiles %s\n" % (version, zip_sha256, list_sha256)).encode("ascii")


def signature_file(version, zip_sha256, list_sha256, public, signature):
    return json.dumps({"format": 1, "version": str(version), "zip": zip_sha256, "files": list_sha256, "key": public.hex(),
                       "signature": signature.hex()}, indent=1).encode("ascii")


def check(raw, version, zip_sha256, list_sha256, keys=None):
    """Whether a release's signature file (bytes) signs exactly this version and these checksums with one of the keys.
    list_sha256 None: the release's file list couldn't be told, so only the zip's own is compared. Never raises."""
    try:
        got = json.loads(raw.decode("ascii"))
        if got["format"] != 1 or got["version"] != str(version) or got["zip"] != zip_sha256 or list_sha256 is not None and got["files"] != list_sha256:
            return False
        message, signature = statement(got["version"], got["zip"], got["files"]), bytes.fromhex(got["signature"])
        return any(good(bytes.fromhex(k), message, signature) for k in (PUBLIC_KEYS if keys is None else keys))
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
