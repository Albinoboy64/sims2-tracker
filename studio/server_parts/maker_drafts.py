# (8.37, item 26) Make for the game's drafts: what the player was making, kept as they make it, so closing the window or
# the tracker loses nothing ("Carry on" on its start screen, as the Lot maker's lots). A draft is the page's own state
# (the item it starts from and each picture's recipe, with the player's pictures and painting as PNG or JPEG data);
# it never goes into the game itself: Put in the game makes the item again from the game's files and checks it, so
# here it's only checked to be what the page writes, within its sizes. Deleted ones go to studio/removed, for Undo.
MAX_DRAFTS = 50
MAX_DRAFT = 16_000_000   # one draft with its pictures (bigger: the page keeps it without them)
DRAFT_KEYS = ("kind", "only", "from", "item", "name", "title", "state")
DRAFT_KINDS = ("hair", "clothes", "furniture", "makeup", "eyes", "accessories", "skins", "walls", "pets",
               "hairstyles", "tables", "decor")   # (8.44: the last three; a table or decor keeps its form, marks and photo)
DRAFT_LIST_MAX = 1000   # (an outline drawn round a thing, a point a click)
DRAFT_PICTURE = re.compile(r"data:image/(png|jpeg);base64,[A-Za-z0-9+/]+=*")


def _draft_strings(v, depth=0):
    """Every value in a draft is plain JSON a few levels deep; a data address only as a picture the page drew."""
    if depth > 8:
        raise Bad("that draft is damaged")
    if isinstance(v, dict):
        if len(v) > 200:
            raise Bad("that draft is damaged")
        for k, x in v.items():
            if not isinstance(k, str) or len(k) > 40:
                raise Bad("that draft is damaged")
            _draft_strings(x, depth + 1)
    elif isinstance(v, list):
        if len(v) > DRAFT_LIST_MAX:
            raise Bad("that draft is damaged")
        for x in v:
            _draft_strings(x, depth + 1)
    elif isinstance(v, str):
        if v.startswith("data:") and not DRAFT_PICTURE.fullmatch(v):
            raise Bad("that draft is damaged")
        if len(v) > 200 and not v.startswith("data:"):
            raise Bad("that draft is damaged")
    elif not (v is None or isinstance(v, (bool, int, float))):
        raise Bad("that draft is damaged")


class MakerDrafts:
    """<data>/studio/drafts/<id>.json: {"saved", "draft": {kind, only, from, item, name, title, state}}."""

    def __init__(self, data_dir):
        self.root = os.path.join(data_dir, "studio")
        self.dir = os.path.join(self.root, "drafts")

    def _path(self, did):
        if not isinstance(did, str) or not re.fullmatch(r"[0-9a-f]{16}", did):
            raise Bad("that draft can't be found")
        return os.path.join(self.dir, did + ".json")

    def _gone(self, did):
        return os.path.join(self.root, "removed", "draft_" + did + ".json")

    @staticmethod
    def check(d):
        if not isinstance(d, dict) or set(d) - set(DRAFT_KEYS) or d.get("kind") not in DRAFT_KINDS:
            raise Bad("that draft is damaged")
        if not isinstance(d.get("item"), dict) or not isinstance(d["item"].get("key"), str) or not isinstance(d.get("state"), dict):
            raise Bad("that draft is damaged")
        if not isinstance(d.get("title", ""), str) or not isinstance(d.get("name", ""), str):
            raise Bad("that draft is damaged")
        _draft_strings(d)
        return {k: d[k] for k in DRAFT_KEYS if k in d}

    def list(self):
        out = []
        if not os.path.isdir(self.dir):
            return out
        for fn in os.listdir(self.dir):
            if not re.fullmatch(r"[0-9a-f]{16}\.json", fn):
                continue
            path = os.path.join(self.dir, fn)
            try:
                doc = Scenes._read(path, MAX_DRAFT * 2) or {}
                d = self.check(doc.get("draft"))
                out.append({"id": fn[:16], "kind": d["kind"], "only": d.get("only") or "", "name": d.get("name") or "",
                            "title": d.get("title") or "", "saved": _num(doc.get("saved", os.path.getmtime(path)), 0, 1e11)})
            except (Bad, OSError, OverflowError, TypeError, ValueError) as e:   # (one damaged file is listed as such)
                out.append({"id": fn[:16], "name": "", "error": f"Couldn't read this draft: {e if isinstance(e, Bad) else 'its file may be damaged'}."})
        out.sort(key=lambda r: -r.get("saved", 0))
        return out

    def get(self, did):
        doc = Scenes._read(self._path(did), MAX_DRAFT * 2)
        if doc is None:
            raise Bad("that draft isn't there any more")
        return {"id": did, "saved": _num(doc.get("saved", 0), 0, 1e11), "draft": self.check(doc.get("draft"))}

    def keep(self, d, did=None):
        d = self.check(d)
        with _lock:
            os.makedirs(self.dir, exist_ok=True)
            if did:
                self._path(did)
            else:
                if len([f for f in os.listdir(self.dir) if f.endswith(".json")]) >= MAX_DRAFTS:
                    raise Bad(f"there are already {MAX_DRAFTS} drafts kept; delete some under Carry on first")
                did = secrets.token_hex(8)
            now = time.time()
            safefile.write_json(self._path(did), {"saved": now, "draft": d}, ensure_ascii=False, separators=(",", ":"))
        return {"id": did, "saved": now}

    def forget(self, did):
        path = self._path(did)
        with _lock:
            if not os.path.isfile(path):
                return {"ok": True}   # (already gone: put in the game, or deleted in another window)
            os.makedirs(os.path.dirname(self._gone(did)), exist_ok=True)
            os.replace(path, self._gone(did))
        return {"ok": True}

    def unforget(self, did):
        path = self._path(did)
        with _lock:
            if not os.path.isfile(self._gone(did)) or os.path.exists(path):
                raise Bad("that draft can't be put back")
            os.makedirs(self.dir, exist_ok=True)
            os.replace(self._gone(did), path)
        return {"ok": True}


def _maker_drafts(h):
    return MakerDrafts(os.path.dirname(os.path.abspath(h.store.path)))
