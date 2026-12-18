"""Copy details for help (end-of-work plan, phase 4.1): a short, plain report a player can paste when asking for help,
with anything personal swapped for numbered stand-ins.

What goes in: the tracker's version, the Windows version, the editions found, whether Studio is on, the last error
and recent tracker.log lines. What's hidden (owner, 12 Dec 2026): user names, folder paths, and neighbourhood, Sim and
file names, plus anything shaped like an email address. The game's own folder and file names (Neighborhoods,
Downloads, Sims2EP9.exe, Neighborhood.package), the names of program parts (.dll and .asi files) and the game's title
("The Sims 2", even with a Sim or household called Sims) are kept, since they help and say nothing about the player.

Only reads: tracker.log (its last part) and what the caller passes in. Nothing is sent anywhere; the page shows the
text and copies it only when the player presses Copy."""
import os
import platform
import re

LOG_LINES = 40          # recent tracker.log lines in a report
LOG_TAIL = 256_000      # bytes read from the end of tracker.log at most
MAX_NAMES = 20_000      # names to hide; a giant neighbourhood still fits

# Folder and file names the game, Windows or the tracker itself use: kept as they are (compared without case).
KEEP_PARTS = {
    "users", "documents", "onedrive", "desktop", "downloads", "appdata", "local", "roaming", "temp", "program files",
    "program files (x86)", "programdata", "public", "windows", "ea games", "ea app", "origin games", "steam",
    "steamapps", "common", "the sims 2", "the sims 2 ultimate collection", "the sims 2 legacy", "the sims 2 legacy collection",
    "the sims 2 starter pack", "the sims 2 university", "the sims 2 nightlife", "the sims 2 open for business",
    "the sims 2 pets", "the sims 2 seasons", "the sims 2 bon voyage", "the sims 2 free time", "the sims 2 apartment life",
    "the sims 2 mansion and garden stuff", "fun with pets", "double deluxe", "best of business", "tsbin", "tsdata", "res",
    "ep1", "ep2", "ep3", "ep4", "ep5", "ep6", "ep7", "ep8", "ep9", "sp1", "sp2", "sp3", "sp4", "sp5", "sp6", "sp7",
    "sp8", "base", "neighborhoods", "neighborhood backups", "neighborhood versions", "lots", "characters", "storytelling",
    "thumbnails", "savedsims", "music", "config", "cache", "logs", "collections", "projects", "teleport", "packagedlots",
    "cigen", "groups", "downloads", "sims 2 tracker made", "sims 2 tracker downloads", "sims 2 tracker",
    "the sims 2 tracker", "ts2tracker", "data", "studio", "made", "backups", "runtime", "app", "scenes", "pictures",
    "edits", "musicvideos", "removed", "sounds", "neighborhood.package", "neighborhoodmanager.package", "userdata.package",
    "accessorycache.package", "groups.cache", "sims2.exe", "sims2ep9.exe", "sims2rpc.exe", "sims2sc.exe", "sims2ep1.exe",
    "sims2ep2.exe", "sims2ep3.exe", "sims2ep4.exe", "sims2ep5.exe", "sims2ep6.exe", "sims2ep7.exe", "sims2ep8.exe",
    "d3d9.dll", "dinput8.dll", "ts2extender.asi", "graphics rules.sgr", "video cards.sgr", "tracker.log",
    "tracker.db", "manifest.json", "photosims.json", "kept.json", "poses.json", "autosave.json", "want.txt",
}
# A neighbourhood folder (N001), a lot or character file name the game makes: kept.
GAME_NAME = re.compile(r"(?i)[a-z]\d{3}(?:_(?:lot|neighborhood|suburb|university|downtown|vacation)\d*)?(?:\.package)?"
                       r"|(?:sims2ep\d|sims2sp\d|sims2)\.exe|tracker\.log(?:\.\d)?|tracker-\d{4}-\d{2}-\d{2}\.db")
