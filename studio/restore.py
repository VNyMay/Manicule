import base64
import binascii
import io
import json
import os
import re
import time
import zipfile
import zlib
from pathlib import Path

import backup
import browse
import ebfile
import fileops
import saving

NOT_OURS = "That is not a Manicule backup"
HEADER = re.compile(r"(?im)^title[ \t]*:")
DATED = re.compile(r"\d{4}-\d\d-\d\d")


class Folder:
    def __init__(self, root, plain=False):
        self.items = {}
        self.facts = {} if plain else backup.load_json(os.path.join(backup.far(root), backup.MARK))
        self.name = str(self.facts.get("computer") or Path(root).name)
        if plain:
            self.take(root, backup.DOCS)
            return
        for top in (*backup.TOPS, backup.DELETED):
            self.take(Path(root) / top, top)

    def take(self, root, top):
        if os.path.isdir(backup.far(root)):
            self.items.update({f"{top}/{rel}": item for rel, item in backup.walk(backup.far(root))[0].items()})

    def open(self, rel):
        return open(self.items[rel].path, "rb")

    def close(self):
        pass


class Zip:
    def __init__(self, source, name):
        try:
            self.bundle = zipfile.ZipFile(source)
        except (zipfile.BadZipFile, OSError, ValueError):
            raise fileops.Refused(NOT_OURS)
        self.items = {}
        self.name = name
        self.facts = {}
        for info in self.bundle.infolist():
            top, _, rest = info.filename.partition("/")
            if info.is_dir():
                continue
            if info.filename == backup.MARK:
                try:
                    self.facts = json.loads(self.bundle.read(info))
                except (ValueError, zipfile.BadZipFile):
                    self.facts = {}
                continue
            if not ebfile.safe(info.filename) or not rest or top not in (backup.WEB, *backup.TOPS[1:]):
                continue
            when = int(time.mktime((*info.date_time, 0, 0, -1)) * 1e9)
            self.items[f"{backup.DOCS}/{rest}" if top == backup.WEB else info.filename] = backup.Item(info.file_size, when, info)
        if not any(rel.startswith(f"{backup.DOCS}/") for rel in self.items) and not self.facts:
            self.bundle.close()
            raise fileops.Refused(NOT_OURS)

    def open(self, rel):
        return self.bundle.open(self.items[rel].path)

    def close(self):
        self.bundle.close()


def looks_ours(folder):
    for file in sorted(folder.glob("*.txt"))[:200]:
        try:
            with open(file, encoding="utf-8-sig", errors="replace") as handle:
                if HEADER.search(handle.read(4096).partition("\n---")[0]):
                    return True
        except OSError:
            continue
    return False


def shelf(app, raw, data):
    if data:
        try:
            return Zip(io.BytesIO(base64.b64decode(str(data), validate=True)), "")
        except (ValueError, binascii.Error) as error:
            raise fileops.Refused(str(error) if isinstance(error, fileops.Refused) else NOT_OURS)
    try:
        path = browse.clean(raw)
    except ValueError as error:
        raise fileops.Refused(str(error))
    if path.is_file():
        return Zip(path, path.stem)
    for folder in (path, *path.parents[:2]):
        if (folder / backup.MARK).is_file():
            return Folder(folder)
    inner = [part for folder in (path, path / backup.FOLDER) for part in backup.holds(folder)]
    if inner:
        return Folder(max(inner, key=lambda part: backup.load_json(os.path.join(part, backup.MARK)).get("updated") or 0))
    docs = Path(app.ESSAYS).resolve()
    if backup.inside(path, docs) or backup.inside(docs, path):
        raise fileops.Refused("Those are your documents already")
    if looks_ours(path):
        return Folder(path, plain=True)
    raise fileops.Refused(NOT_OURS)


def tidy(rel):
    parts = []
    for part in rel.split("/"):
        clean = ebfile.leaf(part)
        parts.append(f"_{clean}" if clean.split(".")[0].strip().lower() in fileops.RESERVED else clean)
    return "/".join(parts)


