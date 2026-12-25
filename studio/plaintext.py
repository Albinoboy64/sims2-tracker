"""A player's own words as the game's text and Windows' file names can hold them.

The game keeps its own catalogue text as UTF-8 (read off its files, 24 Dec 2026: all but two of its million or so accented lines). A made
table's or wall's name and description go in with their accents, curly quotes and Russian letters as typed (seen on the Legacy copy, 25 Dec
2026); what the game draws as nothing goes in as its nearest plain letter, or is left out. File names, and the names things have inside the
game's files, stay in plain letters: é as e, œ as oe, ’ as '."""
import re
import unicodedata
import zlib

# The letters and marks past plain ones that go into the game's text: ones the game's own text has in the languages it draws with the same two
# fonts as English (counted in the Legacy copy's files, 25 Dec 2026), and Turkish, tried there with French, Polish, Russian, € and curly quotes.
# Not £ or ð (none of those languages use them); Greek, Chinese, Japanese and Korean showed as nothing.
_LETTERS = ("ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÑÒÓÔÕÖØÙÚÛÜÝßàáâãäåæçèéêëìíîïñòóôõöøùúûüýŒœ" "ĄąĆćĘęŁłŃńŚśŹźŻż" "ČčĎďĚěŇňŘřŠšŤťŮůŽžŕ" "ŐőŰű" "ĞğİıŞş"
            "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдежзийклмнопрстуфхцчшщъыьэюя")
_NAME_MARKS = "\u2018\u2019\u2013\u2014\u2026\u20ac¡¿°"
_QUOTES = "\u201a\u201c\u201d\u201e«»"   # (916: quotes round a word are kept in a name too)
GAME_LETTERS = frozenset(_LETTERS + _NAME_MARKS + _QUOTES + "§©®™•²³ªº№")

_MARKS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201a": ",", "\u201b": "'", "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"', "\u00bb": '"',
                        "\u00b4": "'", "\u2032": "'", "\u2033": '"', "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2015": "-",
                        "\u2212": "-", "\u2022": "-", "\u00b7": "-", "\u00d7": "x", "\u2044": "/", "\u20ac": "EUR", "\u00a3": "GBP", "\u00a9": "(c)", "\u00ae": "(R)",
                        "\u2122": "(TM)", "\u00df": "ss", "\u00e6": "ae", "\u00c6": "AE", "\u0153": "oe", "\u0152": "OE", "\u00f8": "o", "\u00d8": "O",
                        "\u0142": "l", "\u0141": "L", "\u0111": "d", "\u0110": "D", "\u00f0": "d", "\u00d0": "D", "\u00fe": "th", "\u00de": "Th", "\u0131": "i"})


# Ukrainian's own letters, which haven't been seen in the game, as the nearest of the ones that have (950: they were dropped from the middle of words)
_NEAR = str.maketrans({"\u0456": "i", "\u0406": "I", "\u0457": "\u00ef", "\u0407": "I", "\u0454": "\u0435", "\u0404": "\u0415", "\u0491": "\u0433", "\u0490": "\u0413"})


def plain_marks(text):
    """`text` in plain letters and marks: curly quotes, long dashes, accents and joined letters as their nearest, and anything the game's text has
    no plain letter for (an emoji, another alphabet) left out. They came out as "?" in Buy mode (plan 139, 724)."""
    out = unicodedata.normalize("NFKD", text.translate(_MARKS)).translate(_MARKS)
    return "".join(c for c in out if " " <= c <= "~" or c in "\n\t")


def game_text(text):
    """`text` as the game's own text can show it: its letters and marks as typed, and any other as plain_marks has it ("Ё" as "Е")."""
    out = []
    for c in unicodedata.normalize("NFC", text).translate(_NEAR):
        if c in GAME_LETTERS:
            out.append(c)
        else:
            out += [x for x in unicodedata.normalize("NFKD", c.translate(_MARKS)).translate(_MARKS) if " " <= x <= "~" or x in "\n\t" or x in GAME_LETTERS]
    return "".join(out)


_QUIET = {k: v for k, v in _MARKS.items() if v in ("'", '"', ",", "-")}   # (a curly quote or a long dash made plain: nothing to mention)


def changed(typed, plain):
    """Whether what goes in differs from what was typed by more than its spaces, quotes and dashes (904)."""
    tidy = lambda s: re.sub(r"\s+", " ", unicodedata.normalize("NFC", s).translate(_QUIET)).strip()   # noqa: E731
    return isinstance(typed, str) and bool(tidy(typed)) and tidy(typed) != tidy(plain)


def name_words(text, limit=40):
    """The name of a made item, as the game shows it: letters, digits, spaces and everyday marks, or "" with no letter or digit in it.
    (952: # : ; % / ? * = @ $ and square brackets too, as descriptions always had: the game's own names use some, and "Abstract Truth #1" lost its #.)"""
    name = re.sub(r"[^A-Za-z0-9 _'\".,&()+!#:;%%/?*=@$\[\]%s-]+" % (_LETTERS + _NAME_MARKS + _QUOTES), " ", game_text(text)) if isinstance(text, str) else ""
    name = re.sub(r" {2,}", " ", name).strip()[:limit].strip()
    return name if any(c.isalnum() for c in name) else ""


def file_words(text, limit=40):
    """The same for a file name: letters, digits, spaces, "-" and "_" only ("Nan's café" is "Nans cafe"), or "" when it
    has none (a name in Russian)."""
    name = re.sub(r"[^A-Za-z0-9 _-]+", " ", re.sub(r"['.!]", "", plain_marks(text))) if isinstance(text, str) else ""
    return re.sub(r" {2,}", " ", name).strip()[:limit].strip()