FILE_EXT = r"package|sims2pack|sims2|sims2skin|sims2wall|sims2floor|zip|rar|7z|png|jpe?g|bmp|gif|mp4|webm|mp3|wav|ogg|bak|db|txt|log|json|dll|asi|exe|ini|sgr|s2tshare|py|pyc|lua|js|html|css|xml|cfg"
_EXT_LIST = [e for x in FILE_EXT.split("|") for e in ((x.replace("e?", ""), x.replace("e?", "e")) if "e?" in x else (x,))]
# A Windows path runs until a quote, ": ", " - ", ", ", the end of the line, the start of another path, or a space
# after a file name (spaces are common in game folders, so a space alone doesn't end it). " - " doesn't end it when the
# path carries on with another folder after it: "OneDrive - Contoso Ltd\Documents" is one folder (readiness review).
_AFTER_FILE = "|".join("(?<=\\.%s)" % e for e in _EXT_LIST)
PATH = re.compile(r"(?:(?<![\w])[A-Za-z]:|\\\\[^\\\s\"'<>|]+)[\\/][^\"'<>|\r\n\t]*?"
                  r"(?=[\"'<>|\r\n\t]|:\s|\s-\s(?!(?:(?!\s[A-Za-z]:[\\/]|\s\\\\)[^\\/\r\n\"'<>|])*[\\/])|[,;)]\s|[.,;)]?$|\s{2}|\s+(?:[A-Za-z]:|\\\\)[\\/]|(?:%s)(?=\s))" % _AFTER_FILE, re.M)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# (17 Dec sitting) program parts: a DLL or ASI file's name says which program or mod is loaded, never anything about
# the player, and "<file 1>.dll" hid the useful part of a crash report (steamclient, WININET, tier0_s...).
KEEP_EXT = {"dll", "asi"}
# (17 Dec sitting) the game's own title: a Sim or household named "Sims" turned "The Sims 2" into "The <name 1> 2".
GAME_TITLE = re.compile(r"(?i)(?<![\w<])(?:the\s+)?sims\s*2(?![\w>])")
FILE = re.compile(r"(?i)(?<![\w<])([^\s\\/:*?\"<>|]+\.(?:%s))(?![\w])" % FILE_EXT)
QUOTED_FILE = re.compile(r"(?i)([\"'])([^\"'\r\n\\/]{1,200}\.(?:%s))\1" % FILE_EXT)


class Redactor:
    """Swaps personal things in a piece of text for numbered stand-ins, the same stand-in for the same thing within
    one report. names: {"Sim": [...], "neighbourhood": [...], "household": [...], "user": [...]}; roots: {stand-in
    label: folder path} such as {"game folder": r"C:\\...\\The Sims 2", "user folder": r"C:\\Users\\Ann"}."""

    def __init__(self, names=None, roots=None):
        self.seen = {}      # (kind, key) -> stand-in
        self.count = {}
        users = set()
        for u in (names or {}).get("user", []) or []:
            if isinstance(u, str) and len(u.strip()) >= 2:
                users.add(u.strip())
        self.users = users
        # (longest roots first, so "C:\\Users\\Ann\\Documents\\EA Games\\The Sims 2" wins over "C:\\Users\\Ann")
        self.roots = sorted(((os.path.normcase(os.path.normpath(p)).rstrip("\\/"), label)
                             for label, p in (roots or {}).items() if isinstance(p, str) and len(p) >= 3),
                            key=lambda r: -len(r[0]))
        pairs = []
        for kind, lst in (names or {}).items():
            if kind == "user":
                continue
            for n in list(lst or [])[:MAX_NAMES]:
                if isinstance(n, str):
                    n = " ".join(n.split())
                    if len(n) >= 2 and not n.isdigit() and n.casefold() not in KEEP_PARTS:
                        pairs.append((n, kind))
        # a name that's both a Sim's and a household's is hidden once, as the longer kind list comes later
        best = {}
        for n, kind in pairs:
            best.setdefault(n.casefold(), (n, kind))
        self.names = sorted(best.values(), key=lambda r: -len(r[0]))
        self._name_re = None
        if self.names:
            alts = "|".join(re.escape(n) for n, _ in self.names[:MAX_NAMES])
            self._name_re = re.compile(r"(?i)(?<![\w<])(?:%s)(?![\w>])" % alts)
            self._kind = {n.casefold(): k for n, k in self.names}

    def stand_in(self, kind, key):
        k = (kind, key.casefold())
        if k not in self.seen:
            self.count[kind] = self.count.get(kind, 0) + 1
            self.seen[k] = "<%s %d>" % (kind, self.count[kind])
        return self.seen[k]

    def _part(self, part, last):
        if not part or part.casefold() in KEEP_PARTS or GAME_NAME.fullmatch(part):
            return part
        stem, dot, ext = part.rpartition(".")
        if last and dot and ext.lower() in KEEP_EXT:
            return part
        if last and dot and re.fullmatch(r"(?i)%s" % FILE_EXT, ext):
            return self.stand_in("file", part) + "." + ext.lower()
        return self.stand_in("folder", part)

    def path(self, p):
        trail = ""
        while p and p[-1] in ".,;:)":
            trail, p = p[-1] + trail, p[:-1]
        norm = os.path.normcase(os.path.normpath(p)) if p else p
        head, rest = None, p
        for root, label in self.roots:
            if norm == root or norm.startswith(root + "\\") or norm.startswith(root + "/"):
                head, rest = "<%s>" % label, p[len(root):]
                break
        parts = re.split(r"[\\/]+", rest)
        if head is None:
            drive = parts.pop(0) if parts else ""
            if drive.startswith("\\\\") or not re.fullmatch(r"[A-Za-z]:", drive):
                drive = "<network folder>"
            # C:\Users\<name>\...: the account name is always hidden, whatever it is
            if len(parts) >= 2 and parts[0].casefold() == "users":
                head, parts = "<user folder>", parts[2:]
            else:
                head = drive.upper() if len(drive) == 2 else drive
        parts = [x for x in parts if x != ""]
        out = [self._part(x, i == len(parts) - 1) for i, x in enumerate(parts)]
        return "\\".join([head] + out) + ("" if out else "\\") + trail

    def text(self, s):
        if not isinstance(s, str) or not s:
            return ""
        s = EMAIL.sub("<email>", s)
        s = PATH.sub(lambda m: self.path(m.group(0)), s)
        s = QUOTED_FILE.sub(lambda m: m.group(1) + self._part(m.group(2), True) + m.group(1), s)
        s = FILE.sub(lambda m: self._part(m.group(1), True), s)
        titles = []

        def keep(m):   # the game's title is set aside while names are hidden, then put back
            titles.append(m.group(0))
            return "\x00%d\x00" % (len(titles) - 1)
        s = GAME_TITLE.sub(keep, s)
        if self._name_re is not None:
            s = self._name_re.sub(lambda m: self.stand_in(self._kind.get(" ".join(m.group(0).split()).casefold(), "name"), " ".join(m.group(0).split())), s)
        for u in sorted(self.users, key=len, reverse=True):
            s = re.sub(r"(?i)(?<![\w<])%s(?![\w>])" % re.escape(u), "<user>", s)
        return re.sub("\x00(\\d+)\x00", lambda m: titles[int(m.group(1))], s)