class Restore:
    def __init__(self, app, source):
        self.app = app
        self.source = source
        self.base = Path(app.ESSAYS)
        self.base.mkdir(parents=True, exist_ok=True)
        self.base = self.base.resolve()
        old = str(source.facts.get("documents") or "")
        self.places = {}
        self.moved = {old: str(app.ESSAYS)} if old and old != str(app.ESSAYS) else {}
        self.tally = {"added": 0, "kept": 0, "copies": 0, "documents": 0, "failed": 0, "deleted": 0, "settings": False, "name": source.name}

    def read(self, rel):
        with self.source.open(rel) as handle:
            return handle.read()

    def same(self, rel, path):
        item = self.source.items[rel]
        path = backup.far(path)
        size = os.path.getsize(path)
        text = rel.lower().endswith(".txt")
        log = rel.lower().endswith(backup.LOGS)
        if size == item.size or (log and size > item.size):
            with self.source.open(rel) as ours, open(path, "rb") as here:
                while chunk := ours.read(backup.CHUNK):
                    if here.read(len(chunk)) != chunk:
                        break
                else:
                    return True
        if not text or max(size, item.size) > 20 * backup.CHUNK:
            return False
        return self.plain(self.read(rel)) == self.plain(Path(path).read_bytes())

    def plain(self, data):
        return saving.same(data.decode("utf-8-sig", errors="replace"))

    def remembered(self, rel, path):
        folder = self.app.versions_folder(path)
        if not folder.is_dir() or self.source.items[rel].size > 20 * backup.CHUNK:
            return False
        text = self.plain(self.read(rel))
        return any(self.plain(file.read_bytes()) == text for file in folder.glob("*.txt"))

    def land(self, rel, path, data=None):
        path = Path(backup.far(path))
        item = self.source.items[rel]
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f".{os.getpid()}.saving")
        try:
            with open(temp, "wb") as out:
                if data is None:
                    with self.source.open(rel) as handle:
                        while chunk := handle.read(backup.CHUNK):
                            out.write(chunk)
                else:
                    out.write(data)
                out.flush()
                os.fsync(out.fileno())
            os.utime(temp, ns=(item.time, item.time))
            if os.path.lexists(path):
                raise FileExistsError(str(path))
            os.rename(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    def fits(self, members, stem, first):
        for tail, rel in members.items():
            path = self.base / f"{stem}{tail}"
            if not os.path.lexists(backup.far(path)):
                continue
            if not (self.same(rel, path) or (first and tail == ".txt" and self.remembered(rel, path))):
                return False
        return True

    def spot(self, members, stem):
        number = 0
        while True:
            name = stem if not number else f"{stem} (backup)" if number == 1 else f"{stem} (backup {number})"
            if self.fits(members, name, not number):
                return name, number > 0
            number += 1

    def family(self, rel, members, versions):
        stem = tidy(rel)[:-4]
        name, copied = self.spot(members, stem)
        path = self.base / f"{name}.txt"
        here = path.is_file()
        for tail, item in sorted(members.items(), key=lambda pair: pair[0] == ".txt"):
            target = self.base / f"{name}{tail}"
            if os.path.lexists(backup.far(target)):
                self.tally["kept"] += 1
                continue
            self.land(item, target)
            self.tally["added"] += 1
        if not here:
            self.tally["documents"] += 1
            self.tally["copies"] += copied
        folder = self.app.versions_folder(path)
        if versions and (not here or not (folder.is_dir() and any(folder.glob("*.txt")))):
            self.past(versions, folder)

    def past(self, versions, folder):
        for name, rel in versions.items():
            target = folder / tidy(name)
            if not target.exists():
                self.land(rel, target)

    def group(self, docs):
        heads = {rel[:-4].lower(): rel for rel in docs if rel.lower().endswith(".txt")}
        families, loose = {}, []
        for rel in docs:
            match = backup.COMPANION.match(rel)
            owner = heads.get(match[1].lower()) if match else None
            if owner:
                families.setdefault(owner, {})[match[2]] = docs[rel]
            elif rel.lower().endswith(".txt"):
                families.setdefault(rel, {})[".txt"] = docs[rel]
            else:
                loose.append(rel)
        return families, loose

    def guard(self, work, *args):
        try:
            work(*args)
        except (OSError, EOFError, zlib.error, zipfile.BadZipFile) as error:
            if backup.spent(error):
                raise
            self.tally["failed"] += 1

    def bring(self, docs, past):
        families, loose = self.group(docs)
        for rel in loose:
            self.guard(self.single, rel, docs[rel])
        history = {}
        for rel in self.source.items:
            if rel.startswith(f"{past}/"):
                head, _, name = rel[len(past) + 1 :].rpartition("/")
                history.setdefault(head, {})[name] = rel
        for rel, members in families.items():
            if ".txt" in members:
                self.guard(self.family, rel, members, history.get(self.origin(rel)[:-4]))

    def origin(self, rel):
        return self.places.get(rel, rel)

    def single(self, rel, item):
        stem, tail = os.path.splitext(tidy(rel))
        name, _ = self.spot({tail: item}, stem)
        target = self.base / f"{name}{tail}"
        if os.path.lexists(backup.far(target)):
            self.tally["kept"] += 1
            return
        self.land(item, target)
        self.tally["added"] += 1

    def documents(self):
        docs = {rel.partition("/")[2]: rel for rel in self.source.items if rel.startswith(f"{backup.DOCS}/")}
        others = {rel.partition("/")[2]: rel for rel in self.source.items if rel.startswith(f"{backup.OTHER}/")}
        families, loose = self.group(others)
        labels = set()
        for rel, members in families.items():
            if self.at_home(rel, members):
                self.tally["kept"] += len(members)
                continue
            labels.add(rel.partition("/")[0])
            for tail, item in members.items():
                if docs.setdefault(f"{rel[:-4]}{tail}", item) == item and tail == ".txt":
                    self.places[rel] = item
        docs.update({rel: others[rel] for rel in loose if rel not in docs and rel.partition("/")[0] in labels})
        return docs

    def at_home(self, rel, members):
        places = self.source.facts.get("places")
        label, _, inner = rel.partition("/")
        folder = places.get(label) if isinstance(places, dict) else None
        if not isinstance(folder, str) or not Path(folder).is_absolute() or not (Path(folder) / inner).is_file():
            return False
        found = {tail: Path(folder) / f"{inner[:-4]}{tail}" for tail in members}
        return all(not found[tail].is_file() or self.same(item, found[tail]) for tail, item in members.items())

    def erased(self):
        found = {}
        for rel in sorted(self.source.items, reverse=True):
            top, _, rest = rel.partition("/")
            when, _, inner = rest.partition("/")
            if top == backup.DELETED and DATED.fullmatch(when) and not inner.startswith(f"{backup.VERSIONS}/"):
                found.setdefault(inner, (when, rel))
        lost = {}
        for rel, (when, _) in found.items():
            if rel.lower().endswith(".txt") and not backup.COMPANION.match(rel) and not (self.base / tidy(rel)).exists():
                lost.setdefault(when, set()).add(rel[:-4].lower())
        return {when: {rel: item for rel, (at, item) in found.items() if at == when and any(rel.lower().startswith(f"{stem}.") for stem in stems)} for when, stems in lost.items()}

    def templates(self):
        heads = [rel for rel in self.source.items if rel.startswith(f"{backup.TEMPLATES}/") and rel.lower().endswith(".txt")]
        for rel in heads:
            self.guard(self.template, rel)

    def template(self, rel):
        folder = Path(self.app.OWN_TEMPLATES)
        text = self.read(rel).decode("utf-8-sig", errors="replace")
        for old, new in self.moved.items():
            text = text.replace(f"{old}\\", f"{new}{os.sep}").replace(f"{old}/", f"{new}{os.sep}")
        stem = tidy(rel.partition("/")[2])[:-4]
        name, number = stem, 0
        while (folder / f"{name}.txt").exists():
            if self.plain((folder / f"{name}.txt").read_bytes()) == saving.same(text):
                self.tally["kept"] += 1
                return
            number += 1
            name = f"{stem} (backup)" if number == 1 else f"{stem} (backup {number})"
        self.land(rel, folder / f"{name}.txt", text.encode("utf-8"))
        self.tally["added"] += 1
        for item in self.source.items:
            head, tail = os.path.splitext(item)
            if head == rel[:-4] and tail.lower() != ".txt" and not (folder / f"{name}{tail}").exists():
                self.land(item, folder / f"{name}{tail}")

    def stored(self, name):
        try:
            data = json.loads(self.read(f"{backup.SETTINGS}/{name}"))
        except (KeyError, OSError, ValueError):
            return {}
        return self.app.shifted(data, self.moved) if isinstance(data, dict) else {}

    def uncovered(self, text):
        try:
            places = json.loads(text)
        except ValueError:
            return text
        for place in places.values() if isinstance(places, dict) else ():
            if isinstance(place, dict):
                place.pop("paper", None)
        return json.dumps(places, ensure_ascii=False)

    def settings(self, fresh):
        app = self.app
        theirs = {name: value for name, value in self.stored("prefs.json").items() if name.startswith("studio.") and isinstance(value, str) and not name.startswith(backup.PRIVATE)}
        if "studio.where" in theirs:
            theirs["studio.where"] = self.uncovered(theirs["studio.where"])
        with app.PREFS_LOCK:
            ours = backup.load_json(app.PREFS)
            merged = {**ours, **theirs} if fresh else {**theirs, **ours}
            if merged != ours:
                merged["studio.prefs-changed"] = str(int(time.time() * 1000) + 5000)
                backup.write_json(app.PREFS, merged)
                self.tally["settings"] = True
            ticks = backup.load_json(app.CHECKS)
            both = {**self.stored("checks.json"), **ticks}
            if both != ticks:
                backup.write_json(app.CHECKS, both)

    def run(self, deleted):
        fresh = not any(self.base.rglob("*.txt")) and not self.app.STATE.stored()
        docs = self.documents()
        if deleted:
            for when, found in sorted(self.erased().items(), reverse=True):
                self.bring(found, f"{backup.DELETED}/{when}/{backup.VERSIONS}")
        else:
            self.bring(docs, backup.VERSIONS)
            self.templates()
            self.guard(self.settings, fresh)
            self.tally["deleted"] = sum(1 for found in self.erased().values() for rel in found if rel.lower().endswith(".txt") and not backup.COMPANION.match(rel))
        return self.tally


def run(app, raw=None, data=None, deleted=False):
    source = shelf(app, raw, data)
    try:
        return Restore(app, source).run(deleted)
    except (RuntimeError, NotImplementedError):
        raise fileops.Refused("That backup is damaged")
    finally:
        source.close()
