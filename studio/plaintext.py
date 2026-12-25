"""A player's own words as the game's text and Windows' file names can hold them.

The game keeps its own catalogue text as UTF-8 (read off its files, 24 Dec 2026: all but two of its million or so accented lines), and
what the tracker writes has only been seen in the game in plain letters. So names and descriptions go in as plain letters and marks: é as e,
œ as oe, ’ as '. Real accents need a sitting first (docs/PARKED.md)."""
import re
import unicodedata

_MARKS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201a": ",", "\u201b": "'", "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"', "\u00bb": '"',
                        "\u00b4": "'", "\u2032": "'", "\u2033": '"', "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2015": "-",
                        "\u2212": "-", "\u2022": "-", "\u00b7": "-", "\u00d7": "x", "\u2044": "/", "\u20ac": "EUR", "\u00a3": "GBP", "\u00a9": "(c)", "\u00ae": "(R)",
                        "\u2122": "(TM)", "\u00df": "ss", "\u00e6": "ae", "\u00c6": "AE", "\u0153": "oe", "\u0152": "OE", "\u00f8": "o", "\u00d8": "O",
                        "\u0142": "l", "\u0141": "L", "\u0111": "d", "\u0110": "D", "\u00f0": "d", "\u00d0": "D", "\u00fe": "th", "\u00de": "Th", "\u0131": "i"})


def plain_marks(text):
    """`text` in plain letters and marks: curly quotes, long dashes, accents and joined letters as their nearest, and anything the game's text has
    no plain letter for (an emoji, another alphabet) left out. They came out as "?" in Buy mode (plan 139, 724)."""
    out = unicodedata.normalize("NFKD", text.translate(_MARKS)).translate(_MARKS)
    return "".join(c for c in out if " " <= c <= "~" or c in "\n\t")


_QUIET = {k: v for k, v in _MARKS.items() if v in ("'", '"', ",", "-")}   # (a curly quote or a long dash made plain: nothing to mention)


def changed(typed, plain):
    """Whether what goes in differs from what was typed by more than its spaces, quotes and dashes (904)."""
    tidy = lambda s: re.sub(r"\s+", " ", s.translate(_QUIET)).strip()   # noqa: E731
    return isinstance(typed, str) and bool(tidy(typed)) and tidy(typed) != tidy(plain)


def name_words(text, limit=40):
    """The name of a made item, as the game shows it: letters, digits, spaces and everyday marks, or "" with no letter or digit in it."""
    name = re.sub(r"[^A-Za-z0-9 _'.,&()+!-]+", " ", plain_marks(text)) if isinstance(text, str) else ""
    name = re.sub(r" {2,}", " ", name).strip()[:limit].strip()
    return name if re.search(r"[A-Za-z0-9]", name) else ""


def file_words(text, limit=40):
    """The same for a file name: letters, digits, spaces, "-" and "_" only ("Nan's café" is "Nans cafe")."""
    name = re.sub(r"[^A-Za-z0-9 _-]+", " ", re.sub(r"['.!]", "", plain_marks(text))) if isinstance(text, str) else ""
    return re.sub(r" {2,}", " ", name).strip()[:limit].strip()