def windows_version():
    """"Windows 11 Home (10.0.26100), 64-bit" or the nearest Python can tell."""
    try:
        rel, ver = platform.release(), platform.version()
        try:
            build = int(ver.split(".")[-1])
        except ValueError:
            build = 0
        if rel == "10" and build >= 22000:
            rel = "11"
        ed = ""
        try:
            ed = platform.win32_edition() or ""
        except Exception:   # noqa: BLE001 - not on Windows, or an odd install
            ed = ""
        ed = {"Core": "Home", "Professional": "Pro", "CoreSingleLanguage": "Home", "Enterprise": "Enterprise",
              "Education": "Education", "ProfessionalWorkstation": "Pro for Workstations"}.get(ed, ed)
        bits = "64-bit" if platform.machine().endswith("64") else (platform.machine() or "")
        return " ".join(x for x in ("Windows", rel, ed) if x) + (" (%s)" % ver if ver else "") + (", " + bits if bits else "")
    except Exception:   # noqa: BLE001
        return "Windows (version unknown)"


def log_tail(path, lines=LOG_LINES):
    """The last few tracker.log lines (a traceback's lines count one each), and the newest ERROR line with the lines
    of its traceback, read from the end of the file only."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - LOG_TAIL))
            raw = f.read()
    except OSError:
        return [], ""
    got = raw.decode("utf-8", "replace").replace("\r\n", "\n").split("\n")
    if size > LOG_TAIL:
        got = got[1:]   # (the first line is cut part way)
    got = [x.rstrip() for x in got if x.strip()]
    last_err = ""
    for i in range(len(got) - 1, -1, -1):
        if re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+ ERROR ", got[i]):
            more = []
            for x in got[i + 1:i + 12]:
                if re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", x):
                    break
                more.append(x)
            last_err = "\n".join([got[i]] + more)
            break
    return got[-lines:], last_err


def report(version, editions, studio, red, log_path=None, error="", with_log=True, extra=None):
    """The whole report as plain text, already through the redactor."""
    lines = ["Sims 2 Tracker " + str(version), windows_version()]
    eds = [e for e in (editions or []) if isinstance(e, str) and e]
    lines.append("Editions found: " + (", ".join(sorted(set(eds), key=eds.index)) if eds else "none"))
    lines.append("Studio: " + ("on" if studio else "off"))
    for k, v in (extra or {}).items():
        lines.append("%s: %s" % (k, v))
    tail, last = log_tail(log_path) if log_path else ([], "")
    if error:
        lines.append("Error shown: " + " ".join(str(error).split())[:600])
    lines.append("Last error in the log: " + (last if last else "none"))
    if with_log:
        lines += ["", "Recent log lines (%d):" % len(tail)] + (tail or ["(none)"])
    return red.text("\n".join(lines))
